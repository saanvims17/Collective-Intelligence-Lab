"""Exact dependency-conditioned Bayesian inference for artifact validity.

The model is a binary Bayesian network over artifact invalidity. Root priors
come from ArtifactValidityInput; non-root conditional failure tables specify
P(child invalid | exact joint parent-invalid state). Local verification
observations enter as likelihood factors. Inference is exact enumeration and
is intentionally bounded to small graphs.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations, product
import math

from pydantic import BaseModel, ConfigDict, Field, model_validator

from race.artifacts.models import VerificationResult
from race.validity.evidence import EvidenceObservation
from race.validity.observations import ArtifactObservationBatch


class ConditionalFailureRow(BaseModel):
    """One row of a node's conditional failure probability table."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    parent_invalid_ids: tuple[str, ...] = ()
    probability_invalid: float = Field(ge=0.0, le=1.0)


class ConditionalFailureTable(BaseModel):
    """Complete CPT for a non-root artifact, keyed by failed prerequisites."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact_id: str = Field(min_length=1)
    parent_artifact_ids: tuple[str, ...] = Field(min_length=1)
    rows: tuple[ConditionalFailureRow, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_complete_table(self) -> "ConditionalFailureTable":
        parents = set(self.parent_artifact_ids)
        if len(parents) != len(self.parent_artifact_ids):
            raise ValueError("Conditional table parent IDs must be unique")
        if self.artifact_id in parents:
            raise ValueError("An artifact cannot be its own conditional parent")
        if len(parents) > 12:
            raise ValueError("Exact CPTs are limited to at most 12 parents per artifact")
        observed: set[frozenset[str]] = set()
        for row in self.rows:
            failed = frozenset(row.parent_invalid_ids)
            if len(failed) != len(row.parent_invalid_ids):
                raise ValueError("Parent-invalid IDs in a CPT row must be unique")
            if not failed.issubset(parents):
                raise ValueError("CPT row references an ID outside its parent set")
            if failed in observed:
                raise ValueError("Conditional table contains duplicate parent-state rows")
            observed.add(failed)
        expected = {
            frozenset(parent for parent, is_invalid in zip(self.parent_artifact_ids, states) if is_invalid)
            for states in product((False, True), repeat=len(self.parent_artifact_ids))
        }
        if observed != expected:
            raise ValueError("Conditional table must contain exactly one row for every parent state")
        return self

    def probability_for(self, invalid_parent_ids: set[str]) -> float:
        key = frozenset(invalid_parent_ids)
        for row in self.rows:
            if frozenset(row.parent_invalid_ids) == key:
                return row.probability_invalid
        raise KeyError(f"No CPT row for parent state {sorted(key)}")


@dataclass(frozen=True)
class ConditionedArtifactEstimate:
    artifact_id: str
    probability_invalid: float
    probability_valid: float
    evidence_ids_used: tuple[str, ...]


@dataclass(frozen=True)
class ConditionedPairwiseEstimate:
    artifact_a: str
    artifact_b: str
    joint_probability_invalid: float
    failure_correlation: float | None


@dataclass(frozen=True)
class ConditionedJointState:
    """One posterior joint assignment; True/invalid artifacts are listed explicitly."""

    invalid_artifact_ids: tuple[str, ...]
    probability: float


@dataclass(frozen=True)
class DependencyConditionedAssessment:
    task_id: str
    artifact_estimates: tuple[ConditionedArtifactEstimate, ...]
    pairwise_estimates: tuple[ConditionedPairwiseEstimate, ...]
    joint_states: tuple[ConditionedJointState, ...]
    assignment_count: int
    estimator_version: str
    calibrated: bool
    assumptions: tuple[str, ...]

    def by_artifact_id(self) -> dict[str, ConditionedArtifactEstimate]:
        return {item.artifact_id: item for item in self.artifact_estimates}


class DependencyConditionedEvidenceEstimator:
    """Exact posterior inference for small dependency DAGs with local evidence."""

    VERSION = "dependency-conditioned-exact-0.1.0"

    def __init__(self, *, max_artifacts: int = 18) -> None:
        if max_artifacts <= 0:
            raise ValueError("max_artifacts must be positive")
        self.max_artifacts = max_artifacts

    @staticmethod
    def _topological_order(batch: ArtifactObservationBatch) -> tuple[str, ...]:
        records = batch.by_artifact_id()
        indegree = {artifact_id: len(item.dependency_artifact_ids) for artifact_id, item in records.items()}
        children = {artifact_id: [] for artifact_id in records}
        for child_id, item in records.items():
            for parent_id in item.dependency_artifact_ids:
                children[parent_id].append(child_id)
        ready = sorted(item for item, degree in indegree.items() if degree == 0)
        order: list[str] = []
        while ready:
            node = ready.pop(0)
            order.append(node)
            for child in sorted(children[node]):
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
                    ready.sort()
        if len(order) != len(records):
            raise ValueError("Dependency-conditioned inference requires an acyclic dependency graph")
        return tuple(order)

    @staticmethod
    def _selected_evidence(
        observations: tuple[EvidenceObservation, ...],
    ) -> tuple[tuple[EvidenceObservation, float], ...]:
        grouped: dict[str, list[tuple[EvidenceObservation, float]]] = {}
        for observation in observations:
            if observation.result == VerificationResult.PASS:
                ratio = observation.assumed_sensitivity / (1.0 - observation.assumed_specificity)
            elif observation.result == VerificationResult.FAIL:
                ratio = (1.0 - observation.assumed_sensitivity) / observation.assumed_specificity
            else:
                ratio = 1.0
            grouped.setdefault(observation.dependence_group, []).append((observation, math.log(ratio)))
        selected = []
        for group in sorted(grouped):
            observation, contribution = sorted(
                grouped[group], key=lambda item: (-abs(item[1]), item[0].evidence_id)
            )[0]
            selected.append((observation, contribution))
        return tuple(selected)

    def assess(
        self,
        *,
        batch: ArtifactObservationBatch,
        conditional_tables: tuple[ConditionalFailureTable, ...] = (),
        include_pairwise: bool = True,
    ) -> DependencyConditionedAssessment:
        if len(batch.artifacts) > self.max_artifacts:
            raise ValueError(
                f"Exact inference supports at most {self.max_artifacts} artifacts; "
                f"received {len(batch.artifacts)}"
            )
        records = batch.by_artifact_id()
        order = self._topological_order(batch)
        tables_by_id = {table.artifact_id: table for table in conditional_tables}
        if len(tables_by_id) != len(conditional_tables):
            raise ValueError("Conditional failure tables must have unique artifact IDs")
        unknown_tables = set(tables_by_id) - set(records)
        if unknown_tables:
            raise ValueError(f"Conditional tables reference unknown artifacts: {sorted(unknown_tables)}")

        for artifact_id in order:
            parents = records[artifact_id].dependency_artifact_ids
            table = tables_by_id.get(artifact_id)
            if parents and table is None:
                raise ValueError(f"Missing conditional failure table for dependent artifact {artifact_id}")
            if not parents and table is not None:
                raise ValueError(f"Root artifact {artifact_id} must use its explicit prior, not a CPT")
            if table is not None and set(table.parent_artifact_ids) != set(parents):
                raise ValueError(
                    f"Conditional table parents for {artifact_id} must match observed dependencies exactly"
                )

        selected_evidence = {
            artifact_id: self._selected_evidence(item.evidence)
            for artifact_id, item in records.items()
        }
        artifact_ids = tuple(sorted(records))
        log_weights: list[float] = []
        assignments: list[dict[str, bool]] = []

        for state_tuple in product((False, True), repeat=len(artifact_ids)):
            state = dict(zip(artifact_ids, state_tuple))
            log_weight = 0.0
            possible = True
            for artifact_id in order:
                record = records[artifact_id]
                parents = set(record.dependency_artifact_ids)
                if parents:
                    table = tables_by_id[artifact_id]
                    p_invalid = table.probability_for(
                        {parent for parent in parents if state[parent]}
                    )
                else:
                    p_invalid = 1.0 - record.prior_probability_valid
                p_state = p_invalid if state[artifact_id] else 1.0 - p_invalid
                if p_state == 0.0:
                    possible = False
                    break
                log_weight += math.log(p_state)

                # Evidence likelihood ratio is P(e | valid) / P(e | invalid).
                # The invalid-state likelihood is the unit reference factor.
                if not state[artifact_id]:
                    log_weight += sum(value for _, value in selected_evidence[artifact_id])

            if possible:
                assignments.append(state)
                log_weights.append(log_weight)

        if not log_weights:
            raise ValueError("The supplied conditional model assigns zero probability to every state")
        max_log = max(log_weights)
        unnormalized = [math.exp(value - max_log) for value in log_weights]
        normalizer = sum(unnormalized)
        posterior_weights = [value / normalizer for value in unnormalized]

        marginals = {
            artifact_id: sum(
                weight for state, weight in zip(assignments, posterior_weights) if state[artifact_id]
            )
            for artifact_id in artifact_ids
        }
        evidence_ids = {
            artifact_id: tuple(item.evidence_id for item, _ in selected_evidence[artifact_id])
            for artifact_id in artifact_ids
        }
        joint_states = tuple(
            ConditionedJointState(
                invalid_artifact_ids=tuple(
                    artifact_id for artifact_id in artifact_ids if state[artifact_id]
                ),
                probability=weight,
            )
            for state, weight in zip(assignments, posterior_weights)
        )
        estimates = tuple(
            ConditionedArtifactEstimate(
                artifact_id=artifact_id,
                probability_invalid=marginals[artifact_id],
                probability_valid=1.0 - marginals[artifact_id],
                evidence_ids_used=evidence_ids[artifact_id],
            )
            for artifact_id in artifact_ids
        )

        pairwise = []
        if include_pairwise:
            for artifact_a, artifact_b in combinations(artifact_ids, 2):
                joint = sum(
                    weight for state, weight in zip(assignments, posterior_weights)
                    if state[artifact_a] and state[artifact_b]
                )
                p_a, p_b = marginals[artifact_a], marginals[artifact_b]
                denominator = math.sqrt(p_a * (1.0 - p_a) * p_b * (1.0 - p_b))
                correlation = None if denominator == 0.0 else (joint - p_a * p_b) / denominator
                if correlation is not None:
                    correlation = max(-1.0, min(1.0, correlation))
                pairwise.append(
                    ConditionedPairwiseEstimate(
                        artifact_a=artifact_a,
                        artifact_b=artifact_b,
                        joint_probability_invalid=joint,
                        failure_correlation=correlation,
                    )
                )

        return DependencyConditionedAssessment(
            task_id=batch.task_id,
            artifact_estimates=estimates,
            pairwise_estimates=tuple(pairwise),
            joint_states=joint_states,
            assignment_count=len(assignments),
            estimator_version=self.VERSION,
            calibrated=False,
            assumptions=(
                "The dependency DAG defines a binary Bayesian network over artifact invalidity.",
                "Root-node invalidity priors are 1 - prior_probability_valid from the observation batch.",
                "Each non-root CPT explicitly specifies invalidity conditional on every joint parent-invalid state.",
                "Local evidence likelihoods use supplied sensitivity/specificity assumptions.",
                "Within each artifact and dependence_group, only the strongest absolute log-likelihood contribution is retained.",
                "Selected evidence groups are treated as conditionally independent given that artifact's validity state.",
                "Evidence likelihood factors are local to the artifact carrying the observation; source_artifact_ids are provenance only.",
                "Shared causes must be represented explicitly as common parent nodes in the DAG and their conditional tables.",
                "Exact enumeration is exponential in artifact count and is bounded by max_artifacts.",
                "Posterior probabilities are assumption-driven and are not calibrated without held-out labeled evaluation.",
            ),
        )
