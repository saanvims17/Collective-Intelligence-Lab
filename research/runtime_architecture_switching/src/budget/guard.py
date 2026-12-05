"""Thread-safe, reservation-based API spend guard.

The guard reserves the verified input-token count and configured maximum
output allowance before each generation call, then reconciles against
provider-reported usage. It is an
application-level safeguard, not a replacement for provider-side spend limits.
"""

from dataclasses import asdict, dataclass
import json
from threading import RLock
from uuid import uuid4


class BudgetExceededError(RuntimeError):
    """Raised when a proposed request would exceed the configured spend limit."""


class BudgetOverrunError(RuntimeError):
    """Raised when provider-reported usage exceeds its reserved allowance."""


@dataclass(frozen=True)
class ModelPricing:
    """Configured conservative input/output rates in USD per million tokens."""

    input_usd_per_million: float
    output_usd_per_million: float

    def __post_init__(self) -> None:
        if self.input_usd_per_million < 0 or self.output_usd_per_million < 0:
            raise ValueError("Model token prices cannot be negative.")


@dataclass(frozen=True)
class BudgetPolicy:
    """Experiment spend ceiling and protected contingency, denominated in INR."""

    total_budget_inr: float
    contingency_inr: float
    usd_to_inr: float
    pricing: dict[str, ModelPricing]

    def __post_init__(self) -> None:
        if self.total_budget_inr <= 0:
            raise ValueError("total_budget_inr must be positive.")
        if self.contingency_inr < 0 or self.contingency_inr >= self.total_budget_inr:
            raise ValueError("contingency must be non-negative and below total budget.")
        if self.usd_to_inr <= 0:
            raise ValueError("usd_to_inr must be positive.")
        if not self.pricing:
            raise ValueError("At least one model price must be configured.")

    @property
    def spend_limit_inr(self) -> float:
        """Available experiment spend after preserving the contingency."""
        return self.total_budget_inr - self.contingency_inr


@dataclass(frozen=True)
class BudgetReceipt:
    """Provider-reported usage and estimated cost for one completed API call."""

    reservation_id: str
    stage: str
    model: str
    served_model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    cost_inr: float


@dataclass(frozen=True)
class _Reservation:
    reservation_id: str
    stage: str
    model: str
    max_input_tokens: int
    max_output_tokens: int
    reserved_cost_inr: float


def conservative_input_token_estimate(
    payload: object,
    *,
    schema: object | None = None,
    overhead_bytes: int = 512,
) -> int:
    """Return a conservative byte-based token allowance for text-only requests.

    UTF-8 byte count is intentionally used instead of an assumed tokenizer
    mapping. The allowance includes structured-output schema bytes and fixed
    protocol overhead. Provider-reported usage is reconciled after each call.
    """
    if overhead_bytes < 0:
        raise ValueError("overhead_bytes cannot be negative.")
    payload_json = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":"), default=str
    )
    schema_json = (
        json.dumps(schema, ensure_ascii=False, separators=(",", ":"), default=str)
        if schema is not None
        else ""
    )
    return (
        len(payload_json.encode("utf-8"))
        + len(schema_json.encode("utf-8"))
        + overhead_bytes
    )


