""""Mock-only tests for the four-condition execution orchestration."""

import sys
from threading import Barrier
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.c1 import StepExecution  # noqa: E402
from agent.aggregation_schema import AggregationOutput  # noqa: E402
from agent.openai_aggregator import OpenAICentralAggregator  # noqa: E402
from agent.experiment_runner import (  # noqa: E402
    AggregationResult,
    FourConditionRunner,
    deterministic_condition_order,
)
from checkpoint.schema import (  # noqa: E402
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
    RequestMetricsRecord,
    RequestAttemptRecord,
)
from checkpoint.manager import save_checkpoint  # noqa: E402
from checkpoint.schema import Checkpoint  # noqa: E402


def make_checkpoint(tmp_path):
    task = TaskData(
        question="Which city is supported by the evidence?",
        evidence=(Evidence(source_id="S1", content="The venue was Mysuru."),),
        success_criteria=("Name the city.",),
    )
    state = ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=("Read S1.",),
        provisional_answer="Mysuru",
        supporting_evidence=("S1",),
        remaining_tasks=("Confirm the answer.",),
    )
    checkpoint = Checkpoint(
        checkpoint_id="CK_RUN_001",
        task_id="TASK_RUN_001",
        task=task,
        execution_state=state,
        metadata=CheckpointMetadata(
            model_id="mock",
            input_tokens=10,
            output_tokens=5,
        ),
    )
    path = save_checkpoint(checkpoint, tmp_path)
    return checkpoint, path


class RecordingExecutor:
    def __init__(self, label, calls):
        self.label = label
        self.calls = calls
        self.conversation_mode = "stateful_history"

    def __call__(self, task, previous_state, step_number):
        self.calls.append((self.label, task, previous_state, step_number))
        return StepExecution(
            state=ExecutionState(
                status=CheckpointStatus.COMPLETE,
                completed_steps=previous_state.completed_steps
                + (f"{self.label} step {step_number}",),
                provisional_answer=self.label,
                supporting_evidence=("S1",),
            ),
            input_tokens=11,
            output_tokens=7,
        )


def test_runner_executes_all_four_conditions_with_isolated_executors(tmp_path):
    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []
    factory_count = []

    def factory():
        label = f"fresh-{len(factory_count) + 1}"
        factory_count.append(label)
        return RecordingExecutor(label, calls)

    def aggregator(received_checkpoint, agent_states):
        assert received_checkpoint is checkpoint
        assert len(agent_states) == 3
        return AggregationResult(
            state=ExecutionState(
                status=CheckpointStatus.COMPLETE,
                provisional_answer="Mysuru",
                supporting_evidence=("S1",),
            ),
            input_tokens=13,
            output_tokens=5,
        )

    original = RecordingExecutor("original-A", calls)
    runner = FourConditionRunner(
        executor_factory=factory,
        aggregator=aggregator,
        post_checkpoint_steps=2,
    )
    result = runner.run(checkpoint=checkpoint, original_executor=original)

    assert result.condition_a.state.provisional_answer == "original-A"
    assert result.condition_b.state.provisional_answer == "fresh-1"
    assert result.condition_c.state.provisional_answer == "fresh-2"
    assert [a.state.provisional_answer for a in result.condition_d_agents] == [
        "fresh-3", "fresh-4", "fresh-5"
    ]
    assert len(factory_count) == 5
    assert [a.agent_id for a in result.condition_d_agents] == ["D1", "D2", "D3"]
    assert result.condition_d.input_tokens == 3 * 2 * 11 + 13
    assert result.condition_d.output_tokens == 3 * 2 * 7 + 5
    assert result.condition_d.steps == 7
    assert result.condition_c.steps == 7  # same total call allowance as D
    assert [entry[3] for entry in calls[:2]] == [2, 3]  # A continues numbering
    assert [entry[3] for entry in calls[2:4]] == [1, 2]  # B restarts numbering
    d_labels = {"fresh-3", "fresh-4", "fresh-5"}
    d_calls = {}
    for label, _, _, step_number in calls:
        if label in d_labels:
            d_calls.setdefault(label, []).append(step_number)
    assert d_calls == {"fresh-3": [2, 3], "fresh-4": [2, 3], "fresh-5": [2, 3]}


def test_c_and_all_d_agents_receive_same_checkpoint_state(tmp_path):
    checkpoint, _ = make_checkpoint(tmp_path)
    first_states = {}

    class CaptureExecutor:
        def __init__(self, label):
            self.label = label
            self.calls = 0

        def __call__(self, task, previous_state, step_number):
            self.calls += 1
            if self.calls == 1:
                first_states[self.label] = previous_state
            return StepExecution(
                state=previous_state,
                input_tokens=1,
                output_tokens=1,
            )

    labels = iter(["B", "C", "D1", "D2", "D3"])

    def aggregator(checkpoint, states):
        return AggregationResult(
            state=states[0],
            input_tokens=1,
            output_tokens=1,
        )

    runner = FourConditionRunner(
        executor_factory=lambda: CaptureExecutor(next(labels)),
        aggregator=aggregator,
    )
    runner.run(
        checkpoint=checkpoint,
        original_executor=CaptureExecutor("A"),
    )

    assert set(first_states) == {"A", "B", "C", "D1", "D2", "D3"}
    for condition in ("C", "D1", "D2", "D3"):
        assert first_states[condition] == checkpoint.execution_state


def test_runner_loads_and_verifies_checkpoint_before_running(tmp_path):
    _, path = make_checkpoint(tmp_path)
    calls = []

    def factory():
        return RecordingExecutor("fresh", calls)

    def aggregator(checkpoint, states):
        return AggregationResult(
            state=states[0],
            input_tokens=0,
            output_tokens=0,
        )

    runner = FourConditionRunner(executor_factory=factory, aggregator=aggregator)
    original = RecordingExecutor("original", calls)
    result = runner.run_from_file(
        checkpoint_path=str(path),
        original_executor=original,
    )
    assert result.checkpoint_id == "CK_RUN_001"


