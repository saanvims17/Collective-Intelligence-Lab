"""Offline tests for checkpoint-independent initial C1 failure records."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent import C1Agent, StepExecution  # noqa: E402
from agent.request_metrics import RequestAttempt  # noqa: E402
from checkpoint.schema import (  # noqa: E402
    CheckpointStatus,
    ExecutionState,
    Evidence,
    TaskData,
)
from persistence.experiment_ledger import ExperimentLedger  # noqa: E402


def make_task():
    return TaskData(
        question="Which city is supported?",
        evidence=(Evidence(source_id="S1", content="The answer is Example City."),),
        success_criteria=("Name the supported city.",),
    )


def succeeded_preflight():
    return RequestAttempt(
        phase="preflight",
        status="succeeded",
        latency_ms=2.0,
        counted_input_tokens=100,
    )


def succeeded_generation():
    return RequestAttempt(
        phase="generation",
        status="succeeded",
        latency_ms=30.0,
    )


def failed_preflight():
    return RequestAttempt(
        phase="preflight",
        status="failed",
        latency_ms=1.5,
        error_type="TokenCounterError",
    )


def unknown_generation(reservation_id=None):
    return RequestAttempt(
        phase="generation",
        status="unknown",
        latency_ms=40.0,
        reservation_id=reservation_id,
        error_type="APIConnectionError",
    )


def make_executor(step_behaviors):
    """Build a deterministic executor whose attempts remain observable."""
    def executor(task, previous_state, step_number):
        attempts, error = step_behaviors[step_number]
        executor.request_attempts.extend(attempts)
        if error is not None:
            raise error
        return StepExecution(
            state=ExecutionState(
                status=CheckpointStatus.INCOMPLETE,
                completed_steps=previous_state.completed_steps
                + (f"Step {step_number} completed.",),
            ),
            input_tokens=100,
            output_tokens=20,
        )

    executor.request_attempts = []
    return executor


def test_preflight_failure_is_persisted_without_a_checkpoint(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    executor = make_executor({
        1: ([failed_preflight()], RuntimeError("offline preflight failed")),
    })

    with pytest.raises(RuntimeError, match="offline preflight failed"):
        C1Agent(checkpoint_directory=tmp_path / "checkpoints").run_to_checkpoint(
            checkpoint_id="CK_PREFLIGHT_FAIL",
            task_id="TASK_PREFLIGHT_FAIL",
            task=make_task(),
            step_executor=executor,
            checkpoint_after_steps=1,
            model_id="offline-model",
            model_version="offline-v1",
            prompt_version="prompt-v1",
            failure_ledger=ledger,
            run_id="RUN_PREFLIGHT_FAIL",
        )

    failure = ledger.get_initial_execution_failure("RUN_PREFLIGHT_FAIL")
    assert failure is not None
    assert failure["task_id"] == "TASK_PREFLIGHT_FAIL"
    assert failure["model_id"] == "offline-model"
    assert failure["model_version"] == "offline-v1"
    assert failure["prompt_version"] == "prompt-v1"
    assert failure["exception_type"] == "RuntimeError"
    assert failure["exception_message"] == "offline preflight failed"
    assert failure["failure_stage"] == "c1_step_execution"
    assert len(failure["request_attempts"]) == 1
    assert failure["request_attempts"][0]["phase"] == "preflight"
    assert failure["request_attempts"][0]["status"] == "failed"
    assert not (tmp_path / "checkpoints" / "CK_PREFLIGHT_FAIL.json").exists()
    assert ledger.count_runs() == 0
    assert ledger.count_initial_execution_failures() == 1


def test_generation_failure_preserves_successful_preflight_attempt(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    executor = make_executor({
        1: (
            [succeeded_preflight(), unknown_generation()],
            RuntimeError("offline generation failed"),
        ),
    })

    with pytest.raises(RuntimeError, match="offline generation failed"):
        C1Agent(checkpoint_directory=tmp_path / "checkpoints").run_to_checkpoint(
            checkpoint_id="CK_GENERATION_FAIL",
            task_id="TASK_GENERATION_FAIL",
            task=make_task(),
            step_executor=executor,
            checkpoint_after_steps=1,
            model_id="offline-model",
            failure_ledger=ledger,
            run_id="RUN_GENERATION_FAIL",
        )

    failure = ledger.get_initial_execution_failure("RUN_GENERATION_FAIL")
    assert failure is not None
    assert [attempt["phase"] for attempt in failure["request_attempts"]] == [
        "preflight",
        "generation",
    ]
    assert [attempt["status"] for attempt in failure["request_attempts"]] == [
        "succeeded",
        "unknown",
    ]
    assert failure["exception_message"] == "offline generation failed"
    assert "RuntimeError: offline generation failed" in failure["exception_traceback"]


def test_later_step_failure_preserves_attempts_from_earlier_successful_step(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    executor = make_executor({
        1: ([succeeded_preflight(), succeeded_generation()], None),
        2: (
            [succeeded_preflight(), unknown_generation()],
            RuntimeError("second C1 step failed"),
        ),
    })

    with pytest.raises(RuntimeError, match="second C1 step failed"):
        C1Agent(checkpoint_directory=tmp_path / "checkpoints").run_to_checkpoint(
            checkpoint_id="CK_LATER_STEP_FAIL",
            task_id="TASK_LATER_STEP_FAIL",
            task=make_task(),
            step_executor=executor,
            checkpoint_after_steps=2,
            model_id="offline-model",
            failure_ledger=ledger,
            run_id="RUN_LATER_STEP_FAIL",
        )

    failure = ledger.get_initial_execution_failure("RUN_LATER_STEP_FAIL")
    assert failure is not None
    assert len(failure["request_attempts"]) == 4
    assert [attempt["phase"] for attempt in failure["request_attempts"]] == [
        "preflight",
        "generation",
        "preflight",
        "generation",
    ]
    assert [attempt["status"] for attempt in failure["request_attempts"]] == [
        "succeeded",
        "succeeded",
        "succeeded",
        "unknown",
    ]
    assert failure["exception_message"] == "second C1 step failed"
    assert ledger.count_initial_execution_failures() == 1


def test_failure_persistence_error_does_not_mask_original_exception(tmp_path):
    class BrokenLedger:
        def save_initial_execution_failure(self, record):
            raise OSError("database unavailable")

    executor = make_executor({
        1: ([failed_preflight()], RuntimeError("original execution error")),
    })

    with pytest.raises(RuntimeError, match="original execution error") as caught:
        C1Agent(checkpoint_directory=tmp_path / "checkpoints").run_to_checkpoint(
            checkpoint_id="CK_PERSISTENCE_FAIL",
            task_id="TASK_PERSISTENCE_FAIL",
            task=make_task(),
            step_executor=executor,
            checkpoint_after_steps=1,
            model_id="offline-model",
            failure_ledger=BrokenLedger(),
            run_id="RUN_PERSISTENCE_FAIL",
        )

    assert any(
        "database unavailable" in note
        for note in getattr(caught.value, "__notes__", ())
    )


def test_failure_record_ids_are_unique_and_records_are_separate_from_runs(tmp_path):
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    executor = make_executor({
        1: ([failed_preflight()], RuntimeError("first failure")),
    })

    for run_id in ("RUN_UNIQUE_1", "RUN_UNIQUE_2"):
        with pytest.raises(RuntimeError):
            C1Agent(checkpoint_directory=tmp_path / "checkpoints").run_to_checkpoint(
                checkpoint_id=f"CK_{run_id}",
                task_id="TASK_UNIQUE",
                task=make_task(),
                step_executor=executor,
                checkpoint_after_steps=1,
                model_id="offline-model",
                failure_ledger=ledger,
                run_id=run_id,
            )

    assert ledger.count_initial_execution_failures() == 2
    assert ledger.count_runs() == 0
    assert ledger.get_initial_execution_failure("UNKNOWN_RUN") is None


def test_initial_failure_persists_budget_audit_for_ambiguous_request(tmp_path):
    from budget.guard import BudgetGuard, BudgetPolicy, ModelPricing

    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")
    guard = BudgetGuard(
        BudgetPolicy(
            total_budget_inr=10,
            contingency_inr=0,
            usd_to_inr=100,
            pricing={"offline-model": ModelPricing(0.10, 0.50)},
        )
    )
    reservation_id = guard.reserve_call(
        stage="initial_c1",
        model="offline-model",
        max_input_tokens=100,
        max_output_tokens=50,
    )
    guard.retain_reservation(reservation_id)
    executor = make_executor({
        1: (
            [succeeded_preflight(), unknown_generation(reservation_id)],
            RuntimeError("generation outcome unknown"),
        ),
    })
    executor.budget_guard = guard

    with pytest.raises(RuntimeError, match="generation outcome unknown"):
        C1Agent(checkpoint_directory=tmp_path / "checkpoints").run_to_checkpoint(
            checkpoint_id="CK_BUDGET_AUDIT",
            task_id="TASK_BUDGET_AUDIT",
            task=make_task(),
            step_executor=executor,
            checkpoint_after_steps=1,
            model_id="offline-model",
            failure_ledger=ledger,
            run_id="RUN_BUDGET_AUDIT",
        )

    failure = ledger.get_initial_execution_failure("RUN_BUDGET_AUDIT")
    assert failure is not None
    audit = failure["budget_audit"]
    assert audit["summary"]["pending_reservations"] == 1
    assert audit["summary"]["halted"] is True
    assert audit["pending_reservations"][0]["stage"] == "initial_c1"
    assert audit["pending_reservations"][0]["max_input_tokens"] == 100
    assert failure["request_attempts"][1]["reservation_id"] == reservation_id
