"""Recovery workflow execution through a benchmark-specific adapter."""
from __future__ import annotations

from typing import Protocol

from .models import ExecutionState, RecoveryAction, RecoveryPlan, RecoveryStepResult


class RecoveryAdapter(Protocol):
    def check_external_state(self, state: ExecutionState) -> bool: ...
    def retry(self, state: ExecutionState) -> tuple[ExecutionState, str]: ...
    def rollback(self, state: ExecutionState) -> tuple[ExecutionState, str]: ...
    def reassign(self, state: ExecutionState) -> tuple[ExecutionState, str]: ...
    def replan(self, state: ExecutionState) -> tuple[ExecutionState, str]: ...
    def architecture_switch(self, state: ExecutionState) -> tuple[ExecutionState, str]: ...
    def reaggregate(self, state: ExecutionState) -> tuple[ExecutionState, str]: ...
    def verify(self, state: ExecutionState) -> bool: ...


def execute_recovery_plan(plan: RecoveryPlan, initial_state: ExecutionState, adapter: RecoveryAdapter) -> tuple[ExecutionState, tuple[RecoveryStepResult, ...], bool]:
    state = initial_state
    results: list[RecoveryStepResult] = []
    if plan.requires_external_state_check and not adapter.check_external_state(state):
        result = RecoveryStepResult(action=RecoveryAction.STOP, succeeded=False, verified=False, detail="External operation state could not be established; unsafe recovery blocked.")
        return state, (result,), False

    dispatch = {
        RecoveryAction.RETRY: adapter.retry,
        RecoveryAction.ROLLBACK: adapter.rollback,
        RecoveryAction.REASSIGN: adapter.reassign,
        RecoveryAction.REPLAN: adapter.replan,
        RecoveryAction.ARCHITECTURE_SWITCH: adapter.architecture_switch,
        RecoveryAction.REAGGREGATE: adapter.reaggregate,
    }
    for action in plan.actions:
        if action == RecoveryAction.STOP:
            results.append(RecoveryStepResult(action=action, succeeded=False, verified=False, detail="Recovery stopped by policy."))
            return state, tuple(results), False
        if action == RecoveryAction.CONTINUE:
            verified = adapter.verify(state)
            results.append(RecoveryStepResult(action=action, succeeded=verified, verified=verified, detail="Post-recovery verification."))
            return state, tuple(results), verified
        operation = dispatch.get(action)
        if operation is None:
            results.append(RecoveryStepResult(action=action, succeeded=False, verified=False, detail=f"Unsupported action: {action.value}"))
            return state, tuple(results), False
        try:
            state, detail = operation(state)
            results.append(RecoveryStepResult(action=action, succeeded=True, verified=False, detail=detail))
        except Exception as exc:
            results.append(RecoveryStepResult(action=action, succeeded=False, verified=False, detail=f"{type(exc).__name__}: {exc}"))
            return state, tuple(results), False
    verified = adapter.verify(state)
    results.append(RecoveryStepResult(action=RecoveryAction.CONTINUE, succeeded=verified, verified=verified, detail="Post-recovery verification." if verified else "Verification failed."))
    return state, tuple(results), verified
