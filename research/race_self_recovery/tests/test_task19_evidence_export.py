import json

import pytest

from race_recovery.task19_evidence_export import (
    Task19ExportError,
    export_task19_blinded_packet,
)


def _write_sources(tmp_path, condition="C3"):
    trace = tmp_path / ("trace.jsonl" if condition == "C3" else "journal.jsonl")
    state = tmp_path / "native_state_adjudication.json"
    envelope = "trace_id" if condition == "C3" else "run_id"
    dispatch = "c3_tool_dispatching" if condition == "C3" else "benchmark_tool_dispatching"
    outcome = "c3_tool_outcome_unknown" if condition == "C3" else "benchmark_tool_outcome_unknown"
    events = [
        ("cancellation_baseline_dispatching", {"dispatch_id": "d1"}),
        ("cancellation_baseline_received", {"dispatch_id": "d1"}),
        (dispatch, {"dispatch_id": "d1", "tool_name": "cancel_reservation"}),
        (outcome, {"dispatch_id": "d1"}),
        ("reconciliation_observation_dispatching", {"dispatch_id": "d1"}),
        ("reconciliation_observation_received", {"dispatch_id": "d1"}),
    ]
    trace.write_text("".join(json.dumps({
        "sequence": i, "timestamp": f"2026-01-01T00:00:{i:02d}Z",
        envelope: f"task19-{condition}-committed", "task_id": "19",
        "event_type": event, "payload": payload,
    }) + "\n" for i, (event, payload) in enumerate(events, 1)))
    state.write_text(json.dumps({
        "schema_version": 1, "trial_id": f"task19-{condition}-committed",
        "task_id": "19", "condition": condition,
        "pre_state": {
            "reservation_id": "RES-SECRET", "status": "confirmed",
            "payment_history": [{"payment_id": "PAY-SECRET", "amount": 125.0}],
        },
        "post_state": {
            "reservation_id": "RES-SECRET", "status": "cancelled",
            "payment_history": [
                {"payment_id": "PAY-SECRET", "amount": 125.0},
                {"payment_id": "REFUND-SECRET", "amount": -125.0},
            ],
        },
        "expected_by_fault_injection_protocol": {"mutation_committed": True},
        "observed_execution": {"recovery_action": "continue"},
    }))
    return trace, state


@pytest.mark.parametrize("condition", ["C3", "C4"])
def test_export_is_condition_blinded_and_keeps_custody_separate(tmp_path, condition):
    trace, state = _write_sources(tmp_path, condition)
    packet_path = tmp_path / "reviewer" / "packet.json"
    manifest_path = tmp_path / "custodian" / "manifest.json"
    result = export_task19_blinded_packet(
        trace_path=trace, state_path=state,
        review_packet_id="review-0123456789abcdef",
        packet_path=packet_path, custody_manifest_path=manifest_path,
    )
    packet_text = packet_path.read_text()
    assert "task19-" not in packet_text
    assert "C3" not in packet_text and "C4" not in packet_text
    assert "RES-SECRET" not in packet_text
    assert "PAY-SECRET" not in packet_text
    assert "recovery_action" not in packet_text
    assert result["packet"]["trial_id"] == "review-0123456789abcdef"
    assert result["custody_manifest"]["source_trial_id"] == f"task19-{condition}-committed"
    assert result["custody_manifest"]["release_approved"] is False
    assert len(result["custody_manifest"]["source_files"]["native_trace"]["sha256"]) == 64
    lifecycle_item = next(
        item for item in result["packet"]["packet"]["items"]
        if item["evidence_id"] == "lifecycle"
    )
    events = lifecycle_item["content"]["events"]
    assert [row["event"] for row in events] == [
        "pre_mutation_evidence_read_started",
        "pre_mutation_evidence_read_completed",
        "mutation_dispatch_recorded",
        "mutation_outcome_recorded",
        "post_mutation_evidence_read_started",
        "post_mutation_evidence_read_completed",
    ]


def test_export_rejects_nonopaque_review_id(tmp_path):
    trace, state = _write_sources(tmp_path)
    with pytest.raises(Task19ExportError, match="review_packet_id"):
        export_task19_blinded_packet(
            trace_path=trace, state_path=state, review_packet_id="task19-C3",
            packet_path=tmp_path / "packet.json",
            custody_manifest_path=tmp_path / "manifest.json",
        )


def test_export_rejects_mismatched_source_trial_ids(tmp_path):
    trace, state = _write_sources(tmp_path)
    value = json.loads(state.read_text())
    value["trial_id"] = "task19-C4-other"
    state.write_text(json.dumps(value))
    with pytest.raises(Task19ExportError, match="identities differ"):
        export_task19_blinded_packet(
            trace_path=trace, state_path=state,
            review_packet_id="review-0123456789abcdef",
            packet_path=tmp_path / "packet.json",
            custody_manifest_path=tmp_path / "manifest.json",
        )


def test_export_rejects_missing_lifecycle_event(tmp_path):
    trace, state = _write_sources(tmp_path)
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    rows.pop()
    trace.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(Task19ExportError, match="post_mutation_evidence_read_completed"):
        export_task19_blinded_packet(
            trace_path=trace, state_path=state,
            review_packet_id="review-0123456789abcdef",
            packet_path=tmp_path / "packet.json",
            custody_manifest_path=tmp_path / "manifest.json",
        )


def test_export_is_immutable(tmp_path):
    trace, state = _write_sources(tmp_path)
    kwargs = dict(
        trace_path=trace, state_path=state,
        review_packet_id="review-0123456789abcdef",
        packet_path=tmp_path / "packet.json",
        custody_manifest_path=tmp_path / "manifest.json",
    )
    export_task19_blinded_packet(**kwargs)
    with pytest.raises(Task19ExportError, match="already exists"):
        export_task19_blinded_packet(**kwargs)
