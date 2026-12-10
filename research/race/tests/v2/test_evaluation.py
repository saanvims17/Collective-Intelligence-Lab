"""Tests for RACE v2 reliability and cost evaluation."""

import pytest

from race.v2.evaluation import (
    RecoveryCostModel,
    ReliabilityTargets,
    evaluate_recovery,
)
from race.v2.probability_models import JointIntegrityBelief
from race.v2.transition_engine import RecoveryPlan


def _costs(ids, preserve=0.0, recompute=1.0):
    return RecoveryCostModel(
        {artifact_id: preserve for artifact_id in ids},
        {artifact_id: recompute for artifact_id in ids},
    )


def test_cf05_task_success_can_coexist_with_incomplete_artifact_state():
    belief = JointIntegrityBelief(
        ("final", "log"),
        {
            (True, False): 1.0,
        },
    )
    plan = RecoveryPlan({"final": "preserve", "log": "preserve"})
    result = evaluate_recovery(
        belief,
        plan,
        task_artifact_id="final",
        critical_artifact_ids=("final",),
        cost_model=_costs(("final", "log")),
        targets=ReliabilityTargets(task=1.0, critical=1.0),
    )
    assert result.task_reliability == pytest.approx(1.0)
    assert result.critical_reliability == pytest.approx(1.0)
    assert result.all_artifact_reliability == pytest.approx(0.0)
    assert result.feasible is True


def test_cf05_all_artifact_target_detects_incomplete_recovery():
    belief = JointIntegrityBelief(("final", "log"), {(True, False): 1.0})
    result = evaluate_recovery(
        belief,
        RecoveryPlan({"final": "preserve", "log": "preserve"}),
        task_artifact_id="final",
        critical_artifact_ids=("final",),
        cost_model=_costs(("final", "log")),
        targets=ReliabilityTargets(task=1.0, all_artifacts=0.95),
    )
    assert result.task_target_met is True
    assert result.all_artifact_target_met is False
    assert result.feasible is False


def test_cf06_action_cost_at_budget_is_feasible():
    belief = JointIntegrityBelief(("artifact",), {(True,): 0.99, (False,): 0.01})
    result = evaluate_recovery(
        belief,
        RecoveryPlan({"artifact": "recompute"}),
        task_artifact_id="artifact",
        critical_artifact_ids=("artifact",),
        cost_model=_costs(("artifact",), recompute=1.0),
        targets=ReliabilityTargets(task=0.95, action_budget=1.0),
    )
    assert result.direct_action_cost == pytest.approx(1.0)
    assert result.recompute_count == 1
    assert result.budget_met is True
    assert result.feasible is True


def test_action_budget_below_direct_cost_is_infeasible():
    belief = JointIntegrityBelief(("artifact",), {(True,): 1.0})
    result = evaluate_recovery(
        belief,
        RecoveryPlan({"artifact": "recompute"}),
        task_artifact_id="artifact",
        critical_artifact_ids=("artifact",),
        cost_model=_costs(("artifact",), recompute=1.0),
        targets=ReliabilityTargets(action_budget=0.99),
    )
    assert result.budget_met is False
    assert result.feasible is False


def test_critical_reliability_uses_joint_event_not_product_of_marginals():
    belief = JointIntegrityBelief(
        ("a", "b"),
        {(True, True): 0.9, (False, False): 0.1},
    )
    result = evaluate_recovery(
        belief,
        RecoveryPlan({"a": "preserve", "b": "preserve"}),
        task_artifact_id="a",
        critical_artifact_ids=("a", "b"),
        cost_model=_costs(("a", "b")),
    )
    assert result.critical_reliability == pytest.approx(0.9)
    assert result.critical_reliability != pytest.approx(
        belief.marginal_validity("a") * belief.marginal_validity("b")
    )


def test_evaluator_rejects_unknown_task_and_critical_artifacts():
    belief = JointIntegrityBelief(("a",), {(True,): 1.0})
    plan = RecoveryPlan({"a": "preserve"})
    costs = _costs(("a",))
    with pytest.raises(KeyError, match="task"):
        evaluate_recovery(
            belief, plan, task_artifact_id="missing",
            critical_artifact_ids=(), cost_model=costs
        )
    with pytest.raises(KeyError, match="critical"):
        evaluate_recovery(
            belief, plan, task_artifact_id="a",
            critical_artifact_ids=("missing",), cost_model=costs
        )


def test_cost_model_rejects_negative_or_nonfinite_costs():
    with pytest.raises(ValueError, match="non-negative"):
        RecoveryCostModel({"a": 0.0}, {"a": -1.0})
    with pytest.raises(ValueError, match="finite"):
        RecoveryCostModel({"a": 0.0}, {"a": float("inf")})


def test_targets_validate_probability_and_budget():
    with pytest.raises(ValueError):
        ReliabilityTargets(task=1.1)
    with pytest.raises(ValueError):
        ReliabilityTargets(action_budget=-0.1)
