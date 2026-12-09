from __future__ import annotations

import pytest

from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.objective_scope import (
    CRITICAL_SCOPE_ARTIFACTS,
    FULL_RESTORATION_ARTIFACTS,
    OBJECTIVE_SCOPE_CONFIGS,
    TASK_ONLY_ARTIFACTS,
    compare_objective_scopes,
    run_objective_scope_experiment,
    summarize_objective_scopes,
)
from race.faults.models import FaultType


def _scenarios():
    dataset = generate_benchmark_dataset(
        seeds=(31, 32, 33),
        fault_types=(FaultType.REQUIREMENTS_CORRUPTION,),
        max_faults_per_scenario=1,
        include_clean_control=True,
        split_seed=7,
    )
    return dataset.scenarios


def test_three_predeclared_objective_scopes_have_expected_artifact_sets():
    assert OBJECTIVE_SCOPE_CONFIGS == {
        "TASK_ONLY": TASK_ONLY_ARTIFACTS,
        "CRITICAL_SCOPE": CRITICAL_SCOPE_ARTIFACTS,
        "FULL_RESTORATION": FULL_RESTORATION_ARTIFACTS,
    }
    assert len(TASK_ONLY_ARTIFACTS) == 1
    assert len(CRITICAL_SCOPE_ARTIFACTS) == 8
    assert len(FULL_RESTORATION_ARTIFACTS) == 10


def test_all_objective_conditions_use_identical_scenario_and_replicate_keys():
    scenarios = _scenarios()
    records = run_objective_scope_experiment(scenarios)
    expected = {
        (scenario.scenario_id, "rep-0")
        for scenario in scenarios
    }
    for scope_id in OBJECTIVE_SCOPE_CONFIGS:
        scoped = [item for item in records if item.scope_id == scope_id]
        observed = {
            (item.execution.run.task_id, item.execution.run.replicate_id)
            for item in scoped
        }
        assert observed == expected
        assert len(scoped) == len(scenarios)
        assert all(
            item.execution.run.required_artifact_ids == ("final_result",)
            for item in scoped
        )


def test_objective_scope_changes_do_not_change_task_success_definition():
    records = run_objective_scope_experiment(_scenarios())
    for task_id, replicate_id in {
        (item.execution.run.task_id, item.execution.run.replicate_id)
        for item in records
    }:
        matched = [
            item.execution.run
            for item in records
            if (
                item.execution.run.task_id,
                item.execution.run.replicate_id,
            ) == (task_id, replicate_id)
        ]
        assert len(matched) == 3
        assert all(run.required_artifact_ids == matched[0].required_artifact_ids for run in matched)
        assert matched[0].required_artifact_ids == ("final_result",)
        # Outcomes may differ; the canonical event is always final_result validity.
        for run in matched:
            outcomes = {item.artifact_id: item.finally_valid for item in run.artifact_outcomes}
            expected_task_success = all(
                outcomes[artifact_id] for artifact_id in run.required_artifact_ids
            )
            assert run.task_success is expected_task_success


def test_summaries_keep_task_objective_and_all_artifact_success_separate():
    records = run_objective_scope_experiment(_scenarios())
    summaries = summarize_objective_scopes(records)
    assert {item.scope_id for item in summaries} == set(OBJECTIVE_SCOPE_CONFIGS)
    for summary in summaries:
        assert summary.run_count == len(_scenarios())
        assert 0.0 <= summary.task_success_rate <= 1.0
        assert 0.0 <= summary.objective_success_rate <= 1.0
        assert 0.0 <= summary.all_artifact_success_rate <= 1.0


def test_pairwise_comparison_requires_exact_matched_executions():
    records = run_objective_scope_experiment(_scenarios())
    comparison = compare_objective_scopes(
        records,
        baseline_scope_id="TASK_ONLY",
        candidate_scope_id="CRITICAL_SCOPE",
        bootstrap_replicates=100,
        seed=19,
    )
    assert comparison.matched_execution_count == len(_scenarios())
    assert comparison.task_success_bootstrap.group_count == 3
    assert comparison.total_cost_bootstrap.group_count == 3


def test_pairwise_comparison_rejects_unmatched_scope_records():
    records = run_objective_scope_experiment(_scenarios())
    first_scenario_id = _scenarios()[0].scenario_id
    filtered = tuple(
        item for item in records
        if not (
            item.scope_id == "FULL_RESTORATION"
            and item.execution.run.task_id == first_scenario_id
        )
    )
    with pytest.raises(ValueError, match="identical matched"):
        compare_objective_scopes(
            filtered,
            baseline_scope_id="TASK_ONLY",
            candidate_scope_id="FULL_RESTORATION",
            bootstrap_replicates=100,
        )


def test_pairwise_comparison_rejects_equivalent_scope_names():
    records = run_objective_scope_experiment(_scenarios())
    with pytest.raises(ValueError, match="must differ"):
        compare_objective_scopes(
            records,
            baseline_scope_id="TASK_ONLY",
            candidate_scope_id="TASK_ONLY",
            bootstrap_replicates=100,
        )
