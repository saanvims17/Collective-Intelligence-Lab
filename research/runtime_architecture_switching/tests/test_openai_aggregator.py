"""Mock-only tests for the centralized condition-D aggregator."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.aggregation_schema import AggregationOutput  # noqa: E402
from agent.openai_aggregator import (  # noqa: E402
    AGGREGATOR_INSTRUCTIONS,
    OpenAICentralAggregator,
)
from checkpoint.schema import (  # noqa: E402
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)


class FakeInputTokenCounts:
    def __init__(self):
        self.calls = []

    def count(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(input_tokens=1_000)


class FakeResponses:
    def __init__(self, response):
        self.response = response
        self.calls = []
        self.input_tokens = FakeInputTokenCounts()

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


class FakeClient:
    def __init__(self, response):
        self.responses = FakeResponses(response)


def make_inputs():
    task = TaskData(
        question="Which city hosted the event?",
        evidence=(
            Evidence(source_id="S1", content="The venue was Mysuru."),
            Evidence(source_id="S2", content="The event report names Mysuru."),
        ),
        success_criteria=("Name the city supported by the evidence.",),
    )
    checkpoint = Checkpoint(
        checkpoint_id="CK_AGG_001",
        task_id="TASK_AGG_001",
        task=task,
        execution_state=ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            provisional_answer="Bengaluru",
            uncertainties=("The checkpoint answer may be incorrect.",),
        ),
        metadata=CheckpointMetadata(
            model_id="mock",
            input_tokens=10,
            output_tokens=5,
        ),
    )
    agents = (
        ExecutionState(
            status=CheckpointStatus.COMPLETE,
            provisional_answer="Bengaluru",
            supporting_evidence=("S1",),
        ),
        ExecutionState(
            status=CheckpointStatus.COMPLETE,
            provisional_answer="Mysuru",
            supporting_evidence=("S1", "S2"),
        ),
        ExecutionState(
            status=CheckpointStatus.COMPLETE,
            provisional_answer="Bengaluru",
            supporting_evidence=("S2",),
        ),
    )
    return checkpoint, agents


def make_response(parsed, input_tokens=300, output_tokens=60):
    return SimpleNamespace(
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        ),
    )


def test_aggregator_sends_checkpoint_and_all_three_agents():
    checkpoint, agents = make_inputs()
    parsed = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared each claim with both original sources.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1", "S2"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    from budget.guard import ConditionTokenBudget

    client = FakeClient(make_response(parsed))
    pool = ConditionTokenBudget(
        condition="D",
        input_token_limit=10_000,
        output_token_limit=1_000,
    )
    aggregator = OpenAICentralAggregator(
        model="mock-api-model",
        client=client,
        condition_budget=pool,
    )

    result = aggregator(checkpoint, agents)

    call = client.responses.calls[0]
    payload = json.loads(call["input"][1]["content"])
    assert payload["checkpoint"]["checkpoint_id"] == "CK_AGG_001"
    assert [item["agent_id"] for item in payload["agents"]] == ["D1", "D2", "D3"]
    assert payload["agents"][1]["final_observable_state"]["provisional_answer"] == "Mysuru"
    normalized_instructions = " ".join(call["input"][0]["content"].split())
    assert "Do not use majority voting" in normalized_instructions
    assert "minority answer may be correct" in AGGREGATOR_INSTRUCTIONS
    assert call["text_format"] is AggregationOutput
    assert call["max_output_tokens"] == 350
    assert call["model"] == "mock-api-model"
    assert call["store"] is False
    count_call = client.responses.input_tokens.calls[0]
    assert count_call["input"] == call["input"]
    from openai.lib._parsing._responses import type_to_text_format_param
    assert count_call["text"]["format"] == type_to_text_format_param(AggregationOutput)
    assert result.state.provisional_answer == "Mysuru"
    assert result.input_tokens == 300
    assert result.output_tokens == 60


def test_aggregator_preserves_unresolved_conflict_as_uncertainty():
    checkpoint, agents = make_inputs()
    parsed = AggregationOutput(
        status=CheckpointStatus.UNCERTAIN,
        completed_step="Compared the claims but found insufficient evidence to resolve them.",
        provisional_answer="",
        supporting_evidence=[],
        uncertainties=["The supplied evidence does not establish the host city."],
        remaining_tasks=["Obtain an authoritative source."],
        assumptions=[],
    )
    aggregator = OpenAICentralAggregator(
        model="mock-api-model", client=FakeClient(make_response(parsed))
    )

    result = aggregator(checkpoint, agents)

    assert result.state.status == CheckpointStatus.UNCERTAIN
    assert result.state.provisional_answer is None
    assert result.state.uncertainties


def test_aggregator_rejects_unknown_evidence_ids():
    checkpoint, agents = make_inputs()
    parsed = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Synthesized agent outputs.",
        provisional_answer="Mysuru",
        supporting_evidence=["S999"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    aggregator = OpenAICentralAggregator(
        model="mock-api-model", client=FakeClient(make_response(parsed))
    )

    with pytest.raises(ValueError, match="unknown evidence IDs"):
        aggregator(checkpoint, agents)


def test_aggregator_requires_exactly_three_agents():
    checkpoint, agents = make_inputs()
    aggregator = OpenAICentralAggregator(
        model="mock-api-model", client=FakeClient(make_response(None))
    )

    with pytest.raises(ValueError, match="exactly three"):
        aggregator(checkpoint, agents[:2])


def test_aggregator_rejects_missing_structured_output():
    checkpoint, agents = make_inputs()
    aggregator = OpenAICentralAggregator(
        model="mock-api-model", client=FakeClient(make_response(None))
    )

    with pytest.raises(RuntimeError, match="no parsed aggregation output"):
        aggregator(checkpoint, agents)


def test_aggregator_requires_configurable_model(monkeypatch):
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    with pytest.raises(ValueError, match="OPENAI_MODEL"):
        OpenAICentralAggregator(client=FakeClient(None))


def test_aggregator_rejects_complete_result_without_answer():
    checkpoint, agents = make_inputs()
    parsed = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Tried to synthesize.",
        provisional_answer="",
        supporting_evidence=[],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    aggregator = OpenAICentralAggregator(
        model="mock-api-model", client=FakeClient(make_response(parsed))
    )

    with pytest.raises(ValueError, match="must include"):
        aggregator(checkpoint, agents)



def test_aggregator_reconciles_usage_with_shared_budget_guard():
    from budget.guard import BudgetGuard, BudgetPolicy, ModelPricing

    checkpoint, agents = make_inputs()
    parsed = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared all agent outputs with source evidence.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1", "S2"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    guard = BudgetGuard(
        BudgetPolicy(
            total_budget_inr=10,
            contingency_inr=0,
            usd_to_inr=100,
            pricing={"gpt-6-luna": ModelPricing(0.10, 0.50)},
        )
    )
    response = make_response(parsed, input_tokens=300, output_tokens=60)
    response.usage.output_tokens_details = SimpleNamespace(reasoning_tokens=19)
    response.model = "gpt-6-luna"
    client = FakeClient(response)
    aggregator = OpenAICentralAggregator(
        model="gpt-6-luna",
        client=client,
        budget_guard=guard,
        max_input_tokens_per_call=20_000,
        reasoning_effort="medium",
    )

    result = aggregator(checkpoint, agents)
    snapshot = guard.snapshot()

    assert result.state.provisional_answer == "Mysuru"
    assert result.request_metrics is not None
    assert result.request_metrics.counted_input_tokens == 1_000
    assert result.request_metrics.generation_input_tokens == 300
    assert result.request_metrics.output_tokens == 60
    assert result.request_metrics.reasoning_tokens == 19
    assert client.responses.calls[0]["reasoning"] == {"effort": "medium"}
    assert client.responses.input_tokens.calls[0]["reasoning"] == {"effort": "medium"}
    assert result.request_metrics.preflight_latency_ms >= 0
    assert result.request_metrics.generation_latency_ms >= 0
    assert snapshot["completed_calls"] == 1
    assert snapshot["pending_reservations"] == 0
    assert snapshot["actual_spend_inr"] > 0


def test_aggregator_blocks_request_when_reserved_spend_exceeds_cap():
    from budget.guard import BudgetExceededError, BudgetGuard, BudgetPolicy, ModelPricing

    checkpoint, agents = make_inputs()
    parsed = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Synthesis.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    client = FakeClient(make_response(parsed))
    guard = BudgetGuard(
        BudgetPolicy(
            total_budget_inr=0.001,
            contingency_inr=0,
            usd_to_inr=100,
            pricing={"gpt-6-luna": ModelPricing(0.10, 0.50)},
        )
    )
    aggregator = OpenAICentralAggregator(
        model="gpt-6-luna",
        client=client,
        budget_guard=guard,
        max_input_tokens_per_call=20_000,
    )

    with pytest.raises(BudgetExceededError, match="blocked before API call"):
        aggregator(checkpoint, agents)

    assert client.responses.calls == []
    assert guard.snapshot()["pending_reservations"] == 0



def test_aggregator_blocks_large_checkpoint_and_agent_payload_at_input_boundary():
    from budget.guard import BudgetExceededError, ConditionTokenBudget

    checkpoint, agents = make_inputs()
    large_task = TaskData(
        question=checkpoint.task.question,
        evidence=tuple(
            Evidence(source_id=f"S{index}", content=("Detailed source passage " * 180))
            for index in range(1, 41)
        ),
        success_criteria=checkpoint.task.success_criteria,
    )
    large_checkpoint = checkpoint.model_copy(update={"task": large_task})
    client = FakeClient(make_response(None))
    def count_large_payload(**kwargs):
        client.responses.input_tokens.calls.append(kwargs)
        return SimpleNamespace(input_tokens=20_001)

    client.responses.input_tokens.count = count_large_payload
    pool = ConditionTokenBudget(
        condition="D",
        input_token_limit=140_000,
        output_token_limit=2_450,
    )
    aggregator = OpenAICentralAggregator(
        model="mock-api-model",
        client=client,
        condition_budget=pool,
        max_input_tokens_per_call=20_000,
        max_output_tokens=350,
    )

    with pytest.raises(BudgetExceededError, match="20001"):
        aggregator(large_checkpoint, agents)

    assert len(client.responses.input_tokens.calls) == 1
    assert "Detailed source passage" in client.responses.input_tokens.calls[0]["input"][1]["content"]
    assert client.responses.calls == []
    assert pool.snapshot()["completed_calls"] == 0


def test_live_openai_aggregator_requires_budget_guard():
    with pytest.raises(ValueError, match="BudgetGuard"):
        OpenAICentralAggregator(model="gpt-6-luna")


def test_aggregator_reconciles_shared_condition_token_pool():
    from budget.guard import ConditionTokenBudget

    checkpoint, agents = make_inputs()
    parsed = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared the agent outputs with original evidence.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1", "S2"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    response = make_response(parsed, input_tokens=300, output_tokens=60)
    client = FakeClient(response)
    pool = ConditionTokenBudget(
        condition="D",
        input_token_limit=10_000,
        output_token_limit=100,
    )
    aggregator = OpenAICentralAggregator(
        model="mock-api-model",
        client=client,
        condition_budget=pool,
        max_output_tokens=100,
    )

    aggregator(checkpoint, agents)
    snapshot = pool.snapshot()
    assert snapshot["completed_calls"] == 1
    assert snapshot["input_tokens_used"] == 300
    assert snapshot["output_tokens_used"] == 60
    assert snapshot["output_tokens_remaining"] == 40



def test_aggregator_halts_condition_when_provider_output_exceeds_350_token_cap():
    from budget.guard import BudgetOverrunError, ConditionTokenBudget

    checkpoint, agents = make_inputs()
    parsed = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared all three agent outputs with the source evidence.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1", "S2"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    client = FakeClient(make_response(parsed, input_tokens=300, output_tokens=351))
    pool = ConditionTokenBudget(
        condition="D",
        input_token_limit=20_000,
        output_token_limit=350,
    )
    aggregator = OpenAICentralAggregator(
        model="mock-api-model",
        client=client,
        condition_budget=pool,
        max_output_tokens=350,
        max_input_tokens_per_call=20_000,
    )

    with pytest.raises(BudgetOverrunError, match="exceeded"):
        aggregator(checkpoint, agents)

    snapshot = pool.snapshot()
    assert len(client.responses.calls) == 1
    assert snapshot["output_tokens_used"] == 351
    assert snapshot["halted"] is True

def test_aggregator_rejects_empty_completed_step_description():
    checkpoint, agents = make_inputs()
    parsed = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="   ",
        provisional_answer="Mysuru",
        supporting_evidence=["S1", "S2"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    aggregator = OpenAICentralAggregator(
        model="mock-api-model", client=FakeClient(make_response(parsed))
    )

    with pytest.raises(ValueError, match="non-empty completed-step"):
        aggregator(checkpoint, agents)


def test_aggregator_rejects_parsed_payload_when_api_status_is_incomplete():
    checkpoint, agents = make_inputs()
    parsed = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared all three agent outputs.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1", "S2"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    client = FakeClient(make_response(parsed))
    client.responses.response.status = "incomplete"
    aggregator = OpenAICentralAggregator(model="mock-api-model", client=client)

    with pytest.raises(RuntimeError, match="did not complete"):
        aggregator(checkpoint, agents)



def test_aggregator_records_failed_preflight_attempt():
    from budget.guard import BudgetGuard, BudgetPolicy, ModelPricing

    checkpoint, agents = make_inputs()
    client = FakeClient(None)
    def fail_count(**kwargs):
        raise TimeoutError("preflight timeout")
    client.responses.input_tokens.count = fail_count
    guard = BudgetGuard(
        BudgetPolicy(
            total_budget_inr=10,
            contingency_inr=0,
            usd_to_inr=100,
            pricing={"gpt-6-luna": ModelPricing(0.10, 0.50)},
        )
    )
    aggregator = OpenAICentralAggregator(
        model="gpt-6-luna",
        client=client,
        budget_guard=guard,
    )

    with pytest.raises(TimeoutError):
        aggregator(checkpoint, agents)

    assert len(aggregator.request_attempts) == 1
    attempt = aggregator.request_attempts[0]
    assert attempt.phase == "preflight"
    assert attempt.status == "failed"
    assert attempt.error_type == "TimeoutError"
    assert attempt.latency_ms >= 0
    assert client.responses.calls == []


def test_aggregator_records_failed_generation_attempt():
    from budget.guard import BudgetGuard, BudgetPolicy, ModelPricing

    checkpoint, agents = make_inputs()
    client = FakeClient(None)
    def fail_parse(**kwargs):
        raise TimeoutError("generation timeout")
    client.responses.parse = fail_parse
    guard = BudgetGuard(
        BudgetPolicy(
            total_budget_inr=10,
            contingency_inr=0,
            usd_to_inr=100,
            pricing={"gpt-6-luna": ModelPricing(0.10, 0.50)},
        )
    )
    aggregator = OpenAICentralAggregator(
        model="gpt-6-luna",
        client=client,
        budget_guard=guard,
    )

    with pytest.raises(TimeoutError):
        aggregator(checkpoint, agents)

    assert [item.phase for item in aggregator.request_attempts] == [
        "preflight", "generation"
    ]
    assert aggregator.request_attempts[0].status == "succeeded"
    assert aggregator.request_attempts[1].status == "unknown"
    assert aggregator.request_attempts[1].error_type == "TimeoutError"
    assert guard.snapshot()["pending_reservations"] == 1
    pending = guard.audit_snapshot()["pending_reservations"]
    assert pending[0]["max_input_tokens"] == 1_000
    assert aggregator.request_attempts[1].reservation_id == pending[0]["reservation_id"]



def test_aggregator_rejects_unsupported_reasoning_effort():
    with pytest.raises(ValueError, match="Unsupported GPT-6 Luna reasoning_effort"):
        OpenAICentralAggregator(
            model="mock-api-model",
            client=FakeClient(None),
            reasoning_effort="ultra",
        )
