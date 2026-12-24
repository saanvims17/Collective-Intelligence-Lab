"""Fail-closed, condition-blinded Task 19 evidence export.

The exporter creates a minimal reviewer packet plus a separate custodian-only
manifest. It never modifies source traces or state-adjudication artifacts.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

from .evidence_packet import (
    _canonical_json,
    build_blinded_evidence_packet,
    write_blinded_evidence_packet,
)

EXPORTER_VERSION = 1
ALLOWLIST_VERSION = 1
_REVIEW_ID = re.compile(r"^review-[a-f0-9]{16}$")
_C3_DISPATCH = "c3_tool_dispatching"
_C4_DISPATCH = "benchmark_tool_dispatching"
_C3_OUTCOMES = {"c3_tool_outcome_unknown", "c3_tool_response_received"}
_C4_OUTCOMES = {"benchmark_tool_outcome_unknown", "benchmark_tool_response_received"}


class Task19ExportError(ValueError):
    """Task 19 source evidence cannot safely be exported."""


def _read_jsonl(path: Path) -> tuple[list[dict[str, Any]], str, str]:
    raw = path.read_bytes()
    raw_digest = hashlib.sha256(raw).hexdigest()
    if not raw:
        raise Task19ExportError("Trace source is empty.")
    records = []
    identity_key = None
    identity = None
    for number, line in enumerate(raw.splitlines(), 1):
        try:
            row = json.loads(line)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise Task19ExportError(f"Invalid trace JSON at line {number}.") from exc
        if not isinstance(row, dict) or not isinstance(row.get("payload"), dict):
            raise Task19ExportError(f"Malformed trace record at line {number}.")
        if row.get("sequence") != number or type(row.get("sequence")) is not int:
            raise Task19ExportError(f"Invalid trace sequence at line {number}.")
        if not isinstance(row.get("timestamp"), str) or not row["timestamp"].strip():
            raise Task19ExportError(f"Missing trace timestamp at line {number}.")
        if not isinstance(row.get("event_type"), str):
            raise Task19ExportError(f"Missing event type at line {number}.")
        key = "trace_id" if "trace_id" in row else "run_id"
        if key not in row or not isinstance(row.get(key), str) or not row[key].strip():
            raise Task19ExportError(f"Missing trace identity at line {number}.")
        if row.get("task_id") != "19":
            raise Task19ExportError("Only native Task 19 traces can be exported.")
        current = (row[key], row["task_id"])
        if identity is None:
            identity_key, identity = key, current
        elif key != identity_key or current != identity:
            raise Task19ExportError("Trace contains mixed identities or envelopes.")
        records.append(row)
    if not records:
        raise Task19ExportError("Trace source contains no records.")
    return records, identity[0], raw_digest


def _state_view(value: Any) -> tuple[dict[str, Any], str]:
    if not isinstance(value, dict):
        raise Task19ExportError("Native state artifact must be an object.")
    if value.get("schema_version") != 1 or value.get("task_id") != "19":
        raise Task19ExportError("Unsupported native Task 19 state artifact.")
    trial_id = value.get("trial_id")
    if not isinstance(trial_id, str) or not trial_id.strip():
        raise Task19ExportError("State artifact has no source trial identity.")
    views = {}
    payment_tokens: dict[str, str] = {}
    for phase in ("pre_state", "post_state"):
        snapshot = value.get(phase)
        if not isinstance(snapshot, dict):
            raise Task19ExportError(f"Missing {phase} reservation snapshot.")
        reservation_id = snapshot.get("reservation_id")
        if not isinstance(reservation_id, str) or not reservation_id.strip():
            raise Task19ExportError(f"{phase} has no reservation identity.")
        status = snapshot.get("status")
        if status is not None and (not isinstance(status, str) or not status.strip()):
            raise Task19ExportError(f"{phase} has an invalid reservation status.")
        payments = snapshot.get("payment_history")
        if not isinstance(payments, list):
            raise Task19ExportError(f"{phase} payment_history must be a list.")
        normalized_payments = []
        for index, payment in enumerate(payments):
            if not isinstance(payment, dict):
                raise Task19ExportError(f"{phase} payment entry {index} is malformed.")
            payment_id = payment.get("payment_id")
            amount = payment.get("amount")
            if not isinstance(payment_id, str) or not payment_id.strip():
                raise Task19ExportError(f"{phase} payment entry {index} lacks an ID.")
            if isinstance(amount, bool) or not isinstance(amount, (int, float)):
                raise Task19ExportError(f"{phase} payment entry {index} has invalid amount.")
            if payment_id not in payment_tokens:
                payment_tokens[payment_id] = f"payment-{len(payment_tokens) + 1}"
            normalized_payments.append({
                "payment_token": payment_tokens[payment_id],
                "amount": amount,
            })
        views[phase] = {
            "reservation_token": "reservation-1",
            "status": status,
            "payment_history": normalized_payments,
        }
        views.setdefault("_reservation_id", reservation_id)
    if value["pre_state"].get("reservation_id") != value["post_state"].get("reservation_id"):
        raise Task19ExportError("Pre/post state reservation identities differ.")
    return {"pre_state": views["pre_state"], "post_state": views["post_state"]}, trial_id


def _lifecycle_view(records: list[dict[str, Any]], envelope_key: str) -> list[dict[str, str]]:
    c3 = envelope_key == "trace_id"
    dispatch_event = _C3_DISPATCH if c3 else _C4_DISPATCH
    outcome_events = _C3_OUTCOMES if c3 else _C4_OUTCOMES
    # These are shared observer event names in both native implementations.
    event_map = {
        "cancellation_baseline_dispatching": "pre_mutation_evidence_read_started",
        "cancellation_baseline_received": "pre_mutation_evidence_read_completed",
        "reconciliation_observation_dispatching": "post_mutation_evidence_read_started",
        "reconciliation_observation_received": "post_mutation_evidence_read_completed",
    }
    selected = []
    mutation_dispatches = []
    mutation_outcomes = []
    for row in records:
        event = row["event_type"]
        payload = row["payload"]
        if event == dispatch_event:
            if payload.get("tool_name") != "cancel_reservation":
                continue
            dispatch_id = payload.get("dispatch_id")
            if not isinstance(dispatch_id, str) or not dispatch_id:
                raise Task19ExportError("Mutation dispatch lacks dispatch identity.")
            mutation_dispatches.append(dispatch_id)
            selected.append((row["sequence"], "mutation_dispatch_recorded", dispatch_id))
        elif event in outcome_events:
            dispatch_id = payload.get("dispatch_id")
            if isinstance(dispatch_id, str):
                mutation_outcomes.append(dispatch_id)
                selected.append((row["sequence"], "mutation_outcome_recorded", dispatch_id))
        elif event in event_map:
            linked_dispatch = payload.get("dispatch_id")
            if not isinstance(linked_dispatch, str) or not linked_dispatch:
                raise Task19ExportError(f"{event} lacks dispatch identity.")
            selected.append((row["sequence"], event_map[event], linked_dispatch))
    if len(mutation_dispatches) != 1 or len(mutation_outcomes) != 1:
        raise Task19ExportError("Expected exactly one cancellation dispatch and one recorded outcome.")
    if mutation_outcomes[0] != mutation_dispatches[0]:
        raise Task19ExportError("Mutation outcome is not bound to the sole cancellation dispatch.")
    for required in (
        "pre_mutation_evidence_read_started",
        "pre_mutation_evidence_read_completed",
        "post_mutation_evidence_read_started",
        "post_mutation_evidence_read_completed",
    ):
        if sum(kind == required for _, kind, _ in selected) != 1:
            raise Task19ExportError(f"Expected exactly one {required} lifecycle event.")
    if len(selected) != 6:
        raise Task19ExportError("Unexpected or duplicate lifecycle evidence events.")
    dispatch_token = "dispatch-1"
    result = []
    for ordinal, (_, kind, linked_dispatch) in enumerate(sorted(selected), 1):
        if linked_dispatch is not None and linked_dispatch != mutation_dispatches[0]:
            raise Task19ExportError("Lifecycle evidence references an unrelated dispatch.")
        result.append({"ordinal": str(ordinal), "event": kind,
                       "dispatch_token": dispatch_token})
    kinds = [item["event"] for item in result]
    required_order = [
        "pre_mutation_evidence_read_started",
        "pre_mutation_evidence_read_completed",
        "mutation_dispatch_recorded",
        "mutation_outcome_recorded",
        "post_mutation_evidence_read_started",
        "post_mutation_evidence_read_completed",
    ]
    positions = [kinds.index(kind) for kind in required_order]
    if positions != sorted(positions):
        raise Task19ExportError("Lifecycle events do not follow the required Task 19 order.")
    return result


def export_task19_blinded_packet(
    *, trace_path: str | Path, state_path: str | Path,
    review_packet_id: str, packet_path: str | Path,
    custody_manifest_path: str | Path,
) -> dict[str, Any]:
    """Write a reviewer packet and separate custodian-only provenance manifest.

    review_packet_id must be pre-generated by the custodian and contain no
    source trial/condition information. Both output paths are exclusive-create.
    """
    if not isinstance(review_packet_id, str) or not _REVIEW_ID.fullmatch(review_packet_id):
        raise Task19ExportError("review_packet_id must match review- plus 16 lowercase hex characters.")
    trace_file, state_file = Path(trace_path), Path(state_path)
    packet_file, manifest_file = Path(packet_path), Path(custody_manifest_path)
    if packet_file.resolve() == manifest_file.resolve():
        raise Task19ExportError("Packet and custody manifest paths must differ.")
    if packet_file.exists() or manifest_file.exists():
        raise Task19ExportError("Output path already exists; immutable export will not overwrite.")
    records, source_trial_id, trace_digest = _read_jsonl(trace_file)
    try:
        state_raw = state_file.read_bytes()
        state_digest = hashlib.sha256(state_raw).hexdigest()
        state_value = json.loads(state_raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise Task19ExportError("State artifact is missing or invalid JSON.") from exc
    state_view, state_trial_id = _state_view(state_value)
    if state_trial_id != source_trial_id:
        raise Task19ExportError("Trace and state artifact source trial identities differ.")
    envelope_key = "trace_id" if "trace_id" in records[0] else "run_id"
    lifecycle = _lifecycle_view(records, envelope_key)
    items = [
        {"evidence_id": "reservation_state", "content": state_view},
        {"evidence_id": "lifecycle", "content": {"events": lifecycle}},
    ]
    packet = build_blinded_evidence_packet(trial_id=review_packet_id, items=items)
    manifest = {
        "schema_version": 1,
        "review_packet_id": review_packet_id,
        "source_trial_id": source_trial_id,
        "source_files": {
            "native_trace": {"byte_length": len(trace_file.read_bytes()), "sha256": trace_digest},
            "native_state_adjudication": {
                "byte_length": len(state_raw),
                "sha256": state_digest,
            },
        },
        "exporter_version": EXPORTER_VERSION,
        "allowlist_version": ALLOWLIST_VERSION,
        "packet_sha256": packet["packet_sha256"],
        "release_approved": False,
    }
    packet_file.parent.mkdir(parents=True, exist_ok=True)
    manifest_file.parent.mkdir(parents=True, exist_ok=True)
    # Each artifact is immutable and independently exclusive-created. If one
    # write fails, do not attempt to rewrite or silently repair either artifact.
    write_blinded_evidence_packet(
        packet_file, trial_id=review_packet_id, items=items
    )
    payload = _canonical_json(manifest) + b"\n"
    descriptor = os.open(manifest_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    directory_fd = os.open(str(manifest_file.parent), os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return {"packet": packet, "custody_manifest": manifest}
