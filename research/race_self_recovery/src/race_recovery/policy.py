"""Auditable deterministic policy for selecting recovery workflows."""
from uuid import uuid4

from .models import ExecutionState, FailureDiagnosis, RecoveryAction, RecoveryPlan


def select_recovery_plan(diagnosis: FailureDiagnosis, state: ExecutionState, *, retry_is_idempotent: bool = False) -> RecoveryPlan:
    allowed = set(diagnosis.safe_actions)
    external_check = diagnosis.category.value == "tool_execution"

    if state.resource_tokens_remaining == 0 or state.resource_calls_remaining == 0:
        actions = (RecoveryAction.STOP,)
    elif diagnosis.category.value == "tool_execution":
        if retry_is_idempotent and RecoveryAction.RETRY in allowed:
            actions = (RecoveryAction.RETRY, RecoveryAction.CONTINUE)
        elif RecoveryAction.REASSIGN in allowed:
            actions = (RecoveryAction.REASSIGN, RecoveryAction.CONTINUE)
        else:
            actions = (RecoveryAction.STOP,)
    elif diagnosis.category.value == "schema":
        actions = (RecoveryAction.REPLAN, RecoveryAction.CONTINUE)
    elif diagnosis.category.value in {"communication", "progress"}:
        actions = ((RecoveryAction.ROLLBACK, RecoveryAction.REPLAN, RecoveryAction.CONTINUE)
                   if state.checkpoints else (RecoveryAction.REPLAN, RecoveryAction.CONTINUE))
    elif diagnosis.category.value in {"coordination", "aggregation"}:
        actions = (RecoveryAction.REAGGREGATE, RecoveryAction.CONTINUE)
    elif diagnosis.category.value == "reasoning":
        actions = ((RecoveryAction.ARCHITECTURE_SWITCH, RecoveryAction.CONTINUE)
                   if len(state.agent_status) >= 2 and RecoveryAction.ARCHITECTURE_SWITCH in allowed
                   else (RecoveryAction.REASSIGN, RecoveryAction.REPLAN, RecoveryAction.CONTINUE))
    else:
        actions = (RecoveryAction.REPLAN, RecoveryAction.CONTINUE)

    if any(a not in allowed and a != RecoveryAction.CONTINUE for a in actions):
        actions = (RecoveryAction.STOP,)
    if diagnosis.severity == "critical":
        actions = (RecoveryAction.STOP,)

    return RecoveryPlan(
        plan_id=uuid4().hex, task_id=state.task_id, run_id=state.run_id,
        failure_id=diagnosis.failure_id, actions=actions,
        rationale=diagnosis.rationale, requires_external_state_check=external_check,
        stop_if_unverified=True,
    )
