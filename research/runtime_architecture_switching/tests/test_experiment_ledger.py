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
            "generation_calls_per_task_expected": 11,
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



def test_failed_run_event_usage_survives_database_round_trip_and_totals(tmp_path):
    ledger = ExperimentLedger(tmp_path / "failed_usage.sqlite3")
    checkpoint = make_checkpoint()
    ledger.save_failure(
        run_id="RUN_FAILED_USAGE",
        checkpoint=checkpoint,
        config={"runtime_provider": "Ollama"},
        started_at="2026-12-13T00:00:00Z",
        finished_at="2026-12-13T00:00:01Z",
        error={"exception_type": "ValueError", "message": "Invalid structured output"},
    )
    ledger.save_execution_events(
        "RUN_FAILED_USAGE",
        [
            {
                "stage": "CHECKPOINT",
                "step_number": 1,
                "status": "succeeded",
                "transport_status": "succeeded",
                "validation_status": "passed",
                "input_tokens": 50,
                "output_tokens": 20,
            },
            {
                "stage": "C",
                "step_number": 2,
                "status": "failed",
                "transport_status": "succeeded",
                "validation_status": "failed",
                "input_tokens": 120,
                "output_tokens": 45,
                "error_type": "ValueError",
                "error_message": "Invalid structured output",
                "details": {"usage_accounting": "validated_response_usage"},
            },
        ],
    )

    run = ledger.get_run("RUN_FAILED_USAGE")

    assert run is not None
    assert run["status"] == "failed"
    assert run["events"][1]["input_tokens"] == 120
    assert run["events"][1]["output_tokens"] == 45
    assert run["events"][1]["details"]["usage_accounting"] == "validated_response_usage"
    assert run["total_input_tokens"] == 170
    assert run["total_output_tokens"] == 65
    assert run["usage_complete"] is False


def test_event_totals_replace_condition_totals_without_double_counting(tmp_path):
    ledger = ExperimentLedger(tmp_path / "event_totals.sqlite3")
    save_sample(ledger, run_id="RUN_EVENT_TOTALS")
    ledger.save_execution_events(
        "RUN_EVENT_TOTALS",
        [
            {
                "stage": "CHECKPOINT",
                "step_number": 1,
                "status": "succeeded",
                "input_tokens": 50,
                "output_tokens": 20,
            },
            {
                "stage": "A",
                "step_number": 1,
                "status": "succeeded",
                "input_tokens": 11,
                "output_tokens": 3,
            },
            {
                "stage": "B",
                "step_number": 1,
                "status": "succeeded",
                "input_tokens": 13,
                "output_tokens": 4,
            },
            {
                "stage": "C",
                "step_number": 1,
                "status": "succeeded",
                "input_tokens": 17,
                "output_tokens": 5,
            },
            {
                "stage": "D_aggregator",
                "step_number": 1,
                "status": "failed",
                "input_tokens": 19,
                "output_tokens": 6,
            },
        ],
    )

    run = ledger.get_run("RUN_EVENT_TOTALS")

    assert len(run["conditions"]) == 4
    assert run["total_input_tokens"] == 110
    assert run["total_output_tokens"] == 38
    assert run["total_input_tokens"] != (
        run["initial_input_tokens"]
        + sum(condition["input_tokens"] for condition in run["conditions"])
    )



def make_complete_event_set():
    events = [
        {"stage": "CHECKPOINT", "step_number": 1, "status": "succeeded",
         "input_tokens": 50, "output_tokens": 20},
        {"stage": "A", "step_number": 2, "status": "succeeded",
         "input_tokens": 10, "output_tokens": 3},
        {"stage": "B", "step_number": 1, "status": "succeeded",
         "input_tokens": 11, "output_tokens": 3},
    ]
    events.extend(
        {"stage": "C", "step_number": step, "status": "succeeded",
         "input_tokens": 12, "output_tokens": 4}
        for step in range(1, 5)
    )
    for agent_id in ("D1", "D2", "D3"):
        events.append({
            "stage": agent_id, "step_number": 1, "status": "succeeded",
            "input_tokens": 13, "output_tokens": 4,
        })
    events.append({
        "stage": "D_aggregator", "step_number": 1, "status": "succeeded",
        "input_tokens": 14, "output_tokens": 5,
    })
    return events


def test_token_usage_complete_requires_all_expected_request_events(tmp_path):
    ledger = ExperimentLedger(tmp_path / "complete_usage.sqlite3")
    save_sample(ledger, run_id="RUN_COMPLETE_USAGE")
    ledger.save_execution_events("RUN_COMPLETE_USAGE", make_complete_event_set())

    run = ledger.get_run("RUN_COMPLETE_USAGE")

    assert run["usage_complete"] is True
    assert run["token_usage_complete"] is True


@pytest.mark.parametrize("mutation", ["missing_event", "missing_token_count"])
def test_token_usage_complete_is_false_for_incomplete_event_coverage(
    tmp_path, mutation
):
    ledger = ExperimentLedger(tmp_path / f"incomplete_{mutation}.sqlite3")
    run_id = f"RUN_INCOMPLETE_{mutation}"
    save_sample(ledger, run_id=run_id)
    events = make_complete_event_set()
    if mutation == "missing_event":
        events.pop()
    else:
        events[4]["input_tokens"] = None
    ledger.save_execution_events(run_id, events)

    run = ledger.get_run(run_id)

    assert run["usage_complete"] is True
    assert run["token_usage_complete"] is False



def test_pending_event_promotion_rolls_back_with_failed_run_persistence(tmp_path):
    from persistence.database import database_connection

    ledger = ExperimentLedger(tmp_path / "promotion_rollback.sqlite3")
    event = {
        "event_id": "rollback-event-001",
        "stage": "CHECKPOINT",
        "step_number": 1,
        "status": "succeeded",
        "input_tokens": 50,
        "output_tokens": 20,
        "state": {"status": "incomplete"},
    }
    ledger.save_execution_events(
        "RUN_PROMOTION_ROLLBACK", [event], allow_pre_run=True
    )

    checkpoint = make_checkpoint()
    result = make_result()
    invalid_result = ExperimentResult(
        checkpoint_id=result.checkpoint_id,
        condition_a=result.condition_a,
        condition_b=result.condition_b,
        condition_c=result.condition_c,
        condition_d_agents=result.condition_d_agents,
        condition_d_aggregation=AggregationResult(
            state=result.condition_d.state,
            input_tokens=-1,
            output_tokens=1,
        ),
    )

    with pytest.raises(sqlite3.IntegrityError):
        ledger.save_result(
            run_id="RUN_PROMOTION_ROLLBACK",
            checkpoint=checkpoint,
            result=invalid_result,
            config={},
            started_at="2026-12-13T00:00:00Z",
            finished_at="2026-12-13T00:00:01Z",
        )

    assert ledger.count_runs() == 0
    assert ledger.events.get("RUN_PROMOTION_ROLLBACK")[0]["source_event_id"] == (
        "rollback-event-001"
    )
    with database_connection(ledger.database_path) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM pending_execution_events "
            "WHERE run_id = ?",
            ("RUN_PROMOTION_ROLLBACK",),
        ).fetchone()[0] == 1
        assert connection.execute(
            "SELECT COUNT(*) FROM execution_events WHERE run_id = ?",
            ("RUN_PROMOTION_ROLLBACK",),
        ).fetchone()[0] == 0
