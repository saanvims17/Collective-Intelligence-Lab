from types import ModuleType, SimpleNamespace
import sys

from pydantic import BaseModel

import race_recovery.tau_bench_runner as runner
from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget


class TaskStub(BaseModel):
    id: str
    evaluation_criteria: dict | None = None


class JournalStub:
    def __init__(self):
        self.records = []

    def append(self, event_type, payload):
        self.records.append((event_type, payload))


class FakeEnvironment:
    def get_db_hash(self):
        return "agent-db"

    def get_user_db_hash(self):
        return "user-db"


def install_fake_native_orchestrator(monkeypatch):
    lifecycle = []

    class NativeOrchestratorStub:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)
            self.race_reconciliation_results = []
            self.step_count = 4

        def run(self):
            lifecycle.append("initialize")
            lifecycle.append("step")
            lifecycle.append("termination_check")
            lifecycle.append("finalize")
            return SimpleNamespace(
                task_id=self.task.id,
                id="sim-1",
                termination_reason="user_stop",
                messages=[],
            )

    tau2 = ModuleType("tau2")
    orchestrator_pkg = ModuleType("tau2.orchestrator")
    orchestrator_mod = ModuleType("tau2.orchestrator.orchestrator")
    orchestrator_mod.Orchestrator = NativeOrchestratorStub
    monkeypatch.setitem(sys.modules, "tau2", tau2)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator", orchestrator_pkg)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator.orchestrator", orchestrator_mod)
    return lifecycle


def test_runner_invokes_native_run_and_evaluates_only_after_completion(monkeypatch):
    lifecycle = install_fake_native_orchestrator(monkeypatch)
    evaluator_task = TaskStub(
        id="task-1",
        evaluation_criteria={"reward_basis": ["DB"]},
    )
    agent_task = TaskStub(
        id="task-1",
        evaluation_criteria={"reward_basis": ["DB"], "secret": "gold-label"},
    )
    journal = JournalStub()
    observed = {}

    def fake_evaluate(**kwargs):
        observed["simulation"] = kwargs["simulation"]
        observed["evaluator_task"] = kwargs["evaluator_task"]
        observed["agent_task_criteria"] = agent_task.evaluation_criteria
        return SimpleNamespace(reward=1.0)

    monkeypatch.setattr(runner, "evaluate_tau2_simulation_deterministic", fake_evaluate)

    result = runner.run_tau2_simulation(
        domain="airline",
        agent=object(),
        user=object(),
        environment=FakeEnvironment(),
        agent_task=agent_task,
        evaluator_task=evaluator_task,
        journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=2),
    )

    assert lifecycle == ["initialize", "step", "termination_check", "finalize"]
    assert result.simulation_run.task_id == "task-1"
    assert observed["evaluator_task"] is evaluator_task
    assert observed["simulation"] is result.simulation_run
    assert observed["agent_task_criteria"]["secret"] == "gold-label"
    assert result.orchestrator.task.evaluation_criteria is None
    assert result.reward_info.reward == 1.0
    assert journal.records[0][0] == "tau_bench_simulation_lifecycle_started"
    assert journal.records[0][1]["evaluation_criteria_visible_to_agents"] is False
    assert journal.records[1][0] == "tau_bench_simulation_lifecycle_completed"


def test_runner_rejects_same_task_object_for_agent_and_evaluator():
    task = TaskStub(id="task-1", evaluation_criteria={"reward_basis": ["DB"]})
    try:
        runner.run_tau2_simulation(
            domain="airline",
            agent=object(),
            user=object(),
            environment=FakeEnvironment(),
            agent_task=task,
            evaluator_task=task,
            journal=JournalStub(),
            tool_budget=BenchmarkToolBudget(max_calls=1),
        )
    except ValueError as exc:
        assert "must be distinct" in str(exc)
    else:
        raise AssertionError("Expected task-object separation to be enforced.")


