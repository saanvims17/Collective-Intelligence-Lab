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


class FakeInputTokenCounts:
    def __init__(self):
        self.calls = []

    def count(self, **kwargs):
        self.calls.append(kwargs)
        tokens = 1_000 if kwargs.get("previous_response_id") else 100
        return SimpleNamespace(input_tokens=tokens)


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
        id="resp_mock_001",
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


def test_openai_executor_rejects_output_limit_below_api_minimum():
    with pytest.raises(ValueError, match="at least 16"):
        OpenAIC1StepExecutor(
            model="mock-api-model",
            max_output_tokens=0,
            client=FakeClient(None),
        )



def test_same_executor_continues_response_chain_across_steps():
    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.INCOMPLETE,
        completed_step="Reviewed the first source.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1"],
        uncertainties=["Need to compare S2."],
        remaining_tasks=["Compare S2."],
        assumptions=[],
    )
    response = SimpleNamespace(
        id="resp_chain_001",
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=100, output_tokens=30),
    )
    client = FakeClient(response)
    executor = OpenAIC1StepExecutor(model="mock-api-model", client=client)

    executor(task, previous, 1)
    executor(task, parsed.to_execution_state(previous), 2)

    first_call, second_call = client.responses.calls
    assert "previous_response_id" not in first_call
    assert first_call["input"][0]["role"] == "developer"
    assert second_call["previous_response_id"] == "resp_chain_001"
    assert len(second_call["input"]) == 1
    assert second_call["input"][0]["role"] == "user"
    assert second_call["store"] is True


def test_new_executor_starts_without_previous_response_context():
    client = FakeClient(SimpleNamespace(status="completed", output_parsed=None))
    first = OpenAIC1StepExecutor(model="mock-api-model", client=client)
    second = OpenAIC1StepExecutor(model="mock-api-model", client=client)

    assert first._previous_response_id is None
    assert second._previous_response_id is None


def test_completed_response_must_include_response_id():
    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.INCOMPLETE,
        completed_step="Reviewed one source.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    response = SimpleNamespace(
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=10, output_tokens=10),
    )
    executor = OpenAIC1StepExecutor(
        model="mock-api-model", client=FakeClient(response)
    )

    with pytest.raises(RuntimeError, match="did not include an ID"):
        executor(task, previous, 1)



def test_executor_reconciles_provider_usage_with_shared_budget_guard():
    from budget.guard import BudgetGuard, BudgetPolicy, ModelPricing

    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared the supplied evidence.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    response = SimpleNamespace(
        id="resp_budget_001",
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(
            input_tokens=120,
            output_tokens=45,
            output_tokens_details=SimpleNamespace(reasoning_tokens=13),
        ),
        model="gpt-6-luna",
    )
    guard = BudgetGuard(
        BudgetPolicy(
            total_budget_inr=10,
            contingency_inr=0,
            usd_to_inr=100,
            pricing={
                "gpt-6-luna": ModelPricing(0.10, 0.50),
            },
        )
    )
    client = FakeClient(response)
    # This test covers successful reconciliation, so the exact preflight count
    # must cover the provider-reported usage. Over-reservation is tested separately.
    # Preserve the fake's call log so reasoning-effort parity is also asserted.
    def count_provider_usage(**kwargs):
        client.responses.input_tokens.calls.append(kwargs)
        return SimpleNamespace(input_tokens=120)

    client.responses.input_tokens.count = count_provider_usage
    executor = OpenAIC1StepExecutor(
        model="gpt-6-luna",
        max_output_tokens=200,
        client=client,
        budget_guard=guard,
        budget_stage="initial_c1",
        max_input_tokens_per_call=20_000,
        reasoning_effort="medium",
    )

    result = executor(task, previous, 1)
    snapshot = guard.snapshot()

    assert result.input_tokens == 120
    assert result.output_tokens == 45
    assert result.request_metrics is not None
    assert result.request_metrics.counted_input_tokens == 120
    assert result.request_metrics.generation_input_tokens == 120
    assert result.request_metrics.output_tokens == 45
    assert result.request_metrics.reasoning_tokens == 13
    assert client.responses.calls[0]["reasoning"] == {"effort": "medium"}
    assert client.responses.input_tokens.calls[0]["reasoning"] == {"effort": "medium"}
    assert result.request_metrics.preflight_latency_ms >= 0
    assert result.request_metrics.generation_latency_ms >= 0
    assert snapshot["completed_calls"] == 1
    assert snapshot["pending_reservations"] == 0
    assert snapshot["actual_spend_inr"] > 0
    assert guard.receipts[0].served_model == "gpt-6-luna"


