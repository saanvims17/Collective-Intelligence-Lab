"""Tests for the persisted RACE v2 counterfactual benchmark."""

import pytest

from race.v2.counterfactual_benchmark import (
    benchmark_artifacts,
    run_counterfactual_benchmark,
)


def _rows(result):
    return {
        (item["scenario_id"], item["method"]): item
        for item in result["scenario_results"]
    }


def test_counterfactual_benchmark_runs_complete_paired_matrix_and_passes_audit():
    result = run_counterfactual_benchmark(master_seed=71, samples_per_plan=100)

    assert result["manifest"]["scenario_count"] == 10
    assert result["manifest"]["independent_group_count"] == 8
    assert len(result["scenario_results"]) == 50
    assert result["integrity_report"]["passed"] is True
    assert all(result["integrity_report"]["checks"].values())
    assert len(result["integrity_report"]["content_sha256"]) == 64

    artifacts = benchmark_artifacts(result)
    assert set(artifacts) == {
        "raw_results.json",
        "scenario_manifest.json",
        "summary.json",
        "paired_comparisons.json",
        "integrity_report.json",
    }


def test_cf03_benchmark_preserves_shared_context_correlation_analytically():
    result = run_counterfactual_benchmark(master_seed=72, samples_per_plan=100)
    rows = _rows(result)

    recompute_all = rows[("CF-03-correlated-recovery", "recompute_all")]
    assert recompute_all["reference_predicted_reliability"]["all_artifacts"] == pytest.approx(0.88309)

    diagnostic = result["correlation_diagnostics"]["cf03"]
    assert diagnostic["shared_context_joint_success"] == pytest.approx(0.88309)
    assert diagnostic["independent_outcomes_joint_success_with_same_marginals"] == pytest.approx(0.811801)
    assert diagnostic["joint_success_difference"] > 0.07


def test_cf04_hidden_corruption_is_evaluated_against_reference_not_observed_belief():
    result = run_counterfactual_benchmark(master_seed=73, samples_per_plan=100)
    rows = _rows(result)
    race = rows[("CF-04-upstream-corruption", "joint_stochastic_race")]
    threshold = rows[("CF-04-upstream-corruption", "deterministic_threshold")]

    assert race["selected_actions"] == {
        "E": "recompute",
        "P": "recompute",
        "F": "recompute",
    }
    assert race["reference_feasible"] is True
    assert race["reference_predicted_reliability"]["task"] >= 0.95
    assert threshold["reference_feasible"] is False


def test_cf08_same_marginals_have_distinct_joint_integrity_outcomes():
    result = run_counterfactual_benchmark(master_seed=74, samples_per_plan=100)
    rows = _rows(result)

    correlated = rows[("CF-08-correlated-belief", "preserve_all")]
    independent = rows[("CF-08-independent-belief", "preserve_all")]
    assert correlated["reference_predicted_reliability"]["all_artifacts"] == pytest.approx(0.90)
    assert independent["reference_predicted_reliability"]["all_artifacts"] == pytest.approx(0.81)


def test_benchmark_is_reproducible_for_fixed_seed_and_sample_count():
    first = run_counterfactual_benchmark(master_seed=75, samples_per_plan=50)
    second = run_counterfactual_benchmark(master_seed=75, samples_per_plan=50)
    assert first == second


def test_paired_cost_comparisons_are_grouped_not_treated_as_independent_draws():
    result = run_counterfactual_benchmark(master_seed=76, samples_per_plan=50)
    comparisons = result["paired_comparisons_vs_joint_race"]

    assert set(comparisons) == {
        "preserve_all",
        "recompute_all",
        "deterministic_threshold",
        "independent_integrity",
        "joint_stochastic_race",
    }
    for method_result in comparisons.values():
        assert len(method_result["paired_scenario_records"]) == 10
        assert method_result["group_level_mean_cost_difference"]["group_count"] <= 8
