"""Tests for the repeated C/D methodological runner; no model calls."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent.methodological_runner import MethodologicalCDRunner, EXPECTED_EXECUTIONS
from budget.guard import ConditionTokenBudget
from checkpoint.schema import (
    Checkpoint, CheckpointMetadata, CheckpointStatus, ExecutionState, TaskData,
)


def checkpoint():
    return Checkpoint(
        checkpoint_id="cp_task_1",
        task_id="task_1",
        task=TaskData(question="Synthetic question", success_criteria=("Answer.",)),
        execution_state=ExecutionState(status=CheckpointStatus.INCOMPLETE),
        metadata=CheckpointMetadata(
            model_id="qwen3.5:9b",
            model_digest="d" * 64,
            input_tokens=100,
            output_tokens=20,
        ),
    )


def test_live_inference_is_disabled_by_default(tmp_path):
    runner = MethodologicalCDRunner(
        executor_factory=lambda: pytest.fail("executor must not be created"),
        aggregator_factory=lambda: pytest.fail("aggregator must not be created"),
        evidence_directory=tmp_path,
    )
    c_budget, d_budget = runner.create_task_budgets()
    with pytest.raises(PermissionError, match="disabled"):
        runner.run_task(
            checkpoint=checkpoint(),
            execution_order=EXPECTED_EXECUTIONS,
            c_budget=c_budget,
            d_budget=d_budget,
        )
    assert not list(tmp_path.rglob("*.json"))


def test_schedule_validation_requires_all_six_labels():
    with pytest.raises(ValueError, match="C1-C3 and D1-D3"):
        MethodologicalCDRunner._validate_schedule(("C1", "C2"))


def test_task_budgets_are_separate_and_match_approved_ceilings():
    c_budget, d_budget = MethodologicalCDRunner.create_task_budgets()
    c, d = c_budget.snapshot(), d_budget.snapshot()
    assert c["condition"] == "C"
    assert d["condition"] == "D"
    assert c["input_token_limit"] == d["input_token_limit"] == 12288
    assert c["output_token_limit"] == d["output_token_limit"] == 2048
    assert c_budget is not d_budget