def test_runner_rejects_zero_post_checkpoint_steps():
    with pytest.raises(ValueError, match="at least 1"):
        FourConditionRunner(
            executor_factory=lambda: None,
            aggregator=lambda *_: None,
            post_checkpoint_steps=0,
        )


def test_d_agents_execute_concurrently(tmp_path):
    checkpoint, _ = make_checkpoint(tmp_path)
    barrier = Barrier(3)
    counter = []

    class ParallelExecutor:
        def __init__(self, label):
            self.label = label

        def __call__(self, task, previous_state, step_number):
            if self.label in {"fresh-3", "fresh-4", "fresh-5"}:
                barrier.wait(timeout=3)
            return StepExecution(
                state=ExecutionState(
                    status=CheckpointStatus.COMPLETE,
                    provisional_answer=self.label,
                ),
                input_tokens=1,
                output_tokens=1,
            )

    def factory():
        label = f"fresh-{len(counter) + 1}"
        counter.append(label)
        return ParallelExecutor(label)

    def aggregator(checkpoint, states):
        return AggregationResult(
            state=states[0],
            input_tokens=1,
            output_tokens=1,
        )

    runner = FourConditionRunner(executor_factory=factory, aggregator=aggregator)
    result = runner.run(
        checkpoint=checkpoint,
        original_executor=ParallelExecutor("original-A"),
    )
    assert [agent.agent_id for agent in result.condition_d_agents] == ["D1", "D2", "D3"]



def test_runner_integrates_real_aggregator_adapter_without_network(tmp_path):
    import json
    from types import SimpleNamespace

    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []
    factory_labels = []

    def executor_factory():
        label = f"integrated-{len(factory_labels) + 1}"
        factory_labels.append(label)
        return RecordingExecutor(label, calls)

    parsed = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared all three agent outputs with the original evidence.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    fake_response = SimpleNamespace(
        status="completed",
        output_parsed=parsed,
        usage=SimpleNamespace(input_tokens=300, output_tokens=60),
    )

    class FakeResponses:
        def __init__(self):
            self.calls = []

        def parse(self, **kwargs):
            self.calls.append(kwargs)
            return fake_response

    class FakeClient:
        def __init__(self):
            self.responses = FakeResponses()

    client = FakeClient()
    real_adapter = OpenAICentralAggregator(
        model="mock-api-model",
        client=client,
    )
    runner = FourConditionRunner(
        executor_factory=executor_factory,
        aggregator=real_adapter,
        post_checkpoint_steps=1,
    )

    result = runner.run(
        checkpoint=checkpoint,
        original_executor=RecordingExecutor("original-A", calls),
    )

    assert [agent.agent_id for agent in result.condition_d_agents] == ["D1", "D2", "D3"]
    assert [agent.state.provisional_answer for agent in result.condition_d_agents] == [
        "integrated-3",
        "integrated-4",
        "integrated-5",
    ]
    assert result.condition_d.state.provisional_answer == "Mysuru"
    assert result.condition_d.input_tokens == 3 * 11 + 300
    assert result.condition_d.output_tokens == 3 * 7 + 60

    aggregator_payload = json.loads(client.responses.calls[0]["input"][1]["content"])
    assert [agent["agent_id"] for agent in aggregator_payload["agents"]] == [
        "D1",
        "D2",
        "D3",
    ]
    assert [
        agent["final_observable_state"]["provisional_answer"]
        for agent in aggregator_payload["agents"]
    ] == ["integrated-3", "integrated-4", "integrated-5"]



def test_runner_automatically_persists_completed_experiment_and_initial_usage(tmp_path):
    from persistence.experiment_ledger import ExperimentLedger

    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []

    def factory():
        return RecordingExecutor("fresh", calls)

    def aggregator(checkpoint, states):
        return AggregationResult(
            state=ExecutionState(
                status=CheckpointStatus.COMPLETE,
                provisional_answer="Mysuru",
                supporting_evidence=("S1",),
            ),
            input_tokens=13,
            output_tokens=5,
        )

    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    runner = FourConditionRunner(
        executor_factory=factory,
        aggregator=aggregator,
        post_checkpoint_steps=1,
    )
    run_id, result = runner.run_and_persist(
        checkpoint=checkpoint,
        original_executor=RecordingExecutor("original", calls),
        ledger=ledger,
        run_id="RUN_AUTO_SAVE",
        config={"temperature": 0},
    )

    saved = ledger.get_run(run_id)
    assert run_id == "RUN_AUTO_SAVE"
    assert result.condition_d.state.provisional_answer == "Mysuru"
    assert saved["status"] == "completed"
    assert saved["initial_input_tokens"] == 10
    assert saved["initial_output_tokens"] == 5
    assert saved["model_id"] == "mock"
    assert saved["model_version"] is None
    assert saved["prompt_version"] is None
    assert saved["config"]["temperature"] == 0
    assert saved["usage_complete"] is True
    runtime = saved["config"]["runtime_ms"]
    assert set(runtime) == {"A", "B", "C", "D", "D1", "D2", "D3", "D_aggregator"}
    assert all(isinstance(value, (int, float)) and value >= 0 for value in runtime.values())
    assert runtime["D"] >= runtime["D_aggregator"]
    assert saved["total_input_tokens"] == 10 + 11 + 11 + (4 * 11) + (3 * 11 + 13)
    assert saved["total_output_tokens"] == 5 + 7 + 7 + (4 * 7) + (3 * 7 + 5)
    assert len(saved["conditions"]) == 4
    assert [agent["agent_id"] for agent in saved["agents"]] == ["D1", "D2", "D3"]


