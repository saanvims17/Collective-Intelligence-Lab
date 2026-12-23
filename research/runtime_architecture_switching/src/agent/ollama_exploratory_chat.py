"""Opt-in Ollama chat path guarded by the exploratory token policy.

This path is separate from the approved technical-pilot helper. Preflight
counts rendered chat messages with the pinned local tokenizer and separately
applies the established serialized-request byte ceiling to messages, schema,
and fixed overhead. The output schema is not counted as model tokens because
its treatment by Ollama/MLX prompt accounting has not been established. Provider-reported prompt_eval_count/eval_count are
recorded and reconciled after each completed request.
"""
from __future__ import annotations

from time import perf_counter_ns
from typing import Any

from .ollama_exploratory_budget import (
    ExploratoryConditionBudget,
    ExploratoryBudgetOverrun,
)
from budget.guard import BudgetExceededError, conservative_input_token_estimate

from .ollama_prompt_estimator import OllamaPromptEstimator
from .request_metrics import RequestAttempt


class ExploratoryRequestError(RuntimeError):
    """Raised when an exploratory request cannot be safely reconciled."""


def chat_with_exploratory_budget(
    client: Any,
    *,
    messages: list[dict[str, str]],
    output_schema: dict,
    condition_budget: ExploratoryConditionBudget,
    prompt_estimator: OllamaPromptEstimator,
    request_attempts: list[RequestAttempt] | None = None,
) -> dict:
    """Estimate, reserve, dispatch, and reconcile one exploratory Ollama call.

    Reservations use the policy's hard per-call maximum before dispatch.
    An exception after dispatch is treated as ambiguous: the reservation is
    retained and the entire condition is halted. Missing provider usage is
    handled the same way. Actual usage is recorded before any overrun is raised.
    """
    if condition_budget is None:
        raise ValueError("An exploratory condition budget is required.")
    if prompt_estimator is None:
        raise ValueError("A pinned local prompt estimator is required.")

    preflight_started = perf_counter_ns()
    reservation_id = None
    try:
        estimate = prompt_estimator.estimate(messages)
        config = getattr(client, "config", None)
        max_request_bytes = getattr(config, "max_request_bytes_per_call", None)
        if type(max_request_bytes) is not int or max_request_bytes <= 0:
            raise ValueError(
                "Client must expose a positive max_request_bytes_per_call."
            )
        request_size_bytes = conservative_input_token_estimate(
            messages,
            schema=output_schema,
            overhead_bytes=512,
        )
        if request_size_bytes > max_request_bytes:
            raise BudgetExceededError(
                "Ollama serialized request exceeds the per-call byte ceiling: "
                f"{request_size_bytes}/{max_request_bytes} bytes."
            )
        configured_output = getattr(config, "max_output_tokens", None)
        if (
            configured_output is not None
            and configured_output != condition_budget.policy.output_tokens_per_call
        ):
            raise ValueError(
                "Client output-token cap does not match exploratory budget policy."
            )
        verify_model_digest = getattr(client, "verify_model_digest", None)
        if callable(verify_model_digest):
            verify_model_digest()
        reservation_id, warning = condition_budget.reserve(
            estimated_input_tokens=estimate.token_count
        )
    except Exception as exc:
        if request_attempts is not None:
            request_attempts.append(
                RequestAttempt(
                    phase="preflight",
                    status="failed",
                    latency_ms=(perf_counter_ns() - preflight_started) / 1_000_000,
                    error_type=type(exc).__name__,
                )
            )
        raise

    if request_attempts is not None:
        request_attempts.append(
            RequestAttempt(
                phase="preflight",
                status="succeeded",
                latency_ms=(perf_counter_ns() - preflight_started) / 1_000_000,
                counted_input_tokens=estimate.token_count,
            )
        )

    generation_started = perf_counter_ns()
    try:
        response = client.chat(messages=messages, output_schema=output_schema)
    except Exception as exc:
        condition_budget.retain_ambiguous(reservation_id)
        if request_attempts is not None:
            request_attempts.append(
                RequestAttempt(
                    phase="generation",
                    status="failed",
                    latency_ms=(perf_counter_ns() - generation_started) / 1_000_000,
                    error_type=type(exc).__name__,
                )
            )
        raise

    generation_latency = (perf_counter_ns() - generation_started) / 1_000_000
    prompt_tokens = response.get("prompt_eval_count") if isinstance(response, dict) else None
    output_tokens = response.get("eval_count") if isinstance(response, dict) else None

    if request_attempts is not None:
        request_attempts.append(
            RequestAttempt(
                phase="generation",
                status="succeeded",
                latency_ms=generation_latency,
                counted_input_tokens=(
                    prompt_tokens
                    if type(prompt_tokens) is int and prompt_tokens >= 0
                    else None
                ),
            )
        )

    if (
        type(prompt_tokens) is not int or prompt_tokens < 0
        or type(output_tokens) is not int or output_tokens < 0
    ):
        condition_budget.retain_ambiguous(reservation_id)
        raise ExploratoryRequestError(
            "Ollama response lacks valid prompt_eval_count/eval_count; "
            "the reservation is retained and the condition is halted."
        )

    condition_budget.reconcile(
        reservation_id,
        actual_input_tokens=prompt_tokens,
        actual_output_tokens=output_tokens,
    )
    return response
