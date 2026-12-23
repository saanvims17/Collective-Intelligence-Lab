"""Conservative recovery decisions for tau-bench tool-call outcomes.

Benchmark DB mutation metadata is not a complete side-effect or idempotency
contract. READ tools may be considered for retry; GENERIC tools are treated
conservatively because they may represent actions outside the benchmark DB.
This module never authorizes automatic retry.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ToolOutcomeClass(str, Enum):
    COMPLETED = "completed"
    READ_ERROR = "read_error"
    MUTATING_ERROR_RESPONSE = "mutating_error_response"
    GENERIC_ERROR_RESPONSE = "generic_error_response"
    UNKNOWN_READ_OUTCOME = "unknown_read_outcome"
    UNKNOWN_MUTATING_OUTCOME = "unknown_mutating_outcome"
    UNKNOWN_GENERIC_OUTCOME = "unknown_generic_outcome"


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
    tool_type: str


def assess_tool_outcome(
    *,
    mutates_state: bool,
    response_received: bool,
    tool_error: bool | None = None,
    tool_type: str | None = None,
) -> ToolOutcomeAssessment:
    """Classify a dispatched tool call without performing recovery.

    If tool_type is omitted, preserve the original bool-only API semantics.
    Unknown tool types are normalized to GENERIC, never READ. A GENERIC tool
    that does not mutate the benchmark DB may still have non-DB side effects
    (for example, a handoff), so ambiguous/error outcomes require reconciliation.
    """
    if not isinstance(mutates_state, bool):
        raise TypeError("mutates_state must be a bool.")
    if not isinstance(response_received, bool):
        raise TypeError("response_received must be a bool.")
    if response_received and not isinstance(tool_error, bool):
        raise ValueError("tool_error must be a bool when a response was received.")
    if not response_received and tool_error is not None:
        raise ValueError("tool_error must be None when no response was received.")

    if tool_type is None:
        normalized_type = "write" if mutates_state else "read"
    else:
        normalized_type = str(tool_type).lower()
        if normalized_type not in {"read", "write", "generic"}:
            normalized_type = "generic"
    if mutates_state:
        normalized_type = "write"

    if not response_received:
        if normalized_type == "read":
            outcome = ToolOutcomeClass.UNKNOWN_READ_OUTCOME
            disposition = RetryDisposition.RETRY_MAY_BE_CONSIDERED
        elif normalized_type == "generic":
            outcome = ToolOutcomeClass.UNKNOWN_GENERIC_OUTCOME
            disposition = RetryDisposition.RECONCILE_BEFORE_RETRY
        else:
            outcome = ToolOutcomeClass.UNKNOWN_MUTATING_OUTCOME
            disposition = RetryDisposition.RECONCILE_BEFORE_RETRY
    elif not tool_error:
        outcome = ToolOutcomeClass.COMPLETED
        disposition = RetryDisposition.DO_NOT_REPEAT
    elif normalized_type == "read":
        outcome = ToolOutcomeClass.READ_ERROR
        disposition = RetryDisposition.RETRY_MAY_BE_CONSIDERED
    elif normalized_type == "generic":
        outcome = ToolOutcomeClass.GENERIC_ERROR_RESPONSE
        disposition = RetryDisposition.RECONCILE_BEFORE_RETRY
    else:
        outcome = ToolOutcomeClass.MUTATING_ERROR_RESPONSE
        disposition = RetryDisposition.RECONCILE_BEFORE_RETRY

    return ToolOutcomeAssessment(
        outcome_class=outcome,
        retry_disposition=disposition,
        mutates_state=mutates_state,
        response_received=response_received,
        tool_error=tool_error,
        tool_type=normalized_type,
    )
