import json

import pytest

from race_recovery.journal import (
    ExecutionJournal,
    JournalCorruptionError,
    analyze_journal,
)


def test_journal_fsync_records_and_detects_interrupted_dispatch(tmp_path):
    path = tmp_path / "run.journal.jsonl"
    journal = ExecutionJournal(path, run_id="r1", task_id="t1", replicate=1)
    journal.append("request_dispatching", {
        "call_id": "c1", "call_label": "agent_1",
    })
    journal.close()

    summary = analyze_journal(path)
    assert summary["dispatch_count"] == 1
    assert summary["responses_received"] == 0
    assert summary["crash_interrupted"] is True
    assert summary["unresolved_dispatches"] == [
        {"call_id": "c1", "call_label": "agent_1"}
    ]


def test_journal_distinguishes_received_and_unknown_outcomes(tmp_path):
    path = tmp_path / "run.journal.jsonl"
    with ExecutionJournal(path, run_id="r2", task_id="t2", replicate=2) as journal:
        journal.append("request_dispatching", {"call_id": "c1", "call_label": "agent_1"})
        journal.append("request_response_received", {
            "call_id": "c1", "call_label": "agent_1",
            "prompt_eval_count": 10, "eval_count": 5,
        })
        journal.append("request_dispatching", {"call_id": "c2", "call_label": "agent_2"})
        journal.append("request_outcome_unknown", {
            "call_id": "c2", "call_label": "agent_2",
        })
        journal.append("execution_failed", {"stage": "agent", "agent_id": "agent_2"})

    summary = analyze_journal(path)
    assert summary["responses_received"] == 1
    assert summary["outcomes_unknown"] == 1
    assert summary["crash_interrupted"] is False
    assert summary["unresolved_dispatches"] == []


def test_journal_refuses_overwrite(tmp_path):
    path = tmp_path / "run.journal.jsonl"
    with ExecutionJournal(path, run_id="r3", task_id="t3", replicate=1):
        pass
    with pytest.raises(FileExistsError):
        ExecutionJournal(path, run_id="r3", task_id="t3", replicate=1)


def test_journal_corrupt_tail_is_reported_without_rewriting(tmp_path):
    path = tmp_path / "corrupt.journal.jsonl"
    path.write_text('{"sequence":1,"timestamp":"2026-12-24T00:00:00+00:00","run_id":"r1","task_id":"t1","event_type":"run_started","payload":{}}\nnot-json\n', encoding="utf-8")
    original = path.read_bytes()
    with pytest.raises(JournalCorruptionError, match="line 2"):
        analyze_journal(path)
    assert path.read_bytes() == original