class BudgetGuard:
    """Reserve verified input plus maximum output spend and reconcile usage.

    One instance must be shared by initial C1, A/B/C, all D agents, and the
    aggregator. Unknown model IDs fail closed; no price is guessed.
    """

    def __init__(self, policy: BudgetPolicy):
        self.policy = policy
        self._lock = RLock()
        self._reservations: dict[str, _Reservation] = {}
        self._actual_spend_inr = 0.0
        self._receipts: list[BudgetReceipt] = []
        self._halted_reason: str | None = None

    def _pricing(self, model: str) -> ModelPricing:
        try:
            return self.policy.pricing[model]
        except KeyError as exc:
            raise ValueError(
                f"No verified pricing configured for model '{model}'. "
                "Add its current provider pricing before making API calls."
            ) from exc

    def estimate_cost_inr(
        self, *, model: str, input_tokens: int, output_tokens: int
    ) -> float:
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("Token allowances cannot be negative.")
        pricing = self._pricing(model)
        cost_usd = (
            input_tokens * pricing.input_usd_per_million
            + output_tokens * pricing.output_usd_per_million
        ) / 1_000_000
        return cost_usd * self.policy.usd_to_inr

    def reserve_call(
        self,
        *,
        stage: str,
        model: str,
        max_input_tokens: int,
        max_output_tokens: int,
    ) -> str:
        """Authorize a request only if its maximum reserved cost fits the cap."""
        if not stage.strip():
            raise ValueError("stage must be a non-empty string.")
        if max_input_tokens < 0 or max_output_tokens < 0:
            raise ValueError("Token allowances cannot be negative.")

        reserve_cost = self.estimate_cost_inr(
            model=model,
            input_tokens=max_input_tokens,
            output_tokens=max_output_tokens,
        )
        with self._lock:
            if self._halted_reason is not None:
                raise BudgetExceededError(
                    "Budget guard is halted: " + self._halted_reason
                )
            outstanding = sum(
                item.reserved_cost_inr for item in self._reservations.values()
            )
            projected = self._actual_spend_inr + outstanding + reserve_cost
            if projected > self.policy.spend_limit_inr + 1e-12:
                raise BudgetExceededError(
                    "Request blocked before API call: projected reserved spend "
                    f"₹{projected:.4f} exceeds experiment limit "
                    f"₹{self.policy.spend_limit_inr:.2f}."
                )

            reservation_id = uuid4().hex
            self._reservations[reservation_id] = _Reservation(
                reservation_id=reservation_id,
                stage=stage,
                model=model,
                max_input_tokens=max_input_tokens,
                max_output_tokens=max_output_tokens,
                reserved_cost_inr=reserve_cost,
            )
            return reservation_id

    def record_usage(
        self,
        reservation_id: str,
        *,
        input_tokens: int,
        output_tokens: int,
        served_model: str | None = None,
    ) -> BudgetReceipt:
        """Reconcile a completed call against its reservation using configured rates.

        If actual usage exceeds the reservation, actual spend is still recorded
        and BudgetOverrunError is raised to prevent subsequent calls.
        """
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("Provider token counts cannot be negative.")

        with self._lock:
            try:
                reservation = self._reservations.pop(reservation_id)
            except KeyError as exc:
                raise KeyError(f"Unknown or already reconciled reservation: {reservation_id}") from exc

            cost_inr = self.estimate_cost_inr(
                model=reservation.model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
            pricing = self._pricing(reservation.model)
            cost_usd = (
                input_tokens * pricing.input_usd_per_million
                + output_tokens * pricing.output_usd_per_million
            ) / 1_000_000
            self._actual_spend_inr += cost_inr

            receipt = BudgetReceipt(
                reservation_id=reservation_id,
                stage=reservation.stage,
                model=reservation.model,
                served_model=served_model or reservation.model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_usd=cost_usd,
                cost_inr=cost_inr,
            )
            self._receipts.append(receipt)

            exceeded_allowance = (
                input_tokens > reservation.max_input_tokens
                or output_tokens > reservation.max_output_tokens
            )
            exceeded_total = (
                self._actual_spend_inr > self.policy.spend_limit_inr + 1e-12
            )
            if exceeded_allowance or exceeded_total:
                self._halted_reason = (
                    "provider usage exceeded its reservation or the experiment "
                    "spending ceiling"
                )
                raise BudgetOverrunError(
                    "Provider usage exceeded the reserved budget allowance. "
                    "Actual usage was recorded and the guard is now halted."
                )
            return receipt

    def retain_reservation(self, reservation_id: str) -> None:
        """Keep a reservation charged when request outcome is unknown.

        Use this after an ambiguous network/API exception: the request may have
        reached the provider, so releasing its full allowance could understate
        possible spend.
        """
        with self._lock:
            if reservation_id not in self._reservations:
                raise KeyError(f"Unknown reservation: {reservation_id}")
            self._halted_reason = (
                "a request outcome is unknown; its reservation is retained "
                "until usage can be reconciled"
            )

    @property
    def receipts(self) -> tuple[BudgetReceipt, ...]:
        """Return immutable completed-call receipts in execution order."""
        with self._lock:
            return tuple(self._receipts)

    def audit_snapshot(self) -> dict[str, object]:
        """Return JSON-safe per-call receipts and unresolved reservations.

        Unlike the compact snapshot, this preserves which stage/model owns
        each completed or ambiguous generation request.
        """
        with self._lock:
            return {
                "policy": {
                    "total_budget_inr": self.policy.total_budget_inr,
                    "contingency_inr": self.policy.contingency_inr,
                    "spend_limit_inr": self.policy.spend_limit_inr,
                    "usd_to_inr": self.policy.usd_to_inr,
                    "pricing": {
                        model: asdict(price)
                        for model, price in self.policy.pricing.items()
                    },
                },
                "summary": self.snapshot(),
                "receipts": [asdict(item) for item in self._receipts],
                "pending_reservations": [
                    asdict(item) for item in self._reservations.values()
                ],
                "halted_reason": self._halted_reason,
            }

    def snapshot(self) -> dict[str, float | int | bool]:
        """Return current actual, reserved, and remaining spend in INR."""
        with self._lock:
            reserved = sum(
                item.reserved_cost_inr for item in self._reservations.values()
            )
            return {
                "total_budget_inr": self.policy.total_budget_inr,
                "contingency_inr": self.policy.contingency_inr,
                "spend_limit_inr": self.policy.spend_limit_inr,
                "actual_spend_inr": self._actual_spend_inr,
                "reserved_spend_inr": reserved,
                "available_to_reserve_inr": max(
                    0.0,
                    self.policy.spend_limit_inr
                    - self._actual_spend_inr
                    - reserved,
                ),
                "completed_calls": len(self._receipts),
                "pending_reservations": len(self._reservations),
                "halted": self._halted_reason is not None,
            }


@dataclass(frozen=True)
class _TokenReservation:
    reservation_id: str
    input_tokens: int
    output_tokens: int


class ConditionTokenBudget:
    """Thread-safe input/output token pool shared by one experiment condition.

    Reservations are made before requests and reconciled with provider usage.
    A pool can be shared by parallel D agents and their aggregator. It enforces
    separate input and output ceilings so one dimension cannot borrow from the
    other. It is an application-level control: actual provider usage is known
    only after a request completes.
    """

    def __init__(
        self,
        *,
        condition: str,
        input_token_limit: int,
        output_token_limit: int,
    ) -> None:
        if not condition.strip():
            raise ValueError("condition must be a non-empty string.")
        if input_token_limit < 1 or output_token_limit < 1:
            raise ValueError("Condition token limits must be positive.")
        self.condition = condition
        self.input_token_limit = input_token_limit
        self.output_token_limit = output_token_limit
        self._lock = RLock()
        self._reservations: dict[str, _TokenReservation] = {}
        self._input_used = 0
        self._output_used = 0
        self._completed_calls = 0
        self._halted_reason: str | None = None

    def reserve(self, *, input_tokens: int, output_tokens: int) -> str:
        """Reserve both token dimensions atomically before an API request."""
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("Token reservations cannot be negative.")
        with self._lock:
            if self._halted_reason is not None:
                raise BudgetExceededError(
                    f"Condition {self.condition} token budget is halted: "
                    + self._halted_reason
                )
            reserved_input = sum(
                item.input_tokens for item in self._reservations.values()
            )
            reserved_output = sum(
                item.output_tokens for item in self._reservations.values()
            )
            projected_input = self._input_used + reserved_input + input_tokens
            projected_output = self._output_used + reserved_output + output_tokens
            if (
                projected_input > self.input_token_limit
                or projected_output > self.output_token_limit
            ):
                raise BudgetExceededError(
                    f"Condition {self.condition} token allowance exhausted: "
                    f"projected input {projected_input}/{self.input_token_limit}, "
                    f"output {projected_output}/{self.output_token_limit}."
                )
            reservation_id = uuid4().hex
            self._reservations[reservation_id] = _TokenReservation(
                reservation_id=reservation_id,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
            return reservation_id

    def record_usage(
        self, reservation_id: str, *, input_tokens: int, output_tokens: int
    ) -> None:
        """Reconcile actual provider usage; record overruns before halting."""
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("Provider token counts cannot be negative.")
        with self._lock:
            try:
                reservation = self._reservations.pop(reservation_id)
            except KeyError as exc:
                raise KeyError(
                    f"Unknown or already reconciled token reservation: {reservation_id}"
                ) from exc
            self._input_used += input_tokens
            self._output_used += output_tokens
            self._completed_calls += 1
            over_reservation = (
                input_tokens > reservation.input_tokens
                or output_tokens > reservation.output_tokens
            )
            over_limit = (
                self._input_used > self.input_token_limit
                or self._output_used > self.output_token_limit
            )
            if over_reservation or over_limit:
                self._halted_reason = (
                    "provider-reported usage exceeded a reservation or condition limit"
                )
                raise BudgetOverrunError(
                    f"Condition {self.condition} exceeded its token allowance. "
                    "Actual usage was recorded and this condition is halted."
                )

    def release(self, reservation_id: str) -> None:
        """Release a reservation only when no API request was sent."""
        with self._lock:
            try:
                del self._reservations[reservation_id]
            except KeyError as exc:
                raise KeyError(
                    f"Unknown or already reconciled token reservation: {reservation_id}"
                ) from exc

    def retain_reservation(self, reservation_id: str) -> None:
        """Retain an ambiguous request's allowance and halt this condition."""
        with self._lock:
            if reservation_id not in self._reservations:
                raise KeyError(f"Unknown token reservation: {reservation_id}")
            self._halted_reason = (
                "a request outcome is unknown; its token reservation is retained"
            )

    def snapshot(self) -> dict[str, str | int | bool]:
        """Return condition limits, actual use, outstanding reservations and status."""
        with self._lock:
            reserved_input = sum(
                item.input_tokens for item in self._reservations.values()
            )
            reserved_output = sum(
                item.output_tokens for item in self._reservations.values()
            )
            return {
                "condition": self.condition,
                "input_token_limit": self.input_token_limit,
                "output_token_limit": self.output_token_limit,
                "input_tokens_used": self._input_used,
                "output_tokens_used": self._output_used,
                "input_tokens_reserved": reserved_input,
                "output_tokens_reserved": reserved_output,
                "input_tokens_remaining": max(
                    0, self.input_token_limit - self._input_used - reserved_input
                ),
                "output_tokens_remaining": max(
                    0, self.output_token_limit - self._output_used - reserved_output
                ),
                "completed_calls": self._completed_calls,
                "pending_calls": len(self._reservations),
                "halted": self._halted_reason is not None,
            }
