from __future__ import annotations

import pytest

from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.recovery_runner import run_controlled_recovery
from race.faults.models import FaultType
from race.recovery.methods import RecoveryMethod
from race.recovery.planner import RecoveryAction
from race.recovery.strategies import (
    SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS,
    StrategyContext,
)
from race.recovery.conditioned_strategy import PosteriorConditionedRecoveryStrategy


def _scenarios():
    return generate_benchmark_dataset(
        seeds=(31, 32, 33, 34),
        fault_types=(FaultType.REQUIREMENTS_CORRUPTION, FaultType.CODE_GENERATION_DEFECT),
        max_faults_per_scenario=1,
        include_clean_control=True,
        split_seed=19,
    ).scenarios


def _context(scenario):
    return StrategyContext(
        task_id=f"opaque-task-{scenario.seed}",
        artifacts=scenario.record.agent_view,
        semantic_dependency_pairs=SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS,
        required_artifact_ids=("final_result",),
    )


def test_conditioned_policy_returns_one_decision_per_observed_artifact():
    scenario = next(item for item in _scenarios() if item.fault_types)
    result = PosteriorConditionedRecoveryStrategy().decide(_context(scenario))
    assert result.method == RecoveryMethod.CONDITIONED_RACE
    assert {item.artifact_id for item in result.decisions} == set(scenario.record.agent_view)
    assert len(result.decisions) == len(scenario.record.agent_view)
    assert result.assessment.calibrated is False
    assert sum(item.probability for item in result.assessment.joint_states) == pytest.approx(1.0)


def test_unmarked_payload_is_inconclusive_not_positive_evidence():
    scenario = next(item for item in _scenarios() if not item.fault_types)
    result = PosteriorConditionedRecoveryStrategy().decide(_context(scenario))
    assert all(
        not estimate.evidence_ids_used or estimate.probability_invalid < 0.01
        for estimate in result.assessment.artifact_estimates
    )
    assert all(
        "not a PASS" in note for note in result.notes if "Unmarked payloads" in note
    )


def test_clean_control_is_preserved_at_declared_reliability_target():
    scenario = next(item for item in _scenarios() if not item.fault_types)
    result = PosteriorConditionedRecoveryStrategy(reliability_target=0.90).decide(_context(scenario))
    assert result.predicted_plan_success_probability >= 0.90
    assert all(item.action == RecoveryAction.PRESERVE for item in result.decisions)


def test_strategy_enforces_and_reports_explicit_objective_scope():
    scenario = next(item for item in _scenarios() if not item.fault_types)
    objective = ("requirements", "retrieved_evidence")
    result = PosteriorConditionedRecoveryStrategy(
        reliability_target=0.95,
        objective_artifact_ids=objective,
    ).decide(_context(scenario))
    assert result.objective_artifact_ids == objective
    assert result.predicted_objective_success_probability >= 0.95
    assert result.objective_reliability_margin == pytest.approx(
        result.predicted_objective_success_probability - result.reliability_target
    )
    assert result.predicted_task_success_probability is not None
    assert result.predicted_all_artifact_success_probability is not None


def test_strategy_rejects_unknown_objective_artifact():
    scenario = next(item for item in _scenarios() if not item.fault_types)
    strategy = PosteriorConditionedRecoveryStrategy(
        objective_artifact_ids=("not-an-observed-artifact",)
    )
    with pytest.raises(ValueError, match="Objective artifact IDs"):
        strategy.decide(_context(scenario))


def test_detected_upstream_fault_recovers_chain_with_conservative_upstream_recomputation():
    scenario = next(
        item for item in _scenarios()
        if item.fault_types == (FaultType.REQUIREMENTS_CORRUPTION.value,)
    )
    result = PosteriorConditionedRecoveryStrategy().decide(_context(scenario))
    decisions = {item.artifact_id: item.action for item in result.decisions}
    assert decisions["requirements"] == RecoveryAction.RECOMPUTE
    assert decisions["plan"] == RecoveryAction.RECOMPUTE
    assert decisions["final_result"] == RecoveryAction.RECOMPUTE
    # A valid semantic parent may be preserved while its child is recomputed.
    assert decisions["retrieved_evidence"] == RecoveryAction.PRESERVE
    assert decisions["execution_state"] == RecoveryAction.PRESERVE
    assert result.predicted_task_success_probability >= result.reliability_target


