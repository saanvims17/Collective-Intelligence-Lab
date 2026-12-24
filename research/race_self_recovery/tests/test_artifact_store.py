import json
from pathlib import Path

import pytest

from race_recovery.artifact_store import (
    plan_artifact_paths,
    write_dry_run_manifest,
)


def sample_matrix():
    return {
        "schema_version": 1,
        "status": "DRY_RUN_ONLY",
        "inference_authorized": False,
        "planner": "race_trial_matrix",
        "conditions": ["C3", "C4"],
        "trial_unit_count": 1,
        "assignment_count": 2,
        "pair_count": 1,
        "assignments": [
            {"trial_id": "trial-a", "pair_id": "pair-a", "condition_id": "C3"},
            {"trial_id": "trial-b", "pair_id": "pair-a", "condition_id": "C4"},
        ],
    }


def test_artifact_paths_are_deterministic_and_planning_has_no_side_effects(tmp_path):
    matrix = sample_matrix()
    first = plan_artifact_paths(matrix, tmp_path)
    second = plan_artifact_paths(matrix, tmp_path)
    assert first == second
    assert first["run_id"].startswith("run-")
    assert set(first["trials"]) == {"trial-a", "trial-b"}
    assert first["trials"]["trial-a"]["journal"].endswith("/journal.jsonl")
    assert not Path(first["run_directory"]).exists()


def test_manifest_is_written_with_inference_disabled_and_hash(tmp_path):
    matrix = sample_matrix()
    paths = write_dry_run_manifest(matrix, tmp_path)
    stored = json.loads(Path(paths["manifest"]).read_text())
    assert stored["status"] == "DRY_RUN_ONLY"
    assert stored["inference_authorized"] is False
    assert stored["manifest"] == matrix
    assert len(stored["manifest_sha256"]) == 64
    assert set(stored["artifact_paths"]) == {"trial-a", "trial-b"}
    # Future trace, journal and outcome locations are metadata only.
    assert not Path(paths["trials"]["trial-a"]["trace"]).exists()
    assert not Path(paths["trials"]["trial-a"]["journal"]).exists()
    assert not Path(paths["trials"]["trial-a"]["outcome"]).exists()


def test_repeated_manifest_write_refuses_to_overwrite(tmp_path):
    matrix = sample_matrix()
    write_dry_run_manifest(matrix, tmp_path)
    with pytest.raises(FileExistsError):
        write_dry_run_manifest(matrix, tmp_path)


@pytest.mark.parametrize(
    "mutation, message",
    [
        (lambda m: m.update(status="APPROVED"), "Only DRY_RUN_ONLY"),
        (lambda m: m.update(inference_authorized=True), "prohibit inference"),
        (lambda m: m["assignments"][0].update(trial_id="../escape"), "safe trial_id"),
        (lambda m: m["assignments"][1].update(trial_id="trial-a"), "Duplicate trial_id"),
        (lambda m: m.update(assignment_count=99), "assignment_count"),
    ],
)
def test_invalid_manifest_is_rejected_before_filesystem_write(tmp_path, mutation, message):
    matrix = sample_matrix()
    mutation(matrix)
    with pytest.raises(ValueError, match=message):
        write_dry_run_manifest(matrix, tmp_path)
    assert list(tmp_path.iterdir()) == []
