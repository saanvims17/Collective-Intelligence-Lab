"""Transparent Bayesian baseline for artifact validity.

This is an assumption-driven baseline, not a trained or calibrated estimator.
Correlated observations are conservatively represented by the single strongest
absolute log-likelihood contribution within each dependence group. This avoids
naively multiplying evidence that may share a common failure source.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable

from race.artifacts.models import ValidityEstimate
from race.validity.evidence import EvidenceObservation


@dataclass(frozen=True)
class ValidityAssessment:
    artifact_id: str
    prior_probability_valid: float
    probability_valid: float
    log_odds: float
    evidence_ids_used: tuple[str, ...]
    dependence_groups_used: tuple[str, ...]
    calibrated: bool
    estimator_version: str
    assumptions: tuple[str, ...]

    def to_artifact_estimate(self) -> ValidityEstimate:
        """Convert this assessment into the artifact registry's validity field."""
        return ValidityEstimate(
            probability_valid=self.probability_valid,
            estimator_version=self.estimator_version,
            evidence_ids=list(self.evidence_ids_used),
            calibrated=self.calibrated,
            calibration_dataset=None,
        )


class BayesianEvidenceEstimator:
    """Estimate P(artifact valid | observed verification evidence).

    Evidence likelihoods are derived from supplied sensitivity/specificity
    assumptions. Within one dependence group, only the strongest absolute
    log-likelihood ratio is retained (ties are resolved by evidence_id).
    Different groups are multiplied as conditionally independent in this
    deliberately simple baseline; that assumption must be tested empirically.
    """

    VERSION = "bayes-evidence-baseline-0.1.0"

    def assess(
        self,
        *,
        artifact_id: str,
        evidence: Iterable[EvidenceObservation],
        prior_probability_valid: float = 0.5,
    ) -> ValidityAssessment:
        if not artifact_id:
            raise ValueError("artifact_id must be non-empty")
        if not 0.0 < prior_probability_valid < 1.0:
            raise ValueError("prior_probability_valid must be strictly between 0 and 1")

        observations = tuple(evidence)
        ids = [item.evidence_id for item in observations]
        if len(ids) != len(set(ids)):
            raise ValueError("Evidence IDs must be unique within an assessment")

        grouped: dict[str, list[tuple[float, str]]] = {}
        for item in observations:
            ratio = item.likelihood_ratio()
            contribution = math.log(ratio)
            grouped.setdefault(item.dependence_group, []).append(
                (contribution, item.evidence_id)
            )

        prior_log_odds = math.log(
            prior_probability_valid / (1.0 - prior_probability_valid)
        )
        total_log_odds = prior_log_odds
        used_ids: list[str] = []
        used_groups: list[str] = []

        for group in sorted(grouped):
            # Deterministic strongest-evidence selection; do not sum correlated
            # likelihood ratios as though they were independent observations.
            contribution, evidence_id = sorted(
                grouped[group], key=lambda pair: (-abs(pair[0]), pair[1])
            )[0]
            total_log_odds += contribution
            used_ids.append(evidence_id)
            used_groups.append(group)

        # Numerically stable logistic transform.
        if total_log_odds >= 0:
            probability = 1.0 / (1.0 + math.exp(-total_log_odds))
        else:
            exp_value = math.exp(total_log_odds)
            probability = exp_value / (1.0 + exp_value)

        return ValidityAssessment(
            artifact_id=artifact_id,
            prior_probability_valid=prior_probability_valid,
            probability_valid=probability,
            log_odds=total_log_odds,
            evidence_ids_used=tuple(used_ids),
            dependence_groups_used=tuple(used_groups),
            calibrated=False,
            estimator_version=self.VERSION,
            assumptions=(
                "Sensitivity and specificity are supplied assumptions, not inferred confidence.",
                "Evidence within a dependence group is not multiplied; the strongest absolute log-LR is retained.",
                "Different dependence groups are treated as conditionally independent in this baseline.",
                "The resulting probability is not calibrated without held-out labeled evaluation.",
            ),
        )
