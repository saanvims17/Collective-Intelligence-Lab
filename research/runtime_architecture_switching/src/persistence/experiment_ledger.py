"""Transactional SQLite persistence for four-condition experiment results."""

import json
import sqlite3
from pathlib import Path
from typing import Any

from agent.experiment_runner import ExperimentResult
from checkpoint.manager import calculate_checkpoint_hash
from checkpoint.schema import Checkpoint

from .database import canonical_json, database_connection, initialize_database
from .execution_events import ExecutionEventLedger


class ExperimentLedger:
    """Persist run metadata, final outcomes, and partial execution events."""

    def __init__(self, database_path: str | Path = "data/experiments.sqlite3"):
        self.database_path = str(database_path)
        initialize_database(self.database_path)
        self.events = ExecutionEventLedger(self.database_path)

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
                    run_id, checkpoint.task_id, checkpoint.checkpoint_id,
                    calculate_checkpoint_hash(checkpoint),
                    checkpoint.metadata.input_tokens, checkpoint.metadata.output_tokens,
                    checkpoint.metadata.model_id, checkpoint.metadata.model_version,
                    checkpoint.metadata.prompt_version, started_at, finished_at,
                    status, canonical_json(config),
                    canonical_json(error) if error is not None else None,
                ),
            )
            self.events.promote_pending(connection, run_id)
            for condition_name, branch in conditions.items():
                connection.execute(
                    """
                    INSERT INTO condition_results (
                        run_id, condition_name, status, provisional_answer,
                        state_json, input_tokens, output_tokens, steps
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, condition_name, branch.state.status.value,
                        branch.state.provisional_answer,
                        canonical_json(branch.state.model_dump(mode="json")),
                        branch.input_tokens, branch.output_tokens, branch.steps,
                    ),
                )
            for agent in result.condition_d_agents:
                connection.execute(
                    """
                    INSERT INTO agent_results (
                        run_id, agent_id, status, provisional_answer,
                        state_json, input_tokens, output_tokens, steps
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, agent.agent_id, agent.state.status.value,
                        agent.state.provisional_answer,
                        canonical_json(agent.state.model_dump(mode="json")),
                        agent.input_tokens, agent.output_tokens, agent.steps,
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
        """Persist failed-run metadata; event rows retain completed partial work."""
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
                    run_id, checkpoint.task_id, checkpoint.checkpoint_id,
                    calculate_checkpoint_hash(checkpoint),
                    checkpoint.metadata.input_tokens, checkpoint.metadata.output_tokens,
                    checkpoint.metadata.model_id, checkpoint.metadata.model_version,
                    checkpoint.metadata.prompt_version, started_at, finished_at,
                    canonical_json(config), canonical_json(error),
                ),
            )
            self.events.promote_pending(connection, run_id)

    def save_execution_events(
        self,
        run_id: str,
        events: list[dict[str, Any]],
        *,
        allow_pre_run: bool = False,
    ) -> None:
        """Append events; pre-run staging must be explicitly enabled by the caller."""
        self.events.append(run_id, events, allow_pre_run=allow_pre_run)

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with database_connection(self.database_path) as connection:
            run = connection.execute(
                "SELECT * FROM experiment_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if run is None:
                return None
            conditions = connection.execute(
                "SELECT * FROM condition_results WHERE run_id = ? ORDER BY condition_name",
                (run_id,),
            ).fetchall()
            agents = connection.execute(
                "SELECT * FROM agent_results WHERE run_id = ? ORDER BY agent_id",
                (run_id,),
            ).fetchall()

        run_data = dict(run)
        run_data["config"] = json.loads(run_data.pop("config_json"))
        error_json = run_data.pop("error_json")
        run_data["error"] = json.loads(error_json) if error_json else None
        run_data["conditions"] = [self._decode_result_row(row) for row in conditions]
        run_data["agents"] = [self._decode_result_row(row) for row in agents]
        run_data["events"] = self.events.get(run_id)
        if run_data["events"]:
            # Event usage includes the initial checkpoint and every observed
            # branch call. Do not add final condition totals a second time.
            run_data["total_input_tokens"] = sum(
                event["input_tokens"] or 0 for event in run_data["events"]
            )
            run_data["total_output_tokens"] = sum(
                event["output_tokens"] or 0 for event in run_data["events"]
            )
        else:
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

        # Token completeness is distinct from structural run completeness.
        # Require the protocol's expected event-stage coverage and validated
        # token counts on every observed request; never treat NULL as zero.
        steps = run_data["config"].get("post_checkpoint_steps")
        expected_calls = run_data["config"].get(
            "generation_calls_per_task_expected"
        )
        expected_event_counts = None
        if type(steps) is int and steps > 0 and type(expected_calls) is int:
            expected_event_counts = {
                "CHECKPOINT": 1,
                "A": 1,
                "B": 1,
                "C": 3 * steps + 1,
                "D1": steps,
                "D2": steps,
                "D3": steps,
                "D_aggregator": 1,
            }
            if sum(expected_event_counts.values()) != expected_calls:
                expected_event_counts = None

        observed_event_counts: dict[str, int] = {}
        for event in run_data["events"]:
            observed_event_counts[event["stage"]] = (
                observed_event_counts.get(event["stage"], 0) + 1
            )
        has_validated_usage = bool(run_data["events"]) and all(
            type(event["input_tokens"]) is int
            and event["input_tokens"] >= 0
            and type(event["output_tokens"]) is int
            and event["output_tokens"] >= 0
            for event in run_data["events"]
        )
        run_data["token_usage_complete"] = (
            expected_event_counts is not None
            and observed_event_counts == expected_event_counts
            and has_validated_usage
        )
        return run_data

    @staticmethod
    def _decode_result_row(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["state"] = json.loads(data.pop("state_json"))
        return data

    def count_runs(self) -> int:
        with database_connection(self.database_path) as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM experiment_runs"
            ).fetchone()
        return int(row["count"])
