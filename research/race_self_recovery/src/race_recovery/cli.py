"""CLI with read-only model check and protocol-gated live inference."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import uuid

from .budget import ResourceBudget
from .dataset import iter_task_records
from .diagnosis import diagnose
from .detector import detect_failures
from .failure_injection import inject_failure
from .journal import ExecutionJournal, analyze_journal
from .ollama import LocalQwenClient
from .orchestrator import TaskExecutionFailure, run_multi_agent_task
from .policy import select_recovery_plan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="race-recovery")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check-model", help="Read-only local Ollama/Qwen identity check.")
    check.add_argument("--config", default="configs/qwen_local.json")
    inspect = sub.add_parser("inspect-journal", help="Read-only analysis of an execution journal.")
    inspect.add_argument("path")
    summarize = sub.add_parser("summarize-assurance", help="Read-only assurance metrics from a persisted run manifest and trial artifacts.")
    summarize.add_argument("manifest", help="Path to the run manifest.json created by the artifact store.")
    summarize_trials = sub.add_parser("summarize-trials", help="Read-only task-success and paired C3/C4 summaries from trial outcome artifacts.")
    summarize_trials.add_argument("manifest", help="Path to the run manifest.json created by the artifact store.")
    preflight = sub.add_parser("preflight", help="Offline protocol completeness check; never runs inference.")
    preflight.add_argument("--experiment-config", default="configs/experiment_draft.json")
    preflight.add_argument("--config", default="configs/qwen_local.json")
    preflight.add_argument("--task-manifest", required=True)
    run = sub.add_parser("run", help="Run Qwen multi-agent execution and produce recovery recommendations.")
    run.add_argument("--config", default="configs/qwen_local.json")
    run.add_argument("--experiment-config", default="configs/experiment_draft.json")
    run.add_argument("--tasks", required=True)
    run.add_argument("--output", default="data/runs")
    run.add_argument("--agents", type=int, default=3)
    run.add_argument("--inject-scenario", choices=["tool_timeout", "unknown_tool_outcome", "handoff_loss", "aggregation_error", "stalled_agent", "agent_disagreement"])
    run.add_argument("--confirm-live-inference", action="store_true")
    return parser


def _make_budget(protocol: dict, max_calls: int) -> ResourceBudget:
    return ResourceBudget(
        max_calls=max_calls,
        input_tokens_per_call=protocol["max_input_tokens_per_call"],
        output_tokens_per_call=protocol["max_output_tokens_per_call"],
        max_total_input_tokens=protocol["max_total_input_tokens_per_task"],
        max_total_output_tokens=protocol["max_total_output_tokens_per_task"],
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "inspect-journal":
            print(json.dumps(analyze_journal(args.path), indent=2))
            return 0
        if args.command == "summarize-assurance":
            from .assurance_artifacts import summarize_run_assurance
            print(json.dumps(summarize_run_assurance(args.manifest), indent=2))
            return 0
        if args.command == "summarize-trials":
            from .trial_outcome_artifacts import summarize_run_trials
            print(json.dumps(summarize_run_trials(args.manifest), indent=2))
            return 0
        if args.command == "preflight":
            from .preflight import validate_preflight_files
            result = validate_preflight_files(
                args.experiment_config, args.config, args.task_manifest
            )
            print(json.dumps(result, indent=2))
            return 0 if result["status"] == "READY_FOR_HUMAN_REVIEW" else 2
        client = LocalQwenClient.from_file(args.config)
        if args.command == "check-model":
            print(json.dumps(client.verify_model(), indent=2))
            return 0
        if not args.confirm_live_inference:
            raise SystemExit("Refusing live inference without --confirm-live-inference.")
        protocol = json.loads(Path(args.experiment_config).read_text(encoding="utf-8"))
        if protocol.get("protocol_status") != "APPROVED":
            raise SystemExit("Experiment config is not APPROVED. Freeze the protocol and obtain explicit approval first.")
        if protocol.get("model_provider") != "ollama_local" or protocol.get("model") != "qwen3.5:9b":
            raise SystemExit("Only the pinned local Qwen model is permitted in this branch.")
        if protocol.get("expected_model_digest") != client.config.get("expected_model_digest"):
            raise SystemExit("Experiment protocol and local Qwen config model digests do not match.")
        if protocol.get("agent_count") != args.agents:
            raise SystemExit("CLI agent count must match the frozen protocol.")
        if protocol.get("max_input_tokens_per_call") != client.config.get("max_input_tokens_per_call") or protocol.get("max_output_tokens_per_call") != client.config.get("max_output_tokens"):
            raise SystemExit("Experiment protocol and Qwen per-call token limits do not match.")
        max_calls = protocol.get("max_model_calls_per_task")
        max_tasks = protocol.get("max_tasks")
        replicates = protocol.get("replicates_per_task")
        if type(max_calls) is not int or max_calls != args.agents + 1:
            raise SystemExit("Approved max_model_calls_per_task must equal agent_count + 1.")
        if type(max_tasks) is not int or max_tasks < 1 or type(replicates) is not int or replicates < 1:
            raise SystemExit("Approved protocol must specify positive task and replicate limits.")
        if type(protocol.get("max_total_input_tokens_per_task")) is not int or type(protocol.get("max_total_output_tokens_per_task")) is not int:
            raise SystemExit("Approved protocol must specify integer per-task token ceilings.")
        try:
            _make_budget(protocol, max_calls)
        except (ValueError, RuntimeError) as exc:
            raise SystemExit(f"Resource preflight failed before dispatch: {exc}") from exc

        tasks = list(iter_task_records(args.tasks))
        if len(tasks) < max_tasks:
            raise SystemExit(f"Task file contains {len(tasks)} tasks; approved protocol requires at least {max_tasks}.")
        tasks = tasks[:max_tasks]

        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"race_run_{uuid.uuid4().hex}.jsonl"
        with output_path.open("x", encoding="utf-8") as handle:
            for task in tasks:
                for replicate_index in range(1, replicates + 1):
                    budget = _make_budget(protocol, max_calls)
                    run_id = uuid.uuid4().hex
                    journal_path = output_dir / f"journal_{uuid.uuid4().hex}.jsonl"
                    result = None
                    failure = None
                    with ExecutionJournal(journal_path, run_id=run_id, task_id=task.task_id, replicate=replicate_index) as journal:
                        try:
                            result = run_multi_agent_task(
                                client, task, agent_count=args.agents, budget=budget,
                                journal=journal, run_id=run_id,
                            )
                        except TaskExecutionFailure as exc:
                            failure = exc
                            journal.append("failed_execution_recorded", {
                                "failed_stage": exc.failed_stage,
                                "failed_agent_id": exc.failed_agent_id,
                                "budget": budget.snapshot(),
                            })
                    if failure is not None:
                        failed_record = {
                            "record_type": "failed_execution",
                            "status": "FAILED_OR_UNKNOWN",
                            "task_id": task.task_id,
                            "replicate": replicate_index,
                            "run_id": failure.run_id,
                            "failed_stage": failure.failed_stage,
                            "failed_agent_id": failure.failed_agent_id,
                            "error": str(failure),
                            "agent_outputs": list(failure.agent_outputs),
                            "state": failure.state.model_dump(mode="json"),
                            "usage": {
                                "budget": budget.snapshot(),
                                "actual_input_tokens": budget.actual_input_tokens,
                                "actual_output_tokens": budget.actual_output_tokens,
                            },
                            "journal_path": str(journal_path),
                            "injected_scenario": args.inject_scenario,
                            "retry_attempted": False,
                        }
                        handle.write(json.dumps(failed_record, ensure_ascii=False) + "\n")
                        handle.flush()
                        os.fsync(handle.fileno())
                        raise RuntimeError(f"Task halted after ambiguous Qwen failure; journal preserved at {journal_path}.")
                    assert result is not None
                    state = inject_failure(result.state, args.inject_scenario) if args.inject_scenario else result.state
                    signals = detect_failures(state)
                    decisions = []
                    for signal in signals:
                        diagnosis = diagnose(signal)
                        plan = select_recovery_plan(diagnosis, state)
                        decisions.append({
                            "signal": signal.model_dump(mode="json"),
                            "diagnosis": diagnosis.model_dump(mode="json"),
                            "plan": plan.model_dump(mode="json"),
                        })
                    usage = {
                        "input_tokens": budget.actual_input_tokens,
                        "output_tokens": budget.actual_output_tokens,
                        "successfully_traced_input_tokens": result.input_tokens,
                        "successfully_traced_output_tokens": result.output_tokens,
                        "budget": budget.snapshot(),
                    }
                    record = {
                        "record_type": "completed_execution",
                        "task_id": task.task_id,
                        "replicate": replicate_index,
                        "run_id": result.run_id,
                        "agent_outputs": list(result.agent_outputs),
                        "final_output": result.final_output,
                        "state": state.model_dump(mode="json"),
                        "failure_decisions": decisions,
                        "usage": usage,
                        "resource_overrun": False,
                        "injected_scenario": args.inject_scenario,
                        "journal_path": str(journal_path),
                        "note": "Recovery plans are recommendations only until a benchmark-specific RecoveryAdapter is implemented and validated.",
                    }
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
        print(json.dumps({"output": str(output_path), "tasks": len(tasks), "replicates_per_task": replicates, "status": "completed"}))
        return 0
    except SystemExit:
        raise
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
