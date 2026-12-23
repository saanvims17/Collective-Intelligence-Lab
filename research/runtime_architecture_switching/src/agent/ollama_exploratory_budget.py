
"""Exploratory bounded-overrun policy for local Ollama conditions.

This module is deliberately separate from the approved technical-pilot budget
path. It provides atomic condition-level reservations, a soft warning threshold,
a hard per-request actual-input ceiling, and reconciliation against Ollama usage.

The byte estimator is not a tokenizer. A caller must supply a locally rendered
token estimate when available; estimates are recorded as estimates, never as
provider-confirmed usage.
"""

from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from uuid import uuid4


class ExploratoryBudgetExceeded(RuntimeError):
    """A request cannot be admitted under the exploratory policy."""


class ExploratoryBudgetOverrun(RuntimeError):
    """Provider-reported usage exceeded a hard exploratory limit."""


@dataclass(frozen=True)
class ExploratoryBudgetPolicy:
    warning_input_tokens: int = 3072
    hard_input_tokens_per_call: int = 3328
    output_tokens_per_call: int = 512
    context_tokens: int = 4096
    context_headroom_tokens: int = 256
    aggregate_input_tokens: int = 14336
    aggregate_output_tokens: int = 2048
    call_opportunities: int = 4

    def __post_init__(self) -> None:
        values = (
            self.warning_input_tokens,
            self.hard_input_tokens_per_call,
            self.output_tokens_per_call,
            self.context_tokens,
            self.context_headroom_tokens,
            self.aggregate_input_tokens,
            self.aggregate_output_tokens,
            self.call_opportunities,
        )

        if any(type(value) is not int or value <= 0 for value in values):
            raise ValueError(
                "Exploratory budget limits must be positive integers."
            )

        if self.warning_input_tokens > self.hard_input_tokens_per_call:
            raise ValueError(
                "Warning threshold cannot exceed the hard per-call limit."
            )

        if (
            self.hard_input_tokens_per_call
            + self.output_tokens_per_call
            + self.context_headroom_tokens
            > self.context_tokens
        ):
            raise ValueError(
                "Per-call input, output, and headroom exceed context."
            )

        if self.aggregate_input_tokens < (
            self.hard_input_tokens_per_call * self.call_opportunities
        ):
            raise ValueError(
                "Aggregate input ceiling cannot cover all call opportunities."
            )

        if self.aggregate_output_tokens < (
            self.output_tokens_per_call * self.call_opportunities
        ):
            raise ValueError(
                "Aggregate output ceiling cannot cover all call opportunities."
            )


@dataclass(frozen=True)
class _Pending:
    input_reservation: int
    output_reservation: int


