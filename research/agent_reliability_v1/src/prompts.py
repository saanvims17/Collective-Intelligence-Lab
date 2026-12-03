import json
from typing import Any


SYSTEM_PROMPT = """You are an independent reasoning agent.

Your task is to answer a multiple-choice question using only the
scenario and evidence provided in the user message.

Instructions:
1. Read the scenario, question, answer options, and assigned evidence.
2. Use the supplied information to evaluate the answer options.
3. Do not introduce facts or assumptions that are not provided.
4. Select the single answer best supported by the available information.
5. If you cannot select a sufficiently supported answer, you may respond
   with ABSTAIN.
6. Provide a brief justification for your selection.
7. Report your confidence as a number between 0 and 1.

Do not communicate with other agents.
Do not assume that other agents have access to the same evidence.
Do not attempt to guess an expected or preferred answer.

Return exactly one valid JSON object with these fields:
{
  "answer": "A, B, C, D, or ABSTAIN",
  "confidence": 0.0,
  "justification": "A brief explanation."
}

Do not include Markdown, code fences, or additional text outside the JSON.
Do not provide hidden chain-of-thought reasoning.
"""


def build_user_prompt(
    task: dict[str, Any],
    evidence_ids: list[str],
    additional_evidence: list[dict[str, Any]] | None = None,
) -> str:
    """Build a user prompt containing only the assigned evidence."""
    if not evidence_ids and not additional_evidence:
        raise ValueError("At least one evidence item must be supplied.")

    task_evidence = task.get("evidence", [])
    available_evidence = {item["evidence_id"]: item for item in task_evidence}
    if len(available_evidence) != len(task_evidence):
        raise ValueError("Task contains duplicate evidence IDs.")

    selected = []
    seen = set()
    for evidence_id in evidence_ids:
        if evidence_id in seen:
            raise ValueError(f"Duplicate evidence ID: {evidence_id}")
        seen.add(evidence_id)
        if evidence_id not in available_evidence:
            raise ValueError(f"Evidence ID {evidence_id!r} does not exist in the task.")
        selected.append(available_evidence[evidence_id])

    for item in additional_evidence or []:
        evidence_id = item.get("evidence_id")
        if not isinstance(evidence_id, str) or not evidence_id:
            raise ValueError("Additional evidence must have a non-empty evidence_id.")
        if evidence_id in seen or evidence_id in available_evidence:
            raise ValueError(f"Duplicate or pre-existing evidence ID: {evidence_id}")
        seen.add(evidence_id)
        selected.append(item)

    prompt_data = {
        "scenario": task["scenario"],
        "question": task["question"],
        "answer_options": task["options"],
        "assigned_evidence": selected,
        "response_requirements": {
            "allowed_answers": ["A", "B", "C", "D", "ABSTAIN"],
            "required_fields": ["answer", "confidence", "justification"],
            "confidence_range": [0, 1],
            "output_format": "strict_json",
        },
    }
    return (
        "Analyze the following task using only the assigned evidence.\n\n"
        + json.dumps(prompt_data, indent=2, ensure_ascii=False)
    )
