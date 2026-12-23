"""Offline tests for matched local-Ollama condition token budgets."""
import json

import pytest

from agent.ollama_budget import chat_with_condition_budget
from agent.ollama_config import OllamaConfig
from budget.guard import BudgetExceededError, ConditionTokenBudget


class FakeClient:
    def __init__(self, response=None, error=None):
        self.response = response or {
            "prompt_eval_count": 120,
            "eval_count": 40,
            "done": True,
            "done_reason": "stop",
        }
        self.error = error
        self.calls = 0

    def chat(self, **kwargs):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.response


def test_ollama_config_pins_approved_per_call_limits():
    config = OllamaConfig()
    assert config.max_input_tokens_per_call == 3072
    assert config.max_output_tokens == 512
    assert config.max_input_tokens_per_call + config.max_output_tokens <= config.num_ctx


def test_budgeted_chat_reconciles_actual_ollama_usage():
    budget = ConditionTokenBudget(
        condition="C",
        input_token_limit=3072 * 4,
        output_token_limit=512 * 4,
    )
    client = FakeClient()
    response = chat_with_condition_budget(
        client,
        messages=[{"role": "user", "content": "Where was the event held?"}],
        output_schema={"type": "object"},
        condition_budget=budget,
        max_input_tokens=3072,
        max_output_tokens=512,
    )
    assert response["done"] is True
    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 120
    assert snapshot["output_tokens_used"] == 40
    assert snapshot["pending_calls"] == 0
    assert snapshot["completed_calls"] == 1


def test_oversized_input_is_blocked_before_ollama_call():
    budget = ConditionTokenBudget(
        condition="C",
        input_token_limit=3072 * 4,
        output_token_limit=512 * 4,
    )
    client = FakeClient()
    with pytest.raises(BudgetExceededError, match="per-call input allowance"):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "x" * 4000}],
            output_schema={"type": "object"},
            condition_budget=budget,
            max_input_tokens=3072,
            max_output_tokens=512,
        )
    assert client.calls == 0
    assert budget.snapshot()["pending_calls"] == 0


def test_ambiguous_request_retains_reservation_and_halts_condition():
    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=3072 * 4,
        output_token_limit=512 * 4,
    )
    client = FakeClient(error=TimeoutError("synthetic timeout"))
    with pytest.raises(TimeoutError, match="synthetic timeout"):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "short prompt"}],
            output_schema={"type": "object"},
            condition_budget=budget,
            max_input_tokens=3072,
            max_output_tokens=512,
        )
    snapshot = budget.snapshot()
    assert snapshot["halted"] is True
    assert snapshot["pending_calls"] == 1
    assert snapshot["output_tokens_reserved"] == 512


def test_parallel_condition_budget_is_shared_and_capped():
    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=3072 * 4,
        output_token_limit=512 * 4,
    )
    reservations = [
        budget.reserve(input_tokens=3072, output_tokens=512)
        for _ in range(4)
    ]
    assert len(reservations) == 4
    with pytest.raises(BudgetExceededError):
        budget.reserve(input_tokens=1, output_tokens=1)
    assert budget.snapshot()["input_tokens_reserved"] == 3072 * 4
    assert budget.snapshot()["output_tokens_reserved"] == 512 * 4
