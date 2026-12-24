"""Deterministic paired-decision harness for C3/C4 controller parity.

This is a controller-level fault-injection harness, NOT a τ-bench trial runner.
It performs one synthetic mutation dispatch and one synthetic read-only
observation, then presents the exact same dispatch-bound evidence to both
controllers. It creates no model clients and cannot authorize inference.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .condition_controllers import (
    ConditionDecision,
    DispatchVerification,
    IndependentVerificationController,
    RaceRuntimeAssuranceController,
)
from .models import ExecutionState, FailureDiagnosis


@dataclass(frozen=True)
class PairedDecisionResult:
    dispatch_id: str
    observation_id: str
    verification_status: str
    c3: ConditionDecision
    c4: ConditionDecision
    mutation_dispatch_count: int
    observation_count: int
    inference_authorized: bool = False
    execution_scope: str = "SYNTHETIC_CONTROLLER_PARITY_ONLY"

    def __post_init__(self) -> None:
        if self.inference_authorized:
            raise ValueError("The deterministic harness must never authorize inference.")
        if self.mutation_dispatch_count != 1:
            raise ValueError("The synthetic mutation must be dispatched exactly once.")
        if self.observation_count != 1:
            raise ValueError("The synthetic observer must be called exactly once.")
        if self.c3.dispatch_id != self.c4.dispatch_id:
            raise ValueError("C3/C4 must receive the same dispatch identity.")
        if self.c3.observation_id != self.c4.observation_id:
            raise ValueError("C3/C4 must receive the same observation identity.")
        if self.c3.verification_status != self.c4.verification_status:
            raise ValueError("C3/C4 must receive identical verification status.")
        from .condition_runner import ConditionId
        if self.c3.condition_id is not ConditionId.C3 or self.c4.condition_id is not ConditionId.C4:
            raise ValueError("Paired result must contain C3 followed by C4 decisions.")
        if self.c3.actions != self.c4.actions:
            raise ValueError("C3/C4 safe-action decisions diverged on identical evidence.")


def run_paired_decision_scenario(
    *,
    diagnosis: FailureDiagnosis,
    state: ExecutionState,
    mutation_dispatcher: Callable[[], str],
    read_only_observer: Callable[[str], tuple[str, str]],
    c3_controller: IndependentVerificationController,
    c4_controller: RaceRuntimeAssuranceController,
) -> PairedDecisionResult:
    """Dispatch once, observe once, and compare C3/C4 decisions on same evidence.

    mutation_dispatcher returns a synthetic dispatch ID even when its modeled
    response is ambiguous. read_only_observer receives that ID and returns
    (observation_id, verification_status). Neither callback may call a model.
    """
    if not callable(mutation_dispatcher) or not callable(read_only_observer):
        raise TypeError("Dispatcher and read-only observer must be callable.")
    if not isinstance(c3_controller, IndependentVerificationController):
        raise TypeError("C3 controller must be IndependentVerificationController.")
    if not isinstance(c4_controller, RaceRuntimeAssuranceController):
        raise TypeError("C4 controller must be RaceRuntimeAssuranceController.")

    dispatch_id = mutation_dispatcher()
    if not isinstance(dispatch_id, str) or not dispatch_id.strip():
        raise ValueError("Synthetic dispatcher must return a non-empty dispatch ID.")

    observation = read_only_observer(dispatch_id)
    if not isinstance(observation, tuple) or len(observation) != 2:
        raise ValueError("Observer must return (observation_id, verification_status).")
    observation_id, status = observation
    evidence = DispatchVerification(
        dispatch_id=dispatch_id,
        observation_id=observation_id,
        status=status,
    )

    # The same immutable evidence object is supplied to both controllers.
    c3_decision = c3_controller.decide(diagnosis, state, evidence)
    c4_decision = c4_controller.decide(diagnosis, state, evidence)
    return PairedDecisionResult(
        dispatch_id=dispatch_id,
        observation_id=observation_id,
        verification_status=status,
        c3=c3_decision,
        c4=c4_decision,
        mutation_dispatch_count=1,
        observation_count=1,
    )
