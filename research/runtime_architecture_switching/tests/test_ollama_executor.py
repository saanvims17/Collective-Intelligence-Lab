from types import SimpleNamespace
import json

import pytest

from checkpoint.schema import CheckpointStatus, Evidence, ExecutionState, TaskData
from agent.ollama_config import OllamaConfig
from agent.ollama_executor import OllamaC1StepExecutor


def _task_state():
    task = TaskData(
        question="Where was the event held?",
        evidence=(Evidence(source_id="S1", content="The event was held in Mysuru."),),
        success_criteria=("Identify the event location.",),
    )
    state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
    return task, state


def _response(status="incomplete", answer="Mysuru", source_ids=None):
    content = json.dumps({
        "status": status,
        "completed_step": "Reviewed evidence S1.",
        "provisional_answer": answer,
        "supporting_evidence": source_ids or ["S1"],
        "uncertainties": [],
        "remaining_tasks": [],
        "assumptions": [],
    })
    return {
        "done": True, "done_reason": "stop",
        "message": {"role": "assistant", "content": content},
        "prompt_eval_count": 90, "eval_count": 40,
        "total_duration": 1_000_000_000, "eval_duration": 500_000_000,
    }


class FakeClient:
    def __init__(self, responses=None):
        self.responses = list(responses or [_response()])
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


def test_executor_enforces_three_status_values_and_parses_observable_output():
    task, previous = _task_state()
    client = FakeClient()
    executor = OllamaC1StepExecutor(config=OllamaConfig(), client=client)
    result = executor(task, previous, 1)
    assert result.state.status == CheckpointStatus.INCOMPLETE
    assert result.state.provisional_answer == "Mysuru"
    assert result.state.supporting_evidence == ("S1",)
    assert client.calls[0]["output_schema"]["properties"]["status"]["enum"] == [
        "incomplete", "complete", "uncertain"
    ]


def test_executor_rejects_unknown_status_value():
    task, previous = _task_state()
    client = FakeClient([_response(status="confirmed")])
    executor = OllamaC1StepExecutor(client=client)
    with pytest.raises(ValueError, match="violates the C1 output contract"):
        executor(task, previous, 1)


def test_executor_rejects_unknown_evidence_ids():
    task, previous = _task_state()
    client = FakeClient([_response(source_ids=["S999"])])
    executor = OllamaC1StepExecutor(client=client)
    with pytest.raises(ValueError, match="unknown evidence IDs"):
        executor(task, previous, 1)


def test_same_executor_reuses_message_history():
    task, previous = _task_state()
    client = FakeClient([_response(), _response()])
    executor = OllamaC1StepExecutor(client=client)
    first = executor(task, previous, 1)
    executor(task, first.state, 2)
    first_request = client.calls[0]["messages"]
    continuation_request = client.calls[1]["messages"]
    first_response_content = _response()["message"]["content"]

    assert len(first_request) == 2
    assert len(continuation_request) == 4
    # Condition A receives the exact original system/user exchange and the
    # assistant response that was committed by the checkpointing call.
    assert continuation_request[:3] == first_request + [
        {"role": "assistant", "content": first_response_content}
    ]
    assert continuation_request[3]["role"] == "user"
    continuation_payload = json.loads(continuation_request[3]["content"])
    assert continuation_payload["step_number"] == 2
    assert continuation_payload["instruction"].startswith("Continue the same task")
    assert executor.conversation_length == 5


def test_fresh_executor_starts_with_only_observable_checkpoint():
    task, previous = _task_state()
    client = FakeClient([_response()])
    fresh = OllamaC1StepExecutor(client=client)
    fresh(task, previous, 1)
    assert fresh.conversation_length == 3
    assert "private" not in json.dumps(fresh._messages).lower()


def test_stateless_executor_rebuilds_from_current_observable_state_without_transcript():
    task, previous = _task_state()
    client = FakeClient([_response(), _response()])
    executor = OllamaC1StepExecutor(
        client=client,
        conversation_mode="stateless_observable_state",
    )

    first = executor(task, previous, 1)
    second_state = first.state.model_copy(
        update={
            "completed_steps": first.state.completed_steps + ("Updated state marker.",),
            "provisional_answer": "Updated observable answer",
        }
    )
    executor(task, second_state, 2)

    first_messages = client.calls[0]["messages"]
    second_messages = client.calls[1]["messages"]
    assert len(first_messages) == len(second_messages) == 2
    assert all(message["role"] != "assistant" for message in second_messages)
    second_payload = json.loads(second_messages[1]["content"])
    assert second_payload["previous_observable_state"]["provisional_answer"] == "Updated observable answer"
    assert "Updated state marker." in second_payload["previous_observable_state"]["completed_steps"]
    assert "task" in second_payload
    assert executor.conversation_length == 0


def test_stateless_executor_rejects_invalid_mode():
    with pytest.raises(ValueError, match="conversation_mode"):
        OllamaC1StepExecutor(conversation_mode="compact_history")


def test_executor_rejects_incomplete_http_response():
    task, previous = _task_state()
    response = _response()
    response["done"] = False
    client = FakeClient([response])
    executor = OllamaC1StepExecutor(client=client)
    with pytest.raises(RuntimeError, match="did not complete"):
        executor(task, previous, 1)


def test_executor_requires_token_usage_metrics():
    task, previous = _task_state()
    response = _response()
    del response["eval_count"]
    executor = OllamaC1StepExecutor(client=FakeClient([response]))
    with pytest.raises(RuntimeError, match="token counts"):
        executor(task, previous, 1)
