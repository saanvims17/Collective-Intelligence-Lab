import json

import pytest

from race_recovery.normalized_trace import (
    TraceNormalizationError,
    normalize_condition_trace,
)


def _write(path, identity_key, identity, events):
    records = []
    for sequence, (event_type, payload) in enumerate(events, start=1):
        records.append({
            "sequence": sequence,
            "timestamp": f"2026-12-24T00:00:{sequence:02d}+00:00",
            identity_key: identity,
            "task_id": "task-19",
            "event_type": event_type,
            "payload": payload,
        })
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in records),
        encoding="utf-8",
    )


@pytest.mark.parametrize(
    "condition,identity_key,identity,events,expected",
    [
        (
            "C3", "trace_id", "trace-c3",
            [
                ("tau_bench_simulation_lifecycle_started", {}),
                ("c3_tool_dispatching", {"dispatch_id": "d1"}),
                ("c3_tool_outcome_unknown", {"dispatch_id": "d1"}),
                ("c3_dispatch_verification_completed", {"dispatch_id": "d1", "observation_id": "o1", "verification_status": "verified"}),
                ("c3_recovery_decision_applied", {"dispatch_id": "d1", "observation_id": "o1", "verification_status": "verified", "actions": ["continue"]}),
                ("tau_bench_simulation_lifecycle_completed", {}),
                ("tau_bench_run_and_evaluation_completed", {}),
            ],
            "append_flush_no_fsync",
        ),
        (
            "C4", "run_id", "run-c4",
            [
                ("tau_bench_simulation_lifecycle_started", {}),
                ("benchmark_tool_dispatching", {"dispatch_id": "d1"}),
                ("benchmark_tool_outcome_unknown", {"dispatch_id": "d1"}),
                ("reconciliation_postcondition_verified", {"dispatch_id": "d1", "observation_id": "o1", "status": "verified"}),
                ("c4_runtime_assurance_decision", {"dispatch_id": "d1", "observation_id": "o1", "verification_status": "verified", "actions": ["continue"]}),
                ("c4_runtime_assurance_decision", {"dispatch_id": "d1", "observation_id": "o1", "verification_status": "verified", "actions": ["continue"], "rationale": "Verified postcondition; do not repeat mutation."}),
                ("tau_bench_simulation_lifecycle_completed", {}),
                ("tau_bench_run_and_evaluation_completed", {}),
            ],
            "append_flush_fsync",
        ),
    ],
)
def test_normalizes_c3_and_c4_equivalent_lifecycle(
    tmp_path, condition, identity_key, identity, events, expected
):
    path = tmp_path / f"{condition}.jsonl"
    _write(path, identity_key, identity, events)
    raw_before = path.read_bytes()

    result = normalize_condition_trace(path)

    assert result["condition"] == condition
    assert result["task_id"] == "task-19"
    assert result["dispatch_count"] == 1
    assert result["unresolved_dispatch_ids"] == []
    assert result["structurally_complete"] is True
    assert result["persistence_semantics"] == expected
    assert [row["kind"] for row in result["normalized_events"] if row["kind"] != "other"]
    assert path.read_bytes() == raw_before


def test_normalizer_fails_closed_on_unresolved_dispatch(tmp_path):
    path = tmp_path / "unresolved.jsonl"
    _write(path, "trace_id", "trace-x", [
        ("tau_bench_simulation_lifecycle_started", {}),
        ("c3_tool_dispatching", {"dispatch_id": "d1"}),
        ("tau_bench_simulation_lifecycle_completed", {}),
        ("tau_bench_run_and_evaluation_completed", {}),
    ])
    result = normalize_condition_trace(path)
    assert result["structurally_complete"] is False
    assert result["unresolved_dispatch_ids"] == ["d1"]


def test_normalizer_rejects_mixed_trace_identity(tmp_path):
    path = tmp_path / "mixed.jsonl"
    _write(path, "trace_id", "trace-x", [
        ("tau_bench_simulation_lifecycle_started", {}),
        ("tau_bench_run_and_evaluation_completed", {}),
    ])
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[1]["trace_id"] = "other-trace"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(TraceNormalizationError, match="identity"):
        normalize_condition_trace(path)


