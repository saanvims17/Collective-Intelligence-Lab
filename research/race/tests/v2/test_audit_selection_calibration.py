"""Tests for the M6.6-B.2 repeated audit-selection calibration runner."""
import math

import pytest

from race.v2.audit_selection_calibration import (
    AuditSelectionCalibrationConfig,
    AuditSelectionCalibrationScenario,
    default_audit_selection_calibration_scenarios,
    run_audit_selection_calibration,
)
from race.v2.trace_schema import AuditSelectionRegime


def _small_config():
    # The frozen test minimum is 20 replications and 30 independent groups.
    return AuditSelectionCalibrationConfig(
        master_seed=72031,
        replications_per_scenario=20,
        group_count=30,
        episodes_per_group=2,
        artifact_ids=("A",),
    )


def test_default_scenario_matrix_matches_frozen_seven_conditions():
    scenarios = default_audit_selection_calibration_scenarios()

    assert [scenario.scenario_id for scenario in scenarios] == [
        "U10", "U25", "U50", "COV1", "COV2", "POS1", "POS2"
    ]
    assert [scenario.regime for scenario in scenarios[:3]] == [
        AuditSelectionRegime.UNIFORM_RANDOM
    ] * 3
    assert [scenario.uniform_probability for scenario in scenarios[:3]] == [
        0.10, 0.25, 0.50
    ]
    assert [
        (scenario.selection_intercept, scenario.selection_slope)
        for scenario in scenarios[3:]
    ] == [(-0.3, 1.0), (-1.5, 3.0), (-4.0, 8.0), (-5.0, 10.0)]


@pytest.mark.parametrize(
    "kwargs",
    [
        {
            "scenario_id": "BAD_U",
            "regime": AuditSelectionRegime.UNIFORM_RANDOM,
            "uniform_probability": 0.0,
        },
        {
            "scenario_id": "BAD_COV",
            "regime": AuditSelectionRegime.COVARIATE_DEPENDENT,
            "selection_intercept": -1.0,
        },
    ],
)
def test_invalid_calibration_scenario_parameters_are_rejected(kwargs):
    with pytest.raises(ValueError):
        AuditSelectionCalibrationScenario(**kwargs)


@pytest.mark.parametrize(
    "scenario",
    [
        AuditSelectionCalibrationScenario(
            "TEST_U25",
            AuditSelectionRegime.UNIFORM_RANDOM,
            uniform_probability=0.25,
        ),
        AuditSelectionCalibrationScenario(
            "TEST_COV1",
            AuditSelectionRegime.COVARIATE_DEPENDENT,
            selection_intercept=-0.3,
            selection_slope=1.0,
        ),
    ],
)
def test_small_calibration_run_scores_both_estimands_and_retains_every_replication(
    scenario,
):
    result = run_audit_selection_calibration(_small_config(), (scenario,))

    assert len(result.replications) == 20
    assert result.validity_intercept == 1.5
    assert result.validity_risk_coefficient == -2.0
    assert result.group_validity_sd == 0.35
    assert all(row.failure_reason is None for row in result.replications)

    for replication in result.replications:
        assert len(replication.artifact_results) == 1
        artifact = replication.artifact_results[0]
        assert artifact.artifact_id == "A"
        assert artifact.frame_units == 60
        assert 0.0 <= artifact.finite_frame_target <= 1.0
        assert 0.0 < artifact.generator_oracle_target < 1.0
        assert artifact.audited_units > 0
        assert 0.0 < artifact.observed_selection_rate <= 1.0
        assert 0.0 < artifact.effective_sample_size <= artifact.audited_units
        assert artifact.inclusion_probability_min > 0.0
        assert artifact.inclusion_probability_min <= artifact.inclusion_probability_p01
        assert artifact.inclusion_probability_p01 <= artifact.inclusion_probability_median
        assert artifact.inclusion_probability_min <= artifact.inclusion_probability_mean
        assert artifact.inclusion_probability_mean <= artifact.inclusion_probability_max
        assert artifact.maximum_inverse_weight >= 1.0
        assert 0.0 <= artifact.fraction_inclusion_below_001 <= 1.0
        methods = {estimate.method for estimate in artifact.estimates}
        assert {"unweighted", "horvitz_thompson", "hajek"} <= methods
        for estimate in artifact.estimates:
            assert math.isfinite(estimate.point_estimate)
            if estimate.standard_error is not None:
                assert math.isfinite(estimate.standard_error)
                assert estimate.standard_error >= 0.0
            if estimate.interval_95 is not None:
                assert 0.0 <= estimate.interval_95[0] <= estimate.interval_95[1] <= 1.0


