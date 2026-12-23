import pytest

from race_recovery.budget import ResourceBudget, ResourceBudgetError


def make_budget(**updates):
    values = {
        "max_calls": 4,
        "input_tokens_per_call": 3072,
        "output_tokens_per_call": 512,
        "max_total_input_tokens": 12288,
        "max_total_output_tokens": 2048,
    }
    values.update(updates)
    return ResourceBudget(**values)


def test_worst_case_reservation_fails_before_any_dispatch():
    with pytest.raises(ResourceBudgetError, match="Worst-case input reservation"):
        make_budget(max_total_input_tokens=12287)


def test_call_count_is_reserved_before_dispatch_and_cannot_be_exceeded():
    budget = make_budget(max_calls=1)
    budget.reserve_call()
    with pytest.raises(ResourceBudgetError, match="reservation exhausted"):
        budget.reserve_call()


def test_actual_usage_is_accounted_against_per_call_and_task_ceilings():
    budget = make_budget(max_calls=1, max_total_input_tokens=3072, max_total_output_tokens=512)
    budget.reserve_call()
    budget.record_response(3000, 500)
    assert budget.snapshot()["actual_input_tokens"] == 3000
    assert budget.snapshot()["actual_output_tokens"] == 500
    with pytest.raises(ResourceBudgetError, match="Per-call input"):
        budget.record_response(3073, 1)


def test_invalid_boolean_resource_limits_are_rejected():
    with pytest.raises(ValueError, match="non-negative integers"):
        make_budget(max_calls=True)



def test_over_limit_response_usage_is_still_recorded():
    budget = make_budget(max_calls=1)
    budget.reserve_call()
    with pytest.raises(ResourceBudgetError, match="Per-call input"):
        budget.record_response(4000, 600)
    snapshot = budget.snapshot()
    assert snapshot["actual_input_tokens"] == 4000
    assert snapshot["actual_output_tokens"] == 600
