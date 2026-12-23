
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
    generation_http_latency_ms: float | None = None

    def __post_init__(self) -> None:
        latencies = [
            self.preflight_latency_ms,
            self.generation_latency_ms,
        ]

        if self.generation_http_latency_ms is not None:
            latencies.append(self.generation_http_latency_ms)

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

    @property
    def total_request_latency_ms(self) -> float:
        """Total time spent in preflight and generation, measured wall-clock."""

        generation_time = (
            self.generation_http_latency_ms
            if self.generation_http_latency_ms is not None
            else self.generation_latency_ms
        )

        return self.preflight_latency_ms + generation_time


@dataclass(frozen=True)
class RequestAttempt:
    """Outcome and latency for one preflight or generation HTTP attempt."""

    phase: str
    status: str
    latency_ms: float
    counted_input_tokens: int | None = None
    error_type: str | None = None

    def __post_init__(self) -> None:
        if self.phase not in {"preflight", "generation"}:
            raise ValueError("Request phase must be preflight or generation.")

        if self.status not in {"succeeded", "failed"}:
            raise ValueError("Request status must be succeeded or failed.")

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

        if self.status == "failed" and not self.error_type:
            raise ValueError("Failed attempts must record an error type.")

        if self.status == "succeeded" and self.error_type is not None:
            raise ValueError("Successful attempts cannot have an error type.")