def test_controlled_runner_adds_conditioned_method_and_records_prediction():
    scenarios = _scenarios()
    executions = run_controlled_recovery(
        scenarios,
        methods=(RecoveryMethod.CONDITIONED_RACE,),
    )
    assert len(executions) == len(scenarios)
    assert all(item.run.method == RecoveryMethod.CONDITIONED_RACE for item in executions)
    assert all(item.predicted_plan_success_probability is not None for item in executions)
    assert all(item.posterior_state_count > 0 for item in executions)
    assert all(item.recovery_model_version for item in executions)
    assert all(item.conditioned_model_parameters for item in executions)
    assert all(
        item.predicted_task_success_probability is not None
        and item.reliability_target is not None
        and item.predicted_task_success_probability >= item.reliability_target
        for item in executions
    )
    assert all(
        item.predicted_plan_success_probability
        == pytest.approx(item.predicted_all_artifact_success_probability)
        for item in executions
    )
    assert all(
        item.realized_plan_success == all(
            outcome.finally_valid for outcome in item.run.artifact_outcomes
        )
        for item in executions
    )


def test_objective_scope_experiment_runs_all_conditions_on_identical_scenarios():
    from race.experiments.objective_scope import (
        CRITICAL_SCOPE_ARTIFACTS,
        FULL_RESTORATION_ARTIFACTS,
        OBJECTIVE_SCOPE_CONFIGS,
        run_objective_scope_experiment,
        summarize_objective_scopes,
    )

    scenarios = _scenarios()
    records = run_objective_scope_experiment(scenarios, reliability_target=0.90)
    assert len(records) == len(scenarios) * 3
    assert set(item.scope_id for item in records) == {
        "TASK_ONLY", "CRITICAL_SCOPE", "FULL_RESTORATION"
    }
    assert all(item.execution.run.required_artifact_ids == ("final_result",) for item in records)
    assert all(
        item.execution.objective_artifact_ids == OBJECTIVE_SCOPE_CONFIGS[item.scope_id]
        for item in records
    )
    assert OBJECTIVE_SCOPE_CONFIGS["CRITICAL_SCOPE"] == CRITICAL_SCOPE_ARTIFACTS
    assert OBJECTIVE_SCOPE_CONFIGS["FULL_RESTORATION"] == FULL_RESTORATION_ARTIFACTS
    summaries = summarize_objective_scopes(records)
    assert len(summaries) == 3
    assert all(item.run_count == len(scenarios) for item in summaries)


def test_objective_scope_comparison_is_paired_and_keeps_task_definition_fixed():
    from race.experiments.objective_scope import (
        compare_objective_scopes,
        run_objective_scope_experiment,
    )

    scenarios = _scenarios()
    records = run_objective_scope_experiment(scenarios, reliability_target=0.90)
    comparison = compare_objective_scopes(
        records,
        baseline_scope_id="TASK_ONLY",
        candidate_scope_id="CRITICAL_SCOPE",
        bootstrap_replicates=100,
        seed=53,
    )
    assert comparison.matched_execution_count == len(scenarios)
    assert comparison.task_success_bootstrap.group_count >= 2
    assert comparison.all_artifact_success_bootstrap.group_count >= 2
    assert comparison.total_cost_bootstrap.group_count >= 2


def test_conditioned_runner_does_not_serialize_oracle_labels(tmp_path):
    scenarios = _scenarios()
    executions = run_controlled_recovery(
        scenarios[:1],
        methods=(RecoveryMethod.CONDITIONED_RACE,),
    )
    from race.experiments.recovery_runner import write_recovery_executions

    path = write_recovery_executions(executions, tmp_path / "conditioned")
    content = path.read_text(encoding="utf-8")
    assert '"oracle"' not in content
    assert '"predicted_plan_success_probability"' in content
    assert '"predicted_objective_success_probability"' in content
    assert '"objective_scope_id"' in content
    assert '"objective_artifact_ids"' in content
    assert '"realized_objective_success"' in content
    assert '"posterior_state_count"' in content
    assert '"recovery_model_version"' in content
    assert '"conditioned_model_parameters"' in content
    assert '"realized_plan_success"' in content


