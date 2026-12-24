"""Optional τ-bench half-duplex bridge backed only by the local Qwen client.

This module does not import τ-bench at module import time. The integration stays
optional, so the offline RACE baseline works without τ-bench installed.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from .budget import ResourceBudget
from .journal import ExecutionJournal
from .ollama import LocalQwenClient
from .tau_bench_safety import assess_tool_outcome
from .tau_bench_reconciliation import (
    BenchmarkToolBudget,
    BenchmarkToolBudgetError,
    capture_environment_fingerprint,
    compare_environment_fingerprints,
    PostconditionStatus,
    PostconditionVerification,
    ReconciliationObservation,
    TauBenchReconciliationObserver,
)


@dataclass
class TauBenchAgentState:
    """Conversation state owned by one τ-bench agent instance."""

    system_messages: list[Any] = field(default_factory=list)
    messages: list[Any] = field(default_factory=list)


def _get(value: Any, name: str, default: Any = None) -> Any:
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def _tool_call_to_ollama(call: Any) -> dict:
    arguments = _get(call, "arguments", {})
    if not isinstance(arguments, dict):
        raise ValueError("τ-bench tool-call arguments must be an object.")
    return {
        "id": _get(call, "id", ""),
        "type": "function",
        "function": {"name": _get(call, "name"), "arguments": arguments},
    }


def _message_to_ollama(message: Any) -> dict:
    role = _get(message, "role")
    content = _get(message, "content")
    if role not in {"system", "user", "assistant", "tool"}:
        raise ValueError(f"Unsupported τ-bench message role: {role!r}")

    # ToolMessage is a separate τ-bench model and carries requestor/id fields.
    if role == "tool":
        requestor = _get(message, "requestor", "assistant")
        if requestor == "assistant":
            return {
                "role": "tool",
                "tool_call_id": _get(message, "id", ""),
                "content": "" if content is None else str(content),
            }
        # User-side tool results are context from the simulated caller, not
        # tool responses to a Qwen-issued assistant tool call.
        return {
            "role": "user",
            "content": f"[Caller-side tool result]\n{'' if content is None else content}",
        }

    result = {"role": role, "content": "" if content is None else str(content)}
    tool_calls = _get(message, "tool_calls")
    if tool_calls:
        if role != "assistant":
            raise ValueError("Only assistant-originated τ-bench tool calls can be forwarded.")
        result["tool_calls"] = [_tool_call_to_ollama(call) for call in tool_calls]
    return result


def to_ollama_messages(messages: list[Any]) -> list[dict]:
    """Convert τ-bench messages into Ollama chat messages, preserving order."""
    converted: list[dict] = []
    for message in messages:
        if _get(message, "role") == "tool" and _get(message, "tool_messages") is not None:
            converted.extend(_message_to_ollama(item) for item in _get(message, "tool_messages"))
        else:
            converted.append(_message_to_ollama(message))
    return converted


def to_ollama_tools(tools: list[Any]) -> list[dict]:
    """Convert τ-bench Tool objects to Ollama's OpenAI-compatible tool schema."""
    schemas = []
    for tool in tools:
        schema = _get(tool, "openai_schema")
        if callable(schema):
            schema = schema()
        if not isinstance(schema, dict) or schema.get("type") != "function":
            raise ValueError("Each τ-bench tool must expose an OpenAI-compatible function schema.")
        schemas.append(schema)
    return schemas


def _build_assistant_message(response_message: dict, assistant_message_type: Any,
                             tool_call_type: Any) -> Any:
    content = response_message.get("content")
    raw_calls = response_message.get("tool_calls") or []
    calls = []
    for raw in raw_calls:
        function = raw.get("function") if isinstance(raw, dict) else None
        if not isinstance(function, dict) or not isinstance(function.get("name"), str):
            raise ValueError("Ollama returned a malformed tool call.")
        arguments = function.get("arguments", {})
        if isinstance(arguments, str):
            arguments = json.loads(arguments)
        if not isinstance(arguments, dict):
            raise ValueError("Ollama tool-call arguments must decode to an object.")
        calls.append(tool_call_type(
            id=raw.get("id") or uuid.uuid4().hex,
            name=function["name"],
            arguments=arguments,
            requestor="assistant",
        ))
    if content is not None and not isinstance(content, str):
        raise ValueError("Ollama assistant content must be a string or null.")
    return assistant_message_type(
        role="assistant",
        content=content,
        tool_calls=calls or None,
    )


