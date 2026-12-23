"""Typed, observable-only records used by the RACE recovery pipeline."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FailureCategory(str, Enum):
    REASONING = "reasoning"
    COMMUNICATION = "communication"
    COORDINATION = "coordination"
    TOOL_EXECUTION = "tool_execution"
    PROGRESS = "progress"
    AGGREGATION = "aggregation"
    SCHEMA = "schema"


class RecoveryAction(str, Enum):
    CONTINUE = "continue"
    RETRY = "retry"
    ROLLBACK = "rollback"
    REASSIGN = "reassign"
    REPLAN = "replan"
    ARCHITECTURE_SWITCH = "architecture_switch"
    REAGGREGATE = "reaggregate"
    STOP = "stop"


class EventStatus(str, Enum):
    OK = "ok"
    FAILED = "failed"
    UNKNOWN = "unknown"


class AgentEvent(StrictModel):
    event_id: str
    task_id: str
    run_id: str
    agent_id: str
    step_index: int = Field(ge=0)
    event_type: str
    status: EventStatus = EventStatus.OK
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    tool_name: str | None = None
    error_type: str | None = None
    input_summary: str | None = None
    output_summary: str | None = None
    cited_evidence_ids: tuple[str, ...] = ()
    known_evidence_ids: tuple[str, ...] = ()
    claim_key: str | None = None
    claim_value: str | None = None
    idempotent: bool | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class CheckpointRef(StrictModel):
    checkpoint_id: str
    event_index: int = Field(ge=0)
    state_hash: str


class ExecutionState(StrictModel):
    task_id: str
    run_id: str
    current_step: int = Field(default=0, ge=0)
    agent_status: dict[str, str] = Field(default_factory=dict)
    completed_subtasks: tuple[str, ...] = ()
    pending_subtasks: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    checkpoints: tuple[CheckpointRef, ...] = ()
    events: tuple[AgentEvent, ...] = ()
    resource_tokens_remaining: int | None = Field(default=None, ge=0)
    resource_calls_remaining: int | None = Field(default=None, ge=0)


class FailureSignal(StrictModel):
    failure_id: str
    task_id: str
    run_id: str
    category: FailureCategory
    event_id: str
    confirmed: bool
    severity: str
    detector: str
    description: str
    affected_agents: tuple[str, ...] = ()
    evidence: tuple[str, ...] = ()


class FailureDiagnosis(StrictModel):
    failure_id: str
    category: FailureCategory
    root_agent_id: str | None = None
    affected_agents: tuple[str, ...] = ()
    severity: str
    rationale: str
    safe_actions: tuple[RecoveryAction, ...]


class RecoveryPlan(StrictModel):
    plan_id: str
    task_id: str
    run_id: str
    failure_id: str
    actions: tuple[RecoveryAction, ...]
    rationale: str
    requires_external_state_check: bool = False
    stop_if_unverified: bool = True


class RecoveryStepResult(StrictModel):
    action: RecoveryAction
    succeeded: bool
    verified: bool
    detail: str
    event_id: str | None = None


class TaskRecord(StrictModel):
    task_id: str
    question: str
    evidence: tuple[dict[str, str], ...] = ()
    success_criteria: tuple[str, ...] = ()
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvaluationLabel(StrictModel):
    """Evaluator-only fields. Never serialize this object into agent prompts."""
    task_id: str
    gold_answer: str | None = None
    expected_tool_state: dict[str, Any] = Field(default_factory=dict)
    expected_failure_categories: tuple[FailureCategory, ...] = ()
