"""Tests for RACE v2 reference baselines."""

import pytest

from race.v2.baselines import (
    deterministic_threshold_recovery,
    independent_integrity_belief,
    optimize_independent_integrity_approximation,
    preserve_all,
    recompute_all,
)
from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets
from race.v2.probability_models import (
    ExecutionContextState,
    JointIntegrityBelief,
    SharedExecutionContext,
)
from race.v2.transition_engine import (
    DependencyGraph,
    RecomputeReliability,
    RecoveryAction,
)


def _graph():
    return DependencyGraph({"a": (), "b": ()})


def test_preserve_all_and_recompute_all_assign_every_artifact():
    graph = _graph()
    assert all(action is RecoveryAction.PRESERVE for action in preserve_all(graph).actions.values())
    assert all(action is RecoveryAction.RECOMPUTE for action in recompute_all(graph).actions.values())


def test_deterministic_threshold_uses_marginal_validity():
    graph = _graph()
    belief = JointIntegrityBelief(
        ("a", "b"),
        {(True, True): 0.4, (True, False): 0.5, (False, False): 0.1},
    )
    plan = deterministic_threshold_recovery(belief, graph, recompute_below=0.8)
    assert plan.actions["a"] is RecoveryAction.PRESERVE
    assert plan.actions["b"] is RecoveryAction.RECOMPUTE


def test_independent_integrity_approximation_preserves_marginals_but_changes_joint():
    correlated = JointIntegrityBelief(
        ("a", "b"),
        {(True, True): 0.9, (False, False): 0.1},
    )
    independent = independent_integrity_belief(correlated)
    assert independent.marginal_validity("a") == pytest.approx(0.9)
    assert independent.marginal_validity("b") == pytest.approx(0.9)
    assert independent.probability_all_valid() == pytest.approx(0.81)
    assert correlated.probability_all_valid() == pytest.approx(0.9)


def test_independent_optimizer_uses_factorized_belief_and_returns_plan():
    ids = ("a", "b")
    correlated = JointIntegrityBelief(ids, {(True, True): 0.9, (False, False): 0.1})
    context = SharedExecutionContext((ExecutionContextState("normal", 1.0),))
    reliability = RecomputeReliability({item: {"normal": 0.99} for item in ids})
    costs = RecoveryCostModel(
        {item: 0.0 for item in ids},
        {item: 1.0 for item in ids},
    )
    result = optimize_independent_integrity_approximation(
        correlated, context, _graph(), reliability,
        task_artifact_id="a", critical_artifact_ids=ids,
        cost_model=costs, targets=ReliabilityTargets(all_artifacts=0.85),
    )
    # Under the factorized approximation, preserve-all is below the target,
    # so the optimizer must select at least one recomputation.
    assert result.selected_plan is not None
    assert result.evaluation.all_artifact_reliability >= 0.85


def test_deterministic_baseline_rejects_invalid_threshold_and_mismatched_ids():
    with pytest.raises(ValueError, match="between 0 and 1"):
        deterministic_threshold_recovery(
            JointIntegrityBelief(("a",), {(True,): 1.0}),
            DependencyGraph({"a": ()}),
            recompute_below=1.5,
        )
    with pytest.raises(ValueError, match="same artifacts"):
        deterministic_threshold_recovery(
            JointIntegrityBelief(("a",), {(True,): 1.0}),
            DependencyGraph({"b": ()}),
        )
