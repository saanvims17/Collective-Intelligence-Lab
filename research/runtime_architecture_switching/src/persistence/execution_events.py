"""Append-only persistence for per-request execution events.

Events observed before a run row exists are staged separately and promoted
when the parent experiment run is committed.
"""

from __future__ import annotations

import json
import math
from typing import Any

from .database import canonical_json, database_connection, initialize_database


_EVENT_COLUMNS = (
    "source_event_id, run_id, stage, step_number, status, transport_status, "
    "validation_status, input_tokens, output_tokens, latency_ms, state_json, "
    "error_type, error_message, details_json"
)


class ExecutionEventLedger:
    """Persist ordered execution events, including events from pre-run failures."""

    def __init__(self, database_path: str):
        self.database_path = str(database_path)
        initialize_database(self.database_path)

    @staticmethod
    def _validate_event(event: dict[str, Any]) -> tuple[Any, ...]:
        stage = event.get("stage")
        status = event.get("status")
        if not isinstance(stage, str) or not stage.strip():
            raise ValueError("Each event requires a non-empty stage.")
        if status not in {"succeeded", "failed"}:
            raise ValueError("Event status must be succeeded or failed.")
        for field in ("input_tokens", "output_tokens"):
            value = event.get(field)
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(f"{field} must be a non-negative integer or null.")
        step_number = event.get("step_number")
        if step_number is not None and (
            type(step_number) is not int or step_number < 0
        ):
            raise ValueError("step_number must be a non-negative integer or null.")
        latency_ms = event.get("latency_ms")
        if latency_ms is not None and (
            type(latency_ms) not in (int, float)
            or not math.isfinite(latency_ms)
            or latency_ms < 0
        ):
            raise ValueError("latency_ms must be a finite non-negative number or null.")
        source_event_id = event.get("event_id")
        if source_event_id is not None and (
            not isinstance(source_event_id, str) or not source_event_id.strip()
        ):
            raise ValueError("event_id must be a non-empty string or null.")
        return (
            source_event_id,
            stage,
            event.get("step_number"),
            status,
            event.get("transport_status"),
            event.get("validation_status"),
            event.get("input_tokens"),
            event.get("output_tokens"),
            event.get("latency_ms"),
            canonical_json(event["state"]) if event.get("state") is not None else None,
            event.get("error_type"),
            event.get("error_message"),
            canonical_json(event.get("details", {})),
        )

    def append(
        self,
        run_id: str,
        events: list[dict[str, Any]],
        *,
        allow_pre_run: bool = False,
    ) -> None:
        """Append to a known run; stage only when explicitly requested."""
        if not run_id or not run_id.strip():
            raise ValueError("run_id must be a non-empty string.")
        if not events:
            return
        with database_connection(self.database_path) as connection:
            exists = connection.execute(
                "SELECT 1 FROM experiment_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if exists is None and not allow_pre_run:
                raise ValueError(f"Unknown experiment run: {run_id}")
            table = "execution_events" if exists else "pending_execution_events"
            for event in events:
                values = self._validate_event(event)
                connection.execute(
                    f"""
                    INSERT OR IGNORE INTO {table} ({_EVENT_COLUMNS})
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (values[0], run_id, *values[1:]),
                )

    def promote_pending(self, connection, run_id: str) -> int:
        """Move staged events to the FK-protected table in the caller's transaction."""
        exists = connection.execute(
            "SELECT 1 FROM experiment_runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        if exists is None:
            raise ValueError(f"Unknown experiment run: {run_id}")
        pending = connection.execute(
            f"""
            SELECT {_EVENT_COLUMNS} FROM pending_execution_events
            WHERE run_id = ? ORDER BY event_id
            """,
            (run_id,),
        ).fetchall()
        for row in pending:
            connection.execute(
                f"""
                INSERT OR IGNORE INTO execution_events ({_EVENT_COLUMNS})
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                tuple(row),
            )
        connection.execute(
            "DELETE FROM pending_execution_events WHERE run_id = ?", (run_id,)
        )
        return len(pending)

    def get(self, run_id: str) -> list[dict[str, Any]]:
        with database_connection(self.database_path) as connection:
            pending = connection.execute(
                """
                SELECT * FROM pending_execution_events
                WHERE run_id = ? ORDER BY event_id
                """,
                (run_id,),
            ).fetchall()
            committed = connection.execute(
                """
                SELECT * FROM execution_events
                WHERE run_id = ? ORDER BY event_id
                """,
                (run_id,),
            ).fetchall()

        events = []
        for row in (*pending, *committed):
            item = dict(row)
            item["state"] = (
                json.loads(item.pop("state_json"))
                if item.get("state_json") else None
            )
            item["details"] = json.loads(item.pop("details_json"))
            events.append(item)
        return events
