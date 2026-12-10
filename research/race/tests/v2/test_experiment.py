"""Contract tests for paired RACE v2 experiment evaluation."""

from dataclasses import replace

import pytest

from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets
from race.v2.experiment import RecoveryScenario, run_paired_experiment
from race.v2.probability_models import (
    ExecutionContextState,
    JointIntegrityBelief,
    SharedExecutionContext,
)
from race.v2.transition_engine import DependencyGraph, RecomputeReliability


def _scenario(*, observed=None, reference=None, group="g1"):
    ids = ("a", "final")
    observed = observed or JointIntegrityBelief(
        ids, {(True, True): 0.9, (False, False): 0.1}
    )
    return RecoveryScenario(
        scenario_id="scenario-001",
        group_id=group,
        observed_belief=observed,
        reference_belief=reference,
        graph=DependencyGraph({"a": (), "final": ("a",)}),
        execution_context=SharedExecutionContext((
            ExecutionContextState("healthy", 0.8),
            ExecutionContextState("degraded", 0.2),
        )),
        recompute_reliability=RecomputeReliability({
            "a": {"healthy": 0.99, "degraded": 0.99},
            "final": {"healthy": 0.99, "degraded": 0.99},
        }),
        cost_model=RecoveryCostModel(
            {"a": 0.0, "final": 0.0},
            {"a": 1.0, "final": 1.0},
        ),
        task_artifact_id="final",
        critical_artifact_ids=("a", "final"),
        targets=ReliabilityTargets(task=0.8, critical=0.7),
    )


def test_runner_returns_all_methods_and_separates_prediction_from_sampling():
    result = run_paired_experiment(
        [_scenario()],
        master_seed=17,
        samples_per_plan=250,
    )
    assert result["manifest"]["scenario_count"] == 1
    assert result["manifest"]["independent_group_count"] == 1
    assert set(result["method_summaries"]) == {
        "preserve_all",
        "recompute_all",
        "deterministic_threshold",
        "independent_integrity",
        "joint_stochastic_race",
    }
    record = next(
        item for item in result["scenario_results"]
        if item["method"] == "joint_stochastic_race"
    )
    assert set(record["planner_predicted_reliability"]) == {
        "task", "critical", "all_artifacts"
    }
    assert set(record["reference_predicted_reliability"]) == {
        "task", "critical", "all_artifacts"
    }
    assert len(result["scenario_manifest"]) == 1
    assert "evaluator_only" in result["scenario_manifest"][0]
    assert record["sampled_reference_outcomes"]["sample_count"] == 250
    assert "task_success_rate" in record["sampled_reference_outcomes"]
    assert "sampling_interpretation" in result["manifest"]


def test_runner_is_reproducible_for_same_seed_and_inputs():
    scenario = _scenario()
    first = run_paired_experiment(
        [scenario], master_seed=2026, samples_per_plan=100
    )
    second = run_paired_experiment(
        [scenario], master_seed=2026, samples_per_plan=100
    )
    assert first == second


def test_independent_baseline_is_evaluated_under_reference_joint_belief():
    ids = ("a", "final")
    observed = JointIntegrityBelief(
        ids,
        {
            (True, True): 0.9,
            (False, False): 0.1,
        },
    )
    reference = JointIntegrityBelief(
        ids,
        {
            (True, True): 0.8,
            (True, False): 0.1,
            (False, True): 0.1,
        },
    )
    scenario = replace(
        _scenario(observed=observed, reference=reference),
        targets=ReliabilityTargets(critical=0.85),
    )
    result = run_paired_experiment(
        [scenario],
        master_seed=9,
        samples_per_plan=100,
        methods=("independent_integrity",),
    )
    record = result["scenario_results"][0]
    assert record["selected_actions"] is not None
    # The plan is evaluated against reference belief, not the factorized
    # planning approximation. Its reliability is bounded by the reference
    # transition distribution and need not match the optimizer's proxy score.
    assert record["planner_predicted_reliability"]["critical"] >= 0.85
    assert record["reference_predicted_reliability"]["critical"] >= 0.85
    assert record["reference_feasible"] is True
    assert record["cost_regret"] == pytest.approx(1.0)


def test_runner_records_infeasible_optimizer_without_fabricating_a_plan():
    ids = ("final",)
    scenario = RecoveryScenario(
        scenario_id="impossible",
        group_id="g1",
        observed_belief=JointIntegrityBelief(ids, {(False,): 1.0}),
        graph=DependencyGraph({"final": ()}),
        execution_context=SharedExecutionContext((
            ExecutionContextState("normal", 1.0),
        )),
        recompute_reliability=RecomputeReliability({
            "final": {"normal": 0.5},
        }),
        cost_model=RecoveryCostModel({"final": 0.0}, {"final": 1.0}),
        task_artifact_id="final",
        critical_artifact_ids=("final",),
        targets=ReliabilityTargets(task=0.95),
    )
    result = run_paired_experiment(
        [scenario],
        master_seed=1,
        samples_per_plan=20,
        methods=("joint_stochastic_race",),
    )
    record = result["scenario_results"][0]
    assert record["planner_status"] == "infeasible"
    assert record["selected_actions"] is None
    assert record["predicted_reliability"] is None
    assert result["method_summaries"]["joint_stochastic_race"]["infeasible_plan_count"] == 1


def test_runner_requires_unique_scenario_ids_and_valid_sample_count():
    scenario = _scenario()
    with pytest.raises(ValueError, match="unique"):
        run_paired_experiment([scenario, scenario], master_seed=1)
    with pytest.raises(ValueError, match="at least 1"):
        run_paired_experiment([scenario], master_seed=1, samples_per_plan=0)