def test_run_and_persist_executes_and_persists_deterministic_task_order_and_checkpoint_modes(tmp_path):
    from persistence.experiment_ledger import ExperimentLedger

    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []
    created = []

    def factory():
        executor = RecordingExecutor(f"fresh-{len(created) + 1}", calls)
        created.append(executor)
        return executor

    def aggregator(received_checkpoint, states):
        return AggregationResult(
            state=ExecutionState(
                status=CheckpointStatus.COMPLETE,
                provisional_answer="Mysuru",
                supporting_evidence=("S1",),
            ),
            input_tokens=13,
            output_tokens=5,
        )

    ledger = ExperimentLedger(tmp_path / "ordered.sqlite3")
    seed = 20261231
    runner = FourConditionRunner(
        executor_factory=factory,
        aggregator=aggregator,
        post_checkpoint_steps=1,
    )
    run_id, result = runner.run_and_persist(
        checkpoint=checkpoint,
        original_executor=RecordingExecutor("original", calls),
        ledger=ledger,
        run_id="RUN_RANDOMIZED_ORDER",
        config={
            "execution_order": {
                "algorithm": "sha256_rank_v1",
                "seed": seed,
                "blocks": ["A", "B", "C", "D"],
            },
            "checkpoint_execution_mode": "stateless_observable_state",
        },
    )

    expected = deterministic_condition_order(seed, checkpoint.task_id)
    saved = ledger.get_run(run_id)
    record = saved["config"]["execution_order_record"]
    assert tuple(record["scheduled_order"]) == expected
    assert tuple(record["actual_order"]) == expected
    assert runner.actual_condition_order == expected
    assert created[0].conversation_mode == "stateful_history"  # B
    assert created[1].conversation_mode == "stateless_observable_state"  # C
    assert all(
        item.conversation_mode == "stateless_observable_state"
        for item in created[2:]
    )  # D replicas
    assert result.condition_d.state.provisional_answer == "Mysuru"


def test_runner_records_failed_execution_and_reraises_original_error(tmp_path):
    from persistence.experiment_ledger import ExperimentLedger

    checkpoint, _ = make_checkpoint(tmp_path)
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")

    def aggregator(checkpoint, states):
        raise RuntimeError("synthetic aggregator failure")

    runner = FourConditionRunner(
        executor_factory=lambda: RecordingExecutor("fresh", []),
        aggregator=aggregator,
    )

    with pytest.raises(RuntimeError, match="synthetic aggregator failure"):
        runner.run_and_persist(
            checkpoint=checkpoint,
            original_executor=RecordingExecutor("original", []),
            ledger=ledger,
            run_id="RUN_FAILED",
        )

    saved = ledger.get_run("RUN_FAILED")
    assert saved is not None
    assert saved["status"] == "failed"
    assert saved["error"]["exception_type"] == "RuntimeError"
    assert saved["error"]["message"] == "synthetic aggregator failure"
    assert [item["condition_name"] for item in saved["conditions"]] == ["A", "B", "C"]
    assert all(item["status"] == "complete" for item in saved["conditions"])
    assert [item["agent_id"] for item in saved["agents"]] == ["D1", "D2", "D3"]
    assert all(item["status"] == "complete" for item in saved["agents"])
    assert saved["usage_complete"] is False
    assert saved["total_input_tokens"] == 109
    assert saved["total_output_tokens"] == 68



def test_runner_assigns_budget_stage_labels_to_each_condition(tmp_path):
    checkpoint, _ = make_checkpoint(tmp_path)
    created = []

    class BudgetLabelExecutor:
        def __init__(self):
            self.budget_stage = "unassigned"
            created.append(self)

        def __call__(self, task, previous_state, step_number):
            return StepExecution(
                state=previous_state,
                input_tokens=1,
                output_tokens=1,
            )

    original = BudgetLabelExecutor()
    created.clear()

    def aggregator(checkpoint, states):
        return AggregationResult(
            state=states[0],
            input_tokens=1,
            output_tokens=1,
        )

    runner = FourConditionRunner(
        executor_factory=BudgetLabelExecutor,
        aggregator=aggregator,
    )
    runner.run(checkpoint=checkpoint, original_executor=original)

    assert original.budget_stage == "A"
    assert [executor.budget_stage for executor in created] == [
        "B", "C", "D1", "D2", "D3"
    ]



