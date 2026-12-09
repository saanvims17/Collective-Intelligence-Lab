from __future__ import annotations

import pytest

from race.evaluation.reliability import (
    _wilson_interval,
    evaluate_conditioned_reliability,
)
from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.recovery_runner import run_controlled_recovery
from race.experiments.recovery_sensitivity import (
    run_conditioned_sensitivity_grid,
    sensitivity_grid_summary,
)
from race.faults.models import FaultType
from race.recovery.methods import RecoveryMethod


def _scenarios():
    return generate_benchmark_dataset(
        seeds=(51, 52, 53, 54),
        fault_types=(
            FaultType.REQUIREMENTS_CORRUPTION,
            FaultType.CODE_GENERATION_DEFECT,
        ),
        max_faults_per_scenario=1,
        include_clean_control=True,
        split_seed=29,
    ).scenarios


def test_conditioned_reliability_report_scores_predictions_against_realized_plan():
    executions = run_controlled_recovery(
        _scenarios(),
        methods=(RecoveryMethod.CONDITIONED_RACE,),
    )
    report = evaluate_conditioned_reliability(executions)
    overall = report.overall
    assert report.execution_count == len(executions)
    assert overall.execution_count == len(executions)
    assert 0.0 <= overall.brier_score <= 1.0
    assert overall.log_loss >= 0.0
    assert 0.0 <= overall.realized_plan_success_rate <= 1.0
    assert 0.0 <= overall.mean_predicted_plan_success <= 1.0
    assert 0.0 <= overall.mean_predicted_task_success <= 1.0
    assert 0.0 <= overall.realized_task_success_rate <= 1.0
    assert 0.0 <= overall.task_brier_score <= 1.0
    assert overall.target_eligible_count > 0
    assert overall.target_eligible_failures <= overall.target_eligible_count
    lower, upper = overall.target_eligible_failure_wilson_95
    assert 0.0 <= lower <= upper <= 1.0
    assert lower <= overall.target_eligible_failure_rate <= upper
    assert 0.0 <= overall.expected_calibration_error <= 1.0
    assert 0.0 <= overall.maximum_calibration_error <= 1.0
    assert len(overall.calibration_bins) == 10
    assert report.calibrated is False


def test_reliability_report_contains_clean_and_fault_type_slices():
    executions = run_controlled_recovery(
        _scenarios(),
        methods=(RecoveryMethod.CONDITIONED_RACE,),
    )
    report = evaluate_conditioned_reliability(executions)
    assert "clean_control" in report.by_fault_type
    assert FaultType.REQUIREMENTS_CORRUPTION.value in report.by_fault_type
    assert FaultType.CODE_GENERATION_DEFECT.value in report.by_fault_type
    assert all(
        item.execution_count > 0
        for item in report.by_fault_type.values()
    )


def test_reliability_report_measures_unnecessary_recomputation_and_false_preservation():
    executions = run_controlled_recovery(
        _scenarios(),
        methods=(RecoveryMethod.CONDITIONED_RACE,),
    )
    report = evaluate_conditioned_reliability(executions)
    assert 0.0 <= report.overall.unnecessary_recomputation_rate <= 1.0
    assert 0.0 <= report.overall.false_preservation_rate <= 1.0
    assert 0.0 <= report.overall.false_invalidation_rate <= 1.0
    assert report.overall.mean_total_cost >= 0.0


def test_reliability_report_rejects_non_conditioned_and_duplicate_runs():
    all_methods = run_controlled_recovery(
        _scenarios()[:1],
        methods=(RecoveryMethod.RACE,),
    )
    with pytest.raises(ValueError, match="conditioned_race"):
        evaluate_conditioned_reliability(all_methods)

    conditioned = run_controlled_recovery(
        _scenarios()[:1],
        methods=(RecoveryMethod.CONDITIONED_RACE,),
    )
    with pytest.raises(ValueError, match="Duplicate"):
        evaluate_conditioned_reliability(conditioned + conditioned)


def test_sensitivity_grid_reuses_identical_scenarios_across_priors_and_targets():
    scenarios = _scenarios()[:6]
    grid = run_conditioned_sensitivity_grid(
        scenarios,
        parameter_sets={
            "lower-prior": {"prior_probability_valid": 0.95},
            "default-prior": {"prior_probability_valid": 0.999},
        },
        reliability_targets=(0.80, 0.90),
    )
    assert len(grid) == 4
    assert all(len(item.executions) == len(scenarios) for item in grid)
    assert all(
        {run.run.task_id for run in item.executions}
        == {scenario.scenario_id for scenario in scenarios}
        for item in grid
    )
    summary = sensitivity_grid_summary(grid)
    assert len(summary) == 4
    assert all(item["execution_count"] == len(scenarios) for item in summary)
    lower_prior = next(item for item in grid if item.configuration_id == "lower-prior")
    default_prior = next(item for item in grid if item.configuration_id == "default-prior")
    assert all(
        execution.conditioned_model_parameters["prior_probability_valid"] == 0.95
        for execution in lower_prior.executions
    )
    assert all(
        execution.conditioned_model_parameters["prior_probability_valid"] == 0.999
        for execution in default_prior.executions
    )


def test_sensitivity_grid_rejects_unknown_parameters_and_duplicate_targets():
    scenarios = _scenarios()[:2]
    with pytest.raises(ValueError, match="Unknown parameters"):
        run_conditioned_sensitivity_grid(
            scenarios,
            parameter_sets={"bad": {"oracle_label": 1.0}},
        )
    with pytest.raises(ValueError, match="unique"):
        run_conditioned_sensitivity_grid(
            scenarios,
            parameter_sets={"default": {}},
            reliability_targets=(0.9, 0.9),
        )


def test_conditioned_strategy_rejects_invalid_model_probabilities():
    from race.recovery.conditioned_strategy import PosteriorConditionedRecoveryStrategy

    with pytest.raises(ValueError, match="prior_probability_valid"):
        PosteriorConditionedRecoveryStrategy(prior_probability_valid=1.0)
    with pytest.raises(ValueError, match="verifier sensitivity"):
        PosteriorConditionedRecoveryStrategy(verifier_sensitivity=1.0)
    with pytest.raises(ValueError, match="finite"):
        PosteriorConditionedRecoveryStrategy(propagated_failure=float("nan"))



def test_wilson_interval_preserves_exact_zero_and_full_success_boundaries():
    zero_success_lower, zero_success_upper = _wilson_interval(0, 12)
    full_success_lower, full_success_upper = _wilson_interval(12, 12)

    assert zero_success_lower == 0.0
    assert 0.0 < zero_success_upper < 1.0
    assert 0.0 < full_success_lower < 1.0
    assert full_success_upper == 1.0
    assert _wilson_interval(0, 0) == (0.0, 0.0)
