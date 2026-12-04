"""API-independent C1 checkpoint capture interface.

This first implementation deliberately does not call an LLM. It accepts the
observable state produced by a C1 execution and packages it into the shared,
validated checkpoint format. The model-backed execution loop will be added
after this interface is tested.
"""

from pathlib import Path
from typing import Union

from checkpoint.manager import save_checkpoint
from checkpoint.schema import (
    Checkpoint,
    CheckpointMetadata,
    ExecutionState,
    TaskData,
)


PathLike = Union[str, Path]


class C1Agent:
    """Capture and persist observable state from a single-agent execution."""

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
        """Build a validated checkpoint from an explicitly supplied C1 state.

        The caller controls the checkpoint trigger and identifiers. This keeps
        checkpoint timing independent of whether the current answer is right.
        Hidden chain-of-thought is neither accepted nor stored.
        """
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
        """Capture and persist a checkpoint, returning the object and its path."""
        checkpoint = self.capture_checkpoint(
            checkpoint_id=checkpoint_id,
            task_id=task_id,
            task=task,
            execution_state=execution_state,
            metadata=metadata,
        )
        path = self.persist_checkpoint(checkpoint)
        return checkpoint, path