def test_one_shared_budget_guard_covers_initial_all_conditions_and_aggregator(tmp_path):
    from types import SimpleNamespace

    from agent.openai_executor import OpenAIC1StepExecutor
    from agent.output_schema import C1StepOutput
    from budget.guard import BudgetGuard, BudgetPolicy, ModelPricing
    from persistence.experiment_ledger import ExperimentLedger

    base_checkpoint, _ = make_checkpoint(tmp_path)
    guard = BudgetGuard(
        BudgetPolicy(
            total_budget_inr=100,
            contingency_inr=10,
            usd_to_inr=100,
            pricing={"gpt-6-luna": ModelPricing(0.10, 0.50)},
        )
    )

    class FakeInputTokenCounts:
        def count(self, **kwargs):
            return SimpleNamespace(input_tokens=1_000)

    class FakeResponses:
        def __init__(self, response):
            self.response = response
            self.input_tokens = FakeInputTokenCounts()

        def parse(self, **kwargs):
            return self.response

    class FakeClient:
        def __init__(self, response):
            self.responses = FakeResponses(response)

    def make_c1_response(response_id):
        parsed = C1StepOutput(
            status=CheckpointStatus.COMPLETE,
            completed_step="Checked the task evidence.",
            provisional_answer="Mysuru",
            supporting_evidence=["S1"],
            uncertainties=[],
            remaining_tasks=[],
            assumptions=[],
        )
        return SimpleNamespace(
            id=response_id,
            status="completed",
            output_parsed=parsed,
            usage=SimpleNamespace(input_tokens=120, output_tokens=45),
            model="gpt-6-luna",
        )

    initial_executor = OpenAIC1StepExecutor(
        model="gpt-6-luna",
        client=FakeClient(make_c1_response("resp_initial")),
        budget_guard=guard,
        budget_stage="initial_c1",
    )
    initial_state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
    initial_step = initial_executor(base_checkpoint.task, initial_state, 1)

    checkpoint = Checkpoint(
        checkpoint_id=base_checkpoint.checkpoint_id,
        task_id=base_checkpoint.task_id,
        task=base_checkpoint.task,
        execution_state=initial_step.state,
        metadata=CheckpointMetadata(
            model_id="gpt-6-luna",
            prompt_version="c1-v1",
            input_tokens=initial_step.input_tokens,
            output_tokens=initial_step.output_tokens,
            request_metrics=(
                RequestMetricsRecord(
                    preflight_latency_ms=3.0,
                    generation_latency_ms=45.0,
                    counted_input_tokens=1_000,
                    generation_input_tokens=120,
                    output_tokens=45,
                ),
            ),
            request_attempts=(
                RequestAttemptRecord(
                    phase="preflight", status="succeeded", latency_ms=3.0,
                    counted_input_tokens=1_000,
                ),
                RequestAttemptRecord(
                    phase="generation", status="succeeded", latency_ms=45.0,
                ),
            ),
        ),
    )

    factory_count = []

    def executor_factory():
        index = len(factory_count) + 1
        factory_count.append(index)
        return OpenAIC1StepExecutor(
            model="gpt-6-luna",
            client=FakeClient(make_c1_response(f"resp_branch_{index}")),
            budget_guard=guard,
        )

    aggregation_output = AggregationOutput(
        status=CheckpointStatus.COMPLETE,
        completed_step="Compared all three agents with the evidence.",
        provisional_answer="Mysuru",
        supporting_evidence=["S1"],
        uncertainties=[],
        remaining_tasks=[],
        assumptions=[],
    )
    aggregator_response = SimpleNamespace(
        status="completed",
        output_parsed=aggregation_output,
        usage=SimpleNamespace(input_tokens=300, output_tokens=60),
        model="gpt-6-luna",
    )
    aggregator = OpenAICentralAggregator(
        model="gpt-6-luna",
        client=FakeClient(aggregator_response),
        budget_guard=guard,
    )

    runner = FourConditionRunner(
        executor_factory=executor_factory,
        aggregator=aggregator,
        post_checkpoint_steps=1,
    )
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    run_id, _ = runner.run_and_persist(
        checkpoint=checkpoint,
        original_executor=initial_executor,
        ledger=ledger,
        run_id="RUN_SHARED_BUDGET",
    )

    snapshot = guard.snapshot()
    stages = [receipt.stage for receipt in guard.receipts]

    assert run_id == "RUN_SHARED_BUDGET"
    assert snapshot["completed_calls"] == 11
    assert snapshot["pending_reservations"] == 0
    assert snapshot["actual_spend_inr"] > 0
    assert stages.count("initial_c1") == 1
    assert stages.count("A") == 1
    assert stages.count("B") == 1
    assert stages.count("C") == 4
    assert stages.count("D1") == 1
    assert stages.count("D2") == 1
    assert stages.count("D3") == 1
    assert stages.count("D_aggregator") == 1
    saved = ledger.get_run(run_id)
    assert saved["initial_input_tokens"] == 120
    assert saved["config"]["initial_request_metrics"] == [
        {
            "preflight_latency_ms": 3.0,
            "generation_latency_ms": 45.0,
            "generation_http_latency_ms": None,
            "counted_input_tokens": 1_000,
            "generation_input_tokens": 120,
            "output_tokens": 45,
        }
    ]
    initial_attempts = saved["config"]["initial_request_attempts"]
    assert [item["phase"] for item in initial_attempts] == [
        "preflight", "generation"
    ]
    request_attempts = saved["config"]["request_attempts"]
    assert set(request_attempts) == {
        "A", "B", "C", "D1", "D2", "D3", "D_aggregator"
    }
    assert [item["phase"] for item in request_attempts["A"]] == [
        "preflight", "generation"
    ]
    assert len(request_attempts["C"]) == 8
    assert all(
        item["status"] == "succeeded"
        for attempts in request_attempts.values()
        for item in attempts
    )
    request_metrics = saved["config"]["request_metrics"]
    assert set(request_metrics) == {"A", "B", "C", "D1", "D2", "D3", "D_aggregator"}
    assert len(request_metrics["A"]) == 1
    assert len(request_metrics["B"]) == 1
    assert len(request_metrics["C"]) == 4
    assert all(len(request_metrics[name]) == 1 for name in ("D1", "D2", "D3"))
    assert request_metrics["D_aggregator"]["counted_input_tokens"] == 1_000
    assert saved["config"]["budget_snapshot_after"]["completed_calls"] == 11
    assert saved["config"]["budget_snapshot_after"]["pending_reservations"] == 0
    matched = saved["config"]["condition_token_budgets"]
    assert matched["C"]["completed_calls"] == 4
    assert matched["D"]["completed_calls"] == 4
    assert matched["C"]["input_token_limit"] == matched["D"]["input_token_limit"]
    assert matched["C"]["output_token_limit"] == matched["D"]["output_token_limit"]
    assert matched["C"]["input_tokens_used"] == 4 * 120
    assert matched["D"]["input_tokens_used"] == 3 * 120 + 300
    assert matched["C"]["output_tokens_used"] == 4 * 45
    assert matched["D"]["output_tokens_used"] == 3 * 45 + 60



def test_run_and_persist_rejects_different_original_and_aggregator_guards(tmp_path):
    from persistence.experiment_ledger import ExperimentLedger

    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []
    original_guard = object()
    other_guard = object()

    class GuardedExecutor(RecordingExecutor):
        def __init__(self, label, calls, guard):
            super().__init__(label, calls)
            self.budget_guard = guard

    class GuardedAggregator:
        budget_guard = other_guard

        def __call__(self, checkpoint, states):
            return AggregationResult(states[0], 0, 0)

    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    runner = FourConditionRunner(
        executor_factory=lambda: GuardedExecutor("fresh", calls, original_guard),
        aggregator=GuardedAggregator(),
    )

    with pytest.raises(ValueError, match="same BudgetGuard"):
        runner.run_and_persist(
            checkpoint=checkpoint,
            original_executor=GuardedExecutor(
                "original", calls, original_guard
            ),
            ledger=ledger,
            run_id="RUN_MISMATCHED_GUARDS",
        )

    assert calls == []
    assert ledger.get_run("RUN_MISMATCHED_GUARDS")["status"] == "failed"


