
"""Offline tests for matched local-Ollama condition token budgets."""

import pytest

from agent.ollama_budget import chat_with_condition_budget
from agent.ollama_config import OllamaConfig
from budget.guard import BudgetExceededError, ConditionTokenBudget


class FakeClient:
    def __init__(self, response=None, error=None):
        self.response = response or {
            "prompt_eval_count": 120,
            "eval_count": 40,
            "done": True,
            "done_reason": "stop",
        }
        self.error = error
        self.calls = 0

    def chat(self, **kwargs):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.response


def test_ollama_config_pins_approved_per_call_limits():
    config = OllamaConfig()
    assert config.max_input_tokens_per_call == 3072
    assert config.max_output_tokens == 512
    assert config.max_preflight_request_bytes_per_call == 15000
    assert config.max_request_bytes_per_call == 16384
    assert (
        config.max_input_tokens_per_call + config.max_output_tokens
        <= config.num_ctx
    )


def test_budgeted_chat_reconciles_actual_ollama_usage():
    budget = ConditionTokenBudget(
        condition="C",
        input_token_limit=3072 * 4,
        output_token_limit=512 * 4,
    )
    client = FakeClient()

    response = chat_with_condition_budget(
        client,
        messages=[{"role": "user", "content": "Where was the event held?"}],
        output_schema={"type": "object"},
        condition_budget=budget,
        max_input_tokens=3072,
        max_output_tokens=512,
        max_request_bytes=16384,
    )

    assert response["done"] is True
    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 120
    assert snapshot["output_tokens_used"] == 40
    assert snapshot["pending_calls"] == 0
    assert snapshot["completed_calls"] == 1


def test_oversized_input_is_blocked_before_ollama_call():
    budget = ConditionTokenBudget(
        condition="C",
        input_token_limit=3072 * 4,
        output_token_limit=512 * 4,
    )
    client = FakeClient()

    with pytest.raises(BudgetExceededError, match="byte ceiling"):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "x" * 20000}],
            output_schema={"type": "object"},
            condition_budget=budget,
            max_input_tokens=3072,
            max_output_tokens=512,
            max_request_bytes=16384,
        )

    assert client.calls == 0
    assert budget.snapshot()["pending_calls"] == 0


def test_ambiguous_request_retains_reservation_and_halts_condition():
    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=3072 * 4,
        output_token_limit=512 * 4,
    )
    client = FakeClient(error=TimeoutError("synthetic timeout"))

    with pytest.raises(TimeoutError, match="synthetic timeout"):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "short prompt"}],
            output_schema={"type": "object"},
            condition_budget=budget,
            max_input_tokens=3072,
            max_output_tokens=512,
            max_request_bytes=16384,
        )

    snapshot = budget.snapshot()
    assert snapshot["halted"] is True
    assert snapshot["pending_calls"] == 1
    assert snapshot["output_tokens_reserved"] == 512


def test_parallel_condition_budget_is_shared_and_capped():
    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=3072 * 4,
        output_token_limit=512 * 4,
    )

    reservations = [
        budget.reserve(input_tokens=3072, output_tokens=512)
        for _ in range(4)
    ]

    assert len(reservations) == 4

    with pytest.raises(BudgetExceededError):
        budget.reserve(input_tokens=1, output_tokens=1)

    snapshot = budget.snapshot()
    assert snapshot["input_tokens_reserved"] == 3072 * 4
    assert snapshot["output_tokens_reserved"] == 512 * 4


