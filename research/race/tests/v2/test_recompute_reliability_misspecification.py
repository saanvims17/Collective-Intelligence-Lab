"""Tests for M6.3-A recomputation reliability misspecification."""

import pytest

from race.v2.recompute_reliability_misspecification import (
    DEFAULT_LOGIT_SHIFTS,
    REFERENCE_RECOMPUTE_BY_CONTEXT,
    _logit_shift,
    run_recompute_reliability_misspecification,
)


def test_logit_shift_is_identity_and_monotonic():
    assert _logit_shift(0.20, 0.0) == pytest.approx(0.20)
    assert _logit_shift(0.20, 0.5) > 0.20
    assert _logit_shift(0.20, -0.5) < 0.20
    assert 0.0 < _logit_shift(0.99, 1.0) < 1.0


@pytest.mark.parametrize("shift", [True, float("nan"), float("inf")])
def test_logit_shift_rejects_invalid_shift(shift):
    with pytest.raises((TypeError, ValueError)):
        _logit_shift(0.20, shift)


def test_zero_misspecification_matches_oracle_decisions_and_reliability():
    result = run_recompute_reliability_misspecification(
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
        assert nominal["selected_actions"] == oracle["selected_actions"]
        if nominal["planner_status"] == "optimal":
            assert nominal["planner_predicted_all_artifact_reliability"] == pytest.approx(
                nominal["reference_all_artifact_reliability"]
            )
        else:
            assert nominal["planner_predicted_all_artifact_reliability"] is None
            assert nominal["reference_all_artifact_reliability"] is None


def test_optimistic_reliability_estimate_can_create_false_feasible_plan():
    result = run_recompute_reliability_misspecification(
        joint_ab_values=(0.80,),
        completeness_targets=(0.73,),
        logit_shifts=(0.50,),
    )
    row = result["results"][0]

    assert row["nominal_joint_race"]["selected_actions"] == {
        "A": "preserve", "B": "preserve", "C": "recompute"
    }
    assert row["oracle_joint"]["selected_actions"] == {
        "A": "preserve", "B": "recompute", "C": "preserve"
    }
    assert row["nominal_joint_race"]["planner_predicted_all_artifact_reliability"] >= 0.73
    assert row["nominal_joint_race"]["reference_all_artifact_reliability"] == pytest.approx(
        0.7288
    )
    assert row["nominal_false_feasible"] is True
    assert row["oracle_joint"]["reference_feasible"] is True


def test_pessimistic_reliability_estimate_is_separated_from_reference_model():
    result = run_recompute_reliability_misspecification(
        joint_ab_values=(0.80,),
        completeness_targets=(0.73,),
        logit_shifts=(-0.50,),
    )
    row = result["results"][0]

    assert row["planner_recompute_reliability"]["healthy"] < REFERENCE_RECOMPUTE_BY_CONTEXT["healthy"]
    assert row["planner_recompute_reliability"]["degraded"] < REFERENCE_RECOMPUTE_BY_CONTEXT["degraded"]
    assert row["nominal_joint_race"]["planner_predicted_all_artifact_reliability"] != pytest.approx(
        row["nominal_joint_race"]["reference_all_artifact_reliability"]
    )


def test_default_grid_has_expected_size_and_is_reproducible():
    first = run_recompute_reliability_misspecification()
    second = run_recompute_reliability_misspecification()

    assert first == second
    assert first["summary"]["scenario_count"] == 1155
    assert first["methodology"]["logit_shifts"] == list(DEFAULT_LOGIT_SHIFTS)
    assert first["methodology"]["monte_carlo"] is False
    assert set(first["by_logit_shift"]) == {"-1.00", "-0.50", "+0.00", "+0.50", "+1.00"}
