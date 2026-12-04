"""Offline tests for MuSiQue parsing and evaluator-label isolation."""

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from benchmark.musique import (  # noqa: E402
    iter_musique_jsonl,
    load_musique_jsonl,
    parse_musique_record,
)
from checkpoint.schema import TaskData  # noqa: E402


def make_record():
    return {
        "id": "2hop__test__0001",
        "question": "Which city is associated with the person described?",
        "answer": "GOLD_ONLY_SECRET",
        "answer_aliases": ["GOLD_ONLY_SECRET", "GOLD_ALIAS_SECRET"],
        "answerable": True,
        "paragraphs": [
            {
                "idx": 0,
                "title": "Person",
                "paragraph_text": "The person was born in Example City.",
                "is_supporting": True,
            },
            {
                "idx": 1,
                "title": "Unrelated",
                "paragraph_text": "This is a distractor passage.",
                "is_supporting": False,
            },
            {
                "idx": 2,
                "title": "Context",
                "paragraph_text": "Additional candidate evidence.",
                "is_supporting": True,
            },
        ],
        "question_decomposition": [
            {
                "id": "hop1",
                "question": "Where was the person born?",
                "answer": "Example City",
                "paragraph_support_idx": 0,
            }
        ],
    }


def test_maps_question_and_all_candidate_passages_to_agent_task():
    example = parse_musique_record(make_record())

    assert isinstance(example.agent_task, TaskData)
    assert example.agent_task.question == make_record()["question"]
    assert len(example.agent_task.evidence) == 3
    assert [item.source_id for item in example.agent_task.evidence] == [
        "P0",
        "P1",
        "P2",
    ]
    assert "Person" in example.agent_task.evidence[0].content
    assert "born in Example City" in example.agent_task.evidence[0].content
    assert "distractor" in example.agent_task.evidence[1].content


def test_gold_answer_aliases_and_support_labels_are_evaluator_only():
    example = parse_musique_record(make_record())
    agent_payload = example.agent_task.model_dump(mode="json")
    agent_serialized = json.dumps(agent_payload)

    assert example.evaluation_only.gold_answer == "GOLD_ONLY_SECRET"
    assert example.evaluation_only.answer_aliases == (
        "GOLD_ONLY_SECRET",
        "GOLD_ALIAS_SECRET",
    )
    assert example.evaluation_only.answerable is True
    assert example.evaluation_only.supporting_paragraph_ids == ("P0", "P2")
    assert example.evaluation_only.supporting_paragraph_indices == (0, 2)

    assert "GOLD_ONLY_SECRET" not in agent_serialized
    assert "GOLD_ALIAS_SECRET" not in agent_serialized
    assert "answer_aliases" not in agent_serialized
    assert "is_supporting" not in agent_serialized
    assert "question_decomposition" not in agent_serialized
    assert "paragraph_support_idx" not in agent_serialized


def test_support_labels_do_not_change_agent_evidence_content():
    record = make_record()
    first = parse_musique_record(record)

    changed_labels = make_record()
    changed_labels["paragraphs"][0]["is_supporting"] = False
    changed_labels["paragraphs"][1]["is_supporting"] = True
    second = parse_musique_record(changed_labels)

    assert first.agent_task == second.agent_task
    assert (
        first.evaluation_only.supporting_paragraph_ids
        != second.evaluation_only.supporting_paragraph_ids
    )
    assert (
        first.evaluation_only.supporting_paragraph_indices
        != second.evaluation_only.supporting_paragraph_indices
    )


def test_question_decomposition_is_not_required_or_copied():
    record = make_record()
    record.pop("question_decomposition")

    example = parse_musique_record(record)

    assert example.agent_task.question == record["question"]
    assert not hasattr(example.agent_task, "question_decomposition")
    assert not hasattr(example.evaluation_only, "question_decomposition")


def test_paragraph_ids_are_namespaced_and_order_is_preserved():
    example = parse_musique_record(make_record())

    assert tuple(item.source_id for item in example.agent_task.evidence) == (
        "P0",
        "P1",
        "P2",
    )
    assert example.evaluation_only.supporting_paragraph_ids == ("P0", "P2")


def test_rejects_duplicate_paragraph_ids():
    record = make_record()
    record["paragraphs"][1]["idx"] = 0

    with pytest.raises(ValueError, match="duplicate paragraph idx"):
        parse_musique_record(record)


def test_rejects_malformed_required_fields():
    record = make_record()
    record["answerable"] = "true"

    with pytest.raises(ValueError, match="answerable"):
        parse_musique_record(record)


def test_rejects_missing_or_empty_passage_text():
    record = make_record()
    record["paragraphs"][0]["paragraph_text"] = "  "

    with pytest.raises(ValueError, match="paragraph_text"):
        parse_musique_record(record)


def test_rejects_answerable_record_without_support_labels():
    record = make_record()
    for paragraph in record["paragraphs"]:
        paragraph["is_supporting"] = False

    with pytest.raises(ValueError, match="no supporting paragraph"):
        parse_musique_record(record)


def test_jsonl_streaming_and_limit(tmp_path: Path):
    path = tmp_path / "sample.jsonl"
    records = [make_record(), make_record()]
    records[1]["id"] = "2hop__test__0002"
    path.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )

    first = load_musique_jsonl(path, limit=1)
    streamed = list(iter_musique_jsonl(path))

    assert len(first) == 1
    assert first[0].task_id == "2hop__test__0001"
    assert [item.task_id for item in streamed] == [
        "2hop__test__0001",
        "2hop__test__0002",
    ]


def test_jsonl_reports_line_number_for_invalid_json(tmp_path: Path):
    path = tmp_path / "bad.jsonl"
    path.write_text(
        json.dumps(make_record()) + "\n{not-json}\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="line 2"):
        list(iter_musique_jsonl(path))


def test_missing_dataset_file_fails_clearly(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="does not exist"):
        list(iter_musique_jsonl(tmp_path / "missing.jsonl"))


def test_limit_must_be_positive(tmp_path: Path):
    path = tmp_path / "sample.jsonl"
    path.write_text(json.dumps(make_record()) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="at least 1"):
        load_musique_jsonl(path, limit=0)
