"""Unit tests for exact Responses API input-token preflight; no network calls."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from budget.openai_token_counter import count_structured_input_tokens  # noqa: E402
from agent.output_schema import C1StepOutput  # noqa: E402


class FakeCountEndpoint:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def count(self, **kwargs):
        self.calls.append(kwargs)
        return self.result


class FakeClient:
    def __init__(self, result):
        self.responses = SimpleNamespace(
            input_tokens=FakeCountEndpoint(result)
        )


def test_count_sends_model_input_schema_and_previous_response_context():
    client = FakeClient(SimpleNamespace(input_tokens=987))
    request_input = [{"role": "user", "content": "Continue."}]

    count = count_structured_input_tokens(
        client=client,
        model="mock-model",
        request_input=request_input,
        output_model=C1StepOutput,
        previous_response_id="resp_previous",
    )

    assert count == 987
    call = client.responses.input_tokens.calls[0]
    assert call["model"] == "mock-model"
    assert call["input"] == request_input
    assert call["previous_response_id"] == "resp_previous"
    assert call["text"]["format"]["type"] == "json_schema"
    assert call["text"]["format"]["name"] == "C1StepOutput"
    assert call["text"]["format"]["schema"] == C1StepOutput.model_json_schema()
    assert call["text"]["format"]["strict"] is True


def test_count_omits_previous_response_id_for_first_turn():
    client = FakeClient(SimpleNamespace(input_tokens=123))

    count_structured_input_tokens(
        client=client,
        model="mock-model",
        request_input=[{"role": "user", "content": "Start."}],
        output_model=C1StepOutput,
    )

    assert "previous_response_id" not in client.responses.input_tokens.calls[0]


def test_count_fails_closed_when_sdk_counter_is_unavailable():
    client = SimpleNamespace(responses=SimpleNamespace())

    with pytest.raises(RuntimeError, match="Exact input-token counting is required"):
        count_structured_input_tokens(
            client=client,
            model="mock-model",
            request_input=[],
            output_model=C1StepOutput,
        )


@pytest.mark.parametrize("invalid_count", [None, -1, "100", 1.5])
def test_count_fails_closed_when_api_returns_invalid_count(invalid_count):
    client = FakeClient(SimpleNamespace(input_tokens=invalid_count))

    with pytest.raises(RuntimeError, match="no valid input_tokens"):
        count_structured_input_tokens(
            client=client,
            model="mock-model",
            request_input=[],
            output_model=C1StepOutput,
        )