def test_runner_rejects_mismatched_task_ids():
    agent_task = TaskStub(id="task-1")
    evaluator_task = TaskStub(
        id="task-2",
        evaluation_criteria={"reward_basis": ["DB"]},
    )
    try:
        runner.run_tau2_simulation(
            domain="airline",
            agent=object(),
            user=object(),
            environment=FakeEnvironment(),
            agent_task=agent_task,
            evaluator_task=evaluator_task,
            journal=JournalStub(),
            tool_budget=BenchmarkToolBudget(max_calls=1),
        )
    except ValueError as exc:
        assert "IDs must match" in str(exc)
    else:
        raise AssertionError("Expected mismatched task IDs to be rejected.")


def test_runner_emits_native_evaluator_and_measured_resource_outcome(tmp_path, monkeypatch):
    lifecycle = install_fake_native_orchestrator(monkeypatch)
    evaluator_task = TaskStub(id="task-1", evaluation_criteria={"reward_basis": ["DB"]})
    agent_task = TaskStub(id="task-1", evaluation_criteria={"reward_basis": ["DB"]})

    class ModelBudget:
        dispatched_calls = 3

    shared_budget = ModelBudget()
    agent = SimpleNamespace(_race_budget=shared_budget)
    user = SimpleNamespace(_race_budget=shared_budget)
    journal = JournalStub()
    monkeypatch.setattr(
        runner, "evaluate_tau2_simulation_deterministic",
        lambda **kwargs: SimpleNamespace(reward=1.0),
    )
    import json

    outcome_path = tmp_path / "trials" / "trial-1" / "outcome.json"
    result = runner.run_tau2_simulation(
        domain="airline", agent=agent, user=user,
        environment=FakeEnvironment(), agent_task=agent_task,
        evaluator_task=evaluator_task, journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=5),
        model_budget=shared_budget, outcome_path=str(outcome_path),
        trial_id="trial-1",
    )

    record = json.loads(outcome_path.read_text(encoding="utf-8"))
    assert record["benchmark_reward"] == 1.0
    assert record["task_success"] is True
    assert record["resource_usage"] == {"model_calls": 3, "tool_calls": 0, "steps": 4}
    assert result.reward_info.reward == 1.0


def test_runner_rejects_distinct_agent_and_user_model_budgets():
    agent = SimpleNamespace(_race_budget=object())
    user = SimpleNamespace(_race_budget=object())
    task = TaskStub(id="task-1", evaluation_criteria={"reward_basis": ["DB"]})
    try:
        runner.run_tau2_simulation(
            domain="airline", agent=agent, user=user,
            environment=FakeEnvironment(), agent_task=task,
            evaluator_task=task.model_copy(), journal=JournalStub(),
            tool_budget=BenchmarkToolBudget(max_calls=5),
        )
    except ValueError as exc:
        assert "same model ResourceBudget" in str(exc)
    else:
        raise AssertionError("Expected mismatched participant budgets to be rejected.")


def test_runner_accepts_condition_specific_native_orchestrator_factory(monkeypatch):
    lifecycle = []
    evaluator_task = TaskStub(id="task-c3", evaluation_criteria={"reward_basis": ["DB"]})
    agent_task = TaskStub(id="task-c3", evaluation_criteria={"reward_basis": ["DB"]})

    class ModelBudget:
        max_calls = 8
        dispatched_calls = 2

    shared_budget = ModelBudget()
    agent = SimpleNamespace(_race_budget=shared_budget)
    user = SimpleNamespace(_race_budget=shared_budget)
    journal = JournalStub()
    captured = {}

    class ConditionOrchestrator:
        def __init__(self, **kwargs):
            captured.update(kwargs)
            self.race_reconciliation_results = []
            self.step_count = 3

        def run(self):
            lifecycle.append("native_run")
            return SimpleNamespace(
                task_id="task-c3", id="sim-c3",
                termination_reason="user_stop", messages=[],
            )

    monkeypatch.setattr(
        runner, "evaluate_tau2_simulation_deterministic",
        lambda **kwargs: SimpleNamespace(reward=1.0),
    )
    result = runner.run_tau2_simulation(
        domain="airline", agent=agent, user=user,
        environment=FakeEnvironment(), agent_task=agent_task,
        evaluator_task=evaluator_task, journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=8),
        model_budget=shared_budget,
        orchestrator_factory=ConditionOrchestrator,
    )

    assert lifecycle == ["native_run"]
    assert captured["model_budget"] is shared_budget
    assert captured["journal"] is journal
    assert captured["tool_budget"].max_calls == 8
    assert result.reward_info.reward == 1.0