def test_run_and_persist_validates_fresh_branch_guards_before_condition_a(tmp_path):
    from persistence.experiment_ledger import ExperimentLedger

    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []
    shared_guard = object()
    wrong_guard = object()

    class GuardedExecutor(RecordingExecutor):
        def __init__(self, label, guard):
            super().__init__(label, calls)
            self.budget_guard = guard

    class GuardedAggregator:
        budget_guard = shared_guard

        def __call__(self, checkpoint, states):
            return AggregationResult(states[0], 0, 0)

    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    runner = FourConditionRunner(
        executor_factory=lambda: GuardedExecutor("fresh", wrong_guard),
        aggregator=GuardedAggregator(),
    )

    with pytest.raises(ValueError, match="does not share"):
        runner.run_and_persist(
            checkpoint=checkpoint,
            original_executor=GuardedExecutor("original", shared_guard),
            ledger=ledger,
            run_id="RUN_BRANCH_GUARD_MISMATCH",
        )

    assert calls == []
    assert ledger.get_run("RUN_BRANCH_GUARD_MISMATCH")["status"] == "failed"


def test_runner_assigns_equal_condition_budgets_to_c_and_all_d_components(tmp_path):
    from budget.guard import BudgetGuard, BudgetPolicy, ModelPricing
    from persistence.experiment_ledger import ExperimentLedger

    checkpoint, _ = make_checkpoint(tmp_path)
    guard = BudgetGuard(
        BudgetPolicy(
            total_budget_inr=100,
            contingency_inr=10,
            usd_to_inr=100,
            pricing={"gpt-6-luna": ModelPricing(0.125, 0.50)},
        )
    )

    class BudgetAwareExecutor(RecordingExecutor):
        def __init__(self, label, calls):
            super().__init__(label, calls)
            self.model = "gpt-6-luna"
            self.max_input_tokens_per_call = 2_000
            self.max_output_tokens = 100
            self.budget_guard = guard
            self.condition_budget = None

    class BudgetAwareAggregator:
        model = "gpt-6-luna"
        max_input_tokens_per_call = 2_000
        max_output_tokens = 100
        budget_guard = guard
        condition_budget = None

        def __call__(self, checkpoint, states):
            return AggregationResult(states[0], 0, 0)

    calls = []
    created = []

    def factory():
        executor = BudgetAwareExecutor("fresh", calls)
        created.append(executor)
        return executor

    initial = BudgetAwareExecutor("initial", calls)
    runner = FourConditionRunner(
        executor_factory=factory,
        aggregator=BudgetAwareAggregator(),
        post_checkpoint_steps=2,
    )
    ledger = ExperimentLedger(tmp_path / "matched_budget.sqlite3")

    run_id, experiment_result = runner.run_and_persist(
        checkpoint=checkpoint,
        original_executor=initial,
        ledger=ledger,
        run_id="RUN_MATCHED_TOKEN_BUDGET",
    )

    assert run_id == "RUN_MATCHED_TOKEN_BUDGET"
    assert experiment_result.condition_c.steps == 7
    assert experiment_result.condition_d.steps == 7
    c_budget = runner._condition_budgets["C"]
    d_budget = runner._condition_budgets["D"]
    assert created[0].condition_budget is None  # B is diagnostic, not in primary match
    assert created[1].condition_budget is c_budget
    assert all(item.condition_budget is d_budget for item in created[2:])
    assert runner.aggregator.condition_budget is d_budget
    assert c_budget.input_token_limit == d_budget.input_token_limit == 14_000
    assert c_budget.output_token_limit == d_budget.output_token_limit == 700
    saved = ledger.get_run("RUN_MATCHED_TOKEN_BUDGET")
    saved_budgets = saved["config"]["condition_token_budgets"]
    assert saved_budgets["C"]["input_token_limit"] == 14_000
    assert saved_budgets["D"]["input_token_limit"] == 14_000
    assert saved_budgets["C"]["output_token_limit"] == 700
    assert saved_budgets["D"]["output_token_limit"] == 700


def test_live_budgeted_run_cannot_bypass_matched_condition_pools(tmp_path):
    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []
    shared_guard = object()

    class GuardedExecutor(RecordingExecutor):
        def __init__(self, label):
            super().__init__(label, calls)
            self.budget_guard = shared_guard

    class GuardedAggregator:
        budget_guard = shared_guard

        def __call__(self, checkpoint, states):
            return AggregationResult(states[0], 0, 0)

    runner = FourConditionRunner(
        executor_factory=lambda: GuardedExecutor("fresh"),
        aggregator=GuardedAggregator(),
    )

    with pytest.raises(ValueError, match="must use run_and_persist"):
        runner.run(
            checkpoint=checkpoint,
            original_executor=GuardedExecutor("original"),
        )

    assert calls == []


def test_api_budgeted_branch_cannot_run_without_experiment_shared_guard(tmp_path):
    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []

    class GuardedExecutor(RecordingExecutor):
        budget_guard = object()

    runner = FourConditionRunner(
        executor_factory=lambda: GuardedExecutor("fresh", calls),
        aggregator=lambda checkpoint, states: AggregationResult(states[0], 0, 0),
    )

    with pytest.raises(ValueError, match="one shared BudgetGuard"):
        runner.run(
            checkpoint=checkpoint,
            original_executor=RecordingExecutor("original", calls),
        )

    assert calls == []


