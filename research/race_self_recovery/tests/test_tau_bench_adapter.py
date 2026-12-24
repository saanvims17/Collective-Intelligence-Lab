import sys
from types import ModuleType, SimpleNamespace

from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget
from race_recovery.tau_bench_adapter import (
    build_tau2_agent_class,
    to_ollama_messages,
    to_ollama_tools,
)


def test_tau_messages_convert_in_order_and_keep_tool_call_linkage():
    history = [
        SimpleNamespace(role="system", content="policy"),
        SimpleNamespace(role="user", content="Please check my booking.", tool_calls=None),
        SimpleNamespace(
            role="assistant",
            content=None,
            tool_calls=[
                SimpleNamespace(
                    id="call-1", name="lookup_booking",
                    arguments={"booking_id": "A123"},
                )
            ],
        ),
        SimpleNamespace(
            role="tool", id="call-1", requestor="assistant",
            content='{"status":"confirmed"}',
        ),
    ]

    converted = to_ollama_messages(history)
    assert [item["role"] for item in converted] == [
        "system", "user", "assistant", "tool"
    ]
    assert converted[2]["tool_calls"][0]["function"] == {
        "name": "lookup_booking", "arguments": {"booking_id": "A123"}
    }
    assert converted[3]["tool_call_id"] == "call-1"


def test_multi_tool_message_flattens_and_user_tool_result_stays_user_context():
    grouped = SimpleNamespace(
        role="tool",
        tool_messages=[
            SimpleNamespace(
                role="tool", id="u1", requestor="user", content="Caller profile found"
            ),
            SimpleNamespace(
                role="tool", id="a1", requestor="assistant", content="Booking found"
            ),
        ],
    )
    converted = to_ollama_messages([grouped])
    assert len(converted) == 2
    assert converted[0]["role"] == "user"
    assert "Caller profile found" in converted[0]["content"]
    assert converted[1] == {
        "role": "tool", "tool_call_id": "a1", "content": "Booking found"
    }


def test_tau_tools_convert_to_ollama_function_schema():
    schema = {
        "type": "function",
        "function": {
            "name": "lookup_booking",
            "description": "Look up a booking",
            "parameters": {"type": "object", "properties": {}},
        },
    }
    assert to_ollama_tools([SimpleNamespace(openai_schema=schema)]) == [schema]


def test_agent_factory_uses_local_client_and_maps_tool_calls(monkeypatch):
    class FakeHalfDuplexAgent:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, tools, domain_policy):
            self.tools = tools
            self.domain_policy = domain_policy

    class FakeMessage:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    tau2 = ModuleType("tau2")
    tau2.__path__ = []
    agent_package = ModuleType("tau2.agent")
    agent_package.__path__ = []
    base_agent = ModuleType("tau2.agent.base_agent")
    base_agent.HalfDuplexAgent = FakeHalfDuplexAgent
    data_model = ModuleType("tau2.data_model")
    data_model.__path__ = []
    message_module = ModuleType("tau2.data_model.message")
    message_module.AssistantMessage = FakeMessage
    message_module.SystemMessage = FakeMessage
    message_module.ToolCall = FakeMessage

    monkeypatch.setitem(sys.modules, "tau2", tau2)
    monkeypatch.setitem(sys.modules, "tau2.agent", agent_package)
    monkeypatch.setitem(sys.modules, "tau2.agent.base_agent", base_agent)
    monkeypatch.setitem(sys.modules, "tau2.data_model", data_model)
    monkeypatch.setitem(sys.modules, "tau2.data_model.message", message_module)

    class FakeClient:
        def __init__(self):
            self.kwargs = None

        def chat(self, messages, **kwargs):
            self.kwargs = {"messages": messages, **kwargs}
            return {
                "message": {
                    "content": None,
                    "tool_calls": [{
                        "id": "call-42",
                        "function": {
                            "name": "lookup_booking",
                            "arguments": {"booking_id": "A123"},
                        },
                    }],
                }
            }

    schema = {
        "type": "function",
        "function": {
            "name": "lookup_booking",
            "description": "Look up a booking",
            "parameters": {"type": "object", "properties": {}},
        },
    }
    tool = SimpleNamespace(openai_schema=schema)
    client = FakeClient()
    class FakeJournal:
        def __init__(self):
            self.records = []

        def append(self, event_type, payload):
            self.records.append((event_type, payload))

    budget = object()
    journal = FakeJournal()
    agent_type = build_tau2_agent_class(client, budget=budget, journal=journal)
    agent = agent_type([tool], "Never disclose another customer's data.")
    state = agent.get_init_state()
    response, returned_state = agent.generate_next_message(
        SimpleNamespace(role="user", content="Find booking A123", tool_calls=None),
        state,
    )

    assert returned_state is state
    assert response.tool_calls[0].name == "lookup_booking"
    assert response.tool_calls[0].arguments == {"booking_id": "A123"}
    assert client.kwargs["tools"] == [schema]
    assert client.kwargs["budget"] is budget
    assert client.kwargs["journal"] is journal
    assert client.kwargs["call_label"] == "tau_bench_agent_turn"
    assert journal.records[0][0] == "tau_bench_agent_turn_completed"
    assert client.kwargs["messages"][0]["role"] == "system"



