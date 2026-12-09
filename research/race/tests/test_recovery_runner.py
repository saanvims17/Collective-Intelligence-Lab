from __future__ import annotations

import json

import pytest

from race.evaluation.recovery import RecoveryMethod, evaluate_recovery_runs, compare_recovery_methods
from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.workflow import build_synthetic_workflow
from race.experiments.recovery_runner import (
    run_controlled_recovery,
    write_recovery_executions,
)
from race.faults.models import FaultType
from race.recovery.planner import RecoveryAction
from race.recovery.strategies import (
    SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS,
    StrategyContext,
    build_recovery_strategy,
)


def _dataset():
    return generate_benchmark_dataset(
        seeds=(11, 12),
        fault_types=(FaultType.REQUIREMENTS_CORRUPTION,),
        max_faults_per_scenario=1,
        include_clean_control=True,
        split_seed=7,
    )


def test_six_baseline_strategies_return_one_action_for_every_agent_visible_artifact():
    scenario = next(
        item for item in _dataset().scenarios if item.fault_types
    )
    context = StrategyContext(
        task_id=f"synthetic-task-{scenario.seed:08d}",
        artifacts=scenario.record.agent_view,
        semantic_dependency_pairs=SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS,
    )
    for method in RecoveryMethod:
        if method == RecoveryMethod.CONDITIONED_RACE:
            continue
        result = build_recovery_strategy(method).decide(context)
        assert result.method == method
        assert {item.artifact_id for item in result.decisions} == set(context.artifacts)
        assert len(result.decisions) == len(context.artifacts)


def test_controlled_runner_emits_all_methods_for_identical_scenarios():
    dataset = _dataset()
    executions = run_controlled_recovery(dataset.scenarios)
    expected = len(dataset.scenarios) * len(RecoveryMethod)
    assert len(executions) == expected
    for scenario in dataset.scenarios:
        matched = [item for item in executions if item.run.task_id == scenario.scenario_id]
        assert {item.run.method for item in matched} == set(RecoveryMethod)
        assert {item.run.group_id for item in matched} == {scenario.group_id}


def test_race_repairs_semantically_affected_chain_and_preserves_unrelated_artifacts():
    scenario = next(
        item for item in _dataset().scenarios
        if item.fault_types == (FaultType.REQUIREMENTS_CORRUPTION.value,)
    )
    execution = next(
        item for item in run_controlled_recovery(
            (scenario,), methods=(RecoveryMethod.RACE,)
        )
    )
    decisions = {item.artifact_id: item.action for item in execution.decisions}
    assert decisions["requirements"] == RecoveryAction.RECOMPUTE
    assert decisions["final_result"] == RecoveryAction.RECOMPUTE
    assert decisions["retrieved_evidence"] == RecoveryAction.PRESERVE
    assert decisions["execution_state"] == RecoveryAction.PRESERVE
    assert execution.run.task_success is True


def test_independent_validity_does_not_repair_invalid_semantic_descendants():
    scenario = next(
        item for item in _dataset().scenarios
        if item.fault_types == (FaultType.REQUIREMENTS_CORRUPTION.value,)
    )
    execution = next(
        item for item in run_controlled_recovery(
            (scenario,), methods=(RecoveryMethod.INDEPENDENT_VALIDITY,)
        )
    )
    decisions = {item.artifact_id: item.action for item in execution.decisions}
    assert decisions["requirements"] == RecoveryAction.RECOMPUTE
    assert decisions["final_result"] == RecoveryAction.PRESERVE
    assert execution.run.task_success is False


def test_preserve_and_regenerate_baselines_have_expected_synthetic_outcomes():
    scenario = next(
        item for item in _dataset().scenarios
        if item.fault_types == (FaultType.REQUIREMENTS_CORRUPTION.value,)
    )
    executions = run_controlled_recovery(
        (scenario,),
        methods=(RecoveryMethod.PRESERVE_ALL, RecoveryMethod.REGENERATE_ALL),
    )
    by_method = {item.run.method: item.run for item in executions}
    assert by_method[RecoveryMethod.PRESERVE_ALL].task_success is False
    assert by_method[RecoveryMethod.REGENERATE_ALL].task_success is True


