"""Transactional SQLite persistence for four-condition experiment results."""

import json
import sqlite3
from pathlib import Path
from typing import Any

from agent.experiment_runner import AgentResult, BranchResult, ExperimentResult
from checkpoint.manager import calculate_checkpoint_hash
from checkpoint.schema import Checkpoint

from .database import canonical_json, database_connection, initialize_database


def _summarize_failed_request_usage(config: dict[str, Any]) -> dict[str, Any] | None:
    """Reconcile all observed Ollama generation responses in a failed run.

    Attempt records, rather than completed branch summaries, are authoritative
    for dispatched requests. This includes a response whose generation
    succeeded but whose actual usage subsequently violated a protocol ceiling.
    """
    groups: dict[str, Any] = {
        "checkpoint": config.get("initial_request_attempts", []),
    }
    branch_groups = config.get("request_attempts_on_failure", {})
    if isinstance(branch_groups, dict):
        groups.update(branch_groups)

    attempts_by_stage: dict[str, int] = {}
    generation_attempts: list[tuple[str, dict[str, Any]]] = []
    for stage, records in groups.items():
        if not isinstance(records, list):
            continue
        stage_attempts = [
            item for item in records
            if isinstance(item, dict) and item.get("phase") == "generation"
        ]
        attempts_by_stage[stage] = len(stage_attempts)
        generation_attempts.extend((stage, item) for item in stage_attempts)

    if not generation_attempts:
        return None

    pilot_config = config.get("pilot")
    protocol_version = pilot_config.get("protocol_version") if isinstance(pilot_config, dict) else None
    input_limit = config.get("max_input_tokens_per_call")
    output_limit = config.get("max_output_tokens_per_call")
    limits_unverifiable = False
    if protocol_version in {None, "1.2"}:
        # Preserve historical reconciliation for unversioned and Protocol 1.2 records.
        if type(input_limit) is not int or input_limit < 1:
            input_limit = 3072
        if type(output_limit) is not int or output_limit < 1:
            output_limit = 512
    elif protocol_version == "1.3":
        # Never silently classify a Protocol 1.3 response using Protocol 1.2 defaults.
        if (
            type(input_limit) is not int or input_limit != 3456
            or type(output_limit) is not int or output_limit != 512
        ):
            input_limit = None
            output_limit = None
            limits_unverifiable = True
    else:
        input_limit = None
        output_limit = None
        limits_unverifiable = True

    input_tokens = 0
    output_tokens = 0
    with_usage = 0
    without_usage = 0
    compliant = 0
    over_limit = 0
    over_limit_input_tokens = 0
    over_limit_output_tokens = 0
    limits_unverifiable_attempts = 0
    per_attempt: list[dict[str, Any]] = []

    for stage, attempt in generation_attempts:
        actual_input = attempt.get("counted_input_tokens")
        actual_output = attempt.get("counted_output_tokens")
        valid_input = type(actual_input) is int and actual_input >= 0
        valid_output = type(actual_output) is int and actual_output >= 0
        if valid_input and valid_output:
            with_usage += 1
            input_tokens += actual_input
            output_tokens += actual_output
            if limits_unverifiable:
                limits_unverifiable_attempts += 1
                compliance = "limits_unverifiable"
            else:
                input_excess = max(0, actual_input - input_limit)
                output_excess = max(0, actual_output - output_limit)
                if input_excess or output_excess:
                    over_limit += 1
                    over_limit_input_tokens += input_excess
                    over_limit_output_tokens += output_excess
                    compliance = "over_limit"
                else:
                    compliant += 1
                    compliance = "within_per_call_limits"
        else:
            without_usage += 1
            compliance = "usage_unavailable"
        per_attempt.append({
            "stage": stage,
            "status": attempt.get("status"),
            "input_tokens": actual_input if valid_input else None,
            "output_tokens": actual_output if valid_output else None,
            "compliance": compliance,
        })

    return {
        "generation_attempts": len(generation_attempts),
        "generation_attempts_with_usage": with_usage,
        "generation_attempts_without_usage": without_usage,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "per_call_compliant_generation_attempts": compliant,
        "over_limit_generation_attempts": over_limit,
        "over_limit_input_tokens": over_limit_input_tokens,
        "over_limit_output_tokens": over_limit_output_tokens,
        "attempt_usage_status": (
            "complete_for_recorded_attempts" if without_usage == 0
            else "partial_for_recorded_attempts"
        ),
        "per_call_limits": (
            None if limits_unverifiable else {
                "input_tokens": input_limit,
                "output_tokens": output_limit,
            }
        ),
        "limit_accounting_status": "unverifiable" if limits_unverifiable else "known",
        "limits_unverifiable_generation_attempts": limits_unverifiable_attempts,
        "generation_attempts_by_stage": attempts_by_stage,
        "attempts": per_attempt,
    }


