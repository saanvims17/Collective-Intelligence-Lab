"""Append-only persistence for per-request execution events.

Events are stored separately from final condition rows so completed work remains
available when a later branch fails.
"""

from __future__ import annotations

from typing import Any

from .database import canonical_json, database_connection, initialize_database


class ExecutionEventLedger:
    """Persist ordered, observable execution events for an existing run."""

    def __init__(self, database_path: str):
        self.database_path = str(database_path)
        initialize_database(self.database_path)

    def append(self, run_id: str, events: list[dict[str, Any]]) -> None:
        if not run_id or not run_id.strip():
            raise ValueError("run_id must be a non-empty string.")
        if not events:
            return
        with database_connection(self.database_path) as connection:
            exists = connection.execute(
                "SELECT 1 FROM experiment_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if exists is None:
                raise ValueError(f"Unknown experiment run: {run_id}")
            for event in events:
                stage = event.get("stage")
                status = event.get("status")
                if not isinstance(stage, str) or not stage.strip():
                    raise ValueError("Each event requires a non-empty stage.")
                if status not in {"succeeded", "failed"}:
                    raise ValueError("Event status must be succeeded or failed.")
                for field in ("input_tokens", "output_tokens"):
                    value = event.get(field)
                    if value is not None and (
                        type(value) is not int or value < 0
                    ):
                        raise ValueError(f"{field} must be a non-negative integer or null.")
                connection.execute(
                    """
                    INSERT INTO execution_events (
                        run_id, stage, step_number, status, transport_status,
                        validation_status, input_tokens, output_tokens,
                        latency_ms, state_json, error_type, error_message,
                        details_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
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
                    ),
                )

    def get(self, run_id: str) -> list[dict[str, Any]]:
        with database_connection(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT * FROM execution_events
                WHERE run_id = ?
                ORDER BY event_id
                """,
                (run_id,),
            ).fetchall()
        events = []
        for row in rows:
            item = dict(row)
            item["state"] = (
                __import__("json").loads(item.pop("state_json"))
                if item.get("state_json") else None
            )
            item["details"] = __import__("json").loads(item.pop("details_json"))
            events.append(item)
        return events
