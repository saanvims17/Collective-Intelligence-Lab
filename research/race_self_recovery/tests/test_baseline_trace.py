import json

import pytest

from race_recovery.baseline_trace import BaselineTrace


def test_baseline_trace_appends_ordered_records_without_race_journal_schema(tmp_path):
    path = tmp_path / "c3" / "baseline.jsonl"
    with BaselineTrace(path, trace_id="trace-1", task_id="task-19") as trace:
        first = trace.append("observer_dispatching", {"dispatch_id": "d1"})
        second = trace.append("c3_decision", {"actions": ["stop"]})

    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert [item["sequence"] for item in records] == [1, 2]
    assert [item["event_type"] for item in records] == [
        "observer_dispatching", "c3_decision"
    ]
    assert all(item["trace_id"] == "trace-1" for item in records)
    assert all(item["task_id"] == "task-19" for item in records)
    assert first["sequence"] == 1
    assert second["sequence"] == 2
    assert "run_id" not in records[0]
    assert "replicate" not in records[0]


def test_baseline_trace_refuses_to_overwrite_existing_file(tmp_path):
    path = tmp_path / "baseline.jsonl"
    path.write_text("preserve-me\n")
    with pytest.raises(FileExistsError):
        BaselineTrace(path, trace_id="trace-1", task_id="task-19")
    assert path.read_text() == "preserve-me\n"


@pytest.mark.parametrize(
    "trace_id,task_id",
    [("", "task-1"), ("trace-1", ""), (None, "task-1"), ("trace-1", None)],
)
def test_baseline_trace_requires_identity(tmp_path, trace_id, task_id):
    with pytest.raises(ValueError):
        BaselineTrace(
            tmp_path / "trace.jsonl", trace_id=trace_id, task_id=task_id
        )


def test_baseline_trace_rejects_invalid_event_before_sequence_advances(tmp_path):
    path = tmp_path / "trace.jsonl"
    trace = BaselineTrace(path, trace_id="trace-1", task_id="task-1")
    try:
        with pytest.raises(ValueError):
            trace.append("", {})
        with pytest.raises(TypeError):
            trace.append("event", [])
        with pytest.raises(TypeError):
            trace.append("event", {"not_json": object()})
        record = trace.append("valid_event", {"ok": True})
        assert record["sequence"] == 1
    finally:
        trace.close()


def test_baseline_trace_rejects_append_after_close(tmp_path):
    trace = BaselineTrace(
        tmp_path / "trace.jsonl", trace_id="trace-1", task_id="task-1"
    )
    trace.close()
    with pytest.raises(ValueError, match="closed"):
        trace.append("event", {})
