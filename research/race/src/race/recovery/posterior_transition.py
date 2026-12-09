"""Posterior-state transition optimizer for selective artifact recovery.

Unlike action-ID prerequisite constraints, this optimizer evaluates the
post-recovery validity of semantic prerequisites in each posterior state.
It is exact only over the supplied finite action set and posterior scenarios.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
import math
from typing import Mapping

from race.recovery.planner import (
    RecoveryAction,
    RecoveryActionOption,
    RecoveryInteraction,
    RecoveryProblem,
)
from race.validity.conditioned import DependencyConditionedAssessment


@dataclass(frozen=True)
class PosteriorTransitionPlan:
    selected_options: tuple[RecoveryActionOption, ...]
    expected_cost: float
    predicted_task_success_probability: float
    predicted_objective_success_probability: float
    predicted_all_artifact_success_probability: float
    objective_artifact_ids: tuple[str, ...]
    target_reliability: float
    reliability_margin: float
    objective_reliability_margin: float
    minimum_all_artifact_reliability: float
    all_artifact_reliability_margin: float
    completeness_feasible_combinations: int
    joint_reliability_feasible_combinations: int
    evaluated_combinations: int
    feasible_combinations: int
    reliability_feasible_combinations: int
    optimizer_version: str
    posterior_state_count: int
    assumptions: tuple[str, ...]


class PosteriorTransitionRecoveryOptimizer:
    """Exact small-instance optimizer with state-dependent action semantics."""

    VERSION = "posterior-transition-exact-bitset-0.3.0"
    _PROBABILITY_CHUNK_BITS = 8

    @classmethod
    def _probability_chunk_tables(
        cls, probabilities: tuple[float, ...]
    ) -> tuple[tuple[float, ...], ...]:
        """Precompute exact subset masses for small contiguous state blocks.

        Each table contains all 2**8 subset sums for one block of posterior
        states. This lets candidate plans aggregate a state bitmask with a
        small number of table lookups instead of scanning every posterior
        state for every candidate.
        """
        chunk_width = cls._PROBABILITY_CHUNK_BITS
        tables = []
        for start in range(0, len(probabilities), chunk_width):
            block = probabilities[start:start + chunk_width]
            table = [0.0] * (1 << len(block))
            for subset in range(1, len(table)):
                least_bit = subset & -subset
                index = least_bit.bit_length() - 1
                table[subset] = table[subset ^ least_bit] + block[index]
            tables.append(tuple(table))
        return tuple(tables)

    @classmethod
    def _probability_mass(
        cls,
        state_mask: int,
        probability_tables: tuple[tuple[float, ...], ...],
    ) -> float:
        """Return posterior mass for a bitmask of valid posterior states."""
        chunk_mask = (1 << cls._PROBABILITY_CHUNK_BITS) - 1
        chunk_width = cls._PROBABILITY_CHUNK_BITS
        return math.fsum(
            table[(state_mask >> (chunk_index * chunk_width)) & chunk_mask]
            for chunk_index, table in enumerate(probability_tables)
        )

    @staticmethod
    def _topological_order(
        artifact_ids: tuple[str, ...],
        semantic_dependency_pairs: tuple[tuple[str, str], ...],
    ) -> tuple[str, ...]:
        known = set(artifact_ids)
        children: dict[str, set[str]] = {item: set() for item in artifact_ids}
        indegree = {item: 0 for item in artifact_ids}
        seen_edges: set[tuple[str, str]] = set()
        for parent, child in semantic_dependency_pairs:
            if parent not in known or child not in known:
                raise ValueError("Semantic dependency edges must reference known artifacts")
            if parent == child or (parent, child) in seen_edges:
                raise ValueError("Semantic dependency edges must be unique and non-reflexive")
            seen_edges.add((parent, child))
            children[parent].add(child)
            indegree[child] += 1
        ready = sorted(item for item, degree in indegree.items() if degree == 0)
        order: list[str] = []
        while ready:
            current = ready.pop(0)
            order.append(current)
            for child in sorted(children[current]):
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
                    ready.sort()
        if len(order) != len(artifact_ids):
            raise ValueError("Semantic dependency graph must be acyclic")
        return tuple(order)

    @staticmethod
    def _transition(
        invalid_initial: frozenset[str],
        selected_by_artifact: Mapping[str, RecoveryActionOption],
        order: tuple[str, ...],
        semantic_parents: Mapping[str, set[str]],
    ) -> dict[str, bool]:
        final_valid: dict[str, bool] = {}
        for artifact_id in order:
            action = selected_by_artifact[artifact_id].action
            if action == RecoveryAction.PRESERVE:
                final_valid[artifact_id] = artifact_id not in invalid_initial
            elif action == RecoveryAction.RECOMPUTE:
                final_valid[artifact_id] = all(
                    final_valid[parent] for parent in semantic_parents[artifact_id]
                )
            else:
                raise ValueError(
                    "Posterior transition optimizer currently supports PRESERVE and RECOMPUTE only"
                )
        return final_valid

    def optimize(
        self,
        assessment: DependencyConditionedAssessment,
        problem: RecoveryProblem,
        *,
        semantic_dependency_pairs: tuple[tuple[str, str], ...],
        required_artifact_ids: tuple[str, ...],
        target_reliability: float,
        objective_artifact_ids: tuple[str, ...] | None = None,
        minimum_all_artifact_reliability: float = 0.0,
        max_combinations: int = 100_000,
    ) -> PosteriorTransitionPlan:
        if not math.isfinite(target_reliability) or not 0.0 < target_reliability <= 1.0:
            raise ValueError("target_reliability must be finite and in (0, 1]")
        if (
            isinstance(minimum_all_artifact_reliability, bool)
            or not isinstance(minimum_all_artifact_reliability, (int, float))
            or not math.isfinite(minimum_all_artifact_reliability)
            or not 0.0 <= minimum_all_artifact_reliability <= 1.0
        ):
            raise ValueError("minimum_all_artifact_reliability must be finite and in [0, 1]")
        minimum_all_artifact_reliability = float(minimum_all_artifact_reliability)
        if max_combinations <= 0:
            raise ValueError("max_combinations must be greater than zero")
        artifact_ids = tuple(problem.artifact_ids)
        known = set(artifact_ids)
        if (
            not required_artifact_ids
            or len(set(required_artifact_ids)) != len(required_artifact_ids)
            or set(required_artifact_ids) - known
        ):
            raise ValueError("Required artifact IDs must be unique, non-empty, and a subset of the problem")
        if objective_artifact_ids is None:
            objective_artifact_ids = required_artifact_ids
        if (
            not objective_artifact_ids
            or len(set(objective_artifact_ids)) != len(objective_artifact_ids)
            or set(objective_artifact_ids) - known
        ):
            raise ValueError(
                "Objective artifact IDs must be unique, non-empty, and a subset of the problem"
            )
        assessed = {item.artifact_id for item in assessment.artifact_estimates}
        if assessed != known:
            raise ValueError("Assessment and recovery problem must cover identical artifacts")
        if not assessment.joint_states:
            raise ValueError("Assessment must contain posterior joint states")

        states: list[tuple[frozenset[str], float]] = []
        seen_states: set[frozenset[str]] = set()
        for state in assessment.joint_states:
            invalid = frozenset(state.invalid_artifact_ids)
            if not invalid.issubset(known) or invalid in seen_states:
                raise ValueError("Posterior states must be unique and reference known artifacts")
            if not math.isfinite(state.probability) or state.probability <= 0.0:
                raise ValueError("Posterior state probabilities must be finite and positive")
            seen_states.add(invalid)
            states.append((invalid, state.probability))
        posterior_mass = math.fsum(probability for _, probability in states)
        if not math.isclose(posterior_mass, 1.0, rel_tol=0.0, abs_tol=1e-9):
            raise ValueError("Posterior state probabilities must sum to one")
        # The estimator's normalized floating-point weights can sum to
        # 1 +/- a few ulps. Normalize once here so every downstream event
        # probability remains in [0, 1], including the event containing all
        # posterior states.
        states = [
            (invalid, probability / posterior_mass)
            for invalid, probability in states
        ]

        order = self._topological_order(artifact_ids, semantic_dependency_pairs)
        semantic_parents: dict[str, set[str]] = {item: set() for item in artifact_ids}
        for parent, child in semantic_dependency_pairs:
            semantic_parents[child].add(parent)

        options_by_artifact: dict[str, tuple[RecoveryActionOption, ...]] = {}
        for artifact_id in artifact_ids:
            candidates = tuple(sorted(
                (item for item in problem.options if item.artifact_id == artifact_id),
                key=lambda item: item.option_id,
            ))
            if not candidates:
                raise ValueError(f"Artifact {artifact_id} has no action candidates")
            if any(item.action not in {RecoveryAction.PRESERVE, RecoveryAction.RECOMPUTE} for item in candidates):
                raise ValueError("Only PRESERVE and RECOMPUTE actions are supported")
            options_by_artifact[artifact_id] = candidates

        combination_count = math.prod(len(items) for items in options_by_artifact.values())
        if combination_count > max_combinations:
            raise ValueError(
                f"Candidate space has {combination_count} combinations; limit is {max_combinations}"
            )
        option_ids = {item.option_id for item in problem.options}
        interactions: dict[tuple[str, str], RecoveryInteraction] = {
            tuple(sorted((item.option_a, item.option_b))): item
            for item in problem.interactions
        }
        # Encode each posterior state's initial validity as one bit. A plan's
        # final validity for every artifact can then be computed with integer
        # intersections over posterior states, rather than re-running the
        # Python transition interpreter for every state/candidate pair.
        probabilities = tuple(probability for _, probability in states)
        probability_tables = self._probability_chunk_tables(probabilities)
        all_states_mask = (1 << len(states)) - 1
        preserve_valid_masks = {
            artifact_id: sum(
                1 << state_index
                for state_index, (invalid_initial, _) in enumerate(states)
                if artifact_id not in invalid_initial
            )
            for artifact_id in artifact_ids
        }

        best_key: tuple[float, tuple[str, ...]] | None = None
        best_selection: tuple[RecoveryActionOption, ...] | None = None
        best_task_reliability = 0.0
        best_objective_reliability = 0.0
        best_all_reliability = 0.0
        best_cost = 0.0
        evaluated = feasible_count = reliability_feasible_count = 0
        completeness_feasible_count = joint_reliability_feasible_count = 0

        for combination in product(*(options_by_artifact[item] for item in artifact_ids)):
            evaluated += 1
            selected_ids = {item.option_id for item in combination}
            selected_by_artifact = {item.artifact_id: item for item in combination}
            if any(
                not set(item.requires_option_ids).issubset(selected_ids)
                or bool(set(item.conflicts_with_option_ids) & selected_ids)
                for item in combination
            ):
                continue
            interaction_cost = 0.0
            compatible = True
            for index, left in enumerate(combination):
                for right in combination[index + 1:]:
                    interaction = interactions.get(tuple(sorted((left.option_id, right.option_id))))
                    if interaction:
                        if not interaction.compatible:
                            compatible = False
                            break
                        interaction_cost += interaction.additional_cost
                if not compatible:
                    break
            if not compatible:
                continue
            feasible_count += 1

            final_valid_masks: dict[str, int] = {}
            for artifact_id in order:
                selected_action = selected_by_artifact[artifact_id].action
                if selected_action == RecoveryAction.PRESERVE:
                    final_valid_masks[artifact_id] = preserve_valid_masks[artifact_id]
                else:
                    valid_mask = all_states_mask
                    for parent_id in semantic_parents[artifact_id]:
                        valid_mask &= final_valid_masks[parent_id]
                    final_valid_masks[artifact_id] = valid_mask

            task_valid_mask = all_states_mask
            for artifact_id in required_artifact_ids:
                task_valid_mask &= final_valid_masks[artifact_id]
            objective_valid_mask = all_states_mask
            for artifact_id in objective_artifact_ids:
                objective_valid_mask &= final_valid_masks[artifact_id]
            all_artifacts_valid_mask = all_states_mask
            for artifact_id in artifact_ids:
                all_artifacts_valid_mask &= final_valid_masks[artifact_id]

            # Aggregate posterior mass from precomputed 8-state subset tables.
            # This preserves exhaustive candidate evaluation and all posterior
            # weights while avoiding a full state-by-state transition loop.
            task_reliability = min(
                1.0, self._probability_mass(task_valid_mask, probability_tables)
            )
            objective_reliability = min(
                1.0, self._probability_mass(objective_valid_mask, probability_tables)
            )
            all_reliability = min(
                1.0, self._probability_mass(all_artifacts_valid_mask, probability_tables)
            )
            objective_ok = objective_reliability + 1e-12 >= target_reliability
            completeness_ok = all_reliability + 1e-12 >= minimum_all_artifact_reliability
            if objective_ok:
                reliability_feasible_count += 1
            if completeness_ok:
                completeness_feasible_count += 1
            if not (objective_ok and completeness_ok):
                continue
            joint_reliability_feasible_count += 1
            cost = sum(item.direct_cost for item in combination) + interaction_cost
            tie_break = tuple(item.option_id for item in combination)
            key = (cost, tie_break)
            if best_key is None or key < best_key:
                best_key = key
                best_selection = tuple(combination)
                best_task_reliability = task_reliability
                best_objective_reliability = objective_reliability
                best_all_reliability = all_reliability
                best_cost = cost

        if best_selection is None:
            raise ValueError(
                "No action plan meets "
                f"objective reliability target {target_reliability:.6f} "
                "and all-artifact reliability target "
                f"{minimum_all_artifact_reliability:.6f}"
            )
        return PosteriorTransitionPlan(
            selected_options=best_selection,
            expected_cost=best_cost,
            predicted_task_success_probability=best_task_reliability,
            predicted_objective_success_probability=best_objective_reliability,
            predicted_all_artifact_success_probability=best_all_reliability,
            objective_artifact_ids=tuple(objective_artifact_ids),
            target_reliability=target_reliability,
            reliability_margin=best_task_reliability - target_reliability,
            objective_reliability_margin=best_objective_reliability - target_reliability,
            minimum_all_artifact_reliability=minimum_all_artifact_reliability,
            all_artifact_reliability_margin=best_all_reliability - minimum_all_artifact_reliability,
            completeness_feasible_combinations=completeness_feasible_count,
            joint_reliability_feasible_combinations=joint_reliability_feasible_count,
            evaluated_combinations=evaluated,
            feasible_combinations=feasible_count,
            reliability_feasible_combinations=reliability_feasible_count,
            optimizer_version=self.VERSION,
            posterior_state_count=len(states),
            assumptions=(
                "Posterior joint states and probabilities are supplied by the conditioned validity estimator.",
                "PRESERVE retains the artifact's initial validity in each posterior state.",
                "RECOMPUTE succeeds exactly when all declared semantic prerequisites are valid after their selected actions.",
                "Recomputation has deterministic synthetic outcomes; stochastic action failures are not modeled.",
                "Expected cost is the sum of selected direct action costs and explicit pairwise interaction costs.",
                "Required-task, declared objective-scope, and all-artifact reliability are distinct posterior-weighted quantities.",
                "The objective reliability constraint is enforced over objective_artifact_ids; when omitted, this defaults to required_artifact_ids for backward compatibility.",
                "The optional all-artifact completeness constraint is enforced over every artifact in the recovery problem; its default of zero preserves prior behavior.",
                "The plan is exact only within the finite candidate set and is not calibrated without held-out validation.",
            ),
        )
