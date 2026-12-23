"""Preflight provenance tests for local-Qwen runtime-switching experiments."""

import pytest

from agent.c1 import StepExecution
from agent.experiment_runner import AggregationResult, FourConditionRunner
from checkpoint.schema import (
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)


MODEL = "qwen3.5:9b"


class LocalExecutor:
    supports_condition_token_budget = True
    max_input_tokens_per_call = 3072
    max_output_tokens = 512
    max_request_bytes_per_call = 16384

    def __init__(self, model=MODEL):
        self.model = model
        self.condition_budget = None
        self.budget_stage = "unassigned"
        self.calls = 0

    def __call__(self, task, previous_state, step_number):
        self.calls += 1
        return StepExecution(
            state=previous_state,
            input_tokens=1,
            output_tokens=1,
        )


class LocalAggregator:
    supports_condition_token_budget = True
    max_input_tokens_per_call = 3072
    max_output_tokens = 512
    max_request_bytes_per_call = 16384

    def __init__(self, model=MODEL):
        self.model = model
        self.condition_budget = None
        self.calls = 0

    def __call__(self, checkpoint, agent_states):
        self.calls += 1
        return AggregationResult(
            state=agent_states[0],
            input_tokens=1,
            output_tokens=1,
        )


def make_checkpoint(model=MODEL):
    task = TaskData(
        question="Where was the event held?",
        evidence=(Evidence(source_id="S1", content="It was held in Mysuru."),),
        success_criteria=("Identify the location.",),
    )
    return Checkpoint(
        checkpoint_id="qwen_provenance_test",
        task_id="qwen_provenance_task",
        task=task,
        execution_state=ExecutionState(status=CheckpointStatus.INCOMPLETE),
        metadata=CheckpointMetadata(
            model_id=model,
            input_tokens=0,
            output_tokens=0,
        ),
    )


def make_runner(factory_model=MODEL, aggregator_model=MODEL):
    aggregator = LocalAggregator(model=aggregator_model)
    runner = FourConditionRunner(
        executor_factory=lambda: LocalExecutor(model=factory_model),
        aggregator=aggregator,
        post_checkpoint_steps=1,
    )
    return runner, aggregator


def test_local_qwen_runner_rejects_checkpoint_model_mismatch_before_inference():
    runner, aggregator = make_runner()
    original = LocalExecutor()

    with pytest.raises(
        ValueError,
        match="Local-Qwen model provenance mismatch",
    ):
        runner.run(
            checkpoint=make_checkpoint(model="qwen3.5:8b"),
            original_executor=original,
        )

    assert original.calls == 0
    assert aggregator.calls == 0
    assert all(executor.calls == 0 for _, executor in runner._created_executors)


def test_local_qwen_runner_rejects_original_executor_model_mismatch_before_inference():
    runner, aggregator = make_runner()
    original = LocalExecutor(model="qwen3.5:8b")

    with pytest.raises(
        ValueError,
        match=r"A='qwen3.5:8b'",
    ):
        runner.run(
            checkpoint=make_checkpoint(),
            original_executor=original,
        )

    assert original.calls == 0
    assert aggregator.calls == 0
    assert all(executor.calls == 0 for _, executor in runner._created_executors)


def test_local_qwen_runner_rejects_aggregator_model_mismatch_before_inference():
    runner, aggregator = make_runner(aggregator_model="qwen3.5:8b")
    original = LocalExecutor()

    with pytest.raises(
        ValueError,
        match=r"D_aggregator='qwen3.5:8b'",
    ):
        runner.run(
            checkpoint=make_checkpoint(),
            original_executor=original,
        )

    assert original.calls == 0
    assert aggregator.calls == 0
    assert all(executor.calls == 0 for _, executor in runner._created_executors)
