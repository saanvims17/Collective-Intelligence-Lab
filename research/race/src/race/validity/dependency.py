"""Common-cause-aware probabilistic failure propagation over a DAG.

This module estimates marginal and pairwise artifact-invalidity probabilities
using reproducible Monte Carlo simulation. It distinguishes independent
artifact-level risks, shared exogenous causes, and conditional propagation
along dependency edges. Monte Carlo intervals quantify simulation error only;
they do not establish model calibration.
"""
from __future__ import annotations

from itertools import combinations
import math
import random
from typing import Iterable

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DependencyRiskEdge(BaseModel):
    """Directed prerequisite -> dependent failure-transmission relation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prerequisite_id: str = Field(min_length=1)
    dependent_id: str = Field(min_length=1)
    propagation_probability: float = Field(ge=0.0, le=1.0)


class CommonCauseEvent(BaseModel):
    """One shared latent event that can affect several artifacts.

    The event is sampled once per simulation. Conditional artifact effects are
    then sampled using the supplied per-artifact probabilities, inducing
    dependence between affected artifacts through the shared event.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    cause_id: str = Field(min_length=1)
    event_probability: float = Field(ge=0.0, le=1.0)
    conditional_failure_probabilities: dict[str, float] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_conditional_probabilities(self) -> "CommonCauseEvent":
        for artifact_id, probability in self.conditional_failure_probabilities.items():
            if not artifact_id:
                raise ValueError("Common-cause artifact IDs must be non-empty")
            if not 0.0 <= probability <= 1.0:
                raise ValueError("Conditional failure probabilities must be in [0, 1]")
        return self


