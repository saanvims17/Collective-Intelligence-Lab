"""Mock-only tests for SQLite experiment persistence."""

import sqlite3
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.experiment_runner import (  # noqa: E402
    AgentResult,
    AggregationResult,
    BranchResult,
    ExperimentResult,
)
from checkpoint.schema import (  # noqa: E402
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)
from persistence.experiment_ledger import ExperimentLedger  # noqa: E402


def make_checkpoint():
    return Checkpoint(
        checkpoint_id="CK_LEDGER_001",
        task_id="TASK_LEDGER_001",
        task=TaskData(
            question="Which city is supported?",
            evidence=(Evidence(source_id="S1", content="The venue was Mysuru."),),
            success_criteria=("Name the city.",),
        ),
        execution_state=ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            provisional_answer="Mysuru",
            supporting_evidence=("S1",),
        ),
        metadata=CheckpointMetadata(
            model_id="mock-model",
            prompt_version="c1-v1",
            input_tokens=50,
            output_tokens=20,
        ),
    )


def make_result():
    state_a = ExecutionState(
        status=CheckpointStatus.COMPLETE,
        provisional_answer="Mysuru",
        supporting_evidence=("S1",),
    )
    state_b = ExecutionState(
        status=CheckpointStatus.COMPLETE,
        provisional_answer="Mysuru",
        supporting_evidence=("S1",),
    )
    state_c = ExecutionState(
        status=CheckpointStatus.UNCERTAIN,
        provisional_answer=None,
        uncertainties=("Need to verify venue.",),
    )
    state_d1 = ExecutionState(
        status=CheckpointStatus.COMPLETE,
        provisional_answer="Mysuru",
        supporting_evidence=("S1",),
    )
    state_d2 = ExecutionState(
        status=CheckpointStatus.COMPLETE,
        provisional_answer="Mysuru",
        supporting_evidence=("S1",),
    )
    state_d3 = ExecutionState(
        status=CheckpointStatus.UNCERTAIN,
        provisional_answer=None,
        uncertainties=("Source wording ambiguous.",),
    )
    state_d = ExecutionState(
        status=CheckpointStatus.COMPLETE,
        provisional_answer="Mysuru",
        supporting_evidence=("S1",),
    )
    return ExperimentResult(
        checkpoint_id="CK_LEDGER_001",
        condition_a=BranchResult("A", state_a, 100, 30, 1),
        condition_b=BranchResult("B", state_b, 110, 35, 1),
        condition_c=BranchResult("C", state_c, 120, 40, 1),
        condition_d_agents=(
            AgentResult("D1", state_d1, 130, 45, 1),
            AgentResult("D2", state_d2, 135, 46, 1),
            AgentResult("D3", state_d3, 140, 47, 1),
        ),
        condition_d_aggregation=AggregationResult(state_d, 300, 60),
    )


def save_sample(ledger, run_id="RUN_001"):
    ledger.save_result(
        run_id=run_id,
        checkpoint=make_checkpoint(),
        result=make_result(),
        config={
            "requested_model": "mock-model",
            "prompt_version": "experiment-v1",
            "post_checkpoint_steps": 1,
            "temperature": 0,
        },
        started_at="2026-12-05T10:00:00Z",
        finished_at="2026-12-05T10:00:05Z",
    )


