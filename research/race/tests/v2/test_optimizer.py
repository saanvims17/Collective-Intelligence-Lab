"""Counterfactual and contract tests for the exact RACE v2 optimizer."""

import pytest

from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets
from race.v2.optimizer import OptimizationStatus, optimize_recovery
from race.v2.probability_models import (
    ExecutionContextState,
    JointIntegrityBelief,
    SharedExecutionContext,
)
from race.v2.transition_engine import (
    DependencyGraph,
    RecoveryAction,
    RecomputeReliability,
)


def _context():
    return SharedExecutionContext((ExecutionContextState("normal", 1.0),))


def _reliability(ids, success=0.99):
    return RecomputeReliability({
        artifact_id: {"normal": success}
        for artifact_id in ids
    })


def _costs(ids, *, preserve=0.0, recompute=1.0):
    return RecoveryCostModel(
        {artifact_id: preserve for artifact_id in ids},
        {artifact_id: recompute for artifact_id in ids},
    )


def _run(belief, graph, reliability, *, task, critical, costs, targets, max_plans=1_000_000):
    return optimize_recovery(
        belief,
        _context(),
        graph,
        reliability,
        task_artifact_id=task,
        critical_artifact_ids=critical,
        cost_model=costs,
        targets=targets,
        max_plans=max_plans,
    )


def test_cf01_preserves_high_reliability_artifact_instead_of_risky_recompute():
    ids = ("final",)
    result = _run(
        JointIntegrityBelief(ids, {(True,): 0.99, (False,): 0.01}),
        DependencyGraph({"final": ()}),
        _reliability(ids, success=0.70),
        task="final",
        critical=("final",),
        costs=_costs(ids),
        targets=ReliabilityTargets(task=0.95),
    )
    assert result.status is OptimizationStatus.OPTIMAL
    assert result.selected_plan.actions["final"] is RecoveryAction.PRESERVE
    assert result.evaluation.task_reliability == pytest.approx(0.99)
    assert result.plans_evaluated == 2
    assert result.feasible_plan_count == 1


def test_cf02_recomputes_invalid_artifact_when_reliability_target_requires_it():
    ids = ("final",)
    result = _run(
        JointIntegrityBelief(ids, {(False,): 1.0}),
        DependencyGraph({"final": ()}),
        _reliability(ids, success=0.99),
        task="final",
        critical=("final",),
        costs=_costs(ids),
        targets=ReliabilityTargets(task=0.95),
    )
    assert result.status is OptimizationStatus.OPTIMAL
    assert result.selected_plan.actions["final"] is RecoveryAction.RECOMPUTE
    assert result.evaluation.task_reliability == pytest.approx(0.99)


def test_cf05_completeness_constraint_recovers_noncritical_log_only_when_required():
    ids = ("final", "log")
    graph = DependencyGraph({"final": (), "log": ()})
    belief = JointIntegrityBelief(ids, {(True, False): 1.0})
    reliability = _reliability(ids, success=1.0)
    task_only = _run(
        belief, graph, reliability,
        task="final", critical=("final",), costs=_costs(ids),
        targets=ReliabilityTargets(task=1.0),
    )
    complete = _run(
        belief, graph, reliability,
        task="final", critical=("final",), costs=_costs(ids),
        targets=ReliabilityTargets(task=1.0, all_artifacts=1.0),
    )
    assert task_only.selected_plan.actions["log"] is RecoveryAction.PRESERVE
    assert complete.selected_plan.actions["log"] is RecoveryAction.RECOMPUTE
    assert complete.evaluation.all_artifact_reliability == pytest.approx(1.0)


def test_cf06_respects_action_budget_and_selects_minimum_cost_feasible_plan():
    ids = ("a", "b")
    result = _run(
        JointIntegrityBelief(ids, {(False, False): 1.0}),
        DependencyGraph({"a": (), "b": ()}),
        _reliability(ids, success=0.99),
        task="a",
        critical=("a",),
        costs=_costs(ids),
        targets=ReliabilityTargets(task=0.95, action_budget=1.0),
    )
    assert result.status is OptimizationStatus.OPTIMAL
    assert result.selected_plan.actions["a"] is RecoveryAction.RECOMPUTE
    assert result.selected_plan.actions["b"] is RecoveryAction.PRESERVE
    assert result.evaluation.direct_action_cost == pytest.approx(1.0)


def test_cf07_returns_explicit_infeasible_when_no_plan_meets_reliability():
    ids = ("final",)
    result = _run(
        JointIntegrityBelief(ids, {(False,): 1.0}),
        DependencyGraph({"final": ()}),
        _reliability(ids, success=0.80),
        task="final",
        critical=("final",),
        costs=_costs(ids),
        targets=ReliabilityTargets(task=0.95),
    )
    assert result.status is OptimizationStatus.INFEASIBLE
    assert result.selected_plan is None
    assert result.evaluation is None
    assert result.plans_evaluated == 2
    assert result.feasible_plan_count == 0


def test_deterministic_tie_break_prefers_fewer_recomputations():
    ids = ("a",)
    result = _run(
        JointIntegrityBelief(ids, {(True,): 1.0}),
        DependencyGraph({"a": ()}),
        _reliability(ids, success=1.0),
        task="a",
        critical=(),
        costs=_costs(ids, preserve=1.0, recompute=1.0),
        targets=ReliabilityTargets(task=1.0),
    )
    assert result.selected_plan.actions["a"] is RecoveryAction.PRESERVE


def test_optimizer_rejects_incomplete_recompute_reliability_table():
    ids = ("a", "b")
    with pytest.raises(ValueError, match="cover every graph artifact"):
        _run(
            JointIntegrityBelief(ids, {(True, True): 1.0}),
            DependencyGraph({"a": (), "b": ()}),
            RecomputeReliability({"a": {"normal": 0.99}}),
            task="a",
            critical=(),
            costs=_costs(ids),
            targets=ReliabilityTargets(),
        )


def test_optimizer_rejects_missing_execution_context_probability():
    ids = ("a",)
    reliability = RecomputeReliability({"a": {"normal": 0.9, "degraded": 0.5}})
    with pytest.raises(ValueError, match="cover every execution context"):
        optimize_recovery(
            JointIntegrityBelief(ids, {(True,): 1.0}),
            SharedExecutionContext((ExecutionContextState("normal", 1.0),)),
            DependencyGraph({"a": ()}),
            reliability,
            task_artifact_id="a",
            critical_artifact_ids=(),
            cost_model=_costs(ids),
        )


def test_optimizer_enforces_exact_enumeration_limit():
    ids = ("a", "b", "c")
    with pytest.raises(ValueError, match="exceeding max_plans"):
        _run(
            JointIntegrityBelief(ids, {(True, True, True): 1.0}),
            DependencyGraph({item: () for item in ids}),
            _reliability(ids),
            task="a",
            critical=(),
            costs=_costs(ids),
            targets=ReliabilityTargets(),
            max_plans=4,
        )
