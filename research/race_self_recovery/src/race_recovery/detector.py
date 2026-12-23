"""Deterministic baseline detectors; some signals are anomalies, not confirmed failures."""
from __future__ import annotations

import hashlib
import re
from collections import defaultdict

from .models import AgentEvent, EventStatus, ExecutionState, FailureCategory, FailureSignal


def _failure_id(event: AgentEvent, detector: str) -> str:
    raw = f"{event.run_id}:{event.event_id}:{detector}".encode()
    return hashlib.sha256(raw).hexdigest()[:16]


def detect_failures(state: ExecutionState, *, no_progress_threshold: int = 3) -> tuple[FailureSignal, ...]:
    if no_progress_threshold < 2:
        raise ValueError("no_progress_threshold must be at least 2")
    signals: list[FailureSignal] = []
    for event in state.events:
        if event.event_type == "tool_call" and event.status in {EventStatus.FAILED, EventStatus.UNKNOWN}:
            uncertain = event.status == EventStatus.UNKNOWN
            signals.append(FailureSignal(
                failure_id=_failure_id(event, "tool_status"), task_id=event.task_id, run_id=event.run_id,
                category=FailureCategory.TOOL_EXECUTION, event_id=event.event_id, confirmed=not uncertain,
                severity="high" if not uncertain else "medium", detector="tool_status",
                description="Tool call failed." if not uncertain else "Tool outcome is unknown; external state must be checked.",
                affected_agents=(event.agent_id,), evidence=(event.error_type or event.status.value,),
            ))
        mappings = {
            "schema_validation": (FailureCategory.SCHEMA, "schema_validation", "Structured output failed schema validation."),
            "handoff_validation": (FailureCategory.COMMUNICATION, "handoff_validation", "Agent handoff failed validation."),
            "aggregation_validation": (FailureCategory.AGGREGATION, "aggregation_validation", "Aggregator output failed validation."),
            "agent_call": (FailureCategory.REASONING, "agent_call", "Agent execution call failed."),
        }
        if event.event_type in mappings and event.status == EventStatus.FAILED:
            category, detector, description = mappings[event.event_type]
            signals.append(FailureSignal(
                failure_id=_failure_id(event, detector), task_id=event.task_id, run_id=event.run_id,
                category=category, event_id=event.event_id, confirmed=True,
                severity="high" if category in {FailureCategory.AGGREGATION, FailureCategory.REASONING} else "medium",
                detector=detector, description=description, affected_agents=(event.agent_id,),
                evidence=(event.error_type or "unspecified_error",),
            ))
        if event.event_type == "agent_output" and (event.known_evidence_ids or event.cited_evidence_ids):
            unknown = sorted(set(event.cited_evidence_ids) - set(event.known_evidence_ids))
            if unknown:
                signals.append(FailureSignal(
                    failure_id=_failure_id(event, "evidence_reference"), task_id=event.task_id, run_id=event.run_id,
                    category=FailureCategory.AGGREGATION, event_id=event.event_id, confirmed=True,
                    severity="high", detector="evidence_reference",
                    description="Output cites evidence identifiers unavailable in the task state.",
                    affected_agents=(event.agent_id,), evidence=tuple(unknown),
                ))

    by_agent: dict[str, list[AgentEvent]] = defaultdict(list)
    for event in state.events:
        if event.event_type == "agent_step" and event.output_summary:
            by_agent[event.agent_id].append(event)
    for agent_id, agent_events in by_agent.items():
        consecutive, previous = 0, None
        for event in agent_events:
            signature = re.sub(r"\s+", " ", event.output_summary or "").strip().lower()
            if signature and signature == previous:
                consecutive += 1
            else:
                consecutive, previous = 1, signature
            if consecutive == no_progress_threshold:
                signals.append(FailureSignal(
                    failure_id=_failure_id(event, "repeated_output"), task_id=event.task_id, run_id=event.run_id,
                    category=FailureCategory.PROGRESS, event_id=event.event_id, confirmed=False,
                    severity="medium", detector="repeated_output",
                    description=f"Agent {agent_id} repeated the same observable output {consecutive} times.",
                    affected_agents=(agent_id,), evidence=(signature[:160],),
                ))
                break

    claims: dict[str, list[AgentEvent]] = defaultdict(list)
    for event in state.events:
        if event.event_type == "agent_output" and event.claim_key and event.claim_value is not None:
            claims[event.claim_key].append(event)
    for claim_key, claim_events in claims.items():
        values = {item.claim_value for item in claim_events}
        agents = tuple(sorted({item.agent_id for item in claim_events}))
        if len(values) > 1 and len(agents) > 1:
            event = claim_events[-1]
            signals.append(FailureSignal(
                failure_id=_failure_id(event, "claim_conflict"), task_id=event.task_id, run_id=event.run_id,
                category=FailureCategory.COORDINATION, event_id=event.event_id, confirmed=False,
                severity="medium", detector="claim_conflict",
                description=f"Agents disagree on structured claim '{claim_key}'.",
                affected_agents=agents, evidence=tuple(sorted(str(v) for v in values)),
            ))
    return tuple(signals)
