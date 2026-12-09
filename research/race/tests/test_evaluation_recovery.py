from __future__ import annotations

import pytest

from race.evaluation.recovery import (
    ArtifactRecoveryOutcome,
    RecoveryCost,
    RecoveryMethod,
    RecoveryRun,
    compare_recovery_methods,
    evaluate_recovery_runs,
)
from race.recovery.planner import RecoveryAction


def make_run(
    task_id: str,
    group_id: str,
    method: RecoveryMethod,
    *,
    initially_valid: bool = True,
    finally_valid: bool = True,
    action: RecoveryAction = RecoveryAction.PRESERVE,
    cost: float = 1.0,
) -> RecoveryRun:
    return RecoveryRun(
        task_id=task_id,
        group_id=group_id,
        replicate_id="rep-0",
        method=method,
        fault_types=("code_generation_defect",),
        required_artifact_ids=("final_result",),
        artifact_outcomes=(
            ArtifactRecoveryOutcome(
                artifact_id="final_result",
                initially_valid=initially_valid,
                action=action,
                finally_valid=finally_valid,
            ),
        ),
        cost=RecoveryCost(llm_cost=cost, tool_calls=2, latency_seconds=0.5),
    )


def test_task_success_requires_all_required_artifacts_to_be_finally_valid():
    run = RecoveryRun(
        task_id="t1",
        group_id="g1",
        replicate_id="r0",
        method=RecoveryMethod.RACE,
        fault_types=(),
        required_artifact_ids=("schema", "final_result"),
        artifact_outcomes=(
            ArtifactRecoveryOutcome("schema", True, RecoveryAction.PRESERVE, True),
            ArtifactRecoveryOutcome("final_result", True, RecoveryAction.VERIFY, False),
        ),
        cost=RecoveryCost(),
    )
    assert run.task_success is False


def test_evaluator_reports_false_preservation_invalidation_and_preservation():
    runs = [
        RecoveryRun(
            task_id="t1",
            group_id="g1",
            replicate_id="r0",
            method=RecoveryMethod.RACE,
            fault_types=("schema_error",),
            required_artifact_ids=("good",),
            artifact_outcomes=(
                ArtifactRecoveryOutcome("good", True, RecoveryAction.PRESERVE, True),
                ArtifactRecoveryOutcome("bad_preserved", False, RecoveryAction.PRESERVE, False),
                ArtifactRecoveryOutcome("bad_recomputed", False, RecoveryAction.RECOMPUTE, True),
                ArtifactRecoveryOutcome("good_lost", True, RecoveryAction.RECOMPUTE, False),
            ),
            cost=RecoveryCost(
                llm_cost=1.0, tool_cost=2.0, compute_cost=0.5,
                verification_cost=0.25, recomputation_cost=0.75,
                llm_input_tokens=100, llm_output_tokens=50,
                model_calls=2, tool_calls=3, latency_seconds=4.0,
            ),
        )
    ]
    report = evaluate_recovery_runs(runs, cost_unit="USD")
    summary = report.method_summaries["race"]
    assert summary.task_success_rate == 1.0
    assert summary.false_preservation_rate == pytest.approx(0.5)
    assert summary.false_invalidation_rate == pytest.approx(0.5)
    assert summary.preservation_ratio == pytest.approx(0.5)
    assert summary.mean_total_cost == pytest.approx(4.5)
    assert summary.mean_llm_input_tokens == 100
    assert summary.mean_tool_calls == 3
    assert report.cost_unit == "USD"
    assert report.to_dict()["run_count"] == 1


def test_method_summary_aggregates_task_success_and_cost():
    runs = [
        make_run("t1", "g1", RecoveryMethod.PRESERVE_ALL, finally_valid=True, cost=2),
        make_run("t2", "g2", RecoveryMethod.PRESERVE_ALL, finally_valid=False, cost=4),
    ]
    summary = evaluate_recovery_runs(runs).method_summaries["preserve_all"]
    assert summary.run_count == 2
    assert summary.task_success_rate == 0.5
    assert summary.mean_total_cost == 3.0
    assert summary.median_total_cost == 3.0


def test_duplicate_method_execution_is_rejected():
    run = make_run("t1", "g1", RecoveryMethod.RACE)
    with pytest.raises(ValueError, match="only once"):
        evaluate_recovery_runs((run, run))


def test_required_artifact_outcome_must_exist():
    with pytest.raises(ValueError, match="lack outcomes"):
        RecoveryRun(
            task_id="t1",
            group_id="g1",
            replicate_id="r0",
            method=RecoveryMethod.RACE,
            fault_types=(),
            required_artifact_ids=("missing",),
            artifact_outcomes=(
                ArtifactRecoveryOutcome("other", True, RecoveryAction.PRESERVE, True),
            ),
            cost=RecoveryCost(),
        )


def test_invalid_costs_and_counters_are_rejected():
    with pytest.raises(ValueError, match="finite and non-negative"):
        RecoveryCost(llm_cost=-1)
    with pytest.raises(ValueError, match="non-negative integers"):
        RecoveryCost(tool_calls=1.5)


def test_paired_comparison_uses_identical_task_replicates_and_group_bootstrap():
    runs = []
    for index in range(3):
        task = f"task-{index}"
        group = f"group-{index}"
        runs.append(make_run(
            task, group, RecoveryMethod.PRESERVE_ALL,
            initially_valid=False, finally_valid=False,
            action=RecoveryAction.PRESERVE, cost=5.0,
        ))
        runs.append(make_run(
            task, group, RecoveryMethod.RACE,
            initially_valid=False, finally_valid=True,
            action=RecoveryAction.RECOMPUTE, cost=3.0,
        ))

    result = compare_recovery_methods(
        runs,
        baseline_method=RecoveryMethod.PRESERVE_ALL,
        candidate_method=RecoveryMethod.RACE,
        bootstrap_replicates=200,
        seed=17,
    )
    assert result.matched_execution_count == 3
    assert result.task_success_rate_difference == 1.0
    assert result.total_cost_difference == -2.0
    assert result.task_success_bootstrap.group_count == 3
    assert result.total_cost_bootstrap.group_count == 3


def test_paired_comparison_rejects_unmatched_methods():
    runs = [make_run("t1", "g1", RecoveryMethod.RACE)]
    with pytest.raises(ValueError, match="no matched"):
        compare_recovery_methods(
            runs,
            baseline_method=RecoveryMethod.PRESERVE_ALL,
            candidate_method=RecoveryMethod.RACE,
        )


def test_paired_comparison_rejects_group_mismatch():
    runs = [
        make_run("t1", "g1", RecoveryMethod.PRESERVE_ALL),
        make_run("t1", "different-group", RecoveryMethod.RACE),
        make_run("t2", "g2", RecoveryMethod.PRESERVE_ALL),
        make_run("t2", "g2", RecoveryMethod.RACE),
    ]
    with pytest.raises(ValueError, match="disagree on group_id"):
        compare_recovery_methods(
            runs,
            baseline_method=RecoveryMethod.PRESERVE_ALL,
            candidate_method=RecoveryMethod.RACE,
        )
