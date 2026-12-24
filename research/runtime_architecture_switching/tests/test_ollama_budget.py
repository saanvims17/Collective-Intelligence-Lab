"""Offline regression tests for the local-Ollama byte preflight gate."""

import pytest

from agent.ollama_budget import chat_with_condition_budget
from agent.ollama_config import OllamaConfig
from budget.guard import BudgetExceededError, BudgetOverrunError, ConditionTokenBudget


class FakeClient:
    def __init__(self):
        self.calls = []

    def chat(self, *, messages, output_schema):
        self.calls.append((messages, output_schema))
        return {"prompt_eval_count": 2935, "eval_count": 135}


@pytest.mark.parametrize("request_bytes", [14581, 15000, 15852, 16384])
def test_observed_in_budget_request_sizes_pass_preflight(monkeypatch, request_bytes):
    import agent.ollama_budget as module

    monkeypatch.setattr(
        module, "serialized_request_size_bytes",
        lambda *args, **kwargs: request_bytes,
    )
    client = FakeClient()
    attempts = []
    response = chat_with_condition_budget(
        client,
        messages=[{"role": "user", "content": "fixture"}],
        output_schema={"type": "object"},
        condition_budget=None,
        max_input_tokens=3072,
        max_output_tokens=512,
        max_request_bytes=16384,
        max_preflight_request_bytes=16384,
        request_attempts=attempts,
    )
    assert response["prompt_eval_count"] == 2935
    assert len(client.calls) == 1
    assert attempts[0].status == "succeeded"
    assert attempts[0].request_bytes == request_bytes


@pytest.mark.parametrize("request_bytes", [16385])
def test_over_threshold_request_is_rejected_before_generation(
    monkeypatch, request_bytes
):
    import agent.ollama_budget as module

    monkeypatch.setattr(
        module, "serialized_request_size_bytes",
        lambda *args, **kwargs: request_bytes,
    )
    client = FakeClient()
    attempts = []
    expected_error = "per-call byte ceiling"
    with pytest.raises(BudgetExceededError, match=expected_error):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "fixture"}],
            output_schema={"type": "object"},
            condition_budget=None,
            max_input_tokens=3072,
            max_output_tokens=512,
            max_request_bytes=16384,
            max_preflight_request_bytes=15000,
            request_attempts=attempts,
        )
    assert client.calls == []
    assert attempts[0].phase == "preflight"
    assert attempts[0].status == "failed"
    assert attempts[0].request_bytes == request_bytes


def test_methodological_preflight_and_hard_limits_can_be_equal():
    config = OllamaConfig(
        max_preflight_request_bytes_per_call=16384,
        max_request_bytes_per_call=16384,
    )
    assert config.max_preflight_request_bytes_per_call == config.max_request_bytes_per_call



class TokenizingFakeClient(FakeClient):
    requires_tokenizer_preflight = True

    def __init__(self, token_count, generation_token_count=2935):
        super().__init__()
        self.token_count = token_count
        self.generation_token_count = generation_token_count

    def preflight_input_token_count(self, *, messages, output_schema):
        return self.token_count

    def chat(self, *, messages, output_schema):
        self.calls.append((messages, output_schema))
        return {
            "prompt_eval_count": self.generation_token_count,
            "eval_count": 135,
        }


def _run_tokenizer_preflight(client, attempts, *, max_input_tokens=3072):
    return chat_with_condition_budget(
        client,
        messages=[{"role": "user", "content": "fixture"}],
        output_schema={"type": "object"},
        condition_budget=None,
        max_input_tokens=max_input_tokens,
        max_output_tokens=512,
        max_request_bytes=16384,
        max_preflight_request_bytes=16384,
        request_attempts=attempts,
    )


def test_exact_tokenizer_preflight_blocks_oversized_prompt_before_generation(monkeypatch):
    import agent.ollama_budget as module

    monkeypatch.setattr(module, "serialized_request_size_bytes", lambda *a, **k: 100)
    client = TokenizingFakeClient(token_count=3073)
    attempts = []

    with pytest.raises(BudgetExceededError, match="input-token ceiling"):
        _run_tokenizer_preflight(client, attempts)

    assert client.calls == []
    assert attempts[0].phase == "preflight"
    assert attempts[0].status == "failed"
    assert attempts[0].counted_input_tokens == 3073


def test_exact_tokenizer_preflight_reconciles_with_generation_usage(monkeypatch):
    import agent.ollama_budget as module

    monkeypatch.setattr(module, "serialized_request_size_bytes", lambda *a, **k: 100)
    client = TokenizingFakeClient(token_count=2935)
    attempts = []

    response = _run_tokenizer_preflight(client, attempts)

    assert response["prompt_eval_count"] == 2935
    assert len(client.calls) == 1
    assert attempts[0].status == "succeeded"
    assert attempts[0].counted_input_tokens == 2935


def test_tokenizer_generation_count_mismatch_fails_closed(monkeypatch):
    import agent.ollama_budget as module

    monkeypatch.setattr(module, "serialized_request_size_bytes", lambda *a, **k: 100)
    client = TokenizingFakeClient(token_count=2934, generation_token_count=2935)
    attempts = []

    with pytest.raises(BudgetOverrunError, match="does not match"):
        _run_tokenizer_preflight(client, attempts)

    assert len(client.calls) == 1


def test_required_tokenizer_preflight_fails_closed_when_method_is_missing(monkeypatch):
    import agent.ollama_budget as module

    monkeypatch.setattr(module, "serialized_request_size_bytes", lambda *a, **k: 100)

    class MissingTokenizerClient(FakeClient):
        requires_tokenizer_preflight = True

    client = MissingTokenizerClient()
    attempts = []
    with pytest.raises(BudgetExceededError, match="unavailable"):
        _run_tokenizer_preflight(client, attempts)

    assert client.calls == []


def test_protocol_1_0_default_keeps_tokenizer_preflight_disabled():
    assert OllamaConfig().require_tokenizer_preflight is False



def test_tokenizer_generation_count_mismatch_reconciles_then_halts_condition(monkeypatch):
    import agent.ollama_budget as module

    monkeypatch.setattr(module, "serialized_request_size_bytes", lambda *a, **k: 100)
    client = TokenizingFakeClient(token_count=2934, generation_token_count=2935)
    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=10_000,
        output_token_limit=2_000,
    )
    attempts = []

    with pytest.raises(BudgetOverrunError, match="does not match"):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "fixture"}],
            output_schema={"type": "object"},
            condition_budget=budget,
            max_input_tokens=3072,
            max_output_tokens=512,
            max_request_bytes=16384,
            max_preflight_request_bytes=16384,
            request_attempts=attempts,
        )

    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 2935
    assert snapshot["output_tokens_used"] == 135
    assert snapshot["halted"] is True
    assert snapshot["pending_calls"] == 0
