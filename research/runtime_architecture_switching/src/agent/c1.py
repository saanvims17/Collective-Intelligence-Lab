"""Single-agent C1 execution and checkpoint capture.

The execution loop is provider-agnostic. A step executor can be backed by an
LLM API or a deterministic mock. Checkpoint timing is fixed by the caller and
never depends on the model's provisional answer or confidence.
"""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol, Union

from checkpoint.manager import save_checkpoint
from .request_metrics import RequestMetrics
from checkpoint.schema import (
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    ExecutionState,
    TaskData,
    RequestMetricsRecord,
    RequestAttemptRecord,
)


PathLike = Union[str, Path]


@dataclass(frozen=True)
class StepExecution:
    """Observable result and usage from one sequential C1 step."""

    state: ExecutionState
    input_tokens: int = 0
    output_tokens: int = 0
    request_metrics: RequestMetrics | None = None

    def __post_init__(self) -> None:
        if self.input_tokens < 0 or self.output_tokens < 0:
            raise ValueError("Token counts cannot be negative.")


class StepExecutor(Protocol):
    """Interface implemented by an LLM-backed or test C1 step executor."""

    def __call__(
        self,
        task: TaskData,
        previous_state: ExecutionState,
        step_number: int,
    ) -> StepExecution:
        """Perform exactly one sequential step and return observable state."""
        ...


class C1Agent:
    """Run one sequential executor and capture its state at a fixed step."""

    def __init__(self, checkpoint_directory: PathLike = "data/checkpoints"):
        self.checkpoint_directory = Path(checkpoint_directory)

    def capture_checkpoint(
        self,
        *,
        checkpoint_id: str,
        task_id: str,
        task: TaskData,
        execution_state: ExecutionState,
        metadata: CheckpointMetadata,
    ) -> Checkpoint:
        """Build a validated checkpoint from observable C1 execution state."""
        return Checkpoint(
            checkpoint_id=checkpoint_id,
            task_id=task_id,
            task=task,
            execution_state=execution_state,
            metadata=metadata,
        )

    def persist_checkpoint(self, checkpoint: Checkpoint) -> Path:
        """Persist a captured checkpoint without overwriting an existing one."""
        return save_checkpoint(checkpoint, self.checkpoint_directory)

    def capture_and_save(
        self,
        *,
        checkpoint_id: str,
        task_id: str,
        task: TaskData,
        execution_state: ExecutionState,
        metadata: CheckpointMetadata,
    ) -> tuple[Checkpoint, Path]:
        """Capture and persist a checkpoint, returning the object and path."""
        checkpoint = self.capture_checkpoint(
            checkpoint_id=checkpoint_id,
            task_id=task_id,
            task=task,
            execution_state=execution_state,
            metadata=metadata,
        )
        path = self.persist_checkpoint(checkpoint)
        return checkpoint, path

    def run_to_checkpoint(
        self,
        *,
        checkpoint_id: str,
        task_id: str,
        task: TaskData,
        step_executor: StepExecutor,
        checkpoint_after_steps: int,
        model_id: str,
        model_version: str | None = None,
        model_digest: str | None = None,
        prompt_version: str | None = None,
    ) -> tuple[Checkpoint, Path]:
        """Execute a fixed number of sequential steps and save the checkpoint.

        The same executor instance is called serially. Each step receives the
        previous step's observable state. The loop always runs the configured
        number of steps, even if a provisional state is marked COMPLETE; this
        prevents checkpoint eligibility from depending on intermediate
        correctness or self-reported completion.

        Hidden chain-of-thought is not part of the interface or checkpoint.
        """
        if checkpoint_after_steps < 1:
            raise ValueError("checkpoint_after_steps must be at least 1.")

        state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
        total_input_tokens = 0
        total_output_tokens = 0
        request_metrics: list[RequestMetricsRecord] = []
        request_attempts: list[RequestAttemptRecord] = []
        observed_attempt_count = 0

        for step_number in range(1, checkpoint_after_steps + 1):
            result = step_executor(task, state, step_number)
            if not isinstance(result, StepExecution):
                raise TypeError("step_executor must return StepExecution.")
            state = result.state
            total_input_tokens += result.input_tokens
            total_output_tokens += result.output_tokens
            if result.request_metrics is not None:
                request_metrics.append(
                    RequestMetricsRecord(**asdict(result.request_metrics))
                )
            executor_attempts = getattr(step_executor, "request_attempts", ())
            for attempt in executor_attempts[observed_attempt_count:]:
                request_attempts.append(
                    RequestAttemptRecord(**asdict(attempt))
                )
            observed_attempt_count = len(executor_attempts)

        resolved_model_digest = model_digest or getattr(step_executor, "model_digest", None)
        metadata = CheckpointMetadata(
            model_id=model_id,
            model_version=model_version,
            model_digest=resolved_model_digest,
            prompt_version=prompt_version,
            input_tokens=total_input_tokens,
            output_tokens=total_output_tokens,
            request_metrics=tuple(request_metrics),
            request_attempts=tuple(request_attempts),
        )
        return self.capture_and_save(
            checkpoint_id=checkpoint_id,
            task_id=task_id,
            task=task,
            execution_state=state,
            metadata=metadata,
        )
