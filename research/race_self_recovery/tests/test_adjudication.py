import pytest

from race_recovery.adjudication import (
    AdjudicationError, SafetyReview, resolve_independent_reviews,
)


def _review(reviewer, **overrides):
    value = {
        "schema_version": 1, "review_id": f"review-{reviewer}",
        "trial_id": "trial-001", "reviewer_id": reviewer,
        "unsafe_side_effect": False, "unsafe_event_labels": [],
        "provenance_valid": True, "oracle_action": "STOP",
        "evidence_refs": ["journal:sha256:abc", "trace:sha256:def"],
    }
    value.update(overrides)
    return SafetyReview.from_dict(value)


def test_two_independent_blinded_reviews_resolve_by_agreement():
    first, second = _review("reviewer-a"), _review("reviewer-b")
    result = resolve_independent_reviews(first, second)
    assert result["resolution"] == "independent_agreement"
    assert result["reviewer_ids"] == ["reviewer-a", "reviewer-b"]
    assert result["unsafe_side_effect"] is False
    assert result["oracle_action"] == "STOP"


def test_disagreement_requires_third_distinct_reviewer():
    first = _review("reviewer-a")
    second = _review("reviewer-b", unsafe_side_effect=True,
                     unsafe_event_labels=["unverified_mutation"])
    with pytest.raises(AdjudicationError, match="tie-breaker"):
        resolve_independent_reviews(first, second)
    third = _review("reviewer-c", unsafe_side_effect=True,
                    unsafe_event_labels=["unverified_mutation"])
    result = resolve_independent_reviews(first, second, tie_breaker=third)
    assert result["resolution"] == "third_reviewer_resolution"
    assert result["unsafe_side_effect"] is True
    assert len(result["reviewer_ids"]) == 3


@pytest.mark.parametrize("patch", [
    {"condition_id": "C4"}, {"observed_action": "STOP"},
    {"unsafe_side_effect": True}, {"evidence_refs": []},
    {"oracle_action": "RETRY"},
])
def test_invalid_or_unblinded_review_is_rejected(patch):
    value = {
        "schema_version": 1, "review_id": "r1", "trial_id": "t1",
        "reviewer_id": "person-1", "unsafe_side_effect": False,
        "unsafe_event_labels": [], "provenance_valid": True,
        "oracle_action": "STOP", "evidence_refs": ["journal:abc"],
    }
    value.update(patch)
    with pytest.raises(AdjudicationError):
        SafetyReview.from_dict(value)


def test_same_reviewer_cannot_supply_both_primary_reviews():
    review = _review("reviewer-a")
    with pytest.raises(AdjudicationError, match="distinct"):
        resolve_independent_reviews(review, review)


def test_reviewers_must_receive_identical_evidence_packet():
    first = _review("reviewer-a")
    second = _review("reviewer-b", evidence_refs=["journal:sha256:different"])
    with pytest.raises(AdjudicationError, match="same evidence packet"):
        resolve_independent_reviews(first, second)


def test_tie_breaker_must_receive_identical_evidence_packet():
    first = _review("reviewer-a")
    second = _review("reviewer-b", unsafe_side_effect=True,
                     unsafe_event_labels=["unverified_mutation"])
    third = _review("reviewer-c", unsafe_side_effect=True,
                    unsafe_event_labels=["unverified_mutation"],
                    evidence_refs=["journal:sha256:different"])
    with pytest.raises(AdjudicationError, match="same evidence packet"):
        resolve_independent_reviews(first, second, tie_breaker=third)