def test_runner_assigns_equal_four_call_pools_to_ollama_c_and_d():
    from agent.c1 import StepExecution
    from agent.experiment_runner import (
        AggregationResult,
        FourConditionRunner,
    )
    from checkpoint.schema import (
        Checkpoint,
        CheckpointMetadata,
        CheckpointStatus,
        Evidence,
        ExecutionState,
        TaskData,
    )

    task = TaskData(
        question="Where was the event held?",
        evidence=(
            Evidence(
                source_id="S1",
                content="The event was held in Mysuru.",
            ),
        ),
        success_criteria=("Identify the event location.",),
    )

    checkpoint = Checkpoint(
        checkpoint_id="cp_budget_test",
        task_id="task_budget_test",
        task=task,
        execution_state=ExecutionState(
            status=CheckpointStatus.INCOMPLETE
        ),
        metadata=CheckpointMetadata(
            model_id="qwen3.5:9b",
            input_tokens=0,
            output_tokens=0,
        ),
    )

    class BudgetAwareFakeExecutor:
        model = "qwen3.5:9b"
        max_input_tokens_per_call = 3072
        max_request_bytes_per_call = 16384
        max_preflight_request_bytes_per_call = 15000
        max_output_tokens = 512
        supports_condition_token_budget = True

        def __init__(self):
            self.condition_budget = None
            self.budget_stage = "unassigned"

        def __call__(self, task, previous_state, step_number):
            if self.condition_budget is not None:
                reservation_id = self.condition_budget.reserve(
                    input_tokens=100,
                    output_tokens=20,
                )
                self.condition_budget.record_usage(
                    reservation_id,
                    input_tokens=100,
                    output_tokens=20,
                )

            return StepExecution(
                state=previous_state,
                input_tokens=100,
                output_tokens=20,
            )

    class BudgetAwareFakeAggregator:
        model = "qwen3.5:9b"
        max_input_tokens_per_call = 3072
        max_request_bytes_per_call = 16384
        max_preflight_request_bytes_per_call = 15000
        max_output_tokens = 512
        supports_condition_token_budget = True

        def __init__(self):
            self.condition_budget = None

        def __call__(self, checkpoint, states):
            if self.condition_budget is not None:
                reservation_id = self.condition_budget.reserve(
                    input_tokens=100,
                    output_tokens=20,
                )
                self.condition_budget.record_usage(
                    reservation_id,
                    input_tokens=100,
                    output_tokens=20,
                )

            return AggregationResult(
                state=states[0],
                input_tokens=100,
                output_tokens=20,
            )

    aggregator = BudgetAwareFakeAggregator()

    runner = FourConditionRunner(
        executor_factory=BudgetAwareFakeExecutor,
        aggregator=aggregator,
        post_checkpoint_steps=1,
    )

    result = runner.run(
        checkpoint=checkpoint,
        original_executor=BudgetAwareFakeExecutor(),
    )

    snapshots = {
        name: budget.snapshot()
        for name, budget in runner._condition_budgets.items()
    }

    assert set(snapshots) == {"C", "D"}

    assert snapshots["C"]["input_token_limit"] == 3072 * 4
    assert snapshots["D"]["input_token_limit"] == 3072 * 4

    assert snapshots["C"]["output_token_limit"] == 512 * 4
    assert snapshots["D"]["output_token_limit"] == 512 * 4
    assert snapshots["C"]["input_token_limit"] == snapshots["D"]["input_token_limit"]

    assert snapshots["C"]["completed_calls"] == 4
    assert snapshots["D"]["completed_calls"] == 4

    assert snapshots["C"]["input_tokens_used"] == 400
    assert snapshots["D"]["input_tokens_used"] == 400

    assert result.condition_c.input_tokens == 400
    assert result.condition_d.input_tokens == 400



def test_actual_input_token_overrun_is_reconciled_and_halts_condition():
    from budget.guard import BudgetOverrunError

    budget = ConditionTokenBudget(
        condition="C",
        input_token_limit=3072 * 4,
        output_token_limit=512 * 4,
    )
    client = FakeClient(response={
        "prompt_eval_count": 3073,
        "eval_count": 10,
        "done": True,
        "done_reason": "stop",
    })

    with pytest.raises(BudgetOverrunError, match="exceeded"):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "small payload"}],
            output_schema={"type": "object"},
            condition_budget=budget,
            max_input_tokens=3072,
            max_output_tokens=512,
            max_request_bytes=16384,
        )

    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 3073
    assert snapshot["halted"] is True
    assert snapshot["pending_calls"] == 0



