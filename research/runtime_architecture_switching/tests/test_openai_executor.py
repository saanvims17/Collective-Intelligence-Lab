"""Mock-only tests for the OpenAI C1 adapter; no network or API spend."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.openai_executor import OpenAIC1StepExecutor  # noqa: E402
from agent.output_schema import C1StepOutput  # noqa: E402
from checkpoint.schema import (  # noqa: E402
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)


class FakeResponses:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


class FakeClient:
    def __init__(self, response):
        self.responses = FakeResponses(response)


def make_task_and_state():
    task = TaskData(
        question="Which city is identified by the evidence?",
        evidence=(
            Evidence(source_id="S1", content="The event took place in Mysuru."),
            Evidence(source_id="S2", content="The report names Mysuru as the venue."),
        ),
        success_criteria=("Return the city supported by the passages.",),
    )
    previous = ExecutionState(status=CheckpointStatus.INCOMPLETE)
    return task, previous


def test_openai_executor_maps_structured_output_and_usage():
    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared both passages and found agreement.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1", "S2"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    response = SimpleNamespace(
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=120, output_tokens=45),
    )
    client = FakeClient(response)
    executor = OpenAIC1StepExecutor(
        model="mock-api-model",
        max_output_tokens=200,
        client=client,
    )

    result = executor(task, previous, 1)

    assert result.state.provisional_answer == "Mysuru"
    assert result.state.supporting_evidence == ("S1", "S2")
    assert result.state.status == CheckpointStatus.COMPLETE
    assert result.input_tokens == 120
    assert result.output_tokens == 45
    assert client.responses.calls[0]["model"] == "mock-api-model"
    assert client.responses.calls[0]["text_format"] is C1StepOutput
    assert client.responses.calls[0]["max_output_tokens"] == 200


def test_openai_executor_rejects_incomplete_api_response():
    task, previous = make_task_and_state()
    client = FakeClient(SimpleNamespace(status="incomplete", output_parsed=None))
    executor = OpenAIC1StepExecutor(model="mock-api-model", client=client)

    with pytest.raises(RuntimeError, match="did not complete"):
        executor(task, previous, 1)


def test_openai_executor_rejects_missing_structured_output():
    task, previous = make_task_and_state()
    client = FakeClient(SimpleNamespace(status="completed", output_parsed=None))
    executor = OpenAIC1StepExecutor(model="mock-api-model", client=client)

    with pytest.raises(RuntimeError, match="no parsed C1 state"):
        executor(task, previous, 1)


def test_openai_executor_requires_configurable_model(monkeypatch):
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    with pytest.raises(ValueError, match="OPENAI_MODEL"):
        OpenAIC1StepExecutor(client=FakeClient(None))


def test_openai_executor_rejects_zero_output_limit():
    with pytest.raises(ValueError, match="at least 1"):
        OpenAIC1StepExecutor(
            model="mock-api-model",
            max_output_tokens=0,
            client=FakeClient(None),
        )
