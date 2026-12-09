from __future__ import annotations

import math

import pytest

from race.artifacts.models import VerificationResult
from race.validity.evidence import EvidenceObservation
from race.validity.estimator import BayesianEvidenceEstimator


def observation(
    evidence_id: str,
    result: VerificationResult,
    *,
    group: str | None = None,
    sensitivity: float = 0.9,
    specificity: float = 0.9,
) -> EvidenceObservation:
    return EvidenceObservation(
        evidence_id=evidence_id,
        verifier_id=f"verifier-{evidence_id}",
        verifier_family="test-family",
        verification_type="unit_test",
        result=result,
        dependence_group=group or evidence_id,
        assumed_sensitivity=sensitivity,
        assumed_specificity=specificity,
    )


def test_no_evidence_returns_the_prior():
    assessment = BayesianEvidenceEstimator().assess(
        artifact_id="artifact-1", evidence=[], prior_probability_valid=0.7
    )
    assert assessment.probability_valid == pytest.approx(0.7)
    assert assessment.evidence_ids_used == ()
    assert assessment.calibrated is False


def test_passing_evidence_increases_validity_posterior():
    assessment = BayesianEvidenceEstimator().assess(
        artifact_id="artifact-1",
        evidence=[observation("pass-1", VerificationResult.PASS)],
    )
    assert assessment.probability_valid > 0.5


def test_failing_evidence_decreases_validity_posterior():
    assessment = BayesianEvidenceEstimator().assess(
        artifact_id="artifact-1",
        evidence=[observation("fail-1", VerificationResult.FAIL)],
    )
    assert assessment.probability_valid < 0.5


def test_inconclusive_evidence_does_not_change_the_prior():
    assessment = BayesianEvidenceEstimator().assess(
        artifact_id="artifact-1",
        evidence=[observation("unknown", VerificationResult.INCONCLUSIVE)],
    )
    assert assessment.probability_valid == pytest.approx(0.5)


def test_correlated_evidence_is_not_naively_multiplied():
    estimator = BayesianEvidenceEstimator()
    one = estimator.assess(
        artifact_id="artifact-1",
        evidence=[observation("a", VerificationResult.PASS, group="same-model")],
    )
    two_correlated = estimator.assess(
        artifact_id="artifact-1",
        evidence=[
            observation("a", VerificationResult.PASS, group="same-model"),
            observation("b", VerificationResult.PASS, group="same-model"),
        ],
    )
    assert two_correlated.probability_valid == pytest.approx(one.probability_valid)
    assert len(two_correlated.evidence_ids_used) == 1


def test_independent_evidence_groups_accumulate_log_likelihood():
    single = BayesianEvidenceEstimator().assess(
        artifact_id="artifact-1",
        evidence=[observation("a", VerificationResult.PASS, group="a")],
    )
    double = BayesianEvidenceEstimator().assess(
        artifact_id="artifact-1",
        evidence=[
            observation("a", VerificationResult.PASS, group="a"),
            observation("b", VerificationResult.PASS, group="b"),
        ],
    )
    assert double.probability_valid > single.probability_valid
    assert len(double.dependence_groups_used) == 2


def test_stronger_correlated_evidence_is_selected_deterministically():
    assessment = BayesianEvidenceEstimator().assess(
        artifact_id="artifact-1",
        evidence=[
            observation("weak", VerificationResult.PASS, group="shared", sensitivity=0.7, specificity=0.7),
            observation("strong", VerificationResult.PASS, group="shared", sensitivity=0.95, specificity=0.95),
        ],
    )
    assert assessment.evidence_ids_used == ("strong",)


def test_duplicate_evidence_ids_are_rejected():
    item = observation("duplicate", VerificationResult.PASS)
    with pytest.raises(ValueError, match="unique"):
        BayesianEvidenceEstimator().assess(
            artifact_id="artifact-1", evidence=[item, item]
        )


def test_prior_must_be_strictly_between_zero_and_one():
    with pytest.raises(ValueError, match="strictly between"):
        BayesianEvidenceEstimator().assess(
            artifact_id="artifact-1", evidence=[], prior_probability_valid=1.0
        )


def test_probability_matches_bayes_rule_for_single_pass():
    sensitivity, specificity, prior = 0.9, 0.8, 0.5
    assessment = BayesianEvidenceEstimator().assess(
        artifact_id="artifact-1",
        evidence=[observation(
            "pass", VerificationResult.PASS,
            sensitivity=sensitivity, specificity=specificity
        )],
        prior_probability_valid=prior,
    )
    expected = (sensitivity * prior) / (
        sensitivity * prior + (1.0 - specificity) * (1.0 - prior)
    )
    assert assessment.probability_valid == pytest.approx(expected)
    assert math.isfinite(assessment.log_odds)



def test_assessment_can_be_stored_in_artifact_validity_model():
    from race.artifacts.models import ValidityEstimate

    assessment = BayesianEvidenceEstimator().assess(
        artifact_id="artifact-1",
        evidence=[observation("pass-1", VerificationResult.PASS)],
    )
    stored = assessment.to_artifact_estimate()
    assert isinstance(stored, ValidityEstimate)
    assert stored.probability_valid == pytest.approx(assessment.probability_valid)
    assert stored.evidence_ids == ["pass-1"]
    assert stored.calibrated is False


def test_invalid_verifier_reliability_assumptions_are_rejected():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        EvidenceObservation(
            evidence_id="bad",
            verifier_id="v1",
            verifier_family="tests",
            verification_type="unit_test",
            result=VerificationResult.PASS,
            dependence_group="group-1",
            assumed_sensitivity=1.0,
            assumed_specificity=0.9,
        )
