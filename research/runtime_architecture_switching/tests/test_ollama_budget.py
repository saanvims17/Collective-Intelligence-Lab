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


@pytest.mark.parametrize("request_bytes", [14581, 15000])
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
        max_preflight_request_bytes=15000,
        request_attempts=attempts,
    )
    assert response["prompt_eval_count"] == 2935
    assert len(client.calls) == 1
    assert attempts[0].status == "succeeded"
    assert attempts[0].request_bytes == request_bytes


@pytest.mark.parametrize("request_bytes", [15001, 15852, 16384, 16385])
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
    expected_error = (
        "per-call byte ceiling"
        if request_bytes > 16384
        else "calibrated preflight byte threshold"
    )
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


def test_preflight_threshold_is_bounded_by_hard_byte_ceiling():
    with pytest.raises(ValueError, match="cannot exceed"):
        OllamaConfig(max_preflight_request_bytes_per_call=16385)


def test_request_diagnostic_records_utf8_bytes_and_message_fingerprint(monkeypatch):
    import hashlib
    import json
    import agent.ollama_budget as module

    messages = [
        {"role": "system", "content": "rules"},
        {"role": "assistant", "content": "prior 🧠"},
        {"role": "user", "content": "café 🌱"},
    ]
    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}}
    monkeypatch.setattr(
        module, "serialized_request_size_bytes",
        lambda *args, **kwargs: 1234,
    )
    diagnostics = []

    chat_with_condition_budget(
        FakeClient(),
        messages=messages,
        output_schema=schema,
        condition_budget=None,
        max_input_tokens=3072,
        max_output_tokens=512,
        max_request_bytes=16384,
        max_preflight_request_bytes=15000,
        request_diagnostics=diagnostics,
    )

    item = diagnostics[0]
    assert item.message_count == 3
    assert dict(item.role_content_bytes) == {
        "system": len("rules".encode("utf-8")),
        "assistant": len("prior 🧠".encode("utf-8")),
        "user": len("café 🌱".encode("utf-8")),
    }
    assert item.assistant_history_bytes == len("prior 🧠".encode("utf-8"))
    assert item.current_user_message_bytes == len("café 🌱".encode("utf-8"))
    assert item.output_schema_bytes == len(
        json.dumps(schema, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    assert item.fixed_overhead_bytes == 512
    assert item.total_serialized_request_bytes == 1234
    expected_hash = hashlib.sha256(
        json.dumps(messages, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    assert item.messages_sha256 == expected_hash


def test_request_diagnostic_is_captured_before_preflight_rejection(monkeypatch):
    import agent.ollama_budget as module

    monkeypatch.setattr(
        module, "serialized_request_size_bytes",
        lambda *args, **kwargs: 15852,
    )
    client = FakeClient()
    diagnostics = []

    with pytest.raises(BudgetExceededError, match="calibrated preflight byte threshold"):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "fixture"}],
            output_schema={"type": "object"},
            condition_budget=None,
            max_input_tokens=3072,
            max_output_tokens=512,
            max_request_bytes=16384,
            max_preflight_request_bytes=15000,
            request_diagnostics=diagnostics,
        )

    assert len(diagnostics) == 1
    assert diagnostics[0].total_serialized_request_bytes == 15852
    assert client.calls == []


def test_diagnostic_storage_failure_does_not_block_request(monkeypatch):
    import agent.ollama_budget as module

    class BrokenDiagnostics(list):
        def append(self, item):
            raise RuntimeError("diagnostic storage unavailable")

    monkeypatch.setattr(
        module, "serialized_request_size_bytes",
        lambda *args, **kwargs: 1234,
    )
    client = FakeClient()

    response = chat_with_condition_budget(
        client,
        messages=[{"role": "user", "content": "fixture"}],
        output_schema={"type": "object"},
        condition_budget=None,
        max_input_tokens=3072,
        max_output_tokens=512,
        max_request_bytes=16384,
        max_preflight_request_bytes=15000,
        request_diagnostics=BrokenDiagnostics(),
    )

    assert response["prompt_eval_count"] == 2935
    assert len(client.calls) == 1
