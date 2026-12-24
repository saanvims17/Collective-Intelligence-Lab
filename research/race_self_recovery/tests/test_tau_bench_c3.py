from enum import Enum
from types import ModuleType, SimpleNamespace
import sys

import pytest

from race_recovery.baseline_trace import BaselineTrace
from race_recovery.tau_bench_c3 import build_independent_tau2_orchestrator_class
from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget


def install_fake_tau(monkeypatch):
    class FakeOrchestrator:
        def __init__(self, *args, **kwargs):
            self.__dict__.update(kwargs)
            self.num_errors = 0
            self.done = False
            self.simulation_id = "sim-c3"

    class TerminationReason(Enum):
        AGENT_ERROR = "agent_error"

    tau2 = ModuleType("tau2")
    tau2.__path__ = []
    orchestrator_pkg = ModuleType("tau2.orchestrator")
    orchestrator_pkg.__path__ = []
    orchestrator_mod = ModuleType("tau2.orchestrator.orchestrator")
    orchestrator_mod.Orchestrator = FakeOrchestrator
    data_model = ModuleType("tau2.data_model")
    data_model.__path__ = []
    message_mod = ModuleType("tau2.data_model.message")
    message_mod.ToolMessage = lambda **kwargs: SimpleNamespace(**kwargs)
    simulation_mod = ModuleType("tau2.data_model.simulation")
    simulation_mod.TerminationReason = TerminationReason
    monkeypatch.setitem(sys.modules, "tau2", tau2)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator", orchestrator_pkg)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator.orchestrator", orchestrator_mod)
    monkeypatch.setitem(sys.modules, "tau2.data_model", data_model)
    monkeypatch.setitem(sys.modules, "tau2.data_model.message", message_mod)
    monkeypatch.setitem(sys.modules, "tau2.data_model.simulation", simulation_mod)


class CancelEnvironment:
    def __init__(self, *, mutation_succeeds):
        self.mutation_succeeds = mutation_succeeds
        self.calls = []
        self.read_calls = 0
        self.revision = 0
        self.reservation = {
            "reservation_id": "R-123",
            "status": "booked",
            "payment_history": [{"payment_id": "P-1", "amount": 125}],
        }
        self.tools = SimpleNamespace(
            tool_type=lambda name: "read" if name == "get_reservation_details" else "write",
            tool_mutates_state=lambda name: name != "get_reservation_details",
        )

    def _is_mutating_tool(self, name):
        return self.tools.tool_mutates_state(name)

    def get_db_hash(self):
        return f"db-{self.revision}"

    def get_user_db_hash(self):
        return None

    def use_tool(self, name, **kwargs):
        assert name == "get_reservation_details"
        assert kwargs == {"reservation_id": "R-123"}
        self.read_calls += 1
        return self.reservation

    def get_response(self, call):
        self.calls.append(call)
        if self.mutation_succeeds:
            self.reservation = {
                "reservation_id": "R-123",
                "status": "cancelled",
                "payment_history": [
                    {"payment_id": "P-1", "amount": 125},
                    {"payment_id": "P-1", "amount": -125},
                ],
            }
            self.revision += 1
        return SimpleNamespace(
            id=call.id,
            error=True,
            execution_status="error",
            content="ambiguous response",
        )