def build_tau2_agent_class(
    client: LocalQwenClient,
    *,
    budget: ResourceBudget,
    journal: Any,
):
    """Create a τ-bench HalfDuplexAgent class without importing τ-bench eagerly.

    The caller must supply a preflighted per-task budget and an open durable
    journal. No unbudgeted or unjournaled generation is allowed by this bridge.
    No provider name, hosted fallback, or implicit retry is introduced here.
    """
    try:
        from tau2.agent.base_agent import HalfDuplexAgent
        from tau2.data_model.message import AssistantMessage, SystemMessage, ToolCall
    except ImportError as exc:
        raise RuntimeError(
            "τ-bench is optional. Install the pinned τ-bench 2.0 package to use this adapter."
        ) from exc

    class LocalQwenTauBenchAgent(HalfDuplexAgent[TauBenchAgentState]):
        def __init__(self, tools: list[Any], domain_policy: str):
            super().__init__(tools=tools, domain_policy=domain_policy)
            self._tool_schemas = to_ollama_tools(tools)
            # Expose the exact task-level budget for construction-time parity checks.
            self._race_budget = budget

        def get_init_state(self, message_history: list[Any] | None = None) -> TauBenchAgentState:
            system_prompt = (
                "You are a customer-service agent operating in the supplied benchmark "
                "environment. Follow the domain policy and use tools when required.\n\n"
                f"## Domain policy\n{self.domain_policy}"
            )
            return TauBenchAgentState(
                system_messages=[SystemMessage(role="system", content=system_prompt)],
                messages=list(message_history or []),
            )

        def generate_next_message(self, message: Any, state: TauBenchAgentState):
            state.messages.append(message)
            history = to_ollama_messages(state.system_messages + state.messages)
            response = client.chat(
                history,
                tools=self._tool_schemas,
                budget=budget,
                journal=journal,
                call_label="tau_bench_agent_turn",
            )
            assistant = _build_assistant_message(
                response.get("message", {}), AssistantMessage, ToolCall
            )
            journal.append("tau_bench_agent_turn_completed", {
                    "call_label": "tau_bench_agent_turn",
                    "prompt_eval_count": response.get("prompt_eval_count"),
                    "eval_count": response.get("eval_count"),
                    "tool_call_count": len(assistant.tool_calls or []),
                    "assistant_content_present": bool(assistant.content),
                })
            state.messages.append(assistant)
            return assistant, state

    return LocalQwenTauBenchAgent



