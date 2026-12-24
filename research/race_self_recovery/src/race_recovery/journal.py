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
        # Persist the new directory entry as well as later journal contents.
        directory_fd = os.open(str(self.path.parent), os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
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



class JournalCorruptionError(RuntimeError):
    pass


def analyze_journal(path: str | Path) -> dict:
    """Read a journal without modifying it and identify unresolved dispatches."""
    records = []
    expected_sequence = 1
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise JournalCorruptionError(
                    f"Invalid JSON at line {line_number}; preserve the original journal."
                ) from exc
            if not isinstance(record, dict) or not isinstance(record.get("event_type"), str):
                raise JournalCorruptionError(f"Invalid journal record at line {line_number}.")
            sequence = record.get("sequence")
            if type(sequence) is not int or sequence != expected_sequence:
                raise JournalCorruptionError(
                    f"Unexpected sequence at line {line_number}; preserve the original journal."
                )
            if not isinstance(record.get("run_id"), str) or not record["run_id"].strip():
                raise JournalCorruptionError(f"Missing run_id at line {line_number}.")
            if not isinstance(record.get("task_id"), str) or not record["task_id"].strip():
                raise JournalCorruptionError(f"Missing task_id at line {line_number}.")
            if records and (
                record["run_id"] != records[0]["run_id"]
                or record["task_id"] != records[0]["task_id"]
            ):
                raise JournalCorruptionError(
                    f"Run/task identity changed at line {line_number}; preserve the original journal."
                )
            if not isinstance(record.get("payload", {}), dict):
                raise JournalCorruptionError(f"Journal payload must be an object at line {line_number}.")
            expected_sequence += 1
            records.append(record)

    calls: dict[str, dict] = {}
    terminal_task_events = {"task_execution_completed", "execution_failed", "failed_execution_recorded"}
    task_terminal = any(record["event_type"] in terminal_task_events for record in records)
    for record in records:
        event_type = record["event_type"]
        payload = record.get("payload", {})
        if not isinstance(payload, dict):
            raise JournalCorruptionError("Journal payload must be an object.")
        call_id = payload.get("call_id")
        if event_type == "request_dispatching":
            if not isinstance(call_id, str) or call_id in calls:
                raise JournalCorruptionError("Missing or duplicate call_id in dispatch record.")
            calls[call_id] = {"dispatch": record, "terminal": None}
        elif event_type in {"request_response_received", "request_outcome_unknown"}:
            if call_id not in calls or calls[call_id]["terminal"] is not None:
                raise JournalCorruptionError("Terminal request record has no unique prior dispatch.")
            calls[call_id]["terminal"] = record

    unresolved = [
        {"call_id": call_id, "call_label": item["dispatch"]["payload"].get("call_label")}
        for call_id, item in calls.items() if item["terminal"] is None
    ]
    return {
        "record_count": len(records),
        "dispatch_count": len(calls),
        "responses_received": sum(
            1 for item in calls.values()
            if item["terminal"] and item["terminal"]["event_type"] == "request_response_received"
        ),
        "outcomes_unknown": sum(
            1 for item in calls.values()
            if item["terminal"] and item["terminal"]["event_type"] == "request_outcome_unknown"
        ),
        "unresolved_dispatches": unresolved,
        "task_terminal": task_terminal,
        "task_interrupted": bool(records) and not task_terminal,
        "crash_interrupted": bool(unresolved) or (bool(records) and not task_terminal),
        "last_sequence": records[-1].get("sequence") if records else 0,
    }
