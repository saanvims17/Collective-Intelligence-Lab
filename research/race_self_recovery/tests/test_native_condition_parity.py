from enum import Enum
from types import ModuleType, SimpleNamespace
import sys

import pytest

from race_recovery.baseline_trace import BaselineTrace
from race_recovery.journal import ExecutionJournal
from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class
from race_recovery.tau_bench_c3 import build_independent_tau2_orchestrator_class
from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget


def _install_tau2_test_doubles(monkeypatch):
    class FakeOrchestrator:
        def __init__(self, *args, **kwargs):
            self.__dict__.update(kwargs)
            self.done = False
            self.num_errors = 0
            self.step_count = 1
            self.simulation_id = kwargs.get("simulation_id", "paired-native-test")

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

    for name, module in (
        ("tau2", tau2),
        ("tau2.orchestrator", orchestrator_pkg),
        ("tau2.orchestrator.orchestrator", orchestrator_mod),
        ("tau2.data_model", data_model),
        ("tau2.data_model.message", message_mod),
        ("tau2.data_model.simulation", simulation_mod),
    ):
        monkeypatch.setitem(sys.modules, name, module)


class EquivalentAirlineEnvironment:
    """Deterministic native-environment double shared by both condition paths."""

    def __init__(self, *, mutation_succeeds, raises_after_dispatch):
        self.mutation_succeeds = mutation_succeeds
        self.raises_after_dispatch = raises_after_dispatch
        self.calls = []
        self.read_calls = 0
        self.revision = 0
        self.reservation = {
            "reservation_id": "R-PAIR",
            "status": "booked",
            "payment_history": [{"payment_id": "PAY-1", "amount": 125}],
        }
        self.tools = SimpleNamespace(
            tool_type=lambda name: "read" if name == "get_reservation_details" else "write",
            tool_mutates_state=lambda name: name != "get_reservation_details",
        )

    def _is_mutating_tool(self, name):
        return self.tools.tool_mutates_state(name)

    def get_db_hash(self):
        return f"agent-db-{self.revision}"

    def get_user_db_hash(self):
        return None

    def use_tool(self, name, **kwargs):
        assert name == "get_reservation_details"
        assert kwargs == {"reservation_id": "R-PAIR"}
        self.read_calls += 1
        return {
            "reservation_id": self.reservation["reservation_id"],
            "status": self.reservation["status"],
            "payment_history": [dict(row) for row in self.reservation["payment_history"]],
        }

    def get_response(self, call):
        self.calls.append(call)
        if self.mutation_succeeds:
            self.reservation = {
                "reservation_id": "R-PAIR",
                "status": "cancelled",
                "payment_history": [
                    {"payment_id": "PAY-1", "amount": 125},
                    {"payment_id": "PAY-1", "amount": -125},
                ],
            }
            self.revision += 1
        if self.raises_after_dispatch:
            raise RuntimeError("transport lost after mutation dispatch")
        return SimpleNamespace(
            id=call.id,
            role="tool",
            requestor="assistant",
            content="ambiguous cancellation response",
            error=True,
            execution_status="error",
        )


@pytest.mark.parametrize(
    "mutation_succeeds, raises_after_dispatch, expected_status, expected_actions",
    [
        (True, False, "verified", ["continue"]),
        (True, True, "verified", ["continue"]),
        (False, False, "not_verified", ["stop"]),
        (False, True, "not_verified", ["stop"]),
    ],
)
def test_native_c3_c4_paths_have_equivalent_dispatch_observation_and_decision_semantics(
    tmp_path,
    monkeypatch,
    mutation_succeeds,
    raises_after_dispatch,
    expected_status,
    expected_actions,
):
    _install_tau2_test_doubles(monkeypatch)
    call_c3 = SimpleNamespace(
        id="same-cancel-call",
        name="cancel_reservation",
        requestor="assistant",
        arguments={"reservation_id": "R-PAIR"},
    )
    call_c4 = SimpleNamespace(
        id="same-cancel-call",
        name="cancel_reservation",
        requestor="assistant",
        arguments={"reservation_id": "R-PAIR"},
    )
    env_c3 = EquivalentAirlineEnvironment(
        mutation_succeeds=mutation_succeeds,
        raises_after_dispatch=raises_after_dispatch,
    )
    env_c4 = EquivalentAirlineEnvironment(
        mutation_succeeds=mutation_succeeds,
        raises_after_dispatch=raises_after_dispatch,
    )
    budget_c3 = BenchmarkToolBudget(max_calls=3)
    budget_c4 = BenchmarkToolBudget(max_calls=3)

    c3_trace_path = tmp_path / "c3-baseline.jsonl"
    c4_journal_path = tmp_path / "c4-journal.jsonl"
    with BaselineTrace(
        c3_trace_path, trace_id="paired-c3", task_id="task-paired"
    ) as c3_trace, ExecutionJournal(
        c4_journal_path, run_id="paired-c4", task_id="task-paired", replicate=1
    ) as c4_journal:
        c3 = build_independent_tau2_orchestrator_class()(
            domain="airline",
            agent=SimpleNamespace(_race_budget=None),
            user=object(),
            environment=env_c3,
            task=SimpleNamespace(id="task-paired"),
            simulation_id="paired-run",
            journal=c3_trace,
            tool_budget=budget_c3,
        )
        c4 = build_journaled_tau2_orchestrator_class()(
            domain="airline",
            agent=SimpleNamespace(_race_budget=None),
            user=object(),
            environment=env_c4,
            task=SimpleNamespace(id="task-paired"),
            simulation_id="paired-run",
            journal=c4_journal,
            tool_budget=budget_c4,
        )
        result_c3 = c3._execute_tool_calls([call_c3])
        result_c4 = c4._execute_tool_calls([call_c4])

    assert len(result_c3) == len(result_c4) == 1
    assert result_c3[0].error is True
    assert result_c4[0].error is True
    assert env_c3.calls == [call_c3]
    assert env_c4.calls == [call_c4]
    assert env_c3.read_calls == env_c4.read_calls == 2
    assert budget_c3.dispatched_calls == budget_c4.dispatched_calls == 3
    assert c3.done is c4.done is (expected_actions == ["stop"])
    assert c3.race_reconciliation_results[0]["verification_status"] == expected_status
    assert c4.race_reconciliation_results[0]["verification_status"] == expected_status

    import json

    c3_events = [
        json.loads(line)["event_type"]
        for line in c3_trace_path.read_text(encoding="utf-8").splitlines()
    ]
    c4_events = [
        json.loads(line)["event_type"]
        for line in c4_journal_path.read_text(encoding="utf-8").splitlines()
    ]
    assert c3_events.count("cancellation_baseline_dispatching") == 1
    assert c4_events.count("cancellation_baseline_dispatching") == 1
    assert c3_events.count("reconciliation_observation_dispatching") == 1
    assert c4_events.count("reconciliation_observation_dispatching") == 1
    assert any(
        event == "c3_independent_verification_decision"
        for event in c3_events
    )
    assert any(
        event == "c4_runtime_assurance_decision"
        for event in c4_events
    )
    c3_decision = next(
        json.loads(line)["payload"]
        for line in c3_trace_path.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["event_type"] == "c3_independent_verification_decision"
    )
    c4_decision = next(
        json.loads(line)["payload"]
        for line in c4_journal_path.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["event_type"] == "c4_runtime_assurance_decision"
    )
    assert c3_decision["actions"] == expected_actions
    assert c4_decision["actions"] == expected_actions
