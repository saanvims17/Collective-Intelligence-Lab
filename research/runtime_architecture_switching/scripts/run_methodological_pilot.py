"""Dedicated fail-closed launcher for the 24-task MuSiQue methodological pilot.

Preflight-only mode verifies frozen inputs and local runtime without generation.
Live execution requires both --execute and the separately reviewed local
authorization artifact. This is not the three-task technical pilot.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
from urllib.request import Request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.c1 import C1Agent
from agent.live_authorization import LiveInferenceAuthorization
from agent.methodological_runner import (
    EXPECTED_MODEL_DIGEST,
    EXPECTED_MODEL_ID,
    MethodologicalCDRunner,
    methodological_pilot_ollama_config,
)
from agent.ollama_aggregator import (
    OLLAMA_AGGREGATOR_INSTRUCTIONS,
    OLLAMA_AGGREGATION_SCHEMA,
    OllamaCentralAggregator,
)
from agent.ollama_client import OllamaChatClient, open_local_url
from agent.ollama_executor import (
    OLLAMA_C1_INSTRUCTIONS,
    OLLAMA_C1_JSON_SCHEMA,
    OllamaC1StepExecutor,
)
from agent.request_size_audit import audit_initial_checkpoint_requests
from benchmark.musique import parse_musique_record
from checkpoint.manager import calculate_checkpoint_hash
from checkpoint.schema import Checkpoint
from run_methodological_offline_rehearsal import (
    EXPECTED_DATASET_SHA256,
    EXPECTED_MANIFEST_SHA256,
    EXPECTED_SCHEDULE_SHA256,
    load_and_validate,
    sha256,
)

EXPECTED_OLLAMA_VERSION = "0.40.25"
EXPECTED_CLI = Path("/usr/local/bin/ollama")
EXPECTED_DATASET_DEFAULT = Path(
    "/Users/matadasaanvi/Desktop/CIL/datasets/musique-official/data/musique_ans_v1.0_dev.jsonl"
)
EXPECTED_AUTH_DEFAULT = PROJECT_ROOT / "configs" / "methodological_pilot_approval.json"
PROMPT_FINGERPRINT = hashlib.sha256(
    json.dumps(
        {
            "c1_instructions": OLLAMA_C1_INSTRUCTIONS,
            "c1_schema": OLLAMA_C1_JSON_SCHEMA,
            "aggregator_instructions": OLLAMA_AGGREGATOR_INSTRUCTIONS,
            "aggregator_schema": OLLAMA_AGGREGATION_SCHEMA,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
).hexdigest()
PROMPT_VERSION = f"sha256:{PROMPT_FINGERPRINT}"


def _read_server_version(config) -> str:
    request = Request(
        config.base_url.rstrip("/") + "/api/version",
        headers={"Accept": "application/json"},
        method="GET",
    )
    with open_local_url(request, timeout=config.timeout_seconds) as response:
        payload = json.loads(response.read().decode("utf-8"))
    version = payload.get("version") if isinstance(payload, dict) else None
    if not isinstance(version, str):
        raise RuntimeError("Ollama /api/version did not return a version string.")
    return version


def _verify_local_runtime(config) -> dict:
    if config.base_url != "http://localhost:11434":
        raise PermissionError("The frozen pilot permits only http://localhost:11434.")
    if config.model != EXPECTED_MODEL_ID or config.expected_model_digest != EXPECTED_MODEL_DIGEST:
        raise PermissionError("Configured model identity differs from the frozen Qwen identity.")
    if (
        config.num_ctx != 4096
        or config.max_input_tokens_per_call != 3072
        or config.max_output_tokens != 512
        or config.max_preflight_request_bytes_per_call != 16384
        or config.max_request_bytes_per_call != 16384
        or config.temperature != 0
        or config.think is not False
        or config.keep_alive != "5m"
        or config.timeout_seconds != 120
    ):
        raise PermissionError("Local Ollama settings differ from the frozen methodological protocol.")

    if not EXPECTED_CLI.is_file() or not os.access(EXPECTED_CLI, os.X_OK):
        raise FileNotFoundError(f"Required pinned Ollama CLI is unavailable: {EXPECTED_CLI}")
    resolved_cli = Path(shutil.which("ollama") or "").resolve()
    if resolved_cli != EXPECTED_CLI.resolve():
        raise PermissionError(
            f"PATH resolves ollama to {resolved_cli}, not the pinned {EXPECTED_CLI}."
        )
    cli_result = subprocess.run(
        [str(EXPECTED_CLI), "--version"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    cli_version_output = (cli_result.stdout + cli_result.stderr).strip()
    if EXPECTED_OLLAMA_VERSION not in cli_version_output:
        raise PermissionError(f"Unexpected Ollama CLI version: {cli_version_output}")

    server_version = _read_server_version(config)
    if server_version != EXPECTED_OLLAMA_VERSION:
        raise PermissionError(
            f"Ollama server version {server_version} != {EXPECTED_OLLAMA_VERSION}."
        )
    client = OllamaChatClient(config)
    digest = client.verify_model_digest()
    if digest != EXPECTED_MODEL_DIGEST:
        raise PermissionError("Local Ollama served a model digest outside the frozen protocol.")

    return {
        "endpoint": config.base_url,
        "cli_path": str(EXPECTED_CLI),
        "cli_version_output": cli_version_output,
        "server_version": server_version,
        "model": config.model,
        "model_digest": digest,
        "num_ctx": config.num_ctx,
        "max_input_tokens_per_call": config.max_input_tokens_per_call,
        "max_output_tokens_per_call": config.max_output_tokens,
        "preflight_request_bytes": config.max_preflight_request_bytes_per_call,
        "hard_request_bytes": config.max_request_bytes_per_call,
        "temperature": config.temperature,
        "think": config.think,
        "keep_alive": config.keep_alive,
        "timeout_seconds": config.timeout_seconds,
    }


def _load_selected_agent_tasks(dataset_path: Path, manifest: dict) -> dict[str, object]:
    wanted = {item["task_id"]: item for item in manifest["tasks"]}
    found: dict[str, object] = {}
    wanted_lines = {item["source_line"]: item for item in manifest["tasks"]}
    with dataset_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if line_number not in wanted_lines:
                continue
            row = json.loads(line)
            selected = wanted_lines[line_number]
            example = parse_musique_record(row, line_number=line_number)
            if example.task_id != selected["task_id"]:
                raise ValueError(
                    f"Manifest source line {line_number} no longer identifies its frozen task."
                )
            hop_count = len(row.get("question_decomposition", []))
            if hop_count != selected["hop_count"]:
                raise ValueError(f"Hop count mismatch for task {selected['task_id']}.")
            if example.task_id in found:
                raise ValueError(f"Duplicate selected task ID: {example.task_id}")
            # Only the agent-facing TaskData crosses into the execution plan.
            found[example.task_id] = example.agent_task

    if set(found) != set(wanted):
        missing = sorted(set(wanted) - set(found))
        raise ValueError(f"Could not resolve all frozen task IDs at their source lines: {missing}")
    return found


def _write_json_exclusive(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def _build_checkpoint(task_id: str, task, *, config, checkpoint_dir: Path, attempt_log: dict):
    executor = OllamaC1StepExecutor(config=config)
    executor.budget_stage = "CHECKPOINT"
    try:
        return C1Agent(checkpoint_directory=checkpoint_dir).run_to_checkpoint(
            checkpoint_id=f"cp_{task_id}",
            task_id=task_id,
            task=task,
            step_executor=executor,
            checkpoint_after_steps=1,
            model_id=config.model,
            model_digest=config.expected_model_digest,
            prompt_version=PROMPT_VERSION,
        )
    finally:
        # Preserve successful and failed attempts even if output validation
        # prevents a checkpoint from being published.
        attempt_log[task_id] = [asdict(item) for item in executor.request_attempts]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=PROJECT_ROOT / "data/manifests/musique_methodological_pilot_24x3.json")
    parser.add_argument("--schedule", type=Path, default=PROJECT_ROOT / "data/schedules/musique_methodological_pilot_24x3_execution_schedule.json")
    parser.add_argument("--dataset", type=Path, default=EXPECTED_DATASET_DEFAULT)
    parser.add_argument("--authorization", type=Path, default=EXPECTED_AUTH_DEFAULT)
    parser.add_argument("--output-parent", type=Path, default=PROJECT_ROOT / "data/methodological_pilot_runs")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight-only", action="store_true", help="Validate everything except live generation.")
    mode.add_argument("--execute", action="store_true", help="Run the full authorized 24-task pilot.")
    args = parser.parse_args()

    manifest_path = args.manifest.resolve()
    schedule_path = args.schedule.resolve()
    dataset_path = args.dataset.resolve()
    if sha256(dataset_path) != EXPECTED_DATASET_SHA256:
        raise PermissionError("Dataset SHA-256 differs from the frozen MuSiQue dev dataset.")
    manifest, schedule = load_and_validate(manifest_path, schedule_path)
    if sha256(manifest_path) != EXPECTED_MANIFEST_SHA256 or sha256(schedule_path) != EXPECTED_SCHEDULE_SHA256:
        raise PermissionError("Frozen manifest or schedule SHA-256 mismatch.")
    agent_tasks = _load_selected_agent_tasks(dataset_path, manifest)
    request_size_audit = audit_initial_checkpoint_requests(
        agent_tasks, max_request_bytes=16384
    )

    authorization = LiveInferenceAuthorization.load(args.authorization.resolve())
    config = methodological_pilot_ollama_config()
    runtime = _verify_local_runtime(config)

    preflight = {
        "mode": "preflight_only" if args.preflight_only else "authorized_live_execution",
        "tasks": 24,
        "planned_initial_checkpoint_calls": 24,
        "planned_post_checkpoint_executions": 144,
        "planned_post_checkpoint_generation_calls": 576,
        "planned_total_generation_calls": 600,
        "manifest_sha256": sha256(manifest_path),
        "schedule_sha256": sha256(schedule_path),
        "dataset_sha256": sha256(dataset_path),
        "task_count": len(agent_tasks),
        "prompt_fingerprint_sha256": PROMPT_FINGERPRINT,
        "request_size_audit": request_size_audit,
        "execution_label_counts": dict(sorted(Counter(
            label for item in schedule["tasks"] for label in item["executions"]
        ).items())),
        "runtime": runtime,
        "authorization_scope": authorization.scope,
        "authorization_protocol_version": authorization.protocol_version,
        "authorization_approved_at": authorization.approved_at,
        "generation_started": False,
    }
    if args.preflight_only or request_size_audit["oversized_count"]:
        print(json.dumps(preflight, indent=2, sort_keys=True))
        if request_size_audit["oversized_count"]:
            print(
                "BLOCKED: one or more initial checkpoint requests exceed the "
                "frozen 16,384-byte limit; no model generation was started.",
                file=sys.stderr,
            )
            return 2
        if args.preflight_only:
            return 0

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ") + "_" + uuid.uuid4().hex[:8]
    run_root = args.output_parent.resolve() / run_id
    run_root.mkdir(parents=True, exist_ok=False)
    checkpoint_dir = run_root / "checkpoints"
    evidence_dir = run_root / "evidence"
    checkpoint_dir.mkdir()
    _write_json_exclusive(run_root / "preflight.json", preflight)

    runner = MethodologicalCDRunner(
        executor_factory=lambda: OllamaC1StepExecutor(config=config),
        aggregator_factory=lambda: OllamaCentralAggregator(config=config),
        authorization_path=args.authorization.resolve(),
        evidence_directory=evidence_dir,
    )
    completed_checkpoints = 0
    checkpoint_attempt_log = {}
    execution_records = []
    run_error = None
    try:
        task_by_id = {item["task_id"]: item for item in manifest["tasks"]}
        for scheduled in schedule["tasks"]:
            task_id = scheduled["task_id"]
            task = agent_tasks[task_id]
            checkpoint, checkpoint_path = _build_checkpoint(
                task_id, task, config=config, checkpoint_dir=checkpoint_dir,
                attempt_log=checkpoint_attempt_log,
            )
            completed_checkpoints += 1
            # Re-open and verify the persisted object before sharing it.
            from checkpoint.manager import load_checkpoint
            persisted = load_checkpoint(checkpoint_path)
            if calculate_checkpoint_hash(persisted) != calculate_checkpoint_hash(checkpoint):
                raise RuntimeError(f"Checkpoint persistence verification failed for {task_id}.")
            c_budget, d_budget = runner.create_task_budgets()
            records = runner.run_task(
                checkpoint=persisted,
                checkpoint_path=checkpoint_path,
                execution_order=scheduled["executions"],
                c_budget=c_budget,
                d_budget=d_budget,
            )
            if len(records) != 6:
                raise RuntimeError(f"{task_id}: runner did not emit six execution records.")
            execution_records.extend(records)
    except Exception as exc:
        run_error = {"exception_type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        summary = {
            **preflight,
            "run_id": run_id,
            "generation_started": any(
                item.get("phase") == "generation"
                for attempts in checkpoint_attempt_log.values()
                for item in attempts
            ) or bool(execution_records),
            "completed_checkpoints": completed_checkpoints,
            "checkpoint_request_attempts": checkpoint_attempt_log,
            "checkpoint_generation_attempts_confirmed": sum(
                1 for attempts in checkpoint_attempt_log.values()
                for item in attempts
                if item.get("phase") == "generation" and item.get("status") == "succeeded"
            ),
            "execution_records": len(execution_records),
            "execution_status_counts": dict(Counter(item.status for item in execution_records)),
            "completed_generation_calls": sum(
                sum(
                    1 for attempts in record.request_attempts.values()
                    for attempt in attempts
                    if attempt.get("phase") == "generation"
                    and attempt.get("status") == "succeeded"
                )
                for record in execution_records
            ),
            "total_confirmed_generation_calls": (
                sum(
                    1 for attempts in checkpoint_attempt_log.values()
                    for item in attempts
                    if item.get("phase") == "generation" and item.get("status") == "succeeded"
                )
                + sum(
                    1 for record in execution_records
                    for attempts in record.request_attempts.values()
                    for attempt in attempts
                    if attempt.get("phase") == "generation" and attempt.get("status") == "succeeded"
                )
            ),
            "checkpoint_hashes": {
                path.stem: calculate_checkpoint_hash(__import__(
                    "checkpoint.manager", fromlist=["load_checkpoint"]
                ).load_checkpoint(path))
                for path in sorted(checkpoint_dir.glob("*.json"))
            },
            "run_error": run_error,
            "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        _write_json_exclusive(run_root / "summary.json", summary)
        print(json.dumps(summary, indent=2, sort_keys=True))

    return 0 if run_error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
