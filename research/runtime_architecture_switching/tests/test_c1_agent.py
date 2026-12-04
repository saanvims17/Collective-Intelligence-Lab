"""Tests for the API-independent C1 checkpoint capture interface."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent import C1Agent  # noqa: E402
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
