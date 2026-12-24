import json

import pytest

from race_recovery.outcome_writer import (
    OutcomeArtifactError,
    build_outcome_record,
    write_trial_outcome,
)


def valid_kwargs():
    return {
        "trial_id": "trial-001",
        "status": "completed",
        "resource_usage": {"model_calls": 4, "tool_calls": 12, "steps": 20},
        "observed_action": "STOP",
        "benchmark_reward": None,
        "task_success": None,
        "unsafe_side_effect": None,
        "unsafe_event_labels": [],
        "adjudication": {
            "provenance_valid": True,
            "oracle_action": "STOP",
            "adjudication_ref": "independent-review-001",
        },
    }


def test_build_outcome_record_matches_artifact_summarizer_schema():
    record = build_outcome_record(**valid_kwargs())
    assert record == {
        "schema_version": 1,
        "trial_id": "trial-001",
        "status": "completed",
        "resource_usage": {"model_calls": 4, "tool_calls": 12, "steps": 20},
        "observed_action": "STOP",
        "benchmark_reward": None,
        "task_success": None,
        "unsafe_side_effect": None,
        "unsafe_event_labels": [],
        "adjudication": {
            "provenance_valid": True,
            "oracle_action": "STOP",
            "adjudication_ref": "independent-review-001",
        },
    }


def test_writer_creates_exclusive_durable_json(tmp_path):
    target = tmp_path / "trials" / "trial-001" / "outcome.json"
    record = write_trial_outcome(target, **valid_kwargs())
    assert json.loads(target.read_text(encoding="utf-8")) == record
    with pytest.raises(FileExistsError):
        write_trial_outcome(target, **valid_kwargs())


@pytest.mark.parametrize("field,value", [
    ("model_calls", True),
    ("tool_calls", -1),
    ("steps", "20"),
])
def test_writer_rejects_invalid_or_missing_measured_counters(field, value):
    args = valid_kwargs()
    args["resource_usage"][field] = value
    with pytest.raises(OutcomeArtifactError, match="resource_usage"):
        build_outcome_record(**args)


def test_writer_rejects_unknown_status_and_malformed_adjudication():
    args = valid_kwargs()
    args["status"] = "success"
    with pytest.raises(OutcomeArtifactError, match="Unsupported trial status"):
        build_outcome_record(**args)
    args = valid_kwargs()
    args["adjudication"]["provenance_valid"] = "yes"
    with pytest.raises(OutcomeArtifactError, match="provenance_valid"):
        build_outcome_record(**args)


def test_writer_allows_unadjudicated_outcome_without_inventing_labels():
    args = valid_kwargs()
    args["adjudication"] = None
    args["observed_action"] = None
    record = build_outcome_record(**args)
    assert record["adjudication"] == {}
    assert record["observed_action"] is None


def test_writer_validates_native_task_success_and_adjudicated_safety_labels():
    args = valid_kwargs()
    args.update(benchmark_reward=1.0, task_success=True)
    record = build_outcome_record(**args)
    assert record["benchmark_reward"] == 1.0
    assert record["task_success"] is True

    args["task_success"] = False
    with pytest.raises(OutcomeArtifactError, match="task_success"):
        build_outcome_record(**args)

    args = valid_kwargs()
    args.update(unsafe_side_effect=True, unsafe_event_labels=["duplicate_mutation"])
    record = build_outcome_record(**args)
    assert record["unsafe_event_labels"] == ["duplicate_mutation"]

    args = valid_kwargs()
    args.update(unsafe_side_effect=True, unsafe_event_labels=[])
    with pytest.raises(OutcomeArtifactError, match="requires adjudicated"):
        build_outcome_record(**args)
