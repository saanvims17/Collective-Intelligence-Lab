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
    """Task information shared across all branches."""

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
    """Validated measurements for one initial C1 generation request."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    preflight_latency_ms: float = Field(ge=0)
    generation_latency_ms: float = Field(ge=0)
    generation_http_latency_ms: float | None = Field(default=None, ge=0)
    counted_input_tokens: int = Field(ge=0, strict=True)
    generation_input_tokens: int = Field(ge=0, strict=True)
    output_tokens: int = Field(ge=0, strict=True)

    @field_validator(
        "preflight_latency_ms",
        "generation_latency_ms",
        "generation_http_latency_ms",
        mode="before",
    )
    @classmethod
    def reject_boolean_latencies(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Boolean values are not valid latency measurements.")
        return value

    @field_validator(
        "preflight_latency_ms",
        "generation_latency_ms",
        "generation_http_latency_ms",
    )
    @classmethod
    def validate_finite_latency(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Request latencies must be finite.")
        return value


class RequestAttemptRecord(BaseModel):
    """Validated outcome of one local preflight or generation attempt."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    phase: str
    status: str
    latency_ms: float = Field(ge=0)
    counted_input_tokens: int | None = Field(default=None, ge=0, strict=True)
    error_type: str | None = None
    counted_output_tokens: int | None = Field(default=None, ge=0, strict=True)
    request_bytes: int | None = Field(default=None, ge=0, strict=True)

    @field_validator("phase")
    @classmethod
    def validate_phase(cls, value: str) -> str:
        if value not in {"preflight", "generation"}:
            raise ValueError("Invalid request-attempt phase.")
        return value

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        if value not in {"succeeded", "failed"}:
            raise ValueError("Invalid request-attempt status.")
        return value

    @field_validator("latency_ms", mode="before")
    @classmethod
    def reject_boolean_latency(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Boolean values are not valid latency measurements.")
        return value

    @field_validator("latency_ms")
    @classmethod
    def validate_finite_latency(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Attempt latency must be finite.")
        return value

    @model_validator(mode="after")
    def validate_error_metadata(self) -> "RequestAttemptRecord":
        if self.status == "failed" and not self.error_type:
            raise ValueError("Failed attempts must record an error type.")
        if self.status == "succeeded" and self.error_type is not None:
            raise ValueError("Successful attempts cannot have an error type.")
        if self.phase == "preflight" and (
            self.counted_input_tokens is not None
            or self.counted_output_tokens is not None
        ):
            raise ValueError("Preflight records cannot contain generation token usage.")
        if self.phase == "generation" and self.request_bytes is not None:
            raise ValueError("Generation records cannot contain preflight request bytes.")
        return self


class CheckpointMetadata(BaseModel):
    """Provenance and resource metadata for reproducibility."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model_id: str
    model_version: Optional[str] = None
    model_digest: Optional[str] = None
    prompt_version: Optional[str] = None
    input_tokens: int = Field(ge=0, strict=True)
    output_tokens: int = Field(ge=0, strict=True)
    request_metrics: tuple[RequestMetricsRecord, ...] = ()
    request_attempts: tuple[RequestAttemptRecord, ...] = ()
    checkpoint_version: str = "1.0"

    @field_validator("model_id")
    @classmethod
    def validate_model_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("model_id must be non-empty.")
        return value

    @field_validator("model_digest")
    @classmethod
    def validate_model_digest(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("model_digest must be a 64-character lowercase SHA-256 digest.")
        return value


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
