"""Tests for approval-gated, deterministic MuSiQue stratified sampling."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import sample_musique_stratified as sampler  # noqa: E402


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


def _config(dataset: Path, destination: Path, *, sample_size=12, seed=20261205) -> dict:
    return {
        "status": "approved",
        "approval_protocol_version": "1.3",
        "approval": {
            "protocol_approved": True,
            "sample_size_approved": True,
            "sampling_seed_approved": True,
            "manifest_creation_approved": True,
            "runtime_model_approved": True,
            "resource_limits_approved": True,
            "cost_accounting_approved": True,
            "live_inference_approved": False,
        },
        "sampling": {
            "protocol_version": "1.3",
            "dataset": "MuSiQue-Ans",
            "split": "dev",
            "dataset_filename": dataset.name,
            "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
            "sampling_method": sampler.SAMPLING_METHOD,
            "eligible_records": 24,
            "stratum_population": {"2": 12, "3": 8, "4": 4},
            "sample_size": sample_size,
            "seed": seed,
            "manifest_destination": str(destination),
            "manifest_sha256": None,
        },
    }


def _unapproved_config(dataset: Path) -> dict:
    return {
        "status": "proposed",
        "approval_protocol_version": None,
        "approval": {
            "protocol_approved": False,
            "sample_size_approved": False,
            "sampling_seed_approved": False,
            "manifest_creation_approved": False,
            "runtime_model_approved": False,
            "resource_limits_approved": False,
            "cost_accounting_approved": False,
            "live_inference_approved": False,
        },
        "sampling": {
            "protocol_version": "1.3",
            "dataset": "MuSiQue-Ans",
            "split": "dev",
            "dataset_filename": dataset.name,
            "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
            "sampling_method": sampler.SAMPLING_METHOD,
            "eligible_records": 24,
            "stratum_population": {"2": 12, "3": 8, "4": 4},
            "sample_size": None,
            "seed": None,
            "manifest_destination": None,
            "manifest_sha256": None,
        },
    }


def test_proportional_sample_is_deterministic_and_contains_only_manifest_fields(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config = _config(dataset, tmp_path / "pilot.json")

    first = sampler.build_manifest(dataset, config=config)
    second = sampler.build_manifest(dataset, config=config)

    assert first == second
    assert first["protocol_version"] == "1.3"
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
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    first = sampler.build_manifest(dataset, config=_config(dataset, tmp_path / "one.json", seed=1))
    second = sampler.build_manifest(dataset, config=_config(dataset, tmp_path / "two.json", seed=2))

    assert first["stratum_allocation"] == second["stratum_allocation"]
    assert {x["task_id"] for x in first["tasks"]} != {
        x["task_id"] for x in second["tasks"]
    }


def test_protocol_13_proposal_validates_but_manifest_gate_is_blocked(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config = _unapproved_config(dataset)

    assert sampler.validate_sampling_config(config)["protocol_version"] == "1.3"
    with pytest.raises(PermissionError, match="Manifest creation is blocked"):
        sampler.require_manifest_approval(config)


def test_unapproved_config_blocks_before_any_task_selection(tmp_path, monkeypatch):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config = _unapproved_config(dataset)

    def forbidden(*args, **kwargs):
        raise AssertionError("Task selection must not run before approval.")

    monkeypatch.setattr(sampler, "_read_strata", forbidden)
    with pytest.raises(PermissionError, match="Manifest creation is blocked"):
        sampler.build_manifest(dataset, config=config)


def test_validation_only_does_not_select_tasks_or_create_manifest(tmp_path, monkeypatch, capsys):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config_path = tmp_path / "proposal.json"
    config_path.write_text(json.dumps(_unapproved_config(dataset)), encoding="utf-8")
    output = tmp_path / "should_not_exist.json"

    def forbidden(*args, **kwargs):
        raise AssertionError("Validation-only mode must not call the sampler.")

    monkeypatch.setattr(sampler, "build_manifest", forbidden)
    result = sampler.main([
        str(dataset), "--config", str(config_path), "--validate-only"
    ])

    assert result == 0
    captured = capsys.readouterr().out
    assert "Task selection: NOT RUN" in captured
    assert "Manifest creation: NOT RUN" in captured
    assert "Manifest gate: BLOCKED AS EXPECTED" in captured
    assert not output.exists()


def test_manifest_writer_requires_fresh_protocol_bound_approval(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config = _config(dataset, tmp_path / "pilot.json")
    manifest = sampler.build_manifest(dataset, config=config)
    config["approval_protocol_version"] = None

    with pytest.raises(PermissionError, match="Manifest creation is blocked"):
        sampler.write_manifest(manifest, tmp_path / "pilot.json", config=config)
    assert not (tmp_path / "pilot.json").exists()


def test_manifest_writer_refuses_overwrite(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    destination = tmp_path / "pilot.json"
    config = _config(dataset, destination)
    manifest = sampler.build_manifest(dataset, config=config)
    destination.write_text("preserve-me", encoding="utf-8")

    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        sampler.write_manifest(manifest, destination, config=config)
    assert destination.read_text(encoding="utf-8") == "preserve-me"


def test_manifest_writer_publishes_only_to_approved_destination(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    destination = tmp_path / "pilot.json"
    config = _config(dataset, destination)
    manifest = sampler.build_manifest(dataset, config=config)

    sampler.write_manifest(manifest, destination, config=config)

    saved = json.loads(destination.read_text(encoding="utf-8"))
    assert saved == manifest
    assert "PRIVATE" not in destination.read_text(encoding="utf-8")


def test_rejects_protocol_version_mismatch(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config = _config(dataset, tmp_path / "pilot.json")
    config["sampling"]["protocol_version"] = "1.2"

    with pytest.raises(ValueError, match="Protocol 1.3"):
        sampler.validate_sampling_config(config)


@pytest.mark.parametrize("sample_size", [None, 1, 1.5, True, "3", 0, -1])
def test_approval_requires_valid_explicit_sample_size(tmp_path, sample_size):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config = _config(dataset, tmp_path / "pilot.json", sample_size=sample_size)

    with pytest.raises(PermissionError, match="sample_size"):
        sampler.require_manifest_approval(config)


@pytest.mark.parametrize("seed", [None, True, 1.5, "2026"])
def test_approval_requires_valid_explicit_integer_seed(tmp_path, seed):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config = _config(dataset, tmp_path / "pilot.json", seed=seed)

    with pytest.raises(PermissionError, match="sampling seed"):
        sampler.require_manifest_approval(config)


def test_rejects_dataset_digest_mismatch_before_selection(tmp_path, monkeypatch):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config = _config(dataset, tmp_path / "pilot.json")
    config["sampling"]["dataset_sha256"] = "0" * 64

    def forbidden(*args, **kwargs):
        raise AssertionError("Selection must not run for an unpinned dataset.")

    monkeypatch.setattr(sampler, "_read_strata", forbidden)
    with pytest.raises(PermissionError, match="Dataset SHA-256"):
        sampler.build_manifest(dataset, config=config)


def test_rejects_duplicate_task_ids(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    duplicate = _record("same_id", 2)
    dataset.write_text(
        json.dumps(duplicate) + "\n" + json.dumps(duplicate) + "\n",
        encoding="utf-8",
    )
    config = _config(dataset, tmp_path / "pilot.json")
    config["sampling"]["eligible_records"] = 4
    config["sampling"]["stratum_population"] = {"2": 2, "3": 1, "4": 1}

    with pytest.raises(ValueError, match="Duplicate task IDs"):
        sampler.build_manifest(dataset, config=config)


def test_rejects_unanswerable_records_for_musique_ans_sampler(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    records = [_record("two", 2), _record("three", 3), _record("four", 4)]
    records[0]["answerable"] = False
    dataset.write_text("\n".join(json.dumps(record) for record in records) + "\n", encoding="utf-8")
    config = _config(dataset, tmp_path / "pilot.json")

    with pytest.raises(ValueError, match="answerable MuSiQue-Ans"):
        sampler.build_manifest(dataset, config=config)


def test_rejects_malformed_json_without_echoing_record_contents(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    valid_records = [_record("two", 2), _record("three", 3), _record("four", 4)]
    dataset.write_text(
        json.dumps(valid_records[0]) + "\n{PRIVATE_SECRET}\n",
        encoding="utf-8",
    )
    config = _config(dataset, tmp_path / "pilot.json")

    with pytest.raises(ValueError, match="Malformed JSON at source line 2") as exc:
        sampler.build_manifest(dataset, config=config)
    assert "PRIVATE_SECRET" not in str(exc.value)


def test_rejects_sample_smaller_than_number_of_strata(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    with pytest.raises(ValueError, match="every hop stratum"):
        sampler._allocate_proportionally({2: 12, 3: 8, 4: 4}, sample_size=2)


def test_rejects_sample_larger_than_dataset(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config = _config(dataset, tmp_path / "pilot.json", sample_size=25)

    with pytest.raises(ValueError, match="cannot exceed"):
        sampler.build_manifest(dataset, config=config)


def test_rejects_non_integer_sample_size_and_seed_in_sampler_config(tmp_path):
    dataset = tmp_path / "musique_ans_v1.0_dev.jsonl"
    _write_dataset(dataset)
    config = _config(dataset, tmp_path / "pilot.json", sample_size=3.5, seed="nope")

    with pytest.raises(PermissionError):
        sampler.build_manifest(dataset, config=config)
