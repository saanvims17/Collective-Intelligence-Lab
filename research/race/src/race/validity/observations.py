"""Oracle-safe observation contract shared by validity and recovery modules.

This layer records what a policy is allowed to observe. It does not infer
verifier quality, turn payload text into labels, or access evaluator truth.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field, model_validator

from race.faults.models import AgentArtifactView
from race.validity.evidence import EvidenceObservation


class ArtifactValidityInput(BaseModel):
    """Evidence and dependency context for one observed artifact."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact_id: str = Field(min_length=1)
    prior_probability_valid: float = Field(default=0.5, gt=0.0, lt=1.0)
    dependency_artifact_ids: tuple[str, ...] = ()
    evidence: tuple[EvidenceObservation, ...] = ()

    @model_validator(mode="after")
    def validate_local_references(self) -> "ArtifactValidityInput":
        if len(self.dependency_artifact_ids) != len(set(self.dependency_artifact_ids)):
            raise ValueError("Dependency artifact IDs must be unique")
        if self.artifact_id in self.dependency_artifact_ids:
            raise ValueError("An artifact cannot depend on itself")
        evidence_ids = [item.evidence_id for item in self.evidence]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("Evidence IDs must be unique within an artifact input")
        return self


class ArtifactObservationBatch(BaseModel):
    """Task-scoped, evaluator-label-free observations for downstream modules."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str = Field(min_length=1)
    artifacts: tuple[ArtifactValidityInput, ...] = Field(min_length=1)
    observation_version: str = "artifact-observation-v1"

    @model_validator(mode="after")
    def validate_batch_references(self) -> "ArtifactObservationBatch":
        artifact_ids = [item.artifact_id for item in self.artifacts]
        known = set(artifact_ids)
        if len(artifact_ids) != len(known):
            raise ValueError("Artifact IDs must be unique within an observation batch")
        evidence_ids: list[str] = []
        for artifact in self.artifacts:
            unknown = set(artifact.dependency_artifact_ids) - known
            if unknown:
                raise ValueError(
                    f"Artifact {artifact.artifact_id} has unknown dependencies: {sorted(unknown)}"
                )
            for observation in artifact.evidence:
                evidence_ids.append(observation.evidence_id)
                unknown_sources = set(observation.source_artifact_ids) - known
                if unknown_sources:
                    raise ValueError(
                        f"Evidence {observation.evidence_id} references unknown source artifacts: "
                        f"{sorted(unknown_sources)}"
                    )
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("Evidence IDs must be unique across the observation batch")
        return self

    def by_artifact_id(self) -> dict[str, ArtifactValidityInput]:
        """Return a fresh lookup mapping; the validated records remain immutable."""
        return {item.artifact_id: item for item in self.artifacts}


def build_observation_batch(
    *,
    task_id: str,
    artifacts: Mapping[str, AgentArtifactView],
    evidence_by_artifact: Mapping[str, Sequence[EvidenceObservation]] | None = None,
    prior_probabilities: Mapping[str, float] | None = None,
) -> ArtifactObservationBatch:
    """Build a common observation batch from agent-visible artifacts.

    Evidence quality and priors are explicit caller inputs. Missing evidence
    defaults to an empty tuple and missing priors to 0.5; no hidden labels or
    payload-based fault detector is consulted.
    """
    if not artifacts:
        raise ValueError("At least one observed artifact is required")
    if any(key != value.artifact_id for key, value in artifacts.items()):
        raise ValueError("Artifact mapping keys must match artifact IDs")

    evidence_map = dict(evidence_by_artifact or {})
    prior_map = dict(prior_probabilities or {})
    known = set(artifacts)
    unknown_evidence = set(evidence_map) - known
    unknown_priors = set(prior_map) - known
    if unknown_evidence:
        raise ValueError(f"Evidence supplied for unknown artifacts: {sorted(unknown_evidence)}")
    if unknown_priors:
        raise ValueError(f"Priors supplied for unknown artifacts: {sorted(unknown_priors)}")

    records = tuple(
        ArtifactValidityInput(
            artifact_id=artifact_id,
            prior_probability_valid=prior_map.get(artifact_id, 0.5),
            dependency_artifact_ids=tuple(sorted(artifact.dependencies)),
            evidence=tuple(evidence_map.get(artifact_id, ())),
        )
        for artifact_id, artifact in sorted(artifacts.items())
    )
    return ArtifactObservationBatch(task_id=task_id, artifacts=records)
