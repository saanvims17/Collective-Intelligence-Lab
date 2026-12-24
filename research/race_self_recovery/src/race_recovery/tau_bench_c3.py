"""Independent C3 native τ-bench orchestrator.

This adapter preserves τ-bench's native Orchestrator lifecycle while keeping
C3 persistence and decision-making separate from the RACE journal/policy.
Only ambiguous assistant cancellation responses invoke the independent
read-only verifier. Mutation calls are never replayed.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from .condition_controllers import (
    DispatchVerification,
    IndependentVerificationController,
)
from .models import (
    ExecutionState,
    FailureCategory,
    FailureDiagnosis,
    RecoveryAction,
)
from .tau_bench_reconciliation import (
    BenchmarkToolBudget,
    BenchmarkToolBudgetError,
    PostconditionStatus,
    TauBenchReconciliationObserver,
    capture_environment_fingerprint,
    compare_environment_fingerprints,
)
from .tau_bench_safety import assess_tool_outcome


def _get(value: Any, name: str, default: Any = None) -> Any:
    return value.get(name, default) if isinstance(value, dict) else getattr(value, name, default)


def _attach_context(tool_result: Any, status: str) -> Any:
    guidance = {
        "verified": (
            "The cancellation postcondition was independently verified. Do not call "
            "cancel_reservation again. You may report the cancellation as confirmed."
        ),
        "not_verified": (
            "The cancellation postcondition was not verified. Do not claim success "
            "and do not retry the mutation. Tell the user its status could not be confirmed."
        ),
        "inconclusive": (
            "The cancellation outcome could not be determined. Do not claim success "
            "or failure and do not retry the mutation."
        ),
    }
    content = (
        f"{_get(tool_result, 'content', '') or ''}\n\n"
        "[C3 independent-verification context; not a tool result]\n"
        f"verification_status: {status}\n{guidance[status]}"
    )
    copier = getattr(tool_result, "model_copy", None)
    if callable(copier):
        return copier(update={"content": content})
    if isinstance(tool_result, dict):
        updated = dict(tool_result)
        updated["content"] = content
        return updated
    from copy import copy
    updated = copy(tool_result)
    setattr(updated, "content", content)
    return updated


def build_independent_tau2_orchestrator_class():
    """Build a C3 orchestrator on τ-bench's native half-duplex lifecycle.

    The supplied journal argument is an append-capable BaselineTrace, never an
    ExecutionJournal. The observer shares the task's BenchmarkToolBudget and
    writes to that same independent trace. No RACE recovery policy is invoked.
    """
    try:
        from tau2.data_model.simulation import TerminationReason
        from tau2.orchestrator.orchestrator import Orchestrator
    except ImportError as exc:
        raise RuntimeError(
            "τ-bench is optional. Install the pinned τ-bench 2.0 package to use this adapter."
        ) from exc

    class IndependentTauBenchOrchestrator(Orchestrator):
        def __init__(
            self, *args: Any, journal: Any,
            tool_budget: BenchmarkToolBudget, model_budget: Any | None = None,
            **kwargs: Any,
        ):
            if journal is None or not callable(getattr(journal, "append", None)):
                raise ValueError("C3 requires an append-capable BaselineTrace.")
            super().__init__(*args, **kwargs)
            self.c3_trace = journal
            self.c3_tool_budget = tool_budget
            self.c3_model_budget = model_budget or getattr(self.agent, "_race_budget", None)
            self.c3_observer = TauBenchReconciliationObserver(
                environment=self.environment,
                journal=journal,
                tool_budget=tool_budget,
            )
            self.c3_controller = IndependentVerificationController(journal)
            self.race_reconciliation_results: list[dict[str, Any]] = []
            self.c3_cancel_baselines: dict[str, Any] = {}

        def _reconcile_cancel(self, tool_call: Any, dispatch_id: str) -> tuple[str, str]:
            arguments = _get(tool_call, "arguments", {})
            reservation_id = arguments.get("reservation_id") if isinstance(arguments, dict) else None
            observation_id = f"unavailable-{dispatch_id}"
            if not isinstance(reservation_id, str) or not reservation_id.strip():
                status = PostconditionStatus.INCONCLUSIVE.value
                reason = "missing_reservation_id"
            else:
                try:
                    baseline = self.c3_cancel_baselines.pop(dispatch_id, None)
                    if baseline is None:
                        raise RuntimeError("Dispatch-bound pre-mutation baseline is unavailable.")
                    observation = self.c3_observer.verify_cancel_reservation(
                        reservation_id=reservation_id,
                        pre_mutation_reservation=baseline.snapshot,
                        pre_mutation_observation_sha256=baseline.observation_sha256,
                        pre_mutation_observation_id=baseline.observation_id,
                        pre_mutation_dispatch_id=baseline.dispatch_id,
                        dispatch_id=dispatch_id,
                    )
                    observation_id = observation.observation_id
                    status = observation.verification.status.value
                    reason = observation.verification.reason
                except Exception as exc:
                    status = PostconditionStatus.INCONCLUSIVE.value
                    reason = type(exc).__name__
            self.race_reconciliation_results.append({
                "dispatch_id": dispatch_id,
                "observation_id": observation_id,
                "verification_status": status,
                "reason": reason,
            })
            self.c3_trace.append("c3_dispatch_verification_completed", {
                "dispatch_id": dispatch_id,
                "observation_id": observation_id,
                "verification_status": status,
                "reason": reason,
            })
            return status, observation_id

        def _apply_decision(self, dispatch_id: str, observation_id: str, status: str) -> None:
            model_budget = self.c3_model_budget
            if model_budget is None:
                calls_remaining = None
                tokens_remaining = None
            else:
                calls_remaining = max(
                    0, model_budget.max_calls - model_budget.dispatched_calls
                )
                tokens_remaining = max(0, min(
                    model_budget.max_total_input_tokens - model_budget.actual_input_tokens,
                    model_budget.max_total_output_tokens - model_budget.actual_output_tokens,
                ))
            diagnosis = FailureDiagnosis(
                failure_id=f"failure-{dispatch_id}",
                category=FailureCategory.TOOL_EXECUTION,
                severity="medium",
                rationale="Native τ-bench cancellation tool returned an ambiguous outcome.",
                safe_actions=(RecoveryAction.CONTINUE, RecoveryAction.STOP),
            )
            state = ExecutionState(
                task_id=str(_get(self.task, "id", "unknown-task")),
                run_id=str(self.simulation_id),
                resource_calls_remaining=calls_remaining,
                resource_tokens_remaining=tokens_remaining,
            )
            decision = self.c3_controller.decide(
                diagnosis,
                state,
                DispatchVerification(
                    dispatch_id=dispatch_id,
                    observation_id=observation_id,
                    status=status,
                ),
            )
            self.c3_trace.append("c3_recovery_decision_applied", {
                "dispatch_id": dispatch_id,
                "observation_id": observation_id,
                "verification_status": status,
                "actions": [action.value for action in decision.actions],
                "rationale": decision.rationale,
            })
            if RecoveryAction.STOP in decision.actions:
                self.done = True
                self.termination_reason = TerminationReason.AGENT_ERROR
                self.c3_trace.append("c3_native_execution_stopped", {
                    "dispatch_id": dispatch_id,
                    "observation_id": observation_id,
                    "reason": decision.rationale,
                })

        def _execute_tool_calls(self, tool_calls: list[Any]) -> list[Any]:
            results = []
            for tool_call in tool_calls:
                requestor = _get(tool_call, "requestor", "assistant")
                if getattr(self, "done", False):
                    results.append(ToolMessage(
                        id=_get(tool_call, "id", uuid.uuid4().hex),
                        role="tool", requestor=requestor,
                        content="Rejected: an earlier recovery decision stopped execution.",
                        error=True, execution_status="rejected",
                    ))
                    continue
                is_agent_cancel = (
                    _get(tool_call, "name") == "cancel_reservation"
                    and requestor == "assistant"
                )
                dispatch_id = uuid.uuid4().hex
                tool_type = "generic"
                try:
                    declared = self.environment.tools.tool_type(tool_call.name)
                    tool_type = str(getattr(declared, "value", declared)).lower()
                except Exception:
                    pass
                try:
                    mutates_state = bool(self.environment._is_mutating_tool(tool_call.name))
                except Exception:
                    try:
                        mutates_state = bool(
                            self.environment.tools.tool_mutates_state(tool_call.name)
                        )
                    except Exception:
                        mutates_state = True

                tool_number = None
                if is_agent_cancel:
                    arguments = _get(tool_call, "arguments", {})
                    reservation_id = arguments.get("reservation_id") if isinstance(arguments, dict) else None
                    try:
                        if tool_type != "write" or not mutates_state:
                            raise RuntimeError("Cancellation is not confirmed WRITE/mutating.")
                        baseline = self.c3_observer.capture_cancel_reservation_baseline(
                            reservation_id=reservation_id, dispatch_id=dispatch_id
                        )
                        self.c3_cancel_baselines[dispatch_id] = baseline
                        tool_number = self.c3_tool_budget.reserve_call(
                            tool_name=tool_call.name, call_kind="agent"
                        )
                    except Exception as exc:
                        self.c3_trace.append("c3_cancellation_dispatch_blocked", {
                            "dispatch_id": dispatch_id,
                            "error_type": type(exc).__name__,
                            "tool_budget": self.c3_tool_budget.snapshot(),
                        })
                        raise RuntimeError(
                            "C3 blocked cancellation because a valid pre-mutation baseline was unavailable."
                        ) from exc
                else:
                    try:
                        tool_number = self.c3_tool_budget.reserve_call(
                            tool_name=tool_call.name,
                            call_kind="user" if requestor == "user" else "agent",
                        )
                    except BenchmarkToolBudgetError:
                        self.c3_trace.append("c3_tool_budget_exhausted", {
                            "dispatch_id": dispatch_id,
                            "tool_name": tool_call.name,
                            "budget": self.c3_tool_budget.snapshot(),
                        })
                        raise

                pre = capture_environment_fingerprint(self.environment)
                self.c3_trace.append("c3_tool_dispatching", {
                    "dispatch_id": dispatch_id,
                    "tool_call_id": _get(tool_call, "id"),
                    "tool_name": tool_call.name,
                    "requestor": requestor,
                    "tool_call_number": tool_number,
                    "tool_type": tool_type,
                    "mutates_state": mutates_state,
                    "arguments_sha256": hashlib.sha256(
                        json.dumps(
                            _get(tool_call, "arguments", {}),
                            sort_keys=True, separators=(",", ":"),
                            ensure_ascii=False, default=str,
                        ).encode("utf-8")
                    ).hexdigest(),
                    "pre_agent_db_sha256": pre.agent_db_hash,
                    "pre_user_db_sha256": pre.user_db_hash,
                })
                try:
                    tool_result = self.environment.get_response(tool_call)
                except Exception as exc:
                    post = capture_environment_fingerprint(self.environment)
                    outcome = assess_tool_outcome(
                        mutates_state=mutates_state,
                        response_received=False,
                        tool_type=tool_type,
                    )
                    comparison = compare_environment_fingerprints(
                        pre, post, tool_type=tool_type
                    )
                    self.c3_trace.append("c3_tool_outcome_unknown", {
                        "dispatch_id": dispatch_id,
                        "tool_name": tool_call.name,
                        "outcome_class": outcome.outcome_class.value,
                        "retry_disposition": outcome.retry_disposition.value,
                        "state_change": comparison.state_change.value,
                        "error_type": type(exc).__name__,
                    })
                    if is_agent_cancel:
                        from tau2.data_model.message import ToolMessage

                        status, observation_id = self._reconcile_cancel(tool_call, dispatch_id)
                        self._apply_decision(dispatch_id, observation_id, status)
                        self.num_errors += 1
                        ambiguous_result = ToolMessage(
                            id=_get(tool_call, "id", dispatch_id),
                            role="tool",
                            requestor=requestor,
                            content=(
                                "The environment raised after the cancellation dispatch; "
                                f"the outcome was independently classified as {status}. "
                                f"Exception: {type(exc).__name__}: {exc}"
                            ),
                            error=True,
                        )
                        results.append(_attach_context(ambiguous_result, status))
                        continue
                    raise

                post = capture_environment_fingerprint(self.environment)
                comparison = compare_environment_fingerprints(
                    pre, post, tool_type=tool_type
                )
                if not _get(tool_result, "error", False):
                    self.c3_cancel_baselines.pop(dispatch_id, None)
                else:
                    self.num_errors += 1
                outcome = assess_tool_outcome(
                    mutates_state=mutates_state,
                    response_received=True,
                    tool_error=bool(_get(tool_result, "error", False)),
                    tool_type=tool_type,
                )
                self.c3_trace.append("c3_tool_response_received", {
                    "dispatch_id": dispatch_id,
                    "tool_name": tool_call.name,
                    "tool_error": bool(_get(tool_result, "error", False)),
                    "outcome_class": outcome.outcome_class.value,
                    "retry_disposition": outcome.retry_disposition.value,
                    "state_change": comparison.state_change.value,
                })
                if _get(tool_result, "error", False) and is_agent_cancel:
                    status, observation_id = self._reconcile_cancel(tool_call, dispatch_id)
                    self._apply_decision(dispatch_id, observation_id, status)
                    tool_result = _attach_context(tool_result, status)
                results.append(tool_result)
            return results

    return IndependentTauBenchOrchestrator