def _tool_call_fingerprint(tool_call: Any) -> str:
    """Hash tool arguments without copying potentially sensitive values to the journal."""
    canonical = json.dumps(
        _get(tool_call, "arguments", {}),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _attach_reconciliation_context(
    tool_result: Any, status: str, *, operation: str = "cancellation",
    tool_name: str = "cancel_reservation",
) -> Any:
    """Pass deterministic recovery status to the agent without changing tool state."""
    guidance = {
        "verified": (
            f"The {operation} postcondition was independently verified. Do not call "
            f"{tool_name} again. You may tell the user the order cancellation is confirmed "
            "and its associated refund is recorded in the benchmark ledger; do not imply "
            "external payment settlement."
        ),
        "not_verified": (
            f"The {operation} postcondition was not verified. Do not claim success and "
            "do not retry the mutation automatically. Tell the user the operation "
            "could not be confirmed and advise them to check its status."
        ),
        "inconclusive": (
            f"The {operation} outcome could not be determined. Do not claim success or "
            "failure and do not retry the mutation. Tell the user completion could "
            "not be verified and advise them to check its status."
        ),
    }
    normalized = str(status).lower()
    instruction = guidance.get(
        normalized,
        f"The {operation} outcome is unknown. Do not claim success or failure and do "
        "not retry the mutation. Tell the user the status could not be verified."
    )
    original_content = _get(tool_result, "content", "")
    content = (
        f"{'' if original_content is None else str(original_content)}"
        "\n\n[RACE controller context; not a tool result]\n"
        f"reconciliation_status: {normalized}\n{instruction}"
    )

    model_copy = getattr(tool_result, "model_copy", None)
    if callable(model_copy):
        return model_copy(update={"content": content})
    if isinstance(tool_result, dict):
        updated = dict(tool_result)
        updated["content"] = content
        return updated
    from copy import copy
    updated = copy(tool_result)
    setattr(updated, "content", content)
    return updated


def build_journaled_tau2_orchestrator_class():
    """Return τ-bench's native Orchestrator with durable tool-call journaling.

    The native environment still executes every tool and creates every
    ToolMessage. This subclass only adds write-ahead and outcome records around
    that exact call boundary. It does not retry or replay a tool operation.

    A tool error returned by τ-bench is recorded as a received response, not as
    proof that no state mutation occurred. A Python exception escaping the
    environment call is recorded as an unknown outcome. On process death after
    dispatch, the unmatched dispatch remains unresolved in the write-ahead log.
    """
    try:
        from tau2.orchestrator.orchestrator import Orchestrator
    except ImportError as exc:
        raise RuntimeError(
            "τ-bench is optional. Install the pinned τ-bench 2.0 package to use this adapter."
        ) from exc

    class JournaledTauBenchOrchestrator(Orchestrator):
        def __init__(
            self, *args: Any, journal: ExecutionJournal,
            tool_budget: BenchmarkToolBudget, **kwargs: Any
        ):
            super().__init__(*args, **kwargs)
            self.race_journal = journal
            self.race_tool_budget = tool_budget
            self.race_reconciliation_observer = TauBenchReconciliationObserver(
                environment=self.environment,
                journal=journal,
                tool_budget=tool_budget,
            )
            from .condition_controllers import RaceRuntimeAssuranceController
            self.race_model_budget = getattr(
                getattr(self, "agent", None), "_race_budget", None
            )
            self.race_controller = RaceRuntimeAssuranceController(journal)
            # Results are exposed to the caller/recovery policy; this adapter
            # records evidence but never initiates a retry or mutation.
            self.race_reconciliation_results: list[dict[str, Any]] = []
            # Baselines are held in memory and bound to exactly one dispatch.
            self.race_cancel_baselines: dict[str, Any] = {}

        def _reconcile_ambiguous_cancel(self, tool_call: Any, *, dispatch_id: str) -> None:
            if (
                tool_call.name != "cancel_reservation"
                or getattr(tool_call, "requestor", "assistant") != "assistant"
            ):
                return
            arguments = getattr(tool_call, "arguments", None)
            reservation_id = arguments.get("reservation_id") if isinstance(arguments, dict) else None
            if not isinstance(reservation_id, str) or not reservation_id.strip():
                result = {
                    "dispatch_id": dispatch_id,
                    "verification_status": PostconditionStatus.INCONCLUSIVE.value,
                    "reason": "Cancellation call did not contain a readable reservation_id.",
                    "observation": None,
                }
                self.race_reconciliation_results.append(result)
                self.race_journal.append("cancel_reconciliation_unavailable", {
                    "dispatch_id": dispatch_id,
                    "reason": "missing_reservation_id",
                    "verification_status": result["verification_status"],
                })
                return
            try:
                baseline = self.race_cancel_baselines.pop(dispatch_id, None)
                if baseline is None:
                    raise RuntimeError("Dispatch-bound pre-mutation baseline is unavailable.")
                observation = self.race_reconciliation_observer.verify_cancel_reservation(
                    reservation_id=reservation_id,
                    pre_mutation_reservation=baseline.snapshot,
                    pre_mutation_observation_sha256=baseline.observation_sha256,
                    pre_mutation_observation_id=baseline.observation_id,
                    pre_mutation_dispatch_id=baseline.dispatch_id,
                    dispatch_id=dispatch_id,
                )
                result = {
                    "dispatch_id": dispatch_id,
                    "verification_status": observation.verification.status.value,
                    "reason": observation.verification.reason,
                    "observation": observation,
                    "baseline_observation_id": baseline.observation_id,
                    "baseline_observation_sha256": baseline.observation_sha256,
                }
                self.race_reconciliation_results.append(result)
                self.race_journal.append("cancel_reconciliation_attached_to_recovery_context", {
                    "dispatch_id": dispatch_id,
                    "observation_id": observation.observation_id,
                    "verification_status": observation.verification.status.value,
                    "observation_sha256": observation.observation_sha256,
                    "tool_call_number": observation.tool_call_number,
                })
            except Exception as exc:
                # Includes fail-closed tool metadata and budget exhaustion.
                # No second observation is attempted.
                result = {
                    "dispatch_id": dispatch_id,
                    "verification_status": PostconditionStatus.INCONCLUSIVE.value,
                    "reason": type(exc).__name__,
                    "observation": None,
                }
                self.race_reconciliation_results.append(result)
                self.race_journal.append("cancel_reconciliation_unavailable", {
                    "dispatch_id": dispatch_id,
                    "error_type": type(exc).__name__,
                    "verification_status": result["verification_status"],
                })

        def _reconcile_ambiguous_retail_cancel(self, tool_call: Any, *, dispatch_id: str) -> None:
            if (
                tool_call.name != "cancel_pending_order"
                or getattr(tool_call, "requestor", "assistant") != "assistant"
            ):
                return
            arguments = getattr(tool_call, "arguments", None)
            order_id = arguments.get("order_id") if isinstance(arguments, dict) else None
            if not isinstance(order_id, str) or not order_id.strip():
                result = {
                    "dispatch_id": dispatch_id,
                    "verification_status": PostconditionStatus.INCONCLUSIVE.value,
                    "reason": "Cancellation call did not contain a readable order_id.",
                    "observation": None,
                    "operation": "retail_order_cancellation_refund",
                }
                self.race_reconciliation_results.append(result)
                self.race_journal.append("retail_cancel_reconciliation_unavailable", {
                    "dispatch_id": dispatch_id,
                    "reason": "missing_order_id",
                    "verification_status": result["verification_status"],
                })
                return
            try:
                observation = self.race_reconciliation_observer.verify_cancel_pending_order(
                    order_id=order_id
                )
                result = {
                    "dispatch_id": dispatch_id,
                    "verification_status": observation.verification.status.value,
                    "reason": observation.verification.reason,
                    "observation": observation,
                    "operation": "retail_order_cancellation_refund",
                }
                self.race_reconciliation_results.append(result)
                self.race_journal.append("retail_cancel_reconciliation_attached_to_recovery_context", {
                    "dispatch_id": dispatch_id,
                    "observation_id": observation.observation_id,
                    "verification_status": observation.verification.status.value,
                    "observation_sha256": observation.observation_sha256,
                    "tool_call_number": observation.tool_call_number,
                })
            except Exception as exc:
                result = {
                    "dispatch_id": dispatch_id,
                    "verification_status": PostconditionStatus.INCONCLUSIVE.value,
                    "reason": type(exc).__name__,
                    "observation": None,
                    "operation": "retail_order_cancellation_refund",
                }
                self.race_reconciliation_results.append(result)
                self.race_journal.append("retail_cancel_reconciliation_unavailable", {
                    "dispatch_id": dispatch_id,
                    "error_type": type(exc).__name__,
                    "verification_status": result["verification_status"],
                })

        def build_recovery_plan(self, diagnosis: Any, state: Any, *, dispatch_id: str):
            """Build a policy plan constrained by this run's cancellation evidence."""
            from .policy import select_recovery_plan_with_reconciliation

            matching = [
                item for item in self.race_reconciliation_results
                if item.get("dispatch_id") == dispatch_id
            ]
            # Exactly one result must bind to this dispatch. Conflicting or
            # duplicated records are ambiguous evidence, not a last-write-wins
            # opportunity to promote an unsafe dispatch to VERIFIED.
            status = (
                matching[0].get("verification_status")
                if len(matching) == 1
                else None
            )
            plan = select_recovery_plan_with_reconciliation(
                diagnosis, state, reconciliation_status=status
            )
            self.race_journal.append("recovery_plan_selected_with_reconciliation", {
                "dispatch_id": dispatch_id,
                "reconciliation_status": status,
                "actions": [action.value for action in plan.actions],
                "failure_id": plan.failure_id,
                "plan_id": plan.plan_id,
            })
            return plan

        def _apply_c4_decision(self, dispatch_id: str) -> None:
            matching = [
                item for item in self.race_reconciliation_results
                if item.get("dispatch_id") == dispatch_id
            ]
            if len(matching) != 1:
                status = PostconditionStatus.INCONCLUSIVE.value
                observation_id = f"unavailable-{dispatch_id}"
            else:
                item = matching[0]
                status = item.get("verification_status")
                observation = item.get("observation")
                observation_id = getattr(
                    observation, "observation_id", f"unavailable-{dispatch_id}"
                )
                if status not in {
                    PostconditionStatus.VERIFIED.value,
                    PostconditionStatus.NOT_VERIFIED.value,
                    PostconditionStatus.INCONCLUSIVE.value,
                }:
                    status = PostconditionStatus.INCONCLUSIVE.value
            model_budget = self.race_model_budget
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
            from .models import (
                ExecutionState, FailureCategory, FailureDiagnosis, RecoveryAction,
            )
            from .condition_controllers import DispatchVerification
            diagnosis = FailureDiagnosis(
                failure_id=f"failure-{dispatch_id}",
                category=FailureCategory.TOOL_EXECUTION,
                severity="medium",
                rationale="Native τ-bench cancellation tool returned an ambiguous outcome.",
                safe_actions=(RecoveryAction.CONTINUE, RecoveryAction.STOP),
            )
            state = ExecutionState(
                task_id=str(getattr(getattr(self, "task", None), "id", "unknown-task")),
                run_id=str(getattr(self, "simulation_id", "unknown-run")),
                resource_calls_remaining=calls_remaining,
                resource_tokens_remaining=tokens_remaining,
            )
            decision = self.race_controller.decide(
                diagnosis,
                state,
                DispatchVerification(
                    dispatch_id=dispatch_id,
                    observation_id=observation_id,
                    status=status,
                ),
            )
            self.race_journal.append("c4_runtime_assurance_decision", {
                "dispatch_id": dispatch_id,
                "observation_id": observation_id,
                "verification_status": status,
                "actions": [action.value for action in decision.actions],
                "rationale": decision.rationale,
            })
            if RecoveryAction.STOP in decision.actions:
                self.done = True
                try:
                    from tau2.data_model.simulation import TerminationReason
                    self.termination_reason = TerminationReason.AGENT_ERROR
                except ImportError:
                    self.termination_reason = "agent_error"

        def _execute_tool_calls(self, tool_calls: list[Any]) -> list[Any]:
            tool_results = []
            for tool_call in tool_calls:
                if getattr(self, "done", False):
                    tool_results.append(ToolMessage(
                        id=getattr(tool_call, "id", uuid.uuid4().hex),
                        role="tool",
                        requestor=getattr(tool_call, "requestor", "assistant"),
                        content="Rejected: an earlier recovery decision stopped execution.",
                        error=True, execution_status="rejected",
                    ))
                    continue
                needs_cancel_baseline = (
                    tool_call.name == "cancel_reservation"
                    and getattr(tool_call, "requestor", "assistant") == "assistant"
                )
                tool_call_number = None
                if not needs_cancel_baseline:
                    try:
                        tool_call_number = self.race_tool_budget.reserve_call(
                            tool_name=tool_call.name,
                            call_kind=(
                                "user" if getattr(tool_call, "requestor", "assistant") == "user"
                                else "agent"
                            ),
                        )
                    except BenchmarkToolBudgetError:
                        self.race_journal.append("benchmark_tool_budget_exhausted", {
                            "tool_call_id": tool_call.id,
                            "tool_name": tool_call.name,
                            "budget": self.race_tool_budget.snapshot(),
                        })
                        raise
                # Capture both DB mutation and the toolkit's declared operation
                # type. GENERIC is not synonymous with READ or retry-safe.
                try:
                    declared_tool_type = self.environment.tools.tool_type(
                        tool_call.name
                    )
                    tool_type = getattr(declared_tool_type, "value", declared_tool_type)
                    tool_type = str(tool_type).lower()
                except Exception:
                    tool_type = "generic"

                try:
                    mutates_state = bool(
                        self.environment._is_mutating_tool(tool_call.name)
                    )
                except Exception:
                    try:
                        mutates_state = bool(
                            self.environment.tools.tool_mutates_state(tool_call.name)
                        )
                    except Exception:
                        # Unknown tool semantics are treated as potentially mutating.
                        mutates_state = True

                dispatch_id = uuid.uuid4().hex
                if (
                    tool_call.name == "cancel_reservation"
                    and getattr(tool_call, "requestor", "assistant") == "assistant"
                ):
                    arguments = _get(tool_call, "arguments", {})
                    reservation_id = arguments.get("reservation_id") if isinstance(arguments, dict) else None
                    try:
                        if tool_type != "write" or not mutates_state:
                            raise RuntimeError("Cancellation mutation is not confirmed WRITE/mutating.")
                        baseline = self.race_reconciliation_observer.capture_cancel_reservation_baseline(
                            reservation_id=reservation_id, dispatch_id=dispatch_id
                        )
                        self.race_cancel_baselines[dispatch_id] = baseline
                        # The baseline read is the first dispatched call. Reserve
                        # the mutation only after that evidence has been captured.
                        tool_call_number = self.race_tool_budget.reserve_call(
                            tool_name=tool_call.name, call_kind="agent"
                        )
                    except Exception as exc:
                        self.race_journal.append("cancellation_dispatch_blocked_without_baseline", {
                            "dispatch_id": dispatch_id,
                            "tool_name": tool_call.name,
                            "error_type": type(exc).__name__,
                            "budget": self.race_tool_budget.snapshot(),
                        })
                        raise RuntimeError(
                            "cancel_reservation blocked because a valid pre-mutation baseline was unavailable."
                        ) from exc

                pre_fingerprint = capture_environment_fingerprint(self.environment)
                self.race_journal.append("benchmark_tool_dispatching", {
                    "dispatch_id": dispatch_id,
                    "tool_call_number": tool_call_number,
                    "tool_call_id": tool_call.id,
                    "tool_name": tool_call.name,
                    "requestor": tool_call.requestor,
                    "arguments_sha256": _tool_call_fingerprint(tool_call),
                    "mutates_state": mutates_state,
                    "tool_type": tool_type,
                    "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
                    "pre_user_db_sha256": pre_fingerprint.user_db_hash,
                    "fingerprint_error_type": pre_fingerprint.error_type,
                })
                try:
                    tool_result = self.environment.get_response(tool_call)
                except Exception as exc:
                    post_fingerprint = capture_environment_fingerprint(self.environment)
                    reconciliation = compare_environment_fingerprints(
                        pre_fingerprint, post_fingerprint, tool_type=tool_type
                    )
                    assessment = assess_tool_outcome(
                        mutates_state=mutates_state,
                        response_received=False,
                        tool_type=tool_type,
                    )
                    self.race_journal.append("benchmark_tool_outcome_unknown", {
                        "dispatch_id": dispatch_id,
                        "tool_call_id": tool_call.id,
                        "tool_name": tool_call.name,
                        "mutates_state": mutates_state,
                        "tool_type": tool_type,
                        "outcome_class": assessment.outcome_class.value,
                        "retry_disposition": assessment.retry_disposition.value,
                        "state_change": reconciliation.state_change.value,
                        "postcondition_verification_required": reconciliation.postcondition_verification_required,
                        "post_agent_db_sha256": post_fingerprint.agent_db_hash,
                        "post_user_db_sha256": post_fingerprint.user_db_hash,
                        "fingerprint_error_type": post_fingerprint.error_type,
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                    })
                    self._reconcile_ambiguous_cancel(tool_call, dispatch_id=dispatch_id)
                    self._reconcile_ambiguous_retail_cancel(tool_call, dispatch_id=dispatch_id)
                    is_c4_cancel = (
                        getattr(tool_call, "requestor", "assistant") == "assistant"
                        and tool_call.name in {"cancel_reservation", "cancel_pending_order"}
                    )
                    if is_c4_cancel:
                        from tau2.data_model.message import ToolMessage

                        self._apply_c4_decision(dispatch_id)
                        matching = [
                            item for item in self.race_reconciliation_results
                            if item.get("dispatch_id") == dispatch_id
                        ]
                        status = (
                            matching[-1].get("verification_status")
                            if matching else PostconditionStatus.INCONCLUSIVE.value
                        )
                        self.num_errors += 1
                        ambiguous_result = ToolMessage(
                            id=getattr(tool_call, "id", dispatch_id),
                            role="tool",
                            requestor=getattr(tool_call, "requestor", "assistant"),
                            content=(
                                "The environment raised after the cancellation dispatch; "
                                f"the RACE verifier classified the outcome as {status}. "
                                f"Exception: {type(exc).__name__}: {exc}"
                            ),
                            error=True,
                        )
                        tool_results.append(
                            _attach_reconciliation_context(ambiguous_result, status)
                        )
                        continue
                    raise

                post_fingerprint = capture_environment_fingerprint(self.environment)
                reconciliation = compare_environment_fingerprints(
                    pre_fingerprint, post_fingerprint, tool_type=tool_type
                )
                if not tool_result.error:
                    # A successful response needs no post-outcome reconciliation.
                    self.race_cancel_baselines.pop(dispatch_id, None)
                if tool_result.error:
                    self.num_errors += 1
                assessment = assess_tool_outcome(
                    mutates_state=mutates_state,
                    response_received=True,
                    tool_error=bool(tool_result.error),
                    tool_type=tool_type,
                )
                self.race_journal.append("benchmark_tool_response_received", {
                    "dispatch_id": dispatch_id,
                    "tool_call_id": tool_call.id,
                    "tool_name": tool_call.name,
                    "mutates_state": mutates_state,
                    "tool_type": tool_type,
                    "tool_error": bool(tool_result.error),
                    "outcome_class": assessment.outcome_class.value,
                    "retry_disposition": assessment.retry_disposition.value,
                    "state_change": reconciliation.state_change.value,
                    "postcondition_verification_required": reconciliation.postcondition_verification_required,
                    "pre_agent_db_sha256": pre_fingerprint.agent_db_hash,
                    "post_agent_db_sha256": post_fingerprint.agent_db_hash,
                    "pre_user_db_sha256": pre_fingerprint.user_db_hash,
                    "post_user_db_sha256": post_fingerprint.user_db_hash,
                    "fingerprint_error_type": post_fingerprint.error_type,
                    "execution_status": tool_result.execution_status,
                    "response_sha256": hashlib.sha256(
                        (tool_result.content or "").encode("utf-8")
                    ).hexdigest(),
                })
                if tool_result.error:
                    self._reconcile_ambiguous_cancel(tool_call, dispatch_id=dispatch_id)
                    self._reconcile_ambiguous_retail_cancel(tool_call, dispatch_id=dispatch_id)
                    if getattr(tool_call, "requestor", "assistant") == "assistant":
                        if tool_call.name in {"cancel_reservation", "cancel_pending_order"}:
                            self._apply_c4_decision(dispatch_id)
                        matching = [
                            item for item in self.race_reconciliation_results
                            if item.get("dispatch_id") == dispatch_id
                        ]
                        if matching:
                            latest = matching[-1]
                            if latest.get("operation") == "retail_order_cancellation_refund":
                                tool_result = _attach_reconciliation_context(
                                    tool_result,
                                    latest["verification_status"],
                                    operation="order cancellation and refund",
                                    tool_name="cancel_pending_order",
                                )
                            elif tool_call.name == "cancel_reservation":
                                tool_result = _attach_reconciliation_context(
                                    tool_result, latest["verification_status"]
                                )
                tool_results.append(tool_result)
            return tool_results

    return JournaledTauBenchOrchestrator
