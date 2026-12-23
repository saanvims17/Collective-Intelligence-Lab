"""Parallel Qwen agent execution followed by Qwen aggregation."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import json
import uuid

from .models import AgentEvent, EventStatus, ExecutionState, TaskRecord
from .ollama import LocalQwenClient, OllamaError
from .runner import run_qwen_agent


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


def _aggregate(client: LocalQwenClient, task: TaskRecord, outputs: list[dict], run_id: str) -> tuple[dict, AgentEvent, int, int]:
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
        schema=schema,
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
    return parsed, event, response["prompt_eval_count"], response["eval_count"]


def run_multi_agent_task(client: LocalQwenClient, task: TaskRecord, *, agent_count: int = 3) -> MultiAgentResult:
    if agent_count < 1 or agent_count > 8:
        raise ValueError("agent_count must be between 1 and 8")
    run_id = uuid.uuid4().hex
    outputs: list[dict] = []
    events: list[AgentEvent] = []
    input_tokens = output_tokens = 0

    with ThreadPoolExecutor(max_workers=agent_count) as pool:
        futures = {
            pool.submit(run_qwen_agent, client, task, run_id=run_id, agent_id=f"agent_{i}"): f"agent_{i}"
            for i in range(1, agent_count + 1)
        }
        for future in as_completed(futures):
            agent_id = futures[future]
            try:
                parsed, event = future.result()
                outputs.append({"agent_id": agent_id, **parsed})
                events.append(event)
                input_tokens += int(event.metadata["prompt_eval_count"])
                output_tokens += int(event.metadata["eval_count"])
            except OllamaError:
                # An ambiguous post-dispatch failure halts the task; do not
                # continue issuing sibling calls or retry the failed request.
                raise
            except Exception as exc:
                events.append(AgentEvent(
                    event_id=uuid.uuid4().hex, task_id=task.task_id, run_id=run_id,
                    agent_id=agent_id, step_index=0, event_type="agent_call",
                    status=EventStatus.FAILED, error_type=type(exc).__name__,
                    output_summary=str(exc)[:500],
                ))

    outputs.sort(key=lambda item: item["agent_id"])
    events.sort(key=lambda item: item.agent_id)
    final_output = None
    if outputs:
        try:
            final_output, aggregate_event, in_tokens, out_tokens = _aggregate(client, task, outputs, run_id)
            events.append(aggregate_event)
            input_tokens += in_tokens
            output_tokens += out_tokens
        except OllamaError:
            raise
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
    return MultiAgentResult(
        run_id=run_id, agent_outputs=tuple(outputs), final_output=final_output,
        state=state, input_tokens=input_tokens, output_tokens=output_tokens,
    )
