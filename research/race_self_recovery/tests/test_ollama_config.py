import pytest
from urllib.error import URLError

from race_recovery.budget import ResourceBudget
from race_recovery.journal import ExecutionJournal, analyze_journal
from race_recovery.ollama import LocalQwenClient, OllamaError


def config(**updates):
    value = {
        "base_url":"http://127.0.0.1:11434",
        "model":"qwen3.5:9b",
        "expected_model_digest":"d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911",
        "max_request_bytes_per_call":16384,
        "max_input_tokens_per_call":3072,
        "max_output_tokens":512,
    }
    value.update(updates)
    return value


def make_budget(max_calls=1):
    return ResourceBudget(
        max_calls=max_calls,
        input_tokens_per_call=3072,
        output_tokens_per_call=512,
        max_total_input_tokens=max_calls * 3072,
        max_total_output_tokens=max_calls * 512,
    )


def test_client_rejects_remote_endpoint():
    with pytest.raises(ValueError, match="loopback"):
        LocalQwenClient(config(base_url="https://example.com"))


def test_client_rejects_non_qwen_model():
    with pytest.raises(ValueError, match="qwen3.5:9b"):
        LocalQwenClient(config(model="gpt-4"))


def test_ambiguous_transport_failure_consumes_call_reservation():
    class FailingOpener:
        def open(self, request, timeout=None):
            raise URLError("connection interrupted")

    client = LocalQwenClient(config())
    client.verify_model = lambda: {"model":"qwen3.5:9b"}
    client.opener = FailingOpener()
    budget = make_budget()

    with pytest.raises(OllamaError, match="ambiguous"):
        client.chat([{"role":"user","content":"hello"}], budget=budget)

    assert budget.snapshot()["dispatched_calls"] == 1


def test_exhausted_reservation_blocks_before_http_dispatch():
    class MustNotDispatch:
        def open(self, request, timeout=None):
            raise AssertionError("HTTP dispatch must not happen")

    client = LocalQwenClient(config())
    client.verify_model = lambda: {"model":"qwen3.5:9b"}
    client.opener = MustNotDispatch()
    budget = make_budget(max_calls=1)
    budget.reserve_call()

    with pytest.raises(OllamaError, match="reservation exhausted"):
        client.chat([{"role":"user","content":"hello"}], budget=budget)



def test_qwen_client_journals_dispatch_and_response(tmp_path):
    import json

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return json.dumps({
                "message":{"content":"ok"},
                "prompt_eval_count":12,
                "eval_count":7,
                "done_reason":"stop",
            }).encode()

    class FakeOpener:
        def open(self, request, timeout=None):
            return FakeResponse()

    client = LocalQwenClient(config())
    client.verify_model = lambda: {"model":"qwen3.5:9b"}
    client.opener = FakeOpener()
    budget = make_budget()
    path = tmp_path / "qwen.journal.jsonl"
    with ExecutionJournal(path, run_id="r1", task_id="t1", replicate=1) as journal:
        client.chat([{"role":"user","content":"test"}], budget=budget, journal=journal, call_label="agent_1")
        journal.append("task_execution_completed", {"input_tokens": 12, "output_tokens": 7})

    summary = analyze_journal(path)
    assert summary["dispatch_count"] == 1
    assert summary["responses_received"] == 1
    assert summary["crash_interrupted"] is False
    assert budget.actual_input_tokens == 12
    assert budget.actual_output_tokens == 7



def test_qwen_client_includes_optional_tool_schemas_in_request():
    import json

    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return json.dumps({
                "message": {"content": "done"},
                "prompt_eval_count": 8,
                "eval_count": 3,
            }).encode()

    class CapturingOpener:
        def open(self, request, timeout=None):
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            return FakeResponse()

    client = LocalQwenClient(config())
    client.verify_model = lambda: {"model": "qwen3.5:9b"}
    client.opener = CapturingOpener()
    tools = [{
        "type": "function",
        "function": {
            "name": "lookup_booking",
            "description": "Look up a booking",
            "parameters": {"type": "object", "properties": {}},
        },
    }]

    client.chat([{"role": "user", "content": "Find booking A123"}], tools=tools)

    assert captured["payload"]["tools"] == tools
