"""Filesystem artifact planning and exclusive dry-run manifest persistence.

This module writes only planning metadata. It never executes a trial, starts a
model client, contacts Ollama, or creates trace/journal/outcome files.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any


_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+$")


def _canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _validate_matrix(matrix: dict) -> list[dict]:
    if not isinstance(matrix, dict):
        raise ValueError("matrix must be a dictionary.")
    if matrix.get("status") != "DRY_RUN_ONLY":
        raise ValueError("Only DRY_RUN_ONLY manifests may be persisted by this module.")
    if matrix.get("inference_authorized") is not False:
        raise ValueError("Manifest must explicitly prohibit inference.")
    assignments = matrix.get("assignments")
    if not isinstance(assignments, list) or not assignments:
        raise ValueError("Manifest must contain a non-empty assignments list.")
    seen: set[str] = set()
    for row in assignments:
        if not isinstance(row, dict):
            raise ValueError("Every assignment must be an object.")
        trial_id = row.get("trial_id")
        pair_id = row.get("pair_id")
        if not isinstance(trial_id, str) or not _SAFE_ID.fullmatch(trial_id):
            raise ValueError("Every assignment needs a safe trial_id.")
        if not isinstance(pair_id, str) or not _SAFE_ID.fullmatch(pair_id):
            raise ValueError("Every assignment needs a safe pair_id.")
        if trial_id in seen:
            raise ValueError(f"Duplicate trial_id: {trial_id}")
        seen.add(trial_id)
    if matrix.get("assignment_count") != len(assignments):
        raise ValueError("assignment_count does not match assignments.")
    return assignments


def plan_artifact_paths(matrix: dict, root: str | Path) -> dict:
    """Return deterministic future artifact locations without creating them."""
    assignments = _validate_matrix(matrix)
    manifest_bytes = _canonical_json(matrix)
    run_id = "run-" + hashlib.sha256(manifest_bytes).hexdigest()[:16]
    run_dir = Path(root).expanduser().resolve() / run_id
    trials = {}
    for row in assignments:
        trial_dir = run_dir / "trials" / row["trial_id"]
        trials[row["trial_id"]] = {
            "directory": str(trial_dir),
            "trace": str(trial_dir / "trace.jsonl"),
            "journal": str(trial_dir / "journal.jsonl"),
            "outcome": str(trial_dir / "outcome.json"),
        }
    return {
        "run_id": run_id,
        "run_directory": str(run_dir),
        "manifest": str(run_dir / "manifest.json"),
        "trials": trials,
    }


def _fsync_directory(directory: Path) -> None:
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_dry_run_manifest(matrix: dict, root: str | Path) -> dict:
    """Persist a manifest using exclusive creation; never overwrite an artifact.

    The run directory is content-addressed. Repeating the same plan therefore
    raises FileExistsError rather than silently replacing the original record.
    """
    _validate_matrix(matrix)
    paths = plan_artifact_paths(matrix, root)
    run_dir = Path(paths["run_directory"])
    run_dir.mkdir(parents=True, exist_ok=False)
    _fsync_directory(run_dir.parent)

    envelope = {
        "artifact_schema_version": 1,
        "run_id": paths["run_id"],
        "manifest_sha256": hashlib.sha256(_canonical_json(matrix)).hexdigest(),
        "status": "DRY_RUN_ONLY",
        "inference_authorized": False,
        "manifest": matrix,
        "artifact_paths": paths["trials"],
    }
    target = Path(paths["manifest"])
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(_canonical_json(envelope) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        _fsync_directory(run_dir)
    except Exception:
        # Preserve any partial artifact for inspection; never auto-delete or retry.
        raise
    return paths
