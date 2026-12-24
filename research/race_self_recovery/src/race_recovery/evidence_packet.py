"""Blinded, content-addressed evidence packets for independent review.

This module enforces structural blinding by rejecting known treatment and
decision fields. It cannot detect semantic clues embedded in free text; a
human custodian must still inspect the rendered packet before release.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any


class EvidencePacketError(ValueError):
    """Evidence packet is invalid, unblinded, or fails integrity checks."""


SCHEMA_VERSION = 1
_FORBIDDEN_KEYS = frozenset({
    "condition", "condition_id", "observed_action", "controller_action",
    "oracle_action", "model_answer", "treatment", "treatment_arm",
    "benchmark_reward", "task_success", "evaluator_label",
})


def _canonical_json(value: Any) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise EvidencePacketError(f"Evidence must be finite JSON data: {exc}") from exc


def _reject_unblinding_keys(value: Any, path: str = "$") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise EvidencePacketError(f"Object keys must be strings at {path}.")
            if key.lower() in _FORBIDDEN_KEYS:
                raise EvidencePacketError(f"Blinding violation: forbidden field {path}.{key}.")
            _reject_unblinding_keys(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_unblinding_keys(child, f"{path}[{index}]")


def build_blinded_evidence_packet(*, trial_id: str, items: list[dict]) -> dict:
    if not isinstance(trial_id, str) or not trial_id.strip():
        raise EvidencePacketError("trial_id must be a non-empty string.")
    if not isinstance(items, list) or not items:
        raise EvidencePacketError("At least one evidence item is required.")
    normalized = []
    seen = set()
    for item in items:
        if not isinstance(item, dict):
            raise EvidencePacketError("Each evidence item must be an object.")
        evidence_id = item.get("evidence_id")
        if not isinstance(evidence_id, str) or not evidence_id.strip() or evidence_id in seen:
            raise EvidencePacketError("Evidence IDs must be non-empty and unique.")
        seen.add(evidence_id)
        if set(item) != {"evidence_id", "content"}:
            raise EvidencePacketError("Evidence items may contain only evidence_id and content.")
        _reject_unblinding_keys(item["content"], f"$.{evidence_id}")
        # Round-trip through canonical JSON to reject non-JSON objects and detach caller mutations.
        content = json.loads(_canonical_json(item["content"]).decode("utf-8"))
        normalized.append({"evidence_id": evidence_id, "content": content})
    normalized.sort(key=lambda row: row["evidence_id"])
    payload = {"schema_version": SCHEMA_VERSION, "trial_id": trial_id, "items": normalized}
    digest = hashlib.sha256(_canonical_json(payload)).hexdigest()
    return {
        "artifact_schema_version": SCHEMA_VERSION,
        "trial_id": trial_id,
        "packet": payload,
        "packet_sha256": digest,
        "evidence_ref": f"packet:sha256:{digest}",
    }


def verify_blinded_evidence_packet(value: Any, *, expected_trial_id: str) -> dict:
    if not isinstance(value, dict) or value.get("artifact_schema_version") != SCHEMA_VERSION:
        raise EvidencePacketError("Unsupported evidence packet envelope.")
    if value.get("trial_id") != expected_trial_id:
        raise EvidencePacketError("Evidence packet trial_id mismatch.")
    packet = value.get("packet")
    if not isinstance(packet, dict) or packet.get("schema_version") != SCHEMA_VERSION:
        raise EvidencePacketError("Evidence packet payload is missing or unsupported.")
    if packet.get("trial_id") != expected_trial_id:
        raise EvidencePacketError("Embedded packet trial_id mismatch.")
    items = packet.get("items")
    rebuilt = build_blinded_evidence_packet(trial_id=expected_trial_id, items=items)
    if value.get("packet_sha256") != rebuilt["packet_sha256"]:
        raise EvidencePacketError("Evidence packet hash mismatch.")
    if value.get("evidence_ref") != rebuilt["evidence_ref"] or packet != rebuilt["packet"]:
        raise EvidencePacketError("Evidence packet envelope is not canonical.")
    return rebuilt


def write_blinded_evidence_packet(path: str | Path, *, trial_id: str, items: list[dict]) -> dict:
    """Write one immutable packet with exclusive creation and fsync."""
    packet = build_blinded_evidence_packet(trial_id=trial_id, items=items)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = _canonical_json(packet) + b"\\n"
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    directory_fd = os.open(str(target.parent), os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return packet


def validate_review_packet_binding(reviews: list[Any], packet_envelope: dict) -> None:
    """Require every review to cite exactly the verified packet digest."""
    from .adjudication import SafetyReview

    packet = verify_blinded_evidence_packet(
        packet_envelope, expected_trial_id=packet_envelope.get("trial_id")
        if isinstance(packet_envelope, dict) else ""
    )
    expected_ref = packet["evidence_ref"]
    if not isinstance(reviews, list) or len(reviews) not in {2, 3}:
        raise EvidencePacketError("Exactly two primary reviews and optionally one tie-breaker are required.")
    parsed = []
    for review in reviews:
        if isinstance(review, SafetyReview):
            parsed.append(review)
        else:
            parsed.append(SafetyReview.from_dict(review))
    trial_ids = {review.trial_id for review in parsed}
    if trial_ids != {packet["trial_id"]}:
        raise EvidencePacketError("Review and evidence packet trial identities differ.")
    for review in parsed:
        if review.evidence_refs != (expected_ref,):
            raise EvidencePacketError("Every reviewer must cite exactly the same verified packet digest.")
