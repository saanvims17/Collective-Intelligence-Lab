from race_recovery.detector import detect_failures
from race_recovery.failure_injection import inject_failure
from race_recovery.models import ExecutionState


def test_injected_tool_timeout_is_detected():
    state = ExecutionState(task_id="t1", run_id="r1")
    changed = inject_failure(state, "tool_timeout")
    signals = detect_failures(changed)
    assert len(signals) == 1 and signals[0].category.value == "tool_execution"


def test_injection_does_not_mutate_original_state():
    state = ExecutionState(task_id="t1", run_id="r1")
    changed = inject_failure(state, "handoff_loss")
    assert not state.events and len(changed.events) == 1


def test_stall_injection_creates_progress_anomaly():
    state = ExecutionState(task_id="t1", run_id="r1")
    signals = detect_failures(inject_failure(state, "stalled_agent"))
    assert any(signal.category.value == "progress" for signal in signals)


def test_aggregation_failure_is_detected():
    state = ExecutionState(task_id="t1", run_id="r1")
    signals = detect_failures(inject_failure(state, "aggregation_error"))
    assert any(signal.category.value == "aggregation" for signal in signals)
