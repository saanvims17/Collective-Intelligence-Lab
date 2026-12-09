"""Task-level integration of Bayesian evidence assessments."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from race.artifacts.models import ValidityEstimate
from race.validity.estimator import BayesianEvidenceEstimator, ValidityAssessment
from race.validity.observations import ArtifactObservationBatch


@dataclass(frozen=True)
class ArtifactValidityAssessmentBatch:
    """Immutable collection of per-artifact evidence-derived assessments."""

    task_id: str
    assessments: tuple[ValidityAssessment, ...]
    estimator_version: str

    def __post_init__(self) -> None:
        if not self.task_id:
            raise ValueError("task_id must be non-empty")
        if not self.estimator_version:
            raise ValueError("estimator_version must be non-empty")
        artifact_ids = [item.artifact_id for item in self.assessments]
        if not artifact_ids:
            raise ValueError("At least one validity assessment is required")
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("Assessment artifact IDs must be unique")
        if any(item.estimator_version != self.estimator_version for item in self.assessments):
            raise ValueError("All assessments must use the same batch estimator version")

    def by_artifact_id(self) -> dict[str, ValidityAssessment]:
        """Return a fresh artifact-ID lookup."""
        return {item.artifact_id: item for item in self.assessments}

    def to_artifact_estimates(self) -> Mapping[str, ValidityEstimate]:
        """Convert assessments to registry metadata without changing calibration status."""
        return {
            item.artifact_id: item.to_artifact_estimate()
            for item in self.assessments
        }

    @property
    def all_calibrated(self) -> bool:
        return all(item.calibrated for item in self.assessments)


def assess_observation_batch(
    batch: ArtifactObservationBatch,
    estimator: BayesianEvidenceEstimator | None = None,
) -> ArtifactValidityAssessmentBatch:
    """Run local Bayesian evidence updates for every artifact in a batch.

    Dependency IDs are preserved in the observation contract but are not used
    as probabilistic propagation inputs by this Phase 7G-B adapter. That
    integration is intentionally deferred to the dependency-risk phase.
    """
    active_estimator = estimator or BayesianEvidenceEstimator()
    assessments = tuple(
        active_estimator.assess(
            artifact_id=item.artifact_id,
            evidence=item.evidence,
            prior_probability_valid=item.prior_probability_valid,
        )
        for item in batch.artifacts
    )
    return ArtifactValidityAssessmentBatch(
        task_id=batch.task_id,
        assessments=assessments,
        estimator_version=active_estimator.VERSION,
    )
