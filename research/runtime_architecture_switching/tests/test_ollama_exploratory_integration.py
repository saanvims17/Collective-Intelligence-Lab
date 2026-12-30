"""Offline integration tests for exploratory C/D Ollama budgets."""
import json
from pathlib import Path

from checkpoint.schema import (
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)
from agent.ollama_config import OllamaConfig
from agent.ollama_executor import OllamaC1StepExecutor
from agent.ollama_exploratory_adapters import (
    ExploratoryOllamaC1StepExecutor,
    ExploratoryOllamaCentralAggregator,
    ExploratoryFourConditionRunner,
    build_exploratory_budgets,
)


MODEL_DIGEST = "d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911"


class FakeEstimate:
    def estimate(self, messages):
        return type("Estimate", (), {"token_count": 100, "rendered_characters": 400})()


def _output():
    return json.dumps({
        "status": "incomplete",
        "completed_step": "Reviewed the supplied evidence.",
        "provisional_answer": "Mysuru",
        "supporting_evidence": ["S1"],
        "uncertainties": [],
        "remaining_tasks": ["Verify the answer."],
        "assumptions": [],
    })


class FakeOllamaClient:
    def __init__(self, config=None):
        self.config = config or OllamaConfig()
        self.calls = []

    def verify_model_digest(self):
        return self.config.expected_model_digest

    def chat(self, *, messages, output_schema):
        self.calls.append(messages)
        return {
            "done": True,
            "done_reason": "stop",
            "message": {"role": "assistant", "content": _output()},
            "prompt_eval_count": 100,
            "eval_count": 20,
            "eval_duration": 1_000_000,
        }


def _checkpoint():
    return Checkpoint(
        checkpoint_id="explore_cp",
        task_id="explore_task",
        task=TaskData(
            question="Where was the event held?",
            evidence=(Evidence(source_id="S1", content="The event was held in Mysuru."),),
            success_criteria=("Identify the event location.",),
        ),
        execution_state=ExecutionState(status=CheckpointStatus.INCOMPLETE),
        metadata=CheckpointMetadata(
            model_id="qwen3.5:9b",
            model_digest=MODEL_DIGEST,
            input_tokens=0,
            output_tokens=0,
        ),
    )


def _approved_config():
    return {
        "status": "approved",
        "approval": {
            "protocol_approved": True,
            "sampling_seed_approved": True,
            "manifest_creation_approved": True,
            "runtime_model_approved": True,
            "resource_limits_approved": True,
            "cost_accounting_approved": True,
            "live_inference_approved": True,
        },
    }


def _build_runner():
    config = OllamaConfig()
    budgets = build_exploratory_budgets()
    estimator = FakeEstimate()

    def factory():
        return ExploratoryOllamaC1StepExecutor(
            exploratory_budgets=budgets,
            prompt_estimator=estimator,
            config=config,
            client=FakeOllamaClient(config),
        )

    aggregator = ExploratoryOllamaCentralAggregator(
        exploratory_budgets=budgets,
        prompt_estimator=estimator,
        config=config,
        client=FakeOllamaClient(config),
    )
    original = OllamaC1StepExecutor(
        config=config,
        client=FakeOllamaClient(config),
    )
    runner = ExploratoryFourConditionRunner(
        executor_factory=factory,
        aggregator=aggregator,
        exploratory_budgets=budgets,
        post_checkpoint_steps=1,
    )
    return runner, original, budgets


def test_runner_uses_separate_four_call_exploratory_pools_for_c_and_d():
    runner, original, budgets = _build_runner()

    result = runner.run(
        checkpoint=_checkpoint(),
        original_executor=original,
        pilot_config=_approved_config(),
    )

    assert result.condition_c.steps == 4
    assert len(result.condition_d_agents) == 3
    assert runner._condition_budgets == {}
    assert budgets["C"].snapshot()["completed_calls"] == 4
    assert budgets["D"].snapshot()["completed_calls"] == 4
    assert budgets["C"].snapshot()["input_tokens_used"] == 400
    assert budgets["D"].snapshot()["input_tokens_used"] == 400
    assert budgets["D"].snapshot()["output_tokens_used"] == 80
    assert budgets["D"].snapshot()["halted"] is False


def test_all_d_agents_and_aggregator_share_the_exact_same_budget():
    runner, original, budgets = _build_runner()
    runner.run(
        checkpoint=_checkpoint(),
        original_executor=original,
        pilot_config=_approved_config(),
    )

    d_executors = [
        executor for stage, executor in runner._created_executors
        if stage in {"D1", "D2", "D3"}
    ]
    assert len(d_executors) == 3
    assert all(executor.exploratory_budgets["D"] is budgets["D"] for executor in d_executors)
    assert runner.aggregator.exploratory_budgets["D"] is budgets["D"]


