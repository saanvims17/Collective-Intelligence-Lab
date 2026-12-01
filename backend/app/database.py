
import aiosqlite
import json

from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.schemas import ExperimentRequest, AgentResult


DB_PATH = Path(settings.DATABASE_PATH)


async def initialize_database():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute("PRAGMA foreign_keys = ON")

        await db.execute("""
            CREATE TABLE IF NOT EXISTS experiments (
                id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                mode TEXT NOT NULL,
                config_json TEXT NOT NULL,
                task_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS agent_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experiment_id TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                model TEXT NOT NULL,
                assigned_evidence TEXT NOT NULL,
                response_json TEXT,
                is_correct INTEGER,
                status TEXT NOT NULL,
                latency REAL,
                input_tokens INTEGER,
                output_tokens INTEGER,
                estimated_cost REAL,
                error TEXT,

                FOREIGN KEY(experiment_id)
                REFERENCES experiments(id)
                ON DELETE CASCADE
            )
        """)

        await db.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_agent_runs_experiment
            ON agent_runs(experiment_id)
        """)

        await db.commit()


async def save_experiment(
    experiment_id: str,
    experiment: ExperimentRequest
):

    config = experiment.model_dump(
        exclude={"task"}
    )

    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute("""
            INSERT INTO experiments (
                id,
                task_id,
                mode,
                config_json,
                task_json,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            experiment_id,
            experiment.task.task_id,
            experiment.mode,
            json.dumps(config),
            experiment.task.model_dump_json(),
            datetime.now(timezone.utc).isoformat()
        ))

        await db.commit()


async def save_agent_result(
    experiment_id: str,
    result: AgentResult
):

    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute(
            "PRAGMA foreign_keys = ON"
        )

        await db.execute("""
            INSERT INTO agent_runs (
                experiment_id,
                agent_id,
                model,
                assigned_evidence,
                response_json,
                is_correct,
                status,
                latency,
                input_tokens,
                output_tokens,
                estimated_cost,
                error
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            experiment_id,
            result.agent_id,
            result.model,
            json.dumps(result.assigned_evidence_ids),
            result.response.model_dump_json()
                if result.response else None,
            int(result.is_correct)
                if result.is_correct is not None else None,
            result.status,
            result.latency_seconds,
            result.input_tokens,
            result.output_tokens,
            result.estimated_cost_usd,
            result.error
        ))

        await db.commit()


async def get_experiment(experiment_id: str):

    async with aiosqlite.connect(DB_PATH) as db:

        db.row_factory = aiosqlite.Row

        cursor = await db.execute("""
            SELECT *
            FROM experiments
            WHERE id = ?
        """, (experiment_id,))

        experiment = await cursor.fetchone()

        if experiment is None:
            return None

        cursor = await db.execute("""
            SELECT *
            FROM agent_runs
            WHERE experiment_id = ?
            ORDER BY id
        """, (experiment_id,))

        agent_runs = await cursor.fetchall()

        return {
            "experiment": dict(experiment),
            "agent_runs": [
                dict(row) for row in agent_runs
            ]
        }
