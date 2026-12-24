import pytest

from race_recovery.condition_adapters import (
    ConditionAdapterBinding,
    assert_c3_c4_adapter_parity,
)
from race_recovery.condition_runner import ConditionId


class Observer:
    def __init__(self, environment, tool_budget, journal):
        self.environment = environment
        self.tool_budget = tool_budget
        self.journal = journal


def make_pair():
    environment = object()
    model_budget = object()
    tool_budget = object()
    evidence_provider = object()
    mutation_dispatcher = object()
    c3_sink, c4_sink = object(), object()
    shared = {
        "model_budget": model_budget,
        "tool_budget": tool_budget,
        "evidence_provider": evidence_provider,
        "mutation_dispatcher": mutation_dispatcher,
    }
    c3 = ConditionAdapterBinding(
        condition_id=ConditionId.C3,
        executor_key="independent_verify_baseline",
        controller=object(),
        observer=Observer(environment, tool_budget, c3_sink),
        persistence_sink=c3_sink,
        persistence_kind="baseline_trace",
        max_steps=40,
        **shared,
    )
    c4 = ConditionAdapterBinding(
        condition_id=ConditionId.C4,
        executor_key="race_runtime_assurance",
        controller=object(),
        observer=Observer(environment, tool_budget, c4_sink),
        persistence_sink=c4_sink,
        persistence_kind="durable_execution_journal",
        max_steps=40,
        **shared,
    )
    return c3, c4


def test_c3_c4_bindings_accept_same_observer_implementation_with_isolated_sinks():
    c3, c4 = make_pair()
    assert c3.observer is not c4.observer
    assert type(c3.observer) is type(c4.observer)
    assert c3.observer.environment is c4.observer.environment
    assert c3.observer.tool_budget is c4.observer.tool_budget
    assert c3.observer.journal is c3.persistence_sink
    assert c4.observer.journal is c4.persistence_sink
    assert_c3_c4_adapter_parity(c3, c4)


@pytest.mark.parametrize(
    "field",
    ["model_budget", "tool_budget", "evidence_provider", "mutation_dispatcher"],
)
def test_c3_c4_bindings_reject_unshared_experimental_dependency(field):
    c3, c4 = make_pair()
    object.__setattr__(c4, field, object())
    with pytest.raises(ValueError, match="shared objects"):
        assert_c3_c4_adapter_parity(c3, c4)


def test_c3_c4_observers_must_share_environment_and_tool_budget():
    c3, c4 = make_pair()
    object.__setattr__(c4.observer, "environment", object())
    with pytest.raises(ValueError, match="same environment"):
        assert_c3_c4_adapter_parity(c3, c4)

    c3, c4 = make_pair()
    object.__setattr__(c4.observer, "tool_budget", object())
    with pytest.raises(ValueError, match="same tool_budget"):
        assert_c3_c4_adapter_parity(c3, c4)


def test_c3_c4_observers_must_write_to_their_own_condition_sink():
    c3, c4 = make_pair()
    object.__setattr__(c3.observer, "journal", c4.persistence_sink)
    with pytest.raises(ValueError, match="C3 observer must write"):
        assert_c3_c4_adapter_parity(c3, c4)

    c3, c4 = make_pair()
    object.__setattr__(c4.observer, "journal", c3.persistence_sink)
    with pytest.raises(ValueError, match="C4 observer must write"):
        assert_c3_c4_adapter_parity(c3, c4)


def test_c3_c4_bindings_reject_shared_controller_or_persistence_sink():
    c3, c4 = make_pair()
    object.__setattr__(c4, "controller", c3.controller)
    with pytest.raises(ValueError, match="distinct controller"):
        assert_c3_c4_adapter_parity(c3, c4)

    c3, c4 = make_pair()
    object.__setattr__(c4, "persistence_sink", c3.persistence_sink)
    with pytest.raises(ValueError, match="distinct sinks"):
        assert_c3_c4_adapter_parity(c3, c4)


def test_binding_rejects_mutation_replay_and_wrong_condition_persistence():
    with pytest.raises(ValueError, match="Mutation replay is prohibited"):
        ConditionAdapterBinding(
            condition_id=ConditionId.C3,
            executor_key="independent_verify_baseline",
            controller=object(),
            model_budget=object(),
            tool_budget=object(),
            observer=object(),
            evidence_provider=object(),
            mutation_dispatcher=object(),
            persistence_sink=object(),
            persistence_kind="baseline_trace",
            max_steps=40,
            mutation_replay_enabled=True,
        )
    with pytest.raises(ValueError, match="persistence_kind"):
        ConditionAdapterBinding(
            condition_id=ConditionId.C4,
            executor_key="race_runtime_assurance",
            controller=object(),
            model_budget=object(),
            tool_budget=object(),
            observer=object(),
            evidence_provider=object(),
            mutation_dispatcher=object(),
            persistence_sink=object(),
            persistence_kind="baseline_trace",
            max_steps=40,
        )