def test_executor_blocks_oversized_prompt_before_generation_call():
    from budget.guard import BudgetExceededError, BudgetGuard, BudgetPolicy, ModelPricing

    task, previous = make_task_and_state()
    client = FakeClient(SimpleNamespace())
    guard = BudgetGuard(
        BudgetPolicy(
            total_budget_inr=10,
            contingency_inr=0,
            usd_to_inr=100,
            pricing={"gpt-6-luna": ModelPricing(0.10, 0.50)},
        )
    )
    executor = OpenAIC1StepExecutor(
        model="gpt-6-luna",
        client=client,
        budget_guard=guard,
        max_input_tokens_per_call=99,
    )

    with pytest.raises(BudgetExceededError, match="request blocked"):
        executor(task, previous, 1)

    assert client.responses.calls == []
    assert guard.snapshot()["pending_reservations"] == 0


def test_executor_retains_reservation_when_served_model_has_unknown_price():
    from budget.guard import BudgetGuard, BudgetPolicy, ModelPricing

    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared evidence.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    response = SimpleNamespace(
        id="resp_other_model",
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=100, output_tokens=30),
        model="unpriced-model-v2",
    )
    guard = BudgetGuard(
        BudgetPolicy(
            total_budget_inr=10,
            contingency_inr=0,
            usd_to_inr=100,
            pricing={"gpt-6-luna": ModelPricing(0.10, 0.50)},
        )
    )
    executor = OpenAIC1StepExecutor(
        model="gpt-6-luna",
        client=FakeClient(response),
        budget_guard=guard,
    )

    with pytest.raises(RuntimeError, match="Stop and verify"):
        executor(task, previous, 1)

    assert guard.snapshot()["pending_reservations"] == 1



def test_executor_blocks_large_evidence_payload_at_input_token_boundary():
    from budget.guard import BudgetExceededError, ConditionTokenBudget

    task, previous = make_task_and_state()
    large_task = TaskData(
        question=task.question,
        evidence=tuple(
            Evidence(source_id=f"S{index}", content=("Evidence detail " * 180))
            for index in range(1, 41)
        ),
        success_criteria=task.success_criteria,
    )
    client = FakeClient(SimpleNamespace())
    def count_large_payload(**kwargs):
        client.responses.input_tokens.calls.append(kwargs)
        return SimpleNamespace(input_tokens=20_001)

    client.responses.input_tokens.count = count_large_payload
    pool = ConditionTokenBudget(
        condition="C",
        input_token_limit=140_000,
        output_token_limit=2_450,
    )
    executor = OpenAIC1StepExecutor(
        model="mock-api-model",
        client=client,
        condition_budget=pool,
        max_input_tokens_per_call=20_000,
        max_output_tokens=350,
    )

    with pytest.raises(BudgetExceededError, match="20001"):
        executor(large_task, previous, 1)

    counted_input = client.responses.input_tokens.calls
    assert len(counted_input) == 1
    assert "Evidence detail" in counted_input[0]["input"][1]["content"]
    assert client.responses.calls == []
    assert pool.snapshot()["completed_calls"] == 0


def test_live_openai_executor_requires_budget_guard():
    with pytest.raises(ValueError, match="BudgetGuard"):
        OpenAIC1StepExecutor(model="gpt-6-luna")


def test_executor_enforces_condition_output_pool_before_second_request():
    from budget.guard import BudgetExceededError, ConditionTokenBudget

    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.INCOMPLETE,
        completed_step="Reviewed the evidence.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1"],
        uncertainties=[],
        remaining_tasks=["Verify the second passage."],
        assumptions=[],
    )
    response = SimpleNamespace(
        id="resp_condition_pool",
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=100, output_tokens=16),
    )
    client = FakeClient(response)
    pool = ConditionTokenBudget(
        condition="C",
        input_token_limit=20_000,
        output_token_limit=16,
    )
    executor = OpenAIC1StepExecutor(
        model="mock-api-model",
        max_output_tokens=16,
        client=client,
        condition_budget=pool,
    )

    first = executor(task, previous, 1)
    with pytest.raises(BudgetExceededError, match="allowance exhausted"):
        executor(task, first.state, 2)

    assert len(client.responses.calls) == 1
    snapshot = pool.snapshot()
    assert snapshot["completed_calls"] == 1
    assert snapshot["output_tokens_used"] == 16
    assert snapshot["halted"] is False



def test_executor_counts_full_previous_response_context_before_second_request():
    from budget.guard import BudgetExceededError, ConditionTokenBudget

    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.INCOMPLETE,
        completed_step="Reviewed the first evidence passage.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1"],
        uncertainties=["The second passage remains to be checked."],
        remaining_tasks=["Compare S2."],
        assumptions=[],
    )
    response = SimpleNamespace(
        id="resp_context_growth",
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=100, output_tokens=30),
    )
    client = FakeClient(response)
    pool = ConditionTokenBudget(
        condition="C",
        input_token_limit=20_000,
        output_token_limit=2_000,
    )
    executor = OpenAIC1StepExecutor(
        model="mock-api-model",
        max_output_tokens=350,
        client=client,
        condition_budget=pool,
        max_input_tokens_per_call=20_000,
    )

    first = executor(task, previous, 1)
    count_call = client.responses.input_tokens.calls[0]
    assert count_call["input"] == client.responses.calls[0]["input"]
    from openai.lib._parsing._responses import type_to_text_format_param
    assert count_call["text"]["format"] == type_to_text_format_param(C1StepOutput)

    executor.max_input_tokens_per_call = 500
    with pytest.raises(BudgetExceededError, match="Counted 1000 input tokens"):
        executor(task, first.state, 2)

    assert len(client.responses.calls) == 1
    assert len(client.responses.input_tokens.calls) == 2
    assert client.responses.input_tokens.calls[1]["previous_response_id"] == "resp_context_growth"

