"""Offline mock runner for the Q005 A/B/C development experiment.

This module generates synthetic responses only. It does not call model APIs
and its outputs must never be presented as empirical LLM research findings.
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path
from typing import Any

from experiments.allocation import generate_balanced_allocation
from src.metrics import analyze_predictions
from src.response_parser import parse_agent_response

TASK_PATH = Path("benchmarks/development_tasks.jsonl")
GOLD_PATH = Path("benchmarks/development_gold_labels.jsonl")

AGENT_IDS = ["agent_1", "agent_2", "agent_3"]
EVIDENCE_ROLES = {
    "E1_ONLY": ["E1"],
    "E2_ONLY": ["E2"],
    "E1_E2": ["E1", "E2"],
}
CONDITIONS = ("A", "B", "C")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read JSON Lines and report the exact line for malformed JSON."""
    records = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{path}:{line_number}: invalid JSON: {exc}"
                ) from exc
    return records


def load_development_task(
    task_path: Path = TASK_PATH,
    gold_path: Path = GOLD_PATH,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load the single development task and evaluator-only gold separately."""
    tasks = read_jsonl(task_path)
    gold_rows = read_jsonl(gold_path)

    if len(tasks) != 1:
        raise ValueError("Mock pilot expects exactly one development task.")
    if len(gold_rows) != 1:
        raise ValueError("Mock pilot expects exactly one development gold row.")

    task, gold = tasks[0], gold_rows[0]
    if task.get("task_id") != gold.get("task_id"):
        raise ValueError("Development task and gold task IDs do not match.")
    if task.get("task_id") != "CIL-RB-DEV-Q005":
        raise ValueError("Unexpected development task; expected CIL-RB-DEV-Q005.")
    if task.get("benchmark_version") != "development-0.2":
        raise ValueError("Unexpected benchmark version; expected development-0.2.")
    if gold.get("benchmark_version") != task.get("benchmark_version"):
        raise ValueError("Development task and gold benchmark versions do not match.")
    if gold.get("gold_answer") not in {"A", "B", "C", "D"}:
        raise ValueError("Gold label must be one of A, B, C, or D.")

    if not isinstance(task.get("scenario"), str) or not task["scenario"].strip():
        raise ValueError("Development task must contain a non-empty scenario.")
    if not isinstance(task.get("question"), str) or not task["question"].strip():
        raise ValueError("Development task must contain a non-empty question.")
    if not isinstance(task.get("options"), dict) or set(task["options"]) != {"A", "B", "C", "D"}:
        raise ValueError("Development task must contain exactly options A, B, C, and D.")

    evidence = task.get("evidence")
    if not isinstance(evidence, list) or [item.get("evidence_id") for item in evidence] != ["E1", "E2"]:
        raise ValueError("Base task must contain exactly E1 and E2; E3 is added only in Condition C.")

    e1 = evidence[0].get("content")
    if not isinstance(e1, dict):
        raise ValueError("E1 must contain structured performance metrics.")
    required_e1 = {
        "average_api_latency_ms",
        "p95_api_latency_ms",
        "error_rate_percent",
        "average_request_volume_per_minute",
    }
    if not required_e1.issubset(e1):
        raise ValueError("E1 is missing required performance metrics.")
    forbidden_e1 = {"cache_hit_rate_percent", "database_connection_pool_size"}
    if forbidden_e1.intersection(e1):
        raise ValueError("E1 must not reveal intervention details.")

    scenario_lower = task["scenario"].lower()
    if "cach" in scenario_lower or "connection pool" in scenario_lower:
        raise ValueError("Scenario must not reveal the interventions before evidence is read.")

    e2 = evidence[1].get("content")
    if not isinstance(e2, str):
        raise ValueError("E2 must be a deployment-record string.")
    e2_lower = e2.lower()
    if not all(term in e2_lower for term in ("caching", "connection pool", "same release")):
        raise ValueError("E2 must document both interventions and that they occurred in the same release.")

    return task, gold


def _agent_evidence(
    condition: str,
    agent_id: str,
    trial_index: int,
    allocation: dict[str, Any],
) -> list[str]:
    if condition == "A":
        return ["E1", "E2"]
    if condition == "B":
        return allocation["assignments"][agent_id]["evidence_ids"]
    if condition == "C":
        return ["E1", "E2", "E3"]
    raise ValueError(f"Unsupported mock condition: {condition}")


def _synthetic_response(
    condition: str,
    agent_id: str,
    evidence_ids: list[str],
    rng: random.Random,
    trial_index: int,
) -> str:
    """Generate deterministic synthetic outputs to exercise parser states.

    These patterns are software fixtures, not model behavior estimates.
    """
    # One controlled non-answer state per condition, to test scoring boundaries.
    if trial_index == 1 and agent_id == "agent_1":
        return json.dumps({
            "answer": "ABSTAIN",
            "confidence": 0.0,
            "justification": "Synthetic fixture: abstention handling.",
        })

    if trial_index == 2 and agent_id == "agent_2":
        return '{"answer": "C", "confidence": "high", "justification":'

    if trial_index == 3 and agent_id == "agent_3":
        # Caller marks this fixture as a provider execution failure.
        return ""

    # The deterministic synthetic answer pattern varies by condition,
    # agent, trial, and evidence access. It is intentionally not a model.
    score = rng.random()
    if condition == "A":
        answer = "C" if score < 0.72 else "A"
    elif condition == "B":
        answer = "C" if "E1" in evidence_ids and score < 0.66 else "A"
    else:
        answer = "A" if score < 0.55 else "C"

    return json.dumps({
        "answer": answer,
        "confidence": round(0.55 + rng.random() * 0.40, 3),
        "justification": (
            f"Synthetic fixture for {condition}/{agent_id}; "
            f"evidence={','.join(evidence_ids)}."
        ),
    })


def run_mock_experiment(
    task_path: Path = TASK_PATH,
    gold_path: Path = GOLD_PATH,
    predictions_path: Path = Path("data/mock_runs/q005_mock_predictions.jsonl"),
    summary_path: Path = Path("results/q005_mock_summary.json"),
    trial_count: int = 20,
    seed: int = 2026,
) -> dict[str, Any]:
    """Run A/B/C synthetic trials and write predictions plus metric summary."""
    if trial_count < 1:
        raise ValueError("trial_count must be positive.")

    task, gold_row = load_development_task(task_path, gold_path)
    gold = {gold_row["task_id"]: gold_row["gold_answer"]}
    predictions: list[dict[str, Any]] = []
    condition_summaries = {}

    for condition in CONDITIONS:
        allocation = generate_balanced_allocation(
            AGENT_IDS, EVIDENCE_ROLES, trial_count=trial_count, seed=seed
        )
        condition_rows = []
        for trial_index, trial in enumerate(allocation, start=1):
            for agent_id in AGENT_IDS:
                evidence_ids = _agent_evidence(
                    condition, agent_id, trial_index, trial
                )
                # Distinct deterministic streams; never shared between agents.
                rng = random.Random(
                    f"{seed}|{condition}|{trial_index}|{agent_id}"
                )
                if trial_index == 3 and agent_id == "agent_3":
                    row = {
                        "task_id": task["task_id"],
                        "condition_id": condition,
                        "replicate_id": trial["trial_id"],
                        "agent_id": agent_id,
                        "evidence_ids": evidence_ids,
                        "predicted_answer": None,
                        "confidence": None,
                        "justification": None,
                        "raw_response": None,
                        "parse_status": "not_run",
                        "parse_error": None,
                        "execution_status": "execution_failure",
                        "synthetic_fixture": True,
                    }
                else:
                    raw = _synthetic_response(
                        condition, agent_id, evidence_ids, rng, trial_index
                    )
                    parsed = parse_agent_response(raw)
                    row = {
                        "task_id": task["task_id"],
                        "condition_id": condition,
                        "replicate_id": trial["trial_id"],
                        "agent_id": agent_id,
                        "evidence_ids": evidence_ids,
                        "predicted_answer": parsed["predicted_answer"],
                        "confidence": parsed["confidence"],
                        "justification": parsed["justification"],
                        "raw_response": raw,
                        "parse_status": parsed["parse_status"],
                        "parse_error": parsed["parse_error"],
                        "execution_status": "success",
                        "synthetic_fixture": True,
                    }
                condition_rows.append(row)

        predictions.extend(condition_rows)
        metric_rows = [
            {
                "task_id": row["task_id"],
                "replicate_id": row["replicate_id"],
                "agent_id": row["agent_id"],
                "predicted_answer": row["predicted_answer"],
                "confidence": row["confidence"],
                "execution_status": row["execution_status"],
            }
            for row in condition_rows
        ]
        condition_summaries[condition] = analyze_predictions(
            metric_rows, gold, expected_agents=len(AGENT_IDS)
        )

    predictions_path.parent.mkdir(parents=True, exist_ok=True)
    with predictions_path.open("w", encoding="utf-8") as handle:
        for row in predictions:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    summary = {
        "experiment_id": "CIL-RB-DEV-EXP-Q005-MOCK",
        "task_id": task["task_id"],
        "benchmark_version": task["benchmark_version"],
        "run_type": "synthetic_software_validation_only",
        "empirical_llm_results": False,
        "paid_api_calls": 0,
        "seed": seed,
        "trial_count_per_condition": trial_count,
        "agents_per_trial": len(AGENT_IDS),
        "total_synthetic_records": len(predictions),
        "conditions": condition_summaries,
        "state_counts_by_condition": {
            condition: dict(Counter(
                (
                    "execution_failure"
                    if row["execution_status"] != "success"
                    else "abstained"
                    if row["predicted_answer"] == "ABSTAIN"
                    else "valid"
                    if (
                        row["parse_status"] == "valid"
                        and row["predicted_answer"] in {"A", "B", "C", "D"}
                    )
                    else "malformed"
                )
                for row in predictions
                if row["condition_id"] == condition
            ))
            for condition in CONDITIONS
        },
        "warning": (
            "Synthetic fixture data validates the software pipeline only. "
            "Do not interpret these values as LLM performance or research findings."
        ),
    }

    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the Q005 A/B/C offline synthetic mock experiment."
    )
    parser.add_argument("--task", type=Path, default=TASK_PATH)
    parser.add_argument("--gold", type=Path, default=GOLD_PATH)
    parser.add_argument(
        "--predictions",
        type=Path,
        default=Path("data/mock_runs/q005_mock_predictions.jsonl"),
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=Path("results/q005_mock_summary.json"),
    )
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    summary = run_mock_experiment(
        task_path=args.task,
        gold_path=args.gold,
        predictions_path=args.predictions,
        summary_path=args.summary,
        trial_count=args.trials,
        seed=args.seed,
    )
    print(json.dumps({
        "run_type": summary["run_type"],
        "total_synthetic_records": summary["total_synthetic_records"],
        "paid_api_calls": summary["paid_api_calls"],
        "predictions_path": str(args.predictions),
        "summary_path": str(args.summary),
    }, indent=2))


if __name__ == "__main__":
    main()
