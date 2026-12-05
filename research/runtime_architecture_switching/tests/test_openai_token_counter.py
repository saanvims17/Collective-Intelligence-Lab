
"""Unit tests for exact Responses API input-token preflight."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from openai.lib._parsing._responses import type_to_text_format_param

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from budget.openai_token_counter import count_structured_input_tokens
from agent.output_schema import C1StepOutput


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


def test_count_uses_exact_sdk_generation_schema():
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

    # Must match the SDK's actual responses.parse schema conversion.
    assert call["text"]["format"] == type_to_text_format_param(
        C1StepOutput
    )


def test_count_omits_previous_response_id_for_first_turn():
    client = FakeClient(SimpleNamespace(input_tokens=123))

    count_structured_input_tokens(
        client=client,
        model="mock-model",
        request_input=[{"role": "user", "content": "Start."}],
        output_model=C1StepOutput,
    )

    call = client.responses.input_tokens.calls[0]

    assert "previous_response_id" not in call


def test_count_fails_closed_when_sdk_counter_is_unavailable():
    client = SimpleNamespace(responses=SimpleNamespace())

    with pytest.raises(RuntimeError, match="Exact input-token counting"):
        count_structured_input_tokens(
            client=client,
            model="mock-model",
            request_input=[],
            output_model=C1StepOutput,
        )


@pytest.mark.parametrize(
    "invalid_count",
    [None, -1, "100", 1.5, True, False],
)
def test_count_rejects_invalid_token_counts(invalid_count):
    client = FakeClient(SimpleNamespace(input_tokens=invalid_count))

    with pytest.raises(RuntimeError, match="no valid input_tokens"):
        count_structured_input_tokens(
            client=client,
            model="mock-model",
            request_input=[],
            output_model=C1StepOutput,
        )



def test_count_includes_reasoning_effort_in_preflight_request():
    client = FakeClient(SimpleNamespace(input_tokens=23))
    count = count_structured_input_tokens(
        client=client,
        model="gpt-6-luna",
        request_input=[{"role": "user", "content": "Question"}],
        output_model=C1StepOutput,
        reasoning_effort="medium",
    )
    assert count == 23
    assert client.responses.input_tokens.calls[0]["reasoning"] == {"effort": "medium"}
