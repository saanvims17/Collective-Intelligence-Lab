from race_recovery.detector import detect_failures
from race_recovery.models import AgentEvent, EventStatus, ExecutionState


def ev(event_id, agent="a1", **kwargs):
    base = dict(event_id=event_id, task_id="t1", run_id="r1", agent_id=agent, step_index=0, event_type="tool_call")
    base.update(kwargs)
    return AgentEvent(**base)


def test_failed_tool_call_is_confirmed_failure():
    state = ExecutionState(task_id="t1", run_id="r1", events=(ev("e1", status=EventStatus.FAILED, error_type="TimeoutError"),))
    signals = detect_failures(state)
    assert len(signals) == 1 and signals[0].confirmed
    assert signals[0].category.value == "tool_execution"


def test_unknown_tool_outcome_is_not_confirmed():
    state = ExecutionState(task_id="t1", run_id="r1", events=(ev("e1", status=EventStatus.UNKNOWN),))
    assert not detect_failures(state)[0].confirmed


def test_invalid_evidence_reference_is_detected():
    state = ExecutionState(task_id="t1", run_id="r1", events=(ev("e1", event_type="agent_output", cited_evidence_ids=("S9",), known_evidence_ids=("S1",)),))
    assert detect_failures(state)[0].detector == "evidence_reference"


def test_repeated_outputs_are_anomalies_not_confirmed_failures():
    events = tuple(ev(f"e{i}", event_type="agent_step", output_summary="same result") for i in range(3))
    signals = detect_failures(ExecutionState(task_id="t1", run_id="r1", events=events))
    progress = [s for s in signals if s.category.value == "progress"]
    assert len(progress) == 1 and not progress[0].confirmed


def test_disagreement_is_not_automatically_confirmed_failure():
    events = (
        ev("e1", agent="a1", event_type="agent_output", claim_key="status", claim_value="approved"),
        ev("e2", agent="a2", event_type="agent_output", claim_key="status", claim_value="denied"),
    )
    signals = detect_failures(ExecutionState(task_id="t1", run_id="r1", events=events))
    conflict = [s for s in signals if s.category.value == "coordination"]
    assert len(conflict) == 1 and not conflict[0].confirmed
