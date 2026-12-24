"""Run a deterministic, offline-only rehearsal of the frozen 24-task C/D schedule.

This harness never creates a provider client or performs model inference. It
constructs synthetic one-step checkpoints in memory and uses deterministic
fake executors/aggregators. Evidence is written only inside a fresh temporary
directory and is deleted when the process exits.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent.c1 import StepExecution
from agent.experiment_runner import AggregationResult
from agent.methodological_runner import (
    EXPECTED_EXECUTIONS,
    EXPECTED_MODEL_DIGEST,
    EXPECTED_MODEL_ID,
    MethodologicalCDRunner,
)
from checkpoint.schema import (
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    ExecutionState,
    TaskData,
    RequestMetricsRecord,
    RequestAttemptRecord,
)
from checkpoint.manager import save_checkpoint
from agent.live_authorization import (
    APPROVAL_STATEMENT,
    EXPECTED_HASHES,
    EXPECTED_PROTOCOL_VERSION,
    EXPECTED_SCOPE,
)

EXPECTED_MANIFEST_SHA256 = "0ea09dbf6c8145d2eec65db5a2bf279322ad7c7366a691c30d5765590e0cb137"
EXPECTED_SCHEDULE_SHA256 = "42bc00a82d0512bbd40f7a04d230d21f85094d1c37a218d7347b4a6f33928c2f"
EXPECTED_DATASET_SHA256 = "15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b"
EXPECTED_HOPS = {2: 12, 3: 8, 4: 4}
EXPECTED_LABELS = set(EXPECTED_EXECUTIONS)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_and_validate(manifest_path: Path, schedule_path: Path):
    manifest_path = manifest_path.resolve()
    schedule_path = schedule_path.resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    schedule = json.loads(schedule_path.read_text(encoding="utf-8"))

    if sha256(manifest_path) != EXPECTED_MANIFEST_SHA256:
        raise ValueError("Manifest SHA-256 differs from the frozen artifact.")
    if sha256(schedule_path) != EXPECTED_SCHEDULE_SHA256:
        raise ValueError("Schedule SHA-256 differs from the frozen artifact.")
    if schedule.get("manifest_sha256") != EXPECTED_MANIFEST_SHA256:
        raise ValueError("Schedule does not link to the frozen manifest.")
    if manifest.get("dataset_sha256") != EXPECTED_DATASET_SHA256:
        raise ValueError("Manifest dataset SHA-256 differs from the frozen dataset.")
    if manifest.get("protocol") != "methodological_pilot":
        raise ValueError("Unexpected manifest protocol.")
    if manifest.get("protocol_version") != "1.0":
        raise ValueError("Unexpected manifest protocol version.")
    if manifest.get("sample_size") != 24 or len(manifest.get("tasks", [])) != 24:
        raise ValueError("Expected exactly 24 manifest tasks.")
    if manifest.get("arms") != ["C", "D"] or manifest.get("repetitions_per_arm") != 3:
        raise ValueError("Manifest arms/repetitions do not match the frozen design.")
    if manifest.get("sampling_seed") != 20261224:
        raise ValueError("Unexpected sampling seed.")
    if schedule.get("execution_order_seed") != 20261225:
        raise ValueError("Unexpected execution-order seed.")

    manifest_tasks = {item["task_id"]: item for item in manifest["tasks"]}
    schedule_tasks = {item["task_id"]: item for item in schedule["tasks"]}
    if len(manifest_tasks) != 24 or len(schedule_tasks) != 24:
        raise ValueError("Task IDs must be unique in both artifacts.")
    if manifest_tasks.keys() != schedule_tasks.keys():
        raise ValueError("Manifest and schedule task identities do not match.")

    hop_counts = Counter(item["hop_count"] for item in manifest["tasks"])
    if dict(hop_counts) != EXPECTED_HOPS:
        raise ValueError(f"Unexpected hop allocation: {dict(hop_counts)}")

    for task_id, scheduled in schedule_tasks.items():
        if scheduled["hop_count"] != manifest_tasks[task_id]["hop_count"]:
            raise ValueError(f"Hop-count mismatch for {task_id}.")
        labels = scheduled["executions"]
        if len(labels) != 6 or len(labels) != len(set(labels)) or set(labels) != EXPECTED_LABELS:
            raise ValueError(f"Invalid six-label schedule for {task_id}: {labels}")

    return manifest, schedule


def synthetic_checkpoint(task_row: dict) -> Checkpoint:
    """Create a synthetic checkpoint; no source question or model is consulted."""
    task_id = task_row["task_id"]
    return Checkpoint(
        checkpoint_id=f"mockcp_{task_id}",
        task_id=task_id,
        task=TaskData(
            question=f"OFFLINE MOCK ONLY — synthetic task {task_id}",
            success_criteria=("Synthetic rehearsal completion.",),
        ),
        execution_state=ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            completed_steps=("Synthetic initial C1 checkpoint step; no inference.",),
        ),
        metadata=CheckpointMetadata(
            model_id=EXPECTED_MODEL_ID,
            model_digest=EXPECTED_MODEL_DIGEST,
            input_tokens=10,
            output_tokens=5,
            request_metrics=(RequestMetricsRecord(
                preflight_latency_ms=0.0,
                generation_latency_ms=0.0,
                generation_http_latency_ms=0.0,
                counted_input_tokens=10,
                generation_input_tokens=10,
                output_tokens=5,
            ),),
            request_attempts=(
                RequestAttemptRecord(
                    phase="preflight", status="succeeded", latency_ms=0.0,
                    request_bytes=1024,
                ),
                RequestAttemptRecord(
                    phase="generation", status="succeeded", latency_ms=0.0,
                    counted_input_tokens=10, counted_output_tokens=5,
                    request_bytes=1024,
                ),
            ),
        ),
    )


@dataclass(frozen=True)
class FakeAttempt:
    phase: str
    status: str
    latency_ms: float
    counted_input_tokens: int
    counted_output_tokens: int


class FakeExecutor:
    """Deterministic executor; its only side effect is mock token accounting."""

    model = EXPECTED_MODEL_ID
    model_digest = EXPECTED_MODEL_DIGEST
    max_input_tokens_per_call = 3072
    max_output_tokens = 512
    max_preflight_request_bytes_per_call = 16384
    max_request_bytes_per_call = 16384
    supports_condition_token_budget = True

    def __init__(self, *, fail_on_call: bool = False):
        self.condition_budget = None
        self.budget_stage = ""
        self.request_attempts = []
        self.fail_on_call = fail_on_call
        self.calls = 0

    def __call__(self, task, previous_state, step_number):
        self.calls += 1
        if self.fail_on_call and self.calls == 1:
            raise RuntimeError("Injected offline rehearsal failure; no request dispatched.")
        reservation = self.condition_budget.reserve(input_tokens=10, output_tokens=5)
        self.condition_budget.record_usage(reservation, input_tokens=10, output_tokens=5)
        self.request_attempts.append(FakeAttempt(
            phase="generation", status="succeeded", latency_ms=0.0,
            counted_input_tokens=10, counted_output_tokens=5,
        ))
        next_state = ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            completed_steps=previous_state.completed_steps + (f"mock step {step_number}",),
        )
        return StepExecution(state=next_state, input_tokens=10, output_tokens=5)


class FakeAggregator:
    """Deterministic aggregator; no network/provider dependency."""

    model = EXPECTED_MODEL_ID
    model_digest = EXPECTED_MODEL_DIGEST
    max_input_tokens_per_call = 3072
    max_output_tokens = 512
    max_preflight_request_bytes_per_call = 16384
    max_request_bytes_per_call = 16384
    supports_condition_token_budget = True

    def __init__(self):
        self.condition_budget = None
        self.budget_stage = ""
        self.request_attempts = []

    def __call__(self, checkpoint, agent_states):
        reservation = self.condition_budget.reserve(input_tokens=10, output_tokens=5)
        self.condition_budget.record_usage(reservation, input_tokens=10, output_tokens=5)
        self.request_attempts.append(FakeAttempt(
            phase="generation", status="succeeded", latency_ms=0.0,
            counted_input_tokens=10, counted_output_tokens=5,
        ))
        state = ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            completed_steps=checkpoint.execution_state.completed_steps + ("mock aggregate",),
        )
        return AggregationResult(state=state, input_tokens=10, output_tokens=5)


def generation_attempts(record):
    return [
        attempt
        for items in record.request_attempts.values()
        for attempt in items
        if attempt.get("phase") == "generation"
    ]


def run_schedule(manifest, schedule, evidence_root: Path, authorization_path: Path, *, inject_failure=False):
    manifest_by_id = {row["task_id"]: row for row in manifest["tasks"]}
    all_records = []
    checkpoint_count = 0
    for scheduled in schedule["tasks"]:
        task_id = scheduled["task_id"]
        checkpoint = synthetic_checkpoint(manifest_by_id[task_id])
        checkpoint_count += 1
        created_executors = 0

        def executor_factory():
            nonlocal created_executors
            created_executors += 1
            return FakeExecutor(
                fail_on_call=inject_failure and task_id == schedule["tasks"][0]["task_id"]
                and created_executors == 1
            )

        def aggregator_factory():
            return FakeAggregator()

        runner = MethodologicalCDRunner(
            executor_factory=executor_factory,
            aggregator_factory=aggregator_factory,
            # A temporary mock-only artifact satisfies the runner's fail-closed
            # gate. It is never written to the project or used with a provider.
            authorization_path=authorization_path,
            evidence_directory=evidence_root,
        )
        c_budget, d_budget = runner.create_task_budgets()
        checkpoint_path = save_checkpoint(
            checkpoint,
            evidence_root.parent / f"{evidence_root.name}_checkpoints",
        )
        records = runner.run_task(
            checkpoint=checkpoint,
            checkpoint_path=checkpoint_path,
            execution_order=scheduled["executions"],
            c_budget=c_budget,
            d_budget=d_budget,
        )
        if len(records) != 6:
            raise AssertionError(f"{task_id}: expected six records, got {len(records)}")
        if [record.execution_label for record in records] != scheduled["executions"]:
            raise AssertionError(f"{task_id}: execution order changed.")
        if inject_failure and task_id == schedule["tasks"][0]["task_id"]:
            if records[0].status != "failed" or records[0].error["exception_type"] != "RuntimeError":
                raise AssertionError("Injected failure was not recorded.")
            failed_condition = records[0].condition
            for record in records[1:]:
                if record.condition == failed_condition and record.status != "halted":
                    raise AssertionError("Runner did not halt the affected arm after failure.")
                if record.condition != failed_condition and record.status != "completed":
                    raise AssertionError("Failure in one arm incorrectly stopped the independent arm.")
        elif any(record.status != "completed" for record in records):
            raise AssertionError(
                f"{task_id}: mock execution failure(s): "
                f"{[(r.execution_label, r.error) for r in records if r.status != 'completed']}"
            )
        all_records.extend(records)

    return all_records, checkpoint_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("data/manifests/musique_methodological_pilot_24x3.json"))
    parser.add_argument("--schedule", type=Path, default=Path("data/schedules/musique_methodological_pilot_24x3_execution_schedule.json"))
    args = parser.parse_args()

    manifest, schedule = load_and_validate(args.manifest, args.schedule)
    with tempfile.TemporaryDirectory(prefix="methodological-offline-rehearsal-") as tmp:
        temporary_root = Path(tmp)
        authorization_path = temporary_root / "offline_mock_authorization.json"
        authorization_payload = {
            "approved": True,
            "scope": EXPECTED_SCOPE,
            "protocol_version": EXPECTED_PROTOCOL_VERSION,
            "approved_by": "OFFLINE MOCK REHEARSAL ONLY; NOT LIVE APPROVAL",
            "approved_at": datetime.now(timezone.utc).isoformat(),
            "approval_statement": APPROVAL_STATEMENT,
            **EXPECTED_HASHES,
        }
        authorization_path.write_text(
            json.dumps(authorization_payload, indent=2) + "\n", encoding="utf-8"
        )
        evidence = temporary_root / "main"
        records, checkpoint_count = run_schedule(manifest, schedule, evidence, authorization_path)
        if len(records) != 144:
            raise AssertionError(f"Expected 144 records, got {len(records)}")
        if sum(r.status == "completed" for r in records) != 144:
            raise AssertionError("Main rehearsal must complete all 144 mock executions.")

        # Independently inspect recorded attempts and budget snapshots rather
        # than deriving the call total from the protocol's expected 4 calls.
        actual_attempt_counts = [len(generation_attempts(record)) for record in records]
        if actual_attempt_counts != [4] * 144:
            raise AssertionError(
                f"Expected four recorded generation attempts per execution; "
                f"observed counts: {Counter(actual_attempt_counts)}"
            )
        if any(
            any(item.get("status") != "succeeded" for item in generation_attempts(record))
            for record in records
        ):
            raise AssertionError("Main rehearsal contains a non-successful mock attempt.")
        if any((record.input_tokens, record.output_tokens) != (40, 20) for record in records):
            raise AssertionError("Each completed execution must account for 40 input / 20 output tokens.")

        # Token pools are task-scoped, so reset cumulative expectations for
        # each checkpoint/task rather than accumulating across all 24 tasks.
        records_by_task = {}
        for record in records:
            records_by_task.setdefault(record.task_id, []).append(record)
        for task_id, task_records in records_by_task.items():
            cumulative_calls = {"C": 0, "D": 0}
            last_budget = {}
            for record in task_records:
                cumulative_calls[record.condition] += 4
                snapshot = record.condition_budget
                if snapshot["completed_calls"] != cumulative_calls[record.condition]:
                    raise AssertionError(
                        f"{task_id}/{record.execution_label}: cumulative {record.condition} "
                        f"call accounting mismatch: {snapshot}"
                    )
                if snapshot["pending_calls"] != 0 or snapshot["halted"]:
                    raise AssertionError(
                        f"{task_id}/{record.execution_label}: unexpected budget state {snapshot}"
                    )
                if snapshot["input_tokens_used"] != cumulative_calls[record.condition] * 10:
                    raise AssertionError(
                        f"{task_id}/{record.execution_label}: input pool accounting mismatch."
                    )
                if snapshot["output_tokens_used"] != cumulative_calls[record.condition] * 5:
                    raise AssertionError(
                        f"{task_id}/{record.execution_label}: output pool accounting mismatch."
                    )
                last_budget[record.condition] = snapshot
            for condition in ("C", "D"):
                snapshot = last_budget[condition]
                if (
                    snapshot["completed_calls"] != 12
                    or snapshot["input_tokens_used"] != 120
                    or snapshot["output_tokens_used"] != 60
                    or snapshot["pending_calls"] != 0
                ):
                    raise AssertionError(
                        f"{task_id}: final {condition} pool totals incorrect: {snapshot}"
                    )

        labels = Counter(r.execution_label for r in records)
        if any(labels[label] != 24 for label in EXPECTED_EXECUTIONS):
            raise AssertionError(f"Execution label totals incorrect: {dict(labels)}")
        if len(list(evidence.rglob("*.json"))) != 144:
            raise AssertionError("Expected exactly 144 evidence records in temp storage.")

        failure_evidence = Path(tmp) / "failure_probe"
        failure_records, failure_checkpoints = run_schedule(
            manifest, schedule, failure_evidence, authorization_path, inject_failure=True
        )
        if len(failure_records) != 144:
            raise AssertionError("Failure probe must still write six records per task.")
        failed = [r for r in failure_records if r.status == "failed"]
        if len(failed) != 1:
            raise AssertionError(f"Expected exactly one injected failure, got {len(failed)}")
        failed_record = failed[0]
        failed_attempts = generation_attempts(failed_record)
        if failed_record.condition != "D" or len(failed_attempts) != 2:
            raise AssertionError(
                "Injected D failure should retain exactly two successful parallel-agent "
                f"attempts before aggregation: {failed_record.request_attempts}"
            )
        if any(item.get("status") != "succeeded" for item in failed_attempts):
            raise AssertionError("Failure probe contains an unexpected retry or failed dispatch.")
        if (failed_record.input_tokens, failed_record.output_tokens) != (20, 10):
            raise AssertionError("Failure record did not retain confirmed partial usage.")
        if (
            failed_record.condition_budget["completed_calls"] != 2
            or failed_record.condition_budget["input_tokens_used"] != 20
            or failed_record.condition_budget["output_tokens_used"] != 10
            or failed_record.condition_budget["pending_calls"] != 0
        ):
            raise AssertionError(
                f"Failure probe budget accounting is incorrect: {failed_record.condition_budget}"
            )

        observed_generation_calls = sum(len(generation_attempts(record)) for record in records)
        if observed_generation_calls != 576:
            raise AssertionError(
                f"Expected 576 observed mock calls, got {observed_generation_calls}"
            )

        summary = {
            "mode": "offline_mock_only",
            "manifest_sha256": sha256(args.manifest.resolve()),
            "schedule_sha256": sha256(args.schedule.resolve()),
            "dataset_sha256": manifest["dataset_sha256"],
            "tasks": len(manifest["tasks"]),
            "synthetic_checkpoints_main": checkpoint_count,
            "mock_execution_records_main": len(records),
            "main_status_counts": dict(Counter(r.status for r in records)),
            "execution_label_counts": dict(sorted(labels.items())),
            "hop_allocation": dict(sorted(Counter(row["hop_count"] for row in manifest["tasks"]).items())),
            "mock_generation_calls_main": observed_generation_calls,
            "failure_probe_records": len(failure_records),
            "failure_probe_failed_records": len(failed),
            "failure_probe_confirmed_generation_calls": len(failed_attempts),
            "failure_probe_confirmed_input_tokens": failed_record.input_tokens,
            "failure_probe_confirmed_output_tokens": failed_record.output_tokens,
            "failure_probe_checkpoints": failure_checkpoints,
            "evidence_persistence": "temporary directory; removed on process exit",
            "provider_calls": 0,
            "real_checkpoints_created": 0,
            "manifest_or_schedule_modified": False,
        }
        print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
