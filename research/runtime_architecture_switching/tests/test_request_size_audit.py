import json

from agent.ollama_executor import OLLAMA_C1_INSTRUCTIONS, OLLAMA_C1_JSON_SCHEMA
from agent.request_size_audit import audit_initial_checkpoint_requests
from budget.guard import serialized_request_size_bytes
from checkpoint.schema import CheckpointStatus, ExecutionState, Evidence, TaskData


def test_initial_checkpoint_audit_matches_runtime_request_estimator():
    task = TaskData(
        question="Which city hosted the event?",
        evidence=(
            Evidence(source_id="S1", content="Title: Event\nPassage: The event was in Mysuru."),
            Evidence(source_id="S2", content="Title: Venue\nPassage: The venue was in Karnataka."),
        ),
        success_criteria=("Use supplied passages.", "Cite evidence IDs."),
    )
    audit = audit_initial_checkpoint_requests(
        {"task-1": task},
        max_request_bytes=16384,
    )

    initial_state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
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
    expected = serialized_request_size_bytes(
        messages,
        schema=OLLAMA_C1_JSON_SCHEMA,
        overhead_bytes=512,
    )

    assert audit["model_calls_made"] == 0
    assert audit["request_count"] == 1
    assert audit["requests"][0]["request_bytes"] == expected
    assert audit["requests"][0]["within_limit"] is True
    request_components = audit["requests"][0]["request_components"]
    assert request_components["estimator_total_bytes"] == expected
    assert request_components["fixed_overhead_bytes"] == 512
    components = audit["requests"][0]["task_components"]
    assert components["evidence_count"] == 2
    assert components["evidence_content_bytes"] > 0
    assert components["serialized_task_object_bytes"] > 0
    assert components["largest_evidence_items"][0]["source_id"] in {"S1", "S2"}
    assert "Passage" not in json.dumps(components)


def test_initial_checkpoint_audit_reports_oversized_task_without_dispatch():
    task = TaskData(
        question="Q" * 20000,
        evidence=(),
        success_criteria=("Use supplied passages.",),
    )
    audit = audit_initial_checkpoint_requests(
        {"large-task": task},
        max_request_bytes=16384,
    )

    assert audit["model_calls_made"] == 0
    assert audit["oversized_count"] == 1
    assert audit["oversized_task_ids"] == ["large-task"]
    assert audit["requests"][0]["within_limit"] is False
    assert audit["requests"][0]["headroom_bytes"] < 0
