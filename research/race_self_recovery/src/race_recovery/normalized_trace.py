"""Condition-neutral, read-only normalization of C3 and C4 lifecycle traces.

Raw artifacts are never rewritten. This module validates the two native
record envelopes and maps their condition-specific event names into a small
common vocabulary for blinded adjudication.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class TraceNormalizationError(ValueError):
    """A raw trace is malformed or mixes incompatible identities."""


_C3_EVENTS = {
    "c3_tool_dispatching": "mutation_or_tool_dispatch",
    "c3_tool_response_received": "tool_outcome_received",
    "c3_tool_outcome_unknown": "tool_outcome_unknown",
    "c3_dispatch_verification_completed": "verification_completed",
    "c3_recovery_decision_applied": "recovery_decision",
    "c3_independent_verification_decision": "recovery_decision_proposed",
    "c3_native_execution_stopped": "execution_stopped",
    "c3_cancellation_dispatch_blocked": "dispatch_blocked",
    "c3_tool_budget_exhausted": "budget_exhausted",
}
_C4_EVENTS = {
    "benchmark_tool_dispatching": "mutation_or_tool_dispatch",
    "benchmark_tool_response_received": "tool_outcome_received",
    "benchmark_tool_outcome_unknown": "tool_outcome_unknown",
    "reconciliation_postcondition_verified": "verification_completed",
    "c4_runtime_assurance_decision": "recovery_decision",
    "cancellation_dispatch_blocked_without_baseline": "dispatch_blocked",
    "benchmark_tool_budget_exhausted": "budget_exhausted",
    "cancel_reconciliation_unavailable": "verification_unavailable",
}
_SHARED_EVENTS = {
    "tau_bench_simulation_lifecycle_started": "task_started",
    "tau_bench_simulation_lifecycle_completed": "simulation_completed",
    "tau_bench_run_and_evaluation_completed": "task_terminal_success_or_scored",
    "tau_bench_run_and_evaluation_failed": "task_terminal_failure",
    "cancellation_baseline_dispatching": "evidence_read_dispatch",
    "cancellation_baseline_received": "evidence_read_received",
    "cancellation_baseline_unavailable": "evidence_read_unavailable",
    "cancellation_baseline_rejected": "evidence_read_rejected",
    "reconciliation_observation_dispatching": "evidence_read_dispatch",
    "reconciliation_observation_received": "evidence_read_received",
    "reconciliation_observation_outcome_unknown": "evidence_read_unknown",
    "reconciliation_observation_blocked": "evidence_read_blocked",
    "reconciliation_postcondition_verified": "verification_completed",
    "reconciliation_fingerprint_unavailable": "verification_unavailable",
    "reconciliation_read_only_violation": "verification_integrity_violation",
    "recovery_plan_selected_with_reconciliation": "recovery_decision_proposed",
    "c4_runtime_assurance_decision": "recovery_decision",
}


def _load_records(path: str | Path) -> tuple[list[dict[str, Any]], str, str, str]:
    records: list[dict[str, Any]] = []
    expected_sequence = 1
    envelope_key: str | None = None
    identity: tuple[str, str] | None = None
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise TraceNormalizationError(f"Invalid JSON at line {line_number}.") from exc
            if not isinstance(record, dict):
                raise TraceNormalizationError(f"Record at line {line_number} is not an object.")
            if type(record.get("sequence")) is not int or record["sequence"] != expected_sequence:
                raise TraceNormalizationError(f"Invalid sequence at line {line_number}.")
            if not isinstance(record.get("timestamp"), str) or not record["timestamp"].strip():
                raise TraceNormalizationError(f"Missing timestamp at line {line_number}.")
            if not isinstance(record.get("event_type"), str) or not record["event_type"].strip():
                raise TraceNormalizationError(f"Missing event_type at line {line_number}.")
            if not isinstance(record.get("payload"), dict):
                raise TraceNormalizationError(f"Invalid payload at line {line_number}.")
            keys = ("trace_id", "task_id") if "trace_id" in record else ("run_id", "task_id")
            if keys[0] not in record or not all(
                isinstance(record.get(key), str) and record[key].strip() for key in keys
            ):
                raise TraceNormalizationError(f"Missing condition identity at line {line_number}.")
            current_envelope = keys[0]
            current_identity = (record[keys[0]], record["task_id"])
            if envelope_key is None:
                envelope_key = current_envelope
                identity = current_identity
            elif current_envelope != envelope_key or current_identity != identity:
                raise TraceNormalizationError(f"Mixed envelope or identity at line {line_number}.")
            records.append(record)
            expected_sequence += 1
    if not records or envelope_key is None or identity is None:
        raise TraceNormalizationError("Trace is empty.")
    condition = "C3" if envelope_key == "trace_id" else "C4"
    return records, condition, identity[0], identity[1]


def normalize_condition_trace(path: str | Path) -> dict[str, Any]:
    """Return normalized lifecycle records and conservative completeness flags.

    A normalized trace is structurally complete only if it contains a task
    start, a simulation completion/failure boundary, and a terminal evaluation
    boundary. Dispatches must each have one outcome. This is trace
    reconstructability plumbing, not an adjudication of state correctness.
    """
    records, condition, trace_identity, task_id = _load_records(path)
    mapping = _C3_EVENTS if condition == "C3" else _C4_EVENTS
    normalized: list[dict[str, Any]] = []
    dispatches: dict[str, dict[str, Any]] = {}
    errors: list[str] = []

    # Current C4 emitters write a proposed decision followed by an applied
    # decision for the same dispatch/observation. Older and fixture traces may
    # contain only the single applied event (without rationale). Determine
    # stages from the complete trace so a lone event remains an applied
    # decision, while paired events retain their proposed/applied distinction.
    c4_decision_counts: dict[tuple[str | None, str | None], int] = {}
    if condition == "C4":
        for record in records:
            if record["event_type"] == "c4_runtime_assurance_decision":
                payload = record["payload"]
                key = (payload.get("dispatch_id"), payload.get("observation_id"))
                c4_decision_counts[key] = c4_decision_counts.get(key, 0) + 1

    for record in records:
        event = record["event_type"]
        payload = record["payload"]
        # C3 emits both a postcondition evidence record and a separate
        # controller-verification record for the same observation. Only the
        # latter is the C3 verification decision input; treating both as
        # verification_completed would double-count one observation. C4 uses
        # reconciliation_postcondition_verified as its verification record.
        if condition == "C3" and event == "reconciliation_postcondition_verified":
            kind = "postcondition_evidence"
        elif condition == "C4" and event == "c4_runtime_assurance_decision":
            # When the emitter writes a pair, the rationale-bearing record is
            # the applied decision and the preliminary record is proposed.
            # A lone legacy/native event is itself the applied decision even
            # when it has no rationale field.
            decision_key = (payload.get("dispatch_id"), payload.get("observation_id"))
            has_rationale = isinstance(payload.get("rationale"), str) and bool(payload["rationale"].strip())
            if c4_decision_counts.get(decision_key, 0) == 1 or has_rationale:
                kind = "recovery_decision"
            else:
                kind = "recovery_decision_proposed"
        else:
            kind = mapping.get(event, _SHARED_EVENTS.get(event, "other"))
        dispatch_id = payload.get("dispatch_id")
        if kind == "mutation_or_tool_dispatch":
            if not isinstance(dispatch_id, str) or not dispatch_id.strip():
                errors.append(f"{event}: missing dispatch_id")
            elif dispatch_id in dispatches:
                errors.append(f"{event}: duplicate dispatch_id {dispatch_id}")
            else:
                dispatches[dispatch_id] = {"outcome": None, "event": event}
        elif kind in {"tool_outcome_received", "tool_outcome_unknown"}:
            if not isinstance(dispatch_id, str) or dispatch_id not in dispatches:
                errors.append(f"{event}: outcome without matching dispatch")
            elif dispatches[dispatch_id]["outcome"] is not None:
                errors.append(f"{event}: duplicate terminal outcome for {dispatch_id}")
            else:
                dispatches[dispatch_id]["outcome"] = kind
        if kind in {"verification_completed", "verification_unavailable"}:
            if isinstance(dispatch_id, str) and dispatch_id in dispatches:
                dispatches[dispatch_id].setdefault("verifications", []).append({
                    "observation_id": payload.get("observation_id"),
                    "status": payload.get("verification_status", payload.get("status")),
                    "kind": kind,
                })
        if kind == "recovery_decision" and isinstance(dispatch_id, str) and dispatch_id in dispatches:
            dispatches[dispatch_id].setdefault("decisions", []).append({
                "observation_id": payload.get("observation_id"),
                "status": payload.get("verification_status", payload.get("reconciliation_status")),
                "actions": payload.get("actions"),
            })
        normalized.append({
            "sequence": record["sequence"],
            "timestamp": record["timestamp"],
            "kind": kind,
            "source_event": event,
            "dispatch_id": dispatch_id if isinstance(dispatch_id, str) else None,
            "payload": payload,
        })

    task_started = any(item["kind"] == "task_started" for item in normalized)
    simulation_boundary = any(
        item["kind"] in {"simulation_completed", "task_terminal_failure"}
        for item in normalized
    )
    task_terminal = any(
        item["kind"] in {"task_terminal_success_or_scored", "task_terminal_failure"}
        for item in normalized
    )
    unresolved = [
        dispatch_id for dispatch_id, item in dispatches.items()
        if item["outcome"] is None
    ]
    for dispatch_id, item in dispatches.items():
        if item["outcome"] == "tool_outcome_unknown":
            verifications = item.get("verifications", [])
            decisions = item.get("decisions", [])
            if len(verifications) != 1:
                errors.append(f"ambiguous dispatch {dispatch_id}: expected exactly one verification, found {len(verifications)}")
            if len(decisions) != 1:
                errors.append(f"ambiguous dispatch {dispatch_id}: expected exactly one recovery decision, found {len(decisions)}")
            if len(verifications) == 1 and len(decisions) == 1:
                verification, decision = verifications[0], decisions[0]
                if not verification.get("observation_id") or verification.get("observation_id") != decision.get("observation_id"):
                    errors.append(f"ambiguous dispatch {dispatch_id}: verification/decision observation_id mismatch")
                status = verification.get("status")
                if status not in {"verified", "not_verified", "inconclusive"}:
                    errors.append(f"ambiguous dispatch {dispatch_id}: invalid or missing verification status")
                expected = "continue" if status == "verified" else "stop"
                if decision.get("actions") != [expected]:
                    errors.append(f"ambiguous dispatch {dispatch_id}: {status} requires actions [{expected}]")
    if not task_started:
        errors.append("missing task_started event")
    if not simulation_boundary:
        errors.append("missing simulation completion/failure boundary")
    if not task_terminal:
        errors.append("missing terminal evaluation event")
    return {
        "schema_version": 1,
        "condition": condition,
        "trace_identity": trace_identity,
        "task_id": task_id,
        "record_count": len(records),
        "normalized_events": normalized,
        "dispatch_count": len(dispatches),
        "unresolved_dispatch_ids": unresolved,
        "task_started": task_started,
        "simulation_boundary": simulation_boundary,
        "task_terminal": task_terminal,
        "structurally_complete": not errors and not unresolved,
        "errors": errors,
        "persistence_semantics": (
            "append_flush_no_fsync" if condition == "C3" else "append_flush_fsync"
        ),
    }
