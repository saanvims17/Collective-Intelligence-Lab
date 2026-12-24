"""Offline regression tests for the local-Ollama byte preflight gate."""

import pytest

from agent.ollama_budget import chat_with_condition_budget
from agent.ollama_config import OllamaConfig
from budget.guard import BudgetExceededError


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