def test_conditioned_race_is_paired_against_existing_race_on_same_groups():
    from race.evaluation.recovery import compare_recovery_methods

    scenarios = _scenarios()
    executions = run_controlled_recovery(
        scenarios,
        methods=(RecoveryMethod.RACE, RecoveryMethod.CONDITIONED_RACE),
    )
    comparison = compare_recovery_methods(
        (item.run for item in executions),
        baseline_method=RecoveryMethod.RACE,
        candidate_method=RecoveryMethod.CONDITIONED_RACE,
        bootstrap_replicates=100,
        seed=41,
    )
    assert comparison.matched_execution_count == len(scenarios)
    assert comparison.candidate_method == RecoveryMethod.CONDITIONED_RACE.value


def test_runner_does_not_read_oracle_until_after_policy_returns(monkeypatch):
    from dataclasses import replace

    import race.experiments.recovery_runner as runner
    from race.recovery.strategies import build_recovery_strategy

    scenario = next(item for item in _scenarios() if item.fault_types)
    original_record = scenario.record
    state = {"decision_returned": False}

    class GuardedRecord:
        @property
        def agent_view(self):
            return original_record.agent_view

        @property
        def oracle(self):
            assert state["decision_returned"], "oracle accessed before policy decision"
            return original_record.oracle

    class GuardedStrategy:
        def decide(self, context):
            result = build_recovery_strategy(RecoveryMethod.RACE).decide(context)
            state["decision_returned"] = True
            return result

    monkeypatch.setattr(
        runner,
        "build_recovery_strategy",
        lambda *args, **kwargs: GuardedStrategy(),
    )
    guarded_scenario = replace(scenario, record=GuardedRecord())
    result = runner.run_controlled_recovery(
        (guarded_scenario,),
        methods=(RecoveryMethod.RACE,),
    )
    assert len(result) == 1
    assert state["decision_returned"] is True


def test_conditioned_model_uses_overridden_prior_in_posterior():
    scenario = next(item for item in _scenarios() if not item.fault_types)
    context = _context(scenario)
    default = PosteriorConditionedRecoveryStrategy().decide(context)
    lower = PosteriorConditionedRecoveryStrategy(
        prior_probability_valid=0.95
    ).decide(context)
    default_root = next(
        item for item in default.assessment.artifact_estimates
        if item.artifact_id == "requirements"
    )
    lower_root = next(
        item for item in lower.assessment.artifact_estimates
        if item.artifact_id == "requirements"
    )
    assert default_root.probability_valid == pytest.approx(0.999)
    assert lower_root.probability_valid == pytest.approx(0.95)



def test_controlled_runner_enforces_and_records_all_artifact_completeness_target(tmp_path):
    from race.experiments.recovery_runner import write_recovery_executions

    scenario = _scenarios()[0]
    executions = run_controlled_recovery(
        (scenario,),
        methods=(RecoveryMethod.CONDITIONED_RACE,),
        conditioned_strategy_kwargs={"minimum_all_artifact_reliability": 0.95},
    )
    execution = executions[0]
    assert execution.minimum_all_artifact_reliability == pytest.approx(0.95)
    assert execution.predicted_all_artifact_success_probability >= 0.95
    assert execution.all_artifact_reliability_margin >= -1e-12
    assert execution.conditioned_model_parameters["minimum_all_artifact_reliability"] == pytest.approx(0.95)
    path = write_recovery_executions(executions, tmp_path / "completeness")
    serialized = path.read_text(encoding="utf-8")
    assert '"minimum_all_artifact_reliability": 0.95' in serialized
    assert '"all_artifact_reliability_margin"' in serialized
