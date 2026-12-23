"""Checkpoint persistence and integrity verification."""

import hashlib
import hmac
import json
import os
import tempfile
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


def _fsync_directory(directory_path: Path) -> None:
    """Persist the directory entry after an atomic checkpoint publication."""
    descriptor = os.open(directory_path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save_checkpoint(
    checkpoint: Checkpoint,
    directory: PathLike = "data/checkpoints",
) -> Path:
    """Atomically publish a checkpoint without overwriting an existing one.

    The complete payload is written and fsynced to a temporary file in the
    destination directory. An atomic hard-link publishes it at the final path;
    link creation fails if that path already exists. A crash before publication
    can leave only a temporary file, never a partial final checkpoint.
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

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=directory_path,
            prefix=f".{checkpoint.checkpoint_id}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(serialized)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())

        # Atomic and no-clobber: an existing final path is never replaced.
        os.link(temporary_path, file_path)
        temporary_path.unlink()
        temporary_path = None
        _fsync_directory(directory_path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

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
