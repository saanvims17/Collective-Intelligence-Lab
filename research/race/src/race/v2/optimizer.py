"""Exact preserve/recompute optimizer for RACE v2."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from itertools import product

from race.v2.evaluation import (
    RecoveryCostModel,
    RecoveryEvaluation,
    ReliabilityTargets,
    evaluate_recovery,
)
from race.v2.probability_models import JointIntegrityBelief, SharedExecutionContext
from race.v2.transition_engine import (
    DependencyGraph,
    RecomputeReliability,
    RecoveryAction,
    RecoveryPlan,
    exact_transition,
)


class OptimizationStatus(str, Enum):
    OPTIMAL = "optimal"
    INFEASIBLE = "infeasible"


@dataclass(frozen=True, slots=True)
class OptimizationResult:
    """Outcome of exact finite action-plan enumeration."""

    status: OptimizationStatus
    selected_plan: RecoveryPlan | None
    evaluation: RecoveryEvaluation | None
    plans_evaluated: int
    feasible_plan_count: int

    def __post_init__(self) -> None:
        if self.plans_evaluated < 0 or self.feasible_plan_count < 0:
            raise ValueError("plan counts must be non-negative")
        if self.feasible_plan_count > self.plans_evaluated:
            raise ValueError("feasible plan count cannot exceed evaluated plan count")
        if self.status is OptimizationStatus.OPTIMAL:
            if self.selected_plan is None or self.evaluation is None:
                raise ValueError("optimal result must include a plan and evaluation")
            if not self.evaluation.feasible:
                raise ValueError("optimal result must contain a feasible evaluation")
            if self.feasible_plan_count < 1:
                raise ValueError("optimal result must report at least one feasible plan")
        elif self.selected_plan is not None or self.evaluation is not None:
            raise ValueError("infeasible result must not contain a selected plan")


def optimize_recovery(
    initial_belief: JointIntegrityBelief,
    execution_context: SharedExecutionContext,
    graph: DependencyGraph,
    reliability: RecomputeReliability,
    *,
    task_artifact_id: str,
    critical_artifact_ids: tuple[str, ...],
    cost_model: RecoveryCostModel,
    targets: ReliabilityTargets = ReliabilityTargets(),
    max_plans: int = 1_000_000,
) -> OptimizationResult:
    """Find the minimum-direct-cost feasible preserve/recompute plan.

    Every one of the 2**N complete action assignments is evaluated exactly.
    Reliability constraints are assessed against the final joint distribution.
    Ties are resolved by fewer recomputations, then PRESERVE before RECOMPUTE
    in graph artifact order. The optimizer does not include stochastic
    failure, interaction, or external side-effect costs.
    """
    artifact_ids = graph.artifact_ids
    artifact_set = set(artifact_ids)
    if set(initial_belief.artifact_ids) != artifact_set:
        raise ValueError("initial belief and dependency graph must contain the same artifacts")
    if set(cost_model.artifact_ids) != artifact_set:
        raise ValueError("cost model must specify exactly the graph artifacts")
    if task_artifact_id not in artifact_set:
        raise KeyError(f"unknown task artifact ID: {task_artifact_id}")
    critical_ids = tuple(critical_artifact_ids)
    if len(set(critical_ids)) != len(critical_ids):
        raise ValueError("critical artifact IDs must be unique")
    unknown_critical = set(critical_ids).difference(artifact_set)
    if unknown_critical:
        raise KeyError(f"unknown critical artifact IDs: {sorted(unknown_critical)}")

    if isinstance(max_plans, bool) or not isinstance(max_plans, int) or max_plans < 1:
        raise ValueError("max_plans must be a positive integer")
    total_plans = 1 << len(artifact_ids)
    if total_plans > max_plans:
        raise ValueError(
            f"exact enumeration requires {total_plans} plans, exceeding max_plans={max_plans}"
        )

    context_names = {state.name for state in execution_context}
    if set(reliability.probabilities) != artifact_set:
        missing = sorted(artifact_set.difference(reliability.probabilities))
        extra = sorted(set(reliability.probabilities).difference(artifact_set))
        raise ValueError(
            f"recompute reliability must cover every graph artifact; missing={missing}, extra={extra}"
        )
    for artifact_id, context_table in reliability.probabilities.items():
        if set(context_table) != context_names:
            missing = sorted(context_names.difference(context_table))
            extra = sorted(set(context_table).difference(context_names))
            raise ValueError(
                f"context reliability for {artifact_id} must cover every execution context; "
                f"missing={missing}, extra={extra}"
            )

    best_key: tuple[float, int, tuple[int, ...]] | None = None
    best_plan: RecoveryPlan | None = None
    best_evaluation: RecoveryEvaluation | None = None
    feasible_count = 0

    action_choices = (RecoveryAction.PRESERVE, RecoveryAction.RECOMPUTE)
    for actions in product(action_choices, repeat=len(artifact_ids)):
        plan = RecoveryPlan(dict(zip(artifact_ids, actions)))
        final_belief = exact_transition(
            initial_belief,
            execution_context,
            graph,
            plan,
            reliability,
        )
        evaluation = evaluate_recovery(
            final_belief,
            plan,
            task_artifact_id=task_artifact_id,
            critical_artifact_ids=critical_ids,
            cost_model=cost_model,
            targets=targets,
        )
        if not evaluation.feasible:
            continue

        feasible_count += 1
        signature = tuple(
            0 if action is RecoveryAction.PRESERVE else 1
            for action in actions
        )
        candidate_key = (
            evaluation.direct_action_cost,
            evaluation.recompute_count,
            signature,
        )
        if best_key is None or candidate_key < best_key:
            best_key = candidate_key
            best_plan = plan
            best_evaluation = evaluation

    if best_plan is None:
        return OptimizationResult(
            status=OptimizationStatus.INFEASIBLE,
            selected_plan=None,
            evaluation=None,
            plans_evaluated=total_plans,
            feasible_plan_count=0,
        )

    return OptimizationResult(
        status=OptimizationStatus.OPTIMAL,
        selected_plan=best_plan,
        evaluation=best_evaluation,
        plans_evaluated=total_plans,
        feasible_plan_count=feasible_count,
    )
