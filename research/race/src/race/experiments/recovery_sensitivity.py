"""Reproducible sensitivity grid for conditioned RACE assumptions."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable, Mapping

from race.experiments.recovery_runner import (
    ControlledRecoveryExecution,
    run_controlled_recovery,
)
from race.recovery.methods import RecoveryMethod


@dataclass(frozen=True)
class ConditionedSensitivityRun:
    configuration_id: str
    reliability_target: float
    parameters: dict[str, float]
    executions: tuple[ControlledRecoveryExecution, ...]


def run_conditioned_sensitivity_grid(
    scenarios: Iterable[object],
    *,
    parameter_sets: Mapping[str, Mapping[str, float]],
    reliability_targets: Iterable[float] = (0.80, 0.90, 0.95),
) -> tuple[ConditionedSensitivityRun, ...]:
    """Rerun identical scenarios across predeclared model assumptions/targets.

    parameter_sets can vary prior_probability_valid,
    base_conditional_failure, propagated_failure, verifier_sensitivity,
    verifier_specificity, recompute_residual_failure, and failure_impact_cost.
    Each grid cell is a deterministic sensitivity condition, not an
    independent replicate. Use the same scenario groups in every cell.
    """
    scenario_values = tuple(scenarios)
    if not scenario_values:
        raise ValueError("At least one benchmark scenario is required")
    if not parameter_sets:
        raise ValueError("At least one named parameter set is required")
    if any(not key for key in parameter_sets):
        raise ValueError("Configuration IDs must be non-empty")
    allowed = {
        "prior_probability_valid", "base_conditional_failure",
        "propagated_failure", "verifier_sensitivity", "verifier_specificity",
        "recompute_residual_failure", "failure_impact_cost",
    }
    for name, parameters in parameter_sets.items():
        unknown = set(parameters) - allowed
        if unknown:
            raise ValueError(f"Unknown parameters in {name}: {sorted(unknown)}")
    targets = tuple(reliability_targets)
    if not targets or any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not 0.0 < value <= 1.0
        for value in targets
    ):
        raise ValueError("reliability_targets must be non-empty values in (0, 1]")
    if len(set(targets)) != len(targets):
        raise ValueError("reliability_targets must be unique")

    results = []
    for configuration_id, parameters in sorted(parameter_sets.items()):
        for target in targets:
            executions = run_controlled_recovery(
                scenario_values,
                methods=(RecoveryMethod.CONDITIONED_RACE,),
                reliability_target=float(target),
                conditioned_strategy_kwargs=dict(parameters),
            )
            results.append(ConditionedSensitivityRun(
                configuration_id=configuration_id,
                reliability_target=float(target),
                parameters=dict(parameters),
                executions=executions,
            ))
    return tuple(results)


def sensitivity_grid_summary(
    runs: Iterable[ConditionedSensitivityRun],
) -> list[dict[str, object]]:
    """Return compact JSON-compatible metadata; evaluate outcomes separately."""
    return [
        {
            "configuration_id": item.configuration_id,
            "reliability_target": item.reliability_target,
            "parameters": dict(item.parameters),
            "execution_count": len(item.executions),
            "mean_predicted_plan_success": sum(
                execution.predicted_plan_success_probability or 0.0
                for execution in item.executions
            ) / len(item.executions),
            "realized_plan_success_rate": sum(
                int(execution.realized_plan_success)
                for execution in item.executions
            ) / len(item.executions),
            "mean_total_cost": sum(
                execution.run.cost.total_cost for execution in item.executions
            ) / len(item.executions),
        }
        for item in runs
    ]