def test_runner_persists_partial_condition_c_when_later_step_fails(tmp_path):
    from persistence.experiment_ledger import ExperimentLedger
    checkpoint, _ = make_checkpoint(tmp_path)
    ledger = ExperimentLedger(tmp_path / "partial-c.sqlite3")
    created = []

    class FailsOnSecondCall(RecordingExecutor):
        def __init__(self, label):
            super().__init__(label, [])
            self.count = 0
        def __call__(self, task, previous_state, step_number):
            self.count += 1
            if self.count == 2:
                raise RuntimeError("synthetic C step failure")
            return super().__call__(task, previous_state, step_number)

    def factory():
        label = f"fresh-{len(created) + 1}"
        created.append(label)
        return FailsOnSecondCall(label) if label == "fresh-2" else RecordingExecutor(label, [])

    runner = FourConditionRunner(
        executor_factory=factory,
        aggregator=lambda checkpoint, states: AggregationResult(states[0], 1, 1),
        post_checkpoint_steps=2,
    )
    with pytest.raises(RuntimeError, match="synthetic C step failure"):
        runner.run_and_persist(checkpoint=checkpoint, original_executor=RecordingExecutor("original", []),
                               ledger=ledger, run_id="RUN_PARTIAL_C")
    saved = ledger.get_run("RUN_PARTIAL_C")
    by_name = {item["condition_name"]: item for item in saved["conditions"]}
    assert saved["status"] == "failed"
    assert set(by_name) == {"A", "B", "C"}
    assert by_name["C"]["status"] == "partial"
    assert by_name["C"]["steps"] == 1
    assert by_name["C"]["provisional_answer"] == "fresh-2"
    assert saved["agents"] == []
    assert saved["usage_complete"] is False


def test_runner_persists_completed_and_partial_d_agents_when_one_fails(tmp_path):
    from persistence.experiment_ledger import ExperimentLedger
    checkpoint, _ = make_checkpoint(tmp_path)
    ledger = ExperimentLedger(tmp_path / "partial-d.sqlite3")
    created = []

    class FailsOnSecondCall(RecordingExecutor):
        def __init__(self):
            super().__init__("D2", [])
            self.count = 0
        def __call__(self, task, previous_state, step_number):
            self.count += 1
            if self.count == 2:
                raise RuntimeError("synthetic D2 failure")
            return super().__call__(task, previous_state, step_number)

    def factory():
        label = f"fresh-{len(created) + 1}"
        created.append(label)
        return FailsOnSecondCall() if label == "fresh-4" else RecordingExecutor(label, [])

    runner = FourConditionRunner(
        executor_factory=factory,
        aggregator=lambda checkpoint, states: AggregationResult(states[0], 1, 1),
        post_checkpoint_steps=2,
    )
    with pytest.raises(RuntimeError, match="synthetic D2 failure"):
        runner.run_and_persist(checkpoint=checkpoint, original_executor=RecordingExecutor("original", []),
                               ledger=ledger, run_id="RUN_PARTIAL_D")
    saved = ledger.get_run("RUN_PARTIAL_D")
    agents = {item["agent_id"]: item for item in saved["agents"]}
    assert saved["status"] == "failed"
    assert {item["condition_name"] for item in saved["conditions"]} == {"A", "B", "C"}
    assert set(agents) == {"D1", "D2", "D3"}
    assert agents["D2"]["status"] == "partial" and agents["D2"]["steps"] == 1
    assert agents["D1"]["steps"] == agents["D3"]["steps"] == 2
    assert saved["usage_complete"] is False



def test_failed_run_reports_known_usage_and_unresolved_reservations(tmp_path):
    from persistence.experiment_ledger import ExperimentLedger

    checkpoint, _ = make_checkpoint(tmp_path)
    ledger = ExperimentLedger(tmp_path / "unresolved-usage.sqlite3")
    ledger.save_failure(
        run_id="RUN_UNRESOLVED_USAGE",
        checkpoint=checkpoint,
        config={
            "condition_token_budgets_on_failure": {
                "C": {
                    "input_tokens_reserved": 3_072,
                    "output_tokens_reserved": 512,
                    "pending_calls": 1,
                },
                "D": {
                    "input_tokens_reserved": 6_144,
                    "output_tokens_reserved": 1_024,
                    "pending_calls": 2,
                },
            },
            "budget_snapshot_on_failure": {
                "pending_reservations": 1,
            },
        },
        started_at="2026-12-23T10:00:00+00:00",
        finished_at="2026-12-23T10:01:00+00:00",
        error={"exception_type": "RuntimeError", "message": "unknown request outcome"},
    )

    saved = ledger.get_run("RUN_UNRESOLVED_USAGE")
    assert saved["known_input_tokens"] == 10
    assert saved["known_output_tokens"] == 5
    assert saved["unresolved_reserved_input_tokens"] == 9_216
    assert saved["unresolved_reserved_output_tokens"] == 1_536
    assert saved["unresolved_condition_reservations"] == 3
    assert saved["unresolved_guard_reservations"] == 1
    assert saved["usage_reconciliation_status"] == "unresolved"
    assert saved["usage_complete"] is False

def test_failed_run_persists_request_attempts_from_failing_original_executor(tmp_path):
    from agent.request_metrics import RequestAttempt
    from persistence.experiment_ledger import ExperimentLedger

    checkpoint, _ = make_checkpoint(tmp_path)
    ledger = ExperimentLedger(tmp_path / "failed-attempts.sqlite3")

    class AttemptRecordingFailureExecutor(RecordingExecutor):
        def __init__(self):
            super().__init__("original", [])
            self.request_attempts = []

        def __call__(self, task, previous_state, step_number):
            self.request_attempts.append(
                RequestAttempt(
                    phase="generation",
                    status="failed",
                    latency_ms=12.5,
                    error_type="TimeoutError",
                )
            )
            raise TimeoutError("synthetic A generation timeout")

    original = AttemptRecordingFailureExecutor()
    runner = FourConditionRunner(
        executor_factory=lambda: RecordingExecutor("fresh", []),
        aggregator=lambda checkpoint, states: AggregationResult(states[0], 0, 0),
    )

    with pytest.raises(TimeoutError, match="synthetic A generation timeout"):
        runner.run_and_persist(
            checkpoint=checkpoint,
            original_executor=original,
            ledger=ledger,
            run_id="RUN_FAILED_REQUEST_ATTEMPT",
        )

    saved = ledger.get_run("RUN_FAILED_REQUEST_ATTEMPT")
    attempts = saved["config"]["request_attempts_on_failure"]["A"]
    assert len(attempts) == 1
    assert attempts[0]["phase"] == "generation"
    assert attempts[0]["status"] == "failed"
    assert attempts[0]["error_type"] == "TimeoutError"
    assert attempts[0]["latency_ms"] == 12.5
    assert saved["status"] == "failed"



