"""Immutable observable-state checkpoint persistence with SHA-256 integrity."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

from .models import ExecutionState


def state_digest(state: ExecutionState) -> str:
    payload = json.dumps(state.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def save_state_checkpoint(state: ExecutionState, checkpoint_id: str, directory: str | Path) -> Path:
    allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
    if not checkpoint_id or any(ch not in allowed for ch in checkpoint_id):
        raise ValueError("checkpoint_id may contain only letters, numbers, '_' and '-'.")
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"{checkpoint_id}.json"
    if target.exists():
        raise FileExistsError(target)
    payload = {"checkpoint_id": checkpoint_id, "state": state.model_dump(mode="json"), "sha256": state_digest(state)}
    encoded = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    fd, temp_name = tempfile.mkstemp(prefix=f".{checkpoint_id}.", suffix=".tmp", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temp_name, target)
        os.unlink(temp_name)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return target


def load_state_checkpoint(path: str | Path) -> ExecutionState:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or set(payload) != {"checkpoint_id", "state", "sha256"}:
        raise ValueError("Invalid checkpoint envelope.")
    state = ExecutionState.model_validate(payload["state"])
    if state_digest(state) != payload["sha256"]:
        raise ValueError("Checkpoint integrity verification failed.")
    return state
