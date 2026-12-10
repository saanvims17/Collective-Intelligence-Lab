"""Tests for the combined initial-integrity/dependency/context experiment."""

import pytest

from race.v2.dependency_context_sensitivity import (
    ARTIFACT_IDS,
    _model_components,
    run_dependency_context_sensitivity,
)
from race.v2.probability_models import JointIntegrityBelief
from race.v2.transition_engine import RecoveryAction, RecoveryPlan, exact_transition


def test_initial_belief_preserves_marginals_and_joint_ab_probability():
    belief, *_ = _model_components(0.90, 0.90, 0.90, 0.85, 0.75)

    assert belief.marginal_validity("A") == pytest.approx(0.90)
    assert belief.marginal_validity("B") == pytest.approx(0.90)
    assert belief.marginal_validity("C") == pytest.approx(0.90)
    assert belief.probability_all_valid(("A", "B")) == pytest.approx(0.85)
    assert belief.probability_all_valid() == pytest.approx(0.765)


def test_shared_context_and_dependency_chain_are_combined_in_exact_transition():
    belief, context, graph, reliability, costs, targets = _model_components(
        0.90, 0.90, 0.90, 0.80, 0.87
    )
    plan = RecoveryPlan({
        "A": RecoveryAction.RECOMPUTE,
        "B": RecoveryAction.RECOMPUTE,
        "C": RecoveryAction.RECOMPUTE,
    })
    final = exact_transition(belief, context, graph, plan, reliability)

    # One shared context is drawn for the entire chain:
    # .9 * .99**3 + .1 * .20**3.
    assert final.probability_all_valid() == pytest.approx(0.8740691)
    # This differs from independently resampling context per recomputation.
    assert final.probability_all_valid() != pytest.approx(
        (0.90 * 0.99 + 0.10 * 0.20) ** 3
    )


def test_invalid_upstream_prerequisite_blocks_downstream_recomputation():
    belief = JointIntegrityBelief(
        ARTIFACT_IDS, {(False, False, False): 1.0}
    )
    _, context, graph, reliability, _, _ = _model_components(
        0.90, 0.90, 0.90, 0.80, 0.70
    )
    plan = RecoveryPlan({
        "A": RecoveryAction.PRESERVE,
        "B": RecoveryAction.RECOMPUTE,
        "C": RecoveryAction.RECOMPUTE,
    })
    final = exact_transition(belief, context, graph, plan, reliability)

    assert final.probability_all_valid() == 0.0
    assert final.marginal_validity("B") == 0.0
    assert final.marginal_validity("C") == 0.0


def test_joint_and_independent_planners_disagree_at_false_feasible_point():
    result = run_dependency_context_sensitivity(
        joint_ab_values=(0.80,), completeness_targets=(0.73,)
    )
    row = result["results"][0]

    assert row["joint_stochastic_race"]["selected_actions"] == {
        "A": "preserve", "B": "recompute", "C": "preserve"
    }
    assert row["independent_integrity"]["selected_actions"] == {
        "A": "preserve", "B": "preserve", "C": "recompute"
    }
    assert row["independent_integrity"]["planner_predicted_all_artifact_reliability"] == pytest.approx(
        0.73791
    )
    assert row["independent_integrity"]["reference_all_artifact_reliability"] == pytest.approx(
        0.7288
    )
    assert row["independent_false_feasible"] is True
    assert row["joint_stochastic_race"]["reference_feasible"] is True


def test_joint_belief_avoids_unnecessary_recomputation_at_high_joint_validity():
    result = run_dependency_context_sensitivity(
        joint_ab_values=(0.90,), completeness_targets=(0.80,)
    )
    row = result["results"][0]

    assert row["joint_stochastic_race"]["selected_actions"] == {
        "A": "preserve", "B": "preserve", "C": "preserve"
    }
    assert row["independent_integrity"]["selected_actions"] == {
        "A": "recompute", "B": "recompute", "C": "recompute"
    }
    assert row["paired_cost_difference_independent_minus_race"] == pytest.approx(3.2)


def test_default_grid_is_complete_exact_and_reproducible():
    first = run_dependency_context_sensitivity()
    second = run_dependency_context_sensitivity()

    assert first == second
    assert first["summary"]["scenario_count"] == 231
    assert first["methodology"]["monte_carlo"] is False
    assert first["methodology"]["dependency_edges"] == [["A", "B"], ["B", "C"]]
    assert first["summary"]["decision_disagreement_count"] > 0
    assert first["summary"]["independent_false_feasible_count"] > 0

def test_infeasible_planner_has_no_selected_plan_reference_feasibility():
    result = run_dependency_context_sensitivity(
        joint_ab_values=(0.80,), completeness_targets=(0.90,)
    )
    row = result["results"][0]

    assert row["joint_stochastic_race"]["planner_status"] == "infeasible"
    assert row["joint_stochastic_race"]["selected_actions"] is None
    assert row["joint_stochastic_race"]["reference_feasible"] is None
    assert row["independent_integrity"]["planner_status"] == "infeasible"
    assert row["independent_integrity"]["reference_feasible"] is None
    assert row["independent_false_feasible"] is False
    assert row["independent_false_infeasible"] is False