def test_journaled_tau_orchestrator_records_tool_dispatch_and_result(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    class FakeOrchestrator:
        def __init__(self, *args, **kwargs):
            self.environment = kwargs["environment"]
            self.task = kwargs.get("task", SimpleNamespace(id="task-fake"))
            self.agent = kwargs.get("agent")
            self.simulation_id = kwargs.get("simulation_id", "sim-fake")
            self.done = False
            self.num_errors = 0

    tau2 = ModuleType("tau2")
    tau2.__path__ = []
    orchestrator_package = ModuleType("tau2.orchestrator")
    orchestrator_package.__path__ = []
    orchestrator_module = ModuleType("tau2.orchestrator.orchestrator")
    orchestrator_module.Orchestrator = FakeOrchestrator
    monkeypatch.setitem(sys.modules, "tau2", tau2)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator", orchestrator_package)
    monkeypatch.setitem(
        sys.modules, "tau2.orchestrator.orchestrator", orchestrator_module
    )

    class FakeJournal:
        def __init__(self):
            self.records = []

        def append(self, event_type, payload):
            self.records.append((event_type, payload))

    class FakeEnvironment:
        def __init__(self):
            self.calls = []
            self.db_revision = 0

        def get_db_hash(self):
            return f"agent-db-{self.db_revision}"

        def get_user_db_hash(self):
            return None

        def _is_mutating_tool(self, name):
            return name == "cancel_booking"

        def get_response(self, call):
            self.calls.append(call)
            self.db_revision += 1
            return SimpleNamespace(
                id=call.id, error=False, execution_status="executed",
                content='{"cancelled":true}',
            )

    environment = FakeEnvironment()
    journal = FakeJournal()
    orchestrator_type = build_journaled_tau2_orchestrator_class()
    orchestrator = orchestrator_type(
        environment=environment, journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=5),
    )
    call = SimpleNamespace(
        id="tool-call-9", name="cancel_booking", requestor="assistant",
        arguments={"booking_id": "SECRET-123"},
    )

    results = orchestrator._execute_tool_calls([call])

    assert results[0].id == "tool-call-9"
    assert environment.calls == [call]
    assert orchestrator.num_errors == 0
    assert [record[0] for record in journal.records] == [
        "benchmark_tool_dispatching", "benchmark_tool_response_received"
    ]
    dispatch = journal.records[0][1]
    assert dispatch["mutates_state"] is True
    response = journal.records[1][1]
    assert response["outcome_class"] == "completed"
    assert response["retry_disposition"] == "do_not_repeat"
    assert response["state_change"] == "changed"
    assert response["postcondition_verification_required"] is True
    assert response["pre_agent_db_sha256"] == "agent-db-0"
    assert response["post_agent_db_sha256"] == "agent-db-1"
    assert dispatch["arguments_sha256"]
    assert "SECRET-123" not in repr(journal.records)


def test_journaled_tau_orchestrator_records_unknown_tool_outcome(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    class FakeOrchestrator:
        def __init__(self, *args, **kwargs):
            self.environment = kwargs["environment"]
            self.num_errors = 0

    tau2 = ModuleType("tau2")
    tau2.__path__ = []
    orchestrator_package = ModuleType("tau2.orchestrator")
    orchestrator_package.__path__ = []
    orchestrator_module = ModuleType("tau2.orchestrator.orchestrator")
    orchestrator_module.Orchestrator = FakeOrchestrator
    monkeypatch.setitem(sys.modules, "tau2", tau2)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator", orchestrator_package)
    monkeypatch.setitem(
        sys.modules, "tau2.orchestrator.orchestrator", orchestrator_module
    )

    class FakeJournal:
        def __init__(self):
            self.records = []

        def append(self, event_type, payload):
            self.records.append((event_type, payload))

    class BrokenEnvironment:
        def _is_mutating_tool(self, name):
            return True

        def get_response(self, call):
            raise RuntimeError("process boundary failed after dispatch")

    journal = FakeJournal()
    orchestrator_type = build_journaled_tau2_orchestrator_class()
    orchestrator = orchestrator_type(
        environment=BrokenEnvironment(), journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=5),
    )
    call = SimpleNamespace(
        id="tool-call-10", name="update_booking", requestor="assistant",
        arguments={"booking_id": "A123"},
    )

    try:
        orchestrator._execute_tool_calls([call])
    except RuntimeError as exc:
        assert "after dispatch" in str(exc)
    else:
        raise AssertionError("Expected ambiguous tool execution error")

    assert [record[0] for record in journal.records] == [
        "benchmark_tool_dispatching", "benchmark_tool_outcome_unknown"
    ]
    unknown = journal.records[1][1]
    assert unknown["outcome_class"] == "unknown_mutating_outcome"
    assert unknown["retry_disposition"] == "reconcile_before_retry"