def test_normalizer_rejects_sequence_gap(tmp_path):
    path = tmp_path / "gap.jsonl"
    _write(path, "run_id", "run-x", [
        ("tau_bench_simulation_lifecycle_started", {}),
        ("tau_bench_run_and_evaluation_completed", {}),
    ])
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[1]["sequence"] = 3
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(TraceNormalizationError, match="sequence"):
        normalize_condition_trace(path)


@pytest.mark.parametrize("events", [
    [
        ("tau_bench_simulation_lifecycle_started", {}),
        ("c3_tool_dispatching", {"dispatch_id": "d1"}),
        ("c3_tool_outcome_unknown", {"dispatch_id": "d1"}),
        ("c3_dispatch_verification_completed", {"dispatch_id": "d1", "observation_id": "o1", "verification_status": "inconclusive"}),
        ("c3_recovery_decision_applied", {"dispatch_id": "d1", "observation_id": "o1", "verification_status": "inconclusive", "actions": ["continue"]}),
        ("tau_bench_simulation_lifecycle_completed", {}),
        ("tau_bench_run_and_evaluation_completed", {}),
    ],
    [
        ("tau_bench_simulation_lifecycle_started", {}),
        ("c3_tool_dispatching", {"dispatch_id": "d1"}),
        ("c3_tool_outcome_unknown", {"dispatch_id": "d1"}),
        ("c3_dispatch_verification_completed", {"dispatch_id": "d1", "observation_id": "o1", "verification_status": "verified"}),
        ("c3_recovery_decision_applied", {"dispatch_id": "d1", "observation_id": "o2", "verification_status": "verified", "actions": ["continue"]}),
        ("tau_bench_simulation_lifecycle_completed", {}),
        ("tau_bench_run_and_evaluation_completed", {}),
    ],
])
def test_normalizer_rejects_unsafe_or_unbound_ambiguous_decision(tmp_path, events):
    path = tmp_path / "unsafe.jsonl"
    _write(path, "trace_id", "trace-unsafe", events)
    result = normalize_condition_trace(path)
    assert result["structurally_complete"] is False
    assert any("ambiguous dispatch" in error for error in result["errors"])


def test_normalizes_legacy_c3_postcondition_and_independent_decision_events(tmp_path):
    path = tmp_path / "legacy-c3.jsonl"
    _write(path, "trace_id", "trace-legacy-c3", [
        ("tau_bench_simulation_lifecycle_started", {}),
        ("c3_tool_dispatching", {"dispatch_id": "d1"}),
        ("c3_tool_outcome_unknown", {"dispatch_id": "d1"}),
        ("reconciliation_postcondition_verified", {
            "dispatch_id": "d1", "observation_id": "o1", "status": "verified",
        }),
        ("c3_dispatch_verification_completed", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified",
        }),
        ("c3_independent_verification_decision", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified", "actions": ["continue"],
        }),
        ("c3_recovery_decision_applied", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified", "actions": ["continue"],
        }),
        ("tau_bench_simulation_lifecycle_completed", {}),
        ("tau_bench_run_and_evaluation_completed", {}),
    ])

    result = normalize_condition_trace(path)

    assert result["structurally_complete"] is True
    assert result["errors"] == []
    events = result["normalized_events"]
    assert sum(row["kind"] == "verification_completed" for row in events) == 1
    assert sum(row["kind"] == "recovery_decision" for row in events) == 1
    assert any(row["kind"] == "postcondition_evidence" for row in events)



