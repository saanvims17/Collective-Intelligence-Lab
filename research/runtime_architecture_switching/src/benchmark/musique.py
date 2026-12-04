"""Offline MuSiQue-Ans adapter with an explicit agent/evaluator boundary.

Only the question and candidate passages are mapped into TaskData. Gold
answers, answer aliases, supporting-paragraph labels, and decomposition
metadata are never included in the agent-facing object.
"""

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Iterator


@dataclass(frozen=True)
class MuSiQueEvaluationRecord:
    """Evaluator-only labels; do not pass this object to any agent."""

    task_id: str
    gold_answer: str
    answer_aliases: tuple[str, ...]
    answerable: bool
    supporting_paragraph_ids: tuple[str, ...]
    supporting_paragraph_indices: tuple[int | str, ...]


@dataclass(frozen=True)
class MuSiQueExample:
    """Separated views of one source record."""

    task_id: str
    agent_task: "TaskData"
    evaluation_only: MuSiQueEvaluationRecord


def _required_string(record: dict, key: str, *, context: str) -> str:
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}: '{key}' must be a non-empty string.")
    return value


def _paragraph_source_id(value: object, *, context: str) -> str:
    # MuSiQue paragraph indices are identifiers, not numeric quantities.
    # Preserve their textual representation and namespace them to avoid
    # collisions with other possible evidence-source conventions.
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError(f"{context}: paragraph 'idx' must be a string or integer.")
    source_id = f"P{value}"
    if not source_id.strip() or source_id == "P":
        raise ValueError(f"{context}: paragraph 'idx' cannot be empty.")
    return source_id


def parse_musique_record(record: dict, *, line_number: int | None = None) -> MuSiQueExample:
    """Convert one parsed MuSiQue record into isolated agent/evaluator views."""
    context = f"MuSiQue record at line {line_number}" if line_number else "MuSiQue record"
    if not isinstance(record, dict):
        raise ValueError(f"{context}: expected a JSON object.")

    task_id = _required_string(record, "id", context=context)
    question = _required_string(record, "question", context=context)
    gold_answer = record.get("answer")
    if not isinstance(gold_answer, str):
        raise ValueError(f"{context}: 'answer' must be a string.")

    aliases = record.get("answer_aliases")
    if not isinstance(aliases, list) or any(
        not isinstance(alias, str) for alias in aliases
    ):
        raise ValueError(f"{context}: 'answer_aliases' must be an array of strings.")

    answerable = record.get("answerable")
    if not isinstance(answerable, bool):
        raise ValueError(f"{context}: 'answerable' must be a boolean.")
    if answerable and not gold_answer.strip():
        raise ValueError(f"{context}: answerable record has an empty gold answer.")

    paragraphs = record.get("paragraphs")
    if not isinstance(paragraphs, list) or not paragraphs:
        raise ValueError(f"{context}: 'paragraphs' must be a non-empty array.")

    # Import inside the function so this module has no dependency on an
    # installed package layout until an actual record is parsed.
    from checkpoint.schema import Evidence, TaskData

    evidence_items = []
    supporting_ids = []
    supporting_indices = []
    seen_ids = set()

    for position, paragraph in enumerate(paragraphs):
        paragraph_context = f"{context}, paragraph position {position}"
        if not isinstance(paragraph, dict):
            raise ValueError(f"{paragraph_context}: expected an object.")

        source_id = _paragraph_source_id(paragraph.get("idx"), context=paragraph_context)
        if source_id in seen_ids:
            raise ValueError(f"{paragraph_context}: duplicate paragraph idx '{source_id}'.")
        seen_ids.add(source_id)

        title = _required_string(paragraph, "title", context=paragraph_context)
        paragraph_text = _required_string(
            paragraph, "paragraph_text", context=paragraph_context
        )
        is_supporting = paragraph.get("is_supporting")
        if not isinstance(is_supporting, bool):
            raise ValueError(
                f"{paragraph_context}: 'is_supporting' must be a boolean."
            )

        # The support label is used only to construct evaluator metadata below.
        # It is deliberately absent from Evidence and its content.
        evidence_items.append(
            Evidence(
                source_id=source_id,
                content=f"Title: {title}\nPassage: {paragraph_text}",
            )
        )
        if is_supporting:
            supporting_ids.append(source_id)
            supporting_indices.append(paragraph["idx"])

    if answerable and not supporting_ids:
        raise ValueError(
            f"{context}: answerable record has no supporting paragraph labels."
        )

    agent_task = TaskData(
        question=question,
        evidence=tuple(evidence_items),
        success_criteria=(
            "Answer the question using only the supplied candidate passages.",
            "Cite the passage source IDs that support the answer.",
            "If the passages do not support an answer, state the uncertainty.",
        ),
    )
    evaluation_only = MuSiQueEvaluationRecord(
        task_id=task_id,
        gold_answer=gold_answer,
        answer_aliases=tuple(aliases),
        answerable=answerable,
        supporting_paragraph_ids=tuple(supporting_ids),
        supporting_paragraph_indices=tuple(supporting_indices),
    )
    return MuSiQueExample(
        task_id=task_id,
        agent_task=agent_task,
        evaluation_only=evaluation_only,
    )


def iter_musique_jsonl(path: str | Path) -> Iterator[MuSiQueExample]:
    """Stream a MuSiQue JSONL file; never load the full split into memory."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"MuSiQue JSONL file does not exist: {file_path}")

    with file_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON in {file_path} at line {line_number}: {exc}"
                ) from exc
            yield parse_musique_record(record, line_number=line_number)


def load_musique_jsonl(
    path: str | Path, *, limit: int | None = None
) -> list[MuSiQueExample]:
    """Load a bounded number of records for pilot preparation and tests."""
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least 1 when provided.")

    examples = []
    for example in iter_musique_jsonl(path):
        examples.append(example)
        if limit is not None and len(examples) >= limit:
            break
    return examples
