"""Mock-only tests for append-only execution event persistence."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from checkpoint.schema import (  # noqa: E402
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)
from persistence.experiment_ledger import ExperimentLedger  # noqa: E402


def make_checkpoint():
    return Checkpoint(
        checkpoint_id="CK_EVENTS_001",
        task_id="TASK_EVENTS_001",
        task=TaskData(
            question="Which city is supported?",
            evidence=(Evidence(source_id="S1", content="The venue was Mysuru."),),
            success_criteria=("Name the city.",),
        ),
        execution_state=ExecutionState(status=CheckpointStatus.INCOMPLETE),
        metadata=CheckpointMetadata(model_id="mock-model", input_tokens=0, output_tokens=0),
    )


def make_failed_run(ledger):
    ledger.save_failure(
        run_id="RUN_EVENTS_001",
        checkpoint=make_checkpoint(),
        config={"runtime_provider": "Ollama"},
        started_at="2026-12-13T00:00:00Z",
        finished_at="2026-12-13T00:00:01Z",
        error={"exception_type": "RuntimeError", "message": "D2 failed"},
    )


def test_failed_run_retains_ordered_partial_execution_events(tmp_path):
    ledger = ExperimentLedger(tmp_path / "events.sqlite3")
    make_failed_run(ledger)

    ledger.save_execution_events(
        "RUN_EVENTS_001",
        [
            {
                "stage": "A",
                "step_number": 1,
                "status": "succeeded",
                "transport_status": "succeeded",
                "validation_status": "passed",
                "input_tokens": 120,
                "output_tokens": 35,
                "latency_ms": 41.5,
                "state": {"provisional_answer": "Mysuru"},
                "details": {"request_attempts": []},
            },
            {
                "stage": "D2",
                "step_number": 1,
                "status": "failed",
                "transport_status": "succeeded",
                "validation_status": "failed",
                "input_tokens": None,
                "output_tokens": None,
                "latency_ms": 52.0,
                "state": {"status": "incomplete"},
                "error_type": "ValueError",
                "error_message": "Unknown evidence ID",
            },
        ],
    )

    run = ledger.get_run("RUN_EVENTS_001")
    assert run is not None
    assert run["status"] == "failed"
    assert [event["stage"] for event in run["events"]] == ["A", "D2"]
    assert run["events"][0]["input_tokens"] == 120
    assert run["events"][1]["validation_status"] == "failed"
    assert run["events"][1]["error_type"] == "ValueError"
    assert run["conditions"] == []


def test_event_ledger_rejects_unknown_parent_run(tmp_path):
    ledger = ExperimentLedger(tmp_path / "events.sqlite3")

    with pytest.raises(ValueError, match="Unknown experiment run"):
        ledger.save_execution_events(
            "MISSING_RUN",
            [{"stage": "A", "status": "succeeded"}],
        )


def test_event_ledger_rejects_negative_usage(tmp_path):
    ledger = ExperimentLedger(tmp_path / "events.sqlite3")
    make_failed_run(ledger)

    with pytest.raises(ValueError, match="input_tokens"):
        ledger.save_execution_events(
            "RUN_EVENTS_001",
            [{
                "stage": "A",
                "status": "succeeded",
                "input_tokens": -1,
            }],
        )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("step_number", -1),
        ("step_number", 1.5),
        ("step_number", "1"),
        ("step_number", True),
        ("latency_ms", -0.1),
        ("latency_ms", "12.5"),
        ("latency_ms", float("nan")),
        ("latency_ms", float("inf")),
        ("latency_ms", True),
    ],
)
def test_event_ledger_rejects_invalid_step_and_latency_values(
    tmp_path, field, value
):
    ledger = ExperimentLedger(tmp_path / f"invalid_{field}.sqlite3")
    make_failed_run(ledger)

    with pytest.raises(ValueError, match=field):
        ledger.save_execution_events(
            "RUN_EVENTS_001",
            [{"stage": "A", "status": "succeeded", field: value}],
        )
