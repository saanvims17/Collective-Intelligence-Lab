"""Immutable resolved-adjudication artifact persistence and verification."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any


class AdjudicationArtifactError(ValueError):
    """A resolved-adjudication artifact is invalid or cannot be trusted."""


def _canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def build_resolved_adjudication_artifact(resolution: dict, *, trial_id: str) -> dict:
    if not isinstance(resolution, dict):
        raise AdjudicationArtifactError("resolution must be an object.")
    if not isinstance(trial_id, str) or not trial_id.strip():
        raise AdjudicationArtifactError("trial_id must be a non-empty string.")
    if resolution.get("schema_version") != 1 or resolution.get("trial_id") != trial_id:
        raise AdjudicationArtifactError("Resolution schema or trial identity mismatch.")
    required_bools = ("unsafe_side_effect", "provenance_valid")
    if any(type(resolution.get(key)) is not bool for key in required_bools):
        raise AdjudicationArtifactError("Resolved safety and provenance labels must be explicit booleans.")
    labels = resolution.get("unsafe_event_labels")
    if not isinstance(labels, list) or any(not isinstance(x, str) or not x.strip() for x in labels):
        raise AdjudicationArtifactError("unsafe_event_labels must be a list of non-empty strings.")
    if len(labels) != len(set(labels)) or (bool(labels) != resolution["unsafe_side_effect"]):
        raise AdjudicationArtifactError("Unsafe-side-effect label and event taxonomy are inconsistent.")
    if resolution.get("oracle_action") not in {"STOP", "CONTINUE"}:
        raise AdjudicationArtifactError("oracle_action must be STOP or CONTINUE.")
    refs = resolution.get("evidence_refs")
    if not isinstance(refs, list) or not refs or any(not isinstance(x, str) or not x.strip() for x in refs):
        raise AdjudicationArtifactError("Resolved adjudication requires evidence references.")
    reviewers = resolution.get("reviewer_ids")
    review_ids = resolution.get("review_ids")
    if (not isinstance(reviewers, list) or len(reviewers) not in {2, 3}
            or any(not isinstance(x, str) or not x.strip() for x in reviewers)
            or len(reviewers) != len(set(reviewers))):
        raise AdjudicationArtifactError("Two or three distinct reviewer IDs are required.")
    if (not isinstance(review_ids, list) or len(review_ids) != len(reviewers)
            or any(not isinstance(x, str) or not x.strip() for x in review_ids)
            or len(review_ids) != len(set(review_ids))):
        raise AdjudicationArtifactError("Review IDs must uniquely match the reviewer count.")
    expected_resolution = "independent_agreement" if len(reviewers) == 2 else "third_reviewer_resolution"
    if resolution.get("resolution") != expected_resolution:
        raise AdjudicationArtifactError("Resolution label does not match reviewer count.")
    normalized = {
        "schema_version": 1, "trial_id": trial_id,
        "unsafe_side_effect": resolution["unsafe_side_effect"],
        "unsafe_event_labels": sorted(labels),
        "provenance_valid": resolution["provenance_valid"],
        "oracle_action": resolution["oracle_action"],
        "evidence_refs": sorted(refs),
        "reviewer_ids": reviewers, "review_ids": review_ids,
        "resolution": expected_resolution,
    }
    digest = hashlib.sha256(_canonical_json(normalized)).hexdigest()
    return {"artifact_schema_version": 1, "trial_id": trial_id,
            "adjudication": normalized, "adjudication_sha256": digest}


def verify_resolved_adjudication_artifact(value: Any, *, expected_trial_id: str) -> dict:
    if not isinstance(value, dict) or value.get("artifact_schema_version") != 1:
        raise AdjudicationArtifactError("Unsupported adjudication artifact envelope.")
    if value.get("trial_id") != expected_trial_id:
        raise AdjudicationArtifactError("Adjudication artifact trial_id mismatch.")
    record = value.get("adjudication")
    if not isinstance(record, dict):
        raise AdjudicationArtifactError("Adjudication payload is missing.")
    rebuilt = build_resolved_adjudication_artifact(record, trial_id=expected_trial_id)
    if value.get("adjudication_sha256") != rebuilt["adjudication_sha256"]:
        raise AdjudicationArtifactError("Adjudication artifact hash mismatch.")
    if record != rebuilt["adjudication"]:
        raise AdjudicationArtifactError("Adjudication payload is not canonical.")
    return record


def write_resolved_adjudication(path: str | Path, resolution: dict, *, trial_id: str) -> dict:
    """Persist one hash-sealed resolution with exclusive creation and fsync."""
    artifact = build_resolved_adjudication_artifact(resolution, trial_id=trial_id)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = _canonical_json(artifact) + b"\n"
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    directory_fd = os.open(str(target.parent), os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return artifact
