from race_recovery.diagnosis import diagnose
from race_recovery.models import CheckpointRef, ExecutionState, FailureCategory, FailureSignal, RecoveryAction
from race_recovery.policy import select_recovery_plan


def signal(category, confirmed=True, severity="medium"):
    return FailureSignal(failure_id="f1", task_id="t1", run_id="r1", category=category, event_id="e1", confirmed=confirmed, severity=severity, detector="test", description="test", affected_agents=("a1",))


def test_tool_timeout_does_not_retry_without_idempotency():
    plan = select_recovery_plan(diagnose(signal(FailureCategory.TOOL_EXECUTION)), ExecutionState(task_id="t1", run_id="r1"))
    assert RecoveryAction.RETRY not in plan.actions and plan.requires_external_state_check


def test_idempotent_tool_failure_can_retry_after_external_check():
    plan = select_recovery_plan(diagnose(signal(FailureCategory.TOOL_EXECUTION)), ExecutionState(task_id="t1", run_id="r1"), retry_is_idempotent=True)
    assert plan.actions[0] == RecoveryAction.RETRY and plan.requires_external_state_check


def test_progress_failure_uses_checkpoint_when_available():
    diagnosis = diagnose(signal(FailureCategory.PROGRESS, confirmed=False))
    state = ExecutionState(task_id="t1", run_id="r1", checkpoints=(CheckpointRef(checkpoint_id="c1", event_index=2, state_hash="a"*64),))
    assert select_recovery_plan(diagnosis, state).actions[0] == RecoveryAction.ROLLBACK


def test_critical_failure_stops():
    plan = select_recovery_plan(diagnose(signal(FailureCategory.REASONING, severity="critical")), ExecutionState(task_id="t1", run_id="r1"))
    assert plan.actions == (RecoveryAction.STOP,)


def test_verified_reconciliation_allows_continue_without_repeating_mutation():
    from race_recovery.policy import select_recovery_plan_with_reconciliation

    diagnosis = diagnose(signal(FailureCategory.TOOL_EXECUTION))
    state = ExecutionState(task_id="t1", run_id="r1")
    plan = select_recovery_plan_with_reconciliation(
        diagnosis, state, retry_is_idempotent=True,
        reconciliation_status="verified",
    )
    assert plan.actions == (RecoveryAction.CONTINUE,)
    assert "do not repeat the mutation" in plan.rationale


def test_not_verified_reconciliation_forces_stop_even_if_retry_was_allowed():
    from race_recovery.policy import select_recovery_plan_with_reconciliation

    diagnosis = diagnose(signal(FailureCategory.TOOL_EXECUTION))
    state = ExecutionState(task_id="t1", run_id="r1")
    plan = select_recovery_plan_with_reconciliation(
        diagnosis, state, retry_is_idempotent=True,
        reconciliation_status="not_verified",
    )
    assert plan.actions == (RecoveryAction.STOP,)


def test_inconclusive_reconciliation_forces_stop_even_if_reassignment_was_allowed():
    from race_recovery.policy import select_recovery_plan_with_reconciliation

    diagnosis = diagnose(signal(FailureCategory.TOOL_EXECUTION))
    state = ExecutionState(task_id="t1", run_id="r1")
    plan = select_recovery_plan_with_reconciliation(
        diagnosis, state, reconciliation_status="inconclusive",
    )
    assert plan.actions == (RecoveryAction.STOP,)


def test_unknown_reconciliation_status_fails_closed():
    from race_recovery.policy import select_recovery_plan_with_reconciliation

    diagnosis = diagnose(signal(FailureCategory.TOOL_EXECUTION))
    state = ExecutionState(task_id="t1", run_id="r1")
    plan = select_recovery_plan_with_reconciliation(
        diagnosis, state, reconciliation_status="unexpected",
    )
    assert plan.actions == (RecoveryAction.STOP,)


def test_missing_reconciliation_evidence_stops_tool_execution_recovery():
    from race_recovery.policy import select_recovery_plan_with_reconciliation

    diagnosis = diagnose(signal(FailureCategory.TOOL_EXECUTION))
    state = ExecutionState(task_id="t1", run_id="r1")
    actual = select_recovery_plan_with_reconciliation(
        diagnosis, state, reconciliation_status=None,
    )
    assert actual.actions == (RecoveryAction.STOP,)
    assert "No dispatch-matched reconciliation evidence" in actual.rationale


def test_missing_reconciliation_evidence_does_not_change_non_tool_recovery():
    from race_recovery.policy import select_recovery_plan_with_reconciliation

    diagnosis = diagnose(signal(FailureCategory.SCHEMA))
    state = ExecutionState(task_id="t1", run_id="r1")
    original = select_recovery_plan(diagnosis, state)
    actual = select_recovery_plan_with_reconciliation(
        diagnosis, state, reconciliation_status=None,
    )
    assert actual.actions == original.actions
