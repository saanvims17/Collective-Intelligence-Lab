import json

import pytest

from checkpoint.schema import Checkpoint, CheckpointMetadata, CheckpointStatus, Evidence, ExecutionState, TaskData
from agent.ollama_aggregator import OllamaCentralAggregator


def _checkpoint():
    task = TaskData(
        question="Where was the event held?",
        evidence=(Evidence(source_id="S1", content="The event was held in Mysuru."),),
        success_criteria=("Identify the event location.",),
    )
    return Checkpoint(
        checkpoint_id="cp_test",
        task_id="task_test",
        task=task,
        execution_state=ExecutionState(status=CheckpointStatus.INCOMPLETE),
        metadata=CheckpointMetadata(model_id="qwen3.5:9b", input_tokens=0, output_tokens=0),
    )


def _aggregation():
    return json.dumps({
        "status": "complete",
        "completed_step": "Compared all three agent states against the original evidence.",
        "provisional_answer": "Mysuru",
        "supporting_evidence": ["S1"],
        "uncertainties": [],
        "remaining_tasks": [],
        "assumptions": [],
    })


class FakeClient:
    def __init__(self, response=None):
        self.response = response or {
            "done": True, "done_reason": "stop",
            "message": {"role": "assistant", "content": _aggregation()},
            "prompt_eval_count": 150, "eval_count": 80,
            "total_duration": 1_000_000_000, "eval_duration": 500_000_000,
        }
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def test_aggregator_requires_exactly_three_agents():
    aggregator = OllamaCentralAggregator(client=FakeClient())
    with pytest.raises(ValueError, match="exactly three"):
        aggregator(_checkpoint(), ())


def test_aggregator_validates_source_ids_and_returns_aggregation_result():
    checkpoint = _checkpoint()
    state = ExecutionState(
        status=CheckpointStatus.COMPLETE,
        completed_steps=("Reviewed evidence S1.",),
        provisional_answer="Mysuru",
        supporting_evidence=("S1",),
    )
    client = FakeClient()
    aggregator = OllamaCentralAggregator(client=client)
    result = aggregator(checkpoint, (state, state, state))
    assert result.state.status == CheckpointStatus.COMPLETE
    assert result.state.provisional_answer == "Mysuru"
    assert result.input_tokens == 150
    assert result.output_tokens == 80
    assert client.calls[0]["output_schema"]["required"] == [
        "status", "completed_step", "provisional_answer", "supporting_evidence",
        "uncertainties", "remaining_tasks", "assumptions",
    ]


def test_aggregator_rejects_unknown_source_id():
    response = {
        "done": True, "done_reason": "stop",
        "message": {"role": "assistant", "content": _aggregation().replace('"S1"', '"S999"')},
        "prompt_eval_count": 150, "eval_count": 80,
    }
    aggregator = OllamaCentralAggregator(client=FakeClient(response))
    state = ExecutionState(status=CheckpointStatus.COMPLETE, provisional_answer="Mysuru")
    with pytest.raises(ValueError, match="unknown evidence IDs"):
        aggregator(_checkpoint(), (state, state, state))



def test_aggregation_payload_compacts_shared_prefix_and_preserves_divergent_history():
    from agent.ollama_aggregator import _build_aggregation_payload

    checkpoint = _checkpoint().model_copy(update={
        "execution_state": ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=("checkpoint event 1", "checkpoint event 2"),
        )
    })
    states = (
        ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=(
                "checkpoint event 1", "checkpoint event 2", "D1 event"
            ),
        ),
        ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=("divergent D2 event", "second D2 event"),
        ),
        ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=(
                "checkpoint event 1", "checkpoint event 2", "D3 event"
            ),
        ),
    )

    payload = _build_aggregation_payload(checkpoint, states)

    assert payload["checkpoint"]["state"]["h"] == [
        "checkpoint event 1", "checkpoint event 2"
    ]
    assert payload["agents"][0]["history"] == {"hd": ["D1 event"]}
    assert payload["agents"][1]["history"] == {
        "h": ["divergent D2 event", "second D2 event"]
    }
    assert payload["agents"][2]["history"] == {"hd": ["D3 event"]}


def test_aggregation_payload_preserves_full_history_when_checkpoint_history_empty():
    from agent.ollama_aggregator import _build_aggregation_payload

    checkpoint = _checkpoint()
    states = (
        ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=("D1 first", "D1 second"),
        ),
        ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=("D2 first",),
        ),
        ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=(),
        ),
    )

    payload = _build_aggregation_payload(checkpoint, states)

    assert payload["checkpoint"]["state"]["h"] == []
    assert payload["agents"][0]["history"] == {
        "hd": ["D1 first", "D1 second"]
    }
    assert payload["agents"][1]["history"] == {"hd": ["D2 first"]}
    assert payload["agents"][2]["history"] == {"hd": []}


def test_aggregator_final_state_retains_each_agents_observable_history():
    checkpoint = _checkpoint().model_copy(update={
        "execution_state": ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=("checkpoint event",),
        )
    })
    states = (
        ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=("checkpoint event", "agent one event"),
        ),
        ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=("checkpoint event", "agent two event"),
        ),
        ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            observable_history=("checkpoint event", "agent three event"),
        ),
    )

    result = OllamaCentralAggregator(client=FakeClient())(
        checkpoint, states
    )

    history = result.state.observable_history
    assert history[0] == "checkpoint event"
    assert "D1 | agent one event" in history
    assert "D2 | agent two event" in history
    assert "D3 | agent three event" in history
    assert history[-1] == (
        "D_AGGREGATOR | Condition-D centralized synthesis completed."
    )