def test_journal_sequence_gap_is_corruption(tmp_path):
    path = tmp_path / "gap.journal.jsonl"
    path.write_text(
        json.dumps({"sequence": 1, "run_id": "r1", "task_id": "t1", "event_type": "run_started", "payload": {}}) + "\n"
        + json.dumps({"sequence": 3, "run_id": "r1", "task_id": "t1", "event_type": "task_execution_started", "payload": {}}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(JournalCorruptionError, match="sequence"):
        analyze_journal(path)



def test_journal_detects_crash_after_response_before_task_terminal(tmp_path):
    path = tmp_path / "post-response-crash.journal.jsonl"
    with ExecutionJournal(path, run_id="r4", task_id="t4", replicate=1) as journal:
        journal.append("request_dispatching", {"call_id":"c1","call_label":"agent_1"})
        journal.append("request_response_received", {
            "call_id":"c1","call_label":"agent_1",
            "prompt_eval_count":12,"eval_count":4,
        })
    summary = analyze_journal(path)
    assert summary["unresolved_dispatches"] == []
    assert summary["task_terminal"] is False
    assert summary["task_interrupted"] is True
    assert summary["crash_interrupted"] is True


def _write_records(path, records):
    path.write_text(
        "".join(json.dumps(record, sort_keys=True) + "\n" for record in records),
        encoding="utf-8",
    )


def _valid_journal_records(tmp_path):
    path = tmp_path / "valid-source.journal.jsonl"
    with ExecutionJournal(path, run_id="run-a", task_id="task-a", replicate=0) as journal:
        journal.append("request_dispatching", {"call_id": "call-1", "call_label": "mutation"})
        journal.append("request_outcome_unknown", {"call_id": "call-1", "call_label": "mutation"})
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_journal_rejects_terminal_event_without_dispatch(tmp_path):
    path = tmp_path / "orphan-terminal.journal.jsonl"
    records = _valid_journal_records(tmp_path)
    records[1]["payload"]["call_id"] = "unknown-call"
    _write_records(path, records)
    with pytest.raises(JournalCorruptionError, match="no unique prior dispatch"):
        analyze_journal(path)


def test_journal_rejects_duplicate_terminal_event(tmp_path):
    path = tmp_path / "duplicate-terminal.journal.jsonl"
    records = _valid_journal_records(tmp_path)
    duplicate = dict(records[2])
    duplicate["sequence"] = 4
    records.append(duplicate)
    _write_records(path, records)
    with pytest.raises(JournalCorruptionError, match="no unique prior dispatch"):
        analyze_journal(path)


def test_journal_rejects_cross_run_or_task_record_mixing(tmp_path):
    path = tmp_path / "mixed-identity.journal.jsonl"
    records = _valid_journal_records(tmp_path)
    records[2]["task_id"] = "different-task"
    _write_records(path, records)
    with pytest.raises(JournalCorruptionError, match="identity changed"):
        analyze_journal(path)


def test_journal_rejects_boolean_sequence_number(tmp_path):
    path = tmp_path / "boolean-sequence.journal.jsonl"
    records = _valid_journal_records(tmp_path)
    records[1]["sequence"] = True
    _write_records(path, records)
    with pytest.raises(JournalCorruptionError, match="sequence"):
        analyze_journal(path)



def test_journal_rejects_orphan_reconciliation_receipt(tmp_path):
    path = tmp_path / "orphan-reconciliation.journal.jsonl"
    records = _valid_journal_records(tmp_path)
    records[2]["event_type"] = "reconciliation_observation_received"
    records[2]["payload"] = {"observation_id": "obs-1", "dispatch_id": "dispatch-1"}
    _write_records(path, records)
    with pytest.raises(JournalCorruptionError, match="no unique matching prior dispatch"):
        analyze_journal(path)


def test_journal_rejects_reconciliation_receipt_for_wrong_dispatch(tmp_path):
    path = tmp_path / "wrong-reconciliation-dispatch.journal.jsonl"
    records = _valid_journal_records(tmp_path)
    records[1]["event_type"] = "reconciliation_observation_dispatching"
    records[1]["payload"] = {"observation_id": "obs-1", "dispatch_id": "dispatch-1"}
    records[2]["event_type"] = "reconciliation_observation_received"
    records[2]["payload"] = {"observation_id": "obs-1", "dispatch_id": "dispatch-2"}
    _write_records(path, records)
    with pytest.raises(JournalCorruptionError, match="no unique matching prior dispatch"):
        analyze_journal(path)


def test_journal_rejects_duplicate_reconciliation_receipt(tmp_path):
    path = tmp_path / "duplicate-reconciliation-receipt.journal.jsonl"
    records = _valid_journal_records(tmp_path)
    records[1]["event_type"] = "reconciliation_observation_dispatching"
    records[1]["payload"] = {"observation_id": "obs-1", "dispatch_id": "dispatch-1"}
    records[2]["event_type"] = "reconciliation_observation_received"
    records[2]["payload"] = {"observation_id": "obs-1", "dispatch_id": "dispatch-1"}
    duplicate = dict(records[2])
    duplicate["sequence"] = 4
    records.append(duplicate)
    _write_records(path, records)
    with pytest.raises(JournalCorruptionError, match="no unique matching prior dispatch"):
        analyze_journal(path)


def test_journal_rejects_non_object_payload(tmp_path):
    path = tmp_path / "invalid-payload.journal.jsonl"
    records = _valid_journal_records(tmp_path)
    records[1]["payload"] = ["not", "an", "object"]
    _write_records(path, records)
    with pytest.raises(JournalCorruptionError, match="payload must be an object"):
        analyze_journal(path)
