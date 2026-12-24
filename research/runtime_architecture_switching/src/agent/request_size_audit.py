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
        results.append(
            {
                "task_id": task_id,
                "request_bytes": request_bytes,
                "limit_bytes": max_request_bytes,
                "within_limit": request_bytes <= max_request_bytes,
                "headroom_bytes": max_request_bytes - request_bytes,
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
}
