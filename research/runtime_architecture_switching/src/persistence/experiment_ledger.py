"""Transactional SQLite persistence for experiment results and early failures."""

import json
import sqlite3
from pathlib import Path
from typing import Any

from agent.experiment_runner import ExperimentResult
from checkpoint.manager import calculate_checkpoint_hash
from checkpoint.schema import Checkpoint, InitialExecutionFailureRecord

from .database import canonical_json, database_connection, initialize_database


class ExperimentLedger:
    """Persist run metadata, four condition outcomes, and execution failures."""

    def __init__(self, database_path: str | Path = "data/experiments.sqlite3"):
        self.database_path = str(database_path)
        initialize_database(self.database_path)

    def save_result(
        self,
        *,
        run_id: str,
        checkpoint: Checkpoint,
        result: ExperimentResult,
        config: dict[str, Any],
        started_at: str,
        finished_at: str,
        status: str = "completed",
        error: dict[str, Any] | None = None,
    ) -> None:
        """Atomically save one completed or failed run and all its outcomes.

        Run IDs are immutable and unique. Reusing one raises IntegrityError
        instead of silently overwriting a previous experiment record.
        """
        if status not in {"completed", "failed"}:
            raise ValueError("status must be 'completed' or 'failed'.")
        if result.checkpoint_id != checkpoint.checkpoint_id:
            raise ValueError("Result and checkpoint IDs do not match.")
        if not run_id or not run_id.strip():
            raise ValueError("run_id must be a non-empty string.")
        if tuple(agent.agent_id for agent in result.condition_d_agents) != (
            "D1", "D2", "D3"
        ):
            raise ValueError("A condition-D result must contain agents D1, D2, and D3.")

        config_json = canonical_json(config)
        error_json = canonical_json(error) if error is not None else None
        checkpoint_hash = calculate_checkpoint_hash(checkpoint)

        conditions = {
            "A": result.condition_a,
            "B": result.condition_b,
            "C": result.condition_c,
            "D": result.condition_d,
        }

        with database_connection(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO experiment_runs (
                    run_id, task_id, checkpoint_id, checkpoint_sha256,
                    initial_input_tokens, initial_output_tokens, model_id,
                    model_version, prompt_version, started_at, finished_at,
                    status, config_json, error_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    checkpoint.task_id,
                    checkpoint.checkpoint_id,
                    checkpoint_hash,
                    checkpoint.metadata.input_tokens,
                    checkpoint.metadata.output_tokens,
                    checkpoint.metadata.model_id,
                    checkpoint.metadata.model_version,
                    checkpoint.metadata.prompt_version,
                    started_at,
                    finished_at,
                    status,
                    config_json,
                    error_json,
                ),
            )

            for condition_name, branch in conditions.items():
                state_json = canonical_json(branch.state.model_dump(mode="json"))
                connection.execute(
                    """
                    INSERT INTO condition_results (
                        run_id, condition_name, status, provisional_answer,
                        state_json, input_tokens, output_tokens, steps
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        condition_name,
                        branch.state.status.value,
                        branch.state.provisional_answer,
                        state_json,
                        branch.input_tokens,
                        branch.output_tokens,
                        branch.steps,
                    ),
                )

            for agent in result.condition_d_agents:
                state_json = canonical_json(agent.state.model_dump(mode="json"))
                connection.execute(
                    """
                    INSERT INTO agent_results (
                        run_id, agent_id, status, provisional_answer,
                        state_json, input_tokens, output_tokens, steps
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        agent.agent_id,
                        agent.state.status.value,
                        agent.state.provisional_answer,
                        state_json,
                        agent.input_tokens,
                        agent.output_tokens,
                        agent.steps,
                    ),
                )

    def save_failure(
        self,
        *,
        run_id: str,
        checkpoint: Checkpoint,
        config: dict[str, Any],
        started_at: str,
        finished_at: str,
        error: dict[str, Any],
    ) -> None:
        """Persist a failed run after a checkpoint has already been created."""
        if not run_id or not run_id.strip():
            raise ValueError("run_id must be a non-empty string.")
        with database_connection(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO experiment_runs (
                    run_id, task_id, checkpoint_id, checkpoint_sha256,
                    initial_input_tokens, initial_output_tokens, model_id,
                    model_version, prompt_version, started_at, finished_at,
                    status, config_json, error_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'failed', ?, ?)
                """,
                (
                    run_id,
                    checkpoint.task_id,
                    checkpoint.checkpoint_id,
                    calculate_checkpoint_hash(checkpoint),
                    checkpoint.metadata.input_tokens,
                    checkpoint.metadata.output_tokens,
                    checkpoint.metadata.model_id,
                    checkpoint.metadata.model_version,
                    checkpoint.metadata.prompt_version,
                    started_at,
                    finished_at,
                    canonical_json(config),
                    canonical_json(error),
                ),
            )

    def save_initial_execution_failure(
        self,
        record: InitialExecutionFailureRecord,
    ) -> None:
        """Persist a C1 failure that occurred before any checkpoint existed.

        This record is deliberately stored outside experiment_runs because an
        initial execution failure has no checkpoint ID or checkpoint hash.
        """
        if not isinstance(record, InitialExecutionFailureRecord):
            raise TypeError(
                "record must be an InitialExecutionFailureRecord instance."
            )

        attempts_json = canonical_json(
            [attempt.model_dump(mode="json") for attempt in record.request_attempts]
        )
        budget_audit_json = (
            canonical_json(record.budget_audit)
            if record.budget_audit is not None
            else None
        )
        with database_connection(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO initial_execution_failures (
                    run_id, task_id, model_id, model_version, prompt_version,
                    started_at, failed_at, failure_stage, request_attempts_json,
                    budget_audit_json, exception_type, exception_message, exception_traceback
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.run_id,
                    record.task_id,
                    record.model_id,
                    record.model_version,
                    record.prompt_version,
                    record.started_at,
                    record.failed_at,
                    record.failure_stage,
                    attempts_json,
                    budget_audit_json,
                    record.exception_type,
                    record.exception_message,
                    record.exception_traceback,
                ),
            )

    def get_initial_execution_failure(
        self,
        run_id: str,
    ) -> dict[str, Any] | None:
        """Return one checkpoint-independent C1 failure with decoded attempts."""
        with database_connection(self.database_path) as connection:
            row = connection.execute(
                "SELECT * FROM initial_execution_failures WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        if row is None:
            return None

        data = dict(row)
        data["request_attempts"] = json.loads(data.pop("request_attempts_json"))
        budget_audit_json = data.pop("budget_audit_json", None)
        data["budget_audit"] = (
            json.loads(budget_audit_json) if budget_audit_json else None
        )
        return data

    def count_initial_execution_failures(self) -> int:
        """Return the number of C1 failures persisted before checkpoint creation."""
        with database_connection(self.database_path) as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM initial_execution_failures"
            ).fetchone()
        return int(row["count"])

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        """Return one checkpoint-backed run with decoded conditions and agents."""
        with database_connection(self.database_path) as connection:
            run = connection.execute(
                "SELECT * FROM experiment_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if run is None:
                return None

            conditions = connection.execute(
                """
                SELECT * FROM condition_results
                WHERE run_id = ? ORDER BY condition_name
                """,
                (run_id,),
            ).fetchall()
            agents = connection.execute(
                """
                SELECT * FROM agent_results
                WHERE run_id = ? ORDER BY agent_id
                """,
                (run_id,),
            ).fetchall()

        run_data = dict(run)
        run_data["config"] = json.loads(run_data.pop("config_json"))
        error_json = run_data.pop("error_json")
        run_data["error"] = json.loads(error_json) if error_json else None
        run_data["conditions"] = [
            self._decode_result_row(row) for row in conditions
        ]
        run_data["agents"] = [self._decode_result_row(row) for row in agents]
        run_data["total_input_tokens"] = run_data["initial_input_tokens"] + sum(
            item["input_tokens"] for item in run_data["conditions"]
        )
        run_data["total_output_tokens"] = run_data["initial_output_tokens"] + sum(
            item["output_tokens"] for item in run_data["conditions"]
        )
        run_data["usage_complete"] = (
            run_data["status"] == "completed"
            and len(run_data["conditions"]) == 4
            and len(run_data["agents"]) == 3
        )
        return run_data

    @staticmethod
    def _decode_result_row(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["state"] = json.loads(data.pop("state_json"))
        return data

    def count_runs(self) -> int:
        """Return the number of persisted checkpoint-backed experiment runs."""
        with database_connection(self.database_path) as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM experiment_runs"
            ).fetchone()
        return int(row["count"])
