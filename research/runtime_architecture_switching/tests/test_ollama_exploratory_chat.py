"""Offline tests for the isolated exploratory Ollama request path."""
from types import SimpleNamespace

import pytest

from budget.guard import BudgetExceededError
from agent.ollama_exploratory_budget import (
    ExploratoryBudgetExceeded,
    ExploratoryBudgetOverrun,
    ExploratoryConditionBudget,
    ExploratoryBudgetPolicy,
)
from agent.ollama_exploratory_chat import (
    ExploratoryRequestError,
    chat_with_exploratory_budget,
)
from agent.ollama_prompt_estimator import PromptEstimate


class FakeEstimator:
    def __init__(self, count=100):
        self.count = count
        self.calls = 0

    def estimate(self, messages):
        self.calls += 1
        return PromptEstimate(token_count=self.count, rendered_characters=500)


class FakeClient:
    def __init__(self, response=None, error=None, output_cap=512, request_byte_cap=16384):
        self.config = SimpleNamespace(
            max_output_tokens=output_cap,
            max_request_bytes_per_call=request_byte_cap,
        )
        self.response = response or {
            "prompt_eval_count": 100,
            "eval_count": 25,
        }
        self.error = error
        self.verified = 0
        self.calls = 0

    def verify_model_digest(self):
        self.verified += 1

    def chat(self, *, messages, output_schema):
        self.calls += 1
        if self.error:
            raise self.error
        return self.response


def invoke(client, budget=None, estimator=None, attempts=None):
    return chat_with_exploratory_budget(
        client,
        messages=[{"role": "user", "content": "test prompt"}],
        output_schema={"type": "object"},
        condition_budget=budget or ExploratoryConditionBudget(condition="C"),
        prompt_estimator=estimator or FakeEstimator(),
        request_attempts=attempts,
    )


def test_success_reconciles_provider_usage_and_records_estimate():
    budget = ExploratoryConditionBudget(condition="C")
    estimator = FakeEstimator(3200)
    client = FakeClient({"prompt_eval_count": 3210, "eval_count": 40})
    attempts = []

    response = invoke(client, budget, estimator, attempts)

    snapshot = budget.snapshot()
    assert response["prompt_eval_count"] == 3210
    assert snapshot["input_tokens_used"] == 3210
    assert snapshot["output_tokens_used"] == 40
    assert snapshot["completed_calls"] == 1
    assert snapshot["warning_calls"] == 1
    assert snapshot["halted"] is False
    assert client.verified == 1
    assert client.calls == 1
    assert attempts[0].counted_input_tokens == 3200


def test_estimated_input_above_hard_cap_blocks_before_dispatch():
    budget = ExploratoryConditionBudget(condition="C")
    client = FakeClient()
    with pytest.raises(ExploratoryBudgetExceeded, match="per-call hard limit"):
        invoke(client, budget, FakeEstimator(3329))
    assert client.calls == 0
    assert budget.snapshot()["pending_calls"] == 0


def test_actual_input_overrun_is_recorded_and_halts():
    budget = ExploratoryConditionBudget(condition="C")
    client = FakeClient({"prompt_eval_count": 3330, "eval_count": 20})
    with pytest.raises(ExploratoryBudgetOverrun):
        invoke(client, budget, FakeEstimator(3200))
    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 3330
    assert snapshot["halted"] is True


def test_ambiguous_generation_failure_retains_reservation():
    budget = ExploratoryConditionBudget(condition="D")
    client = FakeClient(error=TimeoutError("simulated timeout"))
    with pytest.raises(TimeoutError):
        invoke(client, budget)
    snapshot = budget.snapshot()
    assert snapshot["halted"] is True
    assert snapshot["pending_calls"] == 1
    assert snapshot["input_tokens_reserved"] == 3328
    assert snapshot["output_tokens_reserved"] == 512


def test_missing_usage_retains_reservation_and_halts():
    budget = ExploratoryConditionBudget(condition="D")
    client = FakeClient({"message": {"role": "assistant", "content": "{}"}})
    with pytest.raises(ExploratoryRequestError, match="lacks valid"):
        invoke(client, budget)
    snapshot = budget.snapshot()
    assert snapshot["halted"] is True
    assert snapshot["pending_calls"] == 1


def test_serialized_request_byte_ceiling_blocks_before_dispatch():
    budget = ExploratoryConditionBudget(condition="C")
    client = FakeClient(request_byte_cap=700)
    attempts = []

    with pytest.raises(BudgetExceededError, match="byte ceiling"):
        chat_with_exploratory_budget(
            client,
            messages=[{"role": "user", "content": "x" * 1000}],
            output_schema={"type": "object", "properties": {"answer": {"type": "string"}}},
            condition_budget=budget,
            prompt_estimator=FakeEstimator(),
            request_attempts=attempts,
        )

    assert client.verified == 0
    assert client.calls == 0
    assert budget.snapshot()["pending_calls"] == 0
    assert attempts[0].phase == "preflight"
    assert attempts[0].status == "failed"
    assert attempts[0].error_type == "BudgetExceededError"


def test_output_cap_mismatch_blocks_before_dispatch():
    budget = ExploratoryConditionBudget(
        condition="C",
        policy=ExploratoryBudgetPolicy(output_tokens_per_call=512),
    )
    client = FakeClient(output_cap=1024)
    with pytest.raises(ValueError, match="does not match"):
        invoke(client, budget)
    assert client.calls == 0

def test_exploratory_policy_snapshot_exposes_context_and_distinct_thresholds():
    policy = ExploratoryBudgetPolicy()
    budget = ExploratoryConditionBudget(condition="C", policy=policy)

    snapshot = budget.snapshot()

    assert snapshot["warning_input_tokens"] == 3072
    assert snapshot["hard_input_tokens_per_call"] == 3328
    assert snapshot["output_tokens_per_call"] == 512
    assert snapshot["context_tokens"] == 4096
    assert snapshot["context_headroom_tokens"] == 256
    assert (
        snapshot["hard_input_tokens_per_call"]
        + snapshot["output_tokens_per_call"]
        + snapshot["context_headroom_tokens"]
        == snapshot["context_tokens"]
    )


@pytest.mark.parametrize(
    ("actual_input", "actual_output"),
    [(3329, 10), (100, 513)],
)
def test_exploratory_actual_per_call_overrun_records_usage_and_halts(
    actual_input, actual_output
):
    budget = ExploratoryConditionBudget(condition="C")
    client = FakeClient({
        "prompt_eval_count": actual_input,
        "eval_count": actual_output,
    })

    with pytest.raises(ExploratoryBudgetOverrun):
        invoke(client, budget)

    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == actual_input
    assert snapshot["output_tokens_used"] == actual_output
    assert snapshot["completed_calls"] == 1
    assert snapshot["pending_calls"] == 0
    assert snapshot["halted"] is True
