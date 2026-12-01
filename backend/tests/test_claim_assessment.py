import pytest
from pydantic import ValidationError

from app.schemas import ClaimAssessment


def test_supported_claim_assessment():

    assessment = ClaimAssessment(
        claim="Revenue increased by 20%.",
        verdict="supported",
        supporting_evidence_ids=["E1"],
        contradicting_evidence_ids=[],
        explanation="Evidence E1 directly establishes revenue growth."
    )

    assert assessment.verdict == "supported"
    assert assessment.supporting_evidence_ids == ["E1"]


def test_contradicted_claim_assessment():

    assessment = ClaimAssessment(
        claim="Operating cash flow increased.",
        verdict="contradicted",
        supporting_evidence_ids=[],
        contradicting_evidence_ids=["E3"],
        explanation="Evidence E3 states that operating cash flow decreased."
    )

    assert assessment.verdict == "contradicted"
    assert assessment.contradicting_evidence_ids == ["E3"]


def test_insufficient_claim_assessment():

    assessment = ClaimAssessment(
        claim="The company has strong liquidity.",
        verdict="insufficient",
        supporting_evidence_ids=[],
        contradicting_evidence_ids=[],
        explanation="The assigned evidence does not establish liquidity."
    )

    assert assessment.verdict == "insufficient"


def test_invalid_verdict_rejected():

    with pytest.raises(ValidationError):

        ClaimAssessment(
            claim="Revenue increased.",
            verdict="partially_supported",
            supporting_evidence_ids=["E1"],
            explanation="Invalid verdict."
        )


def test_duplicate_supporting_evidence_rejected():

    with pytest.raises(ValidationError):

        ClaimAssessment(
            claim="Revenue increased.",
            verdict="supported",
            supporting_evidence_ids=["E1", "E1"],
            explanation="Duplicate evidence reference."
        )