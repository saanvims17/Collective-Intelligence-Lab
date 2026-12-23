"""JSONL task loader with an explicit agent/evaluator information boundary."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from .models import EvaluationLabel, TaskRecord


def iter_task_records(path: str | Path) -> Iterator[TaskRecord]:
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid task JSON on line {line_number}.") from exc
            if not isinstance(raw, dict) or any(key in raw for key in ("gold_answer", "evaluation", "expected_failure_categories")):
                raise ValueError(f"Agent-visible task line {line_number} contains evaluator-only fields.")
            yield TaskRecord.model_validate(raw)


def load_evaluation_labels(path: str | Path) -> dict[str, EvaluationLabel]:
    labels: dict[str, EvaluationLabel] = {}
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            label = EvaluationLabel.model_validate(json.loads(line))
            if label.task_id in labels:
                raise ValueError(f"Duplicate evaluator task_id on line {line_number}.")
            labels[label.task_id] = label
    return labels