def test_runner_collects_deduplicated_exploratory_budget_snapshots():
    runner, original, budgets = _build_runner()
    runner.run(
        checkpoint=_checkpoint(),
        original_executor=original,
        pilot_config=_approved_config(),
    )

    snapshots = runner._collect_exploratory_budget_snapshots()
    assert set(snapshots) == {"C", "D"}
    assert snapshots["C"]["completed_calls"] == 4
    assert snapshots["D"]["completed_calls"] == 4


def test_run_and_persist_writes_exploratory_budget_snapshots():
    runner, original, budgets = _build_runner()

    class Ledger:
        config = None

        def save_result(self, **kwargs):
            self.config = kwargs["config"]

        def save_failure(self, **kwargs):
            raise AssertionError("Unexpected failed run.")

    ledger = Ledger()
    runner.run_and_persist(
        checkpoint=_checkpoint(),
        original_executor=original,
        ledger=ledger,
        run_id="explore_run_test",
        config=_approved_config(),
    )

    snapshots = ledger.config["exploratory_condition_budgets"]
    assert set(snapshots) == {"C", "D"}
    assert snapshots["C"]["completed_calls"] == 4
    assert snapshots["D"]["completed_calls"] == 4
    request_metrics = ledger.config["request_metrics"]
    assert request_metrics["C"][0]["generation_latency_ms"] == 1.0
    assert request_metrics["C"][0]["generation_http_latency_ms"] >= 0
    assert all(
        request_metrics[name][0]["generation_http_latency_ms"] >= 0
        for name in ("D1", "D2", "D3")
    )
    assert request_metrics["D_aggregator"]["generation_latency_ms"] == 1.0
    assert request_metrics["D_aggregator"]["generation_http_latency_ms"] >= 0


def test_runner_rejects_call_plan_that_does_not_match_four_call_policy():
    import pytest
    from agent.ollama_exploratory_budget import ExploratoryBudgetPolicy

    config = OllamaConfig()
    budgets = build_exploratory_budgets(
        ExploratoryBudgetPolicy(call_opportunities=4)
    )
    estimator = FakeEstimate()
    aggregator = ExploratoryOllamaCentralAggregator(
        exploratory_budgets=budgets,
        prompt_estimator=estimator,
        config=config,
        client=FakeOllamaClient(config),
    )
    with pytest.raises(ValueError, match="call_opportunities"):
        ExploratoryFourConditionRunner(
            executor_factory=lambda: None,
            aggregator=aggregator,
            exploratory_budgets=budgets,
            post_checkpoint_steps=2,
        )



def test_runner_rejects_executor_factory_with_unshared_budget_mapping_before_a():
    import pytest

    config = OllamaConfig()
    budgets = build_exploratory_budgets()
    estimator = FakeEstimate()
    aggregator = ExploratoryOllamaCentralAggregator(
        exploratory_budgets=budgets,
        prompt_estimator=estimator,
        config=config,
        client=FakeOllamaClient(config),
    )

    def incorrect_factory():
        return ExploratoryOllamaC1StepExecutor(
            exploratory_budgets=build_exploratory_budgets(),
            prompt_estimator=estimator,
            config=config,
            client=FakeOllamaClient(config),
        )

    original_client = FakeOllamaClient(config)
    original = OllamaC1StepExecutor(config=config, client=original_client)
    runner = ExploratoryFourConditionRunner(
        executor_factory=incorrect_factory,
        aggregator=aggregator,
        exploratory_budgets=budgets,
        post_checkpoint_steps=1,
    )

    with pytest.raises(ValueError, match="exact exploratory budget mapping"):
        runner.run(
            checkpoint=_checkpoint(),
            original_executor=original,
            pilot_config=_approved_config(),
        )
    assert original_client.calls == []


def test_c1_executor_records_http_and_model_evaluation_latency_separately():
    config = OllamaConfig()
    budgets = build_exploratory_budgets()
    executor = ExploratoryOllamaC1StepExecutor(
        exploratory_budgets=budgets,
        prompt_estimator=FakeEstimate(),
        config=config,
        client=FakeOllamaClient(config),
    )
    executor.budget_stage = "C"

    result = executor(
        _checkpoint().task,
        _checkpoint().execution_state,
        step_number=1,
    )

    metrics = result.request_metrics

    assert metrics.generation_latency_ms == 1.0
    assert metrics.generation_http_latency_ms is not None
    assert metrics.generation_http_latency_ms >= 0
    assert metrics.total_request_latency_ms == (
        metrics.preflight_latency_ms + metrics.generation_http_latency_ms
    )


