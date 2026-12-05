"""Offline tests for the MuSiQue-to-C1 checkpoint boundary."""

import json
import sys

import pytest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent import C1Agent, StepExecution  # noqa: E402
from benchmark.musique import parse_musique_record  # noqa: E402
from benchmark.musique_checkpoint import (  # noqa: E402
    run_musique_example_to_checkpoint,
)
from checkpoint.manager import load_checkpoint  # noqa: E402
from persistence.experiment_ledger import ExperimentLedger  # noqa: E402
from checkpoint.schema import (  # noqa: E402
    CheckpointStatus,
    ExecutionState,
    TaskData,
)


def make_record():
    return {
        "id": "2hop__integration__0001",
        "question": "Which city is associated with the described person?",
        "answer": "EVALUATOR_GOLD_SENTINEL",
        "answer_aliases": [
            "EVALUATOR_GOLD_SENTINEL",
            "EVALUATOR_ALIAS_SENTINEL",
        ],
        "answerable": True,
        "paragraphs": [
            {
                "idx": 0,
                "title": "Person",
                "paragraph_text": "The person was born in Example City.",
                "is_supporting": True,
            },
            {
                "idx": 1,
                "title": "Distractor",
                "paragraph_text": "An unrelated candidate passage.",
                "is_supporting": False,
            },
        ],
        "question_decomposition": [
            {
                "id": "hop1",
                "question": "Where was the person born?",
                "answer": "Example City",
                "paragraph_support_idx": 0,
            }
        ],
    }


def test_musique_example_runs_fixed_step_c1_and_persists_agent_view_only(tmp_path):
    example = parse_musique_record(make_record())
    c1_agent = C1Agent(checkpoint_directory=tmp_path)
    observed_tasks = []
    observed_steps = []

    def mock_step_executor(task, previous_state, step_number):
        assert isinstance(task, TaskData)
        observed_tasks.append(task)
        observed_steps.append(step_number)
        return StepExecution(
            state=ExecutionState(
                status=CheckpointStatus.INCOMPLETE,
                completed_steps=previous_state.completed_steps
                + (f"Mock step {step_number} completed.",),
                provisional_answer=f"Mock provisional response {step_number}",
                remaining_tasks=("Continue evidence review.",),
                observable_history=previous_state.observable_history
                + (f"Offline mock execution {step_number}.",),
            ),
            input_tokens=0,
            output_tokens=0,
        )

    checkpoint, saved_path = run_musique_example_to_checkpoint(
        example,
        c1_agent=c1_agent,
        step_executor=mock_step_executor,
        checkpoint_id="CK_MUSIQUE_OFFLINE_001",
        checkpoint_after_steps=2,
        model_id="offline-mock",
        model_version="test",
        prompt_version="musique-offline-v1",
    )

    assert observed_steps == [1, 2]
    assert len(observed_tasks) == 2
    assert all(task == example.agent_task for task in observed_tasks)
    assert checkpoint.task_id == example.task_id
    assert checkpoint.task == example.agent_task
    assert len(checkpoint.task.evidence) == 2
    assert [item.source_id for item in checkpoint.task.evidence] == ["P0", "P1"]
    assert len(checkpoint.execution_state.completed_steps) == 2

    persisted = load_checkpoint(saved_path)
    assert persisted == checkpoint
    assert saved_path == tmp_path / "CK_MUSIQUE_OFFLINE_001.json"

    serialized_checkpoint = json.dumps(
        checkpoint.model_dump(mode="json"),
        ensure_ascii=False,
    )
    for forbidden in (
        "EVALUATOR_GOLD_SENTINEL",
        "EVALUATOR_ALIAS_SENTINEL",
        "answer_aliases",
        "is_supporting",
        "question_decomposition",
        "paragraph_support_idx",
        "supporting_paragraph_indices",
        "supporting_paragraph_ids",
    ):
        assert forbidden not in serialized_checkpoint


def test_checkpoint_generation_does_not_mutate_evaluator_record(tmp_path):
    example = parse_musique_record(make_record())
    evaluator_before = example.evaluation_only

    def mock_step_executor(task, previous_state, step_number):
        return StepExecution(
            state=ExecutionState(
                status=CheckpointStatus.INCOMPLETE,
                completed_steps=(f"Step {step_number}.",),
            )
        )

    run_musique_example_to_checkpoint(
        example,
        c1_agent=C1Agent(checkpoint_directory=tmp_path),
        step_executor=mock_step_executor,
        checkpoint_id="CK_MUSIQUE_OFFLINE_002",
        checkpoint_after_steps=1,
        model_id="offline-mock",
    )

    assert example.evaluation_only == evaluator_before
    assert example.evaluation_only.gold_answer == "EVALUATOR_GOLD_SENTINEL"
    assert example.evaluation_only.answer_aliases == (
        "EVALUATOR_GOLD_SENTINEL",
        "EVALUATOR_ALIAS_SENTINEL",
    )



def test_initial_failure_bridge_preserves_evaluator_isolation(tmp_path):
    example = parse_musique_record(make_record())
    ledger = ExperimentLedger(tmp_path / "experiments.sqlite3")

    def failing_executor(task, previous_state, step_number):
        assert task == example.agent_task
        raise RuntimeError("offline C1 failure")

    failing_executor.request_attempts = []

    with pytest.raises(RuntimeError, match="offline C1 failure"):
        run_musique_example_to_checkpoint(
            example,
            c1_agent=C1Agent(checkpoint_directory=tmp_path / "checkpoints"),
            step_executor=failing_executor,
            checkpoint_id="CK_MUSIQUE_FAILURE",
            checkpoint_after_steps=1,
            model_id="offline-mock",
            failure_ledger=ledger,
            run_id="RUN_MUSIQUE_FAILURE",
        )

    failure = ledger.get_initial_execution_failure("RUN_MUSIQUE_FAILURE")
    assert failure is not None
    assert failure["task_id"] == example.task_id
    serialized_failure = json.dumps(failure, ensure_ascii=False)
    for forbidden in (
        "EVALUATOR_GOLD_SENTINEL",
        "EVALUATOR_ALIAS_SENTINEL",
        "answer_aliases",
        "question_decomposition",
        "supporting_paragraph_indices",
    ):
        assert forbidden not in serialized_failure
