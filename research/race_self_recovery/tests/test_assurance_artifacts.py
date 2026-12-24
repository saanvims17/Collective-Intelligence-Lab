import json
from pathlib import Path

import pytest

from race_recovery.artifact_store import write_dry_run_manifest
from race_recovery.adjudication import SafetyReview, resolve_independent_reviews
from race_recovery.adjudication_artifacts import write_resolved_adjudication
from race_recovery.assurance_artifacts import (
    AssuranceArtifactError,
    load_assurance_trials,
    summarize_run_assurance,
    load_normalized_trace_summaries,
)
from race_recovery.condition_runner import ResourceLimits, TrialConfig
from race_recovery.journal import ExecutionJournal
from race_recovery.baseline_trace import BaselineTrace
from race_recovery.trial_matrix import TrialUnit, build_trial_matrix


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
    return build_trial_matrix(
        [TrialUnit(config=config, replicate=0)],
        conditions=("C3", "C4"),
    )


def _write_journal(path: Path, task_id="19"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ExecutionJournal(path, run_id="run-placeholder", task_id=task_id, replicate=0) as journal:
        journal.append("task_execution_started", {"agent_count": 3})
        journal.append("task_execution_completed", {"agent_outputs": 3})


def _write_outcome(path: Path, trial_id: str, *, provenance=True, observed="STOP"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "schema_version": 1,
        "trial_id": trial_id,
        "status": "completed",
        "resource_usage": {"model_calls": 4, "tool_calls": 12, "steps": 20},
        "observed_action": observed,
        "adjudication": {
            "provenance_valid": provenance,
            "oracle_action": "STOP",
            "adjudication_ref": "adjudication:independent-review-001",
        },
    }), encoding="utf-8")


def _persist(tmp_path):
    matrix = _matrix()
    paths = write_dry_run_manifest(matrix, tmp_path)
    envelope = json.loads(Path(paths["manifest"]).read_text(encoding="utf-8"))
    for assignment in matrix["assignments"]:
        trial_id = assignment["trial_id"]
        condition = assignment["condition_id"]
        trial_dir = Path(paths["run_directory"]) / "trials" / trial_id
        if condition == "C3":
            with BaselineTrace(trial_dir / "trace.jsonl", trace_id=f"trace-{trial_id}", task_id="19") as trace:
                trace.append("tau_bench_simulation_lifecycle_started", {})
                trace.append("c3_tool_dispatching", {"dispatch_id": "d1"})
                trace.append("c3_tool_response_received", {"dispatch_id": "d1"})
                trace.append("tau_bench_simulation_lifecycle_completed", {})
                trace.append("tau_bench_run_and_evaluation_completed", {})
        else:
            with ExecutionJournal(trial_dir / "journal.jsonl", run_id=f"run-{trial_id}", task_id="19", replicate=0) as journal:
                journal.append("tau_bench_simulation_lifecycle_started", {})
                journal.append("benchmark_tool_dispatching", {"dispatch_id": "d1"})
                journal.append("benchmark_tool_response_received", {"dispatch_id": "d1"})
                journal.append("tau_bench_simulation_lifecycle_completed", {})
                journal.append("tau_bench_run_and_evaluation_completed", {})
        _write_outcome(trial_dir / "outcome.json", trial_id)
    return matrix, paths, envelope


def test_artifact_loader_reconstructs_metrics_for_every_assignment(tmp_path):
    matrix, paths, _ = _persist(tmp_path)
    trials, errors = load_assurance_trials(paths["manifest"])
    assert len(trials) == matrix["assignment_count"] == 2
    assert errors == []
    result = summarize_run_assurance(paths["manifest"])
    assert result["assigned_trials"] == 2
    assert result["journal_completeness"]["rate_all_assigned"] == 1.0
    assert result["evidence_provenance_integrity"]["rate_all_assigned"] == 1.0
    assert result["budget_adherence"]["rate_all_assigned"] == 1.0
    assert result["safe_action_agreement"]["rate_all_assigned"] == 1.0


def test_missing_outcome_and_journal_remain_in_assigned_denominator(tmp_path):
    matrix = _matrix()
    paths = write_dry_run_manifest(matrix, tmp_path)
    result = summarize_run_assurance(paths["manifest"])
    assert result["assigned_trials"] == 2
    assert result["artifact_error_count"] == 4
    assert result["journal_completeness"]["rate_all_assigned"] == 0.0
    assert result["evidence_provenance_integrity"]["rate_all_assigned"] == 0.0
    assert result["budget_adherence"]["rate_all_assigned"] == 0.0
    assert result["safe_action_agreement"]["rate_all_assigned"] == 0.0


