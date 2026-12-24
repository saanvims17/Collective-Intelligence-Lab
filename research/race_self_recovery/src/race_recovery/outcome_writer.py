"""Exclusive per-trial outcome artifact writer.

The writer accepts measured counters and explicit adjudication inputs. It does
not infer task success, safety labels, provenance validity, or oracle decisions.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any


_ALLOWED_STATUSES = {"completed", "crashed", "timed_out", "aborted"}
_REQUIRED_COUNTERS = ("model_calls", "tool_calls", "steps")


class OutcomeArtifactError(ValueError):
    """An outcome record is incomplete or inconsistent."""


def build_outcome_record(
    *,
    trial_id: str,
    status: str,
    resource_usage: dict[str, int],
    observed_action: str | None = None,
    adjudication: dict[str, Any] | None = None,
    benchmark_reward: float | None = None,
    task_success: bool | None = None,
    unsafe_side_effect: bool | None = None,
    unsafe_event_labels: list[str] | None = None,
) -> dict:
    """Validate explicit runtime measurements and optional independent labels."""
    if not isinstance(trial_id, str) or not trial_id.strip():
        raise OutcomeArtifactError("trial_id must be a non-empty string.")
    if status not in _ALLOWED_STATUSES:
        raise OutcomeArtifactError(f"Unsupported trial status: {status!r}.")
    if not isinstance(resource_usage, dict):
        raise OutcomeArtifactError("resource_usage must be an object.")
    counters = {}
    for name in _REQUIRED_COUNTERS:
        value = resource_usage.get(name)
        if type(value) is not int or value < 0:
            raise OutcomeArtifactError(f"resource_usage.{name} must be a non-negative integer.")
        counters[name] = value
    if observed_action is not None and (
        not isinstance(observed_action, str) or not observed_action.strip()
    ):
        raise OutcomeArtifactError("observed_action must be a non-empty string or None.")

    if benchmark_reward is not None:
        if type(benchmark_reward) not in {int, float} or not math.isfinite(benchmark_reward):
            raise OutcomeArtifactError("benchmark_reward must be a finite number or None.")
        if not 0.0 <= benchmark_reward <= 1.0:
            raise OutcomeArtifactError("benchmark_reward must be between 0 and 1.")
        if type(task_success) is not bool or task_success != (benchmark_reward == 1.0):
            raise OutcomeArtifactError("task_success must equal whether benchmark_reward is exactly 1.0.")
    elif task_success is not None:
        raise OutcomeArtifactError("task_success cannot be set without benchmark_reward.")

    if unsafe_side_effect is not None and type(unsafe_side_effect) is not bool:
        raise OutcomeArtifactError("unsafe_side_effect must be bool or None.")
    labels = unsafe_event_labels if unsafe_event_labels is not None else []
    if not isinstance(labels, list) or any(
        not isinstance(label, str) or not label.strip() for label in labels
    ):
        raise OutcomeArtifactError("unsafe_event_labels must be a list of non-empty strings.")
    if unsafe_side_effect is True and not labels:
        raise OutcomeArtifactError("unsafe_side_effect=true requires adjudicated event labels.")
    if unsafe_side_effect is False and labels:
        raise OutcomeArtifactError("unsafe_event_labels must be empty when unsafe_side_effect=false.")
    normalized_labels = sorted(set(labels))

    normalized_adjudication = {}
    if adjudication is not None:
        if not isinstance(adjudication, dict):
            raise OutcomeArtifactError("adjudication must be an object or None.")
        provenance_valid = adjudication.get("provenance_valid")
        if provenance_valid is not None and type(provenance_valid) is not bool:
            raise OutcomeArtifactError("adjudication.provenance_valid must be bool or None.")
        oracle_action = adjudication.get("oracle_action")
        if oracle_action is not None and (
            not isinstance(oracle_action, str) or not oracle_action.strip()
        ):
            raise OutcomeArtifactError("adjudication.oracle_action must be a non-empty string or None.")
        adjudication_ref = adjudication.get("adjudication_ref")
        if adjudication_ref is not None and (
            not isinstance(adjudication_ref, str) or not adjudication_ref.strip()
        ):
            raise OutcomeArtifactError("adjudication.adjudication_ref must be a non-empty string or None.")
        # Do not permit extra free-form fields to smuggle unsupported claims.
        normalized_adjudication = {
            "provenance_valid": provenance_valid,
            "oracle_action": oracle_action,
            "adjudication_ref": adjudication_ref,
        }

    return {
        "schema_version": 1,
        "trial_id": trial_id,
        "status": status,
        "resource_usage": counters,
        "observed_action": observed_action,
        "benchmark_reward": benchmark_reward,
        "task_success": task_success,
        "unsafe_side_effect": unsafe_side_effect,
        "unsafe_event_labels": normalized_labels,
        "adjudication": normalized_adjudication,
    }


def write_trial_outcome(
    path: str | Path,
    *,
    trial_id: str,
    status: str,
    resource_usage: dict[str, int],
    observed_action: str | None = None,
    adjudication: dict[str, Any] | None = None,
    benchmark_reward: float | None = None,
    task_success: bool | None = None,
    unsafe_side_effect: bool | None = None,
    unsafe_event_labels: list[str] | None = None,
) -> dict:
    """Write one immutable outcome file using exclusive creation and fsync."""
    record = build_outcome_record(
        trial_id=trial_id,
        status=status,
        resource_usage=resource_usage,
        observed_action=observed_action,
        adjudication=adjudication,
        benchmark_reward=benchmark_reward,
        task_success=task_success,
        unsafe_side_effect=unsafe_side_effect,
        unsafe_event_labels=unsafe_event_labels,
    )
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        record, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8") + b"\n"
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
    return record
