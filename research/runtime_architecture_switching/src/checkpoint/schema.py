"""Validated, immutable checkpoint data structures.

Only observable execution artifacts are stored. Hidden chain-of-thought and
evaluator-only labels must never be included in a checkpoint.
"""

from enum import Enum
import math
import re
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CheckpointStatus(str, Enum):
    INCOMPLETE = "incomplete"
    COMPLETE = "complete"
    UNCERTAIN = "uncertain"


class Evidence(BaseModel):
    """One evidence item available to every experimental branch."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str
    content: str


class TaskData(BaseModel):
    """Task information shared by all branches."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    question: str
    evidence: tuple[Evidence, ...] = ()
    success_criteria: tuple[str, ...] = ()


class ExecutionState(BaseModel):
    """Observable progress at the checkpoint; no hidden reasoning."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: CheckpointStatus
    completed_steps: tuple[str, ...] = ()
    provisional_answer: Optional[str] = None
    supporting_evidence: tuple[str, ...] = ()
    uncertainties: tuple[str, ...] = ()
    remaining_tasks: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    observable_history: tuple[str, ...] = ()


class RequestMetricsRecord(BaseModel):
    """Validated measurements for one initial C1 API request."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    preflight_latency_ms: float = Field(ge=0)
    generation_latency_ms: float = Field(ge=0)
    counted_input_tokens: int = Field(ge=0, strict=True)
    generation_input_tokens: int = Field(ge=0, strict=True)
    output_tokens: int = Field(ge=0, strict=True)

    @field_validator("preflight_latency_ms", "generation_latency_ms")
    @classmethod
    def validate_finite_latency(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Request latencies must be finite.")
        return value


class CheckpointMetadata(BaseModel):
    """Provenance and resource metadata for reproducibility."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model_id: str
    model_version: Optional[str] = None
    prompt_version: Optional[str] = None
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    request_metrics: tuple[RequestMetricsRecord, ...] = ()
    checkpoint_version: str = "1.0"


class Checkpoint(BaseModel):
    """Immutable, serializable state capsule shared across branches."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    checkpoint_id: str
    task_id: str
    task: TaskData
    execution_state: ExecutionState
    metadata: CheckpointMetadata

    @field_validator("checkpoint_id", "task_id")
    @classmethod
    def validate_identifiers(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
            raise ValueError(
                "Identifiers may contain only letters, numbers, '_' and '-'."
            )
        return value
