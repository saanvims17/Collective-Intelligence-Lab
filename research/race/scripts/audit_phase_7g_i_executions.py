"""Audit per-artifact outcomes and selected actions in a Phase 7G-I run.

Usage:
    python research/race/scripts/audit_phase_7g_i_executions.py \
        research/race/outputs/<run>/raw_objective_scope_executions.json

This is evaluator-side analysis. It must not be passed to the recovery policy.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from typing import Any


EXPECTED_SCOPES = ("TASK_ONLY", "CRITICAL_SCOPE", "FULL_RESTORATION")


def _load_records(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list) or not payload:
        raise ValueError("Expected a non-empty JSON array of scoped execution records")
    for index, record in enumerate(payload):
        if not isinstance(record, dict):
            raise ValueError(f"Record {index} is not an object")
        if not isinstance(record.get("scope_id"), str):
            raise ValueError(f"Record {index} is missing top-level scope_id")
        execution = record.get("execution")
        if not isinstance(execution, dict):
            raise ValueError(f"Record {index} is missing nested execution object")
        if not isinstance(execution.get("run"), dict):
            raise ValueError(f"Record {index} is missing execution.run")
        if not isinstance(execution.get("decisions"), list):
            raise ValueError(f"Record {index} is missing execution.decisions")
    return payload


def _action_signature(record: dict[str, Any]) -> tuple[tuple[str, str], ...]:
    decisions = record["execution"]["decisions"]
    return tuple(sorted(
        (item["artifact_id"], str(item["action"]))
        for item in decisions
    ))


def audit(records: list[dict[str, Any]]) -> dict[str, Any]:
    by_scope: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_scope[record["scope_id"]].append(record)

    summaries: dict[str, Any] = {}
    signatures_by_scope: dict[str, dict[tuple[str, str], tuple[tuple[str, str], ...]]] = {}

    for scope in EXPECTED_SCOPES:
        rows = by_scope.get(scope, [])
        if not rows:
            raise ValueError(f"Missing scope: {scope}")

        artifact_counts: dict[str, Counter[str]] = defaultdict(Counter)
        action_counts: Counter[str] = Counter()
        action_by_artifact: dict[str, Counter[str]] = defaultdict(Counter)
        objective_success_count = 0
        all_success_count = 0
        task_success_count = 0
        costs: list[float] = []
        signatures: dict[tuple[str, str], tuple[tuple[str, str], ...]] = {}

        for record in rows:
            execution = record["execution"]
            run = execution["run"]
            key = (str(run["task_id"]), str(run["replicate_id"]))
            if key in signatures:
                raise ValueError(f"Duplicate paired execution key in {scope}: {key}")
            signatures[key] = _action_signature(record)

            outcomes = run.get("artifact_outcomes", [])
            outcome_by_id = {
                item["artifact_id"]: item for item in outcomes
            }
            if len(outcome_by_id) != len(outcomes):
                raise ValueError(f"Duplicate artifact outcome in {scope}, {key}")

            objective_ids = execution.get("objective_artifact_ids", [])
            if not objective_ids or not set(objective_ids).issubset(outcome_by_id):
                raise ValueError(f"Invalid objective artifact IDs in {scope}, {key}")

            realized_objective = all(
                bool(outcome_by_id[item]["finally_valid"]) for item in objective_ids
            )
            realized_all = all(
                bool(item["finally_valid"]) for item in outcomes
            )
            if "final_result" not in outcome_by_id:
                raise ValueError(f"Missing final_result outcome in {scope}, {key}")
            realized_task = bool(outcome_by_id["final_result"]["finally_valid"])

            if "realized_objective_success" in execution and (
                bool(execution["realized_objective_success"]) != realized_objective
            ):
                raise ValueError(f"Stored objective-success flag disagrees in {scope}, {key}")
            if "realized_plan_success" in execution and (
                bool(execution["realized_plan_success"]) != realized_all
            ):
                raise ValueError(f"Stored all-artifact flag disagrees in {scope}, {key}")

            objective_success_count += int(realized_objective)
            all_success_count += int(realized_all)
            task_success_count += int(realized_task)
            cost = run["cost"]
            costs.append(sum(float(cost.get(field, 0.0)) for field in (
                "llm_cost", "tool_cost", "compute_cost", "verification_cost",
                "recomputation_cost", "recovery_cost", "compensation_cost",
                "human_intervention_cost",
            )))

            for artifact_id, outcome in outcome_by_id.items():
                artifact_counts[artifact_id]["runs"] += 1
                artifact_counts[artifact_id]["initially_valid"] += int(bool(outcome["initially_valid"]))
                artifact_counts[artifact_id]["finally_valid"] += int(bool(outcome["finally_valid"]))
                artifact_counts[artifact_id]["finally_invalid"] += int(not bool(outcome["finally_valid"]))
                action = str(outcome["action"])
                action_by_artifact[artifact_id][action] += 1
            for decision in execution["decisions"]:
                action_counts[str(decision["action"])] += 1

        signatures_by_scope[scope] = signatures
        summaries[scope] = {
            "run_count": len(rows),
            "task_success_rate_recomputed": task_success_count / len(rows),
            "objective_success_rate_recomputed": objective_success_count / len(rows),
            "all_artifact_success_rate_recomputed": all_success_count / len(rows),
            "mean_total_cost": sum(costs) / len(costs),
            "action_counts": dict(sorted(action_counts.items())),
            "artifact_outcomes": {
                artifact_id: {
                    "runs": counts["runs"],
                    "initially_valid": counts["initially_valid"],
                    "finally_valid": counts["finally_valid"],
                    "finally_invalid": counts["finally_invalid"],
                    "final_valid_rate": counts["finally_valid"] / counts["runs"],
                    "actions": dict(sorted(action_by_artifact[artifact_id].items())),
                }
                for artifact_id, counts in sorted(artifact_counts.items())
            },
        }

    common_keys = set.intersection(*(
        set(signatures_by_scope[scope]) for scope in EXPECTED_SCOPES
    ))
    key_sets_match = all(
        set(signatures_by_scope[scope]) == common_keys for scope in EXPECTED_SCOPES
    )
    action_comparisons = {}
    if key_sets_match:
        for left, right in (
            ("TASK_ONLY", "CRITICAL_SCOPE"),
            ("CRITICAL_SCOPE", "FULL_RESTORATION"),
        ):
            equal = sum(
                signatures_by_scope[left][key] == signatures_by_scope[right][key]
                for key in common_keys
            )
            action_comparisons[f"{left}__vs__{right}"] = {
                "matched_runs": len(common_keys),
                "identical_complete_action_plans": equal,
                "different_complete_action_plans": len(common_keys) - equal,
                "identical_action_plan_rate": equal / len(common_keys),
            }

    return {
        "record_count": len(records),
        "scope_key_sets_match": key_sets_match,
        "matched_execution_keys": len(common_keys),
        "scopes": summaries,
        "paired_action_plan_comparisons": action_comparisons,
        "interpretation_note": (
            "Synthetic evaluator-side audit only. Equal aggregate cost does not imply "
            "identical action plans; inspect paired_action_plan_comparisons. "
            "Artifact validity and action counts are descriptive for this benchmark run."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_executions", type=Path)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    report = audit(_load_records(args.raw_executions))
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(rendered, end="")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(f"Audit report: {args.output}")


if __name__ == "__main__":
    main()
