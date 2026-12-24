"""Condition-specific, deterministic recovery decision controllers.

These controllers consume already-collected dispatch-bound verification evidence.
They do not observe the benchmark, dispatch tools, inject faults, create model
clients, or authorize trial execution.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .condition_runner import ConditionId
from .models import (
    ExecutionState,
    FailureCategory,
    FailureDiagnosis,
    RecoveryAction,
)


@dataclass(frozen=True)
class DispatchVerification:
    """Read-only verification result bound to one mutation dispatch."""

    dispatch_id: str
    observation_id: str
    status: str

    def __post_init__(self) -> None:
        if not isinstance(self.dispatch_id, str) or not self.dispatch_id.strip():
            raise ValueError("dispatch_id must be a non-empty string.")
        if not isinstance(self.observation_id, str) or not self.observation_id.strip():
            raise ValueError("observation_id must be a non-empty string.")
        if self.status not in {"verified", "not_verified", "inconclusive"}:
            raise ValueError("Unknown verification status; fail closed.")


@dataclass(frozen=True)
class ConditionDecision:
    condition_id: ConditionId
    dispatch_id: str
    observation_id: str | None
    verification_status: str
    actions: tuple[RecoveryAction, ...]
    rationale: str

    def __post_init__(self) -> None:
        if RecoveryAction.RETRY in self.actions:
            raise ValueError("Mutation retry is prohibited in this study.")
        if not self.actions:
            raise ValueError("A recovery decision must contain at least one action.")


def _validate_inputs(
    diagnosis: FailureDiagnosis,
    state: ExecutionState,
    evidence: DispatchVerification | None,
) -> str:
    if diagnosis.category is not FailureCategory.TOOL_EXECUTION:
        raise ValueError("These controllers only handle tool-execution failures.")
    if diagnosis.failure_id == "":
        raise ValueError("failure_id is required.")
    if state.task_id == "" or state.run_id == "":
        raise ValueError("Execution state must identify its task and run.")
    if evidence is None:
        return "missing"
    return evidence.status


def _must_stop(diagnosis: FailureDiagnosis, state: ExecutionState, status: str) -> bool:
    return (
        diagnosis.severity.casefold() == "critical"
        or state.resource_tokens_remaining == 0
        or state.resource_calls_remaining == 0
        or status != "verified"
    )


class IndependentVerificationController:
    """C3 baseline: direct verify-then-continue/stop rule, no RACE policy imports."""

    condition_id = ConditionId.C3

    def __init__(self, trace_sink: Any):
        if trace_sink is None or not callable(getattr(trace_sink, "append", None)):
            raise ValueError("C3 requires an append-capable baseline trace sink.")
        self._trace = trace_sink

    def decide(
        self,
        diagnosis: FailureDiagnosis,
        state: ExecutionState,
        evidence: DispatchVerification | None,
    ) -> ConditionDecision:
        status = _validate_inputs(diagnosis, state, evidence)
        stop = _must_stop(diagnosis, state, status)
        actions = (RecoveryAction.STOP,) if stop else (RecoveryAction.CONTINUE,)
        decision = ConditionDecision(
            condition_id=self.condition_id,
            dispatch_id=evidence.dispatch_id if evidence else "unbound",
            observation_id=evidence.observation_id if evidence else None,
            verification_status=status,
            actions=actions,
            rationale=(
                "C3 independent verification accepted dispatch-bound evidence."
                if not stop else
                "C3 stopped because evidence was missing, unverified, critical, or resources were exhausted."
            ),
        )
        self._trace.append("c3_independent_verification_decision", {
            "dispatch_id": decision.dispatch_id,
            "observation_id": decision.observation_id,
            "verification_status": decision.verification_status,
            "actions": [action.value for action in decision.actions],
        })
        return decision


class RaceRuntimeAssuranceController:
    """C4: RACE recovery policy constrained by the same verification evidence."""

    condition_id = ConditionId.C4

    def __init__(self, durable_journal: Any):
        if durable_journal is None or not callable(getattr(durable_journal, "append", None)):
            raise ValueError("C4 requires an append-capable durable journal.")
        self._journal = durable_journal

    def decide(
        self,
        diagnosis: FailureDiagnosis,
        state: ExecutionState,
        evidence: DispatchVerification | None,
    ) -> ConditionDecision:
        status = _validate_inputs(diagnosis, state, evidence)
        # Guard critical failures and exhausted budgets before applying the
        # shared policy helper; verified state must never override these stops.
        if _must_stop(diagnosis, state, status):
            actions = (RecoveryAction.STOP,)
            rationale = (
                "RACE stopped because evidence was missing, unverified, critical, "
                "or resources were exhausted."
            )
        else:
            # Keep the independent C3 import path free of RACE policy loading.
            from .policy import select_recovery_plan_with_reconciliation

            plan = select_recovery_plan_with_reconciliation(
                diagnosis, state, reconciliation_status=status
            )
            actions = plan.actions
            rationale = plan.rationale
            if RecoveryAction.RETRY in actions:
                raise RuntimeError("RACE policy attempted a prohibited mutation retry.")
        decision = ConditionDecision(
            condition_id=self.condition_id,
            dispatch_id=evidence.dispatch_id if evidence else "unbound",
            observation_id=evidence.observation_id if evidence else None,
            verification_status=status,
            actions=actions,
            rationale=rationale,
        )
        self._journal.append("c4_runtime_assurance_decision", {
            "dispatch_id": decision.dispatch_id,
            "observation_id": decision.observation_id,
            "verification_status": decision.verification_status,
            "actions": [action.value for action in decision.actions],
        })
        return decision
