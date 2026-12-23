"""Tests for the API-independent C1 checkpoint capture interface."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent import C1Agent, StepExecution  # noqa: E402
from agent.request_metrics import RequestAttempt, RequestMetrics  # noqa: E402
from checkpoint.manager import load_checkpoint  # noqa: E402
from checkpoint.schema import (  # noqa: E402
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)


def make_inputs():
    task = TaskData(
        question="Which conclusion is supported by the evidence?",
        evidence=(
            Evidence(source_id="S1", content="The first supplied passage."),
            Evidence(source_id="S2", content="The second supplied passage."),
        ),
        success_criteria=("Answer using the supplied evidence.",),
    )
    state = ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=("Read both evidence passages.",),
        provisional_answer="Provisional conclusion",
        supporting_evidence=("S1",),
        uncertainties=("S2 has not been reconciled with S1.",),
        remaining_tasks=("Compare S1 and S2.",),
        assumptions=("Both passages are relevant to the question.",),
        observable_history=("C1 recorded an initial provisional conclusion.",),
    )
    metadata = CheckpointMetadata(
        model_id="mock-model",
        model_version="mock-version",
        prompt_version="c1-test-v1",
        input_tokens=0,
        output_tokens=0,
    )
    return task, state, metadata


def test_c1_captures_validated_checkpoint():
    task, state, metadata = make_inputs()
    agent = C1Agent()

    checkpoint = agent.capture_checkpoint(
        checkpoint_id="CK_C1_001",
        task_id="TASK_001",
        task=task,
        execution_state=state,
        metadata=metadata,
    )

    assert checkpoint.task == task
    assert checkpoint.execution_state == state
    assert checkpoint.metadata.model_id == "mock-model"


def test_c1_capture_and_save_round_trip(tmp_path):
    task, state, metadata = make_inputs()
    agent = C1Agent(checkpoint_directory=tmp_path)

    checkpoint, saved_path = agent.capture_and_save(
        checkpoint_id="CK_C1_002",
        task_id="TASK_002",
        task=task,
        execution_state=state,
        metadata=metadata,
    )

    loaded = load_checkpoint(saved_path)
    assert loaded == checkpoint
    assert saved_path.name == "CK_C1_002.json"


def test_c1_does_not_require_api_credentials(tmp_path):
    task, state, metadata = make_inputs()
    agent = C1Agent(checkpoint_directory=tmp_path)

    checkpoint = agent.capture_checkpoint(
        checkpoint_id="CK_C1_003",
        task_id="TASK_003",
        task=task,
        execution_state=state,
        metadata=metadata,
    )

    assert checkpoint.checkpoint_id == "CK_C1_003"



def test_c1_runs_exact_fixed_number_of_sequential_steps(tmp_path):
    task, _, _ = make_inputs()
    agent = C1Agent(checkpoint_directory=tmp_path)
    observed_steps = []

    def fake_executor(received_task, previous_state, step_number):
        assert received_task == task
        observed_steps.append(step_number)
        fake_executor.request_attempts.extend((
            RequestAttempt("preflight", "succeeded", 2.0, counted_input_tokens=95),
            RequestAttempt("generation", "succeeded", 40.0),
        ))
        return StepExecution(
            state=ExecutionState(
                status=CheckpointStatus.INCOMPLETE,
                completed_steps=previous_state.completed_steps
                + (f"Completed step {step_number}.",),
                provisional_answer=f"Draft after step {step_number}",
                observable_history=previous_state.observable_history
                + (f"Step {step_number} executed.",),
            ),
            input_tokens=100,
            output_tokens=25,
            request_metrics=RequestMetrics(
                preflight_latency_ms=2.5,
                generation_latency_ms=40.0,
                counted_input_tokens=95,
                generation_input_tokens=100,
                output_tokens=25,
            ),
        )

    fake_executor.request_attempts = []
    fake_executor.model_digest = "a" * 64
    checkpoint, path = agent.run_to_checkpoint(
        checkpoint_id="CK_FIXED_001",
        task_id="TASK_FIXED_001",
        task=task,
        step_executor=fake_executor,
        checkpoint_after_steps=3,
        model_id="mock-model",
        model_version="mock-version",
        prompt_version="c1-fixed-v1",
    )

    assert observed_steps == [1, 2, 3]
    assert len(checkpoint.execution_state.completed_steps) == 3
    assert checkpoint.metadata.input_tokens == 300
    assert checkpoint.metadata.output_tokens == 75
    assert checkpoint.metadata.model_digest == "a" * 64
    assert len(checkpoint.metadata.request_metrics) == 3
    assert checkpoint.metadata.request_metrics[0].counted_input_tokens == 95
    assert checkpoint.metadata.request_metrics[0].generation_input_tokens == 100
    assert checkpoint.metadata.request_metrics[0].preflight_latency_ms == 2.5
    assert len(checkpoint.metadata.request_attempts) == 6
    assert checkpoint.metadata.request_attempts[0].phase == "preflight"
    assert checkpoint.metadata.request_attempts[1].phase == "generation"
    assert load_checkpoint(path) == checkpoint


def test_c1_does_not_stop_early_on_complete_status(tmp_path):
    task, _, _ = make_inputs()
    agent = C1Agent(checkpoint_directory=tmp_path)
    observed_steps = []

    def fake_executor(received_task, previous_state, step_number):
        observed_steps.append(step_number)
        return StepExecution(
            state=ExecutionState(
                status=CheckpointStatus.COMPLETE,
                provisional_answer="A provisional answer",
                completed_steps=(f"Step {step_number} complete.",),
            ),
            input_tokens=10,
            output_tokens=5,
        )

    checkpoint, _ = agent.run_to_checkpoint(
        checkpoint_id="CK_FIXED_002",
        task_id="TASK_FIXED_002",
        task=task,
        step_executor=fake_executor,
        checkpoint_after_steps=2,
        model_id="mock-model",
    )

    assert observed_steps == [1, 2]
    assert checkpoint.execution_state.status == CheckpointStatus.COMPLETE


def test_c1_rejects_nonpositive_checkpoint_step_count(tmp_path):
    task, _, _ = make_inputs()
    agent = C1Agent(checkpoint_directory=tmp_path)

    import pytest

    with pytest.raises(ValueError, match="at least 1"):
        agent.run_to_checkpoint(
            checkpoint_id="CK_INVALID_001",
            task_id="TASK_INVALID_001",
            task=task,
            step_executor=lambda *_: None,
            checkpoint_after_steps=0,
            model_id="mock-model",
        )



def test_checkpoint_metadata_rejects_malformed_model_digest():
    import pytest

    with pytest.raises(ValueError, match="64-character lowercase SHA-256"):
        CheckpointMetadata(
            model_id="mock-model",
            model_digest="NOT_A_VALID_DIGEST",
            input_tokens=0,
            output_tokens=0,
        )