def test_c3_runner_requires_baseline_trace_and_uses_independent_native_factory(
    tmp_path, monkeypatch
):
    from enum import Enum
    from race_recovery.baseline_trace import BaselineTrace

    class TerminationReason(Enum):
        USER_STOP = "user_stop"
        AGENT_ERROR = "agent_error"

    class NativeOrchestratorStub:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)
            self.race_reconciliation_results = []
            self.step_count = 2
            self.done = False

        def run(self):
            return SimpleNamespace(
                task_id=self.task.id,
                id="sim-c3",
                termination_reason=TerminationReason.USER_STOP,
                messages=[],
            )

    tau2 = ModuleType("tau2")
    tau2.__path__ = []
    orchestrator_pkg = ModuleType("tau2.orchestrator")
    orchestrator_pkg.__path__ = []
    orchestrator_mod = ModuleType("tau2.orchestrator.orchestrator")
    orchestrator_mod.Orchestrator = NativeOrchestratorStub
    data_model = ModuleType("tau2.data_model")
    data_model.__path__ = []
    simulation_mod = ModuleType("tau2.data_model.simulation")
    simulation_mod.TerminationReason = TerminationReason
    monkeypatch.setitem(sys.modules, "tau2", tau2)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator", orchestrator_pkg)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator.orchestrator", orchestrator_mod)
    monkeypatch.setitem(sys.modules, "tau2.data_model", data_model)
    monkeypatch.setitem(sys.modules, "tau2.data_model.simulation", simulation_mod)
    monkeypatch.setattr(
        runner, "evaluate_tau2_simulation_deterministic",
        lambda **kwargs: SimpleNamespace(reward=1.0),
    )

    task = TaskStub(id="task-c3", evaluation_criteria={"reward_basis": ["DB"]})
    trace_path = tmp_path / "native-c3.jsonl"
    class ModelBudget:
        max_calls = 8
        dispatched_calls = 0
        max_total_input_tokens = 1000
        actual_input_tokens = 0
        max_total_output_tokens = 1000
        actual_output_tokens = 0

    shared_budget = ModelBudget()
    agent = SimpleNamespace(_race_budget=shared_budget)
    user = SimpleNamespace(_race_budget=shared_budget)
    with BaselineTrace(trace_path, trace_id="trace-c3", task_id="task-c3") as trace:
        result = runner.run_tau2_c3_simulation(
            domain="airline", agent=agent, user=user,
            environment=FakeEnvironment(), agent_task=task.model_copy(),
            evaluator_task=task, journal=trace,
            tool_budget=BenchmarkToolBudget(max_calls=4),
        )

    assert result.simulation_run.id == "sim-c3"
    assert result.reward_info.reward == 1.0
    assert result.orchestrator.c3_trace is not None
    assert result.orchestrator.race_reconciliation_results == []
    assert any(
        '"tau_bench_simulation_lifecycle_completed"' in line
        for line in trace_path.read_text(encoding="utf-8").splitlines()
    )


def test_c3_runner_rejects_race_journal_sink():
    task = TaskStub(id="task-c3", evaluation_criteria={"reward_basis": ["DB"]})
    try:
        runner.run_tau2_c3_simulation(
            domain="airline", agent=object(), user=object(),
            environment=FakeEnvironment(), agent_task=task.model_copy(),
            evaluator_task=task, journal=JournalStub(),
            tool_budget=BenchmarkToolBudget(max_calls=4),
        )
    except TypeError as exc:
        assert "BaselineTrace" in str(exc)
    else:
        raise AssertionError("C3 must reject the RACE journal sink.")
