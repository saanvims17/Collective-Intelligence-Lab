"""SQLite schema and connection helpers for reproducible experiment records."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS experiment_runs (
    run_id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    checkpoint_id TEXT NOT NULL,
    checkpoint_sha256 TEXT NOT NULL,
    initial_input_tokens INTEGER NOT NULL DEFAULT 0 CHECK (initial_input_tokens >= 0),
    initial_output_tokens INTEGER NOT NULL DEFAULT 0 CHECK (initial_output_tokens >= 0),
    model_id TEXT NOT NULL,
    model_version TEXT,
    prompt_version TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('completed', 'failed')),
    config_json TEXT NOT NULL,
    error_json TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS condition_results (
    run_id TEXT NOT NULL,
    condition_name TEXT NOT NULL CHECK (condition_name IN ('A', 'B', 'C', 'D')),
    status TEXT NOT NULL,
    provisional_answer TEXT,
    state_json TEXT NOT NULL,
    input_tokens INTEGER NOT NULL CHECK (input_tokens >= 0),
    output_tokens INTEGER NOT NULL CHECK (output_tokens >= 0),
    steps INTEGER NOT NULL CHECK (steps >= 0),
    PRIMARY KEY (run_id, condition_name),
    FOREIGN KEY (run_id) REFERENCES experiment_runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_results (
    run_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    status TEXT NOT NULL,
    provisional_answer TEXT,
    state_json TEXT NOT NULL,
    input_tokens INTEGER NOT NULL CHECK (input_tokens >= 0),
    output_tokens INTEGER NOT NULL CHECK (output_tokens >= 0),
    steps INTEGER NOT NULL CHECK (steps >= 0),
    PRIMARY KEY (run_id, agent_id),
    FOREIGN KEY (run_id) REFERENCES experiment_runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS execution_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_event_id TEXT,
    run_id TEXT NOT NULL,
    stage TEXT NOT NULL,
    step_number INTEGER,
    status TEXT NOT NULL CHECK (status IN ('succeeded', 'failed')),
    transport_status TEXT,
    validation_status TEXT,
    input_tokens INTEGER CHECK (input_tokens IS NULL OR input_tokens >= 0),
    output_tokens INTEGER CHECK (output_tokens IS NULL OR output_tokens >= 0),
    latency_ms REAL CHECK (latency_ms IS NULL OR latency_ms >= 0),
    state_json TEXT,
    error_type TEXT,
    error_message TEXT,
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    FOREIGN KEY (run_id) REFERENCES experiment_runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS pending_execution_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_event_id TEXT,
    run_id TEXT NOT NULL,
    stage TEXT NOT NULL,
    step_number INTEGER,
    status TEXT NOT NULL CHECK (status IN ('succeeded', 'failed')),
    transport_status TEXT,
    validation_status TEXT,
    input_tokens INTEGER CHECK (input_tokens IS NULL OR input_tokens >= 0),
    output_tokens INTEGER CHECK (output_tokens IS NULL OR output_tokens >= 0),
    latency_ms REAL CHECK (latency_ms IS NULL OR latency_ms >= 0),
    state_json TEXT,
    error_type TEXT,
    error_message TEXT,
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_pending_execution_events_run
    ON pending_execution_events(run_id, event_id);

CREATE INDEX IF NOT EXISTS idx_experiment_runs_task
    ON experiment_runs(task_id);
CREATE INDEX IF NOT EXISTS idx_experiment_runs_checkpoint
    ON experiment_runs(checkpoint_id);
CREATE INDEX IF NOT EXISTS idx_execution_events_run
    ON execution_events(run_id, event_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_events_source
    ON execution_events(run_id, source_event_id)
    WHERE source_event_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_pending_execution_events_source
    ON pending_execution_events(run_id, source_event_id)
    WHERE source_event_id IS NOT NULL;
"""


def connect_database(database_path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection with foreign-key enforcement enabled."""
    path = Path(database_path)
    if str(database_path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(database_path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def database_connection(database_path: str | Path) -> Iterator[sqlite3.Connection]:
    """Yield a transaction-scoped connection and always close it afterward."""
    connection = connect_database(database_path)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database(database_path: str | Path) -> None:
    """Create ledger tables and migrate older run tables without data loss."""
    with database_connection(database_path) as connection:
        connection.executescript(SCHEMA_SQL)
        existing_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(experiment_runs)")
        }
        migrations = {
            "initial_input_tokens": (
                "INTEGER NOT NULL DEFAULT 0 CHECK (initial_input_tokens >= 0)"
            ),
            "initial_output_tokens": (
                "INTEGER NOT NULL DEFAULT 0 CHECK (initial_output_tokens >= 0)"
            ),
            "model_id": "TEXT NOT NULL DEFAULT 'unknown'",
            "model_version": "TEXT",
            "prompt_version": "TEXT",
        }
        for column, definition in migrations.items():
            if column not in existing_columns:
                connection.execute(
                    f"ALTER TABLE experiment_runs ADD COLUMN {column} {definition}"
                )

        # Add stable observer IDs without rewriting existing event history.
        for table in ("execution_events", "pending_execution_events"):
            event_columns = {
                row["name"]
                for row in connection.execute(f"PRAGMA table_info({table})")
            }
            if "source_event_id" not in event_columns:
                connection.execute(
                    f"ALTER TABLE {table} ADD COLUMN source_event_id TEXT"
                )
        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_events_source
            ON execution_events(run_id, source_event_id)
            WHERE source_event_id IS NOT NULL
            """
        )
        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_pending_execution_events_source
            ON pending_execution_events(run_id, source_event_id)
            WHERE source_event_id IS NOT NULL
            """
        )


def canonical_json(value: object) -> str:
    """Serialize JSON-compatible values deterministically."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
