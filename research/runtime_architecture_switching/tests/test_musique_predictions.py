"""Offline tests for official-format MuSiQue prediction writing."""

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from benchmark.musique_predictions import (  # noqa: E402
    MuSiQuePrediction,
    write_musique_predictions,
)


def test_writes_official_evaluator_fields_and_preserves_order(tmp_path):
    output = tmp_path / "predictions.jsonl"
    predictions = [
        MuSiQuePrediction("task_1", "Example answer", (0, 3), True),
        MuSiQuePrediction("task_2", "Another answer", (1, 4), True),
    ]

    count = write_musique_predictions(
        predictions,
        output,
        expected_task_ids=["task_1", "task_2"],
    )

    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert count == 2
    assert rows == [
        {
            "id": "task_1",
            "predicted_answer": "Example answer",
            "predicted_support_idxs": [0, 3],
            "predicted_answerable": True,
        },
        {
            "id": "task_2",
            "predicted_answer": "Another answer",
            "predicted_support_idxs": [1, 4],
            "predicted_answerable": True,
        },
    ]


def test_allows_empty_support_prediction_and_unanswerable_flag(tmp_path):
    output = tmp_path / "predictions.jsonl"
    count = write_musique_predictions(
        [MuSiQuePrediction("task_1", "", (), False)],
        output,
    )

    row = json.loads(output.read_text())
    assert count == 1
    assert row["predicted_answer"] == ""
    assert row["predicted_support_idxs"] == []
    assert row["predicted_answerable"] is False


def test_rejects_wrong_task_id_order_before_writing(tmp_path):
    output = tmp_path / "predictions.jsonl"
    with pytest.raises(ValueError, match="count and order"):
        write_musique_predictions(
            [
                MuSiQuePrediction("task_2", "A", (0,)),
                MuSiQuePrediction("task_1", "B", (1,)),
            ],
            output,
            expected_task_ids=["task_1", "task_2"],
        )
    assert not output.exists()


def test_rejects_duplicate_prediction_ids(tmp_path):
    with pytest.raises(ValueError, match="must be unique"):
        write_musique_predictions(
            [
                MuSiQuePrediction("same", "A", (0,)),
                MuSiQuePrediction("same", "B", (1,)),
            ],
            tmp_path / "predictions.jsonl",
        )


@pytest.mark.parametrize(
    "prediction",
    [
        MuSiQuePrediction("task", "A", (True,)),
        MuSiQuePrediction("task", "A", ("not-an-index",)),
        MuSiQuePrediction("task", "A", (1, 1)),
    ],
)
def test_rejects_invalid_support_indices(tmp_path, prediction):
    with pytest.raises(ValueError):
        write_musique_predictions([prediction], tmp_path / "predictions.jsonl")


def test_rejects_non_boolean_answerability(tmp_path):
    prediction = MuSiQuePrediction("task", "A", (0,), True)
    object.__setattr__(prediction, "predicted_answerable", 1)
    with pytest.raises(ValueError, match="boolean"):
        write_musique_predictions([prediction], tmp_path / "predictions.jsonl")
