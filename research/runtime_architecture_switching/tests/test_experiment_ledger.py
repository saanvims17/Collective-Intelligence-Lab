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

 
 
def test_failed_run_reconciles_all_observed_generation_usage_including_overrun(tmp_path):
    from persistence.experiment_ledger import ExperimentLedger

    checkpoint = make_checkpoint()
    checkpoint = checkpoint.model_copy(update={
        "metadata": checkpoint.metadata.model_copy(update={
            "input_tokens": 2935,
            "output_tokens": 135,
        })
    })
    ledger = ExperimentLedger(tmp_path / "failed-overrun-usage.sqlite3")
    config = {
        "max_input_tokens_per_call": 3072,
        "max_output_tokens_per_call": 512,
        "initial_request_attempts": [
            {"phase": "preflight", "status": "succeeded", "latency_ms": 1.0, "request_bytes": 14581},
            {"phase": "generation", "status": "succeeded", "latency_ms": 10.0,
             "counted_input_tokens": 2935, "counted_output_tokens": 135},
        ],
        "request_attempts_on_failure": {
            "A": [
                {"phase": "preflight", "status": "succeeded", "latency_ms": 1.0, "request_bytes": 15852},
                {"phase": "generation", "status": "succeeded", "latency_ms": 10.0,
                 "counted_input_tokens": 3229, "counted_output_tokens": 190},
            ],
            "B": [], "C": [], "D1": [], "D2": [], "D3": [], "D_aggregator": [],
        },
    }

    ledger.save_failure(
        run_id="RUN_FAILED_OVERRUN_USAGE",
        checkpoint=checkpoint,
        config=config,
        started_at="2026-12-23T10:00:00+00:00",
        finished_at="2026-12-23T10:01:00+00:00",
        error={"exception_type": "BudgetOverrunError", "message": "A exceeded input tokens"},
    )
    saved = ledger.get_run("RUN_FAILED_OVERRUN_USAGE")

    observed = saved["observed_usage_on_failure"]
    assert observed["generation_attempts"] == 2
    assert observed["generation_attempts_with_usage"] == 2
    assert observed["generation_attempts_without_usage"] == 0
    assert observed["input_tokens"] == 6164
    assert observed["output_tokens"] == 325
    assert observed["total_tokens"] == 6489
    assert observed["per_call_compliant_generation_attempts"] == 1
    assert observed["over_limit_generation_attempts"] == 1
    assert observed["over_limit_input_tokens"] == 157
    assert observed["over_limit_output_tokens"] == 0
    assert observed["generation_attempts_by_stage"] == {
        "checkpoint": 1, "A": 1, "B": 0, "C": 0,
        "D1": 0, "D2": 0, "D3": 0, "D_aggregator": 0,
    }
    # Actual usage is reconciled while the incomplete experiment stays failed.
    assert saved["known_input_tokens"] == saved["total_input_tokens"] == 6164
    assert saved["known_output_tokens"] == saved["total_output_tokens"] == 325
    assert saved["status"] == "failed"
    assert saved["usage_complete"] is False
    assert saved["usage_reconciliation_status"] == "incomplete"


def test_failed_run_marks_generation_attempt_without_usage_as_unreconciled(tmp_path):
    ledger = ExperimentLedger(tmp_path / "failed-ambiguous-usage.sqlite3")
    checkpoint = make_checkpoint()
    config = {
        "initial_request_attempts": [
            {"phase": "generation", "status": "succeeded", "latency_ms": 10.0,
             "counted_input_tokens": 50, "counted_output_tokens": 20},
        ],
        "request_attempts_on_failure": {
            "A": [
                {"phase": "generation", "status": "failed", "latency_ms": 12.0,
                 "error_type": "TimeoutError"},
            ],
        },
    }
    ledger.save_failure(
        run_id="RUN_FAILED_PARTIAL_USAGE",
        checkpoint=checkpoint,
        config=config,
        started_at="2026-12-23T10:00:00+00:00",
        finished_at="2026-12-23T10:01:00+00:00",
        error={"exception_type": "TimeoutError", "message": "unknown response"},
    )
    observed = ledger.get_run("RUN_FAILED_PARTIAL_USAGE")["observed_usage_on_failure"]
    assert observed["generation_attempts"] == 2
    assert observed["generation_attempts_with_usage"] == 1
    assert observed["generation_attempts_without_usage"] == 1
    assert observed["input_tokens"] == 50
    assert observed["output_tokens"] == 20
    assert observed["attempt_usage_status"] == "partial_for_recorded_attempts"