class DependencyRiskGraph(BaseModel):
    """A validated acyclic graph with prerequisite -> dependent edges."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact_ids: tuple[str, ...] = Field(min_length=1)
    edges: tuple[DependencyRiskEdge, ...] = ()

    @model_validator(mode="after")
    def validate_graph(self) -> "DependencyRiskGraph":
        ids = set(self.artifact_ids)
        if len(ids) != len(self.artifact_ids):
            raise ValueError("Artifact IDs in the dependency graph must be unique")
        if any(not item for item in self.artifact_ids):
            raise ValueError("Artifact IDs must be non-empty")
        pairs: set[tuple[str, str]] = set()
        for edge in self.edges:
            pair = (edge.prerequisite_id, edge.dependent_id)
            if edge.prerequisite_id not in ids or edge.dependent_id not in ids:
                raise ValueError("Dependency edge references an unknown artifact")
            if edge.prerequisite_id == edge.dependent_id:
                raise ValueError("Self-dependencies are not allowed")
            if pair in pairs:
                raise ValueError("Duplicate dependency edges are not allowed")
            pairs.add(pair)
        self.topological_order()
        return self

    def topological_order(self) -> tuple[str, ...]:
        indegree = {artifact_id: 0 for artifact_id in self.artifact_ids}
        outgoing: dict[str, list[str]] = {artifact_id: [] for artifact_id in self.artifact_ids}
        for edge in self.edges:
            outgoing[edge.prerequisite_id].append(edge.dependent_id)
            indegree[edge.dependent_id] += 1
        ready = sorted(node for node, degree in indegree.items() if degree == 0)
        order: list[str] = []
        while ready:
            node = ready.pop(0)
            order.append(node)
            for child in sorted(outgoing[node]):
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
                    ready.sort()
        if len(order) != len(self.artifact_ids):
            raise ValueError("Dependency risk graph must be acyclic")
        return tuple(order)


class ArtifactRiskEstimate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact_id: str
    probability_invalid: float = Field(ge=0.0, le=1.0)
    probability_valid: float = Field(ge=0.0, le=1.0)
    monte_carlo_standard_error: float = Field(ge=0.0)
    monte_carlo_ci_95: tuple[float, float]


class PairwiseRiskEstimate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact_a: str
    artifact_b: str
    joint_probability_invalid: float = Field(ge=0.0, le=1.0)
    failure_correlation: float | None = Field(default=None, ge=-1.0, le=1.0)


class DependencyValidityAssessment(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    seed: int
    samples: int = Field(gt=0)
    estimator_version: str
    artifact_estimates: tuple[ArtifactRiskEstimate, ...]
    pairwise_estimates: tuple[PairwiseRiskEstimate, ...]
    calibrated: bool = False
    assumptions: tuple[str, ...]


class DependencyAwareValidityEstimator:
    """Estimate artifact invalidity with shared causes and edge transmission.

    Direct failure probabilities are modeled as mutually independent residual
    risks. Each common-cause event is sampled once and can affect multiple
    artifacts. Each edge transmits invalidity with its configured conditional
    probability. Edge-transmission trials are independent conditional on the
    sampled upstream failures and common-cause events.
    """

    VERSION = "dependency-monte-carlo-0.1.0"

    def assess(
        self,
        *,
        graph: DependencyRiskGraph,
        direct_failure_probabilities: dict[str, float] | None = None,
        common_causes: Iterable[CommonCauseEvent] = (),
        samples: int = 20_000,
        seed: int = 0,
        include_pairwise: bool = True,
    ) -> DependencyValidityAssessment:
        if samples <= 0:
            raise ValueError("samples must be greater than zero")
        direct = dict(direct_failure_probabilities or {})
        known_ids = set(graph.artifact_ids)
        unknown_direct = set(direct) - known_ids
        if unknown_direct:
            raise ValueError(f"Direct failure risk references unknown artifacts: {sorted(unknown_direct)}")
        for artifact_id, probability in direct.items():
            if not 0.0 <= probability <= 1.0:
                raise ValueError(f"Direct failure probability for {artifact_id} must be in [0, 1]")

        causes = tuple(common_causes)
        cause_ids = [cause.cause_id for cause in causes]
        if len(cause_ids) != len(set(cause_ids)):
            raise ValueError("Common-cause IDs must be unique")
        for cause in causes:
            unknown = set(cause.conditional_failure_probabilities) - known_ids
            if unknown:
                raise ValueError(
                    f"Common cause {cause.cause_id} references unknown artifacts: {sorted(unknown)}"
                )

        order = graph.topological_order()
        incoming: dict[str, list[DependencyRiskEdge]] = {item: [] for item in graph.artifact_ids}
        for edge in graph.edges:
            incoming[edge.dependent_id].append(edge)
        for artifact_edges in incoming.values():
            artifact_edges.sort(key=lambda item: item.prerequisite_id)

        rng = random.Random(seed)
        invalid_counts = {item: 0 for item in graph.artifact_ids}
        pair_counts = (
            {pair: 0 for pair in combinations(sorted(graph.artifact_ids), 2)}
            if include_pairwise else {}
        )

        for _ in range(samples):
            failed = {
                artifact_id
                for artifact_id, probability in sorted(direct.items())
                if rng.random() < probability
            }

            # Sample each shared cause once, then its conditional artifact effects.
            for cause in sorted(causes, key=lambda item: item.cause_id):
                if rng.random() < cause.event_probability:
                    for artifact_id, conditional_probability in sorted(
                        cause.conditional_failure_probabilities.items()
                    ):
                        if rng.random() < conditional_probability:
                            failed.add(artifact_id)

            # A node can fail through any prerequisite edge with a successful
            # transmission draw. Topological order ensures parents are resolved.
            for artifact_id in order:
                if artifact_id in failed:
                    continue
                for edge in incoming[artifact_id]:
                    if (
                        edge.prerequisite_id in failed
                        and rng.random() < edge.propagation_probability
                    ):
                        failed.add(artifact_id)
                        break

            for artifact_id in failed:
                invalid_counts[artifact_id] += 1
            for pair in pair_counts:
                if pair[0] in failed and pair[1] in failed:
                    pair_counts[pair] += 1

        estimates: list[ArtifactRiskEstimate] = []
        probabilities: dict[str, float] = {}
        for artifact_id in sorted(graph.artifact_ids):
            probability_invalid = invalid_counts[artifact_id] / samples
            probabilities[artifact_id] = probability_invalid
            standard_error = math.sqrt(
                probability_invalid * (1.0 - probability_invalid) / samples
            )
            estimates.append(
                ArtifactRiskEstimate(
                    artifact_id=artifact_id,
                    probability_invalid=probability_invalid,
                    probability_valid=1.0 - probability_invalid,
                    monte_carlo_standard_error=standard_error,
                    monte_carlo_ci_95=(
                        max(0.0, probability_invalid - 1.96 * standard_error),
                        min(1.0, probability_invalid + 1.96 * standard_error),
                    ),
                )
            )

        pairwise: list[PairwiseRiskEstimate] = []
        for (artifact_a, artifact_b), count in sorted(pair_counts.items()):
            joint = count / samples
            p_a, p_b = probabilities[artifact_a], probabilities[artifact_b]
            denominator = math.sqrt(p_a * (1.0 - p_a) * p_b * (1.0 - p_b))
            correlation = None if denominator == 0.0 else (joint - p_a * p_b) / denominator
            # Small Monte Carlo excursions can put a computed correlation just
            # outside the mathematical interval; clamp only floating-point noise.
            if correlation is not None:
                correlation = max(-1.0, min(1.0, correlation))
            pairwise.append(
                PairwiseRiskEstimate(
                    artifact_a=artifact_a,
                    artifact_b=artifact_b,
                    joint_probability_invalid=joint,
                    failure_correlation=correlation,
                )
            )

        return DependencyValidityAssessment(
            seed=seed,
            samples=samples,
            estimator_version=self.VERSION,
            artifact_estimates=tuple(estimates),
            pairwise_estimates=tuple(pairwise),
            calibrated=False,
            assumptions=(
                "Residual direct artifact failures are independent across artifacts.",
                "Each common-cause event is sampled once and can induce shared artifact failures.",
                "Conditional artifact effects within a common cause are sampled independently given that cause.",
                "Edge transmission trials are independent conditional on upstream failures and sampled causes.",
                "Monte Carlo confidence intervals quantify simulation error, not model uncertainty or calibration.",
                "An edge probability is P(dependent fails through this edge | prerequisite is invalid).",
            ),
        )