def test_d_aggregator_records_http_and_model_evaluation_latency_separately():
    config = OllamaConfig()
    budgets = build_exploratory_budgets()
    aggregator = ExploratoryOllamaCentralAggregator(
        exploratory_budgets=budgets,
        prompt_estimator=FakeEstimate(),
        config=config,
        client=FakeOllamaClient(config),
    )
    checkpoint = _checkpoint()

    result = aggregator(
        checkpoint,
        (
            checkpoint.execution_state,
            checkpoint.execution_state,
            checkpoint.execution_state,
        ),
    )

    metrics = result.request_metrics

    assert metrics.generation_latency_ms == 1.0
    assert metrics.generation_http_latency_ms is not None
    assert metrics.generation_http_latency_ms >= 0
    assert metrics.total_request_latency_ms == (
        metrics.preflight_latency_ms + metrics.generation_http_latency_ms
    )



def test_cumulative_strategy_preserves_conversation_history():
    config = OllamaConfig()
    budgets = build_exploratory_budgets()
    client = FakeOllamaClient(config)
    executor = ExploratoryOllamaC1StepExecutor(
        exploratory_budgets=budgets,
        prompt_estimator=FakeEstimate(),
        config=config,
        client=client,
        history_strategy="cumulative",
    )
    executor.budget_stage = "C"
    checkpoint = _checkpoint()

    first = executor(checkpoint.task, checkpoint.execution_state, step_number=1)
    executor(checkpoint.task, first.state, step_number=2)

    assert [message["role"] for message in client.calls[1]] == [
        "system", "user", "assistant", "user"
    ]
    assert executor.conversation_length == 5


def test_bounded_state_payload_preserves_critical_state_and_bounds_collections():
    state = ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=("Step 1", "Step 2", "Step 3", "Step 4"),
        provisional_answer="Complete provisional answer",
        supporting_evidence=("S1", "S2", "S3"),
        uncertainties=("Uncertainty 1", "Uncertainty 2", "Uncertainty 3"),
        remaining_tasks=("Task 1", "Task 2", "Task 3"),
        assumptions=("Assumption 1", "Assumption 2", "Assumption 3"),
        observable_history=(
            "Started", "Reviewed source", "Started", "Drafted answer",
            "Reviewed source", "Verified evidence",
        ),
    )
    original = state.model_dump(mode="json")
    bounded = ExploratoryOllamaC1StepExecutor._bounded_state_payload(state)

    assert bounded["status"] == original["status"]
    assert bounded["completed_steps"] == ["Step 3", "Step 4"]
    assert bounded["provisional_answer"] == "Complete provisional answer"
    assert bounded["supporting_evidence"] == ["S1", "S2", "S3"]
    assert bounded["uncertainties"] == ["Uncertainty 1", "Uncertainty 2", "Uncertainty 3"]
    assert bounded["remaining_tasks"] == ["Task 1", "Task 2", "Task 3"]
    assert bounded["assumptions"] == ["Assumption 2", "Assumption 3"]
    assert bounded["observable_history"] == ["Reviewed source", "Verified evidence"]
    assert state.model_dump(mode="json") == original


def test_bounded_stateless_c_restarts_each_c_call_without_carrying_assistant_history():
    config = OllamaConfig()
    budgets = build_exploratory_budgets()
    client = FakeOllamaClient(config)
    executor = ExploratoryOllamaC1StepExecutor(
        exploratory_budgets=budgets,
        prompt_estimator=FakeEstimate(),
        config=config,
        client=client,
        history_strategy="bounded_stateless_c",
    )
    executor.budget_stage = "C"
    checkpoint = _checkpoint()

    first = executor(checkpoint.task, checkpoint.execution_state, step_number=1)
    executor(checkpoint.task, first.state, step_number=2)

    assert len(client.calls) == 2
    assert all([message["role"] for message in call] == ["system", "user"] for call in client.calls)
    assert executor.conversation_length == 0


