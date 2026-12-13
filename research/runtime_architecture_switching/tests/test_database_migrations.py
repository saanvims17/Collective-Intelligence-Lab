"""Regression tests for additive SQLite schema migrations."""

import sqlite3
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from persistence.database import (  # noqa: E402
    SCHEMA_SQL,
    database_connection,
    initialize_database,
)


def test_source_event_id_migration_preserves_legacy_event_rows(tmp_path):
    database_path = tmp_path / "legacy-events.sqlite3"

    # Recreate the prior schema shape: both event tables exist, but neither
    # contains the source_event_id column introduced by the newer ledger.
    legacy_schema = SCHEMA_SQL.replace("    source_event_id TEXT,\n", "")
    assert "source_event_id" not in legacy_schema

    with sqlite3.connect(database_path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(legacy_schema)
        connection.execute(
            """
            INSERT INTO experiment_runs (
                run_id, task_id, checkpoint_id, checkpoint_sha256,
                model_id, started_at, finished_at, status, config_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "RUN_LEGACY",
                "TASK_LEGACY",
                "CHECKPOINT_LEGACY",
                "sha256:legacy",
                "legacy-model",
                "2026-01-01T00:00:00Z",
                "2026-01-01T00:00:01Z",
                "completed",
                "{}",
            ),
        )
        connection.execute(
            """
            INSERT INTO execution_events (
                run_id, stage, status, details_json
            ) VALUES (?, ?, ?, ?)
            """,
            ("RUN_LEGACY", "C", "succeeded", '{"legacy":"canonical"}'),
        )
        connection.execute(
            """
            INSERT INTO pending_execution_events (
                run_id, stage, status, details_json
            ) VALUES (?, ?, ?, ?)
            """,
            ("RUN_LEGACY", "D1", "failed", '{"legacy":"pending"}'),
        )

    initialize_database(database_path)

    with database_connection(database_path) as connection:
        canonical = connection.execute(
            """
            SELECT run_id, stage, status, details_json, source_event_id
            FROM execution_events
            """
        ).fetchall()
        pending = connection.execute(
            """
            SELECT run_id, stage, status, details_json, source_event_id
            FROM pending_execution_events
            """
        ).fetchall()

        assert len(canonical) == 1
        assert tuple(canonical[0]) == (
            "RUN_LEGACY",
            "C",
            "succeeded",
            '{"legacy":"canonical"}',
            None,
        )
        assert len(pending) == 1
        assert tuple(pending[0]) == (
            "RUN_LEGACY",
            "D1",
            "failed",
            '{"legacy":"pending"}',
            None,
        )

        indexes = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        assert "idx_execution_events_source" in indexes
        assert "idx_pending_execution_events_source" in indexes

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO execution_events (
                    run_id, source_event_id, stage, status
                ) VALUES (?, ?, ?, ?)
                """,
                ("RUN_LEGACY", "stable-event-1", "C", "succeeded"),
            )
            connection.execute(
                """
                INSERT INTO execution_events (
                    run_id, source_event_id, stage, status
                ) VALUES (?, ?, ?, ?)
                """,
                ("RUN_LEGACY", "stable-event-1", "C", "succeeded"),
            )

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO pending_execution_events (
                    run_id, source_event_id, stage, status
                ) VALUES (?, ?, ?, ?)
                """,
                ("RUN_LEGACY", "stable-pending-1", "D1", "succeeded"),
            )
            connection.execute(
                """
                INSERT INTO pending_execution_events (
                    run_id, source_event_id, stage, status
                ) VALUES (?, ?, ?, ?)
                """,
                ("RUN_LEGACY", "stable-pending-1", "D1", "succeeded"),
            )
