"""Offline smoke validation; does not import or contact Ollama."""
from race_recovery.detector import detect_failures
from race_recovery.diagnosis import diagnose
from race_recovery.failure_injection import inject_failure
from race_recovery.models import ExecutionState
from race_recovery.policy import select_recovery_plan


def main():
    state = ExecutionState(task_id="offline-task", run_id="offline-run")
    injected = inject_failure(state, "tool_timeout")
    signals = detect_failures(injected)
    assert len(signals) == 1
    diagnosis = diagnose(signals[0])
    plan = select_recovery_plan(diagnosis, injected)
    assert plan.actions
    print("OFFLINE_VALIDATION_OK")
    print({"signals": len(signals), "category": signals[0].category.value, "plan": [action.value for action in plan.actions]})


if __name__ == "__main__":
    main()