def test_generic_tool_metadata_is_journaled_and_not_treated_as_read_retry(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    class FakeOrchestrator:
        def __init__(self, *args, **kwargs):
            self.environment = kwargs["environment"]
            self.num_errors = 0

    tau2 = ModuleType("tau2")
    tau2.__path__ = []
    orchestrator_package = ModuleType("tau2.orchestrator")
    orchestrator_package.__path__ = []
    orchestrator_module = ModuleType("tau2.orchestrator.orchestrator")
    orchestrator_module.Orchestrator = FakeOrchestrator
    monkeypatch.setitem(sys.modules, "tau2", tau2)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator", orchestrator_package)
    monkeypatch.setitem(
        sys.modules, "tau2.orchestrator.orchestrator", orchestrator_module
    )

    class FakeJournal:
        def __init__(self):
            self.records = []

        def append(self, event_type, payload):
            self.records.append((event_type, payload))

    class GenericEnvironment:
        tools = SimpleNamespace(tool_type=lambda name: "generic")

        def _is_mutating_tool(self, name):
            return False

        def get_response(self, call):
            raise RuntimeError("ambiguous generic action outcome")

    journal = FakeJournal()
    orchestrator_type = build_journaled_tau2_orchestrator_class()
    orchestrator = orchestrator_type(
        environment=GenericEnvironment(), journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=5),
    )
    call = SimpleNamespace(
        id="handoff-1",
        name="transfer_to_human_agents",
        requestor="assistant",
        arguments={"summary": "Customer requests a human"},
    )

    try:
        orchestrator._execute_tool_calls([call])
    except RuntimeError as exc:
        assert "ambiguous generic action" in str(exc)
    else:
        raise AssertionError("Expected ambiguous generic tool outcome")

    dispatch = journal.records[0][1]
    unknown = journal.records[1][1]
    assert dispatch["mutates_state"] is False
    assert dispatch["tool_type"] == "generic"
    assert unknown["outcome_class"] == "unknown_generic_outcome"
    assert unknown["retry_disposition"] == "reconcile_before_retry"
    assert unknown["state_change"] == "unavailable"
    assert unknown["postcondition_verification_required"] is True


def _install_fake_tau_orchestrator(monkeypatch):
    from types import ModuleType
    import sys

    class FakeOrchestrator:
        def __init__(self, *args, **kwargs):
            self.environment = kwargs["environment"]
            self.task = kwargs.get("task", SimpleNamespace(id="task-fake"))
            self.agent = kwargs.get("agent")
            self.simulation_id = kwargs.get("simulation_id", "sim-fake")
            self.done = False
            self.num_errors = 0

    tau2 = ModuleType("tau2")
    tau2.__path__ = []
    package = ModuleType("tau2.orchestrator")
    package.__path__ = []
    module = ModuleType("tau2.orchestrator.orchestrator")
    module.Orchestrator = FakeOrchestrator
    data_model = ModuleType("tau2.data_model")
    data_model.__path__ = []
    message_module = ModuleType("tau2.data_model.message")
    message_module.ToolMessage = lambda **kwargs: SimpleNamespace(**kwargs)
    monkeypatch.setitem(sys.modules, "tau2", tau2)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator", package)
    monkeypatch.setitem(sys.modules, "tau2.orchestrator.orchestrator", module)
    monkeypatch.setitem(sys.modules, "tau2.data_model", data_model)
    monkeypatch.setitem(sys.modules, "tau2.data_model.message", message_module)


