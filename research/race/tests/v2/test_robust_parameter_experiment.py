"""Tests for the exact M6.5-D robust-versus-nominal experiment."""

import pytest

from race.v2.robust_parameter_experiment import (
    METHODS,
    _estimated_point,
    _independent_point,
    _reference_point,
    run_robust_parameter_experiment,
)


def _small_run(**overrides):
    config = {
        "q_values": [0.85],
        "completeness_targets": [0.70],
        "q_biases": [0.0],
        "context_logit_shifts": [0.0],
        "recompute_logit_shifts": [0.0],
        "ambiguity_widths": [1.0],
    }
    config.update(overrides)
    return run_robust_parameter_experiment(**config)


def test_default_factorial_design_has_1215_scenarios():
    result = run_robust_parameter_experiment(
        q_values=[0.80, 0.85, 0.90],
        completeness_targets=[0.70, 0.75, 0.80, 0.85, 0.90],
        q_biases=[-0.02, 0.0, 0.02],
        context_logit_shifts=[-0.5, 0.0, 0.5],
        recompute_logit_shifts=[-0.5, 0.0, 0.5],
        ambiguity_widths=[0.5, 1.0, 1.5],
    )
    assert result["summary"]["scenario_count"] == 1215
    assert result["methodology"]["methods"] == list(METHODS)


def test_small_run_contains_all_methods_and_complete_plan_evaluation():
    result = _small_run()
    assert result["summary"]["scenario_count"] == 1
    row = result["results"][0]
    assert all(method in row for method in METHODS)
    assert result["methodology"]["plan_evaluations"] == 32
    assert row["oracle_joint"]["plans_evaluated"] == 8
    assert row["nominal_joint"]["plans_evaluated"] == 8
    assert row["nominal_independent"]["plans_evaluated"] == 8
    assert row["robust_joint"]["plans_evaluated"] == 8


def test_scenario_manifest_and_results_are_aligned():
    result = _small_run()
    assert len(result["scenario_manifest"]) == len(result["results"]) == 1
    assert result["scenario_manifest"][0]["scenario_id"] == result["results"][0]["scenario_id"]


def test_independent_approximation_uses_product_of_marginals():
    estimated = _estimated_point(0.85, 0.01, 0.2, -0.1)
    independent = _independent_point(estimated)
    assert independent.q == pytest.approx(0.81)
    assert independent.mu == estimated.mu
    assert independent.rho_a_healthy == estimated.rho_a_healthy


def test_reference_point_uses_declared_synthetic_parameters():
    point = _reference_point(0.85)
    assert point.q == 0.85
    assert point.mu == pytest.approx(0.90)
    assert point.rho_a_healthy == pytest.approx(0.99)
    assert point.rho_c_degraded == pytest.approx(0.20)


def test_covered_robust_plan_is_not_false_feasible():
    result = _small_run()
    row = result["results"][0]
    if row["true_parameter_covered"]:
        assert row["robust_joint"]["false_feasible"] is False


def test_robust_result_records_vertex_count_and_lower_bound():
    result = _small_run()
    robust = result["results"][0]["robust_joint"]
    assert robust["vertices_evaluated_per_plan"] <= 256
    if robust["planner_status"] == "optimal":
        assert robust["robust_lower_all_artifact_reliability"] is not None
        assert (
            robust["robust_lower_all_artifact_reliability"]
            <= robust["planner_predicted_all_artifact_reliability"] + 1e-12
        )


def test_all_methods_are_evaluated_against_same_reference_model():
    result = _small_run()
    row = result["results"][0]
    for method in METHODS:
        item = row[method]
        if item["selected_actions"] is not None:
            assert item["reference_all_artifact_reliability"] is not None
            assert item["reference_feasible"] == (
                item["reference_all_artifact_reliability"] + 1e-12 >= row["factors"]["gamma"]
            )


@pytest.mark.parametrize(
    "kwargs, error",
    [
        ({"q_values": [0.79]}, ValueError),
        ({"q_values": [0.85, 0.85]}, ValueError),
        ({"completeness_targets": [1.1]}, ValueError),
        ({"ambiguity_widths": [0.0]}, ValueError),
        ({"context_logit_shifts": [float("nan")]}, ValueError),
    ],
)
def test_invalid_factor_grids_are_rejected(kwargs, error):
    with pytest.raises(error):
        _small_run(**kwargs)


def test_result_explicitly_disclaims_statistical_coverage():
    result = _small_run()
    assert result["methodology"]["ambiguity_radii_are_confidence_intervals"] is False
    assert "true parameter point lies in the ambiguity set" in result["methodology"]["robust_guarantee_condition"]


def test_factor_index_scenario_ids_are_unique():
    result = run_robust_parameter_experiment(
        q_values=[0.80, 0.85],
        completeness_targets=[0.70, 0.80],
        q_biases=[-0.02, 0.02],
        context_logit_shifts=[0.0],
        recompute_logit_shifts=[0.0],
        ambiguity_widths=[1.0],
    )
    ids = [row["scenario_id"] for row in result["results"]]
    assert len(ids) == 8
    assert len(set(ids)) == len(ids)
