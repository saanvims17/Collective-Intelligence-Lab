
import pytest

from app.services.structured_claim_evaluator import (
    EvidenceAssessment,
    EvidenceComparison,
    StructuredClaimAssessment,
    enforce_final_verdict,
    validate_evidence_coverage,
)


def make_assessment(
    conflict_status="present_and_unresolved",
    proposed_verdict="contradicted",
):
    return StructuredClaimAssessment(
        claim="Revenue increased by 20%.",
        evidence_assessments=[
            EvidenceAssessment(
                evidence_id="E1",
                relationship="supporting",
                explanation="Revenue increased by 20%.",
            ),
            EvidenceAssessment(
                evidence_id="E2",
                relationship="contradicting",
                explanation="Revenue decreased by 5%.",
            ),
        ],
        evidence_comparisons=[
            EvidenceComparison(
                evidence_ids=["E1", "E2"],
                relationship="conflicting",
                explanation="The evidence reports incompatible "
                "revenue changes for the same period.",
            )
        ],
        conflict_status=conflict_status,
        conflict_explanation="The evidence contains an unresolved conflict.",
        proposed_verdict=proposed_verdict,
        verdict_explanation="The proposed verdict from the evaluator.",
    )


def test_unresolved_conflict_forces_insufficient():
    assessment = make_assessment(
        conflict_status="present_and_unresolved",
        proposed_verdict="contradicted",
    )

    verdict, explanation = enforce_final_verdict(assessment)

    assert verdict == "insufficient"
    assert "Python safeguard" in explanation


def test_unresolved_conflict_overrides_supported():
    assessment = make_assessment(
        conflict_status="present_and_unresolved",
        proposed_verdict="supported",
    )

    verdict, _ = enforce_final_verdict(assessment)

    assert verdict == "insufficient"


def test_resolvable_conflict_uses_proposed_verdict():
    assessment = make_assessment(
        conflict_status="present_and_resolvable",
        proposed_verdict="supported",
    )

    verdict, explanation = enforce_final_verdict(assessment)

    assert verdict == "supported"
    assert explanation == assessment.verdict_explanation


def test_no_conflict_uses_proposed_verdict():
    assessment = make_assessment(
        conflict_status="absent",
        proposed_verdict="contradicted",
    )

    verdict, explanation = enforce_final_verdict(assessment)

    assert verdict == "contradicted"
    assert explanation == assessment.verdict_explanation


def test_valid_evidence_coverage():
    assessment = make_assessment()

    evidence = [
        {"id": "E1", "text": "Revenue increased by 20%."},
        {"id": "E2", "text": "Revenue decreased by 5%."},
    ]

    validate_evidence_coverage(assessment, evidence)


def test_missing_evidence_assessment_is_rejected():
    assessment = make_assessment()

    evidence = [
        {"id": "E1", "text": "Revenue increased by 20%."},
        {"id": "E2", "text": "Revenue decreased by 5%."},
        {"id": "E3", "text": "Profit increased by 10%."},
    ]

    with pytest.raises(ValueError, match="Evidence coverage mismatch"):
        validate_evidence_coverage(assessment, evidence)


def test_duplicate_evidence_assessment_is_rejected():
    assessment = make_assessment()
    assessment.evidence_assessments.append(
        EvidenceAssessment(
            evidence_id="E1",
            relationship="supporting",
            explanation="Duplicate evidence.",
        )
    )

    evidence = [
        {"id": "E1", "text": "Revenue increased by 20%."},
        {"id": "E2", "text": "Revenue decreased by 5%."},
    ]

    with pytest.raises(ValueError, match="Duplicate evidence IDs"):
        validate_evidence_coverage(assessment, evidence)


def test_unknown_evidence_reference_is_rejected():
    assessment = make_assessment()
    assessment.evidence_comparisons[0].evidence_ids = ["E1", "E3"]

    evidence = [
        {"id": "E1", "text": "Revenue increased by 20%."},
        {"id": "E2", "text": "Revenue decreased by 5%."},
    ]

    with pytest.raises(ValueError, match="unknown evidence ID"):
        validate_evidence_coverage(assessment, evidence)