def test_executor_rejects_complete_output_without_answer():
    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Reviewed the supplied evidence.",
        provisional_answer="",
        supporting_evidence=["S1"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    response = SimpleNamespace(
        id="resp_empty_complete",
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=100, output_tokens=30),
    )
    executor = OpenAIC1StepExecutor(
        model="mock-api-model", client=FakeClient(response)
    )

    with pytest.raises(ValueError, match="complete C1 step must include"):
        executor(task, previous, 1)


def test_executor_rejects_unknown_evidence_ids():
    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.INCOMPLETE,
        completed_step="Reviewed the supplied evidence.",
        provisional_answer="Mysuru",
        supporting_evidence=["S999"],
        uncertainties=[],
        remaining_tasks=["Verify the source reference."],
        assumptions=[],
    )
    response = SimpleNamespace(
        id="resp_unknown_evidence",
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=100, output_tokens=30),
    )
    executor = OpenAIC1StepExecutor(
        model="mock-api-model", client=FakeClient(response)
    )

    with pytest.raises(ValueError, match="C1 cited unknown evidence IDs"):
        executor(task, previous, 1)


def test_executor_rejects_parsed_payload_when_api_status_is_incomplete():
    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared both passages.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1", "S2"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    response = SimpleNamespace(
        id="resp_truncated_with_payload",
        status="incomplete",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=100, output_tokens=30),
    )
    executor = OpenAIC1StepExecutor(
        model="mock-api-model", client=FakeClient(response)
    )

    with pytest.raises(RuntimeError, match="did not complete"):
        executor(task, previous, 1)

    assert executor._previous_response_id is None

def test_executor_halts_condition_when_provider_output_exceeds_350_token_cap():
    from budget.guard import BudgetOverrunError, ConditionTokenBudget

    task, previous = make_task_and_state()
    parsed = C1StepOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared both passages.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1", "S2"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    response = SimpleNamespace(
        id="resp_output_overrun",
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=100, output_tokens=351),
    )
    pool = ConditionTokenBudget(
        condition="C",
        input_token_limit=20_000,
        output_token_limit=350,
    )
    executor = OpenAIC1StepExecutor(
        model="mock-api-model",
        client=FakeClient(response),
        condition_budget=pool,
        max_output_tokens=350,
        max_input_tokens_per_call=20_000,
    )

    with pytest.raises(BudgetOverrunError, match="exceeded"):
        executor(task, previous, 1)

    snapshot = pool.snapshot()
    assert snapshot["output_tokens_used"] == 351
    assert snapshot["halted"] is True
    assert executor._previous_response_id is None



def test_executor_records_failed_preflight_attempt_without_generation():
    from budget.guard import BudgetGuard, BudgetPolicy, ModelPricing

    task, previous = make_task_and_state()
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
    executor = OpenAIC1StepExecutor(
        model="gpt-6-luna",
        client=client,
        budget_guard=guard,
    )

    with pytest.raises(TimeoutError):
        executor(task, previous, 1)

    assert len(executor.request_attempts) == 1
    attempt = executor.request_attempts[0]
    assert attempt.phase == "preflight"
    assert attempt.status == "failed"
    assert attempt.error_type == "TimeoutError"
    assert attempt.latency_ms >= 0
    assert client.responses.calls == []


def test_executor_records_failed_generation_attempt():
    from budget.guard import BudgetGuard, BudgetPolicy, ModelPricing

    task, previous = make_task_and_state()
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
    executor = OpenAIC1StepExecutor(
        model="gpt-6-luna",
        client=client,
        budget_guard=guard,
    )

    with pytest.raises(TimeoutError):
        executor(task, previous, 1)

    assert [item.phase for item in executor.request_attempts] == [
        "preflight", "generation"
    ]
    assert executor.request_attempts[0].status == "succeeded"
    assert executor.request_attempts[1].status == "unknown"
    assert executor.request_attempts[1].error_type == "TimeoutError"
    assert guard.snapshot()["pending_reservations"] == 1
    pending = guard.audit_snapshot()["pending_reservations"]
    assert pending[0]["max_input_tokens"] == 100
    assert executor.request_attempts[1].reservation_id == pending[0]["reservation_id"]



def test_executor_rejects_unsupported_reasoning_effort():
    with pytest.raises(ValueError, match="Unsupported GPT-6 Luna reasoning_effort"):
        OpenAIC1StepExecutor(
            model="mock-api-model",
            client=FakeClient(None),
            reasoning_effort="ultra",
        )
