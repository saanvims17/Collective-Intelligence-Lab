"""Immutable timing and token metrics for one API generation request."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class RequestMetrics:
    """Measurements collected around one preflight + generation request."""

    preflight_latency_ms: float
    generation_latency_ms: float
    counted_input_tokens: int
    generation_input_tokens: int
    output_tokens: int
    reasoning_tokens: int | None = None

    def __post_init__(self) -> None:
        latencies = (
            self.preflight_latency_ms,
            self.generation_latency_ms,
        )

        if any(
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
            or value < 0
            for value in latencies
        ):
            raise ValueError("Request latencies must be finite and non-negative.")

        token_counts = (
            self.counted_input_tokens,
            self.generation_input_tokens,
            self.output_tokens,
        )

        if any(type(value) is not int or value < 0 for value in token_counts):
            raise ValueError("Request token counts must be non-negative integers.")
        if self.reasoning_tokens is not None and (
            type(self.reasoning_tokens) is not int or self.reasoning_tokens < 0
        ):
            raise ValueError("Reasoning tokens must be a non-negative integer when available.")

    @property
    def total_request_latency_ms(self) -> float:
        """Total time spent in preflight and generation."""
        return self.preflight_latency_ms + self.generation_latency_ms



@dataclass(frozen=True)
class RequestAttempt:
    """Outcome and latency for one preflight or generation HTTP attempt.

    ``unknown`` means the client raised after dispatch may have begun, so the
    provider may have processed and billed the generation request.
    """

    phase: str
    status: str
    latency_ms: float
    counted_input_tokens: int | None = None
    reservation_id: str | None = None
    error_type: str | None = None

    def __post_init__(self) -> None:
        if self.phase not in {"preflight", "generation"}:
            raise ValueError("Request phase must be preflight or generation.")
        if self.status not in {"succeeded", "failed", "unknown"}:
            raise ValueError("Request status must be succeeded, failed, or unknown.")
        if (
            not isinstance(self.latency_ms, (int, float))
            or isinstance(self.latency_ms, bool)
            or not math.isfinite(self.latency_ms)
            or self.latency_ms < 0
        ):
            raise ValueError("Attempt latency must be finite and non-negative.")
        if self.counted_input_tokens is not None and (
            type(self.counted_input_tokens) is not int
            or self.counted_input_tokens < 0
        ):
            raise ValueError("Counted input tokens must be a non-negative integer.")
        if self.reservation_id is not None and not self.reservation_id.strip():
            raise ValueError("Reservation IDs must be non-empty when provided.")
        if self.status in {"failed", "unknown"} and not self.error_type:
            raise ValueError("Failed or unknown attempts must record an error type.")
        if self.status == "succeeded" and self.error_type is not None:
            raise ValueError("Successful attempts cannot have an error type.")
