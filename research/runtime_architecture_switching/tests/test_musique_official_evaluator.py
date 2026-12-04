"""Tests for the synthetic MuSiQue evaluator compatibility helper."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.validate_musique_official_evaluator import (  # noqa: E402
    build_oracle_predictions,
    load_gold_records,
)


def test_oracle_predictions_are_built_from_gold_only_for_offline_fixture():
    records = [
        {
            "id": "fixture_1",
            "answer": "gold answer",
            "answerable": True,
            "paragraphs": [
                {"idx": 0, "is_supporting": True},
                {"idx": 1, "is_supporting": False},
                {"idx": 2, "is_supporting": True},
            ],
        }
    ]

    predictions = build_oracle_predictions(records)

    assert len(predictions) == 1
    assert predictions[0].task_id == "fixture_1"
    assert predictions[0].predicted_answer == "gold answer"
    assert predictions[0].predicted_support_indices == (0, 2)
    assert predictions[0].predicted_answerable is True


def test_oracle_builder_handles_unanswerable_records():
    records = [
        {
            "id": "fixture_unanswerable",
            "answer": "",
            "answerable": False,
            "paragraphs": [
                {"idx": 0, "is_supporting": False},
                {"idx": 1, "is_supporting": False},
            ],
        }
    ]

    prediction = build_oracle_predictions(records)[0]

    assert prediction.predicted_answer == ""
    assert prediction.predicted_support_indices == ()
    assert prediction.predicted_answerable is False


def test_gold_loader_rejects_malformed_json_without_echoing_content(tmp_path):
    path = tmp_path / "gold.jsonl"
    path.write_text('{"id":"safe"}\n{PRIVATE_MALFORMED_CONTENT}\n', encoding="utf-8")

    with pytest.raises(ValueError, match="line 2") as exc:
        load_gold_records(path)

    assert "PRIVATE_MALFORMED_CONTENT" not in str(exc.value)
