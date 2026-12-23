"""Deterministic synthetic failure injection for offline protocol development."""
from __future__ import annotations

import uuid

from .models import AgentEvent, EventStatus, ExecutionState


def inject_failure(state: ExecutionState, scenario: str) -> ExecutionState:
    """Return a new state with one labelled synthetic failure; never mutate input."""
    events = list(state.events)
    agent_id = next(iter(state.agent_status), "agent_1")
    common = dict(event_id=uuid.uuid4().hex, task_id=state.task_id, run_id=state.run_id, agent_id=agent_id, step_index=state.current_step)

    if scenario == "tool_timeout":
        events.append(AgentEvent(**common, event_type="tool_call", status=EventStatus.FAILED, error_type="InjectedTimeout", tool_name="synthetic_tool"))
    elif scenario == "unknown_tool_outcome":
        events.append(AgentEvent(**common, event_type="tool_call", status=EventStatus.UNKNOWN, error_type="InjectedUnknownOutcome", tool_name="synthetic_tool", idempotent=False))
    elif scenario == "handoff_loss":
        events.append(AgentEvent(**common, event_type="handoff_validation", status=EventStatus.FAILED, error_type="MissingRequiredField"))
    elif scenario == "aggregation_error":
        events.append(AgentEvent(**{**common, "agent_id": "aggregator"}, event_type="aggregation_validation", status=EventStatus.FAILED, error_type="UnsupportedEvidenceReference"))
    elif scenario == "stalled_agent":
        for index in range(3):
            events.append(AgentEvent(**{**common, "event_id": uuid.uuid4().hex, "step_index": state.current_step + index}, event_type="agent_step", output_summary="No measurable progress."))
    elif scenario == "agent_disagreement":
        events.extend([
            AgentEvent(**{**common, "event_id": uuid.uuid4().hex, "agent_id": "agent_1"}, event_type="agent_output", claim_key="synthetic_status", claim_value="approved"),
            AgentEvent(**{**common, "event_id": uuid.uuid4().hex, "agent_id": "agent_2"}, event_type="agent_output", claim_key="synthetic_status", claim_value="rejected"),
        ])
    else:
        raise ValueError(f"Unknown failure scenario: {scenario}")
    return state.model_copy(update={"events": tuple(events)})
