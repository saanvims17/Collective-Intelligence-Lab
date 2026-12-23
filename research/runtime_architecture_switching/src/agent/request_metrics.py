
"""Immutable timing and token metrics for one API generation request."""

from dataclasses import dataclass
import math
from typing import Any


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
    counted_output_tokens: int | None = None
    request_bytes: int | None = None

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

        for field_name, value in (
            ("counted_output_tokens", self.counted_output_tokens),
            ("request_bytes", self.request_bytes),
        ):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(f"{field_name} must be a non-negative integer.")
        if self.phase == "preflight" and (
            self.counted_input_tokens is not None
            or self.counted_output_tokens is not None
        ):
            raise ValueError("Preflight attempts cannot record generation token usage.")
        if self.phase == "generation" and self.request_bytes is not None:
            raise ValueError("Generation attempts cannot record preflight request bytes.")

def ollama_request_metrics(
    response: dict[str, Any],
    attempts: list[RequestAttempt],
) -> RequestMetrics:
    """Build complete request metrics from Ollama usage and HTTP attempts.

    generation_latency_ms is Ollama's model-evaluation duration when
    supplied; generation_http_latency_ms is the measured HTTP wall-clock
    duration. Preflight latency covers request-size and model-identity checks.
    """
    if not isinstance(response, dict):
        raise TypeError("Ollama response must be a JSON object.")

    prompt_tokens = response.get("prompt_eval_count")
    output_tokens = response.get("eval_count")
    if (
        type(prompt_tokens) is not int or prompt_tokens < 0
        or type(output_tokens) is not int or output_tokens < 0
    ):
        raise RuntimeError("Ollama response is missing valid token counts.")

    generation_attempt = next(
        (item for item in reversed(attempts) if item.phase == "generation"),
        None,
    )
    preflight_attempt = next(
        (item for item in reversed(attempts) if item.phase == "preflight"),
        None,
    )
    if (
        generation_attempt is None
        or generation_attempt.status != "succeeded"
        or preflight_attempt is None
        or preflight_attempt.status != "succeeded"
    ):
        raise RuntimeError(
            "A successful Ollama request requires successful preflight and generation attempts."
        )
    if type(preflight_attempt.request_bytes) is not int or preflight_attempt.request_bytes < 1:
        raise RuntimeError("Successful Ollama preflight must record accounted request bytes.")
    if (
        generation_attempt.counted_input_tokens != prompt_tokens
        or generation_attempt.counted_output_tokens != output_tokens
    ):
        raise RuntimeError(
            "Generation attempt token counts do not match the Ollama response usage."
        )

    http_latency_ms = generation_attempt.latency_ms
    eval_duration_ns = response.get("eval_duration")
    model_eval_latency_ms = (
        eval_duration_ns / 1_000_000
        if type(eval_duration_ns) is int and eval_duration_ns >= 0
        else http_latency_ms
    )
    return RequestMetrics(
        preflight_latency_ms=preflight_attempt.latency_ms,
        generation_latency_ms=model_eval_latency_ms,
        generation_http_latency_ms=http_latency_ms,
        counted_input_tokens=prompt_tokens,
        generation_input_tokens=prompt_tokens,
        output_tokens=output_tokens,
    )
