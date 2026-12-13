"""Safety-gate tests for the Ollama feasibility orchestrator."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from benchmark.ollama_experiment import run_ollama_task  # noqa: E402


def test_orchestrator_refuses_execution_without_config_approval(tmp_path):
    config = {
        "runtime": {
            "provider": "Ollama",
            "local_only": True,
            "cloud_features_disabled": True,
        },
        "model": {"provider": "Ollama", "model_id": "qwen3.5:9b"},
        "execution": {
            "post_checkpoint_steps": 1,
            "generation_calls_per_task": 11,
        },
        "live_execution": {"approved": False},
    }

    def must_not_run(*args, **kwargs):
        raise AssertionError("An executor must not be invoked before approval.")

    with pytest.raises(PermissionError, match="execution is blocked"):
        run_ollama_task(
            example=object(),
            config=config,
            initial_executor=must_not_run,
            executor_factory=must_not_run,
            aggregator=must_not_run,
            ledger=object(),
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_BLOCKED",
        )


def test_orchestrator_requires_explicit_call_site_approval(tmp_path):
    config = {
        "runtime": {
            "provider": "Ollama",
            "local_only": True,
            "cloud_features_disabled": True,
        },
        "model": {"provider": "Ollama", "model_id": "qwen3.5:9b"},
        "execution": {
            "post_checkpoint_steps": 1,
            "generation_calls_per_task": 11,
        },
        "live_execution": {"approved": True},
    }

    def must_not_run(*args, **kwargs):
        raise AssertionError("The call-site approval gate must block execution.")

    with pytest.raises(PermissionError, match="execution is blocked"):
        run_ollama_task(
            example=object(),
            config=config,
            initial_executor=must_not_run,
            executor_factory=must_not_run,
            aggregator=must_not_run,
            ledger=object(),
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_BLOCKED",
        )

from agent.c1 import StepExecution  # noqa: E402
from checkpoint.schema import CheckpointStatus, ExecutionState  # noqa: E402
from benchmark.ollama_experiment import _ObservedStepExecutor  # noqa: E402


def test_observed_executor_records_success_and_runner_stage_assignment():
    events = []
    state = ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=("Read evidence.",),
    )

    class FakeExecutor:
        def __call__(self, task, previous_state, step_number):
            return StepExecution(
                state=state,
                input_tokens=25,
                output_tokens=8,
            )

    observed = _ObservedStepExecutor(FakeExecutor(), "CHECKPOINT", events)
    observed.budget_stage = "D2"
    result = observed(object(), ExecutionState(status=CheckpointStatus.INCOMPLETE), 1)

    assert result.input_tokens == 25
    assert events[0]["stage"] == "D2"
    assert events[0]["status"] == "succeeded"
    assert events[0]["validation_status"] == "passed"
    assert events[0]["state"]["completed_steps"] == ["Read evidence."]


def test_observed_executor_retains_previous_state_on_failure():
    events = []
    previous = ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=("Prior valid step.",),
    )

    class FailingExecutor:
        request_attempts = []

        def __call__(self, task, previous_state, step_number):
            raise ValueError("invalid structured output")

    observed = _ObservedStepExecutor(FailingExecutor(), "C", events)

    with pytest.raises(ValueError, match="invalid structured output"):
        observed(object(), previous, 2)

    assert events[0]["status"] == "failed"
    assert events[0]["validation_status"] == "not_reached"
    assert events[0]["state"]["completed_steps"] == ["Prior valid step."]
    assert events[0]["error_type"] == "ValueError"
