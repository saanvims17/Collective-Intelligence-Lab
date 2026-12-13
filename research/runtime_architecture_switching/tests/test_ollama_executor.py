"""Mock-only tests for the local Ollama C1 adapter; no server or inference."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.ollama_executor import OllamaC1StepExecutor  # noqa: E402
from agent.output_schema import C1StepOutput  # noqa: E402
from budget.guard import BudgetOverrunError, ConditionTokenBudget  # noqa: E402
from checkpoint.schema import (  # noqa: E402
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)


def make_task_and_state():
    task = TaskData(
        question="Which city is identified by the evidence?",
        evidence=(
            Evidence(source_id="S1", content="The event took place in Mysuru."),
            Evidence(source_id="S2", content="The report names Mysuru as the venue."),
        ),
        success_criteria=("Return the city supported by the passages.",),
    )
    state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
    return task, state


def ollama_response(content=None, *, model="qwen3.5:9b", done=True, done_reason="stop"):
    output = C1StepOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared both passages and identified the shared city.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1", "S2"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    return {
        "model": model,
        "done": done,
        "done_reason": done_reason,
        "message": {
            "role": "assistant",
            "content": content if content is not None else output.model_dump_json(),
        },
        "prompt_eval_count": 120,
        "eval_count": 45,
    }


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, payload, timeout):
        self.calls.append((url, payload, timeout))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def test_ollama_executor_maps_structured_output_and_usage():
    task, previous = make_task_and_state()
    transport = FakeTransport([ollama_response()])
    executor = OllamaC1StepExecutor(transport=transport)

    result = executor(task, previous, 1)

    assert result.state.provisional_answer == "Mysuru"
    assert result.state.supporting_evidence == ("S1", "S2")
    assert result.state.status == CheckpointStatus.COMPLETE
    assert result.input_tokens == 120
    assert result.output_tokens == 45
    assert transport.calls[0][0] == "http://127.0.0.1:11434/api/chat"
    payload = transport.calls[0][1]
    assert payload["model"] == "qwen3.5:9b"
    assert payload["stream"] is False
    assert payload["think"] is False
    assert payload["options"]["num_predict"] == 350
    assert payload["options"]["num_ctx"] == 4096
    assert payload["format"]["type"] == "object"
    assert result.request_metrics.counted_input_tokens > 0
    assert result.request_metrics.generation_input_tokens == 120


def test_same_executor_retains_conversation_but_fresh_executor_does_not():
    task, previous = make_task_and_state()
    transport = FakeTransport([ollama_response(), ollama_response(), ollama_response()])
    executor = OllamaC1StepExecutor(transport=transport)

    first = executor(task, previous, 1)
    executor(task, first.state, 2)
    fresh = OllamaC1StepExecutor(transport=transport)
    fresh(task, first.state, 2)

    first_messages = transport.calls[0][1]["messages"]
    second_messages = transport.calls[1][1]["messages"]
    fresh_messages = transport.calls[2][1]["messages"]

    assert len(second_messages) > len(first_messages)
    assert second_messages[0]["role"] == "system"
    assert second_messages[-2]["role"] == "assistant"
    assert fresh_messages[0]["role"] == "system"
    assert len(fresh_messages) < len(second_messages)
    assert "task" not in __import__("json").loads(second_messages[-1]["content"])
    assert "task" in __import__("json").loads(fresh_messages[-1]["content"])


def test_condition_budget_reconciles_runtime_usage():
    task, previous = make_task_and_state()
    budget = ConditionTokenBudget(
        condition="C",
        input_token_limit=10_000,
        output_token_limit=1_000,
    )
    executor = OllamaC1StepExecutor(
        transport=FakeTransport([ollama_response()]),
        condition_budget=budget,
    )

    executor(task, previous, 1)
    snapshot = budget.snapshot()

    assert snapshot["input_tokens_used"] == 120
    assert snapshot["output_tokens_used"] == 45
    assert snapshot["completed_calls"] == 1
    assert snapshot["pending_calls"] == 0


def test_ollama_executor_rejects_incomplete_response():
    task, previous = make_task_and_state()
    executor = OllamaC1StepExecutor(
        transport=FakeTransport([ollama_response(done=False)])
    )

    with pytest.raises(RuntimeError, match="did not finish"):
        executor(task, previous, 1)



def test_ollama_executor_rejects_length_terminated_response():
    task, previous = make_task_and_state()
    executor = OllamaC1StepExecutor(
        transport=FakeTransport([
            ollama_response(done_reason="length")
        ])
    )

    with pytest.raises(RuntimeError, match="unexpected reason"):
        executor(task, previous, 1)


def test_ollama_executor_rejects_output_limit_equal_to_context():
    with pytest.raises(ValueError, match="smaller than num_ctx"):
        OllamaC1StepExecutor(max_output_tokens=512, num_ctx=512)


def test_ollama_executor_rejects_unknown_evidence_ids():
    task, previous = make_task_and_state()
    output = C1StepOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Produced an answer.",
        provisional_answer="Mysuru",
        supporting_evidence=["UNKNOWN"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    executor = OllamaC1StepExecutor(
        transport=FakeTransport([ollama_response(output.model_dump_json())])
    )

    with pytest.raises(ValueError, match="unknown evidence IDs"):
        executor(task, previous, 1)


def test_ollama_executor_retains_budget_after_ambiguous_transport_failure():
    task, previous = make_task_and_state()
    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=10_000,
        output_token_limit=1_000,
    )
    executor = OllamaC1StepExecutor(
        transport=FakeTransport([TimeoutError("request timed out")]),
        condition_budget=budget,
    )

    with pytest.raises(TimeoutError):
        executor(task, previous, 1)

    snapshot = budget.snapshot()
    assert snapshot["pending_calls"] == 1
    assert snapshot["halted"] is True


def test_ollama_executor_rejects_wrong_served_model():
    task, previous = make_task_and_state()
    executor = OllamaC1StepExecutor(
        transport=FakeTransport([ollama_response(model="different-model")])
    )

    with pytest.raises(RuntimeError, match="expected 'qwen3.5:9b'"):
        executor(task, previous, 1)


def test_ollama_executor_halts_when_actual_input_exceeds_token_reservation():
    task, previous = make_task_and_state()
    response = ollama_response()
    response["prompt_eval_count"] = 20_001
    budget = ConditionTokenBudget(
        condition="C",
        input_token_limit=100_000,
        output_token_limit=10_000,
    )
    executor = OllamaC1StepExecutor(
        transport=FakeTransport([response]),
        condition_budget=budget,
    )

    with pytest.raises(BudgetOverrunError, match="exceeded its token allowance"):
        executor(task, previous, 1)

    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 20_001
    assert snapshot["completed_calls"] == 1
    assert snapshot["halted"] is True
    assert snapshot["pending_calls"] == 0


def test_executor_exposes_validated_usage_when_structured_output_is_invalid():
    task, previous = make_task_and_state()
    executor = OllamaC1StepExecutor(
        transport=FakeTransport([ollama_response(content="not-json")])
    )

    with pytest.raises(RuntimeError, match="invalid C1 structured output"):
        executor(task, previous, 1)

    assert executor.last_response_usage == {
        "input_tokens": 120,
        "output_tokens": 45,
    }


def test_executor_clears_previous_usage_before_next_call():
    task, previous = make_task_and_state()
    executor = OllamaC1StepExecutor(
        transport=FakeTransport([ollama_response(), TimeoutError("offline")])
    )
    executor(task, previous, 1)
    assert executor.last_response_usage == {"input_tokens": 120, "output_tokens": 45}

    with pytest.raises(TimeoutError):
        executor(task, previous, 2)

    assert executor.last_response_usage is None