class ExperimentLedger:
    """Persist run metadata, four condition outcomes, and D-agent outcomes."""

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
        partial_conditions: dict[str, BranchResult] | None = None,
        partial_agents: tuple[AgentResult, ...] = (),
    ) -> None:
        """Persist a failed run together with available observable snapshots."""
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
            progress = config.get("partial_execution", {})
            for name, branch in (partial_conditions or {}).items():
                if name not in {"A", "B", "C", "D"}:
                    raise ValueError(f"Unknown partial condition: {name}")
                expected = progress.get("conditions", {}).get(name, {}).get("steps_expected", branch.steps)
                row_status = branch.state.status.value if branch.steps >= expected else "partial"
                connection.execute(
                    "INSERT INTO condition_results (run_id, condition_name, status, provisional_answer, state_json, input_tokens, output_tokens, steps) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (run_id, name, row_status, branch.state.provisional_answer,
                     canonical_json(branch.state.model_dump(mode="json")), branch.input_tokens,
                     branch.output_tokens, branch.steps),
                )
            for agent in partial_agents:
                expected = progress.get("agents", {}).get(agent.agent_id, {}).get("steps_expected", agent.steps)
                row_status = agent.state.status.value if agent.steps >= expected else "partial"
                connection.execute(
                    "INSERT INTO agent_results (run_id, agent_id, status, provisional_answer, state_json, input_tokens, output_tokens, steps) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (run_id, agent.agent_id, row_status, agent.state.provisional_answer,
                     canonical_json(agent.state.model_dump(mode="json")), agent.input_tokens,
                     agent.output_tokens, agent.steps),
                )

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        """Return one run with decoded configuration, conditions, and agents."""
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
        condition_input = sum(item["input_tokens"] for item in run_data["conditions"])
        condition_output = sum(item["output_tokens"] for item in run_data["conditions"])
        if not any(item["condition_name"] == "D" for item in run_data["conditions"]):
            condition_input += sum(item["input_tokens"] for item in run_data["agents"])
            condition_output += sum(item["output_tokens"] for item in run_data["agents"])
        run_data["total_input_tokens"] = run_data["initial_input_tokens"] + condition_input
        run_data["total_output_tokens"] = run_data["initial_output_tokens"] + condition_output
        run_data["usage_complete"] = (
            run_data["status"] == "completed"
            and len(run_data["conditions"]) == 4
            and len(run_data["agents"]) == 3
        )

        # Separate reconciled usage from outstanding reservations. Condition
        # pools expose token quantities; the API spend guard exposes only a
        # reservation count, not token quantities.
        budget_snapshots = run_data["config"].get(
            "condition_token_budgets_on_failure",
            run_data["config"].get("condition_token_budgets", {}),
        )
        unresolved_input = sum(
            int(snapshot.get("input_tokens_reserved", 0))
            for snapshot in budget_snapshots.values()
        )
        unresolved_output = sum(
            int(snapshot.get("output_tokens_reserved", 0))
            for snapshot in budget_snapshots.values()
        )
        unresolved_condition_calls = sum(
            int(snapshot.get("pending_calls", 0))
            for snapshot in budget_snapshots.values()
        )
        guard_snapshot = run_data["config"].get(
            "budget_snapshot_on_failure",
            run_data["config"].get("budget_snapshot_after", {}),
        )
        unresolved_guard_calls = int(
            guard_snapshot.get("pending_reservations", 0)
        )
        observed_usage = (
            _summarize_failed_request_usage(run_data["config"])
            if run_data["status"] == "failed"
            else None
        )
        if observed_usage is not None:
            # The attempt log includes every dispatched generation, including
            # over-limit responses that never became completed branch steps.
            # Replace partial branch totals to avoid either omitting or
            # double-counting the same request usage.
            run_data["observed_usage_on_failure"] = observed_usage
            run_data["total_input_tokens"] = observed_usage["input_tokens"]
            run_data["total_output_tokens"] = observed_usage["output_tokens"]
        run_data["known_input_tokens"] = run_data["total_input_tokens"]
        run_data["known_output_tokens"] = run_data["total_output_tokens"]
        run_data["unresolved_reserved_input_tokens"] = unresolved_input
        run_data["unresolved_reserved_output_tokens"] = unresolved_output
        run_data["unresolved_condition_reservations"] = unresolved_condition_calls
        run_data["unresolved_guard_reservations"] = unresolved_guard_calls
        if run_data["usage_complete"]:
            reconciliation_status = "complete"
        elif unresolved_condition_calls or unresolved_guard_calls:
            reconciliation_status = "unresolved"
        else:
            reconciliation_status = "incomplete"
        run_data["usage_reconciliation_status"] = reconciliation_status
        return run_data

    @staticmethod
    def _decode_result_row(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["state"] = json.loads(data.pop("state_json"))
        return data

    def count_runs(self) -> int:
        """Return the number of persisted experiment runs."""
        with database_connection(self.database_path) as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM experiment_runs"
            ).fetchone()
        return int(row["count"])