def test_local_qwen_approval_gate_covers_fresh_branches_and_aggregator(tmp_path):
    from persistence.experiment_ledger import ExperimentLedger

    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []

    class LocalQwenExecutor(RecordingExecutor):
        supports_condition_token_budget = True
        model = "qwen3.5:9b"
        model_digest = "a" * 64
        max_input_tokens_per_call = 3072
        max_output_tokens = 512
        max_request_bytes_per_call = 16384
        max_preflight_request_bytes_per_call = 15000

    class LocalQwenAggregator:
        supports_condition_token_budget = True
        model = "qwen3.5:9b"
        model_digest = "a" * 64
        max_input_tokens_per_call = 3072
        max_output_tokens = 512
        max_request_bytes_per_call = 16384
        max_preflight_request_bytes_per_call = 15000

        def __call__(self, checkpoint, states):
            raise AssertionError("Approval gate must run before inference.")

    ledger = ExperimentLedger(tmp_path / "approval-gate.sqlite3")
    runner = FourConditionRunner(
        executor_factory=lambda: LocalQwenExecutor("fresh-qwen", calls),
        aggregator=LocalQwenAggregator(),
    )

    # The original executor is deliberately non-Qwen. Fresh local-Qwen
    # participants must still trigger the authorization gate.
    with pytest.raises(PermissionError, match="all seven"):
        runner.run_and_persist(
            checkpoint=checkpoint,
            original_executor=RecordingExecutor("original-mock", calls),
            ledger=ledger,
            run_id="RUN_MIXED_QWEN_APPROVAL",
            config={"status": "proposed_not_approved", "approval": {}},
        )

    assert calls == []
    saved = ledger.get_run("RUN_MIXED_QWEN_APPROVAL")
    assert saved["status"] == "failed"
    assert saved["error"]["exception_type"] == "PermissionError"

    stale_v11_approval = {
        "status": "approved",
        "approval": {name: True for name in (
            "protocol_approved",
            "sampling_seed_approved",
            "manifest_creation_approved",
            "runtime_model_approved",
            "resource_limits_approved",
            "cost_accounting_approved",
            "live_inference_approved",
        )},
        "pilot": {"protocol_version": "1.2"},
        "approval_protocol_version": "1.1",
    }
    with pytest.raises(PermissionError, match="configured protocol version"):
        runner.run_and_persist(
            checkpoint=checkpoint,
            original_executor=RecordingExecutor("original-mock", calls),
            ledger=ledger,
            run_id="RUN_STALE_V11_APPROVAL",
            config=stale_v11_approval,
        )
    assert calls == []

    consumed_protocol_12 = {
        "status": "approved",
        "approval": {name: True for name in (
            "protocol_approved", "sampling_seed_approved",
            "manifest_creation_approved", "runtime_model_approved",
            "resource_limits_approved", "cost_accounting_approved",
            "live_inference_approved",
        )},
        "pilot": {"protocol_version": "1.2"},
        "approval_protocol_version": "1.2",
    }
    with pytest.raises(PermissionError, match="authorization was consumed"):
        runner.run_and_persist(
            checkpoint=checkpoint,
            original_executor=RecordingExecutor("original-mock", calls),
            ledger=ledger,
            run_id="RUN_CONSUMED_PROTOCOL_12",
            config=consumed_protocol_12,
        )
    assert calls == []


def test_direct_run_cannot_bypass_local_qwen_approval_gate(tmp_path):
    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []

    class LocalQwenExecutor(RecordingExecutor):
        supports_condition_token_budget = True
        model = "qwen3.5:9b"
        model_digest = "a" * 64
        max_input_tokens_per_call = 3072
        max_output_tokens = 512
        max_request_bytes_per_call = 16384
        max_preflight_request_bytes_per_call = 15000

    class LocalQwenAggregator:
        supports_condition_token_budget = True
        model = "qwen3.5:9b"
        model_digest = "a" * 64
        max_input_tokens_per_call = 3072
        max_output_tokens = 512
        max_request_bytes_per_call = 16384
        max_preflight_request_bytes_per_call = 15000

        def __call__(self, checkpoint, states):
            raise AssertionError("Approval gate must run before inference.")

    runner = FourConditionRunner(
        executor_factory=lambda: LocalQwenExecutor("fresh-qwen", calls),
        aggregator=LocalQwenAggregator(),
    )

    with pytest.raises(PermissionError, match="all seven"):
        runner.run(
            checkpoint=checkpoint,
            original_executor=RecordingExecutor("original-mock", calls),
        )

    assert calls == []

    # Even an all-true approval object cannot authorize direct execution
    # unless it is explicitly bound to the frozen Protocol 1.2.
    unbound_approval = {
        "status": "approved",
        "approval": {
            name: True for name in (
                "protocol_approved",
                "sampling_seed_approved",
                "manifest_creation_approved",
                "runtime_model_approved",
                "resource_limits_approved",
                "cost_accounting_approved",
                "live_inference_approved",
            )
        },
    }
    with pytest.raises(PermissionError, match="explicitly bound to Protocol 1.2"):
        runner.run(
            checkpoint=checkpoint,
            original_executor=RecordingExecutor("original-mock", calls),
            pilot_config=unbound_approval,
        )

    assert calls == []

