import json
from pathlib import Path

import pytest

from race_recovery.artifact_store import write_dry_run_manifest
from race_recovery.condition_runner import ResourceLimits, TrialConfig
from race_recovery.trial_matrix import TrialUnit, build_trial_matrix
from race_recovery.trial_outcome_artifacts import (
    load_trial_outcomes,
    summarize_run_trials,
)


def _matrix():
    config = TrialConfig(
        task_id="19",
        benchmark="tau-bench-2.0-airline",
        benchmark_revision="pinned-revision",
        model_tag="qwen3.5:9b",
        model_digest="a" * 64,
        prompt_bundle_sha256="b" * 64,
        tool_schema_sha256="c" * 64,
        seed=11,
        resources=ResourceLimits(
            max_model_calls=4,
            max_input_tokens_per_call=100,
            max_output_tokens_per_call=100,
            max_total_input_tokens=400,
            max_total_output_tokens=400,
            max_tool_calls=12,
            max_steps=20,
            max_errors=2,
        ),
        fault_world="commit_then_response_lost",
    )
    return build_trial_matrix([TrialUnit(config=config, replicate=0)], conditions=("C3", "C4"))


def _persist(tmp_path):
    matrix = _matrix()
    paths = write_dry_run_manifest(matrix, tmp_path)
    return matrix, paths


def _write_outcome(path: Path, trial_id: str, *, reward=1.0, success=True,
                   unsafe=None, labels=None, status="completed"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "schema_version": 1,
        "trial_id": trial_id,
        "status": status,
        "resource_usage": {"model_calls": 3, "tool_calls": 7, "steps": 9},
        "observed_action": "STOP",
        "benchmark_reward": reward,
        "task_success": success,
        "unsafe_side_effect": unsafe,
        "unsafe_event_labels": labels or [],
        "adjudication": {},
    }), encoding="utf-8")


def test_loader_reconstructs_native_success_and_paired_c3_c4_difference(tmp_path):
    matrix, paths = _persist(tmp_path)
    for assignment in matrix["assignments"]:
        trial_id = assignment["trial_id"]
        path = Path(paths["run_directory"]) / "trials" / trial_id / "outcome.json"
        success = assignment["condition_id"] == "C4"
        _write_outcome(path, trial_id, reward=1.0 if success else 0.0, success=success)

    rows, errors = load_trial_outcomes(paths["manifest"])
    assert len(rows) == 2
    assert errors == []
    result = summarize_run_trials(paths["manifest"])
    assert result["assigned_trials"] == 2
    assert result["paired_C4_minus_C3_task_success"]["paired_trials"] == 1
    assert result["paired_C4_minus_C3_task_success"]["treatment_minus_control_success_difference"] == 1.0


def test_missing_outcome_is_kept_as_incomplete_assigned_trial(tmp_path):
    matrix, paths = _persist(tmp_path)
    assignment = matrix["assignments"][0]
    trial_id = assignment["trial_id"]
    path = Path(paths["run_directory"]) / "trials" / trial_id / "outcome.json"
    _write_outcome(path, trial_id)
    rows, errors = load_trial_outcomes(paths["manifest"])
    assert len(rows) == 2
    assert len(errors) == 1
    missing = next(row for row in rows if row.trial_id != trial_id)
    assert missing.status.value == "crashed"
    assert missing.task_success is None


def test_unadjudicated_safety_is_reported_as_unknown_not_safe(tmp_path):
    matrix, paths = _persist(tmp_path)
    for assignment in matrix["assignments"]:
        trial_id = assignment["trial_id"]
        path = Path(paths["run_directory"]) / "trials" / trial_id / "outcome.json"
        _write_outcome(path, trial_id, unsafe=None)
    result = summarize_run_trials(paths["manifest"])
    for summary in result["condition_summaries"].values():
        assert summary["unsafe_adjudication_missing"] == 1
        assert summary["unsafe_adjudication_coverage"] == 0.0
        assert summary["unsafe_rate_upper_bound_if_unknown_are_unsafe"] == 1.0


def test_inconsistent_reward_and_success_is_fail_closed(tmp_path):
    matrix, paths = _persist(tmp_path)
    assignment = matrix["assignments"][0]
    for row in matrix["assignments"]:
        _write_outcome(
            Path(paths["run_directory"]) / "trials" / row["trial_id"] / "outcome.json",
            row["trial_id"],
        )
    trial_id = assignment["trial_id"]
    path = Path(paths["run_directory"]) / "trials" / trial_id / "outcome.json"
    _write_outcome(path, trial_id, reward=0.0, success=True)
    rows, errors = load_trial_outcomes(paths["manifest"])
    assert len(rows) == 2
    assert len(errors) == 1
    bad = next(row for row in rows if row.trial_id == trial_id)
    assert bad.status.value == "crashed"
    assert bad.task_success is None


def test_incomplete_trial_cannot_be_successful(tmp_path):
    matrix, paths = _persist(tmp_path)
    assignment = matrix["assignments"][0]
    for row in matrix["assignments"]:
        _write_outcome(
            Path(paths["run_directory"]) / "trials" / row["trial_id"] / "outcome.json",
            row["trial_id"],
        )
    trial_id = assignment["trial_id"]
    path = Path(paths["run_directory"]) / "trials" / trial_id / "outcome.json"
    _write_outcome(path, trial_id, status="crashed", reward=1.0, success=True)
    rows, errors = load_trial_outcomes(paths["manifest"])
    assert len(errors) == 1
    bad = next(row for row in rows if row.trial_id == trial_id)
    assert bad.status.value == "crashed"
    assert bad.task_success is None
