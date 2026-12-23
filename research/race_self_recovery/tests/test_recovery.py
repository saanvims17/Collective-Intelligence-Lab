from race_recovery.models import ExecutionState, RecoveryAction, RecoveryPlan
from race_recovery.recovery import execute_recovery_plan


class FakeAdapter:
    def check_external_state(self, state): return True
    def retry(self, state): return state, "retried"
    def rollback(self, state): return state, "rolled back"
    def reassign(self, state): return state, "reassigned"
    def replan(self, state): return state, "replanned"
    def architecture_switch(self, state): return state, "switched"
    def reaggregate(self, state): return state, "reaggregated"
    def verify(self, state): return True


def test_recovery_plan_executes_and_verifies():
    state = ExecutionState(task_id="t1", run_id="r1")
    plan = RecoveryPlan(plan_id="p1", task_id="t1", run_id="r1", failure_id="f1", actions=(RecoveryAction.REPLAN, RecoveryAction.CONTINUE), rationale="test")
    _, steps, success = execute_recovery_plan(plan, state, FakeAdapter())
    assert success and steps[-1].verified


def test_unknown_tool_state_blocks_recovery():
    class Uncertain(FakeAdapter):
        def check_external_state(self, state): return False
    state = ExecutionState(task_id="t1", run_id="r1")
    plan = RecoveryPlan(plan_id="p1", task_id="t1", run_id="r1", failure_id="f1", actions=(RecoveryAction.RETRY,), rationale="test", requires_external_state_check=True)
    _, steps, success = execute_recovery_plan(plan, state, Uncertain())
    assert not success and steps[0].action == RecoveryAction.STOP
