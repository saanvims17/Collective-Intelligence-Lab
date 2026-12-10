"""Exact stochastic transition engine for RACE v2.

The first model uses a finite shared execution context and conditionally
independent per-artifact recomputation outcomes given that context and the
post-action states of semantic prerequisites. This is an explicit modelling
assumption, not an empirical claim.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Mapping

from race.v2.probability_models import (
    JointIntegrityBelief,
    SharedExecutionContext,
    _validate_probability,
    _validate_distribution_total,
)


class RecoveryAction(str, Enum):
    PRESERVE = "preserve"
    RECOMPUTE = "recompute"


@dataclass(frozen=True, slots=True)
class DependencyGraph:
    """A directed acyclic graph mapping each artifact to its prerequisites."""

    prerequisites: Mapping[str, tuple[str, ...]]
    _topological_order: tuple[str, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not isinstance(self.prerequisites, Mapping):
            raise TypeError("prerequisites must be a mapping")
        normalized: dict[str, tuple[str, ...]] = {}
        for artifact_id, parents in self.prerequisites.items():
            if not isinstance(artifact_id, str) or not artifact_id.strip():
                raise ValueError("artifact IDs must be non-empty strings")
            parent_ids = tuple(parents)
            if any(not isinstance(parent, str) or not parent.strip() for parent in parent_ids):
                raise ValueError("prerequisite IDs must be non-empty strings")
            if len(set(parent_ids)) != len(parent_ids):
                raise ValueError(f"duplicate prerequisites for {artifact_id}")
            if artifact_id in parent_ids:
                raise ValueError(f"artifact {artifact_id} cannot depend on itself")
            normalized[artifact_id] = parent_ids
        known = set(normalized)
        unknown = {
            parent for parents in normalized.values() for parent in parents
            if parent not in known
        }
        if unknown:
            raise ValueError(f"unknown prerequisite artifact IDs: {sorted(unknown)}")

        indegree = {node: len(parents) for node, parents in normalized.items()}
        children = {node: [] for node in normalized}
        for child, parents in normalized.items():
            for parent in parents:
                children[parent].append(child)
        ready = [node for node in normalized if indegree[node] == 0]
        order: list[str] = []
        while ready:
            node = ready.pop(0)
            order.append(node)
            for child in children[node]:
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
        if len(order) != len(normalized):
            raise ValueError("dependency graph must be acyclic")
        object.__setattr__(
            self, "prerequisites", MappingProxyType(normalized)
        )
        object.__setattr__(self, "_topological_order", tuple(order))

    @property
    def artifact_ids(self) -> tuple[str, ...]:
        return tuple(self.prerequisites)

    @property
    def topological_order(self) -> tuple[str, ...]:
        return self._topological_order


@dataclass(frozen=True, slots=True)
class RecoveryPlan:
    """Complete immutable action assignment for every artifact."""

    actions: Mapping[str, RecoveryAction]

    def __post_init__(self) -> None:
        if not isinstance(self.actions, Mapping):
            raise TypeError("actions must be a mapping")
        normalized: dict[str, RecoveryAction] = {}
        for artifact_id, action in self.actions.items():
            if not isinstance(artifact_id, str) or not artifact_id.strip():
                raise ValueError("artifact IDs must be non-empty strings")
            try:
                normalized[artifact_id] = RecoveryAction(action)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid recovery action for {artifact_id}") from exc
        if not normalized:
            raise ValueError("recovery plan must contain at least one action")
        object.__setattr__(self, "actions", MappingProxyType(normalized))


@dataclass(frozen=True, slots=True)
class RecomputeReliability:
    """Success probability for each artifact under each shared context."""

    probabilities: Mapping[str, Mapping[str, float]]

    def __post_init__(self) -> None:
        if not isinstance(self.probabilities, Mapping):
            raise TypeError("probabilities must be a mapping")
        normalized: dict[str, Mapping[str, float]] = {}
        for artifact_id, context_probabilities in self.probabilities.items():
            if not isinstance(artifact_id, str) or not artifact_id.strip():
                raise ValueError("artifact IDs must be non-empty strings")
            if not isinstance(context_probabilities, Mapping):
                raise TypeError("each artifact reliability entry must be a mapping")
            validated: dict[str, float] = {}
            for context_name, probability in context_probabilities.items():
                if not isinstance(context_name, str) or not context_name.strip():
                    raise ValueError("context names must be non-empty strings")
                validated[context_name] = _validate_probability(
                    probability,
                    field_name=f"recompute reliability for {artifact_id}/{context_name}",
                )
            if not validated:
                raise ValueError(f"no context reliabilities supplied for {artifact_id}")
            normalized[artifact_id] = MappingProxyType(validated)
        if not normalized:
            raise ValueError("recompute reliability table must not be empty")
        object.__setattr__(self, "probabilities", MappingProxyType(normalized))

    def success_probability(self, artifact_id: str, context_name: str) -> float:
        try:
            contexts = self.probabilities[artifact_id]
        except KeyError as exc:
            raise KeyError(f"missing recompute reliability for {artifact_id}") from exc
        try:
            return contexts[context_name]
        except KeyError as exc:
            raise KeyError(
                f"missing recompute reliability for {artifact_id}/{context_name}"
            ) from exc


def exact_transition(
    initial_belief: JointIntegrityBelief,
    execution_context: SharedExecutionContext,
    graph: DependencyGraph,
    plan: RecoveryPlan,
    reliability: RecomputeReliability,
) -> JointIntegrityBelief:
    """Return the exact final joint integrity distribution for one plan.

    The context is sampled once per execution. Recomputed artifacts are
    processed topologically; a recomputation cannot succeed if any semantic
    prerequisite is invalid after its own action has been applied.
    """
    artifact_ids = graph.artifact_ids
    if set(initial_belief.artifact_ids) != set(artifact_ids):
        raise ValueError("initial belief and dependency graph must contain the same artifacts")
    if set(plan.actions) != set(artifact_ids):
        raise ValueError("recovery plan must specify exactly the graph artifacts")
    if not set(reliability.probabilities).issubset(set(artifact_ids)):
        raise ValueError("reliability table contains unknown artifacts")
    context_names = {state.name for state in execution_context}
    for artifact_id, context_table in reliability.probabilities.items():
        unknown_contexts = set(context_table).difference(context_names)
        if unknown_contexts:
            raise ValueError(
                f"unknown execution contexts for {artifact_id}: {sorted(unknown_contexts)}"
            )

    final_mass: dict[tuple[bool, ...], float] = {}
    belief_indices = {
        artifact_id: index
        for index, artifact_id in enumerate(initial_belief.artifact_ids)
    }
    graph_indices = {
        artifact_id: index for index, artifact_id in enumerate(artifact_ids)
    }

    for initial_state, initial_probability in initial_belief.iter_states():
        initial_values = {
            artifact_id: initial_state.values[belief_indices[artifact_id]]
            for artifact_id in artifact_ids
        }
        for context in execution_context:
            branch_mass: dict[tuple[bool, ...], float] = {
                tuple(initial_values[item] for item in artifact_ids):
                    initial_probability * context.probability
            }
            for artifact_id in graph.topological_order:
                if plan.actions[artifact_id] is RecoveryAction.PRESERVE:
                    continue
                parents = graph.prerequisites[artifact_id]
                next_mass: dict[tuple[bool, ...], float] = {}
                success_probability = reliability.success_probability(
                    artifact_id, context.name
                )
                index = graph_indices[artifact_id]
                for values, mass in branch_mass.items():
                    if not all(values[graph_indices[parent]] for parent in parents):
                        updated = list(values)
                        updated[index] = False
                        key = tuple(updated)
                        next_mass[key] = next_mass.get(key, 0.0) + mass
                        continue
                    for success, outcome_probability in (
                        (True, success_probability),
                        (False, 1.0 - success_probability),
                    ):
                        if outcome_probability == 0.0:
                            continue
                        updated = list(values)
                        updated[index] = success
                        key = tuple(updated)
                        next_mass[key] = (
                            next_mass.get(key, 0.0) + mass * outcome_probability
                        )
                branch_mass = next_mass
            for values, mass in branch_mass.items():
                final_mass[values] = final_mass.get(values, 0.0) + mass

    _validate_distribution_total(
        sum(final_mass.values()), field_name="final transition distribution"
    )
    return JointIntegrityBelief(artifact_ids=artifact_ids, probabilities=final_mass)
