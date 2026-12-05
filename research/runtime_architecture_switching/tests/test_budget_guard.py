"""Unit tests for the reservation-based API budget guard."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from budget.guard import (  # noqa: E402
    BudgetExceededError,
    BudgetGuard,
    BudgetOverrunError,
    BudgetPolicy,
    ModelPricing,
)


def make_guard(total=1500.0, contingency=300.0):
    return BudgetGuard(
        BudgetPolicy(
            total_budget_inr=total,
            contingency_inr=contingency,
            usd_to_inr=100.0,
            pricing={
                "gpt-6-luna": ModelPricing(
                    input_usd_per_million=0.125,
                    output_usd_per_million=0.50,
                )
            },
        )
    )


def test_budget_policy_preserves_contingency():
    guard = make_guard()
    snapshot = guard.snapshot()

    assert snapshot["total_budget_inr"] == 1500.0
    assert snapshot["contingency_inr"] == 300.0
    assert snapshot["spend_limit_inr"] == 1200.0
    assert snapshot["available_to_reserve_inr"] == 1200.0


def test_estimates_cost_using_input_and_output_rates():
    guard = make_guard()

    # 1M input at $0.125 + 1M output at $0.50 = $0.625; FX ₹100/USD.
    assert guard.estimate_cost_inr(
        model="gpt-6-luna",
        input_tokens=1_000_000,
        output_tokens=1_000_000,
    ) == pytest.approx(62.5)


def test_unknown_model_fails_closed():
    guard = make_guard()

    with pytest.raises(ValueError, match="No verified pricing"):
        guard.reserve_call(
            stage="C",
            model="unknown-model",
            max_input_tokens=100,
            max_output_tokens=100,
        )


def test_request_is_blocked_before_call_when_reservation_exceeds_limit():
    guard = make_guard(total=1.0, contingency=0.0)

    with pytest.raises(BudgetExceededError, match="blocked before API call"):
        guard.reserve_call(
            stage="D1",
            model="gpt-6-luna",
            max_input_tokens=0,
            max_output_tokens=30_000,
        )

    assert guard.snapshot()["pending_reservations"] == 0


def test_actual_usage_reconciles_and_releases_unused_reservation():
    guard = make_guard()
    reservation = guard.reserve_call(
        stage="initial_c1",
        model="gpt-6-luna",
        max_input_tokens=10_000,
        max_output_tokens=1_000,
    )

    receipt = guard.record_usage(
        reservation,
        input_tokens=1_000,
        output_tokens=100,
    )
    snapshot = guard.snapshot()

    assert receipt.stage == "initial_c1"
    assert receipt.cost_usd == pytest.approx(0.000175)
    assert receipt.cost_inr == pytest.approx(0.0175)
    assert snapshot["actual_spend_inr"] == pytest.approx(0.0175)
    assert snapshot["reserved_spend_inr"] == 0
    assert snapshot["completed_calls"] == 1


def test_usage_above_reserved_allowance_is_recorded_and_stops_future_calls():
    guard = make_guard()
    reservation = guard.reserve_call(
        stage="A",
        model="gpt-6-luna",
        max_input_tokens=100,
        max_output_tokens=100,
    )

    with pytest.raises(BudgetOverrunError, match="exceeded"):
        guard.record_usage(
            reservation,
            input_tokens=101,
            output_tokens=100,
        )

    assert guard.snapshot()["actual_spend_inr"] > 0
    assert guard.snapshot()["halted"] is True
    with pytest.raises(BudgetExceededError, match="halted"):
        guard.reserve_call(
            stage="after-overrun",
            model="gpt-6-luna",
            max_input_tokens=10,
            max_output_tokens=10,
        )


def test_total_actual_spend_cannot_be_reserved_past_cap():
    guard = make_guard(total=0.025, contingency=0.0)
    reservation = guard.reserve_call(
        stage="A",
        model="gpt-6-luna",
        max_input_tokens=1_500,
        max_output_tokens=0,
    )
    guard.record_usage(reservation, input_tokens=1_500, output_tokens=0)

    with pytest.raises(BudgetExceededError):
        guard.reserve_call(
            stage="B",
            model="gpt-6-luna",
            max_input_tokens=1_000,
            max_output_tokens=0,
        )


def test_unknown_request_outcome_keeps_reservation():
    guard = make_guard()
    reservation = guard.reserve_call(
        stage="C",
        model="gpt-6-luna",
        max_input_tokens=10_000,
        max_output_tokens=1_000,
    )
    guard.retain_reservation(reservation)

    snapshot = guard.snapshot()
    assert snapshot["pending_reservations"] == 1
    assert snapshot["reserved_spend_inr"] > 0
    assert snapshot["halted"] is True
    with pytest.raises(BudgetExceededError, match="halted"):
        guard.reserve_call(
            stage="after-unknown-outcome",
            model="gpt-6-luna",
            max_input_tokens=10,
            max_output_tokens=10,
        )


def test_concurrent_reservations_cannot_exceed_total_limit():
    guard = make_guard(total=0.025, contingency=0.0)

    def reserve():
        try:
            return guard.reserve_call(
                stage="parallel",
                model="gpt-6-luna",
                max_input_tokens=1_000,
                max_output_tokens=0,
            )
        except BudgetExceededError:
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        reservations = list(pool.map(lambda _: reserve(), range(8)))

    accepted = [item for item in reservations if item is not None]
    assert len(accepted) == 2
    assert guard.snapshot()["reserved_spend_inr"] <= 0.025



def test_input_allowance_counts_utf8_payload_and_schema():
    from budget.guard import conservative_input_token_estimate

    small = conservative_input_token_estimate(
        {"question": "What is AI?"},
        schema={"type": "object"},
        overhead_bytes=10,
    )
    larger = conservative_input_token_estimate(
        {"question": "What is AI?", "evidence": "A" * 100},
        schema={"type": "object"},
        overhead_bytes=10,
    )
    assert small > 10
    assert larger > small


def test_budget_policy_loads_versioned_model_rates_from_config():
    from budget.config import load_budget_policy

    config_path = PROJECT_ROOT / "configs" / "budget.json"
    policy = load_budget_policy(config_path)

    assert policy.total_budget_inr == 1500
    assert policy.contingency_inr == 300
    assert policy.pricing["gpt-6-luna"].input_usd_per_million == 0.125
    assert policy.pricing["gpt-6-luna"].output_usd_per_million == 0.50



def test_condition_token_budget_reserves_and_reconciles_separate_dimensions():
    from budget.guard import ConditionTokenBudget

    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=1_000,
        output_token_limit=300,
    )
    reservation = budget.reserve(input_tokens=400, output_tokens=100)
    snapshot = budget.snapshot()
    assert snapshot["input_tokens_reserved"] == 400
    assert snapshot["output_tokens_reserved"] == 100

    budget.record_usage(reservation, input_tokens=250, output_tokens=80)
    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 250
    assert snapshot["output_tokens_used"] == 80
    assert snapshot["input_tokens_remaining"] == 750
    assert snapshot["output_tokens_remaining"] == 220
    assert snapshot["pending_calls"] == 0


def test_condition_token_budget_blocks_when_either_dimension_is_exhausted():
    from budget.guard import ConditionTokenBudget

    budget = ConditionTokenBudget(
        condition="C",
        input_token_limit=1_000,
        output_token_limit=100,
    )
    budget.reserve(input_tokens=100, output_tokens=80)
    with pytest.raises(BudgetExceededError, match="allowance exhausted"):
        budget.reserve(input_tokens=1, output_tokens=21)


def test_condition_token_budget_is_thread_safe_for_parallel_d_agents():
    from budget.guard import ConditionTokenBudget

    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=900,
        output_token_limit=300,
    )

    def reserve():
        try:
            return budget.reserve(input_tokens=300, output_tokens=100)
        except BudgetExceededError:
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        reservations = list(pool.map(lambda _: reserve(), range(8)))

    accepted = [item for item in reservations if item is not None]
    assert len(accepted) == 3
    snapshot = budget.snapshot()
    assert snapshot["input_tokens_reserved"] == 900
    assert snapshot["output_tokens_reserved"] == 300


def test_condition_token_budget_records_overrun_and_halts():
    from budget.guard import ConditionTokenBudget

    budget = ConditionTokenBudget(
        condition="D",
        input_token_limit=1_000,
        output_token_limit=100,
    )
    reservation = budget.reserve(input_tokens=500, output_tokens=50)
    with pytest.raises(BudgetOverrunError, match="exceeded"):
        budget.record_usage(reservation, input_tokens=501, output_tokens=50)

    assert budget.snapshot()["input_tokens_used"] == 501
    assert budget.snapshot()["halted"] is True
    with pytest.raises(BudgetExceededError, match="halted"):
        budget.reserve(input_tokens=1, output_tokens=1)


def test_condition_token_budget_retains_ambiguous_reservation():
    from budget.guard import ConditionTokenBudget

    budget = ConditionTokenBudget(
        condition="C",
        input_token_limit=1_000,
        output_token_limit=100,
    )
    reservation = budget.reserve(input_tokens=500, output_tokens=50)
    budget.retain_reservation(reservation)

    snapshot = budget.snapshot()
    assert snapshot["input_tokens_reserved"] == 500
    assert snapshot["output_tokens_reserved"] == 50
    assert snapshot["halted"] is True


def test_condition_token_budget_can_release_before_request_is_sent():
    from budget.guard import ConditionTokenBudget

    budget = ConditionTokenBudget(
        condition="C",
        input_token_limit=1_000,
        output_token_limit=100,
    )
    reservation = budget.reserve(input_tokens=500, output_tokens=50)
    budget.release(reservation)
    snapshot = budget.snapshot()
    assert snapshot["input_tokens_reserved"] == 0
    assert snapshot["output_tokens_reserved"] == 0
    assert snapshot["halted"] is False


def test_budget_audit_snapshot_preserves_receipts_and_pending_request_details():
    guard = make_guard()
    completed = guard.reserve_call(
        stage="initial_c1",
        model="gpt-6-luna",
        max_input_tokens=100,
        max_output_tokens=50,
    )
    guard.record_usage(completed, input_tokens=80, output_tokens=20)

    pending = guard.reserve_call(
        stage="D2",
        model="gpt-6-luna",
        max_input_tokens=120,
        max_output_tokens=40,
    )
    guard.retain_reservation(pending)

    audit = guard.audit_snapshot()
    assert audit["policy"]["total_budget_inr"] == 1500.0
    assert audit["policy"]["contingency_inr"] == 300.0
    assert audit["policy"]["usd_to_inr"] == 100.0
    assert audit["policy"]["pricing"]["gpt-6-luna"]["input_usd_per_million"] == 0.125
    assert audit["summary"]["completed_calls"] == 1
    assert audit["summary"]["pending_reservations"] == 1
    assert audit["receipts"][0]["stage"] == "initial_c1"
    assert audit["receipts"][0]["input_tokens"] == 80
    assert audit["receipts"][0]["output_tokens"] == 20
    assert audit["receipts"][0]["cost_inr"] > 0
    assert audit["pending_reservations"][0]["stage"] == "D2"
    assert audit["pending_reservations"][0]["max_input_tokens"] == 120
    assert audit["halted_reason"]
