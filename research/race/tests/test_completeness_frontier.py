from __future__ import annotations

import pytest

from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.completeness_frontier import (
    compute_pareto_frontier,
    run_completeness_frontier,
    summarize_completeness_frontier,
)

def _scenarios():
    return generate_benchmark_dataset(
        seeds=(51, 52, 53, 54),
        max_faults_per_scenario=1,
        include_clean_control=True,
        split_seed=17,
    ).scenarios


def test_completeness_frontier_runs_paired_conditions_and_keeps_metrics_separate():
    scenarios = _scenarios()
    rows = run_completeness_frontier(
        scenarios,
        objective_targets=(0.90,),
        completeness_targets=(0.0, 0.90, 1.0),
    )
    assert len(rows) == len(scenarios) * 3 * 3
    assert {row.scope_id for row in rows} == {
        "TASK_ONLY", "CRITICAL_SCOPE", "FULL_RESTORATION"
    }
    assert all(row.feasible for row in rows)
    assert all(row.predicted_objective_reliability >= 0.90 for row in rows)
    assert all(row.predicted_all_artifact_reliability + 1e-12 >= row.completeness_target for row in rows)
    assert all(row.objective_reliability_margin >= -1e-12 for row in rows)
    assert all(row.completeness_reliability_margin >= -1e-12 for row in rows)


def test_completeness_frontier_summary_and_pareto_points_are_grounded():
    rows = run_completeness_frontier(
        _scenarios(),
        objective_targets=(0.90,),
        completeness_targets=(0.0, 0.75, 0.99),
    )
    summaries = summarize_completeness_frontier(rows)
    assert len(summaries) == 9
    assert all(item["scenario_count"] == len(_scenarios()) for item in summaries)
    assert all(item["feasible_count"] == len(_scenarios()) for item in summaries)
    frontier = compute_pareto_frontier(summaries)
    assert frontier
    assert all(item["mean_cost"] is not None for item in frontier)
    assert all(item["mean_predicted_all_artifact_reliability"] is not None for item in frontier)


def test_completeness_frontier_rejects_invalid_targets():
    with pytest.raises(ValueError, match="objective_targets"):
        run_completeness_frontier(_scenarios(), objective_targets=(0.0,))
    with pytest.raises(ValueError, match="completeness_targets"):
        run_completeness_frontier(_scenarios(), completeness_targets=(-0.1,))
    with pytest.raises(ValueError, match="unique"):
        run_completeness_frontier(_scenarios(), completeness_targets=(0.5, 0.5))

def test_pareto_frontier_is_conditioned_on_objective_and_scope():
    summaries = [
        {
            "objective_target": 0.95,
            "scope_id": "TASK_ONLY",
            "completeness_target": 0.25,
            "mean_cost": 8.0,
            "mean_predicted_all_artifact_reliability": 0.90,
            "feasibility_rate": 1.0,
        },
        {
            "objective_target": 0.95,
            "scope_id": "TASK_ONLY",
            "completeness_target": 0.50,
            "mean_cost": 9.0,
            "mean_predicted_all_artifact_reliability": 0.99,
            "feasibility_rate": 1.0,
        },
        {
            "objective_target": 0.99,
            "scope_id": "TASK_ONLY",
            "completeness_target": 0.25,
            "mean_cost": 7.0,
            "mean_predicted_all_artifact_reliability": 0.95,
            "feasibility_rate": 1.0,
        },
    ]

    frontier = compute_pareto_frontier(summaries)

    assert len(frontier) == 3


def test_pareto_frontier_removes_dominated_points_but_retains_equivalents():
    summaries = [
        {
            "objective_target": 0.95,
            "scope_id": "TASK_ONLY",
            "completeness_target": 0.05,
            "mean_cost": 10.0,
            "mean_predicted_all_artifact_reliability": 0.80,
            "feasibility_rate": 1.0,
        },
        {
            "objective_target": 0.95,
            "scope_id": "TASK_ONLY",
            "completeness_target": 0.25,
            "mean_cost": 8.0,
            "mean_predicted_all_artifact_reliability": 0.95,
            "feasibility_rate": 1.0,
        },
        {
            "objective_target": 0.95,
            "scope_id": "TASK_ONLY",
            "completeness_target": 0.50,
            "mean_cost": 8.0,
            "mean_predicted_all_artifact_reliability": 0.95,
            "feasibility_rate": 1.0,
        },
    ]

    frontier = compute_pareto_frontier(summaries)

    assert len(frontier) == 2
    assert {row["completeness_target"] for row in frontier} == {0.25, 0.50}