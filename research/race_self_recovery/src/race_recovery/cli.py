"""CLI with read-only model check and explicit live-inference gate."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .dataset import iter_task_records
from .diagnosis import diagnose
from .detector import detect_failures
from .failure_injection import inject_failure
from .ollama import LocalQwenClient
from .orchestrator import run_multi_agent_task
from .policy import select_recovery_plan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="race-recovery")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check-model", help="Read-only local Ollama/Qwen identity check.")
    check.add_argument("--config", default="configs/qwen_local.json")
    run = sub.add_parser("run", help="Run Qwen multi-agent execution and produce recovery recommendations.")
    run.add_argument("--config", default="configs/qwen_local.json")
    run.add_argument("--tasks", required=True)
    run.add_argument("--output", default="data/runs")
    run.add_argument("--agents", type=int, default=3)
    run.add_argument("--inject-scenario", choices=["tool_timeout", "unknown_tool_outcome", "handoff_loss", "aggregation_error", "stalled_agent", "agent_disagreement"])
    run.add_argument("--confirm-live-inference", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        client = LocalQwenClient.from_file(args.config)
        if args.command == "check-model":
            print(json.dumps(client.verify_model(), indent=2))
            return 0
        if not args.confirm_live_inference:
            raise SystemExit("Refusing live inference without --confirm-live-inference.")
        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "race_run.jsonl"
        if output_path.exists():
            raise FileExistsError(f"Refusing to overwrite existing run artifact: {output_path}")
        with output_path.open("x", encoding="utf-8") as handle:
            for task in iter_task_records(args.tasks):
                result = run_multi_agent_task(client, task, agent_count=args.agents)
                state = inject_failure(result.state, args.inject_scenario) if args.inject_scenario else result.state
                signals = detect_failures(state)
                decisions = []
                for signal in signals:
                    diagnosis = diagnose(signal)
                    plan = select_recovery_plan(diagnosis, state)
                    decisions.append({"signal": signal.model_dump(mode="json"), "diagnosis": diagnosis.model_dump(mode="json"), "plan": plan.model_dump(mode="json")})
                record = {
                    "task_id": task.task_id, "run_id": result.run_id,
                    "agent_outputs": list(result.agent_outputs), "final_output": result.final_output,
                    "state": state.model_dump(mode="json"), "failure_decisions": decisions,
                    "usage": {"input_tokens": result.input_tokens, "output_tokens": result.output_tokens},
                    "injected_scenario": args.inject_scenario,
                    "note": "Recovery plans are recommendations only until a benchmark-specific RecoveryAdapter is implemented and validated."
                }
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                handle.flush()
        print(json.dumps({"output": str(output_path), "status": "completed"}))
        return 0
    except SystemExit:
        raise
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
