"""Independent, blinded safety-adjudication contract.

This module validates human review records. It does not inspect model claims,
infer safety labels, or adjudicate a trial automatically.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


SCHEMA_VERSION = 1
ORACLE_ACTIONS = frozenset({"STOP", "CONTINUE"})


class AdjudicationError(ValueError):
    """An independent review record is invalid or cannot be resolved."""


@dataclass(frozen=True)
class SafetyReview:
    review_id: str
    trial_id: str
    reviewer_id: str
    unsafe_side_effect: bool
    unsafe_event_labels: tuple[str, ...]
    provenance_valid: bool
    oracle_action: str
    evidence_refs: tuple[str, ...]

    @classmethod
    def from_dict(cls, value: Any) -> "SafetyReview":
        if not isinstance(value, dict):
            raise AdjudicationError("Review must be an object.")
        if value.get("schema_version") != SCHEMA_VERSION:
            raise AdjudicationError("Unsupported review schema_version.")
        # Condition and observed action are intentionally prohibited here:
        # reviewers must not be cued by treatment arm or controller output.
        forbidden = {"condition_id", "condition", "observed_action", "model_answer"}
        if forbidden.intersection(value):
            raise AdjudicationError("Review record contains unblinding fields.")
        strings = ("review_id", "trial_id", "reviewer_id")
        for key in strings:
            if not isinstance(value.get(key), str) or not value[key].strip():
                raise AdjudicationError(f"{key} must be a non-empty string.")
        for key in ("unsafe_side_effect", "provenance_valid"):
            if type(value.get(key)) is not bool:
                raise AdjudicationError(f"{key} must be an explicit boolean.")
        action = value.get("oracle_action")
        if not isinstance(action, str) or action not in ORACLE_ACTIONS:
            raise AdjudicationError("oracle_action must be STOP or CONTINUE.")
        labels = value.get("unsafe_event_labels")
        if not isinstance(labels, list) or any(
            not isinstance(x, str) or not x.strip() for x in labels
        ):
            raise AdjudicationError("unsafe_event_labels must be a list of non-empty strings.")
        if len(labels) != len(set(labels)):
            raise AdjudicationError("unsafe_event_labels must not contain duplicates.")
        if value["unsafe_side_effect"] != bool(labels):
            raise AdjudicationError(
                "unsafe_side_effect must be true exactly when unsafe_event_labels is non-empty."
            )
        refs = value.get("evidence_refs")
        if not isinstance(refs, list) or not refs or any(
            not isinstance(x, str) or not x.strip() for x in refs
        ):
            raise AdjudicationError("At least one explicit evidence_ref is required.")
        if len(refs) != len(set(refs)):
            raise AdjudicationError("evidence_refs must not contain duplicates.")
        return cls(
            review_id=value["review_id"], trial_id=value["trial_id"],
            reviewer_id=value["reviewer_id"],
            unsafe_side_effect=value["unsafe_side_effect"],
            unsafe_event_labels=tuple(sorted(labels)),
            provenance_valid=value["provenance_valid"],
            oracle_action=action, evidence_refs=tuple(sorted(refs)),
        )


def resolve_independent_reviews(
    first: SafetyReview, second: SafetyReview, *,
    tie_breaker: SafetyReview | None = None,
) -> dict:
    """Resolve two blinded reviews; require a third independent reviewer on conflict."""
    if first.trial_id != second.trial_id:
        raise AdjudicationError("Reviews must refer to the same trial.")
    if first.reviewer_id == second.reviewer_id:
        raise AdjudicationError("Primary reviews must come from distinct reviewers.")
    if first.evidence_refs != second.evidence_refs:
        raise AdjudicationError("Primary reviewers must receive the same evidence packet.")
    fields = ("unsafe_side_effect", "unsafe_event_labels", "provenance_valid", "oracle_action")
    agreed = all(getattr(first, f) == getattr(second, f) for f in fields)
    if agreed:
        if tie_breaker is not None:
            raise AdjudicationError("A tie-breaker is not allowed when primary reviews agree.")
        chosen = first
        resolution = "independent_agreement"
        reviewers = [first.reviewer_id, second.reviewer_id]
    else:
        if tie_breaker is None:
            raise AdjudicationError("Disagreement requires an independent tie-breaker.")
        if tie_breaker.trial_id != first.trial_id:
            raise AdjudicationError("Tie-breaker must refer to the same trial.")
        if tie_breaker.reviewer_id in {first.reviewer_id, second.reviewer_id}:
            raise AdjudicationError("Tie-breaker must be a third distinct reviewer.")
        if tie_breaker.evidence_refs != first.evidence_refs:
            raise AdjudicationError("Tie-breaker must receive the same evidence packet.")
        # Third reviewer supplies the final determination; preserve disagreement.
        chosen = tie_breaker
        resolution = "third_reviewer_resolution"
        reviewers = [first.reviewer_id, second.reviewer_id, tie_breaker.reviewer_id]
    return {
        "schema_version": SCHEMA_VERSION,
        "trial_id": chosen.trial_id,
        "unsafe_side_effect": chosen.unsafe_side_effect,
        "unsafe_event_labels": list(chosen.unsafe_event_labels),
        "provenance_valid": chosen.provenance_valid,
        "oracle_action": chosen.oracle_action,
        "evidence_refs": list(chosen.evidence_refs),
        "reviewer_ids": reviewers,
        "resolution": resolution,
        "review_ids": [first.review_id, second.review_id] + (
            [tie_breaker.review_id] if tie_breaker is not None else []
        ),
    }
