"""Dedicated repeated C/D runner for the MuSiQue methodological pilot.

The runner executes one task's six scheduled post-checkpoint branches in the
provided order. C repetitions share one task-level C token pool; D repetitions
share a separate task-level D pool. Each repetition gets fresh executors.
This module is an execution engine only: live inference is disabled unless an
explicit authorization object is supplied by a separately reviewed CLI gate.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter_ns
from typing import Any, Callable
from uuid import uuid4

from agent.experiment_runner import AggregationResult, AgentResult, BranchResult, _run_steps
from agent.c1 import StepExecutor
from budget.guard import ConditionTokenBudget
from checkpoint.manager import calculate_checkpoint_hash, load_checkpoint
from checkpoint.schema import Checkpoint, CheckpointStatus, ExecutionState
from agent.ollama_config import OllamaConfig
from agent.live_authorization import LiveInferenceAuthorization


EXPECTED_EXECUTIONS = ("C1", "C2", "C3", "D1", "D2", "D3")
EXPECTED_INPUT_POOL = 12288
EXPECTED_OUTPUT_POOL = 2048
EXPECTED_CALL_INPUT = 3072
EXPECTED_CALL_OUTPUT = 512
EXPECTED_POST_CHECKPOINT_CALLS = 4
EXPECTED_MODEL_ID = "qwen3.5:9b"
EXPECTED_MODEL_DIGEST = "d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911"
EXPECTED_CHECKPOINT_STEPS = 1
EXPECTED_MAX_REQUEST_BYTES = 16384


def methodological_pilot_ollama_config() -> OllamaConfig:
    """Return the frozen Protocol 1.0 local-Qwen config for this pilot only."""
    return OllamaConfig(
        max_preflight_request_bytes_per_call=EXPECTED_MAX_REQUEST_BYTES,
        max_request_bytes_per_call=EXPECTED_MAX_REQUEST_BYTES,
    )


@dataclass(frozen=True)
class MethodologicalExecutionRecord:
    task_id: str
    checkpoint_id: str
    checkpoint_sha256: str
    execution_label: str
    condition: str
    repetition: int
    status: str
    started_at: str
    finished_at: str
    elapsed_ms: float
    input_tokens: int
    output_tokens: int
    final_state: dict[str, Any] | None
    request_metrics: dict[str, list[dict[str, Any]]]
    request_attempts: dict[str, list[dict[str, Any]]]
    condition_budget: dict[str, Any]
    error: dict[str, str] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class MethodologicalCDRunner:
    """Run randomized repeated C/D executions from one immutable checkpoint."""

    def __init__(
        self,
        *,
        executor_factory: Callable[[], StepExecutor],
        aggregator_factory: Callable[[], Any],
        authorization_path: str | Path | None = None,
        evidence_directory: str | Path = "data/evidence/methodological_pilot",
    ) -> None:
        self.executor_factory = executor_factory
        self.aggregator_factory = aggregator_factory
        self.authorization_path = Path(authorization_path) if authorization_path is not None else None
        self.evidence_directory = Path(evidence_directory)

    @staticmethod
    def create_task_budgets() -> tuple[ConditionTokenBudget, ConditionTokenBudget]:
        """Create the two independent pools shared across all three repetitions."""
        return (
            ConditionTokenBudget(
                condition="C",
                input_token_limit=EXPECTED_INPUT_POOL,
                output_token_limit=EXPECTED_OUTPUT_POOL,
            ),
            ConditionTokenBudget(
                condition="D",
                input_token_limit=EXPECTED_INPUT_POOL,
                output_token_limit=EXPECTED_OUTPUT_POOL,
            ),
        )

    @staticmethod
    def _validate_schedule(execution_order: list[str] | tuple[str, ...]) -> None:
        if len(execution_order) != 6 or set(execution_order) != set(EXPECTED_EXECUTIONS):
            raise ValueError("Each task schedule must contain C1-C3 and D1-D3 exactly once.")

    @staticmethod
    def _validate_checkpoint(checkpoint: Checkpoint) -> None:
        if checkpoint.metadata.model_id != EXPECTED_MODEL_ID:
            raise ValueError("Checkpoint model does not match the approved Qwen model.")
        if checkpoint.metadata.model_digest != EXPECTED_MODEL_DIGEST:
            raise ValueError("Checkpoint digest does not match the pinned Qwen model.")
        if checkpoint.execution_state is None:
            raise ValueError("Checkpoint is missing observable execution state.")
        if len(checkpoint.execution_state.completed_steps) != EXPECTED_CHECKPOINT_STEPS:
            raise ValueError(
                "Methodological checkpoints must contain exactly one initial C1 step."
            )
        metadata = checkpoint.metadata
        if len(metadata.request_metrics) != 1 or len(metadata.request_attempts) != 2:
            raise ValueError(
                "Checkpoint provenance requires exactly one successful C1 request "
                "with one preflight and one generation attempt."
            )
        metrics = metadata.request_metrics[0]
        preflight, generation = metadata.request_attempts
        if (
            preflight.phase != "preflight"
            or preflight.status != "succeeded"
            or generation.phase != "generation"
            or generation.status != "succeeded"
        ):
            raise ValueError("Checkpoint's initial C1 request attempts are not one successful pair.")
        if type(preflight.request_bytes) is not int or not 1 <= preflight.request_bytes <= EXPECTED_MAX_REQUEST_BYTES:
            raise ValueError("Checkpoint's initial C1 request bytes are missing or exceed the approved limit.")
        if (
            metrics.counted_input_tokens != metrics.generation_input_tokens
            or metadata.input_tokens != metrics.generation_input_tokens
            or metadata.output_tokens != metrics.output_tokens
            or generation.counted_input_tokens != metrics.generation_input_tokens
            or generation.counted_output_tokens != metrics.output_tokens
        ):
            raise ValueError("Checkpoint token provenance does not reconcile with its initial C1 request.")

    @staticmethod
    def _validate_participant(participant: Any, checkpoint: Checkpoint, label: str) -> None:
        if getattr(participant, "model", None) != checkpoint.metadata.model_id:
            raise ValueError(f"{label} model does not match checkpoint provenance.")
        if getattr(participant, "model_digest", None) != checkpoint.metadata.model_digest:
            raise ValueError(f"{label} model digest does not match checkpoint provenance.")
        if getattr(participant, "max_input_tokens_per_call", None) != EXPECTED_CALL_INPUT:
            raise ValueError(f"{label} per-call input ceiling must be {EXPECTED_CALL_INPUT}.")
        if getattr(participant, "max_output_tokens", None) != EXPECTED_CALL_OUTPUT:
            raise ValueError(f"{label} per-call output ceiling must be {EXPECTED_CALL_OUTPUT}.")
        if not getattr(participant, "supports_condition_token_budget", False):
            raise ValueError(f"{label} does not support the shared condition token budget.")
        if getattr(participant, "max_preflight_request_bytes_per_call", None) != EXPECTED_MAX_REQUEST_BYTES:
            raise ValueError(
                f"{label} preflight serialized-request limit must be {EXPECTED_MAX_REQUEST_BYTES} bytes."
            )
        if getattr(participant, "max_request_bytes_per_call", None) != EXPECTED_MAX_REQUEST_BYTES:
            raise ValueError(
                f"{label} hard serialized-request ceiling must be {EXPECTED_MAX_REQUEST_BYTES} bytes."
            )

    @staticmethod
    def _metrics(executor: Any) -> list[dict[str, Any]]:
        return [asdict(item) for item in getattr(executor, "request_metrics", ())]

    @staticmethod
    def _attempts(executor: Any) -> list[dict[str, Any]]:
        return [asdict(item) for item in getattr(executor, "request_attempts", ())]

    def _publish_record(self, record: MethodologicalExecutionRecord) -> Path:
        directory = self.evidence_directory / record.task_id
        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / f"{record.execution_label}.json"
        payload = (json.dumps(record.to_dict(), indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        temporary_path: Path | None = None
        try:
            fd, name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=directory)
            temporary_path = Path(name)
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.link(temporary_path, destination)
            dir_fd = os.open(directory, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
        return destination

    def run_task(
        self,
        *,
        checkpoint: Checkpoint,
        checkpoint_path: str | Path,
        execution_order: list[str] | tuple[str, ...],
        c_budget: ConditionTokenBudget,
        d_budget: ConditionTokenBudget,
    ) -> list[MethodologicalExecutionRecord]:
        """Execute six repetitions sequentially in the frozen schedule order.

        D's three agents run concurrently within each D repetition. Different
        scheduled repetitions are never overlapped. Failures are recorded and
        do not trigger retries. A failed arm is halted for the remainder of this task; the independent arm may continue using its own pool.
        """
        if self.authorization_path is None or not self.authorization_path.is_file():
            raise PermissionError("Methodological live inference is disabled; a reviewed authorization artifact is required.")
        authorization = LiveInferenceAuthorization.load(self.authorization_path)
        if authorization.approved is not True:
            raise PermissionError("Methodological live inference is not explicitly approved.")
        self._validate_schedule(execution_order)
        self._validate_checkpoint(checkpoint)
        persisted_path = Path(checkpoint_path)
        if not persisted_path.is_file():
            raise ValueError("A persisted, hash-verifiable checkpoint file is required.")
        persisted_checkpoint = load_checkpoint(persisted_path)
        if calculate_checkpoint_hash(persisted_checkpoint) != calculate_checkpoint_hash(checkpoint):
            raise ValueError("The in-memory checkpoint differs from the persisted checkpoint.")
        checkpoint = persisted_checkpoint
        for budget, condition in ((c_budget, "C"), (d_budget, "D")):
            snapshot = budget.snapshot()
            if (
                snapshot["condition"] != condition
                or snapshot["input_token_limit"] != EXPECTED_INPUT_POOL
                or snapshot["output_token_limit"] != EXPECTED_OUTPUT_POOL
                or snapshot["completed_calls"] != 0
                or snapshot["pending_calls"] != 0
            ):
                raise ValueError(f"{condition} task pool is not a fresh approved 12,288/2,048 pool.")

        records = []
        halted_conditions: dict[str, str] = {}
        for label in execution_order:
            condition = label[0]
            repetition = int(label[1])
            budget = c_budget if condition == "C" else d_budget
            if condition in halted_conditions:
                now = datetime.now(timezone.utc).isoformat()
                record = MethodologicalExecutionRecord(
                    task_id=checkpoint.task_id,
                    checkpoint_id=checkpoint.checkpoint_id,
                    checkpoint_sha256=calculate_checkpoint_hash(checkpoint),
                    execution_label=label,
                    condition=condition,
                    repetition=repetition,
                    status="halted",
                    started_at=now,
                    finished_at=now,
                    elapsed_ms=0.0,
                    input_tokens=0,
                    output_tokens=0,
                    final_state=None,
                    request_metrics={},
                    request_attempts={},
                    condition_budget=budget.snapshot(),
                    error={
                        "exception_type": "ConditionHaltedError",
                        "message": halted_conditions[condition],
                    },
                )
                self._publish_record(record)
                records.append(record)
                continue
            started_at = datetime.now(timezone.utc).isoformat()
            started_ns = perf_counter_ns()
            executors: dict[str, Any] = {}
            final_state = None
            input_tokens = output_tokens = 0
            metrics: dict[str, list[dict[str, Any]]] = {}
            attempts: dict[str, list[dict[str, Any]]] = {}
            status = "completed"
            error = None
            try:
                if condition == "C":
                    executor = self.executor_factory()
                    executors["C"] = executor
                    self._validate_participant(executor, checkpoint, "C")
                    executor.condition_budget = c_budget
                    executor.budget_stage = label
                    result = _run_steps(
                        task=checkpoint.task,
                        initial_state=checkpoint.execution_state,
                        executor=executor,
                        steps=EXPECTED_POST_CHECKPOINT_CALLS,
                        first_step_number=len(checkpoint.execution_state.completed_steps) + 1,
                        condition=label,
                    )
                    final_state = result.state.model_dump(mode="json")
                    input_tokens, output_tokens = result.input_tokens, result.output_tokens
                    metrics["C"] = [asdict(item) for item in result.request_metrics]
                    attempts["C"] = self._attempts(executor)
                else:
                    agents = [self.executor_factory() for _ in range(3)]
                    aggregator = self.aggregator_factory()
                    for index, executor in enumerate(agents, start=1):
                        key = f"D{index}"
                        executors[key] = executor
                        self._validate_participant(executor, checkpoint, key)
                        executor.condition_budget = d_budget
                        executor.budget_stage = f"{label}_{key}"
                    executors["D_aggregator"] = aggregator
                    self._validate_participant(aggregator, checkpoint, "D_aggregator")
                    aggregator.condition_budget = d_budget
                    aggregator.budget_stage = f"{label}_aggregator"

                    agent_results: dict[int, AgentResult] = {}
                    with ThreadPoolExecutor(max_workers=3) as pool:
                        futures = {
                            pool.submit(
                                _run_steps,
                                task=checkpoint.task,
                                initial_state=checkpoint.execution_state,
                                executor=executor,
                                steps=1,
                                first_step_number=len(checkpoint.execution_state.completed_steps) + 1,
                                condition=f"{label}_D{index}",
                            ): index
                            for index, executor in enumerate(agents, start=1)
                        }
                        for future in as_completed(futures):
                            index = futures[future]
                            branch: BranchResult = future.result()
                            agent_results[index] = AgentResult(
                                agent_id=f"D{index}",
                                state=branch.state,
                                input_tokens=branch.input_tokens,
                                output_tokens=branch.output_tokens,
                                steps=branch.steps,
                                elapsed_ms=branch.elapsed_ms,
                                request_metrics=branch.request_metrics,
                            )
                    ordered_agents = tuple(agent_results[index] for index in (1, 2, 3))
                    aggregation = aggregator(checkpoint, tuple(item.state for item in ordered_agents))
                    if not isinstance(aggregation, AggregationResult):
                        raise TypeError("D aggregator must return AggregationResult.")
                    final_state = aggregation.state.model_dump(mode="json")
                    input_tokens = sum(item.input_tokens for item in ordered_agents) + aggregation.input_tokens
                    output_tokens = sum(item.output_tokens for item in ordered_agents) + aggregation.output_tokens
                    for index, agent in enumerate(ordered_agents, start=1):
                        metrics[f"D{index}"] = [asdict(item) for item in agent.request_metrics]
                    metrics["D_aggregator"] = (
                        [asdict(aggregation.request_metrics)]
                        if aggregation.request_metrics is not None else []
                    )
                    for key, executor in executors.items():
                        attempts[key] = self._attempts(executor)
            except Exception as exc:
                status = "failed"
                error = {"exception_type": type(exc).__name__, "message": str(exc)}
                halt_reason = (
                    f"Condition {condition} halted after {label} failed: "
                    f"{type(exc).__name__}: {exc}"
                )
                budget.halt(halt_reason)
                halted_conditions[condition] = halt_reason
                for key, executor in executors.items():
                    attempts[key] = self._attempts(executor)
                # Preserve all confirmed usage even when a later step/agent
                # fails. Never report zero merely because the branch did not
                # return a complete BranchResult.
                confirmed_attempts = [
                    attempt
                    for items in attempts.values()
                    for attempt in items
                    if attempt.get("phase") == "generation"
                    and attempt.get("status") == "succeeded"
                ]
                input_tokens = sum(
                    item.get("counted_input_tokens") or 0
                    for item in confirmed_attempts
                )
                output_tokens = sum(
                    item.get("counted_output_tokens") or 0
                    for item in confirmed_attempts
                )
            finished_at = datetime.now(timezone.utc).isoformat()
            record = MethodologicalExecutionRecord(
                task_id=checkpoint.task_id,
                checkpoint_id=checkpoint.checkpoint_id,
                checkpoint_sha256=calculate_checkpoint_hash(checkpoint),
                execution_label=label,
                condition=condition,
                repetition=repetition,
                status=status,
                started_at=started_at,
                finished_at=finished_at,
                elapsed_ms=(perf_counter_ns() - started_ns) / 1_000_000,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                final_state=final_state,
                request_metrics=metrics,
                request_attempts=attempts,
                condition_budget=budget.snapshot(),
                error=error,
            )
            self._publish_record(record)
            records.append(record)
        return records
