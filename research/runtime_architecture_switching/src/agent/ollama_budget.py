"""Shared local-Ollama token reservation helpers."""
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
) -> dict:
    """Reserve a conservative input allowance and a hard output cap per call.

    Ollama-reported prompt/evaluation counts reconcile the reservation after a
    completed response. Any exception after dispatch is treated as ambiguous:
    the reservation is retained and that condition is halted.
    """
    if condition_budget is None:
        return client.chat(messages=messages, output_schema=output_schema)

    estimated_input = conservative_input_token_estimate(
        messages,
        schema=output_schema,
        overhead_bytes=512,
    )
    if estimated_input > max_input_tokens:
        raise BudgetExceededError(
            "Ollama request input estimate exceeds the per-call input allowance: "
            f"{estimated_input}/{max_input_tokens} tokens."
        )
    input_reservation = estimated_input
    reservation_id = condition_budget.reserve(
        input_tokens=input_reservation,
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
