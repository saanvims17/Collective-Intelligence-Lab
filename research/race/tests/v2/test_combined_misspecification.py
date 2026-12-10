"""Tests for the M6.4 combined misspecification factorial experiment."""

import pytest

from race.v2.combined_misspecification import (
    METHODS,
    run_combined_misspecification,
)


def test_zero_misspecification_matches_oracle_for_all_four_methods():
    result = run_combined_misspecification(
        joint_ab_values=(0.80, 0.85),
        completeness_targets=(0.73, 0.80),
        context_logit_shifts=(0.0,),
        recompute_logit_shifts=(0.0,),
    )
    assert result["summary"]["scenario_count"] == 4
    assert result["methodology"]["plan_evaluations"] == 4 * 4 * 8
    for row in result["results"]:
        oracle = row["oracle_joint"]
        for method in METHODS:
            outcome = row[method]
            assert outcome["planner_status"] == oracle["planner_status"]
            assert outcome["selected_actions"] == oracle["selected_actions"]
            assert outcome["reference_feasible"] == oracle["reference_feasible"]
            if outcome["planner_status"] == "optimal":
                assert outcome["planner_predicted_all_artifact_reliability"] == pytest.approx(
                    outcome["reference_all_artifact_reliability"]
                )
        assert row["cost_regret"] is not None
        assert row["joint_cost_interaction"] == pytest.approx(0.0)


def test_isolated_and_combined_error_models_are_distinct():
    result = run_combined_misspecification(
        joint_ab_values=(0.80,),
        completeness_targets=(0.73,),
        context_logit_shifts=(0.5,),
        recompute_logit_shifts=(-0.5,),
    )
    row = result["results"][0]
    assert row["planner_healthy_context_probability"] > 0.90
    assert row["planner_recompute_reliability"]["healthy"] < 0.99
    assert row["context_only"]["planner_predicted_all_artifact_reliability"] != (
        row["recompute_only"]["planner_predicted_all_artifact_reliability"]
    )
    assert row["joint_misspecified"]["planner_status"] in {"optimal", "infeasible"}


def test_reference_model_is_used_for_every_selected_plan_evaluation():
    result = run_combined_misspecification(
        joint_ab_values=(0.80,),
        completeness_targets=(0.73,),
        context_logit_shifts=(0.5,),
        recompute_logit_shifts=(0.5,),
    )
    row = result["results"][0]
    for method in METHODS:
        outcome = row[method]
        if outcome["planner_status"] == "optimal":
            assert outcome["reference_all_artifact_reliability"] is not None
            assert outcome["reference_feasible"] is (
                outcome["reference_all_artifact_reliability"] >= 0.73
            )
        else:
            assert outcome["selected_actions"] is None
            assert outcome["reference_feasible"] is None


def test_default_factorial_grid_has_expected_size_and_plan_count():
    result = run_combined_misspecification()
    assert result["summary"]["scenario_count"] == 5775
    assert result["methodology"]["plan_evaluations"] == 184800
    assert result["methodology"]["monte_carlo"] is False
    assert set(result["summary"]["by_method"]) == set(METHODS)
    assert len(result["summary"]["by_shift_pair"]) == 25
    assert {
        cell["scenario_count"]
        for cell in result["summary"]["by_shift_pair"].values()
    } == {231}


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"context_logit_shifts": (True,)}, TypeError),
        ({"recompute_logit_shifts": (False,)}, TypeError),
        ({"joint_ab_values": (1.01,)}, ValueError),
        ({"completeness_targets": (-0.1,)}, ValueError),
        ({"context_logit_shifts": (float("nan"),)}, ValueError),
        ({"recompute_logit_shifts": (float("inf"),)}, ValueError),
    ],
)
def test_invalid_factorial_grids_are_rejected(kwargs, error):
    with pytest.raises(error):
        run_combined_misspecification(**kwargs)


def test_scenario_identifiers_are_unique_for_close_custom_grid_values():
    result = run_combined_misspecification(
        joint_ab_values=(0.80, 0.8001),
        completeness_targets=(0.70,),
        context_logit_shifts=(0.10, 0.1001),
        recompute_logit_shifts=(0.20,),
    )
    identifiers = [row["scenario_id"] for row in result["results"]]
    assert len(identifiers) == 4
    assert len(set(identifiers)) == len(identifiers)


def test_cost_interaction_is_undefined_when_any_method_is_not_reference_feasible():
    result = run_combined_misspecification(
        joint_ab_values=(0.80,),
        completeness_targets=(0.99,),
        context_logit_shifts=(0.0,),
        recompute_logit_shifts=(0.0,),
    )
    row = result["results"][0]
    assert row["all_methods_reference_feasible"] is False
    assert row["cost_regret"] is None
    assert row["joint_cost_interaction"] is None