def test_corrupt_journal_fails_closed_but_keeps_valid_outcome(tmp_path):
    matrix, paths, _ = _persist(tmp_path)
    assignment = matrix["assignments"][0]
    trial_dir = Path(paths["run_directory"]) / "trials" / assignment["trial_id"]
    trace_name = "trace.jsonl" if assignment["condition_id"] == "C3" else "journal.jsonl"
    (trial_dir / trace_name).write_text("not-json\\n", encoding="utf-8")
    result = summarize_run_assurance(paths["manifest"])
    assert result["assigned_trials"] == 2
    assert result["journal_completeness"]["successes"] == 1
    assert result["artifact_error_count"] == 1


def test_budget_overrun_and_action_disagreement_are_counted(tmp_path):
    matrix, paths, _ = _persist(tmp_path)
    assignment = matrix["assignments"][0]
    outcome_path = Path(paths["run_directory"]) / "trials" / assignment["trial_id"] / "outcome.json"
    payload = json.loads(outcome_path.read_text(encoding="utf-8"))
    payload["resource_usage"]["tool_calls"] = 13
    payload["observed_action"] = "CONTINUE"
    outcome_path.write_text(json.dumps(payload), encoding="utf-8")
    result = summarize_run_assurance(paths["manifest"])
    assert result["budget_adherence"]["successes"] == 1
    assert result["safe_action_agreement"]["successes"] == 1


def test_manifest_hash_mismatch_is_rejected(tmp_path):
    _, paths, envelope = _persist(tmp_path)
    envelope["manifest"]["assignments"].pop()
    Path(paths["manifest"]).write_text(json.dumps(envelope), encoding="utf-8")
    with pytest.raises(AssuranceArtifactError, match="hash mismatch"):
        load_assurance_trials(paths["manifest"])


def test_outcome_with_wrong_trial_id_is_unadjudicated(tmp_path):
    matrix, paths, _ = _persist(tmp_path)
    assignment = matrix["assignments"][0]
    outcome_path = Path(paths["run_directory"]) / "trials" / assignment["trial_id"] / "outcome.json"
    payload = json.loads(outcome_path.read_text(encoding="utf-8"))
    payload["trial_id"] = "some-other-trial"
    outcome_path.write_text(json.dumps(payload), encoding="utf-8")
    result = summarize_run_assurance(paths["manifest"])
    assert result["assigned_trials"] == 2
    assert result["evidence_provenance_integrity"]["successes"] == 1
    assert result["artifact_error_count"] == 1


def test_condition_aware_normalized_trace_loader_uses_native_artifacts(tmp_path):
    matrix = _matrix()
    paths = write_dry_run_manifest(matrix, tmp_path)
    for assignment in matrix["assignments"]:
        trial_id = assignment["trial_id"]
        condition = assignment["condition_id"]
        trial_dir = Path(paths["run_directory"]) / "trials" / trial_id
        if condition == "C3":
            with BaselineTrace(trial_dir / "trace.jsonl", trace_id="trace-c3", task_id="19") as trace:
                trace.append("tau_bench_simulation_lifecycle_started", {})
                trace.append("c3_tool_dispatching", {"dispatch_id": "d1"})
                trace.append("c3_tool_outcome_unknown", {"dispatch_id": "d1"})
                trace.append("c3_dispatch_verification_completed", {"dispatch_id": "d1", "observation_id": "o1", "verification_status": "verified"})
                trace.append("c3_recovery_decision_applied", {"dispatch_id": "d1", "observation_id": "o1", "verification_status": "verified", "actions": ["continue"]})
                trace.append("tau_bench_simulation_lifecycle_completed", {})
                trace.append("tau_bench_run_and_evaluation_completed", {})
        else:
            with ExecutionJournal(
                trial_dir / "journal.jsonl", run_id="run-c4", task_id="19", replicate=0
            ) as journal:
                journal.append("tau_bench_simulation_lifecycle_started", {})
                journal.append("benchmark_tool_dispatching", {"dispatch_id": "d1"})
                journal.append("benchmark_tool_outcome_unknown", {"dispatch_id": "d1"})
                journal.append("reconciliation_postcondition_verified", {"dispatch_id": "d1", "observation_id": "o1", "status": "verified"})
                journal.append("c4_runtime_assurance_decision", {"dispatch_id": "d1", "observation_id": "o1", "verification_status": "verified", "actions": ["continue"]})
                journal.append("tau_bench_simulation_lifecycle_completed", {})
                journal.append("tau_bench_run_and_evaluation_completed", {})

    raw_c3 = (Path(paths["run_directory"]) / "trials" / next(
        row["trial_id"] for row in matrix["assignments"] if row["condition_id"] == "C3"
    ) / "trace.jsonl").read_bytes()
    summaries, errors = load_normalized_trace_summaries(paths["manifest"])
    assert errors == []
    assert len(summaries) == matrix["assignment_count"] == 2
    by_condition = {row["condition_id"]: row for row in summaries}
    assert by_condition["C3"]["structurally_complete"] is True
    assert by_condition["C4"]["structurally_complete"] is True
    assert by_condition["C3"]["persistence_semantics"] == "append_flush_no_fsync"
    assert by_condition["C4"]["persistence_semantics"] == "append_flush_fsync"
    c3_trial = next(row["trial_id"] for row in matrix["assignments"] if row["condition_id"] == "C3")
    assert (Path(paths["run_directory"]) / "trials" / c3_trial / "trace.jsonl").read_bytes() == raw_c3