def test_request_attempts_capture_preflight_and_generation_success():
    from agent.request_metrics import RequestAttempt

    attempts: list[RequestAttempt] = []
    client = FakeClient()
    response = chat_with_condition_budget(
        client,
        messages=[{"role": "user", "content": "short prompt"}],
        output_schema={"type": "object"},
        condition_budget=None,
        max_input_tokens=3072,
        max_output_tokens=512,
        max_request_bytes=16384,
        request_attempts=attempts,
    )

    assert response["done"] is True
    assert [(item.phase, item.status) for item in attempts] == [
        ("preflight", "succeeded"),
        ("generation", "succeeded"),
    ]
    assert all(item.latency_ms >= 0 for item in attempts)
    assert attempts[-1].counted_input_tokens == 120


def test_failed_preflight_is_recorded_without_generation_attempt():
    from agent.request_metrics import RequestAttempt

    attempts: list[RequestAttempt] = []
    client = FakeClient()
    with pytest.raises(BudgetExceededError, match="byte ceiling"):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "x" * 20000}],
            output_schema={"type": "object"},
            condition_budget=None,
            max_input_tokens=3072,
            max_output_tokens=512,
            max_request_bytes=16384,
            request_attempts=attempts,
        )

    assert client.calls == 0
    assert len(attempts) == 1
    assert attempts[0].phase == "preflight"
    assert attempts[0].status == "failed"
    assert attempts[0].error_type == "BudgetExceededError"


def test_failed_generation_is_recorded_and_keeps_ambiguous_reservation():
    from agent.request_metrics import RequestAttempt

    attempts: list[RequestAttempt] = []
    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=3072 * 4,
        output_token_limit=512 * 4,
    )
    client = FakeClient(error=TimeoutError("synthetic timeout"))

    with pytest.raises(TimeoutError, match="synthetic timeout"):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "short prompt"}],
            output_schema={"type": "object"},
            condition_budget=budget,
            max_input_tokens=3072,
            max_output_tokens=512,
            max_request_bytes=16384,
            request_attempts=attempts,
        )

    assert [(item.phase, item.status) for item in attempts] == [
        ("preflight", "succeeded"),
        ("generation", "failed"),
    ]
    assert attempts[-1].error_type == "TimeoutError"
    snapshot = budget.snapshot()
    assert snapshot["pending_calls"] == 1
    assert snapshot["halted"] is True

def test_model_digest_is_verified_before_any_generation_request():
    from agent.ollama_client import OllamaAPIError

    class DigestCheckingClient(FakeClient):
        def __init__(self):
            super().__init__()
            self.verified = False

        def verify_model_digest(self):
            self.verified = True
            raise OllamaAPIError("synthetic digest mismatch")

    client = DigestCheckingClient()
    attempts = []
    with pytest.raises(OllamaAPIError, match="digest mismatch"):
        chat_with_condition_budget(
            client,
            messages=[{"role": "user", "content": "short prompt"}],
            output_schema={"type": "object"},
            condition_budget=None,
            max_input_tokens=3072,
            max_output_tokens=512,
            max_request_bytes=16384,
            request_attempts=attempts,
        )

    assert client.verified is True
    assert client.calls == 0
    assert [(item.phase, item.status, item.error_type) for item in attempts] == [
        ("preflight", "failed", "OllamaAPIError")
    ]


def test_ollama_client_accepts_only_the_pinned_model_digest():
    import json
    from agent.ollama_client import OllamaAPIError, OllamaChatClient

    class FakeHTTPResponse:
        def __init__(self, payload):
            self.payload = payload

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(self.payload).encode("utf-8")

    config = OllamaConfig()
    observed = []

    def opener(request, timeout):
        observed.append((request.full_url, request.get_method(), timeout))
        return FakeHTTPResponse({
            "models": [{
                "name": config.model,
                "model": config.model,
                "digest": config.expected_model_digest,
            }]
        })

    client = OllamaChatClient(config, opener=opener)
    assert client.verify_model_digest() == config.expected_model_digest
    assert observed == [
        ("http://localhost:11434/api/tags", "GET", config.timeout_seconds)
    ]

    def mismatched_opener(request, timeout):
        return FakeHTTPResponse({
            "models": [{
                "name": config.model,
                "model": config.model,
                "digest": "0" * 64,
            }]
        })

    mismatched_client = OllamaChatClient(config, opener=mismatched_opener)
    with pytest.raises(OllamaAPIError, match="digest mismatch"):
        mismatched_client.verify_model_digest()

