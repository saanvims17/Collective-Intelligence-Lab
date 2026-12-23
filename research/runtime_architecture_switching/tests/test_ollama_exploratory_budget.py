"""Offline boundary and concurrency tests for exploratory Ollama budgets."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from agent.ollama_exploratory_budget import (
    ExploratoryBudgetExceeded,
    ExploratoryBudgetOverrun,
    ExploratoryConditionBudget,
    ExploratoryBudgetPolicy,
)


def test_default_policy_matches_approved_exploratory_envelope():
    policy = ExploratoryBudgetPolicy()
    assert policy.warning_input_tokens == 3072
    assert policy.hard_input_tokens_per_call == 3328
    assert policy.output_tokens_per_call == 512
    assert policy.context_tokens == 4096
    assert policy.context_headroom_tokens == 256
    assert policy.aggregate_input_tokens == 14336
    assert policy.aggregate_output_tokens == 2048
    assert policy.call_opportunities == 4


def test_policy_rejects_context_overcommit():
    with pytest.raises(ValueError, match="context"):
        ExploratoryBudgetPolicy(context_headroom_tokens=512)


def test_policy_rejects_aggregate_limit_too_small_for_all_opportunities():
    with pytest.raises(ValueError, match="Aggregate input"):
        ExploratoryBudgetPolicy(aggregate_input_tokens=13311)


def test_soft_warning_does_not_block_request():
    budget = ExploratoryConditionBudget(condition="C")
    reservation, warning = budget.reserve(estimated_input_tokens=3200)
    assert warning is True
    budget.reconcile(
        reservation, actual_input_tokens=3200, actual_output_tokens=100
    )
    snapshot = budget.snapshot()
    assert snapshot["completed_calls"] == 1
    assert snapshot["warning_calls"] == 1
    assert snapshot["halted"] is False


def test_at_warning_threshold_has_no_warning():
    budget = ExploratoryConditionBudget(condition="C")
    reservation, warning = budget.reserve(estimated_input_tokens=3072)
    assert warning is False
    budget.reconcile(
        reservation, actual_input_tokens=3072, actual_output_tokens=20
    )


def test_hard_per_call_estimate_blocks_before_dispatch():
    budget = ExploratoryConditionBudget(condition="C")
    with pytest.raises(ExploratoryBudgetExceeded, match="per-call hard limit"):
        budget.reserve(estimated_input_tokens=3329)
    assert budget.snapshot()["pending_calls"] == 0


def test_actual_per_call_overrun_is_recorded_and_halts():
    budget = ExploratoryConditionBudget(condition="C")
    reservation, _ = budget.reserve(estimated_input_tokens=3200)
    with pytest.raises(ExploratoryBudgetOverrun):
        budget.reconcile(
            reservation, actual_input_tokens=3329, actual_output_tokens=10
        )
    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 3329
    assert snapshot["halted"] is True


def test_output_overrun_is_recorded_and_halts():
    budget = ExploratoryConditionBudget(condition="C")
    reservation, _ = budget.reserve(estimated_input_tokens=200)
    with pytest.raises(ExploratoryBudgetOverrun):
        budget.reconcile(
            reservation, actual_input_tokens=200, actual_output_tokens=513
        )
    assert budget.snapshot()["output_tokens_used"] == 513
    assert budget.snapshot()["halted"] is True


def test_four_call_opportunities_and_aggregate_caps():
    budget = ExploratoryConditionBudget(condition="D")
    for _ in range(4):
        reservation, _ = budget.reserve(estimated_input_tokens=3328)
        budget.reconcile(
            reservation, actual_input_tokens=3328, actual_output_tokens=512
        )
    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 13312
    assert snapshot["output_tokens_used"] == 2048
    assert snapshot["input_tokens_remaining"] == 1024
    assert snapshot["completed_calls"] == 4
    with pytest.raises(ExploratoryBudgetExceeded, match="opportunities"):
        budget.reserve(estimated_input_tokens=1)


def test_parallel_reservations_are_atomic_and_capped():
    budget = ExploratoryConditionBudget(condition="D")

    def attempt(_):
        try:
            return budget.reserve(estimated_input_tokens=100)
        except ExploratoryBudgetExceeded:
            return None

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(attempt, range(12)))

    accepted = [result for result in results if result is not None]
    assert len(accepted) == 4
    snapshot = budget.snapshot()
    assert snapshot["pending_calls"] == 4
    assert snapshot["input_tokens_reserved"] == 4 * 3328
    assert snapshot["output_tokens_reserved"] == 2048


def test_ambiguous_request_retains_reservation_and_halts():
    budget = ExploratoryConditionBudget(condition="D")
    reservation, _ = budget.reserve(estimated_input_tokens=100)
    budget.retain_ambiguous(reservation)
    snapshot = budget.snapshot()
    assert snapshot["halted"] is True
    assert snapshot["pending_calls"] == 1
    assert snapshot["input_tokens_reserved"] == 3328
    with pytest.raises(ExploratoryBudgetExceeded, match="halted"):
        budget.reserve(estimated_input_tokens=100)


def test_concurrent_reconciliation_never_exceeds_accounted_ceiling():
    budget = ExploratoryConditionBudget(condition="D")
    reservations = [
        budget.reserve(estimated_input_tokens=3000)[0]
        for _ in range(4)
    ]

    def reconcile(reservation):
        budget.reconcile(
            reservation, actual_input_tokens=3328, actual_output_tokens=512
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(reconcile, reservations))

    snapshot = budget.snapshot()
    assert snapshot["input_tokens_used"] == 13312
    assert snapshot["output_tokens_used"] == 2048
    assert snapshot["halted"] is False


def test_invalid_counts_are_rejected():
    budget = ExploratoryConditionBudget(condition="C")
    with pytest.raises(ValueError):
        budget.reserve(estimated_input_tokens=True)
    reservation, _ = budget.reserve(estimated_input_tokens=1)
    with pytest.raises(ValueError):
        budget.reconcile(
            reservation, actual_input_tokens=-1, actual_output_tokens=0
        )
