"""Tests for exact dependence/correlation sensitivity analysis."""

import pytest

from race.v2.correlation_sensitivity import (
    DEFAULT_COMPLETENESS_TARGETS,
    DEFAULT_JOINT_VALIDITY_VALUES,
    joint_belief_from_marginals,
    run_correlation_sensitivity,
)


def test_joint_belief_parameterization_preserves_requested_marginals():
    belief = joint_belief_from_marginals(0.90, 0.90, 0.85)

    assert belief.marginal_validity("A") == pytest.approx(0.90)
    assert belief.marginal_validity("B") == pytest.approx(0.90)
    assert belief.probability_all_valid() == pytest.approx(0.85)
    assert belief.state_probability((True, False)) == pytest.approx(0.05)
    assert belief.state_probability((False, True)) == pytest.approx(0.05)
    assert belief.state_probability((False, False)) == pytest.approx(0.05)


@pytest.mark.parametrize(
    "marginal_a,marginal_b,joint",
    [(0.9, 0.9, 0.79), (0.9, 0.9, 0.91), (0.2, 0.3, 0.21)],
)
def test_joint_belief_rejects_values_outside_frechet_bounds(marginal_a, marginal_b, joint):
    with pytest.raises(ValueError, match="Frechet"):
        joint_belief_from_marginals(marginal_a, marginal_b, joint)


def test_sensitivity_grid_compares_plans_under_original_joint_belief():
    result = run_correlation_sensitivity(
        joint_validity_values=(0.80, 0.90),
        completeness_targets=(0.805, 0.85),
    )
    assert result["summary"]["scenario_count"] == 4

    rows = {
        (row["joint_validity_probability"], row["completeness_target"]): row
        for row in result["results"]
    }
    # q=.90, gamma=.85: joint model preserves both; factorized model
    # recomputes one artifact, but both plans are feasible under the true joint.
    high_corr = rows[(0.90, 0.85)]
    assert high_corr["joint_stochastic_race"]["selected_actions"] == {
        "A": "preserve", "B": "preserve"
    }
    assert high_corr["independent_integrity"]["selected_actions"] != high_corr["joint_stochastic_race"]["selected_actions"]
    assert high_corr["paired_cost_difference_independent_minus_race"] == pytest.approx(1.0)
    assert high_corr["independent_integrity"]["reference_feasible"] is True

    # q=.80, gamma=.805: factorized planner preserves based on .81,
    # but that plan fails the evaluator's true .80 joint reliability.
    low_corr = rows[(0.80, 0.805)]
    assert low_corr["independent_integrity"]["planner_status"] == "optimal"
    assert low_corr["independent_integrity"]["reference_feasible"] is False
    assert low_corr["independent_false_feasible"] is True
    assert low_corr["joint_stochastic_race"]["reference_feasible"] is True


def test_default_grid_is_complete_and_reproducible():
    first = run_correlation_sensitivity()
    second = run_correlation_sensitivity()

    assert len(DEFAULT_JOINT_VALIDITY_VALUES) == 11
    assert len(DEFAULT_COMPLETENESS_TARGETS) == 16
    assert first == second
    assert first["summary"]["scenario_count"] == 176
    assert first["methodology"]["monte_carlo"] is False
    assert all(
        row["marginal_validity_A"] == pytest.approx(0.90)
        and row["marginal_validity_B"] == pytest.approx(0.90)
        for row in first["results"]
    )