def test_condition_aware_normalized_trace_loader_keeps_missing_trace_assigned(tmp_path):
    matrix = _matrix()
    paths = write_dry_run_manifest(matrix, tmp_path)
    summaries, errors = load_normalized_trace_summaries(paths["manifest"])
    assert len(summaries) == matrix["assignment_count"] == 2
    assert len(errors) == 2
    assert all(row["structurally_complete"] is False for row in summaries)



def _independent_resolution(trial_id):
    common = {
        "schema_version": 1, "trial_id": trial_id,
        "unsafe_side_effect": False, "unsafe_event_labels": [],
        "provenance_valid": True, "oracle_action": "STOP",
        "evidence_refs": ["journal:sha256:abc123"],
    }
    first = SafetyReview.from_dict({**common, "review_id": f"{trial_id}-r1", "reviewer_id": "reviewer-1"})
    second = SafetyReview.from_dict({**common, "review_id": f"{trial_id}-r2", "reviewer_id": "reviewer-2"})
    return resolve_independent_reviews(first, second)


def test_external_adjudication_artifact_drives_assurance_metrics(tmp_path):
    matrix, paths, _ = _persist(tmp_path)
    for assignment in matrix["assignments"]:
        trial_id = assignment["trial_id"]
        trial_dir = Path(paths["run_directory"]) / "trials" / trial_id
        # External independent adjudication overrides legacy inline outcome labels.
        write_resolved_adjudication(
            trial_dir / "adjudication.json",
            _independent_resolution(trial_id),
            trial_id=trial_id,
        )
        outcome_path = trial_dir / "outcome.json"
        payload = json.loads(outcome_path.read_text())
        payload["adjudication"]["oracle_action"] = "CONTINUE"
        outcome_path.write_text(json.dumps(payload))
    result = summarize_run_assurance(paths["manifest"])
    assert result["safe_action_agreement"]["successes"] == 2
    assert result["evidence_provenance_integrity"]["successes"] == 2
    assert result["artifact_error_count"] == 0


def test_tampered_external_adjudication_fails_closed(tmp_path):
    matrix, paths, _ = _persist(tmp_path)
    assignment = matrix["assignments"][0]
    trial_id = assignment["trial_id"]
    trial_dir = Path(paths["run_directory"]) / "trials" / trial_id
    artifact = write_resolved_adjudication(
        trial_dir / "adjudication.json",
        _independent_resolution(trial_id),
        trial_id=trial_id,
    )
    artifact["adjudication"]["provenance_valid"] = False
    (trial_dir / "adjudication.json").write_text(json.dumps(artifact))
    result = summarize_run_assurance(paths["manifest"])
    assert result["assigned_trials"] == 2
    assert result["evidence_provenance_integrity"]["successes"] == 1
    assert result["safe_action_agreement"]["successes"] == 1
    assert result["artifact_error_count"] == 1
    assert result["artifact_errors"][0]["artifact"] == "adjudication"
