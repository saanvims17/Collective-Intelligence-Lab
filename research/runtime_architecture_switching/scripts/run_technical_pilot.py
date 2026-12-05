"""Configuration-driven MuSiQue technical pilot.

Default mode is offline validation only. Live model execution requires an
explicitly approved configuration, verified provider-side spend controls, and
the --execute-live --confirm-live-execution flags.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent import FourConditionRunner, OpenAIC1StepExecutor, OpenAICentralAggregator  # noqa: E402
from agent.openai_executor import DEVELOPER_INSTRUCTIONS  # noqa: E402
from agent.openai_aggregator import AGGREGATOR_INSTRUCTIONS  # noqa: E402
from benchmark.musique import parse_musique_record  # noqa: E402
from benchmark.musique_checkpoint import run_musique_example_to_checkpoint  # noqa: E402
from benchmark.musique_predictions import (  # noqa: E402
    MuSiQuePrediction,
    write_musique_predictions,
)
from budget import BudgetGuard, load_budget_policy  # noqa: E402
from checkpoint.manager import calculate_checkpoint_hash  # noqa: E402
from agent.c1 import C1Agent  # noqa: E402
from persistence import ExperimentLedger  # noqa: E402
from runtime_env import load_project_env  # noqa: E402


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError(f"Expected a JSON object in {path}.")
    return payload


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_config_and_manifest(
    *,
    config_path: Path,
    budget_path: Path,
    manifest_path: Path,
    dataset_path: Path,
) -> tuple[dict, dict, list[tuple[object, dict]]]:
    """Validate all offline inputs; this function makes no API requests."""
    config = load_json(config_path)
    budget_config = load_json(budget_path)
    manifest = load_json(manifest_path)

    _require(config.get("config_id") == "technical_pilot_v2", "Unexpected pilot config_id.")
    _require(config.get("status") in {
        "draft_pending_review_and_live_execution_approval",
        "approved_for_live_execution",
    }, "Unexpected pilot configuration status.")
    _require(dataset_path.is_file(), f"Dataset file not found: {dataset_path}")
    _require(manifest_path.is_file(), f"Manifest file not found: {manifest_path}")

    benchmark = config["benchmark"]
    _require(manifest.get("dataset") == "MuSiQue-Ans", "Manifest dataset mismatch.")
    _require(manifest.get("split") == benchmark.get("split"), "Manifest split mismatch.")
    _require(manifest.get("seed") == benchmark.get("sampling_seed"), "Sampling seed mismatch.")
    _require(manifest.get("sample_size") == benchmark.get("sample_size"), "Sample size mismatch.")
    _require(
        sha256_file(dataset_path) == benchmark.get("dataset_sha256", manifest.get("dataset_sha256")),
        "Dataset SHA-256 does not match the pilot manifest/config.",
    )
    _require(
        manifest.get("dataset_sha256") == sha256_file(dataset_path),
        "Manifest dataset SHA-256 does not match the local dataset.",
    )
    _require(
        sha256_file(manifest_path) == benchmark.get("manifest_sha256"),
        "Manifest SHA-256 does not match technical_pilot_v2.json.",
    )

    tasks = manifest.get("tasks")
    _require(isinstance(tasks, list) and len(tasks) == benchmark["sample_size"],
             "Manifest task list has the wrong size.")
    task_ids = [item.get("task_id") for item in tasks]
    _require(all(isinstance(item, str) and item for item in task_ids),
             "Manifest contains an invalid task ID.")
    _require(len(task_ids) == len(set(task_ids)), "Manifest task IDs are not unique.")

    strata = {str(item["hop_count"]): item["task_id"] for item in tasks}
    configured_strata = {str(k).replace("-hop", ""): v for k, v in benchmark["strata"].items()}
    _require(strata == configured_strata, "Manifest hop-stratum task IDs differ from config.")

    selected = {}
    wanted = set(task_ids)
    with dataset_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            task_id = record.get("id")
            if task_id not in wanted:
                continue
            entry = next(item for item in tasks if item["task_id"] == task_id)
            hop_count = len(record.get("question_decomposition", []))
            _require(line_number == entry["source_line"],
                     f"Source line mismatch for manifest task {task_id}.")
            _require(hop_count == entry["hop_count"],
                     f"Hop count mismatch for manifest task {task_id}.")
            _require(record.get("answerable") is True,
                     f"Pilot task {task_id} is not answerable in MuSiQue-Ans.")
            selected[task_id] = (parse_musique_record(record, line_number=line_number), record)

    _require(set(selected) == wanted, "One or more manifest task IDs are absent from the dataset.")

    model = config["model"]
    _require(model.get("provider") == "OpenAI", "Unsupported provider.")
    _require(model.get("model_id") in budget_config.get("models", {}),
             "Pilot model has no matching budget price entry.")
    _require(model.get("reasoning_effort") in {"none", "low", "medium", "high", "xhigh", "max"},
             "Reasoning effort must be explicit and supported by GPT-6 Luna.")
    _require(model.get("temperature") is None and model.get("top_p") is None,
             "Do not set temperature/top_p with non-none reasoning effort.")

    execution = config["execution"]
    _require(execution.get("tasks") == benchmark["sample_size"],
             "Execution task count differs from benchmark sample size.")
    _require(execution.get("conditions") == ["A_continue", "B_restart", "C_resume", "D_switch"],
             "Unexpected experimental condition order.")
    _require(execution.get("execution_order") == ["A", "B", "C", "D"],
             "Unexpected pilot execution order.")
    _require(execution.get("execution_order_randomized") is False,
             "Technical pilot execution order differs from the draft protocol.")
    _require(execution.get("retry_policy") == "max_retries=0; no automatic retries",
             "Retry policy differs from the implemented SDK configuration.")
    _require(execution.get("timeout_seconds") == 60,
             "Timeout differs from the implemented SDK configuration.")
    _require(config.get("checkpoint", {}).get("checkpoint_after_steps") == 1,
             "Technical pilot must checkpoint after exactly one initial C1 step.")
    steps = execution.get("post_checkpoint_steps_per_d_agent")
    _require(steps == 1, "Technical pilot requires exactly one post-checkpoint step per D agent.")
    calls_per_condition = 3 * steps + 1
    _require(execution.get("post_checkpoint_generation_calls_per_condition") == calls_per_condition,
             "C/D post-checkpoint call count does not match 3s+1.")
    expected_breakdown = {
        "initial_c1_checkpoint_generation": 1,
        "A_continue": 1,
        "B_restart": 1,
        "C_resume": calls_per_condition,
        "D_agents": 3 * steps,
        "D_aggregator": 1,
        "total": 1 + 1 + 1 + calls_per_condition + (3 * steps) + 1,
    }
    _require(execution.get("generation_call_breakdown_per_task") == expected_breakdown,
             "Per-task generation call breakdown is inconsistent.")
    _require(execution.get("generation_calls_per_task") == expected_breakdown["total"],
             "generation_calls_per_task is inconsistent.")
    _require(execution.get("total_generation_calls") ==
             expected_breakdown["total"] * benchmark["sample_size"],
             "total_generation_calls is inconsistent.")

    _require(execution.get("max_output_tokens_per_call", 0) >= 16,
             "Output token cap is below the API minimum.")
    _require(execution.get("max_input_tokens_per_call", 0) > 0,
             "Input token cap must be positive.")
    expected_input_ceiling = execution["max_input_tokens_per_call"] * calls_per_condition
    expected_output_ceiling = execution["max_output_tokens_per_call"] * calls_per_condition
    _require(execution.get("condition_input_token_ceiling") == expected_input_ceiling,
             "C/D input-token ceilings do not match the per-call allowance.")
    _require(execution.get("condition_output_token_ceiling") == expected_output_ceiling,
             "C/D output-token ceilings do not match the per-call allowance.")

    pricing = budget_config["models"][model["model_id"]]
    _require(
        math.isclose(float(pricing["input_usd_per_million"]),
                     float(config["budget"]["input_usd_per_million"])),
        "Pilot input pricing differs from configs/budget.json.",
    )
    _require(
        math.isclose(float(pricing["output_usd_per_million"]),
                     float(config["budget"]["output_usd_per_million"])),
        "Pilot output pricing differs from configs/budget.json.",
    )
    _require(budget_config["total_budget_inr"] == config["budget"]["total_budget_inr"],
             "Total budget differs between pilot and budget config.")
    _require(budget_config["contingency_inr"] == config["budget"]["protected_contingency_inr"],
             "Protected contingency differs between pilot and budget config.")
    _require(budget_config["usd_to_inr"] == config["budget"]["usd_to_inr_assumption"],
             "USD/INR assumption differs between pilot and budget config.")
    _require(
        budget_config["total_budget_inr"] - budget_config["contingency_inr"]
        == config["budget"]["experiment_ceiling_inr"],
        "Experiment ceiling does not preserve the configured contingency.",
    )

    per_call_usd = (
        execution["max_input_tokens_per_call"] * pricing["input_usd_per_million"]
        + execution["max_output_tokens_per_call"] * pricing["output_usd_per_million"]
    ) / 1_000_000
    total_reserved_usd = per_call_usd * execution["total_generation_calls"]
    total_reserved_inr = total_reserved_usd * budget_config["usd_to_inr"]
    _require(math.isclose(total_reserved_usd, config["budget"]["maximum_reserved_cost_usd"],
                          rel_tol=0, abs_tol=1e-10),
             "Maximum reserved USD estimate is stale.")
    _require(math.isclose(total_reserved_inr, config["budget"]["maximum_reserved_cost_inr"],
                          rel_tol=0, abs_tol=1e-8),
             "Maximum reserved INR estimate is stale.")
    _require(total_reserved_inr <= config["budget"]["experiment_ceiling_inr"],
             "Maximum reserved pilot cost exceeds the experiment spending ceiling.")

    prompt_hashes = config["prompts"]
    _require(hashlib.sha256(DEVELOPER_INSTRUCTIONS.encode("utf-8")).hexdigest()
             == prompt_hashes["c1_developer_instructions_sha256"],
             "C1 developer prompt hash differs from the frozen config.")
    _require(hashlib.sha256(AGGREGATOR_INSTRUCTIONS.encode("utf-8")).hexdigest()
             == prompt_hashes["aggregator_instructions_sha256"],
             "Aggregator prompt hash differs from the frozen config.")

    storage = model.get("response_storage", {})
    _require(storage.get("initial_c1_and_branch_agents") is True and
             storage.get("d_aggregator") is False,
             "Response storage settings differ from adapter behavior.")

    expected_code_commit = config.get("source_control", {}).get("code_commit")
    if expected_code_commit:
        ancestry = subprocess.run(
            ["git", "merge-base", "--is-ancestor", expected_code_commit, "HEAD"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        _require(ancestry.returncode == 0,
                 "Configured source-control commit is not an ancestor of the current HEAD.")

    return config, manifest, [selected[item] for item in task_ids]


def _prediction(task_id: str, state: object) -> MuSiQuePrediction:
    answer = getattr(state, "provisional_answer", None) or ""
    evidence_ids = getattr(state, "supporting_evidence", ())
    support_indices = []
    for source_id in evidence_ids:
        if not isinstance(source_id, str) or not source_id.startswith("P"):
            raise ValueError(f"Unexpected MuSiQue evidence source ID: {source_id!r}")
        suffix = source_id[1:]
        if not suffix.isdigit():
            raise ValueError(f"Non-numeric MuSiQue paragraph source ID: {source_id!r}")
        support_indices.append(int(suffix))
    # This pilot samples only the answerable MuSiQue-Ans split.
    return MuSiQuePrediction(
        task_id=task_id,
        predicted_answer=answer,
        predicted_support_indices=tuple(support_indices),
        predicted_answerable=True,
    )


def _evaluate_predictions(
    *,
    prediction_path: Path,
    gold_records: list[dict],
    official_repo: Path,
) -> dict:
    evaluator = official_repo / "evaluate_v1.0.py"
    metrics_dir = official_repo / "metrics"
    if not evaluator.is_file() or not metrics_dir.is_dir():
        raise FileNotFoundError(
            "Official evaluator repo must contain evaluate_v1.0.py and metrics/."
        )
    with tempfile.TemporaryDirectory(prefix="musique-pilot-eval-") as temp:
        gold_path = Path(temp) / "gold_subset.jsonl"
        gold_path.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in gold_records),
            encoding="utf-8",
        )
        completed = subprocess.run(
            [sys.executable, str(evaluator), str(prediction_path), str(gold_path)],
            cwd=official_repo,
            capture_output=True,
            text=True,
            check=True,
        )
    metrics = json.loads(completed.stdout)
    return metrics


def execute_live_pilot(
    *,
    config: dict,
    config_path: Path,
    budget_path: Path,
    manifest_path: Path,
    dataset_path: Path,
    selected: list[tuple[object, dict]],
    official_repo: Path | None,
) -> Path:
    live = config.get("live_execution", {})
    if (
        config.get("status") != "approved_for_live_execution"
        or live.get("approved") is not True
        or live.get("provider_side_spend_limit_verified") is not True
        or live.get("generation_calls_made") != 0
    ):
        raise SystemExit(
            "LIVE EXECUTION BLOCKED: config status, explicit approval, and "
            "provider-side spend-limit verification must all be approved."
        )
    load_project_env()
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("OPENAI_API_KEY is missing; no API request was made.")
    git_status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    if git_status.strip():
        raise SystemExit("LIVE EXECUTION BLOCKED: commit or discard all local changes first.")

    # A persistent one-shot lock prevents an accidental second execution of
    # this three-task technical pilot after the first live launch.
    lock_path = PROJECT_ROOT / "results" / "technical_pilot_v2" / "LIVE_EXECUTION_STARTED"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise SystemExit(
            f"Live pilot lock already exists at {lock_path}; inspect prior execution before retrying."
        ) from exc
    with os.fdopen(descriptor, "w", encoding="utf-8") as lock:
        lock.write(datetime.now(timezone.utc).isoformat() + "\n")

    model = config["model"]["model_id"]
    reasoning_effort = config["model"]["reasoning_effort"]
    execution = config["execution"]
    max_input = execution["max_input_tokens_per_call"]
    max_output = execution["max_output_tokens_per_call"]
    policy = load_budget_policy(budget_path)
    budget_guard = BudgetGuard(policy)
    ledger = ExperimentLedger(PROJECT_ROOT / "data" / "technical_pilot_v2.sqlite3")
    c1_agent = C1Agent(checkpoint_directory=PROJECT_ROOT / "data" / "checkpoints")
    batch_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid4().hex[:8]
    output_dir = PROJECT_ROOT / "results" / "technical_pilot_v2" / batch_id
    output_dir.mkdir(parents=True, exist_ok=False)

    a_predictions = []
    b_predictions = []
    c_predictions = []
    d_predictions = []
    d_agent_predictions = {"D1": [], "D2": [], "D3": []}
    gold_records = []
    run_ids = []
    checkpoint_hashes = []

    for example, gold_record in selected:
        run_id = f"pilotv2_{uuid4().hex}"
        checkpoint_id = f"CK_{uuid4().hex}"
        initial_executor = OpenAIC1StepExecutor(
            model=model,
            max_output_tokens=max_output,
            max_input_tokens_per_call=max_input,
            reasoning_effort=reasoning_effort,
            budget_guard=budget_guard,
            budget_stage="initial_c1",
        )
        checkpoint, checkpoint_path = run_musique_example_to_checkpoint(
            example,
            c1_agent=c1_agent,
            step_executor=initial_executor,
            checkpoint_id=checkpoint_id,
            checkpoint_after_steps=config["checkpoint"]["checkpoint_after_steps"],
            model_id=model,
            model_version=model,
            prompt_version=config["prompts"]["c1_developer_instructions_sha256"],
            failure_ledger=ledger,
            run_id=run_id,
        )
        checkpoint_hashes.append(calculate_checkpoint_hash(checkpoint))

        runner = FourConditionRunner(
            executor_factory=lambda: OpenAIC1StepExecutor(
                model=model,
                max_output_tokens=max_output,
                max_input_tokens_per_call=max_input,
                reasoning_effort=reasoning_effort,
                budget_guard=budget_guard,
            ),
            aggregator=OpenAICentralAggregator(
                model=model,
                max_output_tokens=max_output,
                max_input_tokens_per_call=max_input,
                reasoning_effort=reasoning_effort,
                budget_guard=budget_guard,
            ),
            post_checkpoint_steps=execution["post_checkpoint_steps_per_d_agent"],
        )
        run_config = {
            "pilot_config_id": config["config_id"],
            "pilot_config_sha256": sha256_file(config_path),
            "source_commit": subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT,
                capture_output=True, text=True, check=True
            ).stdout.strip(),
            "manifest_sha256": sha256_file(manifest_path),
            "dataset_sha256": sha256_file(dataset_path),
            "model_id": model,
            "reasoning_effort": reasoning_effort,
            "max_input_tokens_per_call": max_input,
            "max_output_tokens_per_call": max_output,
            "checkpoint_after_steps": config["checkpoint"]["checkpoint_after_steps"],
            "post_checkpoint_steps_per_d_agent": execution["post_checkpoint_steps_per_d_agent"],
            "full_pilot_config": config,
            "checkpoint_path": str(checkpoint_path),
        }
        _, result = runner.run_and_persist(
            checkpoint=checkpoint,
            original_executor=initial_executor,
            ledger=ledger,
            run_id=run_id,
            config=run_config,
        )
        if (
            result.condition_c.steps != 3 * execution["post_checkpoint_steps_per_d_agent"] + 1
            or tuple(agent.steps for agent in result.condition_d_agents)
            != (execution["post_checkpoint_steps_per_d_agent"],) * 3
            or result.condition_d_aggregation.request_metrics is None
        ):
            raise RuntimeError("Completed run does not match the configured C/D call allocation.")

        persisted_run = ledger.get_run(run_id)
        if persisted_run is None:
            raise RuntimeError("Experiment ledger did not return the persisted pilot run.")
        persisted_config = persisted_run["config"]
        initial_generation_attempts = sum(
            item.get("phase") == "generation"
            for item in persisted_config.get("initial_request_attempts", [])
        )
        branch_attempts = persisted_config.get("request_attempts", {})
        post_checkpoint_generation_attempts = sum(
            item.get("phase") == "generation"
            for attempts in branch_attempts.values()
            for item in attempts
        )
        expected_total_attempts = execution["generation_calls_per_task"]
        if initial_generation_attempts + post_checkpoint_generation_attempts != expected_total_attempts:
            raise RuntimeError("Persisted generation-attempt count differs from the pilot protocol.")

        condition_pools = persisted_config.get("condition_token_budgets", {})
        expected_calls = 3 * execution["post_checkpoint_steps_per_d_agent"] + 1
        for condition in ("C", "D"):
            snapshot = condition_pools.get(condition, {})
            if (
                snapshot.get("completed_calls") != expected_calls
                or snapshot.get("pending_calls") != 0
                or snapshot.get("halted") is not False
                or snapshot.get("input_token_limit") != execution["condition_input_token_ceiling"]
                or snapshot.get("output_token_limit") != execution["condition_output_token_ceiling"]
            ):
                raise RuntimeError(f"Persisted condition-{condition} token pool failed protocol validation.")

        a_predictions.append(_prediction(example.task_id, result.condition_a.state))
        b_predictions.append(_prediction(example.task_id, result.condition_b.state))
        c_predictions.append(_prediction(example.task_id, result.condition_c.state))
        d_predictions.append(_prediction(example.task_id, result.condition_d.state))
        for agent_result in result.condition_d_agents:
            d_agent_predictions[agent_result.agent_id].append(
                _prediction(example.task_id, agent_result.state)
            )
        gold_records.append(gold_record)
        run_ids.append(run_id)

    expected_generation_calls = config["execution"]["total_generation_calls"]
    global_budget_snapshot = budget_guard.snapshot()
    if (
        global_budget_snapshot["completed_calls"] != expected_generation_calls
        or global_budget_snapshot["pending_reservations"] != 0
        or global_budget_snapshot["halted"] is not False
    ):
        raise RuntimeError(
            "Global spend-guard receipts do not reconcile with the configured "
            "generation-call total; inspect the ledger and retained reservations."
        )

    expected_ids = [example.task_id for example, _ in selected]
    prediction_sets = {
        "A_continue": a_predictions,
        "B_restart": b_predictions,
        "C_resume": c_predictions,
        "D_switch": d_predictions,
        "D1": d_agent_predictions["D1"],
        "D2": d_agent_predictions["D2"],
        "D3": d_agent_predictions["D3"],
    }
    prediction_paths = {}
    for condition, predictions in prediction_sets.items():
        prediction_path = output_dir / f"predictions_{condition}.jsonl"
        write_musique_predictions(
            predictions, prediction_path, expected_task_ids=expected_ids
        )
        prediction_paths[condition] = str(prediction_path)

    summary = {
        "config_id": config["config_id"],
        "batch_id": batch_id,
        "run_ids": run_ids,
        "task_ids": expected_ids,
        "checkpoint_sha256": checkpoint_hashes,
        "model_id": model,
        "reasoning_effort": reasoning_effort,
        "source_commit": subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT,
            capture_output=True, text=True, check=True
        ).stdout.strip(),
        "predictions": prediction_paths,
        "budget_snapshot": budget_guard.snapshot(),
        "budget_audit": budget_guard.audit_snapshot(),
        "live_generation_calls": budget_guard.snapshot()["completed_calls"],
    }
    if official_repo is not None:
        summary["official_evaluation"] = {
            condition: _evaluate_predictions(
                prediction_path=Path(prediction_paths[condition]),
                gold_records=gold_records,
                official_repo=official_repo,
            )
            for condition in prediction_sets
        }
    summary_path = output_dir / "pilot_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate or execute the versioned MuSiQue technical feasibility pilot."
    )
    parser.add_argument("--config", type=Path,
                        default=PROJECT_ROOT / "configs" / "technical_pilot_v2.json")
    parser.add_argument("--budget", type=Path,
                        default=PROJECT_ROOT / "configs" / "budget.json")
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--dataset", type=Path, required=True,
                        help="Local musique_ans_v1.0_dev.jsonl path.")
    parser.add_argument("--official-evaluator-repo", type=Path, default=None)
    parser.add_argument("--execute-live", action="store_true",
                        help="Request live execution; blocked unless config and approval gates are satisfied.")
    parser.add_argument("--confirm-live-execution", action="store_true",
                        help="Explicit second confirmation required for live model calls.")
    args = parser.parse_args()

    config = load_json(args.config)
    manifest_path = args.manifest or PROJECT_ROOT / config["benchmark"]["manifest_path"]
    config, manifest, selected = validate_config_and_manifest(
        config_path=args.config,
        budget_path=args.budget,
        manifest_path=manifest_path,
        dataset_path=args.dataset,
    )
    print("OFFLINE PILOT CONFIGURATION VALIDATION: PASSED")
    print(f"Config: {config['config_id']}")
    print(f"Manifest tasks: {len(selected)} (seed {manifest['seed']})")
    print(f"Model: {config['model']['model_id']}")
    print(f"Reasoning effort: {config['model']['reasoning_effort']}")
    print(f"Calls per task: {config['execution']['generation_calls_per_task']}")
    print(f"Planned generation calls: {config['execution']['total_generation_calls']}")
    print(f"Max reserved cost: ₹{config['budget']['maximum_reserved_cost_inr']:.2f}")
    print("No API client was created and no network/API request was made.")

    if not args.execute_live:
        if args.confirm_live_execution:
            raise SystemExit("--confirm-live-execution requires --execute-live.")
        print("Validation-only mode; live execution was not requested.")
        return
    if not args.confirm_live_execution:
        raise SystemExit(
            "LIVE EXECUTION BLOCKED: pass --confirm-live-execution after explicit approval."
        )
    output_dir = execute_live_pilot(
        config=config,
        config_path=args.config,
        budget_path=args.budget,
        manifest_path=manifest_path,
        dataset_path=args.dataset,
        selected=selected,
        official_repo=(
            args.official_evaluator_repo.resolve()
            if args.official_evaluator_repo is not None
            else None
        ),
    )
    print(f"Technical pilot completed. Outputs: {output_dir}")


if __name__ == "__main__":
    main()
