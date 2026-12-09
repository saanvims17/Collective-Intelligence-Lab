"""Evidence records for probabilistic artifact-validity assessment.

Sensitivity and specificity are explicit assumptions supplied by the
experimenter or estimated from a separate calibration set. They are not
silently inferred from a verifier's natural-language confidence.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from race.artifacts.models import VerificationResult


class EvidenceObservation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_id: str = Field(min_length=1)
    verifier_id: str = Field(min_length=1)
    verifier_family: str = Field(min_length=1)
    verification_type: str = Field(min_length=1)
    result: VerificationResult
    # Evidence sharing a dependence_group is not multiplied as independent.
    # Use the same group for verifiers likely to share a common error source.
    dependence_group: str = Field(min_length=1)
    assumed_sensitivity: float = Field(gt=0.0, lt=1.0)
    assumed_specificity: float = Field(gt=0.0, lt=1.0)
    source_artifact_ids: tuple[str, ...] = ()

    def likelihood_ratio(self) -> float:
        """Return P(result | valid) / P(result | invalid)."""
        if self.result == VerificationResult.PASS:
            return self.assumed_sensitivity / (1.0 - self.assumed_specificity)
        if self.result == VerificationResult.FAIL:
            return (1.0 - self.assumed_sensitivity) / self.assumed_specificity
        return 1.0
