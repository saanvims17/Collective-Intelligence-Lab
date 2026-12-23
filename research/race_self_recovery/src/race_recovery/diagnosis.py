"""Deterministic first-pass failure diagnosis."""
from .models import FailureDiagnosis, FailureSignal, RecoveryAction


def diagnose(signal: FailureSignal) -> FailureDiagnosis:
    category = signal.category.value
    if category == "tool_execution":
        actions = (RecoveryAction.RETRY, RecoveryAction.REASSIGN, RecoveryAction.STOP)
        rationale = "Check external tool state first; retry only when safe and idempotent."
    elif category == "schema":
        actions = (RecoveryAction.REPLAN, RecoveryAction.REASSIGN, RecoveryAction.STOP)
        rationale = "The structured response is invalid; regenerate or reassign under the required schema."
    elif category == "communication":
        actions = (RecoveryAction.ROLLBACK, RecoveryAction.REPLAN, RecoveryAction.STOP)
        rationale = "Restore or reconstruct missing handoff state before downstream execution."
    elif category == "coordination":
        actions = (RecoveryAction.REAGGREGATE, RecoveryAction.REASSIGN, RecoveryAction.STOP)
        rationale = "Resolve conflicting claims using evidence and independent verification."
    elif category == "progress":
        actions = (RecoveryAction.REPLAN, RecoveryAction.ROLLBACK, RecoveryAction.STOP)
        rationale = "Repeated observable output suggests stagnation; replan or resume from a verified checkpoint."
    elif category == "aggregation":
        actions = (RecoveryAction.REAGGREGATE, RecoveryAction.REPLAN, RecoveryAction.STOP)
        rationale = "Validate evidence references and rebuild synthesis from verified outputs."
    else:
        actions = (RecoveryAction.REPLAN, RecoveryAction.REASSIGN, RecoveryAction.ARCHITECTURE_SWITCH, RecoveryAction.STOP)
        rationale = "Reassess the failed reasoning step, delegate independently or escalate the execution architecture."
    if not signal.confirmed:
        actions = tuple(a for a in actions if a != RecoveryAction.RETRY)
    return FailureDiagnosis(
        failure_id=signal.failure_id, category=signal.category,
        root_agent_id=signal.affected_agents[0] if signal.affected_agents else None,
        affected_agents=signal.affected_agents, severity=signal.severity,
        rationale=rationale, safe_actions=actions,
    )
