"""Independent append-only JSONL trace for the C3 baseline.

This sink intentionally has no dependency on ExecutionJournal, RACE event
schemas, recovery policy, or write-ahead/crash-recovery guarantees. It records
C3 decisions and observer lifecycle events for analysis, but is not a durable
write-ahead log.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import threading
from typing import Any


class BaselineTrace:
    """Exclusive-create, append-only trace sink for the independent C3 arm."""

    def __init__(self, path: str | Path, *, trace_id: str, task_id: str):
        if not isinstance(trace_id, str) or not trace_id.strip():
            raise ValueError("trace_id must be a non-empty string.")
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be a non-empty string.")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._handle = self.path.open("x", encoding="utf-8")
        self._lock = threading.Lock()
        self.trace_id = trace_id
        self.task_id = task_id
        self._sequence = 0

    def append(self, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Append one C3 event; flush to Python's file buffer, without fsync."""
        if not isinstance(event_type, str) or not event_type.strip():
            raise ValueError("event_type must be a non-empty string.")
        if not isinstance(payload, dict):
            raise TypeError("payload must be a dictionary.")
        # Validate serialization before advancing the sequence or writing bytes.
        encoded_payload = json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        with self._lock:
            if self._handle.closed:
                raise ValueError("Cannot append to a closed baseline trace.")
            self._sequence += 1
            record = {
                "sequence": self._sequence,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "trace_id": self.trace_id,
                "task_id": self.task_id,
                "event_type": event_type,
                "payload": json.loads(encoded_payload),
            }
            self._handle.write(
                json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
            )
            self._handle.flush()
            return record

    def close(self) -> None:
        with self._lock:
            if not self._handle.closed:
                self._handle.close()

    def __enter__(self) -> "BaselineTrace":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
