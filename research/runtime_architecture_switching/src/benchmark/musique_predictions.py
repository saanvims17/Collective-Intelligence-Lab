"""Official-format MuSiQue prediction records and JSONL writer.

This module converts agent outputs into the field names expected by the
Stony Brook MuSiQue evaluator. It never reads or embeds gold labels.
"""

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class MuSiQuePrediction:
    """One agent-produced prediction; no evaluator-side fields are accepted."""

    task_id: str
    predicted_answer: str
    predicted_support_indices: tuple[int, ...]
    predicted_answerable: bool = True


def _validate_prediction(prediction: MuSiQuePrediction) -> dict:
    if not isinstance(prediction.task_id, str) or not prediction.task_id.strip():
        raise ValueError("Prediction task_id must be a non-empty string.")
    if not isinstance(prediction.predicted_answer, str):
        raise ValueError("predicted_answer must be a string.")
    if not isinstance(prediction.predicted_answerable, bool):
        raise ValueError("predicted_answerable must be a boolean.")

    indices = prediction.predicted_support_indices
    if not isinstance(indices, (tuple, list)):
        raise ValueError("predicted_support_indices must be a tuple or list.")
    normalized_indices = []
    seen = set()
    for index in indices:
        if isinstance(index, bool):
            raise ValueError("Support indices must be integers, not booleans.")
        try:
            normalized = int(index)
        except (TypeError, ValueError) as exc:
            raise ValueError("Every support index must be integer-convertible.") from exc
        if str(index).strip() != str(normalized):
            raise ValueError("Support indices must use canonical integer values.")
        if normalized in seen:
            raise ValueError("Duplicate predicted support indices are not allowed.")
        seen.add(normalized)
        normalized_indices.append(normalized)

    return {
        "id": prediction.task_id,
        "predicted_answer": prediction.predicted_answer,
        "predicted_support_idxs": normalized_indices,
        "predicted_answerable": prediction.predicted_answerable,
    }


def write_musique_predictions(
    predictions: Iterable[MuSiQuePrediction],
    output_path: str | Path,
    *,
    expected_task_ids: Iterable[str] | None = None,
) -> int:
    """Write one official-format JSONL row per prediction, preserving order.

    If expected_task_ids is supplied, exact length and order are checked before
    writing. The destination is replaced only after the complete payload has
    been validated and serialized.
    """
    rows = [_validate_prediction(prediction) for prediction in predictions]
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Prediction task IDs must be unique.")

    if expected_task_ids is not None:
        expected = list(expected_task_ids)
        if ids != expected:
            raise ValueError(
                "Prediction IDs must match the gold dataset's count and order."
            )

    payload = "".join(
        json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
        for row in rows
    )
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(payload, encoding="utf-8")
    temporary.replace(destination)
    return len(rows)
