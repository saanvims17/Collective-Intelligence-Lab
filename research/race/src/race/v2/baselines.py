"""Reference recovery policies and belief approximations for RACE v2."""

from __future__ import annotations

from itertools import product

from race.v2.optimizer import OptimizationResult, optimize_recovery
from race.v2.probability_models import JointIntegrityBelief, SharedExecutionContext
from race.v2.transition_engine import (
    DependencyGraph,
    RecomputeReliability,
    RecoveryAction,
    RecoveryPlan,
)
from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets


def preserve_all(graph: DependencyGraph) -> RecoveryPlan:
    """Return the plan that preserves every artifact."""
    return RecoveryPlan({
        artifact_id: RecoveryAction.PRESERVE
        for artifact_id in graph.artifact_ids
    })


def recompute_all(graph: DependencyGraph) -> RecoveryPlan:
    """Return the plan that recomputes every artifact."""
    return RecoveryPlan({
        artifact_id: RecoveryAction.RECOMPUTE
        for artifact_id in graph.artifact_ids
    })


def deterministic_threshold_recovery(
    initial_belief: JointIntegrityBelief,
    graph: DependencyGraph,
    *,
    recompute_below: float = 0.5,
) -> RecoveryPlan:
    """Recompute artifacts whose initial marginal validity is below a threshold.

    This is a deliberately simple deterministic baseline. It does not optimize
    expected cost or enforce reliability constraints.
    """
    if isinstance(recompute_below, bool) or not isinstance(recompute_below, (int, float)):
        raise TypeError("recompute_below must be a real number")
    threshold = float(recompute_below)
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("recompute_below must be between 0 and 1")
    if set(initial_belief.artifact_ids) != set(graph.artifact_ids):
        raise ValueError("initial belief and graph must contain the same artifacts")
    return RecoveryPlan({
        artifact_id: (
            RecoveryAction.RECOMPUTE
            if initial_belief.marginal_validity(artifact_id) < threshold
            else RecoveryAction.PRESERVE
        )
        for artifact_id in graph.artifact_ids
    })


def independent_integrity_belief(
    belief: JointIntegrityBelief,
) -> JointIntegrityBelief:
    """Construct the product-of-marginals approximation to a joint belief.

    This deliberately discards all initial cross-artifact dependence while
    preserving each artifact's marginal validity probability. It is a
    modelling baseline, not a claim that artifact states are independent.
    """
    marginals = tuple(
        belief.marginal_validity(artifact_id)
        for artifact_id in belief.artifact_ids
    )
    probabilities: dict[tuple[bool, ...], float] = {}
    for values in product((False, True), repeat=len(belief.artifact_ids)):
        probability = 1.0
        for value, marginal in zip(values, marginals):
            probability *= marginal if value else (1.0 - marginal)
        if probability > 0.0:
            probabilities[values] = probability
    return JointIntegrityBelief(belief.artifact_ids, probabilities)


def optimize_independent_integrity_approximation(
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
    """Optimize after replacing the initial joint belief with independent marginals.

    The shared execution-context model remains unchanged. This isolates the
    effect of discarding initial artifact-integrity correlations.
    """
    approximated_belief = independent_integrity_belief(initial_belief)
    return optimize_recovery(
        approximated_belief,
        execution_context,
        graph,
        reliability,
        task_artifact_id=task_artifact_id,
        critical_artifact_ids=critical_artifact_ids,
        cost_model=cost_model,
        targets=targets,
        max_plans=max_plans,
    )
