"""Offline-only arithmetic checks for the unapproved Protocol 1.1 draft.

These tests exercise ConditionTokenBudget only. They do not load Ollama,
construct a provider client, modify runtime configuration, or authorize inference.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from budget.guard import BudgetExceededError, ConditionTokenBudget  # noqa: E402


DRAFT_CALL_INPUT = 6144
DRAFT_CALL_OUTPUT = 512
DRAFT_CALLS_PER_REPETITION = 4
DRAFT_REPETITIONS = 3
DRAFT_CALLS_PER_CONDITION = DRAFT_CALLS_PER_REPETITION * DRAFT_REPETITIONS
DRAFT_INPUT_POOL = DRAFT_CALLS_PER_CONDITION * DRAFT_CALL_INPUT
DRAFT_OUTPUT_POOL = DRAFT_CALLS_PER_CONDITION * DRAFT_CALL_OUTPUT


def make_draft_budget(condition: str) -> ConditionTokenBudget:
    return ConditionTokenBudget(
        condition=condition,
        input_token_limit=DRAFT_INPUT_POOL,
        output_token_limit=DRAFT_OUTPUT_POOL,
    )


def test_draft_budget_arithmetic_is_explicit():
    assert DRAFT_CALLS_PER_CONDITION == 12
    assert DRAFT_INPUT_POOL == 73_728
    assert DRAFT_OUTPUT_POOL == 6_144
    assert 3 * DRAFT_CALL_INPUT == 18_432
    assert 3 * DRAFT_CALL_OUTPUT == 1_536


def test_three_parallel_d_agents_and_then_aggregator_fit_d_pool():
    budget = make_draft_budget("D")

    # Concurrent reservations must all be accepted before any result reconciles.
    with ThreadPoolExecutor(max_workers=3) as pool:
        reservations = list(
            pool.map(
                lambda _: budget.reserve(
                    input_tokens=DRAFT_CALL_INPUT,
                    output_tokens=DRAFT_CALL_OUTPUT,
                ),
                range(3),
            )
        )

    snapshot = budget.snapshot()
    assert snapshot["input_tokens_reserved"] == 18_432
    assert snapshot["output_tokens_reserved"] == 1_536
    assert snapshot["pending_calls"] == 3

    # Reconcile each agent at the full reserved ceiling.
    for reservation in reservations:
        budget.record_usage(
            reservation,
            input_tokens=DRAFT_CALL_INPUT,
            output_tokens=DRAFT_CALL_OUTPUT,
        )

    # Aggregator is reserved only after the three agents have reconciled.
    aggregator = budget.reserve(
        input_tokens=DRAFT_CALL_INPUT,
        output_tokens=DRAFT_CALL_OUTPUT,
    )
    budget.record_usage(
        aggregator,
        input_tokens=DRAFT_CALL_INPUT,
        output_tokens=DRAFT_CALL_OUTPUT,
    )

    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 4 * DRAFT_CALL_INPUT
    assert snapshot["output_tokens_used"] == 4 * DRAFT_CALL_OUTPUT
    assert snapshot["pending_calls"] == 0
    assert snapshot["halted"] is False


@pytest.mark.parametrize("condition", ["C", "D"])
def test_full_twelve_call_worst_case_pool_is_exact_and_thirteenth_call_blocks(condition):
    budget = make_draft_budget(condition)

    for _ in range(DRAFT_CALLS_PER_CONDITION):
        reservation = budget.reserve(
            input_tokens=DRAFT_CALL_INPUT,
            output_tokens=DRAFT_CALL_OUTPUT,
        )
        budget.record_usage(
            reservation,
            input_tokens=DRAFT_CALL_INPUT,
            output_tokens=DRAFT_CALL_OUTPUT,
        )

    snapshot = budget.snapshot()
    assert snapshot["completed_calls"] == 12
    assert snapshot["input_tokens_used"] == DRAFT_INPUT_POOL
    assert snapshot["output_tokens_used"] == DRAFT_OUTPUT_POOL
    assert snapshot["input_tokens_remaining"] == 0
    assert snapshot["output_tokens_remaining"] == 0

    with pytest.raises(BudgetExceededError):
        budget.reserve(
            input_tokens=DRAFT_CALL_INPUT,
            output_tokens=DRAFT_CALL_OUTPUT,
        )


def test_c_and_d_draft_pools_are_independent():
    c_budget = make_draft_budget("C")
    d_budget = make_draft_budget("D")

    c_reservation = c_budget.reserve(
        input_tokens=DRAFT_CALL_INPUT,
        output_tokens=DRAFT_CALL_OUTPUT,
    )
    c_budget.record_usage(
        c_reservation,
        input_tokens=DRAFT_CALL_INPUT,
        output_tokens=DRAFT_CALL_OUTPUT,
    )

    assert c_budget.snapshot()["input_tokens_used"] == DRAFT_CALL_INPUT
    assert d_budget.snapshot()["input_tokens_used"] == 0
    assert d_budget.snapshot()["pending_calls"] == 0
