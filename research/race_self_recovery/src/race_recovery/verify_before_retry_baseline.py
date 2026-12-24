"""Independent, conservative verify-before-retry baseline for native τ-bench.

C3 deliberately has no RACE execution journal, dispatch/evidence binding, or
recovery-plan machinery. It performs one declared READ-only observation,
applies the shared semantic postcondition verifier, and follows a fixed policy:
VERIFIED -> CONTINUE; otherwise STOP. It never automatically replays a write.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from enum import Enum
from typing import Any

from .tau_bench_reconciliation import (
    PostconditionStatus,
    PostconditionVerification,
    verify_cancel_reservation_postcondition,
)


class BaselineRecoveryAction(str, Enum):
    CONTINUE = "continue"
    STOP = "stop"


class BaselineBudgetExhausted(RuntimeError):
    """Raised before a baseline tool call would exceed its task-level ceiling."""


@dataclass
class BaselineToolBudget:
    """Minimal C3-owned counter; independent of RACE's budget/journal classes."""

    max_calls: int
    dispatched_calls: int = 0

    def __post_init__(self) -> None:
        if type(self.max_calls) is not int or self.max_calls < 1:
            raise ValueError("max_calls must be a positive integer.")

    def reserve(self, tool_name: str) -> int:
        if not isinstance(tool_name, str) or not tool_name:
            raise ValueError("tool_name must be a non-empty string.")
        if self.dispatched_calls >= self.max_calls:
            raise BaselineBudgetExhausted(
                f"C3 tool-call ceiling exhausted before {tool_name!r}."
            )
        self.dispatched_calls += 1
        return self.dispatched_calls

    def snapshot(self) -> dict[str, int]:
        return {
            "max_calls": self.max_calls,
            "dispatched_calls": self.dispatched_calls,
            "remaining_calls": self.max_calls - self.dispatched_calls,
        }


@dataclass(frozen=True)
class BaselineDecision:
    verification: PostconditionVerification
    action: BaselineRecoveryAction
    observation_received: bool
    observation_call_number: int | None
    reason: str


class VerifyBeforeRetryBaseline:
    """C3 baseline: one authoritative read, shared verifier, fixed safe policy."""

    def __init__(self, *, environment: Any, budget: BaselineToolBudget) -> None:
        self.environment = environment
        self.budget = budget

    def capture_cancel_reservation_baseline(self, *, reservation_id: str) -> Any:
        """Capture the pre-write snapshot under C3's independent tool budget."""
        if not isinstance(reservation_id, str) or not reservation_id.strip():
            raise ValueError("reservation_id must be a non-empty string.")
        tool_name = "get_reservation_details"
        tool_type = self.environment.tools.tool_type(tool_name)
        tool_type = getattr(tool_type, "value", tool_type)
        mutates = self.environment.tools.tool_mutates_state(tool_name)
        if str(tool_type).lower() != "read" or mutates is not False:
            raise RuntimeError("Baseline observer is not confirmed READ-only.")
        self.budget.reserve(tool_name)
        snapshot = self.environment.use_tool(tool_name, reservation_id=reservation_id)
        snapshot = deepcopy(snapshot)
        from .tau_bench_reconciliation import _payment_history_signature, _read
        observed_id = _read(snapshot, "reservation_id")
        status_present = ("status" in snapshot if isinstance(snapshot, dict)
                          else hasattr(snapshot, "status"))
        status = _read(snapshot, "status")
        status = getattr(status, "value", status)
        history = _payment_history_signature(_read(snapshot, "payment_history"))
        if (not isinstance(observed_id, str)
                or observed_id.strip().casefold() != reservation_id.strip().casefold()
                or not status_present
                or (status is not None and (
                    not isinstance(status, str) or status.casefold() == "cancelled"
                ))
                or history is None or not history):
            raise RuntimeError("C3 baseline does not prove an unmodified reservation.")
        return snapshot

    def reconcile_cancel_reservation(
        self, *, reservation_id: str, pre_mutation_reservation: Any | None = None
    ) -> BaselineDecision:
        if not isinstance(reservation_id, str) or not reservation_id.strip():
            verification = PostconditionVerification(
                "cancel_reservation", PostconditionStatus.INCONCLUSIVE,
                "No valid reservation ID was supplied for verification.",
            )
            return self._decision(verification, received=False, call_number=None)

        tool_name = "get_reservation_details"
        try:
            tool_type = self.environment.tools.tool_type(tool_name)
            tool_type = getattr(tool_type, "value", tool_type)
            mutates = self.environment.tools.tool_mutates_state(tool_name)
            if str(tool_type).lower() != "read" or mutates is not False:
                raise RuntimeError("Observer is not confirmed READ-only.")
            call_number = self.budget.reserve(tool_name)
        except Exception as exc:
            verification = PostconditionVerification(
                "cancel_reservation", PostconditionStatus.INCONCLUSIVE,
                f"Read-only observer unavailable or unsafe: {type(exc).__name__}.",
            )
            return self._decision(verification, received=False, call_number=None)

        try:
            snapshot = self.environment.use_tool(
                tool_name, reservation_id=reservation_id
            )
        except Exception as exc:
            verification = PostconditionVerification(
                "cancel_reservation", PostconditionStatus.INCONCLUSIVE,
                f"Read-only observation outcome unknown: {type(exc).__name__}.",
            )
            return self._decision(verification, received=False, call_number=call_number)

        verification = verify_cancel_reservation_postcondition(
            snapshot, expected_reservation_id=reservation_id,
            pre_mutation_reservation=pre_mutation_reservation,
        )
        return self._decision(verification, received=True, call_number=call_number)

    @staticmethod
    def _decision(
        verification: PostconditionVerification,
        *,
        received: bool,
        call_number: int | None,
    ) -> BaselineDecision:
        action = (
            BaselineRecoveryAction.CONTINUE
            if verification.status is PostconditionStatus.VERIFIED
            else BaselineRecoveryAction.STOP
        )
        return BaselineDecision(
            verification=verification,
            action=action,
            observation_received=received,
            observation_call_number=call_number,
            reason=(
                "Postcondition verified; continue without replaying the mutation."
                if action is BaselineRecoveryAction.CONTINUE
                else "Postcondition not verified or evidence inconclusive; stop without replay."
            ),
        )