def test_clean_control_is_preserved_by_selective_strategies():
    scenario = next(item for item in _dataset().scenarios if not item.fault_types)
    executions = run_controlled_recovery(
        (scenario,),
        methods=(
            RecoveryMethod.INDEPENDENT_VALIDITY,
            RecoveryMethod.EXPECTED_LOSS,
            RecoveryMethod.RACE,
            RecoveryMethod.CONDITIONED_RACE,
        ),
    )
    for execution in executions:
        assert execution.run.task_success is True
        assert all(
            item.action == RecoveryAction.PRESERVE
            for item in execution.decisions
        )


def test_recovery_runner_records_costs_and_evaluator_outcomes():
    scenario = next(item for item in _dataset().scenarios if item.fault_types)
    executions = run_controlled_recovery(
        (scenario,), methods=(RecoveryMethod.RACE,)
    )
    run = executions[0].run
    assert run.cost.recomputation_cost > 0
    assert run.cost.tool_calls > 0
    assert len(run.artifact_outcomes) == len(scenario.record.agent_view)
    report = evaluate_recovery_runs((run,))
    assert report.method_summaries["race"].run_count == 1


def test_paired_method_comparison_uses_multiple_independent_scenario_groups():
    executions = run_controlled_recovery(_dataset().scenarios)
    result = compare_recovery_methods(
        (item.run for item in executions),
        baseline_method=RecoveryMethod.PRESERVE_ALL,
        candidate_method=RecoveryMethod.RACE,
        bootstrap_replicates=100,
        seed=23,
    )
    assert result.matched_execution_count == 4
    assert result.task_success_bootstrap.group_count == 2




def test_conditioned_runner_records_separate_posterior_transition_reliability():
    scenario = next(item for item in _dataset().scenarios if item.fault_types)
    execution = run_controlled_recovery(
        (scenario,), methods=(RecoveryMethod.CONDITIONED_RACE,)
    )[0]
    assert execution.predicted_plan_success_probability is not None
    assert execution.predicted_task_success_probability is not None
    assert execution.predicted_all_artifact_success_probability is not None
    assert execution.predicted_plan_success_probability == pytest.approx(
        execution.predicted_all_artifact_success_probability
    )
    assert execution.reliability_target == pytest.approx(0.90)
    assert "posterior-transition-exact" in execution.recovery_model_version
    assert execution.policy_version == "posterior-conditioned-race-0.3.0"


def test_recovery_execution_writer_creates_evaluator_side_json(tmp_path):
    executions = run_controlled_recovery(
        _dataset().scenarios[:1], methods=(RecoveryMethod.RACE,)
    )
    path = write_recovery_executions(executions, tmp_path / "records")
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert len(payload) == 1
    assert payload[0]["run"]["method"] == RecoveryMethod.RACE.value
    assert "oracle" not in payload[0]


def test_runner_rejects_duplicate_methods_and_replicates():
    dataset = _dataset()
    with pytest.raises(ValueError, match="methods must be unique"):
        run_controlled_recovery(
            dataset.scenarios[:1],
            methods=(RecoveryMethod.RACE, RecoveryMethod.RACE),
        )
    with pytest.raises(ValueError, match="replicate IDs must be unique"):
        run_controlled_recovery(
            dataset.scenarios[:1],
            replicate_ids=("rep-0", "rep-0"),
        )


def test_deterministic_runner_rejects_duplicate_replicate_experiments():
    with pytest.raises(ValueError, match="supports one replicate"):
        run_controlled_recovery(
            _dataset().scenarios[:1],
            methods=(RecoveryMethod.RACE,),
            replicate_ids=("rep-0", "rep-1"),
        )


def test_declared_task_semantics_match_the_synthetic_workflow_contract():
    workflow = build_synthetic_workflow(seed=99)
    expected = {
        (edge.prerequisite_id, edge.dependent_id)
        for edge in workflow.edges
        if edge.propagates_invalidity
    }
    assert set(SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS) == expected
