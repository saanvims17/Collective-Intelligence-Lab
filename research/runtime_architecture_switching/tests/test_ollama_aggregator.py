"""Mock-only tests for local Ollama condition-D aggregation."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.aggregation_schema import AggregationOutput  # noqa: E402
from agent.ollama_aggregator import OllamaCentralAggregator  # noqa: E402
from budget.guard import BudgetOverrunError, ConditionTokenBudget  # noqa: E402
from checkpoint.schema import (  # noqa: E402
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)


def make_checkpoint_and_agents():
    task = TaskData(
        question="Which city is identified by the evidence?",
        evidence=(
            Evidence(source_id="S1", content="The event took place in Mysuru."),
            Evidence(source_id="S2", content="The report names Mysuru as the venue."),
        ),
        success_criteria=("Return the city supported by the passages.",),
    )
    checkpoint = Checkpoint(
        checkpoint_id="checkpoint_001",
        task_id="task_001",
        task=task,
        execution_state=ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            completed_steps=("Read the first passage.",),
            provisional_answer="Mysuru",
            supporting_evidence=("S1",),
            remaining_tasks=("Compare the second passage.",),
        ),
        metadata=CheckpointMetadata(
            model_id="qwen3.5:9b",
            input_tokens=100,
            output_tokens=30,
        ),
    )
    agents = tuple(
        ExecutionState(
            status=CheckpointStatus.COMPLETE,
            completed_steps=(f"Agent {index} compared the evidence.",),
            provisional_answer="Mysuru",
            supporting_evidence=("S1", "S2"),
        )
        for index in range(1, 4)
    )
    return checkpoint, agents


def aggregation_response(content=None, *, model="qwen3.5:9b", done=True, done_reason="stop"):
    output = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Synthesized the three outputs against the source evidence.",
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
        "prompt_eval_count": 180,
        "eval_count": 55,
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


def test_ollama_aggregator_maps_structured_output_and_usage():
    checkpoint, agents = make_checkpoint_and_agents()
    transport = FakeTransport([aggregation_response()])
    aggregator = OllamaCentralAggregator(transport=transport)

    result = aggregator(checkpoint, agents)

    assert result.state.status == CheckpointStatus.COMPLETE
    assert result.state.provisional_answer == "Mysuru"
    assert result.state.supporting_evidence == ("S1", "S2")
    assert result.state.completed_steps == (
        "Read the first passage.",
        "Synthesized the three outputs against the source evidence.",
    )
    assert result.input_tokens == 180
    assert result.output_tokens == 55
    request = transport.calls[0][1]
    assert request["model"] == "qwen3.5:9b"
    assert request["stream"] is False
    assert request["think"] is False
    assert request["options"]["num_predict"] == 350
    assert request["options"]["num_ctx"] == 4096
    assert len(__import__("json").loads(request["messages"][1]["content"])["agents"]) == 3



def test_ollama_aggregator_rejects_length_terminated_response():
    checkpoint, agents = make_checkpoint_and_agents()
    aggregator = OllamaCentralAggregator(
        transport=FakeTransport([
            aggregation_response(done_reason="length")
        ])
    )

    with pytest.raises(RuntimeError, match="unexpected reason"):
        aggregator(checkpoint, agents)


def test_ollama_aggregator_rejects_output_limit_equal_to_context():
    with pytest.raises(ValueError, match="smaller than num_ctx"):
        OllamaCentralAggregator(max_output_tokens=512, num_ctx=512)


def test_ollama_aggregator_requires_exactly_three_agents():
    checkpoint, agents = make_checkpoint_and_agents()
    aggregator = OllamaCentralAggregator(
        transport=FakeTransport([aggregation_response()])
    )

    with pytest.raises(ValueError, match="exactly three"):
        aggregator(checkpoint, agents[:2])


def test_ollama_aggregator_rejects_unknown_evidence_ids():
    checkpoint, agents = make_checkpoint_and_agents()
    output = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Synthesized agent outputs.",
        provisional_answer="Mysuru",
        supporting_evidence=["UNKNOWN"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    aggregator = OllamaCentralAggregator(
        transport=FakeTransport(
            [aggregation_response(output.model_dump_json())]
        )
    )

    with pytest.raises(ValueError, match="unknown evidence IDs"):
        aggregator(checkpoint, agents)


def test_ollama_aggregator_preserves_unresolved_uncertainty():
    checkpoint, agents = make_checkpoint_and_agents()
    output = AggregationOutput(
        status=CheckpointStatus.UNCERTAIN,
        completed_step="Compared conflicting claims but could not resolve them.",
        provisional_answer="",
        supporting_evidence=["S1"],
        uncertainties=["The source passages conflict on the venue."],
        remaining_tasks=["Obtain independent corroboration."],
        assumptions=[],
    )
    aggregator = OllamaCentralAggregator(
        transport=FakeTransport(
            [aggregation_response(output.model_dump_json())]
        )
    )

    result = aggregator(checkpoint, agents)

    assert result.state.status == CheckpointStatus.UNCERTAIN
    assert result.state.provisional_answer is None
    assert result.state.uncertainties == (
        "The source passages conflict on the venue.",
    )


def test_ollama_aggregator_rejects_incomplete_generation():
    checkpoint, agents = make_checkpoint_and_agents()
    aggregator = OllamaCentralAggregator(
        transport=FakeTransport([aggregation_response(done=False)])
    )

    with pytest.raises(RuntimeError, match="did not finish"):
        aggregator(checkpoint, agents)


def test_ollama_aggregator_reconciles_shared_condition_budget():
    checkpoint, agents = make_checkpoint_and_agents()
    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=10_000,
        output_token_limit=1_000,
    )
    aggregator = OllamaCentralAggregator(
        transport=FakeTransport([aggregation_response()]),
        condition_budget=budget,
    )

    aggregator(checkpoint, agents)
    snapshot = budget.snapshot()

    assert snapshot["input_tokens_used"] == 180
    assert snapshot["output_tokens_used"] == 55
    assert snapshot["completed_calls"] == 1
    assert snapshot["pending_calls"] == 0


def test_ollama_aggregator_retains_budget_after_transport_failure():
    checkpoint, agents = make_checkpoint_and_agents()
    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=10_000,
        output_token_limit=1_000,
    )
    aggregator = OllamaCentralAggregator(
        transport=FakeTransport([TimeoutError("request timed out")]),
        condition_budget=budget,
    )

    with pytest.raises(TimeoutError):
        aggregator(checkpoint, agents)

    snapshot = budget.snapshot()
    assert snapshot["pending_calls"] == 1
    assert snapshot["halted"] is True


def test_ollama_aggregator_halts_when_actual_input_exceeds_token_reservation():
    checkpoint, agents = make_checkpoint_and_agents()
    response = aggregation_response()
    response["prompt_eval_count"] = 20_001
    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=100_000,
        output_token_limit=10_000,
    )
    aggregator = OllamaCentralAggregator(
        transport=FakeTransport([response]),
        condition_budget=budget,
    )

    with pytest.raises(BudgetOverrunError, match="exceeded its token allowance"):
        aggregator(checkpoint, agents)

    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 20_001
    assert snapshot["completed_calls"] == 1
    assert snapshot["halted"] is True
    assert snapshot["pending_calls"] == 0


def test_aggregator_exposes_validated_usage_when_structured_output_is_invalid():
    checkpoint, agents = make_checkpoint_and_agents()
    aggregator = OllamaCentralAggregator(
        transport=FakeTransport([aggregation_response(content="not-json")])
    )

    with pytest.raises(RuntimeError, match="invalid structured aggregation output"):
        aggregator(checkpoint, agents)

    assert aggregator.last_response_usage == {
        "input_tokens": 180,
        "output_tokens": 55,
    }


def test_aggregator_clears_previous_usage_before_next_call():
    checkpoint, agents = make_checkpoint_and_agents()
    aggregator = OllamaCentralAggregator(
        transport=FakeTransport([aggregation_response(), TimeoutError("offline")])
    )
    aggregator(checkpoint, agents)
    assert aggregator.last_response_usage == {"input_tokens": 180, "output_tokens": 55}

    with pytest.raises(TimeoutError):
        aggregator(checkpoint, agents)

    assert aggregator.last_response_usage is None
