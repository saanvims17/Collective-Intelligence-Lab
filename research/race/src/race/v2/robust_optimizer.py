"""Exact robust optimizer for the three-artifact M6.5 model.

The robust objective is the minimum all-artifact reliability over a compact
rectangular parameter set. Multi-affinity makes exact vertex enumeration
sufficient for this specified model.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
import math

from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets
from race.v2.optimizer import OptimizationStatus
from race.v2.probability_models import (
    ExecutionContextState,
    JointIntegrityBelief,
    SharedExecutionContext,
)
from race.v2.robust_parameters import (
    PARAMETER_NAMES,
    RectangularAmbiguitySet,
    RobustParameterPoint,
)
from race.v2.transition_engine import (
    DependencyGraph,
    RecomputeReliability,
    RecoveryAction,
    RecoveryPlan,
)


_M65_PREREQUISITES = {
    "A": (),
    "B": ("A",),
    "C": ("B",),
}


@dataclass(frozen=True, slots=True)
class RobustOptimizationResult:
    """Result of exact robust action-plan enumeration."""

    status: OptimizationStatus
    selected_plan: RecoveryPlan | None
    worst_case_all_artifact_reliability: float | None
    worst_case_parameters: RobustParameterPoint | None
    direct_action_cost: float | None
    recompute_count: int | None
    plans_evaluated: int
    feasible_plan_count: int
    vertices_per_plan: int
    vertex_evaluations: int

    def __post_init__(self) -> None:
        if self.plans_evaluated < 0 or self.feasible_plan_count < 0:
            raise ValueError("plan counts must be non-negative")
        if self.feasible_plan_count > self.plans_evaluated:
            raise ValueError("feasible plan count cannot exceed evaluated plan count")
        if self.vertex_evaluations != self.plans_evaluated * self.vertices_per_plan:
            raise ValueError("vertex evaluation count is inconsistent")

        selected_fields = (
            self.selected_plan,
            self.worst_case_all_artifact_reliability,
            self.worst_case_parameters,
            self.direct_action_cost,
            self.recompute_count,
        )
        if self.status is OptimizationStatus.OPTIMAL:
            if any(value is None for value in selected_fields):
                raise ValueError("optimal result must contain selected-plan metrics")
            if self.feasible_plan_count < 1:
                raise ValueError("optimal result must report a feasible plan")
        elif any(value is not None for value in selected_fields):
            raise ValueError("infeasible result must not contain selected-plan metrics")


def all_artifact_reliability(
    plan: RecoveryPlan,
    parameters: RobustParameterPoint,
) -> float:
    """Closed-form P(A'=1, B'=1, C'=1) for the M6.5 chain.

    Initial A/B integrity has the specified joint distribution; initial C is
    independent with validity 0.9. Initial integrity and shared context are
    independent. Recompute outcomes are conditionally independent given the
    shared context and valid post-action parents.
    """
    if not isinstance(plan, RecoveryPlan):
        raise TypeError("plan must be a RecoveryPlan")
    if not isinstance(parameters, RobustParameterPoint):
        raise TypeError("parameters must be a RobustParameterPoint")
    if set(plan.actions) != {"A", "B", "C"}:
        raise ValueError("M6.5 plan must specify exactly artifacts A, B, and C")

    action_a = plan.actions["A"]
    action_b = plan.actions["B"]
    action_c = plan.actions["C"]

    def ab_joint(rho_a: float, rho_b: float) -> float:
        if action_a is RecoveryAction.PRESERVE:
            if action_b is RecoveryAction.PRESERVE:
                return parameters.q
            return 0.9 * rho_b
        if action_b is RecoveryAction.PRESERVE:
            return 0.9 * rho_a
        return rho_a * rho_b

    def c_success(rho_c: float) -> float:
        return 0.9 if action_c is RecoveryAction.PRESERVE else rho_c

    healthy = (
        parameters.mu
        * ab_joint(parameters.rho_a_healthy, parameters.rho_b_healthy)
        * c_success(parameters.rho_c_healthy)
    )
    degraded = (
        (1.0 - parameters.mu)
        * ab_joint(parameters.rho_a_degraded, parameters.rho_b_degraded)
        * c_success(parameters.rho_c_degraded)
    )
    result = healthy + degraded

    # Protect the public API from accidental numerical excursions.
    if not math.isfinite(result) or not -1e-12 <= result <= 1.0 + 1e-12:
        raise ArithmeticError(f"invalid M6.5 reliability value: {result}")
    return min(1.0, max(0.0, result))


def build_m65_transition_inputs(
    parameters: RobustParameterPoint,
) -> tuple[JointIntegrityBelief, SharedExecutionContext, RecomputeReliability]:
    """Build the simulator inputs implied by one M6.5 parameter point."""
    if not isinstance(parameters, RobustParameterPoint):
        raise TypeError("parameters must be a RobustParameterPoint")

    q = parameters.q
    ab_distribution = {
        (True, True): q,
        (True, False): 0.9 - q,
        (False, True): 0.9 - q,
        (False, False): q - 0.8,
    }

    joint_states: dict[tuple[bool, bool, bool], float] = {}
    for (a_valid, b_valid), ab_probability in ab_distribution.items():
        for c_valid, c_probability in ((True, 0.9), (False, 0.1)):
            state = (a_valid, b_valid, c_valid)
            joint_states[state] = ab_probability * c_probability

    initial_belief = JointIntegrityBelief(
        artifact_ids=("A", "B", "C"),
        probabilities=joint_states,
    )
    execution_context = SharedExecutionContext(
        (
            ExecutionContextState("healthy", parameters.mu),
            ExecutionContextState("degraded", 1.0 - parameters.mu),
        )
    )
    reliability = RecomputeReliability(
        {
            "A": {
                "healthy": parameters.rho_a_healthy,
                "degraded": parameters.rho_a_degraded,
            },
            "B": {
                "healthy": parameters.rho_b_healthy,
                "degraded": parameters.rho_b_degraded,
            },
            "C": {
                "healthy": parameters.rho_c_healthy,
                "degraded": parameters.rho_c_degraded,
            },
        }
    )
    return initial_belief, execution_context, reliability


def _validate_m65_inputs(
    graph: DependencyGraph,
    cost_model: RecoveryCostModel,
    targets: ReliabilityTargets,
    max_plans: int,
) -> None:
    if (
        graph.artifact_ids != ("A", "B", "C")
        or dict(graph.prerequisites) != _M65_PREREQUISITES
    ):
        raise ValueError(
            "M6.5 robust optimizer requires the exact dependency chain A -> B -> C"
        )
    if set(cost_model.artifact_ids) != {"A", "B", "C"}:
        raise ValueError("cost model must specify exactly artifacts A, B, and C")
    if targets.all_artifacts is None:
        raise ValueError("M6.5 requires an all_artifact reliability target")
    if targets.task is not None or targets.critical is not None:
        raise ValueError(
            "M6.5 supports the all_artifact target only; task/critical targets "
            "are outside this experiment specification"
        )
    if (
        isinstance(max_plans, bool)
        or not isinstance(max_plans, int)
        or max_plans < 1
    ):
        raise ValueError("max_plans must be a positive integer")
    if (1 << len(graph.artifact_ids)) > max_plans:
        raise ValueError(
            f"exact enumeration requires 8 plans, exceeding max_plans={max_plans}"
        )


def optimize_robust_recovery(
    ambiguity_set: RectangularAmbiguitySet,
    graph: DependencyGraph,
    *,
    cost_model: RecoveryCostModel,
    targets: ReliabilityTargets,
    max_plans: int = 1_000_000,
) -> RobustOptimizationResult:
    """Minimize direct action cost subject to worst-case all-artifact reliability.

    The minimum for each plan is computed over every ambiguity-set vertex.
    The M6.5 reliability function is multi-affine in its eight parameters, so
    vertex enumeration is exact for the specified rectangular set.
    """
    if not isinstance(ambiguity_set, RectangularAmbiguitySet):
        raise TypeError("ambiguity_set must be a RectangularAmbiguitySet")
    if not isinstance(graph, DependencyGraph):
        raise TypeError("graph must be a DependencyGraph")
    if not isinstance(cost_model, RecoveryCostModel):
        raise TypeError("cost_model must be a RecoveryCostModel")
    if not isinstance(targets, ReliabilityTargets):
        raise TypeError("targets must be ReliabilityTargets")

    _validate_m65_inputs(graph, cost_model, targets, max_plans)

    vertices = ambiguity_set.vertices()
    if not vertices:
        raise ValueError("ambiguity set must contain at least one vertex")

    action_choices = (RecoveryAction.PRESERVE, RecoveryAction.RECOMPUTE)
    best_key: tuple[float, int, tuple[int, ...]] | None = None
    best_plan: RecoveryPlan | None = None
    best_worst_case: float | None = None
    best_worst_case_parameters: RobustParameterPoint | None = None
    best_cost: float | None = None
    best_recompute_count: int | None = None
    feasible_count = 0
    total_plans = 1 << len(graph.artifact_ids)

    for actions in product(action_choices, repeat=len(graph.artifact_ids)):
        plan = RecoveryPlan(dict(zip(graph.artifact_ids, actions)))

        # Stable tie-breaking among equal worst-case vertices follows the
        # canonical parameter order and endpoint order returned by vertices().
        vertex_results = [
            (all_artifact_reliability(plan, vertex), vertex)
            for vertex in vertices
        ]
        worst_reliability, worst_parameters = min(
            vertex_results,
            key=lambda item: (
                item[0],
                tuple(item[1].as_mapping()[name] for name in PARAMETER_NAMES),
            ),
        )

        direct_cost = math.fsum(
            cost_model.action_cost(artifact_id, action)
            for artifact_id, action in plan.actions.items()
        )
        recompute_count = sum(
            action is RecoveryAction.RECOMPUTE
            for action in plan.actions.values()
        )

        if worst_reliability < targets.all_artifacts:
            continue
        if (
            targets.action_budget is not None
            and direct_cost > targets.action_budget
        ):
            continue

        feasible_count += 1
        signature = tuple(
            0 if action is RecoveryAction.PRESERVE else 1
            for action in actions
        )
        candidate_key = (direct_cost, recompute_count, signature)
        if best_key is None or candidate_key < best_key:
            best_key = candidate_key
            best_plan = plan
            best_worst_case = worst_reliability
            best_worst_case_parameters = worst_parameters
            best_cost = direct_cost
            best_recompute_count = recompute_count

    if best_plan is None:
        return RobustOptimizationResult(
            status=OptimizationStatus.INFEASIBLE,
            selected_plan=None,
            worst_case_all_artifact_reliability=None,
            worst_case_parameters=None,
            direct_action_cost=None,
            recompute_count=None,
            plans_evaluated=total_plans,
            feasible_plan_count=0,
            vertices_per_plan=len(vertices),
            vertex_evaluations=total_plans * len(vertices),
        )

    return RobustOptimizationResult(
        status=OptimizationStatus.OPTIMAL,
        selected_plan=best_plan,
        worst_case_all_artifact_reliability=best_worst_case,
        worst_case_parameters=best_worst_case_parameters,
        direct_action_cost=best_cost,
        recompute_count=best_recompute_count,
        plans_evaluated=total_plans,
        feasible_plan_count=feasible_count,
        vertices_per_plan=len(vertices),
        vertex_evaluations=total_plans * len(vertices),
    )