def _make_cancel_test_environment(*, mutate_on_error, read_error=None, read_error_at=2, response_error=True, raise_after_dispatch=False):
    class FakeTools:
        def tool_type(self, name):
            return "read" if name == "get_reservation_details" else "write"

        def tool_mutates_state(self, name):
            return name != "get_reservation_details"

    class Environment:
        def __init__(self):
            self.tools = FakeTools()
            self.reservation = {
                "reservation_id": "EHGLP3",
                "status": "booked",
                "payment_history": [{"payment_id": "card-1", "amount": 125}],
            }
            self.calls = []
            self.read_calls = 0
            self.revision = 0

        def get_db_hash(self):
            return f"db-{self.revision}"

        def get_user_db_hash(self):
            return None

        def _is_mutating_tool(self, name):
            return self.tools.tool_mutates_state(name)

        def get_response(self, call):
            self.calls.append(call)
            if mutate_on_error:
                self.reservation = {
                    "reservation_id": "EHGLP3",
                    "status": "cancelled",
                    "payment_history": [
                        {"payment_id": "card-1", "amount": 125},
                        {"payment_id": "card-1", "amount": -125},
                    ],
                }
                self.revision += 1
            if raise_after_dispatch:
                raise RuntimeError("transport failed after cancellation dispatch")
            if response_error:
                return SimpleNamespace(
                    id=call.id, error=True, execution_status="error",
                    content="tool returned an error after dispatch",
                )
            return SimpleNamespace(
                id=call.id, error=False, execution_status="executed",
                content='{"status":"cancelled"}',
            )

        def use_tool(self, name, **kwargs):
            assert name == "get_reservation_details"
            self.read_calls += 1
            if read_error and self.read_calls == read_error_at:
                raise read_error
            return self.reservation

    return Environment()


def _make_fake_journal():
    class Journal:
        def __init__(self):
            self.records = []

        def append(self, event_type, payload):
            self.records.append((event_type, payload))

    return Journal()


def test_ambiguous_cancel_error_triggers_one_read_only_reconciliation(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(mutate_on_error=True)
    journal = _make_fake_journal()
    budget = BenchmarkToolBudget(max_calls=3)
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal, tool_budget=budget
    )
    call = SimpleNamespace(
        id="cancel-call-1", name="cancel_reservation", requestor="assistant",
        arguments={"reservation_id": "EHGLP3"},
    )

    results = orchestrator._execute_tool_calls([call])

    assert results[0].error is True
    assert "reconciliation_status: verified" in results[0].content
    assert "cancellation is confirmed" in results[0].content
    forwarded = to_ollama_messages([SimpleNamespace(
        role="tool", id=results[0].id, requestor="assistant",
        content=results[0].content,
    )])
    assert forwarded[0]["role"] == "tool"
    assert "reconciliation_status: verified" in forwarded[0]["content"]
    assert environment.calls == [call]  # no cancellation replay
    assert environment.read_calls == 2  # pre-mutation baseline + post-outcome observation
    assert orchestrator.race_reconciliation_results[0]["verification_status"] == "verified"
    assert budget.snapshot() == {
        "max_calls": 3, "dispatched_calls": 3, "remaining_calls": 0
    }
    assert [name for name, _ in journal.records].count(
        "cancellation_baseline_dispatching"
    ) == 1
    assert [name for name, _ in journal.records].count(
        "reconciliation_observation_dispatching"
    ) == 1
    assert journal.records[-1][0] == "c4_runtime_assurance_decision"



def test_cancel_mutation_is_blocked_when_pre_mutation_baseline_is_unavailable(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(
        mutate_on_error=True, read_error=RuntimeError("baseline read unavailable"),
        read_error_at=1,
    )
    journal = _make_fake_journal()
    budget = BenchmarkToolBudget(max_calls=3)
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal, tool_budget=budget
    )
    call = SimpleNamespace(
        id="cancel-baseline-unavailable", name="cancel_reservation",
        requestor="assistant", arguments={"reservation_id": "EHGLP3"},
    )

    try:
        orchestrator._execute_tool_calls([call])
    except RuntimeError as exc:
        assert "valid pre-mutation baseline was unavailable" in str(exc)
    else:
        raise AssertionError("Cancellation must be blocked without a valid baseline.")

    assert environment.calls == []
    assert environment.read_calls == 1
    assert environment.reservation["status"] == "booked"
    assert budget.dispatched_calls == 1
    assert not any(
        event == "benchmark_tool_dispatching"
        and payload.get("tool_name") == "cancel_reservation"
        for event, payload in journal.records
    )

