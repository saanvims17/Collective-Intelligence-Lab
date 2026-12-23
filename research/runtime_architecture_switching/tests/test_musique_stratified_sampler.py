"""Tests for deterministic, privacy-preserving MuSiQue stratified sampling."""

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from sample_musique_stratified import build_manifest, write_manifest  # noqa: E402


def _record(task_id: str, hops: int) -> dict:
    return {
        "id": task_id,
        "question": f"PRIVATE_QUESTION_{task_id}",
        "answer": f"PRIVATE_ANSWER_{task_id}",
        "answer_aliases": ["PRIVATE_ALIAS"],
        "answerable": True,
        "paragraphs": [{
            "idx": 0,
            "title": f"PRIVATE_TITLE_{task_id}",
            "paragraph_text": f"PRIVATE_PASSAGE_{task_id}",
            "is_supporting": True,
        }],
        "question_decomposition": [
            {"question": f"PRIVATE_DECOMPOSITION_{task_id}_{index}"}
            for index in range(hops)
        ],
    }


def _write_dataset(path: Path) -> None:
    records = []
    records.extend(_record(f"two_{i}", 2) for i in range(12))
    records.extend(_record(f"three_{i}", 3) for i in range(8))
    records.extend(_record(f"four_{i}", 4) for i in range(4))
    path.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )


def test_proportional_sample_is_deterministic_and_contains_only_manifest_fields(tmp_path):
    dataset = tmp_path / "dev.jsonl"
    _write_dataset(dataset)

    first = build_manifest(dataset, sample_size=12, seed=20261205)
    second = build_manifest(dataset, sample_size=12, seed=20261205)

    assert first == second
    assert first["eligible_records"] == 24
    assert first["sample_size"] == 12
    assert first["stratum_population"] == {"2": 12, "3": 8, "4": 4}
    assert first["stratum_allocation"] == {"2": 6, "3": 4, "4": 2}
    assert len(first["tasks"]) == 12
    assert len({task["task_id"] for task in first["tasks"]}) == 12
    assert all(set(task) == {"task_id", "source_line", "hop_count"} for task in first["tasks"])
    assert "PRIVATE" not in json.dumps(first)
    assert len(first["dataset_sha256"]) == 64


def test_different_seed_changes_sample_but_preserves_allocation(tmp_path):
    dataset = tmp_path / "dev.jsonl"
    _write_dataset(dataset)

    first = build_manifest(dataset, sample_size=12, seed=1)
    second = build_manifest(dataset, sample_size=12, seed=2)

    assert first["stratum_allocation"] == second["stratum_allocation"]
    assert {x["task_id"] for x in first["tasks"]} != {
        x["task_id"] for x in second["tasks"]
    }


def test_manifest_writer_rejects_legacy_approval_config(tmp_path):
    dataset = tmp_path / "dev.jsonl"
    _write_dataset(dataset)
    manifest = build_manifest(dataset, sample_size=12, seed=7)
    output = tmp_path / "manifests" / "pilot.json"

    legacy_config = {
        "status": "approved",
        "approval": {
            "protocol_approved": True,
            "sampling_seed_approved": True,
            "manifest_creation_approved": True,
            "runtime_model_approved": True,
            "resource_limits_approved": True,
            "cost_accounting_approved": True,
            "live_inference_approved": True,
        },
    }
    with pytest.raises(PermissionError, match="reconciliation pilot configuration"):
        write_manifest(manifest, output, approval_config=legacy_config)

    assert not output.exists()


def test_rejects_sample_smaller_than_number_of_strata(tmp_path):
    dataset = tmp_path / "dev.jsonl"
    _write_dataset(dataset)

    with pytest.raises(ValueError, match="every hop stratum"):
        build_manifest(dataset, sample_size=2, seed=1)


def test_rejects_duplicate_task_ids(tmp_path):
    dataset = tmp_path / "duplicate.jsonl"
    duplicate = _record("same_id", 2)
    dataset.write_text(
        json.dumps(duplicate) + "\n" + json.dumps(duplicate) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Duplicate task IDs"):
        build_manifest(dataset, sample_size=1, seed=1)


def test_rejects_unanswerable_records_for_musique_ans_sampler(tmp_path):
    dataset = tmp_path / "not_ans.jsonl"
    record = _record("task", 2)
    record["answerable"] = False
    dataset.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="answerable MuSiQue-Ans"):
        build_manifest(dataset, sample_size=1, seed=1)


def test_rejects_malformed_json_without_echoing_record_contents(tmp_path):
    dataset = tmp_path / "malformed.jsonl"
    valid_record = _record("valid_task", 2)
    dataset.write_text(
        json.dumps(valid_record) + "\n{PRIVATE_SECRET}\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Malformed JSON at source line 2") as exc:
        build_manifest(dataset, sample_size=1, seed=1)
    assert "PRIVATE_SECRET" not in str(exc.value)


def test_rejects_sample_larger_than_dataset(tmp_path):
    dataset = tmp_path / "dev.jsonl"
    _write_dataset(dataset)

    with pytest.raises(ValueError, match="cannot exceed"):
        build_manifest(dataset, sample_size=25, seed=1)



@pytest.mark.parametrize("sample_size", [1.5, True, "3", 0, -1])
def test_rejects_non_positive_or_non_integer_sample_size(tmp_path, sample_size):
    dataset = tmp_path / "dev.jsonl"
    _write_dataset(dataset)

    with pytest.raises(ValueError, match="sample_size must be a positive integer"):
        build_manifest(dataset, sample_size=sample_size, seed=1)


@pytest.mark.parametrize("seed", [True, 1.5, "2026", None])
def test_rejects_non_integer_seed(tmp_path, seed):
    dataset = tmp_path / "dev.jsonl"
    _write_dataset(dataset)

    with pytest.raises(ValueError, match="seed must be an integer"):
        build_manifest(dataset, sample_size=3, seed=seed)


def test_rejects_record_that_fails_full_adapter_schema_validation(tmp_path):
    dataset = tmp_path / "schema_invalid.jsonl"
    record = _record("invalid_paragraph", 2)
    del record["paragraphs"][0]["paragraph_text"]
    dataset.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Schema-invalid MuSiQue record at source line 1"):
        build_manifest(dataset, sample_size=1, seed=1)
