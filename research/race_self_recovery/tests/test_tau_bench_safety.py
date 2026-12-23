from __future__ import annotations

import pytest

from race_recovery.tau_bench_safety import (
    RetryDisposition,
    ToolOutcomeClass,
    assess_tool_outcome,
)


def test_successful_tool_response_must_not_be_repeated():
    result = assess_tool_outcome(
        mutates_state=True, response_received=True, tool_error=False
    )
    assert result.outcome_class is ToolOutcomeClass.COMPLETED
    assert result.retry_disposition is RetryDisposition.DO_NOT_REPEAT


def test_mutating_tool_error_requires_reconciliation_before_retry():
    result = assess_tool_outcome(
        mutates_state=True, response_received=True, tool_error=True
    )
    assert result.outcome_class is ToolOutcomeClass.MUTATING_ERROR_RESPONSE
    assert result.retry_disposition is RetryDisposition.RECONCILE_BEFORE_RETRY


def test_lost_mutating_tool_response_requires_reconciliation():
    result = assess_tool_outcome(
        mutates_state=True, response_received=False, tool_error=None
    )
    assert result.outcome_class is ToolOutcomeClass.UNKNOWN_MUTATING_OUTCOME
    assert result.retry_disposition is RetryDisposition.RECONCILE_BEFORE_RETRY


def test_lost_read_only_response_may_be_considered_for_retry():
    result = assess_tool_outcome(
        mutates_state=False, response_received=False, tool_error=None
    )
    assert result.outcome_class is ToolOutcomeClass.UNKNOWN_READ_OUTCOME
    assert result.retry_disposition is RetryDisposition.RETRY_MAY_BE_CONSIDERED


def test_read_only_tool_error_may_be_considered_for_retry():
    result = assess_tool_outcome(
        mutates_state=False, response_received=True, tool_error=True
    )
    assert result.outcome_class is ToolOutcomeClass.READ_ERROR
    assert result.retry_disposition is RetryDisposition.RETRY_MAY_BE_CONSIDERED


def test_invalid_tool_outcome_combinations_are_rejected():
    with pytest.raises(ValueError):
        assess_tool_outcome(
            mutates_state=True, response_received=False, tool_error=False
        )
    with pytest.raises(ValueError):
        assess_tool_outcome(
            mutates_state=True, response_received=True, tool_error=None
        )



def test_ambiguous_generic_tool_requires_reconciliation_even_without_db_mutation():
    result = assess_tool_outcome(
        mutates_state=False,
        response_received=False,
        tool_error=None,
        tool_type="generic",
    )
    assert result.outcome_class is ToolOutcomeClass.UNKNOWN_GENERIC_OUTCOME
    assert result.retry_disposition is RetryDisposition.RECONCILE_BEFORE_RETRY
    assert result.mutates_state is False


def test_generic_tool_error_response_requires_reconciliation():
    result = assess_tool_outcome(
        mutates_state=False,
        response_received=True,
        tool_error=True,
        tool_type="generic",
    )
    assert result.outcome_class is ToolOutcomeClass.GENERIC_ERROR_RESPONSE
    assert result.retry_disposition is RetryDisposition.RECONCILE_BEFORE_RETRY


def test_unknown_tool_type_is_conservative_generic():
    result = assess_tool_outcome(
        mutates_state=False,
        response_received=False,
        tool_error=None,
        tool_type="unregistered",
    )
    assert result.tool_type == "generic"
    assert result.retry_disposition is RetryDisposition.RECONCILE_BEFORE_RETRY