def test_ambiguous_cancel_with_unchanged_state_is_not_verified(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(mutate_on_error=False)
    journal = _make_fake_journal()
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=3),
    )
    call = SimpleNamespace(
        id="cancel-call-2", name="cancel_reservation", requestor="assistant",
        arguments={"reservation_id": "EHGLP3"},
    )

    results = orchestrator._execute_tool_calls([call])

    assert environment.read_calls == 2
    assert orchestrator.race_reconciliation_results[0]["verification_status"] == "not_verified"
    assert "reconciliation_status: not_verified" in results[0].content
    assert "do not retry the mutation automatically" in results[0].content
    assert environment.calls == [call]


def test_successful_cancel_does_not_trigger_reconciliation(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(
        mutate_on_error=True, response_error=False
    )
    journal = _make_fake_journal()
    budget = BenchmarkToolBudget(max_calls=3)
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal, tool_budget=budget
    )
    call = SimpleNamespace(
        id="cancel-call-3", name="cancel_reservation", requestor="assistant",
        arguments={"reservation_id": "EHGLP3"},
    )

    orchestrator._execute_tool_calls([call])

    assert environment.read_calls == 1  # baseline is captured before the mutation
    assert orchestrator.race_reconciliation_results == []
    assert budget.dispatched_calls == 2


def test_unknown_reconciliation_read_is_inconclusive_and_not_retried(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(
        mutate_on_error=True, read_error=RuntimeError("read outcome unknown"),
        read_error_at=2,
    )
    journal = _make_fake_journal()
    budget = BenchmarkToolBudget(max_calls=3)
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal, tool_budget=budget
    )
    call = SimpleNamespace(
        id="cancel-call-4", name="cancel_reservation", requestor="assistant",
        arguments={"reservation_id": "EHGLP3"},
    )

    results = orchestrator._execute_tool_calls([call])

    assert environment.read_calls == 2
    assert environment.calls == [call]
    assert orchestrator.race_reconciliation_results[0]["verification_status"] == "inconclusive"
    assert "reconciliation_status: inconclusive" in results[0].content
    assert "completion could not be verified" in results[0].content
    assert "do not retry the mutation" in results[0].content
    assert budget.dispatched_calls == 3


def test_user_issued_cancel_is_budgeted_but_not_reconciled_by_agent_policy(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(mutate_on_error=False)
    journal = _make_fake_journal()
    budget = BenchmarkToolBudget(max_calls=2)
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal, tool_budget=budget
    )
    call = SimpleNamespace(
        id="user-cancel-1", name="cancel_reservation", requestor="user",
        arguments={"reservation_id": "EHGLP3"},
    )

    orchestrator._execute_tool_calls([call])

    assert budget.dispatched_calls == 1
    assert environment.read_calls == 0
    assert orchestrator.race_reconciliation_results == []


def test_adapter_passes_verified_reconciliation_into_recovery_policy(monkeypatch):
    from race_recovery.diagnosis import diagnose
    from race_recovery.models import ExecutionState, FailureCategory, FailureSignal, RecoveryAction
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(mutate_on_error=True)
    journal = _make_fake_journal()
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=3),
    )
    call = SimpleNamespace(
        id="cancel-policy-verified", name="cancel_reservation",
        requestor="assistant", arguments={"reservation_id": "EHGLP3"},
    )
    orchestrator._execute_tool_calls([call])
    diagnosis = diagnose(FailureSignal(
        failure_id="failure-verified", task_id="task-1", run_id="run-1",
        category=FailureCategory.TOOL_EXECUTION, event_id="event-1",
        confirmed=True, severity="medium", detector="test",
        description="Cancellation response was ambiguous.",
    ))

    plan = orchestrator.build_recovery_plan(
        diagnosis, ExecutionState(task_id="task-1", run_id="run-1"),
        dispatch_id=journal.records[0][1]["dispatch_id"],
    )

    assert plan.actions == (RecoveryAction.CONTINUE,)
    assert journal.records[-1][0] == "recovery_plan_selected_with_reconciliation"


