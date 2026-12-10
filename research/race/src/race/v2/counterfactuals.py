"""Deterministic, analytically specified RACE v2 counterfactual scenarios."""

from __future__ import annotations

from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets
from race.v2.experiment import RecoveryScenario
from race.v2.probability_models import (
    ExecutionContextState,
    JointIntegrityBelief,
    SharedExecutionContext,
)
from race.v2.transition_engine import DependencyGraph, RecomputeReliability


COUNTERFACTUAL_SCENARIO_IDS = (
    "CF-01-preserve-valid",
    "CF-02-repair-invalid",
    "CF-03-correlated-recovery",
    "CF-04-upstream-corruption",
    "CF-05-task-only",
    "CF-05-completeness",
    "CF-06-budget",
    "CF-07-infeasible",
    "CF-08-correlated-belief",
    "CF-08-independent-belief",
)


def _scenario(
    *,
    scenario_id: str,
    group_id: str,
    artifact_ids: tuple[str, ...],
    prerequisites: dict[str, tuple[str, ...]],
    observed: dict[tuple[bool, ...], float],
    reference: dict[tuple[bool, ...], float] | None = None,
    contexts: tuple[ExecutionContextState, ...] | None = None,
    recompute_by_context: dict[str, dict[str, float]] | None = None,
    task_artifact_id: str,
    critical_artifact_ids: tuple[str, ...],
    targets: ReliabilityTargets,
    recompute_cost: float = 1.0,
) -> RecoveryScenario:
    context_states = contexts or (ExecutionContextState("normal", 1.0),)
    context_names = tuple(item.name for item in context_states)
    if recompute_by_context is None:
        recompute_by_context = {
            artifact_id: {name: 0.99 for name in context_names}
            for artifact_id in artifact_ids
        }
    return RecoveryScenario(
        scenario_id=scenario_id,
        group_id=group_id,
        observed_belief=JointIntegrityBelief(artifact_ids, observed),
        reference_belief=JointIntegrityBelief(artifact_ids, observed if reference is None else reference),
        graph=DependencyGraph(prerequisites),
        execution_context=SharedExecutionContext(context_states),
        recompute_reliability=RecomputeReliability(recompute_by_context),
        cost_model=RecoveryCostModel(
            {artifact_id: 0.0 for artifact_id in artifact_ids},
            {artifact_id: recompute_cost for artifact_id in artifact_ids},
        ),
        task_artifact_id=task_artifact_id,
        critical_artifact_ids=critical_artifact_ids,
        targets=targets,
    )


