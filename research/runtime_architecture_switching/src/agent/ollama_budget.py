"""Shared local-Ollama request-size and actual-token budget helpers."""
from __future__ import annotations

from time import perf_counter_ns
from typing import Any
import hashlib
import json

from .request_metrics import RequestAttempt
from .request_diagnostics import RequestDiagnostic

from budget.guard import (
    BudgetExceededError,
    BudgetOverrunError,
    ConditionTokenBudget,
    serialized_request_size_bytes,
)


def chat_with_condition_budget(
    client: Any,
    *,
    messages: list[dict[str, str]],
    output_schema: dict,
    condition_budget: ConditionTokenBudget | None,
    max_input_tokens: int,
    max_output_tokens: int,
    max_request_bytes: int,
    max_preflight_request_bytes: int | None = None,
    request_attempts: list[RequestAttempt] | None = None,
    request_diagnostics: list[RequestDiagnostic] | None = None,
) -> dict:
    """Guard serialized request size and reconcile actual model token usage.

    The preflight estimator is a UTF-8 byte count, not a tokenizer. It is used
    only as a request-size safety ceiling. The full per-call input-token
    allowance is reserved before dispatch, then reconciled against Ollama's
    actual prompt_eval_count. Output capacity is reserved at its hard cap.
    Any ambiguous post-dispatch failure retains the reservation and halts the
    condition rather than releasing potentially consumed capacity.
    """
    preflight_started = perf_counter_ns()
    reservation_id = None
    request_size_bytes: int | None = None
    preflight_byte_limit = (
        max_request_bytes
        if max_preflight_request_bytes is None
        else max_preflight_request_bytes
    )
    if (
        type(preflight_byte_limit) is not int
        or preflight_byte_limit < 1
        or preflight_byte_limit > max_request_bytes
    ):
        raise ValueError(
            "max_preflight_request_bytes must be a positive integer no greater "
            "than max_request_bytes."
        )
    try:
        request_size_bytes = serialized_request_size_bytes(
            messages,
            schema=output_schema,
            overhead_bytes=512,
        )
        if request_diagnostics is not None:
            try:
                role_totals: dict[str, int] = {}
                for message in messages:
                    role = str(message.get("role", "unknown"))
                    content_bytes = len(
                        str(message.get("content", "")).encode("utf-8")
                    )
                    role_totals[role] = role_totals.get(role, 0) + content_bytes

                assistant_history_bytes = sum(
                    len(str(message.get("content", "")).encode("utf-8"))
                    for message in messages
                    if message.get("role") == "assistant"
                )
                latest_user = next(
                    (m for m in reversed(messages) if m.get("role") == "user"),
                    None,
                )
                current_user_bytes = (
                    len(str(latest_user.get("content", "")).encode("utf-8"))
                    if latest_user is not None else 0
                )
                schema_json = json.dumps(
                    output_schema, ensure_ascii=False,
                    separators=(",", ":"), default=str,
                )
                messages_json = json.dumps(
                    messages, ensure_ascii=False,
                    separators=(",", ":"), default=str,
                )
                request_diagnostics.append(RequestDiagnostic(
                    message_count=len(messages),
                    role_content_bytes=tuple(sorted(role_totals.items())),
                    assistant_history_bytes=assistant_history_bytes,
                    current_user_message_bytes=current_user_bytes,
                    output_schema_bytes=len(schema_json.encode("utf-8")),
                    fixed_overhead_bytes=512,
                    total_serialized_request_bytes=request_size_bytes,
                    messages_sha256=hashlib.sha256(
                        messages_json.encode("utf-8")
                    ).hexdigest(),
                ))
            except Exception:
                # Diagnostics are best-effort and must not alter request execution.
                pass
        if request_size_bytes > max_request_bytes:
            raise BudgetExceededError(
                "Ollama serialized request exceeds the per-call byte ceiling: "
                f"{request_size_bytes}/{max_request_bytes} bytes."
            )
        if request_size_bytes > preflight_byte_limit:
            raise BudgetExceededError(
                "Ollama serialized request exceeds the calibrated preflight byte threshold: "
                f"{request_size_bytes}/{preflight_byte_limit} bytes "
                f"(hard ceiling {max_request_bytes} bytes)."
            )
        verify_model_digest = getattr(client, "verify_model_digest", None)
        if callable(verify_model_digest):
            verify_model_digest()
        if condition_budget is not None:
            reservation_id = condition_budget.reserve(
                input_tokens=max_input_tokens,
                output_tokens=max_output_tokens,
            )
    except Exception as exc:
        if request_attempts is not None:
            request_attempts.append(
                RequestAttempt(
                    phase="preflight",
                    status="failed",
                    latency_ms=(perf_counter_ns() - preflight_started) / 1_000_000,
                    error_type=type(exc).__name__,
                    request_bytes=request_size_bytes,
                )
            )
        raise

    if request_attempts is not None:
        request_attempts.append(
            RequestAttempt(
                phase="preflight",
                status="succeeded",
                latency_ms=(perf_counter_ns() - preflight_started) / 1_000_000,
                request_bytes=request_size_bytes,
            )
        )

    generation_started = perf_counter_ns()
    try:
        response = client.chat(messages=messages, output_schema=output_schema)
    except Exception as exc:
        if reservation_id is not None:
            condition_budget.retain_reservation(reservation_id)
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

    if not isinstance(response, dict):
        if reservation_id is not None:
            condition_budget.retain_reservation(reservation_id)
        if request_attempts is not None:
            request_attempts.append(
                RequestAttempt(
                    phase="generation",
                    status="failed",
                    latency_ms=(perf_counter_ns() - generation_started) / 1_000_000,
                    error_type="InvalidResponseType",
                )
            )
        raise RuntimeError("Ollama response must be a JSON object.")

    prompt_tokens = response.get("prompt_eval_count")
    output_tokens = response.get("eval_count")
    if request_attempts is not None:
        request_attempts.append(
            RequestAttempt(
                phase="generation",
                status="succeeded",
                latency_ms=(perf_counter_ns() - generation_started) / 1_000_000,
                counted_input_tokens=(
                    prompt_tokens
                    if type(prompt_tokens) is int and prompt_tokens >= 0
                    else None
                ),
                counted_output_tokens=(
                    output_tokens
                    if type(output_tokens) is int and output_tokens >= 0
                    else None
                ),
            )
        )

    if (
        type(prompt_tokens) is not int or prompt_tokens < 0
        or type(output_tokens) is not int or output_tokens < 0
    ):
        if reservation_id is not None:
            condition_budget.retain_reservation(reservation_id)
            raise RuntimeError(
                "Ollama response is missing valid token counts; condition budget halted."
            )
        raise RuntimeError("Ollama response is missing valid token counts.")

    # Per-call token ceilings apply to checkpoint, A, and B requests too.
    # Those diagnostic paths do not have a shared C/D condition pool, but
    # they must still fail closed on Ollama-reported per-call overruns.
    if reservation_id is None:
        if prompt_tokens > max_input_tokens or output_tokens > max_output_tokens:
            raise BudgetOverrunError(
                "Ollama-reported usage exceeded a per-call token ceiling "
                f"(input {prompt_tokens}/{max_input_tokens}, "
                f"output {output_tokens}/{max_output_tokens})."
            )
        return response

    # record_usage reconciles the pool and also halts if either actual count
    # exceeds the reserved per-call allowance or the aggregate condition cap.
    condition_budget.record_usage(
        reservation_id,
        input_tokens=prompt_tokens,
        output_tokens=output_tokens,
    )
    return response
