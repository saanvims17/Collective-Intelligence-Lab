"""Tests for M6.3-B shared execution-context probability misspecification."""

import pytest

from race.v2.shared_context_misspecification import (
    DEFAULT_CONTEXT_LOGIT_SHIFTS,
    REFERENCE_CONTEXT_PROBABILITIES,
    _context_distribution,
    _shift_context_probability,
    run_shared_context_misspecification,
)


def test_context_logit_shift_identity_monotonicity_and_normalization():
    assert _shift_context_probability(0.90, 0.0) == pytest.approx(0.90)
    assert _shift_context_probability(0.90, 0.5) > 0.90
    assert _shift_context_probability(0.90, -0.5) < 0.90
    context = _context_distribution(0.5)
    assert sum(state.probability for state in context) == pytest.approx(1.0)
    assert context.probability("healthy") > REFERENCE_CONTEXT_PROBABILITIES["healthy"]


@pytest.mark.parametrize("shift", [True, float("nan"), float("inf")])
def test_context_logit_shift_rejects_invalid_values(shift):
    with pytest.raises((TypeError, ValueError)):
        _shift_context_probability(0.90, shift)


def test_zero_misspecification_matches_reference_oracle():
    result = run_shared_context_misspecification(
        joint_ab_values=(0.80, 0.85),
        completeness_targets=(0.73, 0.80, 0.90),
        logit_shifts=(0.0,),
    )
    assert result["summary"]["scenario_count"] == 6
    assert result["summary"]["decision_disagreement_count"] == 0
    assert result["summary"]["nominal_false_feasible_count"] == 0
    assert result["summary"]["nominal_false_infeasible_count"] == 0
    for row in result["results"]:
        nominal = row["nominal_joint_race"]
        oracle = row["oracle_joint"]
        assert nominal["planner_status"] == oracle["planner_status"]
        assert nominal["selected_actions"] == oracle["selected_actions"]
        if nominal["planner_status"] == "optimal":
            assert nominal["planner_predicted_all_artifact_reliability"] == pytest.approx(
                nominal["reference_all_artifact_reliability"]
            )
        else:
            assert nominal["planner_predicted_all_artifact_reliability"] is None
            assert nominal["reference_all_artifact_reliability"] is None


def test_optimistic_context_estimate_can_create_false_feasible_plan():
    result = run_shared_context_misspecification(
        joint_ab_values=(0.80,), completeness_targets=(0.73,), logit_shifts=(0.50,)
    )
    row = result["results"][0]
    nominal = row["nominal_joint_race"]
    assert nominal["selected_actions"] == {
        "A": "preserve", "B": "preserve", "C": "recompute"
    }
    assert nominal["planner_predicted_all_artifact_reliability"] >= 0.73
    assert nominal["reference_all_artifact_reliability"] == pytest.approx(0.7288)
    assert row["nominal_false_feasible"] is True
    assert row["oracle_joint"]["reference_feasible"] is True


def test_pessimistic_context_estimate_is_evaluated_under_reference_context():
    result = run_shared_context_misspecification(
        joint_ab_values=(0.80,), completeness_targets=(0.73,), logit_shifts=(-0.50,)
    )
    row = result["results"][0]
    assert row["planner_context_probabilities"]["healthy"] < 0.90
    assert row["nominal_joint_race"]["planner_predicted_all_artifact_reliability"] != pytest.approx(
        row["nominal_joint_race"]["reference_all_artifact_reliability"]
    )


def test_infeasible_plan_has_no_reference_feasibility_label():
    result = run_shared_context_misspecification(
        joint_ab_values=(0.80,), completeness_targets=(0.99,), logit_shifts=(0.0,)
    )
    row = result["results"][0]
    assert row["nominal_joint_race"]["planner_status"] == "infeasible"
    assert row["nominal_joint_race"]["selected_actions"] is None
    assert row["nominal_joint_race"]["reference_feasible"] is None


def test_default_grid_is_deterministic_and_complete():
    first = run_shared_context_misspecification()
    second = run_shared_context_misspecification()
    assert first == second
    assert first["summary"]["scenario_count"] == 1155
    assert first["methodology"]["context_logit_shifts"] == list(DEFAULT_CONTEXT_LOGIT_SHIFTS)
    assert first["methodology"]["monte_carlo"] is False

@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"joint_ab_values": (True,)}, TypeError),
        ({"completeness_targets": (False,)}, TypeError),
        ({"logit_shifts": (True,)}, TypeError),
        ({"joint_ab_values": (1.01,)}, ValueError),
        ({"completeness_targets": (-0.01,)}, ValueError),
        ({"logit_shifts": (float("nan"),)}, ValueError),
    ],
)
def test_parameter_grids_reject_invalid_raw_values(kwargs, error):
    with pytest.raises(error):
        run_shared_context_misspecification(**kwargs)


def test_scenario_ids_remain_unique_for_close_custom_grid_values():
    result = run_shared_context_misspecification(
        joint_ab_values=(0.80, 0.8001),
        completeness_targets=(0.70, 0.7001),
        logit_shifts=(0.10, 0.1001),
    )
    identifiers = [row["scenario_id"] for row in result["results"]]
    assert len(identifiers) == 8
    assert len(set(identifiers)) == len(identifiers)
