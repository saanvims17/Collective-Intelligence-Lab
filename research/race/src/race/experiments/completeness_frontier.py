"""Artifact-completeness-constrained recovery frontier experiments.

This is a controlled synthetic experiment. Posterior reliability is model
output, not a calibrated probability, and realized outcomes come from the
deterministic synthetic executor.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import math
from typing import Iterable

from race.experiments.objective_scope import OBJECTIVE_SCOPE_CONFIGS
from race.experiments.recovery_runner import run_controlled_recovery
from race.recovery.methods import RecoveryMethod
from race.recovery.planner import RecoveryAction


DEFAULT_OBJECTIVE_TARGETS = (0.95, 0.99, 0.999)
DEFAULT_COMPLETENESS_TARGETS = (0.05, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99)


@dataclass(frozen=True)
class CompletenessExecution:
    objective_target: float
    completeness_target: float
    scope_id: str
    scenario_id: str
    group_id: str
    feasible: bool
    failure_reason: str | None
    action_plan: tuple[tuple[str, str], ...] | None
    predicted_objective_reliability: float | None
    predicted_all_artifact_reliability: float | None
    realized_task_success: bool | None
    realized_objective_success: bool | None
    realized_all_artifact_success: bool | None
    total_cost: float | None
    recomputation_count: int | None
    objective_reliability_margin: float | None
    completeness_reliability_margin: float | None


def _validate_targets(values: Iterable[float], name: str, *, allow_zero: bool) -> tuple[float, ...]:
    targets = tuple(float(value) for value in values)
    lower_ok = (lambda value: 0.0 <= value <= 1.0) if allow_zero else (lambda value: 0.0 < value <= 1.0)
    if not targets or len(set(targets)) != len(targets):
        raise ValueError(f"{name} must be non-empty and unique")
    if any(not math.isfinite(value) or not lower_ok(value) for value in targets):
        interval = "[0, 1]" if allow_zero else "(0, 1]"
        raise ValueError(f"{name} values must be finite and in {interval}")
    return targets


def run_completeness_frontier(
    scenarios: Iterable[object],
    *,
    objective_targets: Iterable[float] = DEFAULT_OBJECTIVE_TARGETS,
    completeness_targets: Iterable[float] = DEFAULT_COMPLETENESS_TARGETS,
) -> tuple[CompletenessExecution, ...]:
    """Evaluate paired objective/completeness constraints on identical scenarios."""
    scenario_values = tuple(scenarios)
    if not scenario_values:
        raise ValueError("At least one benchmark scenario is required")
    objective_values = _validate_targets(objective_targets, "objective_targets", allow_zero=False)
    completeness_values = _validate_targets(completeness_targets, "completeness_targets", allow_zero=True)
    if len({item.scenario_id for item in scenario_values}) != len(scenario_values):
        raise ValueError("Scenario IDs must be unique")

    rows: list[CompletenessExecution] = []
    for objective_target in objective_values:
        for completeness_target in completeness_values:
            for scope_id, artifact_ids in OBJECTIVE_SCOPE_CONFIGS.items():
                for scenario in scenario_values:
                    try:
                        result = run_controlled_recovery(
                            (scenario,),
                            methods=(RecoveryMethod.CONDITIONED_RACE,),
                            reliability_target=objective_target,
                            objective_scope_id=scope_id,
                            objective_artifact_ids=artifact_ids,
                            conditioned_strategy_kwargs={
                                "minimum_all_artifact_reliability": completeness_target
                            },
                        )[0]
                    except ValueError as exc:
                        message = str(exc)
                        if not message.startswith("No action plan meets "):
                            raise
                        rows.append(CompletenessExecution(
                            objective_target, completeness_target, scope_id,
                            scenario.scenario_id, scenario.group_id, False, message,
                            None, None, None, None, None, None, None, None, None, None,
                        ))
                        continue
                    rows.append(CompletenessExecution(
                        objective_target=objective_target,
                        completeness_target=completeness_target,
                        scope_id=scope_id,
                        scenario_id=scenario.scenario_id,
                        group_id=scenario.group_id,
                        feasible=True,
                        failure_reason=None,
                        action_plan=tuple(sorted(
                            (item.artifact_id, item.action.value) for item in result.decisions
                        )),
                        predicted_objective_reliability=result.predicted_objective_success_probability,
                        predicted_all_artifact_reliability=result.predicted_all_artifact_success_probability,
                        realized_task_success=result.run.task_success,
                        realized_objective_success=result.realized_objective_success,
                        realized_all_artifact_success=result.realized_plan_success,
                        total_cost=result.run.cost.total_cost,
                        recomputation_count=sum(
                            item.action == RecoveryAction.RECOMPUTE for item in result.decisions
                        ),
                        objective_reliability_margin=result.objective_reliability_margin,
                        completeness_reliability_margin=result.all_artifact_reliability_margin,
                    ))
    return tuple(rows)


def summarize_completeness_frontier(records: Iterable[CompletenessExecution]) -> tuple[dict[str, object], ...]:
    values = tuple(records)
    if not values:
        raise ValueError("At least one completeness execution is required")
    groups: dict[tuple[float, float, str], list[CompletenessExecution]] = defaultdict(list)
    for row in values:
        groups[(row.objective_target, row.completeness_target, row.scope_id)].append(row)
    summaries = []
    for (objective_target, completeness_target, scope_id), scoped in sorted(groups.items()):
        feasible = [row for row in scoped if row.feasible]
        n = len(feasible)
        summaries.append({
            "objective_target": objective_target,
            "completeness_target": completeness_target,
            "scope_id": scope_id,
            "scenario_count": len(scoped),
            "feasible_count": n,
            "infeasible_count": len(scoped) - n,
            "feasibility_rate": n / len(scoped),
            "mean_cost": sum(row.total_cost or 0.0 for row in feasible) / n if n else None,
            "mean_predicted_objective_reliability": sum(row.predicted_objective_reliability or 0.0 for row in feasible) / n if n else None,
            "mean_predicted_all_artifact_reliability": sum(row.predicted_all_artifact_reliability or 0.0 for row in feasible) / n if n else None,
            "realized_objective_success_rate": sum(bool(row.realized_objective_success) for row in feasible) / n if n else None,
            "realized_all_artifact_success_rate": sum(bool(row.realized_all_artifact_success) for row in feasible) / n if n else None,
            "mean_recomputation_count": sum(row.recomputation_count or 0 for row in feasible) / n if n else None,
            "distinct_action_plan_count": len({row.action_plan for row in feasible}),
        })
    return tuple(summaries)


def compute_pareto_frontier(summaries: Iterable[dict[str, object]]) -> tuple[dict[str, object], ...]:
    """Return non-dominated mean-cost / predicted-completeness points per scope."""
    rows = tuple(row for row in summaries if row["mean_cost"] is not None)
    output = []
    keys = sorted({(row["objective_target"], row["scope_id"]) for row in rows})
    for objective_target, scope_id in keys:
        candidates = [
            row for row in rows
            if row["objective_target"] == objective_target and row["scope_id"] == scope_id
        ]
        for candidate in candidates:
            cost = float(candidate["mean_cost"])
            reliability = float(candidate["mean_predicted_all_artifact_reliability"])
            dominated = any(
                float(other["mean_cost"]) <= cost + 1e-12
                and float(other["mean_predicted_all_artifact_reliability"]) >= reliability - 1e-12
                and (
                    float(other["mean_cost"]) < cost - 1e-12
                    or float(other["mean_predicted_all_artifact_reliability"]) > reliability + 1e-12
                )
                for other in candidates if other is not candidate
            )
            if not dominated:
                output.append({
                    "objective_target": objective_target,
                    "scope_id": scope_id,
                    "completeness_target": candidate["completeness_target"],
                    "mean_cost": cost,
                    "mean_predicted_all_artifact_reliability": reliability,
                    "feasibility_rate": candidate["feasibility_rate"],
                })
    return tuple(sorted(output, key=lambda row: (
        row["objective_target"], row["scope_id"], row["mean_cost"],
        row["mean_predicted_all_artifact_reliability"]
    )))
