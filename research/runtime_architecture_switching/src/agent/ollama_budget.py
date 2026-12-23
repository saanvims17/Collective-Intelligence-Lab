"""Shared local-Ollama request-size and actual-token budget helpers."""
from __future__ import annotations

from typing import Any

from budget.guard import (
    BudgetExceededError,
    ConditionTokenBudget,
    conservative_input_token_estimate,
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
) -> dict:
    """Guard serialized request size and reconcile actual model token usage.

    The preflight estimator is a UTF-8 byte count, not a tokenizer. It is used
    only as a request-size safety ceiling. The full per-call input-token
    allowance is reserved before dispatch, then reconciled against Ollama's
    actual prompt_eval_count. Output capacity is reserved at its hard cap.
    Any ambiguous post-dispatch failure retains the reservation and halts the
    condition rather than releasing potentially consumed capacity.
    """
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

    if condition_budget is None:
        return client.chat(messages=messages, output_schema=output_schema)

    reservation_id = condition_budget.reserve(
        input_tokens=max_input_tokens,
        output_tokens=max_output_tokens,
    )
    try:
        response = client.chat(messages=messages, output_schema=output_schema)
    except Exception:
        condition_budget.retain_reservation(reservation_id)
        raise

    prompt_tokens = response.get("prompt_eval_count")
    output_tokens = response.get("eval_count")
    if (
        type(prompt_tokens) is not int or prompt_tokens < 0
        or type(output_tokens) is not int or output_tokens < 0
    ):
        condition_budget.retain_reservation(reservation_id)
        raise RuntimeError(
            "Ollama response is missing valid token counts; condition budget halted."
        )

    condition_budget.record_usage(
        reservation_id,
        input_tokens=prompt_tokens,
        output_tokens=output_tokens,
    )
    return response