class ExploratoryConditionBudget:
    """Thread-safe per-condition reservations for exploratory runs.

    Every call reserves the operational per-call maximum before dispatch.
    Reservations are reconciled against provider counts. Ambiguous failures
    retain their reservation and halt the condition.
    """

    def __init__(
        self,
        *,
        condition: str,
        policy: ExploratoryBudgetPolicy | None = None,
    ) -> None:
        if not condition.strip():
            raise ValueError("condition must be non-empty.")

        self.condition = condition
        self.policy = policy or ExploratoryBudgetPolicy()

        self._lock = RLock()
        self._pending: dict[str, _Pending] = {}
        self._input_used = 0
        self._output_used = 0
        self._completed_calls = 0
        self._warning_calls = 0
        self._halted_reason: str | None = None

    def reserve(
        self,
        *,
        estimated_input_tokens: int,
    ) -> tuple[str, bool]:
        if (
            type(estimated_input_tokens) is not int
            or estimated_input_tokens < 0
        ):
            raise ValueError(
                "Estimated input tokens must be a non-negative integer."
            )

        if (
            estimated_input_tokens
            > self.policy.hard_input_tokens_per_call
        ):
            raise ExploratoryBudgetExceeded(
                f"Estimated input {estimated_input_tokens} exceeds per-call "
                f"hard limit {self.policy.hard_input_tokens_per_call}."
            )

        warning = (
            estimated_input_tokens > self.policy.warning_input_tokens
        )

        with self._lock:
            if self._halted_reason:
                raise ExploratoryBudgetExceeded(
                    f"Condition {self.condition} is halted: "
                    f"{self._halted_reason}"
                )

            pending_input = sum(
                item.input_reservation
                for item in self._pending.values()
            )

            pending_output = sum(
                item.output_reservation
                for item in self._pending.values()
            )

            if (
                self._completed_calls + len(self._pending)
                >= self.policy.call_opportunities
            ):
                raise ExploratoryBudgetExceeded(
                    "Generation call opportunities exhausted."
                )

            projected_input = (
                self._input_used
                + pending_input
                + self.policy.hard_input_tokens_per_call
            )

            projected_output = (
                self._output_used
                + pending_output
                + self.policy.output_tokens_per_call
            )

            if projected_input > self.policy.aggregate_input_tokens:
                raise ExploratoryBudgetExceeded(
                    f"Aggregate input ceiling would be exceeded: "
                    f"{projected_input}/"
                    f"{self.policy.aggregate_input_tokens}."
                )

            if projected_output > self.policy.aggregate_output_tokens:
                raise ExploratoryBudgetExceeded(
                    f"Aggregate output ceiling would be exceeded: "
                    f"{projected_output}/"
                    f"{self.policy.aggregate_output_tokens}."
                )

            reservation_id = uuid4().hex

            self._pending[reservation_id] = _Pending(
                self.policy.hard_input_tokens_per_call,
                self.policy.output_tokens_per_call,
            )

            if warning:
                self._warning_calls += 1

            return reservation_id, warning

    def reconcile(
        self,
        reservation_id: str,
        *,
        actual_input_tokens: int,
        actual_output_tokens: int,
    ) -> None:
        if (
            type(actual_input_tokens) is not int
            or actual_input_tokens < 0
            or type(actual_output_tokens) is not int
            or actual_output_tokens < 0
        ):
            raise ValueError(
                "Provider token counts must be non-negative integers."
            )

        with self._lock:
            try:
                reservation = self._pending.pop(reservation_id)
            except KeyError as exc:
                raise KeyError(
                    "Unknown or already reconciled reservation."
                ) from exc

            self._input_used += actual_input_tokens
            self._output_used += actual_output_tokens
            self._completed_calls += 1

            over_call = (
                actual_input_tokens
                > self.policy.hard_input_tokens_per_call
                or actual_output_tokens
                > reservation.output_reservation
            )

            over_total = (
                self._input_used > self.policy.aggregate_input_tokens
                or self._output_used > self.policy.aggregate_output_tokens
            )

            if over_call or over_total:
                self._halted_reason = (
                    "provider usage exceeded a hard per-call "
                    "or aggregate ceiling"
                )

                raise ExploratoryBudgetOverrun(
                    "Provider usage was recorded but exceeded "
                    "a hard exploratory ceiling."
                )

    def retain_ambiguous(self, reservation_id: str) -> None:
        with self._lock:
            if reservation_id not in self._pending:
                raise KeyError("Unknown reservation.")

            self._halted_reason = (
                "request outcome is ambiguous; reservation retained"
            )

    def snapshot(self) -> dict[str, int | str | bool]:
        with self._lock:
            reserved_input = sum(
                item.input_reservation
                for item in self._pending.values()
            )

            reserved_output = sum(
                item.output_reservation
                for item in self._pending.values()
            )

            return {
                "condition": self.condition,

                # Per-call policy
                "warning_input_tokens": (
                    self.policy.warning_input_tokens
                ),
                "hard_input_tokens_per_call": (
                    self.policy.hard_input_tokens_per_call
                ),
                "output_tokens_per_call": (
                    self.policy.output_tokens_per_call
                ),

                # Context policy
                "context_tokens": self.policy.context_tokens,
                "context_headroom_tokens": (
                    self.policy.context_headroom_tokens
                ),

                # Aggregate policy
                "aggregate_input_tokens": (
                    self.policy.aggregate_input_tokens
                ),
                "aggregate_output_tokens": (
                    self.policy.aggregate_output_tokens
                ),
                "call_opportunities": (
                    self.policy.call_opportunities
                ),

                # Actual usage
                "input_tokens_used": self._input_used,
                "output_tokens_used": self._output_used,

                # Pending reservations
                "input_tokens_reserved": reserved_input,
                "output_tokens_reserved": reserved_output,

                # Remaining aggregate allowance
                "input_tokens_remaining": max(
                    0,
                    self.policy.aggregate_input_tokens
                    - self._input_used
                    - reserved_input,
                ),
                "output_tokens_remaining": max(
                    0,
                    self.policy.aggregate_output_tokens
                    - self._output_used
                    - reserved_output,
                ),

                # Execution status
                "completed_calls": self._completed_calls,
                "pending_calls": len(self._pending),
                "warning_calls": self._warning_calls,
                "halted": self._halted_reason is not None,
            }
