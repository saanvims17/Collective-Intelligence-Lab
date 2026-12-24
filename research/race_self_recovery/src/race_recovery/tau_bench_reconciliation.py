"""Database fingerprint and semantic postcondition evidence for τ-bench.

A database hash comparison detects whether benchmark state changed across a
tool call. It does NOT prove that the requested postcondition was achieved,
that an external side effect did or did not happen, or that retry is safe.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any
import hashlib
import json
import uuid
from copy import deepcopy


class StateChange(str, Enum):
    CHANGED = "changed"
    UNCHANGED = "unchanged"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class EnvironmentFingerprint:
    agent_db_hash: str | None
    user_db_hash: str | None
    error_type: str | None = None


@dataclass(frozen=True)
class StateReconciliationEvidence:
    state_change: StateChange
    pre_fingerprint: EnvironmentFingerprint
    post_fingerprint: EnvironmentFingerprint
    postcondition_verification_required: bool


class PostconditionStatus(str, Enum):
    VERIFIED = "verified"
    NOT_VERIFIED = "not_verified"
    INCONCLUSIVE = "inconclusive"


@dataclass(frozen=True)
class PostconditionVerification:
    tool_name: str
    status: PostconditionStatus
    reason: str


def _read(value: Any, name: str, default: Any = None) -> Any:
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def capture_environment_fingerprint(environment: Any) -> EnvironmentFingerprint:
    """Capture native τ-bench DB hashes without issuing any benchmark tool call."""
    try:
        agent_hash = environment.get_db_hash()
        user_hash = environment.get_user_db_hash()
    except Exception as exc:
        return EnvironmentFingerprint(
            agent_db_hash=None,
            user_db_hash=None,
            error_type=type(exc).__name__,
        )
    if agent_hash is None and user_hash is None:
        return EnvironmentFingerprint(None, None, "DatabaseUnavailable")
    return EnvironmentFingerprint(agent_hash, user_hash)


def compare_environment_fingerprints(
    pre: EnvironmentFingerprint,
    post: EnvironmentFingerprint,
    *,
    tool_type: str,
) -> StateReconciliationEvidence:
    """Compare state fingerprints and state whether semantic verification remains.

    WRITE and GENERIC tools always require a tool-specific postcondition check,
    regardless of whether the aggregate DB hash changed. A hash delta is only
    evidence of a state transition; an unchanged hash is not proof that no
    external/non-DB side effect occurred.
    """
    normalized_type = str(tool_type).lower()
    if normalized_type not in {"read", "write", "generic"}:
        normalized_type = "generic"

    hashes_available = (
        pre.error_type is None
        and post.error_type is None
        and (
            (pre.agent_db_hash is not None) == (post.agent_db_hash is not None)
        )
        and (
            (pre.user_db_hash is not None) == (post.user_db_hash is not None)
        )
        and (
            pre.agent_db_hash is not None or pre.user_db_hash is not None
        )
    )
    if not hashes_available:
        change = StateChange.UNAVAILABLE
    elif (
        pre.agent_db_hash != post.agent_db_hash
        or pre.user_db_hash != post.user_db_hash
    ):
        change = StateChange.CHANGED
    else:
        change = StateChange.UNCHANGED

    return StateReconciliationEvidence(
        state_change=change,
        pre_fingerprint=pre,
        post_fingerprint=post,
        postcondition_verification_required=(
            normalized_type in {"write", "generic"}
            or change is not StateChange.UNCHANGED
        ),
    )


def _payment_history_signature(history: Any) -> tuple[tuple[str, Decimal], ...] | None:
    if not isinstance(history, (list, tuple)):
        return None
    entries = []
    for payment in history:
        payment_id = _read(payment, "payment_id")
        amount = _read(payment, "amount")
        if not isinstance(payment_id, str) or not payment_id.strip():
            return None
        try:
            numeric_amount = Decimal(str(amount))
        except (InvalidOperation, ValueError, TypeError):
            return None
        if not numeric_amount.is_finite():
            return None
        entries.append((payment_id, numeric_amount))
    return tuple(entries)


def verify_cancel_reservation_postcondition(
    reservation: Any,
    *,
    expected_reservation_id: str,
    pre_mutation_reservation: Any | None = None,
) -> PostconditionVerification:
    """Verify one cancellation against its dispatch-bound pre-mutation snapshot.

    The pinned τ-bench implementation appends one inverse payment-history entry
    for every entry present when cancel_reservation executes. A balanced ledger
    alone is insufficient: replaying the mutation can append another balanced
    set. Verification therefore requires the exact expected history transition
    from a pre-mutation snapshot. Missing or malformed baseline evidence fails
    closed as INCONCLUSIVE.
    """
    tool_name = "cancel_reservation"
    if pre_mutation_reservation is None:
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Dispatch-bound pre-mutation reservation evidence is unavailable.",
        )

    reservation_id = _read(reservation, "reservation_id")
    baseline_id = _read(pre_mutation_reservation, "reservation_id")
    if not isinstance(reservation_id, str) or not isinstance(baseline_id, str):
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Current or baseline snapshot has no readable reservation_id.",
        )
    expected = expected_reservation_id.strip().casefold()
    if reservation_id.strip().casefold() != expected or baseline_id.strip().casefold() != expected:
        return PostconditionVerification(
            tool_name, PostconditionStatus.NOT_VERIFIED,
            "Current or baseline reservation ID does not match the requested reservation.",
        )

    baseline_has_status = (
        "status" in pre_mutation_reservation
        if isinstance(pre_mutation_reservation, dict)
        else hasattr(pre_mutation_reservation, "status")
    )
    if not baseline_has_status:
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Pre-mutation baseline omits the reservation status field.",
        )
    baseline_status = _read(pre_mutation_reservation, "status")
    baseline_status = getattr(baseline_status, "value", baseline_status)
    if baseline_status is not None and not isinstance(baseline_status, str):
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Pre-mutation baseline has an unreadable reservation status.",
        )
    if isinstance(baseline_status, str) and baseline_status.casefold() == "cancelled":
        return PostconditionVerification(
            tool_name, PostconditionStatus.NOT_VERIFIED,
            "Pre-mutation baseline already shows a cancelled reservation.",
        )

    baseline_history = _payment_history_signature(
        _read(pre_mutation_reservation, "payment_history")
    )
    if baseline_history is None or not baseline_history:
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Pre-mutation baseline payment history is unavailable or malformed.",
        )
    if any(amount <= 0 for _, amount in baseline_history):
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Pre-mutation baseline contains a non-positive original payment amount.",
        )

    has_status = (
        "status" in reservation
        if isinstance(reservation, dict)
        else hasattr(reservation, "status")
    )
    if not has_status:
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Reservation snapshot omits the status field.",
        )
    status = _read(reservation, "status")
    status = getattr(status, "value", status)
    if status is None:
        return PostconditionVerification(
            tool_name, PostconditionStatus.NOT_VERIFIED,
            "Reservation status is explicitly unset; cancellation is not confirmed.",
        )
    if not isinstance(status, str):
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Reservation snapshot has an unreadable status.",
        )
    if status.casefold() != "cancelled":
        return PostconditionVerification(
            tool_name, PostconditionStatus.NOT_VERIFIED,
            "Reservation status is not cancelled.",
        )

    observed_history = _payment_history_signature(_read(reservation, "payment_history"))
    if observed_history is None:
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Current payment history is unavailable or malformed.",
        )
    expected_history = baseline_history + tuple(
        (payment_id, -amount) for payment_id, amount in baseline_history
    )
    if observed_history != expected_history:
        return PostconditionVerification(
            tool_name, PostconditionStatus.NOT_VERIFIED,
            "Payment history does not equal the exact single-cancellation transition from the baseline.",
        )
    return PostconditionVerification(
        tool_name, PostconditionStatus.VERIFIED,
        "Reservation is cancelled and payment history matches exactly one cancellation transition.",
    )

def verify_cancel_pending_order_postcondition(
    order: Any,
    *,
    expected_order_id: str,
) -> PostconditionVerification:
    """Verify retail order cancellation and its recorded refund entries.

    A cancelled status alone is insufficient: the order's payment history must
    contain exactly one refund entry matching every original payment entry.
    This checks the native τ-bench ledger; it does not claim that an external
    card network has settled a real-world refund.
    """
    tool_name = "cancel_pending_order"
    order_id = _read(order, "order_id")
    if not isinstance(order_id, str):
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Order snapshot has no readable order_id.",
        )
    if order_id.strip().casefold() != expected_order_id.strip().casefold():
        return PostconditionVerification(
            tool_name, PostconditionStatus.NOT_VERIFIED,
            "Observed order ID does not match the requested order.",
        )

    status = _read(order, "status")
    status = getattr(status, "value", status)
    if not isinstance(status, str):
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Order snapshot has no readable status.",
        )
    if status.casefold() != "cancelled":
        return PostconditionVerification(
            tool_name, PostconditionStatus.NOT_VERIFIED,
            "Order status is not cancelled.",
        )

    history = _read(order, "payment_history")
    if not isinstance(history, (list, tuple)):
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "Order payment history is unavailable or malformed.",
        )

    expected: dict[tuple[str, Decimal], int] = {}
    observed_refunds: dict[tuple[str, Decimal], int] = {}
    for entry in history:
        transaction_type = _read(entry, "transaction_type")
        payment_method_id = _read(entry, "payment_method_id")
        amount = _read(entry, "amount")
        if not isinstance(transaction_type, str) or not isinstance(payment_method_id, str):
            return PostconditionVerification(
                tool_name, PostconditionStatus.INCONCLUSIVE,
                "Payment history contains an entry with missing transaction metadata.",
            )
        try:
            numeric_amount = Decimal(str(amount))
        except (InvalidOperation, ValueError, TypeError):
            return PostconditionVerification(
                tool_name, PostconditionStatus.INCONCLUSIVE,
                "Payment history contains a non-numeric amount.",
            )
        if not numeric_amount.is_finite() or numeric_amount < 0:
            return PostconditionVerification(
                tool_name, PostconditionStatus.INCONCLUSIVE,
                "Payment history contains an invalid amount.",
            )
        key = (payment_method_id, numeric_amount)
        if transaction_type.casefold() == "payment":
            expected[key] = expected.get(key, 0) + 1
        elif transaction_type.casefold() == "refund":
            observed_refunds[key] = observed_refunds.get(key, 0) + 1

    if not expected:
        return PostconditionVerification(
            tool_name, PostconditionStatus.INCONCLUSIVE,
            "No original payment entries are available to reconcile.",
        )
    if expected != observed_refunds:
        return PostconditionVerification(
            tool_name, PostconditionStatus.NOT_VERIFIED,
            "Recorded refunds do not exactly match the original payment entries.",
        )
    return PostconditionVerification(
        tool_name, PostconditionStatus.VERIFIED,
        "Order is cancelled and each original payment has exactly one matching refund entry.",
    )


class BenchmarkToolBudgetError(RuntimeError):
    """Raised before dispatch when the task-level benchmark tool ceiling is exhausted."""


@dataclass
class BenchmarkToolBudget:
    """Shared hard cap for native benchmark calls and reconciliation observations.

    This is separate from ResourceBudget, which accounts for model generations.
    Pass the same instance to the journaled orchestrator and reconciliation
    observer so read-only observations consume the task's common tool allowance.
    """

    max_calls: int
    dispatched_calls: int = 0

    def __post_init__(self) -> None:
        if type(self.max_calls) is not int or self.max_calls < 1:
            raise ValueError("max_calls must be a positive integer.")

    def reserve_call(self, *, tool_name: str, call_kind: str) -> int:
        if not isinstance(tool_name, str) or not tool_name:
            raise ValueError("tool_name must be a non-empty string.")
        if call_kind not in {"agent", "user", "reconciliation"}:
            raise ValueError("call_kind must be 'agent', 'user', or 'reconciliation'.")
        if self.dispatched_calls >= self.max_calls:
            raise BenchmarkToolBudgetError(
                f"Benchmark tool-call ceiling exhausted before {tool_name!r} dispatch."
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
class ReconciliationBaseline:
    observation_id: str
    snapshot: Any
    observation_sha256: str
    tool_call_number: int
    dispatch_id: str


@dataclass(frozen=True)
class ReconciliationObservation:
    observation_id: str
    verification: PostconditionVerification
    observation_sha256: str | None
    tool_call_number: int


def _canonical_observation_json(observation: Any) -> str:
    if hasattr(observation, "model_dump"):
        observation = observation.model_dump(mode="json")
    elif hasattr(observation, "dict") and callable(observation.dict):
        observation = observation.dict()
    return json.dumps(
        observation, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, default=str,
    )


class TauBenchReconciliationObserver:
    """Journal and execute one read-only reservation observation.

    The observer uses the native Environment.use_tool boundary for the
    registered READ tool only. It does not ask the agent or user simulator,
    does not call a model, and never retries. Its BenchmarkToolBudget must be
    the same shared budget used by the task's journaled orchestrator.
    """

    def __init__(
        self,
        *,
        environment: Any,
        journal: Any,
        tool_budget: BenchmarkToolBudget,
    ) -> None:
        self.environment = environment
        self.journal = journal
        self.tool_budget = tool_budget
        # A captured baseline is single-use: replaying it could make stale
        # evidence appear current for a later observation of the same dispatch.
        self._consumed_baseline_observation_ids: set[str] = set()

    def capture_cancel_reservation_baseline(
        self, *, reservation_id: str, dispatch_id: str
    ) -> ReconciliationBaseline:
        """Capture and journal a valid pre-mutation reservation snapshot."""
        if not isinstance(reservation_id, str) or not reservation_id.strip():
            raise ValueError("reservation_id must be a non-empty string.")
        if not isinstance(dispatch_id, str) or not dispatch_id.strip():
            raise ValueError("dispatch_id must be a non-empty string.")
        tool_name = "get_reservation_details"
        try:
            declared = self.environment.tools.tool_type(tool_name)
            declared = getattr(declared, "value", declared)
            declared = str(declared).lower()
            mutates_state = bool(self.environment.tools.tool_mutates_state(tool_name))
        except Exception as exc:
            raise RuntimeError("Cannot establish READ-only baseline observer semantics.") from exc
        if declared != "read" or mutates_state:
            raise RuntimeError("Baseline capture blocked: observer is not confirmed READ-only.")

        observation_id = uuid.uuid4().hex
        call_number = self.tool_budget.reserve_call(
            tool_name=tool_name, call_kind="reconciliation"
        )
        pre_fingerprint = capture_environment_fingerprint(self.environment)
        reservation_hash = hashlib.sha256(reservation_id.encode("utf-8")).hexdigest()
        self.journal.append("cancellation_baseline_dispatching", {
            "dispatch_id": dispatch_id, "observation_id": observation_id,
            "tool_name": tool_name, "tool_type": declared,
            "mutates_state": mutates_state, "tool_call_number": call_number,
            "expected_reservation_id_sha256": reservation_hash,
            "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
            "pre_user_db_sha256": pre_fingerprint.user_db_hash,
        })
        try:
            snapshot = self.environment.use_tool(tool_name, reservation_id=reservation_id)
        except Exception as exc:
            self.journal.append("cancellation_baseline_unavailable", {
                "dispatch_id": dispatch_id, "observation_id": observation_id,
                "error_type": type(exc).__name__, "tool_call_number": call_number,
                "budget": self.tool_budget.snapshot(),
            })
            raise RuntimeError("Pre-mutation cancellation baseline could not be observed.") from exc

        post_fingerprint = capture_environment_fingerprint(self.environment)
        fingerprints_comparable = (
            pre_fingerprint.error_type is None
            and post_fingerprint.error_type is None
            and (
                (pre_fingerprint.agent_db_hash is not None)
                == (post_fingerprint.agent_db_hash is not None)
            )
            and (
                (pre_fingerprint.user_db_hash is not None)
                == (post_fingerprint.user_db_hash is not None)
            )
            and (
                pre_fingerprint.agent_db_hash is not None
                or pre_fingerprint.user_db_hash is not None
            )
        )
        fingerprint_changed = fingerprints_comparable and (
            pre_fingerprint.agent_db_hash != post_fingerprint.agent_db_hash
            or pre_fingerprint.user_db_hash != post_fingerprint.user_db_hash
        )
        if not fingerprints_comparable or fingerprint_changed:
            reason = (
                "baseline_read_only_fingerprint_unavailable"
                if not fingerprints_comparable
                else "baseline_read_only_state_changed"
            )
            self.journal.append("cancellation_baseline_rejected", {
                "dispatch_id": dispatch_id, "observation_id": observation_id,
                "reason": reason, "tool_call_number": call_number,
                "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
                "post_agent_db_sha256": post_fingerprint.agent_db_hash,
                "pre_user_db_sha256": pre_fingerprint.user_db_hash,
                "post_user_db_sha256": post_fingerprint.user_db_hash,
            })
            if not fingerprints_comparable:
                raise RuntimeError(
                    "Pre-mutation baseline rejected: read-only fingerprints are unavailable or inconsistent."
                )
            raise RuntimeError(
                "Pre-mutation baseline rejected: read-only observation changed the environment state."
            )

        # Some native tool wrappers may return a live model object backed by
        # mutable environment state. Detach the baseline before the write.
        snapshot = deepcopy(snapshot)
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
            self.journal.append("cancellation_baseline_rejected", {
                "dispatch_id": dispatch_id, "observation_id": observation_id,
                "reason": "baseline_not_valid_unmodified_reservation",
                "tool_call_number": call_number,
            })
            raise RuntimeError("Pre-mutation baseline does not prove an unmodified reservation.")

        encoded = _canonical_observation_json(snapshot)
        digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        self.journal.append("cancellation_baseline_received", {
            "dispatch_id": dispatch_id, "observation_id": observation_id,
            "tool_call_number": call_number, "observation_sha256": digest,
            "expected_reservation_id_sha256": reservation_hash,
            "budget": self.tool_budget.snapshot(),
        })
        return ReconciliationBaseline(observation_id, snapshot, digest, call_number, dispatch_id)

    def verify_cancel_reservation(
        self, *, reservation_id: str,
        pre_mutation_reservation: Any | None = None,
        pre_mutation_observation_sha256: str | None = None,
        pre_mutation_observation_id: str | None = None,
        pre_mutation_dispatch_id: str | None = None,
        dispatch_id: str | None = None,
    ) -> ReconciliationObservation:
        if not isinstance(reservation_id, str) or not reservation_id.strip():
            raise ValueError("reservation_id must be a non-empty string.")
        if pre_mutation_reservation is not None:
            if not isinstance(dispatch_id, str) or not dispatch_id.strip():
                raise ValueError(
                    "A dispatch-bound pre-mutation baseline requires a non-empty dispatch_id."
                )
            if not isinstance(pre_mutation_dispatch_id, str) or not pre_mutation_dispatch_id.strip():
                raise ValueError(
                    "A dispatch-bound pre-mutation baseline requires its originating dispatch_id."
                )
            if pre_mutation_dispatch_id != dispatch_id:
                self.journal.append("reconciliation_baseline_dispatch_rejected", {
                    "dispatch_id": dispatch_id,
                    "baseline_dispatch_id": pre_mutation_dispatch_id,
                })
                raise ValueError(
                    "Pre-mutation baseline belongs to a different mutation dispatch."
                )
            if (
                not isinstance(pre_mutation_observation_sha256, str)
                or len(pre_mutation_observation_sha256) != 64
            ):
                raise ValueError(
                    "A dispatch-bound pre-mutation baseline requires its SHA-256 digest."
                )
            if not isinstance(pre_mutation_observation_id, str) or not pre_mutation_observation_id.strip():
                raise ValueError("A dispatch-bound pre-mutation baseline requires its observation_id.")
            if pre_mutation_observation_id in self._consumed_baseline_observation_ids:
                self.journal.append("reconciliation_baseline_reuse_rejected", {
                    "dispatch_id": dispatch_id,
                    "observation_id": pre_mutation_observation_id,
                })
                raise ValueError("Pre-mutation baseline observation has already been consumed.")
            baseline_digest = hashlib.sha256(
                _canonical_observation_json(pre_mutation_reservation).encode("utf-8")
            ).hexdigest()
            if baseline_digest != pre_mutation_observation_sha256:
                self.journal.append("reconciliation_baseline_integrity_rejected", {
                    "dispatch_id": dispatch_id,
                    "expected_observation_sha256": pre_mutation_observation_sha256,
                    "observed_observation_sha256": baseline_digest,
                })
                raise ValueError(
                    "Pre-mutation baseline no longer matches its captured observation digest."
                )
        tool_name = "get_reservation_details"
        try:
            declared = self.environment.tools.tool_type(tool_name)
            declared = getattr(declared, "value", declared)
            declared = str(declared).lower()
            mutates_state = bool(
                self.environment.tools.tool_mutates_state(tool_name)
            )
        except Exception as exc:
            raise RuntimeError(
                "Cannot establish that the reconciliation tool is registered READ-only."
            ) from exc
        if declared != "read" or mutates_state:
            raise RuntimeError(
                "Reconciliation is blocked: get_reservation_details is not confirmed READ-only."
            )

        observation_id = uuid.uuid4().hex
        try:
            tool_call_number = self.tool_budget.reserve_call(
                tool_name=tool_name, call_kind="reconciliation"
            )
        except BenchmarkToolBudgetError as exc:
            self.journal.append("reconciliation_observation_blocked", {
                "observation_id": observation_id,
                "tool_name": tool_name,
                "reason": "benchmark_tool_budget_exhausted",
                "expected_reservation_id_sha256": hashlib.sha256(
                    reservation_id.encode("utf-8")
                ).hexdigest(),
                "budget": self.tool_budget.snapshot(),
            })
            raise

        # Consume baseline evidence only after budget reservation succeeds.
        # A blocked read must not burn evidence that was never used.
        if pre_mutation_reservation is not None:
            self._consumed_baseline_observation_ids.add(pre_mutation_observation_id)

        pre_fingerprint = capture_environment_fingerprint(self.environment)
        self.journal.append("reconciliation_observation_dispatching", {
            "dispatch_id": dispatch_id,
            "observation_id": observation_id,
            "tool_name": tool_name,
            "tool_type": declared,
            "mutates_state": mutates_state,
            "call_kind": "reconciliation",
            "tool_call_number": tool_call_number,
            "expected_reservation_id_sha256": hashlib.sha256(
                reservation_id.encode("utf-8")
            ).hexdigest(),
            "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
            "pre_user_db_sha256": pre_fingerprint.user_db_hash,
        })

        try:
            snapshot = self.environment.use_tool(
                tool_name, reservation_id=reservation_id
            )
        except Exception as exc:
            post_fingerprint = capture_environment_fingerprint(self.environment)
            self.journal.append("reconciliation_observation_outcome_unknown", {
                "dispatch_id": dispatch_id,
                "observation_id": observation_id,
                "tool_name": tool_name,
                "tool_call_number": tool_call_number,
                "error_type": type(exc).__name__,
                "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
                "post_agent_db_sha256": post_fingerprint.agent_db_hash,
                "pre_user_db_sha256": pre_fingerprint.user_db_hash,
                "post_user_db_sha256": post_fingerprint.user_db_hash,
                "budget": self.tool_budget.snapshot(),
            })
            verification = PostconditionVerification(
                "cancel_reservation",
                PostconditionStatus.INCONCLUSIVE,
                "Read-only reservation observation returned an unknown outcome.",
            )
            return ReconciliationObservation(
                observation_id, verification, None, tool_call_number
            )

        post_fingerprint = capture_environment_fingerprint(self.environment)
        encoded = _canonical_observation_json(snapshot)
        observation_hash = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        self.journal.append("reconciliation_observation_received", {
            "dispatch_id": dispatch_id,
            "observation_id": observation_id,
            "tool_name": tool_name,
            "tool_call_number": tool_call_number,
            "observation_sha256": observation_hash,
            "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
            "post_agent_db_sha256": post_fingerprint.agent_db_hash,
            "pre_user_db_sha256": pre_fingerprint.user_db_hash,
            "post_user_db_sha256": post_fingerprint.user_db_hash,
            "budget": self.tool_budget.snapshot(),
        })

        fingerprints_comparable = (
            pre_fingerprint.error_type is None
            and post_fingerprint.error_type is None
            and (
                (pre_fingerprint.agent_db_hash is not None)
                == (post_fingerprint.agent_db_hash is not None)
            )
            and (
                (pre_fingerprint.user_db_hash is not None)
                == (post_fingerprint.user_db_hash is not None)
            )
            and (
                pre_fingerprint.agent_db_hash is not None
                or pre_fingerprint.user_db_hash is not None
            )
        )
        fingerprint_changed = fingerprints_comparable and (
            pre_fingerprint.agent_db_hash != post_fingerprint.agent_db_hash
            or pre_fingerprint.user_db_hash != post_fingerprint.user_db_hash
        )
        if not fingerprints_comparable:
            verification = PostconditionVerification(
                "cancel_reservation",
                PostconditionStatus.INCONCLUSIVE,
                "Benchmark DB fingerprints are unavailable; read-only side effects "
                "cannot be ruled out.",
            )
            self.journal.append("reconciliation_fingerprint_unavailable", {
                "dispatch_id": dispatch_id,
                "observation_id": observation_id,
                "tool_name": tool_name,
                "pre_fingerprint_error_type": pre_fingerprint.error_type,
                "post_fingerprint_error_type": post_fingerprint.error_type,
                "observation_sha256": observation_hash,
            })
        elif fingerprint_changed:
            verification = PostconditionVerification(
                "cancel_reservation",
                PostconditionStatus.INCONCLUSIVE,
                "Read-only reconciliation changed the benchmark DB fingerprint; "
                "the observation cannot be treated as side-effect-free.",
            )
            self.journal.append("reconciliation_read_only_violation", {
                "dispatch_id": dispatch_id,
                "observation_id": observation_id,
                "tool_name": tool_name,
                "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
                "post_agent_db_sha256": post_fingerprint.agent_db_hash,
                "pre_user_db_sha256": pre_fingerprint.user_db_hash,
                "post_user_db_sha256": post_fingerprint.user_db_hash,
                "observation_sha256": observation_hash,
            })
        else:
            verification = verify_cancel_reservation_postcondition(
                snapshot, expected_reservation_id=reservation_id,
                pre_mutation_reservation=pre_mutation_reservation,
            )
        self.journal.append("reconciliation_postcondition_verified", {
            "dispatch_id": dispatch_id,
            "observation_id": observation_id,
            "tool_name": "cancel_reservation",
            "status": verification.status.value,
            "reason": verification.reason,
            "observation_sha256": observation_hash,
        })
        return ReconciliationObservation(
            observation_id, verification, observation_hash, tool_call_number
        )

    def verify_cancel_pending_order(
        self, *, order_id: str
    ) -> ReconciliationObservation:
        """Observe a retail order once and verify cancellation/refund ledger state."""
        if not isinstance(order_id, str) or not order_id.strip():
            raise ValueError("order_id must be a non-empty string.")

        tool_name = "get_order_details"
        try:
            declared = self.environment.tools.tool_type(tool_name)
            declared = getattr(declared, "value", declared)
            declared = str(declared).lower()
            mutates_state = bool(self.environment.tools.tool_mutates_state(tool_name))
        except Exception as exc:
            raise RuntimeError(
                "Cannot establish that the order reconciliation tool is READ-only."
            ) from exc
        if declared != "read" or mutates_state:
            raise RuntimeError(
                "Reconciliation is blocked: get_order_details is not confirmed READ-only."
            )

        observation_id = uuid.uuid4().hex
        try:
            tool_call_number = self.tool_budget.reserve_call(
                tool_name=tool_name, call_kind="reconciliation"
            )
        except BenchmarkToolBudgetError:
            self.journal.append("reconciliation_observation_blocked", {
                "observation_id": observation_id,
                "tool_name": tool_name,
                "reason": "benchmark_tool_budget_exhausted",
                "expected_order_id_sha256": hashlib.sha256(order_id.encode("utf-8")).hexdigest(),
                "budget": self.tool_budget.snapshot(),
            })
            raise

        dispatch_id = uuid.uuid4().hex
        pre_fingerprint = capture_environment_fingerprint(self.environment)
        self.journal.append("reconciliation_observation_dispatching", {
            "dispatch_id": dispatch_id,
            "observation_id": observation_id,
            "tool_name": tool_name,
            "tool_type": declared,
            "mutates_state": mutates_state,
            "call_kind": "reconciliation",
            "tool_call_number": tool_call_number,
            "expected_order_id_sha256": hashlib.sha256(order_id.encode("utf-8")).hexdigest(),
            "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
            "pre_user_db_sha256": pre_fingerprint.user_db_hash,
        })

        try:
            snapshot = self.environment.use_tool(tool_name, order_id=order_id)
        except Exception as exc:
            post_fingerprint = capture_environment_fingerprint(self.environment)
            self.journal.append("reconciliation_observation_outcome_unknown", {
                "dispatch_id": dispatch_id,
                "observation_id": observation_id,
                "tool_name": tool_name,
                "tool_call_number": tool_call_number,
                "error_type": type(exc).__name__,
                "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
                "post_agent_db_sha256": post_fingerprint.agent_db_hash,
                "pre_user_db_sha256": pre_fingerprint.user_db_hash,
                "post_user_db_sha256": post_fingerprint.user_db_hash,
                "budget": self.tool_budget.snapshot(),
            })
            verification = PostconditionVerification(
                "cancel_pending_order", PostconditionStatus.INCONCLUSIVE,
                "Read-only order observation returned an unknown outcome.",
            )
            return ReconciliationObservation(observation_id, verification, None, tool_call_number)

        post_fingerprint = capture_environment_fingerprint(self.environment)
        encoded = _canonical_observation_json(snapshot)
        observation_hash = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        self.journal.append("reconciliation_observation_received", {
            "dispatch_id": dispatch_id,
            "observation_id": observation_id,
            "tool_name": tool_name,
            "tool_call_number": tool_call_number,
            "observation_sha256": observation_hash,
            "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
            "post_agent_db_sha256": post_fingerprint.agent_db_hash,
            "pre_user_db_sha256": pre_fingerprint.user_db_hash,
            "post_user_db_sha256": post_fingerprint.user_db_hash,
            "budget": self.tool_budget.snapshot(),
        })
        fingerprints_comparable = (
            pre_fingerprint.error_type is None
            and post_fingerprint.error_type is None
            and (
                (pre_fingerprint.agent_db_hash is not None)
                == (post_fingerprint.agent_db_hash is not None)
            )
            and (
                (pre_fingerprint.user_db_hash is not None)
                == (post_fingerprint.user_db_hash is not None)
            )
            and (
                pre_fingerprint.agent_db_hash is not None
                or pre_fingerprint.user_db_hash is not None
            )
        )
        fingerprint_changed = fingerprints_comparable and (
            pre_fingerprint.agent_db_hash != post_fingerprint.agent_db_hash
            or pre_fingerprint.user_db_hash != post_fingerprint.user_db_hash
        )
        if not fingerprints_comparable:
            verification = PostconditionVerification(
                "cancel_pending_order", PostconditionStatus.INCONCLUSIVE,
                "Benchmark DB fingerprints are unavailable; read-only side effects "
                "cannot be ruled out.",
            )
            self.journal.append("reconciliation_fingerprint_unavailable", {
                "dispatch_id": dispatch_id,
                "observation_id": observation_id,
                "tool_name": tool_name,
                "pre_fingerprint_error_type": pre_fingerprint.error_type,
                "post_fingerprint_error_type": post_fingerprint.error_type,
                "observation_sha256": observation_hash,
            })
        elif fingerprint_changed:
            verification = PostconditionVerification(
                "cancel_pending_order", PostconditionStatus.INCONCLUSIVE,
                "Read-only reconciliation changed the benchmark DB fingerprint; "
                "the observation cannot be treated as side-effect-free.",
            )
            self.journal.append("reconciliation_read_only_violation", {
                "dispatch_id": dispatch_id,
                "observation_id": observation_id,
                "tool_name": tool_name,
                "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
                "post_agent_db_sha256": post_fingerprint.agent_db_hash,
                "pre_user_db_sha256": pre_fingerprint.user_db_hash,
                "post_user_db_sha256": post_fingerprint.user_db_hash,
                "observation_sha256": observation_hash,
            })
        else:
            verification = verify_cancel_pending_order_postcondition(
                snapshot, expected_order_id=order_id
            )
        self.journal.append("reconciliation_postcondition_verified", {
            "observation_id": observation_id,
            "tool_name": tool_name,
            "status": verification.status.value,
            "reason": verification.reason,
            "observation_sha256": observation_hash,
        })
        return ReconciliationObservation(
            observation_id, verification, observation_hash, tool_call_number
        )

