"""Tests for the repeated C/D methodological runner; no model calls."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent.methodological_runner import (MethodologicalCDRunner, EXPECTED_EXECUTIONS, methodological_pilot_ollama_config)
from budget.guard import ConditionTokenBudget
from checkpoint.schema import (
    Checkpoint, CheckpointMetadata, CheckpointStatus, ExecutionState, TaskData,
    RequestMetricsRecord, RequestAttemptRecord,
)
from checkpoint.manager import save_checkpoint
from agent.live_authorization import APPROVAL_STATEMENT, EXPECTED_HASHES, EXPECTED_SCOPE, EXPECTED_PROTOCOL_VERSION
import json


def checkpoint():
    return Checkpoint(
        checkpoint_id="cp_task_1",
        task_id="task_1",
        task=TaskData(question="Synthetic question", success_criteria=("Answer.",)),
        execution_state=ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            completed_steps=("Initial C1 checkpoint step.",),
        ),
        metadata=CheckpointMetadata(
            model_id="qwen3.5:9b",
            model_digest="d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911",
            input_tokens=100,
            output_tokens=20,
            request_metrics=(RequestMetricsRecord(
                preflight_latency_ms=1.0,
                generation_latency_ms=2.0,
                generation_http_latency_ms=2.0,
                counted_input_tokens=100,
                generation_input_tokens=100,
                output_tokens=20,
            ),),
            request_attempts=(
                RequestAttemptRecord(
                    phase="preflight", status="succeeded", latency_ms=1.0,
                    request_bytes=1024,
                ),
                RequestAttemptRecord(
                    phase="generation", status="succeeded", latency_ms=2.0,
                    counted_input_tokens=100, counted_output_tokens=20,
                    request_bytes=1024,
                ),
            ),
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
            checkpoint_path=tmp_path / "not-created.json",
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


class FakeExecutor:
    model = "qwen3.5:9b"
    model_digest = "d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911"
    max_input_tokens_per_call = 3072
    max_output_tokens = 512
    max_preflight_request_bytes_per_call = 16384
    max_request_bytes_per_call = 16384
    supports_condition_token_budget = True

    def __init__(self, *, fail_on_call=False):
        self.condition_budget = None
        self.budget_stage = ""
        self.request_attempts = []
        self.fail_on_call = fail_on_call

    def __call__(self, task, previous_state, step_number):
        from agent.c1 import StepExecution
        if self.fail_on_call:
            raise RuntimeError("Injected arm failure before request dispatch.")
        reservation = self.condition_budget.reserve(input_tokens=10, output_tokens=5)
        self.condition_budget.record_usage(reservation, input_tokens=10, output_tokens=5)
        state = ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            completed_steps=previous_state.completed_steps + (f"step {step_number}",),
        )
        return StepExecution(state=state, input_tokens=10, output_tokens=5)


class FakeAggregator:
    model = "qwen3.5:9b"
    model_digest = "d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911"
    max_input_tokens_per_call = 3072
    max_output_tokens = 512
    max_preflight_request_bytes_per_call = 16384
    max_request_bytes_per_call = 16384
    supports_condition_token_budget = True

    def __init__(self):
        self.condition_budget = None
        self.budget_stage = ""
        self.request_attempts = []

    def __call__(self, checkpoint_value, agent_states):
        from agent.experiment_runner import AggregationResult
        reservation = self.condition_budget.reserve(input_tokens=10, output_tokens=5)
        self.condition_budget.record_usage(reservation, input_tokens=10, output_tokens=5)
        return AggregationResult(
            state=ExecutionState(
                status=CheckpointStatus.INCOMPLETE,
                completed_steps=checkpoint_value.execution_state.completed_steps + ("aggregate",),
            ),
            input_tokens=10,
            output_tokens=5,
        )


def test_mock_run_executes_six_scheduled_repetitions_with_shared_arm_pools(tmp_path):
    created_executors = []
    created_aggregators = []

    def executor_factory():
        instance = FakeExecutor()
        created_executors.append(instance)
        return instance

    def aggregator_factory():
        instance = FakeAggregator()
        created_aggregators.append(instance)
        return instance

    authorization_path = tmp_path / "authorization.json"
    authorization_payload = {
        "approved": True,
        "scope": EXPECTED_SCOPE,
        "protocol_version": EXPECTED_PROTOCOL_VERSION,
        "approved_by": "synthetic-test-only",
        "approved_at": "2026-12-24T12:00:00+05:30",
        "approval_statement": APPROVAL_STATEMENT,
        **EXPECTED_HASHES,
    }
    authorization_path.write_text(json.dumps(authorization_payload), encoding="utf-8")
    runner = MethodologicalCDRunner(
        executor_factory=executor_factory,
        aggregator_factory=aggregator_factory,
        authorization_path=authorization_path,
        evidence_directory=tmp_path,
    )
    c_budget, d_budget = runner.create_task_budgets()
    order = ("D2", "C1", "D1", "C3", "D3", "C2")
    checkpoint_value = checkpoint()
    checkpoint_path = save_checkpoint(checkpoint_value, tmp_path / "checkpoints")
    records = runner.run_task(
        checkpoint=checkpoint_value,
        checkpoint_path=checkpoint_path,
        execution_order=order,
        c_budget=c_budget,
        d_budget=d_budget,
    )

    assert [record.execution_label for record in records] == list(order)
    assert all(record.status == "completed" for record in records), [
        (record.execution_label, record.status, record.error) for record in records
    ]
    assert len(created_executors) == 12
    assert len(created_aggregators) == 3
    c_snapshot, d_snapshot = c_budget.snapshot(), d_budget.snapshot()
    assert c_snapshot["completed_calls"] == 12
    assert d_snapshot["completed_calls"] == 12
    assert c_snapshot["input_tokens_used"] == d_snapshot["input_tokens_used"] == 120
    assert c_snapshot["output_tokens_used"] == d_snapshot["output_tokens_used"] == 60
    evidence_files = sorted((tmp_path / "task_1").glob("*.json"))
    assert [path.stem for path in evidence_files] == sorted(order)
    assert checkpoint_path.is_file()
    assert checkpoint_path not in evidence_files


def test_methodological_config_uses_approved_equal_byte_limits_without_changing_other_defaults():
    from agent.ollama_config import OllamaConfig
    pilot = methodological_pilot_ollama_config()
    assert pilot.max_preflight_request_bytes_per_call == 16384
    assert pilot.max_request_bytes_per_call == 16384
    assert OllamaConfig().max_preflight_request_bytes_per_call == 15000


def test_authorization_rejects_unapproved_artifact(tmp_path):
    from agent.live_authorization import LiveInferenceAuthorization
    payload = {
        "approved": False,
        "scope": EXPECTED_SCOPE,
        "protocol_version": EXPECTED_PROTOCOL_VERSION,
        "approved_by": "synthetic-test-only",
        "approved_at": "2026-12-24T12:00:00+05:30",
        "approval_statement": APPROVAL_STATEMENT,
        **EXPECTED_HASHES,
    }
    path = tmp_path / "authorization.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(PermissionError, match="not explicitly approved"):
        LiveInferenceAuthorization.load(path)


def test_authorization_rejects_protocol_hash_mismatch(tmp_path):
    from agent.live_authorization import LiveInferenceAuthorization
    payload = {
        "approved": True,
        "scope": EXPECTED_SCOPE,
        "protocol_version": EXPECTED_PROTOCOL_VERSION,
        "approved_by": "synthetic-test-only",
        "approved_at": "2026-12-24T12:00:00+05:30",
        "approval_statement": APPROVAL_STATEMENT,
        **EXPECTED_HASHES,
    }
    payload["manifest_sha256"] = "0" * 64
    path = tmp_path / "authorization.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(PermissionError, match="manifest_sha256"):
        LiveInferenceAuthorization.load(path)


@pytest.mark.parametrize("failed_condition", ["C", "D"])
def test_failure_halts_only_the_affected_arm_for_remaining_repetitions(tmp_path, failed_condition):
    created = 0

    def executor_factory():
        nonlocal created
        created += 1
        should_fail = (failed_condition == "C" and created == 1) or (
            failed_condition == "D" and created == 2
        )
        return FakeExecutor(fail_on_call=should_fail)

    authorization_path = tmp_path / "authorization.json"
    authorization_payload = {
        "approved": True,
        "scope": EXPECTED_SCOPE,
        "protocol_version": EXPECTED_PROTOCOL_VERSION,
        "approved_by": "synthetic-test-only",
        "approved_at": "2026-12-24T12:00:00+05:30",
        "approval_statement": APPROVAL_STATEMENT,
        **EXPECTED_HASHES,
    }
    authorization_path.write_text(json.dumps(authorization_payload), encoding="utf-8")
    runner = MethodologicalCDRunner(
        executor_factory=executor_factory,
        aggregator_factory=FakeAggregator,
        authorization_path=authorization_path,
        evidence_directory=tmp_path / "evidence",
    )
    c_budget, d_budget = runner.create_task_budgets()
    order = ("C1", "D1", "C2", "D2", "C3", "D3")
    cp = checkpoint()
    cp_path = save_checkpoint(cp, tmp_path / "checkpoints")
    records = runner.run_task(
        checkpoint=cp,
        checkpoint_path=cp_path,
        execution_order=order,
        c_budget=c_budget,
        d_budget=d_budget,
    )
    by_label = {record.execution_label: record for record in records}
    assert by_label[f"{failed_condition}1"].status == "failed"
    for repetition in ("2", "3"):
        assert by_label[f"{failed_condition}{repetition}"].status == "halted"
    other_condition = "D" if failed_condition == "C" else "C"
    assert all(
        by_label[f"{other_condition}{repetition}"].status == "completed"
        for repetition in ("1", "2", "3")
    )
    affected_budget = c_budget if failed_condition == "C" else d_budget
    unaffected_budget = d_budget if failed_condition == "C" else c_budget
    assert affected_budget.snapshot()["halted"] is True
    assert unaffected_budget.snapshot()["halted"] is False
