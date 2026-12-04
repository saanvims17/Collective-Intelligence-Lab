"""Tests for privacy-preserving aggregate MuSiQue structural inspection."""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.inspect_musique_distribution import (  # noqa: E402
    format_report,
    inspect_distribution,
)


def make_record(task_id: str, *, answerable: bool = True, passage_count: int = 3):
    paragraphs = []
    for index in range(passage_count):
        paragraphs.append(
            {
                "idx": index,
                "title": f"PRIVATE_TITLE_{task_id}_{index}",
                "paragraph_text": f"PRIVATE_PASSAGE_{task_id}_{index}",
                "is_supporting": answerable and index == 0,
            }
        )
    return {
        "id": task_id,
        "question": f"PRIVATE_QUESTION_{task_id}",
        "answer": "PRIVATE_GOLD" if answerable else "",
        "answer_aliases": ["PRIVATE_ALIAS"] if answerable else [],
        "answerable": answerable,
        "paragraphs": paragraphs,
    }


def test_inspects_answerability_and_passage_distributions_without_content(tmp_path):
    path = tmp_path / "sample.jsonl"
    records = [
        make_record("task_a", answerable=True, passage_count=2),
        make_record("task_b", answerable=False, passage_count=4),
        make_record("task_c", answerable=True, passage_count=3),
    ]
    path.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )

    report = inspect_distribution(path)

    assert report["physical_lines"] == 3
    assert report["valid_records_including_duplicate_ids"] == 3
    assert report["unique_task_ids_seen"] == 3
    assert report["answerable_records"] == 2
    assert report["unanswerable_records"] == 1
    assert report["candidate_passages_per_record"]["min"] == 2
    assert report["candidate_passages_per_record"]["median"] == 3
    assert report["candidate_passages_per_record"]["max"] == 4
    assert report["supporting_passages_per_record_evaluator_only"]["min"] == 0

    output = format_report(report)
    for private_value in (
        "task_a",
        "PRIVATE_QUESTION",
        "PRIVATE_TITLE",
        "PRIVATE_PASSAGE",
        "PRIVATE_GOLD",
        "PRIVATE_ALIAS",
    ):
        assert private_value not in output
    assert "record-level labels were printed" in output


def test_counts_malformed_json_and_schema_records_and_continues(tmp_path):
    path = tmp_path / "mixed.jsonl"
    valid = make_record("valid_task")
    invalid_schema = make_record("invalid_task")
    invalid_schema["answerable"] = "yes"
    path.write_text(
        "\n".join(
            [
                json.dumps(valid),
                "{not-json}",
                json.dumps(invalid_schema),
                json.dumps(make_record("valid_task")),
                "",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    report = inspect_distribution(path)

    assert report["physical_lines"] == 5
    assert report["blank_lines"] == 1
    assert report["malformed_json_lines"] == 1
    assert report["invalid_schema_records"] == 1
    assert report["valid_records_including_duplicate_ids"] == 2
    assert report["unique_task_ids_seen"] == 2
    assert report["duplicate_task_id_records"] == 1


def test_nearest_rank_p90_is_reported_correctly(tmp_path):
    path = tmp_path / "percentiles.jsonl"
    records = [
        make_record(f"task_{index}", passage_count=index)
        for index in range(1, 11)
    ]
    path.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )

    report = inspect_distribution(path)

    assert report["candidate_passages_per_record"]["p90"] == 9


def test_missing_dataset_path_fails_clearly(tmp_path):
    missing = tmp_path / "missing.jsonl"
    try:
        inspect_distribution(missing)
    except FileNotFoundError as exc:
        assert "does not exist" in str(exc)
    else:
        raise AssertionError("Expected FileNotFoundError")
