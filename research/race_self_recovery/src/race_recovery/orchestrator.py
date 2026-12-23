"""Fail-stop Qwen agent execution followed by Qwen aggregation.

Agent calls are deliberately dispatched sequentially. A client-side timeout or
transport error can leave a generation in an unknown state; dispatching sibling
requests concurrently would make it impossible to guarantee that no new request
is sent after that failure is observed.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import uuid

from .budget import ResourceBudget
from .journal import ExecutionJournal
from .models import AgentEvent, EventStatus, ExecutionState, TaskRecord
from .ollama import LocalQwenClient, OllamaError
from .runner import run_qwen_agent



class TaskExecutionFailure(RuntimeError):
    """Fail-stop exception carrying the observable partial execution record."""

    def __init__(self, message: str, *, run_id: str, task_id: str,
                 agent_outputs: list[dict], events: list[AgentEvent],
                 failed_stage: str, failed_agent_id: str,
                 budget_snapshot: dict | None = None,
                 evidence_ids: tuple[str, ...] = ()):
        super().__init__(message)
        self.run_id = run_id
        self.task_id = task_id
        self.agent_outputs = tuple(agent_outputs)
        self.events = tuple(events)
        self.failed_stage = failed_stage
        self.failed_agent_id = failed_agent_id
        self.budget_snapshot = budget_snapshot or {}
        self.state = ExecutionState(
            task_id=task_id, run_id=run_id, current_step=0,
            agent_status={event.agent_id: event.status.value for event in events},
            evidence_ids=evidence_ids,
            events=tuple(events),
        )


def _failure_event(task: TaskRecord, run_id: str, agent_id: str,
                   stage: str, exc: Exception) -> AgentEvent:
    return AgentEvent(
        event_id=uuid.uuid4().hex, task_id=task.task_id, run_id=run_id,
        agent_id=agent_id, step_index=0, event_type=f"{stage}_failure",
        status=EventStatus.UNKNOWN, error_type=type(exc).__name__,
        output_summary=str(exc)[:500],
        metadata={"outcome": "unknown_after_dispatch", "stage": stage},
    )

AGGREGATOR_SYSTEM = (
    "You are an evidence-grounded aggregator. Compare the supplied agent outputs, "
    "resolve conflicts only using the original task evidence, and do not invent facts. "
    "Return a concise final answer, supporting evidence IDs and unresolved uncertainties."
)


@dataclass(frozen=True)
class MultiAgentResult:
    run_id: str
    agent_outputs: tuple[dict, ...]
    final_output: dict | None
    state: ExecutionState
    input_tokens: int
    output_tokens: int


def _aggregate(client: LocalQwenClient, task: TaskRecord, outputs: list[dict], run_id: str, budget: ResourceBudget | None = None, journal: ExecutionJournal | None = None) -> tuple[dict, AgentEvent, int, int]:
    schema = {
        "type": "object",
        "properties": {
            "final_answer": {"type": "string"},
            "evidence_ids": {"type": "array", "items": {"type": "string"}},
            "uncertainties": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["final_answer", "evidence_ids", "uncertainties"],
        "additionalProperties": False,
    }
    payload = {
        "question": task.question, "evidence": list(task.evidence),
        "agent_outputs": outputs,
        "instruction": "Synthesize only claims supported by original evidence. Preserve unresolved disagreement as uncertainty.",
    }
    response = client.chat(
        [{"role": "system", "content": AGGREGATOR_SYSTEM},
         {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
        schema=schema, budget=budget, journal=journal, call_label="aggregator",
    )
    parsed = json.loads(response["message"]["content"])
    known_ids = tuple(str(item.get("source_id")) for item in task.evidence)
    event = AgentEvent(
        event_id=uuid.uuid4().hex, task_id=task.task_id, run_id=run_id,
        agent_id="aggregator", step_index=1, event_type="agent_output",
        output_summary=parsed["final_answer"][:1000],
        cited_evidence_ids=tuple(parsed["evidence_ids"]), known_evidence_ids=known_ids,
        metadata={"role": "aggregator", "prompt_eval_count": response["prompt_eval_count"], "eval_count": response["eval_count"]},
    )
    if journal is not None:
        journal.append("agent_event_recorded", event.model_dump(mode="json"))
    return parsed, event, response["prompt_eval_count"], response["eval_count"]


def run_multi_agent_task(client: LocalQwenClient, task: TaskRecord, *, agent_count: int = 3, budget: ResourceBudget | None = None, journal: ExecutionJournal | None = None, run_id: str | None = None) -> MultiAgentResult:
    if agent_count < 1 or agent_count > 8:
        raise ValueError("agent_count must be between 1 and 8")
    run_id = run_id or uuid.uuid4().hex
    if journal is not None:
        journal.append("task_execution_started", {"agent_count": agent_count})
    outputs: list[dict] = []
    events: list[AgentEvent] = []
    input_tokens = output_tokens = 0

    # Do not parallelize these calls: once an ambiguous failure is observed,
    # no subsequent agent or aggregator request may be dispatched.
    for index in range(1, agent_count + 1):
        agent_id = f"agent_{index}"
        try:
            parsed, event = run_qwen_agent(client, task, run_id=run_id, agent_id=agent_id, budget=budget, journal=journal)
            outputs.append({"agent_id": agent_id, **parsed})
            events.append(event)
            input_tokens += int(event.metadata["prompt_eval_count"])
            output_tokens += int(event.metadata["eval_count"])
        except OllamaError as exc:
            # Preserve the completed prefix and the ambiguous failed call.
            failed_event = _failure_event(task, run_id, agent_id, "agent", exc)
            events.append(failed_event)
            if journal is not None:
                journal.append("execution_failed", {"stage": "agent", "agent_id": agent_id, "error_type": type(exc).__name__, "error": str(exc)[:500]})
            raise TaskExecutionFailure(
                str(exc), run_id=run_id, task_id=task.task_id,
                agent_outputs=outputs, events=events, failed_stage="agent",
                failed_agent_id=agent_id,
                budget_snapshot=budget.snapshot() if budget else {},
                evidence_ids=tuple(str(item.get("source_id")) for item in task.evidence),
            ) from exc
        except Exception as exc:
            events.append(AgentEvent(
                event_id=uuid.uuid4().hex, task_id=task.task_id, run_id=run_id,
                agent_id=agent_id, step_index=0, event_type="agent_call",
                status=EventStatus.FAILED, error_type=type(exc).__name__,
                output_summary=str(exc)[:500],
            ))

    final_output = None
    if outputs:
        try:
            final_output, aggregate_event, in_tokens, out_tokens = _aggregate(client, task, outputs, run_id, budget=budget, journal=journal)
            events.append(aggregate_event)
            input_tokens += in_tokens
            output_tokens += out_tokens
        except OllamaError as exc:
            failed_event = _failure_event(task, run_id, "aggregator", "aggregation", exc)
            events.append(failed_event)
            if journal is not None:
                journal.append("execution_failed", {"stage": "aggregation", "agent_id": "aggregator", "error_type": type(exc).__name__, "error": str(exc)[:500]})
            raise TaskExecutionFailure(
                str(exc), run_id=run_id, task_id=task.task_id,
                agent_outputs=outputs, events=events, failed_stage="aggregation",
                failed_agent_id="aggregator",
                budget_snapshot=budget.snapshot() if budget else {},
                evidence_ids=tuple(str(item.get("source_id")) for item in task.evidence),
            ) from exc
        except Exception as exc:
            events.append(AgentEvent(
                event_id=uuid.uuid4().hex, task_id=task.task_id, run_id=run_id,
                agent_id="aggregator", step_index=1, event_type="aggregation_validation",
                status=EventStatus.FAILED, error_type=type(exc).__name__,
                output_summary=str(exc)[:500],
            ))

    state = ExecutionState(
        task_id=task.task_id, run_id=run_id, current_step=1,
        agent_status={event.agent_id: event.status.value for event in events},
        evidence_ids=tuple(str(item.get("source_id")) for item in task.evidence),
        events=tuple(events),
    )
    if journal is not None:
        journal.append("task_execution_completed", {"agent_outputs": len(outputs), "final_output_present": final_output is not None, "input_tokens": input_tokens, "output_tokens": output_tokens})
    return MultiAgentResult(
        run_id=run_id, agent_outputs=tuple(outputs), final_output=final_output,
        state=state, input_tokens=input_tokens, output_tokens=output_tokens,
    )