@pytest.mark.parametrize(
    "mutation_succeeds, expected_status, should_stop",
    [
        (True, "verified", False),
        (False, "not_verified", True),
    ],
)
def test_c3_native_adapter_verifies_once_and_applies_independent_stop_decision(
    tmp_path, monkeypatch, mutation_succeeds, expected_status, should_stop
):
    install_fake_tau(monkeypatch)
    trace_path = tmp_path / "c3.jsonl"
    environment = CancelEnvironment(mutation_succeeds=mutation_succeeds)
    tool_budget = BenchmarkToolBudget(max_calls=3)
    call = SimpleNamespace(
        id="cancel-1",
        name="cancel_reservation",
        requestor="assistant",
        arguments={"reservation_id": "R-123"},
    )

    with BaselineTrace(trace_path, trace_id="trace-c3", task_id="task-c3") as trace:
        orchestrator_type = build_independent_tau2_orchestrator_class()
        orchestrator = orchestrator_type(
            domain="airline",
            agent=SimpleNamespace(_race_budget=None),
            user=object(),
            environment=environment,
            task=SimpleNamespace(id="task-c3"),
            journal=trace,
            tool_budget=tool_budget,
        )
        results = orchestrator._execute_tool_calls([call])
        records = [__import__("json").loads(line) for line in trace_path.read_text().splitlines()]

    assert len(results) == 1
    assert environment.calls == [call]  # never replay the cancellation mutation
    assert environment.read_calls == 2  # one baseline plus one post-outcome observation
    assert orchestrator.race_reconciliation_results[0]["verification_status"] == expected_status
    assert orchestrator.done is should_stop
    assert tool_budget.dispatched_calls == 3
    assert any(item["event_type"] == "c3_independent_verification_decision" for item in records)
    assert any(item["event_type"] == "c3_dispatch_verification_completed" for item in records)
    assert "ExecutionJournal" not in repr(records)


def test_c3_blocks_cancel_dispatch_if_pre_mutation_read_is_not_confirmed_read_only(
    tmp_path, monkeypatch
):
    install_fake_tau(monkeypatch)
    environment = CancelEnvironment(mutation_succeeds=True)
    environment.tools.tool_type = lambda name: "write"
    trace_path = tmp_path / "c3-blocked.jsonl"
    call = SimpleNamespace(
        id="cancel-blocked",
        name="cancel_reservation",
        requestor="assistant",
        arguments={"reservation_id": "R-123"},
    )
    with BaselineTrace(trace_path, trace_id="trace-blocked", task_id="task-c3") as trace:
        orchestrator = build_independent_tau2_orchestrator_class()(
            domain="airline",
            agent=object(),
            user=object(),
            environment=environment,
            task=SimpleNamespace(id="task-c3"),
            journal=trace,
            tool_budget=BenchmarkToolBudget(max_calls=3),
        )
        with pytest.raises(RuntimeError, match="valid pre-mutation baseline"):
            orchestrator._execute_tool_calls([call])

    assert environment.calls == []
    assert environment.read_calls == 0


@pytest.mark.parametrize(
    "mutation_succeeds, expected_status, should_stop",
    [
        (True, "verified", False),
        (False, "not_verified", True),
    ],
)
def test_c3_exception_after_dispatch_becomes_tool_error_and_respects_verification(
    tmp_path, monkeypatch, mutation_succeeds, expected_status, should_stop
):
    install_fake_tau(monkeypatch)

    class RaisingEnvironment(CancelEnvironment):
        def get_response(self, call):
            super().get_response(call)
            raise RuntimeError("transport failed after dispatch")

    environment = RaisingEnvironment(mutation_succeeds=mutation_succeeds)
    trace_path = tmp_path / "c3-exception.jsonl"
    call = SimpleNamespace(
        id="cancel-exception",
        name="cancel_reservation",
        requestor="assistant",
        arguments={"reservation_id": "R-123"},
    )
    with BaselineTrace(trace_path, trace_id="trace-exception", task_id="task-c3") as trace:
        orchestrator = build_independent_tau2_orchestrator_class()(
            domain="airline",
            agent=SimpleNamespace(_race_budget=None),
            user=object(),
            environment=environment,
            task=SimpleNamespace(id="task-c3"),
            journal=trace,
            tool_budget=BenchmarkToolBudget(max_calls=3),
        )
        results = orchestrator._execute_tool_calls([call])

    assert len(results) == 1
    assert results[0].error is True
    assert "transport failed after dispatch" in results[0].content
    assert environment.calls == [call]
    assert orchestrator.done is should_stop
    assert orchestrator.race_reconciliation_results[0]["verification_status"] == expected_status