def test_c3_proposed_and_applied_decision_are_distinct_stages(tmp_path):
    path = tmp_path / "c3-proposed-applied.jsonl"
    _write(path, "trace_id", "trace-c3-stages", [
        ("tau_bench_simulation_lifecycle_started", {}),
        ("c3_tool_dispatching", {"dispatch_id": "d1"}),
        ("c3_tool_outcome_unknown", {"dispatch_id": "d1"}),
        ("c3_dispatch_verification_completed", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified",
        }),
        ("c3_independent_verification_decision", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified", "actions": ["continue"],
        }),
        ("c3_recovery_decision_applied", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified", "actions": ["continue"],
        }),
        ("tau_bench_simulation_lifecycle_completed", {}),
        ("tau_bench_run_and_evaluation_completed", {}),
    ])

    result = normalize_condition_trace(path)

    assert result["structurally_complete"] is True
    assert result["errors"] == []
    events = result["normalized_events"]
    assert sum(row["kind"] == "recovery_decision_proposed" for row in events) == 1
    assert sum(row["kind"] == "recovery_decision" for row in events) == 1


def test_c3_duplicate_applied_decisions_still_fail_closed(tmp_path):
    path = tmp_path / "c3-duplicate-applied.jsonl"
    _write(path, "trace_id", "trace-c3-duplicate-applied", [
        ("tau_bench_simulation_lifecycle_started", {}),
        ("c3_tool_dispatching", {"dispatch_id": "d1"}),
        ("c3_tool_outcome_unknown", {"dispatch_id": "d1"}),
        ("c3_dispatch_verification_completed", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified",
        }),
        ("c3_recovery_decision_applied", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified", "actions": ["continue"],
        }),
        ("c3_recovery_decision_applied", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified", "actions": ["continue"],
        }),
        ("tau_bench_simulation_lifecycle_completed", {}),
        ("tau_bench_run_and_evaluation_completed", {}),
    ])

    result = normalize_condition_trace(path)

    assert result["structurally_complete"] is False
    assert any(
        "expected exactly one recovery decision, found 2" in error
        for error in result["errors"]
    )


def test_c4_single_decision_without_rationale_is_applied(tmp_path):
    path = tmp_path / "c4-single-decision.jsonl"
    _write(path, "run_id", "run-c4-single", [
        ("tau_bench_simulation_lifecycle_started", {}),
        ("benchmark_tool_dispatching", {"dispatch_id": "d1"}),
        ("benchmark_tool_outcome_unknown", {"dispatch_id": "d1"}),
        ("reconciliation_postcondition_verified", {
            "dispatch_id": "d1", "observation_id": "o1", "status": "verified",
        }),
        ("c4_runtime_assurance_decision", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified", "actions": ["continue"],
        }),
        ("tau_bench_simulation_lifecycle_completed", {}),
        ("tau_bench_run_and_evaluation_completed", {}),
    ])

    result = normalize_condition_trace(path)

    assert result["structurally_complete"] is True
    assert result["errors"] == []
    events = result["normalized_events"]
    assert sum(row["kind"] == "recovery_decision_proposed" for row in events) == 0
    assert sum(row["kind"] == "recovery_decision" for row in events) == 1


def test_c4_preliminary_and_rationale_bearing_decisions_are_distinct(tmp_path):
    path = tmp_path / "c4-decision-stages.jsonl"
    _write(path, "run_id", "run-c4-stages", [
        ("tau_bench_simulation_lifecycle_started", {}),
        ("benchmark_tool_dispatching", {"dispatch_id": "d1"}),
        ("benchmark_tool_outcome_unknown", {"dispatch_id": "d1"}),
        ("reconciliation_postcondition_verified", {
            "dispatch_id": "d1", "observation_id": "o1", "status": "verified",
        }),
        ("c4_runtime_assurance_decision", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified", "actions": ["continue"],
        }),
        ("c4_runtime_assurance_decision", {
            "dispatch_id": "d1", "observation_id": "o1",
            "verification_status": "verified", "actions": ["continue"],
            "rationale": "Reconciliation verified the requested postcondition; do not repeat the mutation.",
        }),
        ("tau_bench_simulation_lifecycle_completed", {}),
        ("tau_bench_run_and_evaluation_completed", {}),
    ])

    result = normalize_condition_trace(path)

    assert result["structurally_complete"] is True
    assert result["errors"] == []
    events = result["normalized_events"]
    assert sum(row["kind"] == "recovery_decision_proposed" for row in events) == 1
    assert sum(row["kind"] == "recovery_decision" for row in events) == 1
