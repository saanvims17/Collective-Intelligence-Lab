"""Checkpoint persistence and integrity verification."""

import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Union

from .schema import Checkpoint


PathLike = Union[str, Path]


def _canonical_checkpoint_json(checkpoint: Checkpoint) -> str:
    """Serialize checkpoint data deterministically for hashing."""
    return json.dumps(
        checkpoint.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def calculate_checkpoint_hash(checkpoint: Checkpoint) -> str:
    """Return the SHA-256 digest of a checkpoint's canonical representation."""
    canonical = _canonical_checkpoint_json(checkpoint).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def save_checkpoint(
    checkpoint: Checkpoint,
    directory: PathLike = "data/checkpoints",
) -> Path:
    """Persist a checkpoint without overwriting an existing checkpoint.

    The file is created with exclusive-create semantics. If the checkpoint ID
    already exists, FileExistsError is raised rather than replacing it.
    """
    directory_path = Path(directory)
    directory_path.mkdir(parents=True, exist_ok=True)
    file_path = directory_path / f"{checkpoint.checkpoint_id}.json"

    payload = {
        "checkpoint": checkpoint.model_dump(mode="json"),
        "sha256": calculate_checkpoint_hash(checkpoint),
    }
    serialized = json.dumps(
        payload,
        indent=2,
        sort_keys=True,
        ensure_ascii=False,
    ) + "\n"

    # O_EXCL prevents an existing checkpoint from being overwritten.
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    file_descriptor = os.open(file_path, flags, 0o600)
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as file:
            file.write(serialized)
            file.flush()
            os.fsync(file.fileno())
    except Exception:
        # Remove a partial file if writing fails; never leave it looking valid.
        try:
            file_path.unlink(missing_ok=True)
        finally:
            raise

    return file_path


def load_checkpoint(file_path: PathLike) -> Checkpoint:
    """Load a checkpoint, validate its schema, and verify its SHA-256 digest."""
    with Path(file_path).open("r", encoding="utf-8") as file:
        payload = json.load(file)

    if not isinstance(payload, dict) or set(payload) != {"checkpoint", "sha256"}:
        raise ValueError("Invalid checkpoint file envelope.")

    checkpoint = Checkpoint.model_validate(payload["checkpoint"])
    stored_hash = payload["sha256"]
    # Verify the exact serialized schema that was stored. This preserves
    # compatibility with checkpoints created before optional metadata fields
    # were added to the current Pydantic model.
    canonical_payload = json.dumps(
        payload["checkpoint"],
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    calculated_hash = hashlib.sha256(canonical_payload).hexdigest()

    if not isinstance(stored_hash, str) or not hmac.compare_digest(
        calculated_hash, stored_hash
    ):
        raise ValueError("Checkpoint integrity verification failed.")

    return checkpoint


def verify_checkpoint(file_path: PathLike) -> bool:
    """Return True only when loading, schema validation, and hash checks pass."""
    try:
        load_checkpoint(file_path)
        return True
    except (OSError, ValueError, TypeError, KeyError):
        return False
