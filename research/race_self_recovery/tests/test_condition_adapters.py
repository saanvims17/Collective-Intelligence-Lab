import pytest

from race_recovery.condition_adapters import (
    ConditionAdapterBinding,
    assert_c3_c4_adapter_parity,
)
from race_recovery.condition_runner import ConditionId


def make_pair():
    shared = {
        "model_budget": object(),
        "tool_budget": object(),
        "observer": object(),
        "evidence_provider": object(),
        "mutation_dispatcher": object(),
    }
    c3 = ConditionAdapterBinding(
        condition_id=ConditionId.C3,
        executor_key="independent_verify_baseline",
        controller=object(),
        persistence_sink=object(),
        persistence_kind="baseline_trace",
        max_steps=40,
        **shared,
    )
    c4 = ConditionAdapterBinding(
        condition_id=ConditionId.C4,
        executor_key="race_runtime_assurance",
        controller=object(),
        persistence_sink=object(),
        persistence_kind="durable_execution_journal",
        max_steps=40,
        **shared,
    )
    return c3, c4


def test_c3_c4_bindings_accept_shared_resources_and_distinct_controllers():
    c3, c4 = make_pair()
    assert_c3_c4_adapter_parity(c3, c4)


@pytest.mark.parametrize(
    "field",
    ["model_budget", "tool_budget", "observer", "evidence_provider", "mutation_dispatcher"],
)
def test_c3_c4_bindings_reject_unshared_experimental_dependency(field):
    c3, c4 = make_pair()
    object.__setattr__(c4, field, object())
    with pytest.raises(ValueError, match="shared objects"):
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
