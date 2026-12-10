"""Reliability and direct-cost evaluation for RACE v2 recovery plans."""

from __future__ import annotations

from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Mapping

from race.v2.probability_models import JointIntegrityBelief, _validate_probability
from race.v2.transition_engine import RecoveryAction, RecoveryPlan


def _validate_nonnegative_cost(value: float, *, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field_name} must be a real number")
    cost = float(value)
    if not math.isfinite(cost):
        raise ValueError(f"{field_name} must be finite")
    if cost < 0.0:
        raise ValueError(f"{field_name} must be non-negative")
    return cost


@dataclass(frozen=True, slots=True)
class RecoveryCostModel:
    """Deterministic direct action costs for every artifact and action."""

    preserve_costs: Mapping[str, float]
    recompute_costs: Mapping[str, float]

    def __post_init__(self) -> None:
        if not isinstance(self.preserve_costs, Mapping):
            raise TypeError("preserve_costs must be a mapping")
        if not isinstance(self.recompute_costs, Mapping):
            raise TypeError("recompute_costs must be a mapping")
        if set(self.preserve_costs) != set(self.recompute_costs):
            raise ValueError("preserve and recompute cost maps must cover the same artifacts")
        if not self.preserve_costs:
            raise ValueError("cost model must contain at least one artifact")
        preserve: dict[str, float] = {}
        recompute: dict[str, float] = {}
        for artifact_id, value in self.preserve_costs.items():
            if not isinstance(artifact_id, str) or not artifact_id.strip():
                raise ValueError("artifact IDs in cost model must be non-empty strings")
            preserve[artifact_id] = _validate_nonnegative_cost(
                value, field_name=f"preserve cost for {artifact_id}"
            )
        for artifact_id, value in self.recompute_costs.items():
            if not isinstance(artifact_id, str) or not artifact_id.strip():
                raise ValueError("artifact IDs in cost model must be non-empty strings")
            recompute[artifact_id] = _validate_nonnegative_cost(
                value, field_name=f"recompute cost for {artifact_id}"
            )
        object.__setattr__(self, "preserve_costs", MappingProxyType(preserve))
        object.__setattr__(self, "recompute_costs", MappingProxyType(recompute))

    @property
    def artifact_ids(self) -> tuple[str, ...]:
        return tuple(self.preserve_costs)

    def action_cost(self, artifact_id: str, action: RecoveryAction) -> float:
        try:
            normalized_action = RecoveryAction(action)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid recovery action: {action}") from exc
        costs = (
            self.preserve_costs
            if normalized_action is RecoveryAction.PRESERVE
            else self.recompute_costs
        )
        try:
            return costs[artifact_id]
        except KeyError as exc:
            raise KeyError(f"missing action cost for artifact {artifact_id}") from exc


@dataclass(frozen=True, slots=True)
class ReliabilityTargets:
    """Optional reliability lower bounds and a deterministic action-cost cap."""

    task: float | None = None
    critical: float | None = None
    all_artifacts: float | None = None
    action_budget: float | None = None

    def __post_init__(self) -> None:
        for field_name in ("task", "critical", "all_artifacts"):
            value = getattr(self, field_name)
            if value is not None:
                object.__setattr__(
                    self,
                    field_name,
                    _validate_probability(value, field_name=f"{field_name} reliability target"),
                )
        if self.action_budget is not None:
            object.__setattr__(
                self,
                "action_budget",
                _validate_nonnegative_cost(
                    self.action_budget, field_name="action budget"
                ),
            )


@dataclass(frozen=True, slots=True)
class RecoveryEvaluation:
    """Exact model-predicted reliability and deterministic direct-cost metrics."""

    task_reliability: float
    critical_reliability: float
    all_artifact_reliability: float
    direct_action_cost: float
    recompute_count: int
    task_target_met: bool | None
    critical_target_met: bool | None
    all_artifact_target_met: bool | None
    budget_met: bool | None
    feasible: bool

    @property
    def target_checks(self) -> Mapping[str, bool | None]:
        return MappingProxyType({
            "task": self.task_target_met,
            "critical": self.critical_target_met,
            "all_artifacts": self.all_artifact_target_met,
            "action_budget": self.budget_met,
        })


def evaluate_recovery(
    final_belief: JointIntegrityBelief,
    plan: RecoveryPlan,
    *,
    task_artifact_id: str,
    critical_artifact_ids: tuple[str, ...],
    cost_model: RecoveryCostModel,
    targets: ReliabilityTargets = ReliabilityTargets(),
) -> RecoveryEvaluation:
    """Evaluate exact reliability events and direct action cost for a plan.

    Reliability values are probabilities under final_belief. The direct action
    cost is deterministic for a fixed plan; stochastic failure/interaction
    costs are intentionally outside this first evaluator.
    """
    artifact_ids = set(final_belief.artifact_ids)
    if task_artifact_id not in artifact_ids:
        raise KeyError(f"unknown task artifact ID: {task_artifact_id}")
    critical_ids = tuple(critical_artifact_ids)
    if len(set(critical_ids)) != len(critical_ids):
        raise ValueError("critical artifact IDs must be unique")
    unknown_critical = set(critical_ids).difference(artifact_ids)
    if unknown_critical:
        raise KeyError(f"unknown critical artifact IDs: {sorted(unknown_critical)}")
    if set(plan.actions) != artifact_ids:
        raise ValueError("recovery plan must specify exactly the belief artifacts")
    if set(cost_model.artifact_ids) != artifact_ids:
        raise ValueError("cost model must specify exactly the belief artifacts")

    task_reliability = final_belief.marginal_validity(task_artifact_id)
    critical_reliability = final_belief.probability_all_valid(critical_ids)
    all_artifact_reliability = final_belief.probability_all_valid()
    direct_action_cost = math.fsum(
        cost_model.action_cost(artifact_id, action)
        for artifact_id, action in plan.actions.items()
    )
    recompute_count = sum(
        action is RecoveryAction.RECOMPUTE for action in plan.actions.values()
    )

    task_met = (
        None if targets.task is None else task_reliability >= targets.task
    )
    critical_met = (
        None if targets.critical is None else critical_reliability >= targets.critical
    )
    all_met = (
        None
        if targets.all_artifacts is None
        else all_artifact_reliability >= targets.all_artifacts
    )
    budget_met = (
        None
        if targets.action_budget is None
        else direct_action_cost <= targets.action_budget
    )
    checks = (task_met, critical_met, all_met, budget_met)
    feasible = all(check is not False for check in checks)

    return RecoveryEvaluation(
        task_reliability=task_reliability,
        critical_reliability=critical_reliability,
        all_artifact_reliability=all_artifact_reliability,
        direct_action_cost=direct_action_cost,
        recompute_count=recompute_count,
        task_target_met=task_met,
        critical_target_met=critical_met,
        all_artifact_target_met=all_met,
        budget_met=budget_met,
        feasible=feasible,
    )
