"""Explicit integration of local Bayesian evidence and dependency risk."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal

from pydantic import BaseModel, ConfigDict, Field

from race.validity.batch_estimator import ArtifactValidityAssessmentBatch
from race.validity.dependency import (
    CommonCauseEvent,
    DependencyAwareValidityEstimator,
    DependencyRiskGraph,
    DependencyValidityAssessment,
)
from race.validity.estimator import ValidityAssessment


class LocalFailureRisk(BaseModel):
    """A local/exogenous failure probability with explicit semantic provenance.

    This value must exclude dependency-propagated invalidity. The scope field is
    deliberately mandatory so a propagated marginal cannot be passed silently.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact_id: str = Field(min_length=1)
    probability_invalid: float = Field(ge=0.0, le=1.0)
    risk_scope: Literal["local_residual_evidence_only"]
    source_estimator_version: str = Field(min_length=1)


@dataclass(frozen=True)
class DependencyIntegratedValidityAssessment:
    """Composite result retaining local posteriors and dependency-aware risks."""

    task_id: str
    local_assessments: ArtifactValidityAssessmentBatch
    local_failure_risks: tuple[LocalFailureRisk, ...]
    dependency_assessment: DependencyValidityAssessment
    risk_scope: str = "local_evidence_plus_explicit_dependency_model"

    def by_artifact_id(self):
        """Return dependency-aware marginal estimates keyed by artifact ID."""
        return {
            item.artifact_id: item
            for item in self.dependency_assessment.artifact_estimates
        }


def local_failure_risk_from_assessment(
    assessment: ValidityAssessment,
    *,
    interpretation: Literal["local_residual_evidence_only"],
) -> LocalFailureRisk:
    """Explicitly interpret a Bayesian posterior as local-only risk.

    The caller is responsible for ensuring the assessment's prior and evidence
    concern residual artifact-local risk and exclude upstream dependencies and
    common-cause mechanisms modeled separately.
    """
    if interpretation != "local_residual_evidence_only":
        raise ValueError("Risk interpretation must be local_residual_evidence_only")
    return LocalFailureRisk(
        artifact_id=assessment.artifact_id,
        probability_invalid=1.0 - assessment.probability_valid,
        risk_scope=interpretation,
        source_estimator_version=assessment.estimator_version,
    )


def assess_dependency_integrated_validity(
    *,
    local_assessments: ArtifactValidityAssessmentBatch,
    graph: DependencyRiskGraph,
    local_failure_risks: Iterable[LocalFailureRisk],
    common_causes: Iterable[CommonCauseEvent] = (),
    samples: int = 20_000,
    seed: int = 0,
    include_pairwise: bool = True,
    estimator: DependencyAwareValidityEstimator | None = None,
) -> DependencyIntegratedValidityAssessment:
    """Combine explicit local risk inputs with common-cause/edge simulation.

    The graph is supplied separately: observation dependencies are not
    automatically treated as semantic invalidity-propagation edges. Each edge
    must carry an explicit conditional propagation probability.
    """
    risks = tuple(local_failure_risks)
    risk_ids = [item.artifact_id for item in risks]
    if len(risk_ids) != len(set(risk_ids)):
        raise ValueError("Local failure risk artifact IDs must be unique")

    assessment_ids = {item.artifact_id for item in local_assessments.assessments}
    graph_ids = set(graph.artifact_ids)
    if graph_ids != assessment_ids:
        raise ValueError("Dependency graph artifact IDs must exactly match local assessment IDs")
    if set(risk_ids) != assessment_ids:
        missing = sorted(assessment_ids - set(risk_ids))
        extra = sorted(set(risk_ids) - assessment_ids)
        raise ValueError(
            f"Local failure risks must cover the assessment batch exactly; missing={missing}, extra={extra}"
        )
    if any(item.risk_scope != "local_residual_evidence_only" for item in risks):
        raise ValueError("Only local_residual_evidence_only risks can enter dependency propagation")
    if any(item.source_estimator_version != local_assessments.estimator_version for item in risks):
        raise ValueError("Local failure risk source versions must match the assessment batch")

    direct = {item.artifact_id: item.probability_invalid for item in risks}
    active_estimator = estimator or DependencyAwareValidityEstimator()
    dependency_result = active_estimator.assess(
        graph=graph,
        direct_failure_probabilities=direct,
        common_causes=tuple(common_causes),
        samples=samples,
        seed=seed,
        include_pairwise=include_pairwise,
    )
    return DependencyIntegratedValidityAssessment(
        task_id=local_assessments.task_id,
        local_assessments=local_assessments,
        local_failure_risks=risks,
        dependency_assessment=dependency_result,
    )
