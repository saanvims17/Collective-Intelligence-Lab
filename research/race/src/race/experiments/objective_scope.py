"""Paired objective-scope experiments for posterior-conditioned RACE.

Each scope is evaluated on the same benchmark scenarios. Canonical task
success remains defined by RecoveryRun.required_artifact_ids; objective-scope
success and all-artifact restoration are reported as separate outcomes.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from race.evaluation.statistics import PairedBootstrapResult, PairedMetricObservation, paired_group_bootstrap
from race.experiments.recovery_runner import ControlledRecoveryExecution, run_controlled_recovery
from race.recovery.methods import RecoveryMethod


TASK_ONLY_ARTIFACTS = ("final_result",)
CRITICAL_SCOPE_ARTIFACTS = (
    "requirements",
    "retrieved_evidence",
    "plan",
    "schema",
    "backend_code",
    "test_suite",
    "verification_report",
    "final_result",
)
FULL_RESTORATION_ARTIFACTS = (
    "requirements",
    "retrieved_evidence",
    "plan",
    "schema",
    "backend_code",
    "tool_output",
    "test_suite",
    "verification_report",
    "execution_state",
    "final_result",
)

OBJECTIVE_SCOPE_CONFIGS: Mapping[str, tuple[str, ...]] = {
    "TASK_ONLY": TASK_ONLY_ARTIFACTS,
    "CRITICAL_SCOPE": CRITICAL_SCOPE_ARTIFACTS,
    "FULL_RESTORATION": FULL_RESTORATION_ARTIFACTS,
}


@dataclass(frozen=True)
class ObjectiveScopeExecution:
    scope_id: str
    objective_artifact_ids: tuple[str, ...]
    execution: ControlledRecoveryExecution


@dataclass(frozen=True)
class ObjectiveScopeSummary:
    scope_id: str
    objective_artifact_ids: tuple[str, ...]
    run_count: int
    task_success_rate: float
    objective_success_rate: float
    all_artifact_success_rate: float
    mean_total_cost: float
    mean_latency_seconds: float
    mean_predicted_objective_success: float


@dataclass(frozen=True)
class ObjectiveScopeComparison:
    baseline_scope_id: str
    candidate_scope_id: str
    matched_execution_count: int
    task_success_rate_difference: float
    all_artifact_success_rate_difference: float
    mean_total_cost_difference: float
    task_success_bootstrap: PairedBootstrapResult
    all_artifact_success_bootstrap: PairedBootstrapResult
    total_cost_bootstrap: PairedBootstrapResult


def run_objective_scope_experiment(
    scenarios: Iterable[object],
    *,
    reliability_target: float = 0.90,
    conditioned_strategy_kwargs: Mapping[str, float] | None = None,
) -> tuple[ObjectiveScopeExecution, ...]:
    """Run all predeclared objective scopes on exactly the same scenarios."""
    scenario_values = tuple(scenarios)
    if not scenario_values:
        raise ValueError("At least one benchmark scenario is required")
    results: list[ObjectiveScopeExecution] = []
    for scope_id, artifact_ids in OBJECTIVE_SCOPE_CONFIGS.items():
        executions = run_controlled_recovery(
            scenario_values,
            methods=(RecoveryMethod.CONDITIONED_RACE,),
            reliability_target=reliability_target,
            conditioned_strategy_kwargs=conditioned_strategy_kwargs,
            objective_scope_id=scope_id,
            objective_artifact_ids=artifact_ids,
        )
        results.extend(
            ObjectiveScopeExecution(
                scope_id=scope_id,
                objective_artifact_ids=artifact_ids,
                execution=execution,
            )
            for execution in executions
        )
    return tuple(results)


def summarize_objective_scopes(
    records: Iterable[ObjectiveScopeExecution],
) -> tuple[ObjectiveScopeSummary, ...]:
    """Summarize task, declared-objective, and full-restoration outcomes separately."""
    values = tuple(records)
    if not values:
        raise ValueError("At least one objective-scope execution is required")
    summaries = []
    for scope_id in OBJECTIVE_SCOPE_CONFIGS:
        scoped = [item for item in values if item.scope_id == scope_id]
        if not scoped:
            continue
        first = scoped[0]
        if any(item.objective_artifact_ids != first.objective_artifact_ids for item in scoped):
            raise ValueError("Objective artifact IDs must be consistent within a scope")
        summaries.append(ObjectiveScopeSummary(
            scope_id=scope_id,
            objective_artifact_ids=first.objective_artifact_ids,
            run_count=len(scoped),
            task_success_rate=sum(int(item.execution.run.task_success) for item in scoped) / len(scoped),
            objective_success_rate=sum(int(item.execution.realized_objective_success) for item in scoped) / len(scoped),
            all_artifact_success_rate=sum(int(item.execution.realized_plan_success) for item in scoped) / len(scoped),
            mean_total_cost=sum(item.execution.run.cost.total_cost for item in scoped) / len(scoped),
            mean_latency_seconds=sum(item.execution.run.cost.latency_seconds for item in scoped) / len(scoped),
            mean_predicted_objective_success=sum(
                item.execution.predicted_objective_success_probability or 0.0
                for item in scoped
            ) / len(scoped),
        ))
    return tuple(summaries)


def compare_objective_scopes(
    records: Iterable[ObjectiveScopeExecution],
    *,
    baseline_scope_id: str,
    candidate_scope_id: str,
    bootstrap_replicates: int = 5000,
    seed: int = 0,
) -> ObjectiveScopeComparison:
    """Paired comparison of scope conditions, bootstrapped by independent group.

    Task success and all-artifact success have the same definitions in both
    conditions. Objective success itself is summarized per scope, not paired
    across different artifact sets because those outcomes are not equivalent.
    """
    values = tuple(records)
    if baseline_scope_id == candidate_scope_id:
        raise ValueError("baseline_scope_id and candidate_scope_id must differ")
    if baseline_scope_id not in OBJECTIVE_SCOPE_CONFIGS or candidate_scope_id not in OBJECTIVE_SCOPE_CONFIGS:
        raise ValueError("Unknown objective scope ID")
    baseline_rows = [item for item in values if item.scope_id == baseline_scope_id]
    candidate_rows = [item for item in values if item.scope_id == candidate_scope_id]
    baseline = {
        (item.execution.run.task_id, item.execution.run.replicate_id): item
        for item in baseline_rows
    }
    candidate = {
        (item.execution.run.task_id, item.execution.run.replicate_id): item
        for item in candidate_rows
    }
    if len(baseline) != len(baseline_rows) or len(candidate) != len(candidate_rows):
        raise ValueError("Each objective scope may contain only one execution per task/replicate")
    if not baseline or not candidate:
        raise ValueError("Both objective scopes must contain executions")
    if set(baseline) != set(candidate):
        raise ValueError("Objective scopes must contain identical matched task/replicate executions")
    common = sorted(baseline)

    task_rows = []
    full_rows = []
    cost_rows = []
    for key in common:
        left, right = baseline[key].execution, candidate[key].execution
        if left.run.group_id != right.run.group_id:
            raise ValueError("Paired objective scopes disagree on group_id")
        group_id = left.run.group_id
        task_rows.append(PairedMetricObservation(
            group_id=group_id,
            baseline_value=float(left.run.task_success),
            candidate_value=float(right.run.task_success),
        ))
        full_rows.append(PairedMetricObservation(
            group_id=group_id,
            baseline_value=float(left.realized_plan_success),
            candidate_value=float(right.realized_plan_success),
        ))
        cost_rows.append(PairedMetricObservation(
            group_id=group_id,
            baseline_value=left.run.cost.total_cost,
            candidate_value=right.run.cost.total_cost,
        ))

    task_bootstrap = paired_group_bootstrap(
        task_rows, bootstrap_replicates=bootstrap_replicates,
        seed=seed, higher_is_better=True,
    )
    full_bootstrap = paired_group_bootstrap(
        full_rows, bootstrap_replicates=bootstrap_replicates,
        seed=seed, higher_is_better=True,
    )
    cost_bootstrap = paired_group_bootstrap(
        cost_rows, bootstrap_replicates=bootstrap_replicates,
        seed=seed, higher_is_better=False,
    )
    return ObjectiveScopeComparison(
        baseline_scope_id=baseline_scope_id,
        candidate_scope_id=candidate_scope_id,
        matched_execution_count=len(common),
        task_success_rate_difference=sum(
            row.candidate_value - row.baseline_value for row in task_rows
        ) / len(task_rows),
        all_artifact_success_rate_difference=sum(
            row.candidate_value - row.baseline_value for row in full_rows
        ) / len(full_rows),
        mean_total_cost_difference=sum(
            row.candidate_value - row.baseline_value for row in cost_rows
        ) / len(cost_rows),
        task_success_bootstrap=task_bootstrap,
        all_artifact_success_bootstrap=full_bootstrap,
        total_cost_bootstrap=cost_bootstrap,
    )