def test_ledger_persists_run_conditions_and_individual_agents(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    save_sample(ledger)

    run = ledger.get_run("RUN_001")

    assert run is not None
    assert run["task_id"] == "TASK_LEDGER_001"
    assert run["checkpoint_id"] == "CK_LEDGER_001"
    assert len(run["checkpoint_sha256"]) == 64
    assert run["status"] == "completed"
    assert run["initial_input_tokens"] == 50
    assert run["initial_output_tokens"] == 20
    assert run["model_id"] == "mock-model"
    assert run["prompt_version"] == "c1-v1"
    assert run["config"]["requested_model"] == "mock-model"
    assert [item["condition_name"] for item in run["conditions"]] == [
        "A", "B", "C", "D"
    ]
    assert run["conditions"][3]["provisional_answer"] == "Mysuru"
    assert run["conditions"][3]["input_tokens"] == 705
    assert run["conditions"][3]["output_tokens"] == 198
    assert [item["agent_id"] for item in run["agents"]] == ["D1", "D2", "D3"]
    assert run["agents"][2]["status"] == "uncertain"
    assert run["agents"][2]["state"]["uncertainties"] == [
        "Source wording ambiguous."
    ]


def test_ledger_keeps_full_observable_states(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    save_sample(ledger)

    run = ledger.get_run("RUN_001")

    assert run["conditions"][0]["state"]["supporting_evidence"] == ["S1"]
    assert run["agents"][0]["state"]["completed_steps"] == []


def test_ledger_rejects_duplicate_run_id_without_overwriting(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    save_sample(ledger)

    with pytest.raises(sqlite3.IntegrityError):
        save_sample(ledger)

    assert ledger.count_runs() == 1


def test_ledger_rejects_mismatched_checkpoint_id(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    result = make_result()
    checkpoint = make_checkpoint()

    with pytest.raises(ValueError, match="IDs do not match"):
        ledger.save_result(
            run_id="RUN_BAD",
            checkpoint=checkpoint,
            result=ExperimentResult(
                checkpoint_id="OTHER_CHECKPOINT",
                condition_a=result.condition_a,
                condition_b=result.condition_b,
                condition_c=result.condition_c,
                condition_d_agents=result.condition_d_agents,
                condition_d_aggregation=result.condition_d_aggregation,
            ),
            config={},
            started_at="2026-12-05T10:00:00Z",
            finished_at="2026-12-05T10:00:01Z",
        )
    assert ledger.count_runs() == 0


def test_ledger_rejects_invalid_status(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")

    with pytest.raises(ValueError, match="status"):
        ledger.save_result(
            run_id="RUN_BAD",
            checkpoint=make_checkpoint(),
            result=make_result(),
            config={},
            started_at="2026-12-05T10:00:00Z",
            finished_at="2026-12-05T10:00:01Z",
            status="running",
        )


def test_ledger_returns_none_for_unknown_run(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")

    assert ledger.get_run("DOES_NOT_EXIST") is None
    assert ledger.count_runs() == 0



def test_ledger_rolls_back_entire_run_when_a_result_violates_constraints(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    checkpoint = make_checkpoint()
    result = make_result()
    with pytest.raises(sqlite3.IntegrityError):
        ledger.save_result(
            run_id="RUN_ROLLBACK",
            checkpoint=checkpoint,
            result=ExperimentResult(
                checkpoint_id=result.checkpoint_id,
                condition_a=result.condition_a,
                condition_b=result.condition_b,
                condition_c=result.condition_c,
                condition_d_agents=result.condition_d_agents,
                condition_d_aggregation=AggregationResult(
                    state=result.condition_d.state,
                    input_tokens=-1000,
                    output_tokens=1,
                ),
            ),
            config={},
            started_at="2026-12-05T10:00:00Z",
            finished_at="2026-12-05T10:00:01Z",
        )

    assert ledger.count_runs() == 0



def test_ledger_requires_exactly_three_named_d_agents(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    checkpoint = make_checkpoint()
    result = make_result()

    with pytest.raises(ValueError, match="D1, D2, and D3"):
        ledger.save_result(
            run_id="RUN_BAD_AGENTS",
            checkpoint=checkpoint,
            result=ExperimentResult(
                checkpoint_id=result.checkpoint_id,
                condition_a=result.condition_a,
                condition_b=result.condition_b,
                condition_c=result.condition_c,
                condition_d_agents=result.condition_d_agents[:2],
                condition_d_aggregation=result.condition_d_aggregation,
            ),
            config={},
            started_at="2026-12-05T10:00:00Z",
            finished_at="2026-12-05T10:00:01Z",
        )

    assert ledger.count_runs() == 0



def test_ledger_migrates_existing_run_table_without_losing_records(tmp_path):
    from persistence.database import connect_database

    database_path = tmp_path / "legacy.sqlite3"
    with connect_database(database_path) as connection:
        connection.executescript(
            """
            CREATE TABLE experiment_runs (
                run_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                checkpoint_id TEXT NOT NULL,
                checkpoint_sha256 TEXT NOT NULL,
                started_at TEXT NOT NULL,
                finished_at TEXT NOT NULL,
                status TEXT NOT NULL,
                config_json TEXT NOT NULL,
                error_json TEXT
            );
            INSERT INTO experiment_runs VALUES (
                'LEGACY_RUN', 'TASK_1', 'CK_1', 'abc',
                '2026-01-01T00:00:00Z', '2026-01-01T00:00:01Z',
                'completed', '{}', NULL
            );
            """
        )

    ledger = ExperimentLedger(database_path)
    saved = ledger.get_run("LEGACY_RUN")

    assert saved is not None
    assert saved["initial_input_tokens"] == 0
    assert saved["initial_output_tokens"] == 0
    assert saved["model_id"] == "unknown"

def test_ledger_migrates_existing_initial_failure_table_for_budget_audit(tmp_path):
    from persistence.database import connect_database

    database_path = tmp_path / "legacy_initial_failures.sqlite3"
    with connect_database(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE initial_execution_failures (
                run_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                model_id TEXT NOT NULL,
                model_version TEXT,
                prompt_version TEXT,
                started_at TEXT NOT NULL,
                failed_at TEXT NOT NULL,
                failure_stage TEXT NOT NULL,
                request_attempts_json TEXT NOT NULL,
                exception_type TEXT NOT NULL,
                exception_message TEXT NOT NULL,
                exception_traceback TEXT NOT NULL
            )
            """
        )

    ExperimentLedger(database_path)
    with connect_database(database_path) as connection:
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(initial_execution_failures)"
            )
        }

    assert "budget_audit_json" in columns
