"""Typed artifact records.

Operational lifecycle and estimated semantic validity are deliberately separate.
The model stores metadata and a content locator, not arbitrary payload bytes.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ArtifactKind(StrEnum):
    REQUIREMENTS = "requirements"
    PLAN = "plan"
    SOURCE_CODE = "source_code"
    PATCH = "patch"
    TEST_RESULT = "test_result"
    TOOL_OUTPUT = "tool_output"
    RETRIEVED_EVIDENCE = "retrieved_evidence"
    CONFIGURATION = "configuration"
    EXECUTION_STATE = "execution_state"
    DOCUMENT = "document"
    OTHER = "other"


class ArtifactLifecycle(StrEnum):
    CREATED = "created"
    AVAILABLE = "available"
    INVALIDATED = "invalidated"
    SUPERSEDED = "superseded"


class DependencyType(StrEnum):
    DATA = "data"
    SEMANTIC = "semantic"
    EXECUTION = "execution"
    CONFIGURATION = "configuration"
    EVIDENCE = "evidence"
    SIDE_EFFECT = "side_effect"


class VerificationResult(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    INCONCLUSIVE = "inconclusive"


class Provenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    producer: str = Field(min_length=1, description="Agent, human, or process identifier.")
    model_id: str | None = None
    tool_name: str | None = None
    prompt_hash: str | None = None
    repository_revision: str | None = None
    environment_fingerprint: str | None = None
    parent_execution_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)


class VerificationEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1)
    verifier: str = Field(min_length=1)
    verification_type: str = Field(min_length=1)
    result: VerificationResult
    independent_of_producer: bool = False
    details_ref: str | None = None
    observed_at: datetime = Field(default_factory=utc_now)


class ValidityEstimate(BaseModel):
    """An estimate, not a guarantee or an automatically calibrated probability."""

    model_config = ConfigDict(extra="forbid")

    probability_valid: float = Field(ge=0.0, le=1.0)
    estimator_version: str = Field(min_length=1)
    assessed_at: datetime = Field(default_factory=utc_now)
    evidence_ids: list[str] = Field(default_factory=list)
    calibrated: bool = False
    calibration_dataset: str | None = None


class DependencyRef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact_id: str = Field(min_length=1)
    dependency_type: DependencyType


class ExternalEffect(BaseModel):
    """An external side effect is orthogonal to artifact validity/lifecycle."""

    model_config = ConfigDict(extra="forbid")

    effect_id: str = Field(min_length=1)
    effect_type: str = Field(min_length=1)
    target_ref: str | None = None
    reversible: bool = False
    compensation_ref: str | None = None
    status: str = "recorded"


class Artifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_id: str = Field(min_length=1)
    task_id: str = Field(min_length=1)
    execution_id: str = Field(min_length=1)
    kind: ArtifactKind
    version: int = Field(default=1, ge=1)
    content_ref: str = Field(min_length=1, description="URI/path/object key for the artifact payload.")
    content_sha256: str | None = Field(default=None, pattern=r"^[a-fA-F0-9]{64}$")
    provenance: Provenance
    dependencies: list[DependencyRef] = Field(default_factory=list)
    verification: list[VerificationEvidence] = Field(default_factory=list)
    validity: ValidityEstimate | None = None
    lifecycle: ArtifactLifecycle = ArtifactLifecycle.AVAILABLE
    external_effects: list[ExternalEffect] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_unique_references(self) -> "Artifact":
        dependency_ids = [item.artifact_id for item in self.dependencies]
        if len(dependency_ids) != len(set(dependency_ids)):
            raise ValueError("An artifact may reference each dependency only once.")
        if self.artifact_id in dependency_ids:
            raise ValueError("An artifact cannot depend on itself.")
        evidence_ids = [item.evidence_id for item in self.verification]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("Verification evidence IDs must be unique per artifact.")
        return self
