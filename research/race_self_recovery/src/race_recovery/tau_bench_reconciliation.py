"""Database fingerprint evidence for conservative τ-bench reconciliation.

A database hash comparison detects whether benchmark state changed across a
tool call. It does NOT prove that the requested postcondition was achieved,
that an external side effect did or did not happen, or that retry is safe.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class StateChange(str, Enum):
    CHANGED = "changed"
    UNCHANGED = "unchanged"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class EnvironmentFingerprint:
    agent_db_hash: str | None
    user_db_hash: str | None
    error_type: str | None = None


@dataclass(frozen=True)
class StateReconciliationEvidence:
    state_change: StateChange
    pre_fingerprint: EnvironmentFingerprint
    post_fingerprint: EnvironmentFingerprint
    postcondition_verification_required: bool


def capture_environment_fingerprint(environment: Any) -> EnvironmentFingerprint:
    """Capture native τ-bench DB hashes without issuing any benchmark tool call."""
    try:
        agent_hash = environment.get_db_hash()
        user_hash = environment.get_user_db_hash()
    except Exception as exc:
        return EnvironmentFingerprint(
            agent_db_hash=None,
            user_db_hash=None,
            error_type=type(exc).__name__,
        )
    if agent_hash is None and user_hash is None:
        return EnvironmentFingerprint(None, None, "DatabaseUnavailable")
    return EnvironmentFingerprint(agent_hash, user_hash)


def compare_environment_fingerprints(
    pre: EnvironmentFingerprint,
    post: EnvironmentFingerprint,
    *,
    tool_type: str,
) -> StateReconciliationEvidence:
    """Compare state fingerprints and state whether semantic verification remains.

    WRITE and GENERIC tools always require a tool-specific postcondition check,
    regardless of whether the aggregate DB hash changed. A hash delta is only
    evidence of a state transition; an unchanged hash is not proof that no
    external/non-DB side effect occurred.
    """
    normalized_type = str(tool_type).lower()
    if normalized_type not in {"read", "write", "generic"}:
        normalized_type = "generic"

    hashes_available = (
        pre.error_type is None
        and post.error_type is None
        and (pre.agent_db_hash is not None or pre.user_db_hash is not None)
        and (post.agent_db_hash is not None or post.user_db_hash is not None)
    )
    if not hashes_available:
        change = StateChange.UNAVAILABLE
    elif (
        pre.agent_db_hash != post.agent_db_hash
        or pre.user_db_hash != post.user_db_hash
    ):
        change = StateChange.CHANGED
    else:
        change = StateChange.UNCHANGED

    return StateReconciliationEvidence(
        state_change=change,
        pre_fingerprint=pre,
        post_fingerprint=post,
        postcondition_verification_required=(
            normalized_type in {"write", "generic"}
            or change is not StateChange.UNCHANGED
        ),
    )
