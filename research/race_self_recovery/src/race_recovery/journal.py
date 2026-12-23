"""Append-only, fsync-backed write-ahead journal for execution boundaries."""
from __future__ import annotations

import json
import os
from pathlib import Path
import threading
from datetime import datetime, timezone
from typing import Any


class ExecutionJournal:
    def __init__(self, path: str | Path, *, run_id: str, task_id: str, replicate: int):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive create prevents accidental overwrite or journal reuse.
        self._handle = self.path.open("x", encoding="utf-8")
        self._lock = threading.Lock()
        self.run_id = run_id
        self.task_id = task_id
        self.replicate = replicate
        self._sequence = 0
        self.append("run_started", {"replicate": replicate})

    def append(self, event_type: str, payload: dict[str, Any]) -> dict:
        with self._lock:
            self._sequence += 1
            record = {
                "sequence": self._sequence,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "run_id": self.run_id,
                "task_id": self.task_id,
                "event_type": event_type,
                "payload": payload,
            }
            encoded = json.dumps(record, ensure_ascii=False, sort_keys=True)
            self._handle.write(encoded + "\n")
            self._handle.flush()
            os.fsync(self._handle.fileno())
            return record

    def close(self) -> None:
        with self._lock:
            if not self._handle.closed:
                self._handle.close()

    def __enter__(self) -> "ExecutionJournal":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
