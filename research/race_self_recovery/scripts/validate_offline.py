"""Offline smoke validation; does not import or contact Ollama."""
from race_recovery.detector import detect_failures
from race_recovery.diagnosis import diagnose
from race_recovery.failure_injection import inject_failure
from race_recovery.models import ExecutionState
from race_recovery.models import RecoveryAction
from race_recovery.policy import select_recovery_plan_with_reconciliation


def main():
    state = ExecutionState(task_id="offline-task", run_id="offline-run")
    injected = inject_failure(state, "tool_timeout")
    signals = detect_failures(injected)
    assert len(signals) == 1
    diagnosis = diagnose(signals[0])
    # A tool timeout is ambiguous: without dispatch-matched reconciliation
    # evidence, the runtime policy must fail closed rather than reassign/continue.
    plan = select_recovery_plan_with_reconciliation(
        diagnosis, injected, reconciliation_status=None
    )
    assert plan.actions == (RecoveryAction.STOP,)
    print("OFFLINE_VALIDATION_OK")
    print({"signals": len(signals), "category": signals[0].category.value, "plan": [action.value for action in plan.actions]})


if __name__ == "__main__":
    main()