def test_probability_one_calibration_recovers_finite_frame_target_for_design_estimators():
    scenario = AuditSelectionCalibrationScenario(
        "TEST_U100",
        AuditSelectionRegime.UNIFORM_RANDOM,
        uniform_probability=1.0,
    )
    result = run_audit_selection_calibration(_small_config(), (scenario,))

    for replication in result.replications:
        artifact = replication.artifact_results[0]
        assert artifact.audited_units == artifact.frame_units
        for estimate in artifact.estimates:
            assert estimate.point_estimate == pytest.approx(artifact.finite_frame_target)
            if estimate.method == "unweighted":
                # The protocol intentionally assigns no design-based interval
                # to the unweighted baseline.
                assert estimate.standard_error is None
                assert estimate.interval_95 is None
            else:
                assert estimate.standard_error == pytest.approx(0.0)
                assert estimate.interval_95 == pytest.approx(
                    (artifact.finite_frame_target, artifact.finite_frame_target)
                )


def test_calibration_seed_derivation_and_numerical_results_are_reproducible():
    scenario = AuditSelectionCalibrationScenario(
        "TEST_U25",
        AuditSelectionRegime.UNIFORM_RANDOM,
        uniform_probability=0.25,
    )
    first = run_audit_selection_calibration(_small_config(), (scenario,))
    second = run_audit_selection_calibration(_small_config(), (scenario,))

    assert first.replications == second.replications


def test_b24_aggregation_reports_errors_coverage_and_unavailability():
    from race.v2.audit_selection_calibration import (
        audit_selection_calibration_to_json,
        summarize_audit_selection_calibration,
    )
    import json

    scenario = AuditSelectionCalibrationScenario(
        "TEST_U25",
        AuditSelectionRegime.UNIFORM_RANDOM,
        uniform_probability=0.25,
    )
    run = run_audit_selection_calibration(_small_config(), (scenario,))
    summary = summarize_audit_selection_calibration(run)

    assert len(summary.metrics) == 8  # 4 methods x 2 estimands
    assert len(summary.diagnostics) == 1

    def metric(method, estimand):
        return next(
            row for row in summary.metrics
            if row.method == method and row.estimand == estimand
        )

    ht_finite = metric("horvitz_thompson", "finite_frame")
    assert ht_finite.requested_replications == 20
    assert ht_finite.estimable_replications == 20
    assert ht_finite.unavailable_replications == 0
    assert ht_finite.simulation_failed_replications == 0
    assert ht_finite.mean_bias is not None
    assert ht_finite.monte_carlo_se_bias is not None
    assert ht_finite.rmse is not None
    assert ht_finite.mean_absolute_error is not None
    assert ht_finite.interval_coverage is not None
    assert ht_finite.interval_coverage_n == 20
    assert ht_finite.interval_coverage_wilson_95 is not None
    assert ht_finite.mean_interval_width is not None

    ht_oracle = metric("horvitz_thompson", "generator_oracle")
    assert ht_oracle.mean_bias is not None
    assert ht_oracle.interval_coverage is None
    assert ht_oracle.interval_coverage_n == 0
    assert ht_oracle.mean_interval_width is None

    unweighted = metric("unweighted", "finite_frame")
    assert unweighted.interval_coverage is None
    assert unweighted.interval_coverage_n == 0

    diagnostic = summary.diagnostics[0]
    assert diagnostic.successful_replications == 20
    assert diagnostic.simulation_failed_replications == 0
    assert diagnostic.mean_audited_units is not None
    assert diagnostic.mean_effective_sample_size is not None
    assert diagnostic.maximum_inverse_weight == pytest.approx(4.0)

    payload = audit_selection_calibration_to_json(run, summary)
    parsed = json.loads(payload)
    assert parsed["schema_version"] == "m66_b2_calibration_v1"
    assert len(parsed["replications"]) == 20
    assert len(parsed["aggregate"]["metrics"]) == 8
    assert audit_selection_calibration_to_json(run, summary) == payload


def test_b24_aggregation_counts_model_assisted_unavailability():
    from race.v2.audit_selection_calibration import (
        summarize_audit_selection_calibration,
    )

    scenario = AuditSelectionCalibrationScenario(
        "TEST_U10",
        AuditSelectionRegime.UNIFORM_RANDOM,
        uniform_probability=0.10,
    )
    config = AuditSelectionCalibrationConfig(
        master_seed=20261211,
        replications_per_scenario=20,
        group_count=30,
        episodes_per_group=2,
        artifact_ids=("A", "B", "C"),
    )
    run = run_audit_selection_calibration(config, (scenario,))
    summary = summarize_audit_selection_calibration(run)

    model_metrics = [
        row for row in summary.metrics
        if row.method == "cross_fitted_model_assisted"
    ]
    assert len(model_metrics) == 6
    assert all(row.requested_replications == 20 for row in model_metrics)
    assert all(
        row.unavailable_replications
        == row.simulation_failed_replications
        + (row.requested_replications - row.estimable_replications
           - row.simulation_failed_replications)
        for row in model_metrics
    )
    assert all(
        row.model_assisted_unavailable_replications >= 0
        for row in summary.diagnostics
    )
