"""Offline byte-size audit for deterministic initial C1 requests.

This module constructs the exact first C1 request shape without contacting
Ollama. Later requests contain model-generated state and remain protected by
the per-request runtime guard.
"""
from __future__ import annotations

import json
from typing import Mapping

from budget.guard import serialized_request_size_bytes
from checkpoint.schema import CheckpointStatus, ExecutionState, TaskData

from .ollama_executor import OLLAMA_C1_INSTRUCTIONS, OLLAMA_C1_JSON_SCHEMA


def audit_initial_checkpoint_requests(
    tasks: Mapping[str, TaskData],
    *,
    max_request_bytes: int,
) -> dict:
    """Measure each exact initial C1 request using the runtime byte estimator."""
    if type(max_request_bytes) is not int or max_request_bytes < 1:
        raise ValueError("max_request_bytes must be a positive integer.")

    initial_state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
    results = []
    for task_id, task in sorted(tasks.items()):
        messages = [
            {"role": "system", "content": OLLAMA_C1_INSTRUCTIONS},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "step_number": 1,
                        "task": task.model_dump(mode="json"),
                        "previous_observable_state": initial_state.model_dump(mode="json"),
                        "instruction": "Perform the next useful task step.",
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
            },
        ]
        request_bytes = serialized_request_size_bytes(
            messages,
            schema=OLLAMA_C1_JSON_SCHEMA,
            overhead_bytes=512,
        )

        # Diagnostic-only decomposition. Values are byte counts, not content;
        # the task, evidence, prompt, schema, and request remain unchanged.
        task_payload = task.model_dump(mode="json")
        evidence_sizes = []
        for evidence in task.evidence:
            content = evidence.content
            title, separator, passage = content.partition("\\nPassage: ")
            evidence_sizes.append(
                {
                    "source_id": evidence.source_id,
                    "serialized_evidence_bytes": len(
                        json.dumps(
                            {"source_id": evidence.source_id, "content": content},
                            ensure_ascii=False,
                            separators=(",", ":"),
                        ).encode("utf-8")
                    ),
                    "content_bytes": len(content.encode("utf-8")),
                    "title_bytes": len(title.removeprefix("Title: ").encode("utf-8")),
                    "passage_bytes": len(
                        (passage if separator else content).encode("utf-8")
                    ),
                }
            )
        evidence_sizes.sort(
            key=lambda item: item["serialized_evidence_bytes"], reverse=True
        )
        request_components = {
            "messages_json_bytes": len(
                json.dumps(
                    messages, ensure_ascii=False, separators=(",", ":")
                ).encode("utf-8")
            ),
            "system_prompt_bytes": len(OLLAMA_C1_INSTRUCTIONS.encode("utf-8")),
            "user_message_json_bytes": len(
                messages[1]["content"].encode("utf-8")
            ),
            "schema_json_bytes": len(
                json.dumps(
                    OLLAMA_C1_JSON_SCHEMA,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            ),
            "fixed_overhead_bytes": 512,
        }
        request_components["estimator_total_bytes"] = (
            request_components["messages_json_bytes"]
            + request_components["schema_json_bytes"]
            + request_components["fixed_overhead_bytes"]
        )
        task_components = {
            "question_bytes": len(task.question.encode("utf-8")),
            "success_criteria_bytes": len(
                json.dumps(
                    list(task.success_criteria),
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            ),
            "evidence_count": len(task.evidence),
            "evidence_content_bytes": sum(
                item["content_bytes"] for item in evidence_sizes
            ),
            "evidence_serialized_bytes": sum(
                item["serialized_evidence_bytes"] for item in evidence_sizes
            ),
            "largest_evidence_items": evidence_sizes[:5],
            "serialized_task_object_bytes": len(
                json.dumps(
                    task_payload, ensure_ascii=False, separators=(",", ":")
                ).encode("utf-8")
            ),
        }
        results.append(
            {
                "task_id": task_id,
                "request_bytes": request_bytes,
                "limit_bytes": max_request_bytes,
                "within_limit": request_bytes <= max_request_bytes,
                "headroom_bytes": max_request_bytes - request_bytes,
                "request_components": request_components,
                "task_components": task_components,
            }
        )

    sizes = [item["request_bytes"] for item in results]
    oversized = [item for item in results if not item["within_limit"]]
    return {
        "scope": "exact_initial_c1_checkpoint_requests_only",
        "model_calls_made": 0,
        "request_count": len(results),
        "limit_bytes": max_request_bytes,
        "max_request_bytes": max(sizes, default=0),
        "min_request_bytes": min(sizes, default=0),
        "oversized_count": len(oversized),
        "oversized_task_ids": [item["task_id"] for item in oversized],
        "requests": results,
        "later_generated_state_requests": (
            "Not statically predictable before inference; each remains subject "
            "to the existing per-request byte guard before dispatch."
        ),
    }
