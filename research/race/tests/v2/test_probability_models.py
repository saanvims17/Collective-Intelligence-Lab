from __future__ import annotations

import pytest

from race.v2 import (
    ArtifactState,
    ExecutionContextState,
    JointIntegrityBelief,
    SharedExecutionContext,
)


def test_artifact_state_reads_values_in_declared_order() -> None:
    state = ArtifactState(("A", "B"), (True, False))
    assert state.is_valid("A") is True
    assert state.is_valid("B") is False
    assert state.all_valid() is False
    assert state.all_valid(("A",)) is True
    assert dict(state.as_mapping()) == {"A": True, "B": False}


def test_artifact_state_rejects_duplicate_ids() -> None:
    with pytest.raises(ValueError, match="unique"):
        ArtifactState(("A", "A"), (True, False))


def test_artifact_state_rejects_non_boolean_values() -> None:
    with pytest.raises(TypeError, match="bool"):
        ArtifactState(("A",), (1,))  # type: ignore[arg-type]


def test_artifact_state_rejects_unknown_id() -> None:
    with pytest.raises(KeyError, match="unknown artifact"):
        ArtifactState(("A",), (True,)).is_valid("B")


def test_joint_belief_preserves_correlated_distribution() -> None:
    belief = JointIntegrityBelief(
        ("A", "B"),
        {(True, True): 0.90, (False, False): 0.10},
    )
    assert belief.marginal_validity("A") == pytest.approx(0.90)
    assert belief.marginal_validity("B") == pytest.approx(0.90)
    assert belief.probability_all_valid() == pytest.approx(0.90)
    assert belief.state_probability((False, False)) == pytest.approx(0.10)


def test_equal_marginals_can_have_different_joint_probability() -> None:
    correlated = JointIntegrityBelief(
        ("A", "B"),
        {(True, True): 0.90, (False, False): 0.10},
    )
    independent = JointIntegrityBelief(
        ("A", "B"),
        {
            (True, True): 0.81,
            (True, False): 0.09,
            (False, True): 0.09,
            (False, False): 0.01,
        },
    )
    assert correlated.marginal_validity("A") == pytest.approx(0.90)
    assert independent.marginal_validity("A") == pytest.approx(0.90)
    assert correlated.marginal_validity("B") == pytest.approx(0.90)
    assert independent.marginal_validity("B") == pytest.approx(0.90)
    assert correlated.probability_all_valid() == pytest.approx(0.90)
    assert independent.probability_all_valid() == pytest.approx(0.81)


@pytest.mark.parametrize(
    "probabilities",
    [
        {},
        {(True,): 0.9},
        {(True,): -0.1, (False,): 1.1},
        {(True,): float("nan"), (False,): 0.0},
        {(True,): float("inf"), (False,): 0.0},
        {(True,): 0.8, (False,): 0.1},
    ],
)
def test_joint_belief_rejects_invalid_distributions(probabilities) -> None:
    with pytest.raises((TypeError, ValueError)):
        JointIntegrityBelief(("A",), probabilities)


def test_joint_belief_rejects_boolean_probability() -> None:
    with pytest.raises(TypeError):
        JointIntegrityBelief(("A",), {(True,): True, (False,): 0.0})


def test_joint_belief_is_immutable() -> None:
    belief = JointIntegrityBelief(("A",), {(True,): 1.0})
    with pytest.raises(TypeError):
        belief.probabilities[(False,)] = 0.0  # type: ignore[index]


def test_probability_of_uses_complete_state_predicate() -> None:
    belief = JointIntegrityBelief(
        ("A", "B"),
        {
            (True, True): 0.4,
            (True, False): 0.2,
            (False, True): 0.1,
            (False, False): 0.3,
        },
    )
    assert belief.probability_of(lambda state: state.is_valid("A")) == pytest.approx(
        0.6
    )
    assert belief.probability_of(
        lambda state: state.is_valid("A") and state.is_valid("B")
    ) == pytest.approx(0.4)


def test_execution_context_distribution_and_lookup() -> None:
    context = SharedExecutionContext(
        (
            ExecutionContextState("healthy", 0.9),
            ExecutionContextState("degraded", 0.1),
        )
    )
    assert context.probability("healthy") == pytest.approx(0.9)
    assert context.probability("degraded") == pytest.approx(0.1)
    assert sum(item.probability for item in context) == pytest.approx(1.0)


def test_execution_context_rejects_duplicate_names() -> None:
    with pytest.raises(ValueError, match="unique"):
        SharedExecutionContext(
            (
                ExecutionContextState("healthy", 0.5),
                ExecutionContextState("healthy", 0.5),
            )
        )


def test_execution_context_rejects_non_normalized_distribution() -> None:
    with pytest.raises(ValueError, match="sum to 1.0"):
        SharedExecutionContext(
            (
                ExecutionContextState("healthy", 0.8),
                ExecutionContextState("degraded", 0.1),
            )
        )


def test_execution_context_rejects_unknown_name() -> None:
    context = SharedExecutionContext((ExecutionContextState("healthy", 1.0),))
    with pytest.raises(KeyError, match="unknown execution context"):
        context.probability("degraded")