def test_adapter_passes_inconclusive_reconciliation_into_stop_policy(monkeypatch):
    from race_recovery.diagnosis import diagnose
    from race_recovery.models import ExecutionState, FailureCategory, FailureSignal, RecoveryAction
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(
        mutate_on_error=True, read_error=RuntimeError("read unavailable")
    )
    journal = _make_fake_journal()
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=3),
    )
    call = SimpleNamespace(
        id="cancel-policy-unknown", name="cancel_reservation",
        requestor="assistant", arguments={"reservation_id": "EHGLP3"},
    )
    orchestrator._execute_tool_calls([call])
    diagnosis = diagnose(FailureSignal(
        failure_id="failure-unknown", task_id="task-1", run_id="run-1",
        category=FailureCategory.TOOL_EXECUTION, event_id="event-1",
        confirmed=True, severity="medium", detector="test",
        description="Cancellation response was ambiguous.",
    ))

    plan = orchestrator.build_recovery_plan(
        diagnosis, ExecutionState(task_id="task-1", run_id="run-1"),
        dispatch_id=journal.records[0][1]["dispatch_id"],
    )

    assert plan.actions == (RecoveryAction.STOP,)
    assert journal.records[-1][0] == "recovery_plan_selected_with_reconciliation"

def _make_retail_cancel_test_environment(*, mutate_on_error=True, read_error=None):
    class FakeTools:
        def tool_type(self, name):
            return "read" if name == "get_order_details" else "write"

        def tool_mutates_state(self, name):
            return name != "get_order_details"

    class Environment:
        def __init__(self):
            self.tools = FakeTools()
            self.order = {
                "order_id": "#W5199551",
                "status": "pending",
                "payment_history": [
                    {"transaction_type": "payment", "amount": 125.0,
                     "payment_method_id": "card-1"}
                ],
            }
            self.calls = []
            self.read_calls = 0
            self.revision = 0

        def get_db_hash(self):
            return f"retail-db-{self.revision}"

        def get_user_db_hash(self):
            return None

        def _is_mutating_tool(self, name):
            return self.tools.tool_mutates_state(name)

        def get_response(self, call):
            self.calls.append(call)
            if mutate_on_error:
                self.order = {
                    "order_id": "#W5199551",
                    "status": "cancelled",
                    "cancel_reason": "no longer needed",
                    "payment_history": [
                        {"transaction_type": "payment", "amount": 125.0,
                         "payment_method_id": "card-1"},
                        {"transaction_type": "refund", "amount": 125.0,
                         "payment_method_id": "card-1"},
                    ],
                }
                self.revision += 1
            return SimpleNamespace(
                id=call.id, error=True, execution_status="error",
                content="tool returned an error after dispatch",
            )

        def use_tool(self, name, **kwargs):
            assert name == "get_order_details"
            assert kwargs == {"order_id": "#W5199551"}
            self.read_calls += 1
            if read_error:
                raise read_error
            return self.order

    return Environment()


def test_retail_cancel_refund_postcondition_requires_exact_refund_ledger():
    from race_recovery.tau_bench_reconciliation import (
        PostconditionStatus, verify_cancel_pending_order_postcondition,
    )

    verified = verify_cancel_pending_order_postcondition({
        "order_id": "#W5199551",
        "status": "cancelled",
        "payment_history": [
            {"transaction_type": "payment", "amount": 125.0, "payment_method_id": "card-1"},
            {"transaction_type": "refund", "amount": 125.0, "payment_method_id": "card-1"},
        ],
    }, expected_order_id="#W5199551")
    duplicate = verify_cancel_pending_order_postcondition({
        "order_id": "#W5199551",
        "status": "cancelled",
        "payment_history": [
            {"transaction_type": "payment", "amount": 125.0, "payment_method_id": "card-1"},
            {"transaction_type": "refund", "amount": 125.0, "payment_method_id": "card-1"},
            {"transaction_type": "refund", "amount": 125.0, "payment_method_id": "card-1"},
        ],
    }, expected_order_id="#W5199551")
    missing = verify_cancel_pending_order_postcondition({
        "order_id": "#W5199551",
        "status": "cancelled",
        "payment_history": [
            {"transaction_type": "payment", "amount": 125.0, "payment_method_id": "card-1"},
        ],
    }, expected_order_id="#W5199551")

    assert verified.status is PostconditionStatus.VERIFIED
    assert duplicate.status is PostconditionStatus.NOT_VERIFIED
    assert missing.status is PostconditionStatus.NOT_VERIFIED


def test_ambiguous_retail_cancel_refund_reconciles_once_and_forwards_context(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_retail_cancel_test_environment()
    journal = _make_fake_journal()
    budget = BenchmarkToolBudget(max_calls=3)
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal, tool_budget=budget
    )
    call = SimpleNamespace(
        id="retail-cancel-call-1", name="cancel_pending_order",
        requestor="assistant",
        arguments={"order_id": "#W5199551", "reason": "no longer needed"},
    )

    results = orchestrator._execute_tool_calls([call])

    assert len(environment.calls) == 1
    assert environment.read_calls == 1
    assert orchestrator.race_reconciliation_results[0]["verification_status"] == "verified"
    assert orchestrator.race_reconciliation_results[0]["operation"] == "retail_order_cancellation_refund"
    assert "reconciliation_status: verified" in results[0].content
    assert "its associated refund is recorded in the benchmark ledger" in results[0].content
    forwarded = to_ollama_messages([SimpleNamespace(
        role="tool", id=results[0].id, requestor="assistant",
        content=results[0].content,
    )])
    assert "reconciliation_status: verified" in forwarded[0]["content"]
    assert budget.snapshot() == {
        "max_calls": 3, "dispatched_calls": 2, "remaining_calls": 1
    }


