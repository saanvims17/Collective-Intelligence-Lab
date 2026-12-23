"""Minimal Qwen-backed agent runner and observable trace collector."""
from __future__ import annotations

import json
import uuid

from .budget import ResourceBudget
from .models import AgentEvent, EventStatus, TaskRecord
from .journal import ExecutionJournal
from .ollama import LocalQwenClient


AGENT_SYSTEM = (
    "You are an evidence-grounded task agent. Use only the supplied task and evidence. "
    "Return a concise answer and explicit evidence IDs. Do not invent evidence. "
    "Do not reveal hidden reasoning; provide only the requested result and concise justification."
)


def run_qwen_agent(client: LocalQwenClient, task: TaskRecord, *, run_id: str, agent_id: str, budget: ResourceBudget | None = None, journal: ExecutionJournal | None = None) -> tuple[dict, AgentEvent]:
    user_payload = {
        "task_id": task.task_id, "question": task.question,
        "evidence": list(task.evidence), "success_criteria": list(task.success_criteria),
        "output_contract": {"answer": "string", "evidence_ids": ["string"], "uncertainties": ["string"]},
    }
    schema = {
        "type": "object",
        "properties": {
            "answer": {"type": "string"},
            "evidence_ids": {"type": "array", "items": {"type": "string"}},
            "uncertainties": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["answer", "evidence_ids", "uncertainties"],
        "additionalProperties": False,
    }
    response = client.chat(
        [{"role": "system", "content": AGENT_SYSTEM},
         {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)}],
        schema=schema, budget=budget, journal=journal, call_label=agent_id,
    )
    content = response["message"].get("content")
    if not isinstance(content, str):
        raise ValueError("Qwen agent response content must be a string.")
    parsed = json.loads(content)
    if not isinstance(parsed, dict) or set(parsed) != {"answer", "evidence_ids", "uncertainties"}:
        raise ValueError("Qwen agent returned an invalid structured result.")
    known_ids = tuple(str(item.get("source_id")) for item in task.evidence)
    event = AgentEvent(
        event_id=uuid.uuid4().hex, task_id=task.task_id, run_id=run_id,
        agent_id=agent_id, step_index=0, event_type="agent_output",
        output_summary=parsed["answer"][:1000], claim_key="agent_answer",
        claim_value=parsed["answer"][:500],
        cited_evidence_ids=tuple(parsed["evidence_ids"]), known_evidence_ids=known_ids,
        metadata={"prompt_eval_count": response["prompt_eval_count"], "eval_count": response["eval_count"], "total_duration": response.get("total_duration")},
    )
    if journal is not None:
        journal.append("agent_event_recorded", event.model_dump(mode="json"))
    return parsed, event