def test_runner_persists_request_diagnostics_on_success(tmp_path):
    from dataclasses import dataclass
    from persistence.experiment_ledger import ExperimentLedger

    @dataclass(frozen=True)
    class Diagnostic:
        message_count: int
        messages_sha256: str

    checkpoint, _ = make_checkpoint(tmp_path)
    calls = []
    original = RecordingExecutor("original", calls)
    original.request_diagnostics = [Diagnostic(1, "old-run")]
    aggregator = lambda checkpoint, states: AggregationResult(
        state=ExecutionState(
            status=CheckpointStatus.COMPLETE,
            provisional_answer="Mysuru",
            supporting_evidence=("S1",),
        ),
        input_tokens=13,
        output_tokens=5,
    )
    aggregator.request_diagnostics = [Diagnostic(1, "stale-aggregator")]

    runner = FourConditionRunner(
        executor_factory=lambda: RecordingExecutor("fresh", calls),
        aggregator=aggregator,
        post_checkpoint_steps=1,
    )
    ledger = ExperimentLedger(tmp_path / "diagnostics-success.sqlite3")

    run_id, _ = runner.run_and_persist(
        checkpoint=checkpoint,
        original_executor=original,
        ledger=ledger,
        run_id="RUN_DIAGNOSTICS_SUCCESS",
    )

    saved = ledger.get_run(run_id)
    diagnostics = saved["config"]["request_diagnostics"]
    assert diagnostics["A"] == []
    assert diagnostics["D_aggregator"] == []
    assert diagnostics["B"] == []
    assert diagnostics["C"] == []
    assert diagnostics["D1"] == []
    assert diagnostics["D2"] == []
    assert diagnostics["D3"] == []
    assert original.request_diagnostics == [Diagnostic(1, "old-run")]
    assert aggregator.request_diagnostics == []


def test_runner_persists_request_diagnostics_on_failure(tmp_path):
    from dataclasses import dataclass
    from persistence.experiment_ledger import ExperimentLedger

    @dataclass(frozen=True)
    class Diagnostic:
        message_count: int
        messages_sha256: str

    checkpoint, _ = make_checkpoint(tmp_path)
    original = RecordingExecutor("original", [])
    original.request_diagnostics = [Diagnostic(1, "old-run")]

    def failing_aggregator(checkpoint, states):
        raise RuntimeError("diagnostic persistence failure fixture")

    runner = FourConditionRunner(
        executor_factory=lambda: RecordingExecutor("fresh", []),
        aggregator=failing_aggregator,
        post_checkpoint_steps=1,
    )
    ledger = ExperimentLedger(tmp_path / "diagnostics-failure.sqlite3")

    with pytest.raises(RuntimeError, match="diagnostic persistence failure fixture"):
        runner.run_and_persist(
            checkpoint=checkpoint,
            original_executor=original,
            ledger=ledger,
            run_id="RUN_DIAGNOSTICS_FAILURE",
        )

    saved = ledger.get_run("RUN_DIAGNOSTICS_FAILURE")
    diagnostics = saved["config"]["request_diagnostics_on_failure"]
    assert diagnostics["A"] == []
    assert diagnostics["D_aggregator"] == []
    assert original.request_diagnostics == [Diagnostic(1, "old-run")]


def test_runner_diagnostic_collector_applies_original_offset_and_stage_labels():
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class Diagnostic:
        message_count: int
        messages_sha256: str

    original = RecordingExecutor("original", [])
    original.request_diagnostics = [
        Diagnostic(1, "previous-run"),
        Diagnostic(2, "current-run"),
    ]
    branch = RecordingExecutor("branch", [])
    branch.request_diagnostics = [Diagnostic(3, "branch-run")]
    aggregator = lambda checkpoint, states: None
    aggregator.request_diagnostics = [Diagnostic(4, "aggregator-run")]

    runner = FourConditionRunner(
        executor_factory=lambda: branch,
        aggregator=aggregator,
    )
    runner._original_diagnostic_offset = 1
    runner._created_executors = [("B", branch)]

    collected = runner._collect_request_diagnostics(original)

    assert collected["A"][0]["messages_sha256"] == "current-run"
    assert collected["B"][0]["messages_sha256"] == "branch-run"
    assert collected["D_aggregator"][0]["messages_sha256"] == "aggregator-run"



def test_protocol_13_failed_usage_requires_explicit_versioned_limits():
    from persistence.experiment_ledger import _summarize_failed_request_usage

    attempt = {
        "phase": "generation", "status": "succeeded",
        "counted_input_tokens": 3229, "counted_output_tokens": 190,
    }
    missing = _summarize_failed_request_usage({
        "pilot": {"protocol_version": "1.3"},
        "max_output_tokens_per_call": 512,
        "initial_request_attempts": [attempt],
    })
    assert missing["limit_accounting_status"] == "unverifiable"
    assert missing["per_call_limits"] is None
    assert missing["limits_unverifiable_generation_attempts"] == 1
    assert missing["attempts"][0]["compliance"] == "limits_unverifiable"

    explicit = _summarize_failed_request_usage({
        "pilot": {"protocol_version": "1.3"},
        "max_input_tokens_per_call": 3456,
        "max_output_tokens_per_call": 512,
        "initial_request_attempts": [attempt],
    })
    assert explicit["limit_accounting_status"] == "known"
    assert explicit["per_call_limits"] == {"input_tokens": 3456, "output_tokens": 512}
    assert explicit["per_call_compliant_generation_attempts"] == 1


def test_protocol_12_failure_accounting_retains_historical_fallbacks():
    from persistence.experiment_ledger import _summarize_failed_request_usage

    result = _summarize_failed_request_usage({
        "pilot": {"protocol_version": "1.2"},
        "initial_request_attempts": [{
            "phase": "generation", "status": "succeeded",
            "counted_input_tokens": 3229, "counted_output_tokens": 190,
        }],
    })
    assert result["limit_accounting_status"] == "known"
    assert result["per_call_limits"] == {"input_tokens": 3072, "output_tokens": 512}
    assert result["over_limit_generation_attempts"] == 1