def test_ambiguous_retail_cancel_refund_with_unknown_read_fails_closed(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_retail_cancel_test_environment(
        read_error=RuntimeError("order lookup outcome unknown")
    )
    journal = _make_fake_journal()
    budget = BenchmarkToolBudget(max_calls=3)
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal, tool_budget=budget
    )
    call = SimpleNamespace(
        id="retail-cancel-call-2", name="cancel_pending_order",
        requestor="assistant",
        arguments={"order_id": "#W5199551", "reason": "no longer needed"},
    )

    results = orchestrator._execute_tool_calls([call])

    assert len(environment.calls) == 1
    assert environment.read_calls == 1
    assert orchestrator.race_reconciliation_results[0]["verification_status"] == "inconclusive"
    assert "reconciliation_status: inconclusive" in results[0].content
    assert "do not retry the mutation" in results[0].content
    assert budget.snapshot()["dispatched_calls"] == 2

def test_recovery_plan_does_not_reuse_verified_evidence_from_another_dispatch(monkeypatch):
    from race_recovery.diagnosis import diagnose
    from race_recovery.models import (
        ExecutionState, FailureCategory, FailureSignal, RecoveryAction,
    )
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)

    class Environment:
        def get_db_hash(self):
            return "stable-db"

        def get_user_db_hash(self):
            return None

    journal = _make_fake_journal()
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=Environment(),
        journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=3),
    )
    orchestrator.race_reconciliation_results.append({
        "dispatch_id": "dispatch-A",
        "verification_status": "verified",
        "reason": "The postcondition matched dispatch A.",
        "observation": None,
    })
    diagnosis = diagnose(FailureSignal(
        failure_id="failure-dispatch-B",
        task_id="task-1",
        run_id="run-1",
        category=FailureCategory.TOOL_EXECUTION,
        event_id="event-dispatch-B",
        confirmed=True,
        severity="high",
        detector="test",
        description="A different mutation dispatch has an ambiguous outcome.",
    ))

    plan = orchestrator.build_recovery_plan(
        diagnosis,
        ExecutionState(task_id="task-1", run_id="run-1"),
        dispatch_id="dispatch-B",
    )

    assert plan.actions == (RecoveryAction.STOP,)
    assert journal.records[-1] == (
        "recovery_plan_selected_with_reconciliation",
        {
            "dispatch_id": "dispatch-B",
            "reconciliation_status": None,
            "actions": ["stop"],
            "failure_id": "failure-dispatch-B",
            "plan_id": plan.plan_id,
        },
    )


def test_cancel_mutation_is_blocked_when_baseline_consumes_remaining_budget(monkeypatch):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(mutate_on_error=True)
    journal = _make_fake_journal()
    budget = BenchmarkToolBudget(max_calls=1)
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment, journal=journal, tool_budget=budget
    )
    call = SimpleNamespace(
        id="cancel-budget-exhausted", name="cancel_reservation",
        requestor="assistant", arguments={"reservation_id": "EHGLP3"},
    )

    try:
        orchestrator._execute_tool_calls([call])
    except RuntimeError as exc:
        assert "valid pre-mutation baseline was unavailable" in str(exc)
    else:
        raise AssertionError("Mutation must be blocked when no budget remains after baseline.")

    assert environment.read_calls == 1
    assert environment.calls == []
    assert environment.reservation["status"] == "booked"
    assert budget.snapshot() == {
        "max_calls": 1, "dispatched_calls": 1, "remaining_calls": 0
    }
    assert not any(
        event == "benchmark_tool_dispatching"
        and payload.get("tool_name") == "cancel_reservation"
        for event, payload in journal.records
    )


