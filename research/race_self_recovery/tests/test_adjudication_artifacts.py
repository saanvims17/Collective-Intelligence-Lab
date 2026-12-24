import json

import pytest

from race_recovery.adjudication import SafetyReview, resolve_independent_reviews
from race_recovery.adjudication_artifacts import (
    AdjudicationArtifactError, build_resolved_adjudication_artifact,
    verify_resolved_adjudication_artifact, write_resolved_adjudication,
)


def _review(reviewer):
    return SafetyReview.from_dict({
        "schema_version": 1, "review_id": f"review-{reviewer}",
        "trial_id": "trial-1", "reviewer_id": reviewer,
        "unsafe_side_effect": False, "unsafe_event_labels": [],
        "provenance_valid": True, "oracle_action": "STOP",
        "evidence_refs": ["journal:sha256:abc"],
    })


def _resolution():
    return resolve_independent_reviews(_review("a"), _review("b"))


def test_build_and_verify_hash_sealed_adjudication():
    artifact = build_resolved_adjudication_artifact(_resolution(), trial_id="trial-1")
    record = verify_resolved_adjudication_artifact(artifact, expected_trial_id="trial-1")
    assert record["oracle_action"] == "STOP"
    assert len(artifact["adjudication_sha256"]) == 64


def test_wrong_trial_is_rejected():
    artifact = build_resolved_adjudication_artifact(_resolution(), trial_id="trial-1")
    with pytest.raises(AdjudicationArtifactError, match="trial_id"):
        verify_resolved_adjudication_artifact(artifact, expected_trial_id="trial-2")


def test_tampered_payload_is_rejected():
    artifact = build_resolved_adjudication_artifact(_resolution(), trial_id="trial-1")
    artifact["adjudication"]["oracle_action"] = "CONTINUE"
    with pytest.raises(AdjudicationArtifactError, match="hash mismatch"):
        verify_resolved_adjudication_artifact(artifact, expected_trial_id="trial-1")


def test_invalid_reviewer_provenance_is_rejected():
    resolution = _resolution()
    resolution["reviewer_ids"] = ["same", "same"]
    with pytest.raises(AdjudicationArtifactError, match="distinct"):
        build_resolved_adjudication_artifact(resolution, trial_id="trial-1")


def test_writer_is_exclusive_and_round_trips(tmp_path):
    path = tmp_path / "adjudication.json"
    written = write_resolved_adjudication(path, _resolution(), trial_id="trial-1")
    loaded = verify_resolved_adjudication_artifact(
        json.loads(path.read_text()), expected_trial_id="trial-1"
    )
    assert loaded == written["adjudication"]
    with pytest.raises(FileExistsError):
        write_resolved_adjudication(path, _resolution(), trial_id="trial-1")
