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

    @property
    def total_request_latency_ms(self) -> float:
        """Total time spent in preflight and generation."""
        return self.preflight_latency_ms + self.generation_latency_ms
