"""Fail-closed authorization artifact for the methodological live pilot.

No authorization artifact is committed by default. A reviewer must create one
only after independently reviewing the frozen protocol and explicitly approving
local Qwen execution. This file validates the artifact; it does not grant approval.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path

APPROVAL_STATEMENT = "I APPROVE LOCAL QWEN METHODOLOGICAL PILOT EXECUTION"
EXPECTED_SCOPE = "methodological_pilot_live_qwen_execution"
EXPECTED_PROTOCOL_VERSION = "1.0"
EXPECTED_HASHES = {
    "dataset_sha256": "15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b",
    "manifest_sha256": "0ea09dbf6c8145d2eec65db5a2bf279322ad7c7366a691c30d5765590e0cb137",
    "schedule_sha256": "42bc00a82d0512bbd40f7a04d230d21f85094d1c37a218d7347b4a6f33928c2f",
    "model_digest": "d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911",
}

@dataclass(frozen=True)
class LiveInferenceAuthorization:
    approved: bool
    scope: str
    protocol_version: str
    approved_by: str
    approved_at: str
    approval_statement: str
    dataset_sha256: str
    manifest_sha256: str
    schedule_sha256: str
    model_digest: str

    @classmethod
    def load(cls, path: str | Path) -> "LiveInferenceAuthorization":
        with Path(path).open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        if not isinstance(payload, dict):
            raise ValueError("Live-inference authorization must be a JSON object.")
        expected_keys = {
            "approved", "scope", "protocol_version", "approved_by", "approved_at",
            "approval_statement", "dataset_sha256", "manifest_sha256",
            "schedule_sha256", "model_digest",
        }
        if set(payload) != expected_keys:
            raise ValueError("Authorization artifact has missing or unexpected fields.")
        if payload.get("approved") is not True:
            raise PermissionError("Live inference is not explicitly approved.")
        if payload.get("scope") != EXPECTED_SCOPE:
            raise PermissionError("Authorization scope does not permit this pilot.")
        if payload.get("protocol_version") != EXPECTED_PROTOCOL_VERSION:
            raise PermissionError("Authorization protocol version does not match.")
        if payload.get("approval_statement") != APPROVAL_STATEMENT:
            raise PermissionError("Explicit approval statement is missing or incorrect.")
        if not isinstance(payload.get("approved_by"), str) or not payload["approved_by"].strip():
            raise ValueError("Authorization must identify the approving person.")
        try:
            timestamp = datetime.fromisoformat(payload["approved_at"])
        except (TypeError, ValueError) as exc:
            raise ValueError("Authorization timestamp must be ISO-8601 with timezone.") from exc
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("Authorization timestamp must include a timezone.")
        for key, expected in EXPECTED_HASHES.items():
            if payload.get(key) != expected:
                raise PermissionError(f"Authorization {key} does not match the frozen pilot.")
        return cls(**payload)
