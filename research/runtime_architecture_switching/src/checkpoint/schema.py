"""Validated, immutable checkpoint data structures.

Only observable execution artifacts are stored. Hidden chain-of-thought and
evaluator-only labels must never be included in a checkpoint.
"""

from enum import Enum
import math
import re
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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
    reasoning_tokens: int | None = Field(default=None, ge=0, strict=True)

    @field_validator("preflight_latency_ms", "generation_latency_ms")
    @classmethod
    def validate_finite_latency(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Request latencies must be finite.")
        return value


class RequestAttemptRecord(BaseModel):
    """Validated outcome of one API preflight or generation attempt."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    phase: str
    status: str
    latency_ms: float = Field(ge=0)
    counted_input_tokens: int | None = Field(default=None, ge=0, strict=True)
    reservation_id: str | None = None
    error_type: str | None = None

    @field_validator("phase")
    @classmethod
    def validate_phase(cls, value: str) -> str:
        if value not in {"preflight", "generation"}:
            raise ValueError("Invalid request-attempt phase.")
        return value

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        if value not in {"succeeded", "failed", "unknown"}:
            raise ValueError("Invalid request-attempt status.")
        return value

    @field_validator("reservation_id")
    @classmethod
    def validate_reservation_id(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Reservation IDs must be non-empty when provided.")
        return value

    @field_validator("latency_ms")
    @classmethod
    def validate_finite_latency(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Attempt latency must be finite.")
        return value

    @model_validator(mode="after")
    def validate_error_metadata(self) -> "RequestAttemptRecord":
        if self.status in {"failed", "unknown"} and not self.error_type:
            raise ValueError("Failed or unknown attempts must record an error type.")
        if self.status == "succeeded" and self.error_type is not None:
            raise ValueError("Successful attempts cannot have an error type.")
        return self

class InitialExecutionFailureRecord(BaseModel):
    """Auditable failure record for C1 execution before checkpoint creation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    task_id: str
    model_id: str
    model_version: Optional[str] = None
    prompt_version: Optional[str] = None

    started_at: str
    failed_at: str
    failure_stage: str

    request_attempts: tuple[RequestAttemptRecord, ...] = ()
    budget_audit: dict[str, object] | None = None

    exception_type: str
    exception_message: str
    exception_traceback: str

    @field_validator("run_id", "task_id")
    @classmethod
    def validate_identifiers(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
            raise ValueError(
                "Identifiers may contain only letters, numbers, '_' and '-'."
            )
        return value

    @field_validator("model_id", "failure_stage", "exception_type")
    @classmethod
    def validate_required_strings(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("This field must be a non-empty string.")
        return value

    @field_validator("exception_traceback")
    @classmethod
    def validate_traceback(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Exception traceback must not be empty.")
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
    request_attempts: tuple[RequestAttemptRecord, ...] = ()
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