def build_counterfactual_scenarios() -> tuple[RecoveryScenario, ...]:
    """Build the eight documented CF cases as ten paired scenario instances.

    CF-05 has task-only and completeness variants. CF-08 has correlated and
    independent joint beliefs with identical artifact marginals. All values
    are synthetic design parameters, not calibrated measurements.
    """
    scenarios = (
        # CF-01: preserving a 0.99-valid artifact dominates a 0.70 recompute.
        _scenario(
            scenario_id="CF-01-preserve-valid",
            group_id="CF-01",
            artifact_ids=("final",),
            prerequisites={"final": ()},
            observed={(True,): 0.99, (False,): 0.01},
            recompute_by_context={"final": {"normal": 0.70}},
            task_artifact_id="final",
            critical_artifact_ids=("final",),
            targets=ReliabilityTargets(task=0.95),
        ),
        # CF-02: an invalid artifact must be recomputed to meet the target.
        _scenario(
            scenario_id="CF-02-repair-invalid",
            group_id="CF-02",
            artifact_ids=("final",),
            prerequisites={"final": ()},
            observed={(False,): 1.0},
            recompute_by_context={"final": {"normal": 0.99}},
            task_artifact_id="final",
            critical_artifact_ids=("final",),
            targets=ReliabilityTargets(task=0.95),
        ),
        # CF-03: two recomputations share one latent execution context.
        _scenario(
            scenario_id="CF-03-correlated-recovery",
            group_id="CF-03",
            artifact_ids=("A", "B"),
            prerequisites={"A": (), "B": ()},
            observed={(True, True): 1.0},
            contexts=(
                ExecutionContextState("healthy", 0.9),
                ExecutionContextState("degraded", 0.1),
            ),
            recompute_by_context={
                "A": {"healthy": 0.99, "degraded": 0.10},
                "B": {"healthy": 0.99, "degraded": 0.10},
            },
            task_artifact_id="A",
            critical_artifact_ids=("A", "B"),
            targets=ReliabilityTargets(),
        ),
        # CF-04: E -> P -> F, with P's initial validity conditioned on E.
        _scenario(
            scenario_id="CF-04-upstream-corruption",
            group_id="CF-04",
            artifact_ids=("E", "P", "F"),
            prerequisites={"E": (), "P": ("E",), "F": ("P",)},
            # The policy sees an overconfident belief; the evaluator retains
            # the hidden-corruption reference distribution below.
            observed={
                (True, True, True): 0.9400,
                (True, False, False): 0.0100,
                (False, True, True): 0.0025,
                (False, False, False): 0.0475,
            },
            reference={
                (True, True, True): 0.792,
                (True, False, False): 0.008,
                (False, True, True): 0.010,
                (False, False, False): 0.190,
            },
            task_artifact_id="F",
            critical_artifact_ids=("E", "P", "F"),
            targets=ReliabilityTargets(task=0.95),
        ),
        # CF-05a: invalid independent log is irrelevant to task-only success.
        _scenario(
            scenario_id="CF-05-task-only",
            group_id="CF-05",
            artifact_ids=("F", "L"),
            prerequisites={"F": (), "L": ()},
            observed={(True, False): 1.0},
            recompute_by_context={"F": {"normal": 1.0}, "L": {"normal": 1.0}},
            task_artifact_id="F",
            critical_artifact_ids=("F",),
            targets=ReliabilityTargets(task=1.0),
        ),
        # CF-05b: completeness makes the same invalid log relevant.
        _scenario(
            scenario_id="CF-05-completeness",
            group_id="CF-05",
            artifact_ids=("F", "L"),
            prerequisites={"F": (), "L": ()},
            observed={(True, False): 1.0},
            recompute_by_context={"F": {"normal": 1.0}, "L": {"normal": 1.0}},
            task_artifact_id="F",
            critical_artifact_ids=("F",),
            targets=ReliabilityTargets(task=1.0, all_artifacts=1.0),
        ),
        # CF-06: the single required recomputation exactly meets the budget.
        _scenario(
            scenario_id="CF-06-budget",
            group_id="CF-06",
            artifact_ids=("final",),
            prerequisites={"final": ()},
            observed={(False,): 1.0},
            recompute_by_context={"final": {"normal": 0.99}},
            task_artifact_id="final",
            critical_artifact_ids=("final",),
            targets=ReliabilityTargets(task=0.95, action_budget=1.0),
        ),
        # CF-07: no available plan reaches the requested 0.95 reliability.
        _scenario(
            scenario_id="CF-07-infeasible",
            group_id="CF-07",
            artifact_ids=("final",),
            prerequisites={"final": ()},
            observed={(False,): 1.0},
            recompute_by_context={"final": {"normal": 0.80}},
            task_artifact_id="final",
            critical_artifact_ids=("final",),
            targets=ReliabilityTargets(task=0.95),
        ),
        # CF-08a: correlated joint belief, both marginals are 0.9.
        _scenario(
            scenario_id="CF-08-correlated-belief",
            group_id="CF-08",
            artifact_ids=("A", "B"),
            prerequisites={"A": (), "B": ()},
            observed={(True, True): 0.90, (False, False): 0.10},
            recompute_by_context={"A": {"normal": 0.99}, "B": {"normal": 0.99}},
            task_artifact_id="A",
            critical_artifact_ids=("A", "B"),
            targets=ReliabilityTargets(all_artifacts=0.85),
        ),
        # CF-08b: independent joint belief with the same two marginals.
        _scenario(
            scenario_id="CF-08-independent-belief",
            group_id="CF-08",
            artifact_ids=("A", "B"),
            prerequisites={"A": (), "B": ()},
            observed={
                (True, True): 0.81,
                (True, False): 0.09,
                (False, True): 0.09,
                (False, False): 0.01,
            },
            recompute_by_context={"A": {"normal": 0.99}, "B": {"normal": 0.99}},
            task_artifact_id="A",
            critical_artifact_ids=("A", "B"),
            targets=ReliabilityTargets(all_artifacts=0.85),
        ),
    )
    if tuple(item.scenario_id for item in scenarios) != COUNTERFACTUAL_SCENARIO_IDS:
        raise RuntimeError("counterfactual scenario registry does not match its declared IDs")
    return scenarios