def test_bounded_stateless_c_uses_bounded_projection_and_keeps_d_cumulative():
    config = OllamaConfig()
    budgets = build_exploratory_budgets()
    checkpoint = _checkpoint()
    state = ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=("Step 1", "Step 2", "Step 3"),
        provisional_answer="Full answer",
        supporting_evidence=("S1", "S2"),
        uncertainties=("Keep this uncertainty",),
        remaining_tasks=("Task 1", "Task 2"),
        assumptions=("Assumption 1", "Assumption 2", "Assumption 3"),
        observable_history=("A", "B", "C", "A", "D"),
    )
    original = state.model_dump(mode="json")
    client = FakeOllamaClient(config)
    executor = ExploratoryOllamaC1StepExecutor(
        exploratory_budgets=budgets, prompt_estimator=FakeEstimate(),
        config=config, client=client, history_strategy="bounded_stateless_c",
    )
    executor.budget_stage = "C"
    executor(checkpoint.task, state, step_number=4)

    assert [m["role"] for m in client.calls[0]] == ["system", "user"]
    bounded = json.loads(client.calls[0][1]["content"])["previous_observable_state"]
    assert bounded["completed_steps"] == ["Step 2", "Step 3"]
    assert bounded["observable_history"] == ["A", "D"]
    assert bounded["supporting_evidence"] == ["S1", "S2"]
    assert bounded["remaining_tasks"] == ["Task 1", "Task 2"]
    assert bounded["uncertainties"] == ["Keep this uncertainty"]
    assert bounded["assumptions"] == ["Assumption 2", "Assumption 3"]
    assert state.model_dump(mode="json") == original
    assert executor.conversation_length == 0

    d_client = FakeOllamaClient(config)
    d_executor = ExploratoryOllamaC1StepExecutor(
        exploratory_budgets=budgets, prompt_estimator=FakeEstimate(),
        config=config, client=d_client, history_strategy="bounded_stateless_c",
    )
    d_executor.budget_stage = "D1"
    first = d_executor(checkpoint.task, checkpoint.execution_state, step_number=1)
    d_executor(checkpoint.task, first.state, step_number=2)
    assert [m["role"] for m in d_client.calls[1]] == [
        "system", "user", "assistant", "user"
    ]
    assert d_executor.conversation_length == 5


def test_executor_rejects_unknown_history_strategy():
    import pytest
    config = OllamaConfig()
    with pytest.raises(ValueError, match="history_strategy"):
        ExploratoryOllamaC1StepExecutor(
            exploratory_budgets=build_exploratory_budgets(),
            prompt_estimator=FakeEstimate(), config=config,
            client=FakeOllamaClient(config), history_strategy="unknown",
        )


def test_compacted_and_bounded_stateless_c_strategies_remain_opt_in():
    config = OllamaConfig()
    budgets = build_exploratory_budgets()
    checkpoint = _checkpoint()
    for strategy in ("compacted_stateless_c", "bounded_stateless_c"):
        client = FakeOllamaClient(config)
        executor = ExploratoryOllamaC1StepExecutor(
            exploratory_budgets=budgets,
            prompt_estimator=FakeEstimate(),
            config=config,
            client=client,
            history_strategy=strategy,
        )
        executor.budget_stage = "C"
        executor(checkpoint.task, checkpoint.execution_state, step_number=1)
        assert [m["role"] for m in client.calls[0]] == ["system", "user"]
        assert executor.conversation_length == 0


def test_compacted_stateless_c_compacts_only_consecutive_generated_events():
    state = ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=("Step 1", "Step 2", "Step 3"),
        provisional_answer="Full provisional answer",
        supporting_evidence=("S1", "S2"),
        uncertainties=("Keep uncertainty",),
        remaining_tasks=("Keep task",),
        assumptions=("Keep assumption",),
        observable_history=(
            "Synthetic event A",
            "C1 step 2 completed.",
            "C1 step 3 completed.",
            "Synthetic event B",
            "C1 step 5 completed.",
        ),
    )
    original = state.model_dump(mode="json")

    compacted = ExploratoryOllamaC1StepExecutor._compacted_state_payload(state)

    assert compacted["observable_history"] == [
        "Synthetic event A",
        "C1 steps 2-3 completed.",
        "Synthetic event B",
        "C1 step 5 completed.",
    ]
    assert compacted["completed_steps"] == original["completed_steps"]
    assert compacted["provisional_answer"] == original["provisional_answer"]
    assert compacted["supporting_evidence"] == original["supporting_evidence"]
    assert compacted["uncertainties"] == original["uncertainties"]
    assert compacted["remaining_tasks"] == original["remaining_tasks"]
    assert compacted["assumptions"] == original["assumptions"]
    assert state.model_dump(mode="json") == original
