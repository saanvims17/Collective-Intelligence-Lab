"""Conservative recovery decisions for tau-bench tool-call outcomes.

A tool's mutates_state declaration describes benchmark environment state, not
whether an operation is idempotent. This module never authorizes automatic
retry; it classifies when reconciliation is required before retry is considered.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ToolOutcomeClass(str, Enum):
    COMPLETED = "completed"
    READ_ERROR = "read_error"
    MUTATING_ERROR_RESPONSE = "mutating_error_response"
    UNKNOWN_READ_OUTCOME = "unknown_read_outcome"
    UNKNOWN_MUTATING_OUTCOME = "unknown_mutating_outcome"


class RetryDisposition(str, Enum):
    DO_NOT_REPEAT = "do_not_repeat"
    RETRY_MAY_BE_CONSIDERED = "retry_may_be_considered"
    RECONCILE_BEFORE_RETRY = "reconcile_before_retry"


@dataclass(frozen=True)
class ToolOutcomeAssessment:
    outcome_class: ToolOutcomeClass
    retry_disposition: RetryDisposition
    mutates_state: bool
    response_received: bool
    tool_error: bool | None


def assess_tool_outcome(
    *,
    mutates_state: bool,
    response_received: bool,
    tool_error: bool | None = None,
) -> ToolOutcomeAssessment:
    """Classify one dispatched tool call without performing recovery.

    Unknown tool semantics must be normalized by the caller to mutates_state=True.
    A received error from a mutating tool is treated as potentially partial
    mutation because the environment catches tool exceptions after dispatch.
    """
    if not isinstance(mutates_state, bool):
        raise TypeError("mutates_state must be a bool.")
    if not isinstance(response_received, bool):
        raise TypeError("response_received must be a bool.")
    if response_received and not isinstance(tool_error, bool):
        raise ValueError("tool_error must be a bool when a response was received.")
    if not response_received and tool_error is not None:
        raise ValueError("tool_error must be None when no response was received.")

    if not response_received:
        outcome = (
            ToolOutcomeClass.UNKNOWN_MUTATING_OUTCOME
            if mutates_state
            else ToolOutcomeClass.UNKNOWN_READ_OUTCOME
        )
        disposition = (
            RetryDisposition.RECONCILE_BEFORE_RETRY
            if mutates_state
            else RetryDisposition.RETRY_MAY_BE_CONSIDERED
        )
    elif not tool_error:
        outcome = ToolOutcomeClass.COMPLETED
        disposition = RetryDisposition.DO_NOT_REPEAT
    elif mutates_state:
        outcome = ToolOutcomeClass.MUTATING_ERROR_RESPONSE
        disposition = RetryDisposition.RECONCILE_BEFORE_RETRY
    else:
        outcome = ToolOutcomeClass.READ_ERROR
        disposition = RetryDisposition.RETRY_MAY_BE_CONSIDERED

    return ToolOutcomeAssessment(
        outcome_class=outcome,
        retry_disposition=disposition,
        mutates_state=mutates_state,
        response_received=response_received,
        tool_error=tool_error,
    )