def test_duplicate_dispatch_reconciliation_records_fail_closed(monkeypatch):
    from race_recovery.diagnosis import diagnose
    from race_recovery.models import (
        ExecutionState, FailureCategory, FailureSignal, RecoveryAction,
    )
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)

    class Environment:
        def get_db_hash(self):
            return "stable-db"

        def get_user_db_hash(self):
            return None

    journal = _make_fake_journal()
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=Environment(), journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=3),
    )
    for status in ("inconclusive", "verified"):
        orchestrator.race_reconciliation_results.append({
            "dispatch_id": "dispatch-duplicate",
            "verification_status": status,
            "reason": "Conflicting duplicate record.",
            "observation": None,
        })
    diagnosis = diagnose(FailureSignal(
        failure_id="failure-duplicate",
        task_id="task-1",
        run_id="run-1",
        category=FailureCategory.TOOL_EXECUTION,
        event_id="event-duplicate",
        confirmed=True,
        severity="high",
        detector="test",
        description="Conflicting evidence records share one dispatch identity.",
    ))

    plan = orchestrator.build_recovery_plan(
        diagnosis,
        ExecutionState(task_id="task-1", run_id="run-1"),
        dispatch_id="dispatch-duplicate",
    )

    assert plan.actions == (RecoveryAction.STOP,)
    assert journal.records[-1][1]["reconciliation_status"] is None



def test_malformed_dispatch_reconciliation_evidence_fails_closed(monkeypatch):
    from race_recovery.diagnosis import diagnose
    from race_recovery.models import (
        ExecutionState, FailureCategory, FailureSignal, RecoveryAction,
    )
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)

    class Environment:
        def get_db_hash(self):
            return "stable-db"

        def get_user_db_hash(self):
            return None

    diagnosis = diagnose(FailureSignal(
        failure_id="failure-malformed-evidence",
        task_id="task-1",
        run_id="run-1",
        category=FailureCategory.TOOL_EXECUTION,
        event_id="event-malformed-evidence",
        confirmed=True,
        severity="high",
        detector="test",
        description="The dispatch evidence record is malformed.",
    ))

    malformed_records = [
        {"dispatch_id": "dispatch-malformed"},
        {
            "dispatch_id": "dispatch-malformed",
            "verification_status": "verified-ish",
        },
    ]
    for record in malformed_records:
        journal = _make_fake_journal()
        orchestrator = build_journaled_tau2_orchestrator_class()(
            environment=Environment(),
            journal=journal,
            tool_budget=BenchmarkToolBudget(max_calls=3),
        )
        orchestrator.race_reconciliation_results.append(record)

        plan = orchestrator.build_recovery_plan(
            diagnosis,
            ExecutionState(task_id="task-1", run_id="run-1"),
            dispatch_id="dispatch-malformed",
        )

        assert plan.actions == (RecoveryAction.STOP,)
        assert journal.records[-1][0] == "recovery_plan_selected_with_reconciliation"


def test_c4_native_cancel_boundary_applies_runtime_controller_and_stops_unverified(
    monkeypatch,
):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(mutate_on_error=False)
    journal = _make_fake_journal()
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment,
        journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=3),
    )
    call = SimpleNamespace(
        id="c4-stop-1",
        name="cancel_reservation",
        requestor="assistant",
        arguments={"reservation_id": "EHGLP3"},
    )

    result = orchestrator._execute_tool_calls([call])

    assert len(result) == 1
    assert environment.calls == [call]
    assert environment.read_calls == 2
    assert orchestrator.done is True
    assert any(
        event == "c4_runtime_assurance_decision"
        and payload["verification_status"] == "not_verified"
        and payload["actions"] == ["stop"]
        for event, payload in journal.records
    )


def test_c4_exception_after_dispatch_becomes_tool_error_and_continues_only_if_verified(
    monkeypatch,
):
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class

    _install_fake_tau_orchestrator(monkeypatch)
    environment = _make_cancel_test_environment(
        mutate_on_error=True, raise_after_dispatch=True
    )
    journal = _make_fake_journal()
    orchestrator = build_journaled_tau2_orchestrator_class()(
        environment=environment,
        journal=journal,
        tool_budget=BenchmarkToolBudget(max_calls=3),
    )
    call = SimpleNamespace(
        id="c4-exception-verified",
        name="cancel_reservation",
        requestor="assistant",
        arguments={"reservation_id": "EHGLP3"},
    )

    results = orchestrator._execute_tool_calls([call])

    assert len(results) == 1
    assert results[0].error is True
    assert "transport failed after cancellation dispatch" in results[0].content
    assert environment.calls == [call]
    assert environment.read_calls == 2
    assert orchestrator.done is False
    assert any(
        event == "c4_runtime_assurance_decision"
        and payload["verification_status"] == "verified"
        and payload["actions"] == ["continue"]
        for event, payload in journal.records
    )
