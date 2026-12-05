"""Checkpoint schema and persistence utilities for runtime architecture switching."""

from .manager import (
    calculate_checkpoint_hash,
    load_checkpoint,
    save_checkpoint,
    verify_checkpoint,
)
from .schema import (
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    InitialExecutionFailureRecord,
    RequestAttemptRecord,
    TaskData,
)

__all__ = [
    "Checkpoint",
    "CheckpointMetadata",
    "CheckpointStatus",
    "Evidence",
    "ExecutionState",
    "InitialExecutionFailureRecord",
    "RequestAttemptRecord",
    "TaskData",
    "calculate_checkpoint_hash",
    "load_checkpoint",
    "save_checkpoint",
    "verify_checkpoint",
]
