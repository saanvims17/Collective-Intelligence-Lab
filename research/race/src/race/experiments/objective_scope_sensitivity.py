"""Paired reliability-target sensitivity for predeclared RACE objective scopes.

The runner records infeasibility per scenario rather than aborting an entire
condition. It is a controlled synthetic experiment, not a calibrated reliability
evaluation.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from race.experiments.objective_scope import OBJECTIVE_SCOPE_CONFIGS
from race.experiments.recovery_runner import run_controlled_recovery
from race.recovery.methods import RecoveryMethod


DEFAULT_RELIABILITY_TARGETS = (0.90, 0.95, 0.975, 0.99, 0.995, 0.999, 0.9995, 0.9999)


@dataclass(frozen=True)
class SensitivityExecution:
    reliability_target: float
    scope_id: str
    scenario_id: str
    group_id: str
    feasible: bool
    failure_reason: str | None
    action_plan: tuple[tuple[str, str], ...] | None
    predicted_objective_reliability: float | None
    predicted_task_reliability: float | None
    predicted_all_artifact_reliability: float | None
    realized_task_success: bool | None
    realized_objective_success: bool | None
    realized_all_artifact_success: bool | None
    total_cost: float | None
    recomputation_count: int | None
    objective_reliability_margin: float | None


def run_reliability_target_sensitivity(
    scenarios: Iterable[object],
    *,
    reliability_targets: Iterable[float] = DEFAULT_RELIABILITY_TARGETS,
) -> tuple[SensitivityExecution, ...]:
    """Run every target/scope on the same scenarios, retaining infeasible rows."""
    import math

    scenario_values = tuple(scenarios)
    targets = tuple(float(value) for value in reliability_targets)
    if not scenario_values:
        raise ValueError("At least one benchmark scenario is required")
    if not targets or len(set(targets)) != len(targets):
        raise ValueError("Reliability targets must be non-empty and unique")
    if any(not math.isfinite(value) or not 0.0 < value <= 1.0 for value in targets):
        raise ValueError("Reliability targets must be finite and in (0, 1]")
    scenario_ids = [item.scenario_id for item in scenario_values]
    if len(set(scenario_ids)) != len(scenario_ids):
        raise ValueError("Scenario IDs must be unique")

    rows: list[SensitivityExecution] = []
    for target in targets:
        for scope_id, artifact_ids in OBJECTIVE_SCOPE_CONFIGS.items():
            for scenario in scenario_values:
                try:
                    result = run_controlled_recovery(
                        (scenario,),
                        methods=(RecoveryMethod.CONDITIONED_RACE,),
                        reliability_target=target,
                        objective_scope_id=scope_id,
                        objective_artifact_ids=artifact_ids,
                    )[0]
                except ValueError as exc:
                    if "No action plan meets objective reliability target" not in str(exc):
                        raise
                    rows.append(SensitivityExecution(
                        reliability_target=target,
                        scope_id=scope_id,
                        scenario_id=scenario.scenario_id,
                        group_id=scenario.group_id,
                        feasible=False,
                        failure_reason=str(exc),
                        action_plan=None,
                        predicted_objective_reliability=None,
                        predicted_task_reliability=None,
                        predicted_all_artifact_reliability=None,
                        realized_task_success=None,
                        realized_objective_success=None,
                        realized_all_artifact_success=None,
                        total_cost=None,
                        recomputation_count=None,
                        objective_reliability_margin=None,
                    ))
                    continue
                action_plan = tuple(sorted(
                    (item.artifact_id, item.action.value) for item in result.decisions
                ))
                rows.append(SensitivityExecution(
                    reliability_target=target,
                    scope_id=scope_id,
                    scenario_id=scenario.scenario_id,
                    group_id=scenario.group_id,
                    feasible=True,
                    failure_reason=None,
                    action_plan=action_plan,
                    predicted_objective_reliability=result.predicted_objective_success_probability,
                    predicted_task_reliability=result.predicted_task_success_probability,
                    predicted_all_artifact_reliability=result.predicted_all_artifact_success_probability,
                    realized_task_success=result.run.task_success,
                    realized_objective_success=result.realized_objective_success,
                    realized_all_artifact_success=result.realized_plan_success,
                    total_cost=result.run.cost.total_cost,
                    recomputation_count=sum(
                        item.action.name == "RECOMPUTE" for item in result.decisions
                    ),
                    objective_reliability_margin=result.objective_reliability_margin,
                ))
    return tuple(rows)


def summarize_reliability_target_sensitivity(
    records: Iterable[SensitivityExecution],
) -> tuple[dict[str, object], ...]:
    """Summarize feasibility and outcomes without treating unlike objectives as equal."""
    values = tuple(records)
    if not values:
        raise ValueError("At least one sensitivity execution is required")
    grouped: dict[tuple[float, str], list[SensitivityExecution]] = defaultdict(list)
    for item in values:
        grouped[(item.reliability_target, item.scope_id)].append(item)
    summaries = []
    for (target, scope_id), scoped in sorted(grouped.items()):
        feasible = [item for item in scoped if item.feasible]
        summaries.append({
            "reliability_target": target,
            "scope_id": scope_id,
            "scenario_count": len(scoped),
            "feasible_count": len(feasible),
            "infeasible_count": len(scoped) - len(feasible),
            "feasibility_rate": len(feasible) / len(scoped),
            "mean_predicted_objective_reliability": (
                sum(item.predicted_objective_reliability or 0.0 for item in feasible) / len(feasible)
                if feasible else None
            ),
            "mean_predicted_task_reliability": (
                sum(item.predicted_task_reliability or 0.0 for item in feasible) / len(feasible)
                if feasible else None
            ),
            "mean_predicted_all_artifact_reliability": (
                sum(item.predicted_all_artifact_reliability or 0.0 for item in feasible) / len(feasible)
                if feasible else None
            ),
            "realized_task_success_rate": (
                sum(bool(item.realized_task_success) for item in feasible) / len(feasible)
                if feasible else None
            ),
            "realized_objective_success_rate": (
                sum(bool(item.realized_objective_success) for item in feasible) / len(feasible)
                if feasible else None
            ),
            "realized_all_artifact_success_rate": (
                sum(bool(item.realized_all_artifact_success) for item in feasible) / len(feasible)
                if feasible else None
            ),
            "mean_total_cost": (
                sum(item.total_cost or 0.0 for item in feasible) / len(feasible)
                if feasible else None
            ),
            "mean_recomputation_count": (
                sum(item.recomputation_count or 0 for item in feasible) / len(feasible)
                if feasible else None
            ),
            "distinct_action_plan_count": len({item.action_plan for item in feasible}),
            "interpretation_note": (
                "Objective success is scope-specific and must not be compared as the same event across scopes."
            ),
        })
    return tuple(summaries)


def compare_scope_action_plans_at_targets(
    records: Iterable[SensitivityExecution],
    *,
    baseline_scope_id: str = "TASK_ONLY",
    candidate_scope_id: str = "CRITICAL_SCOPE",
) -> tuple[dict[str, object], ...]:
    """Compare plans only on matched scenarios feasible in both scope conditions."""
    values = tuple(records)
    targets = sorted({item.reliability_target for item in values})
    output = []
    for target in targets:
        left = {
            item.scenario_id: item for item in values
            if item.reliability_target == target and item.scope_id == baseline_scope_id and item.feasible
        }
        right = {
            item.scenario_id: item for item in values
            if item.reliability_target == target and item.scope_id == candidate_scope_id and item.feasible
        }
        matched = sorted(set(left) & set(right))
        changed = sum(left[key].action_plan != right[key].action_plan for key in matched)
        output.append({
            "reliability_target": target,
            "baseline_scope_id": baseline_scope_id,
            "candidate_scope_id": candidate_scope_id,
            "baseline_feasible_count": len(left),
            "candidate_feasible_count": len(right),
            "matched_feasible_count": len(matched),
            "action_plan_changed_count": changed,
            "action_plan_changed_rate_on_matched": changed / len(matched) if matched else None,
            "unmatched_feasible_scenario_count": len(set(left) ^ set(right)),
        })
    return tuple(output)
