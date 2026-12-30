"""Approval-boundary tests for the versioned MuSiQue manifest writer."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts import sample_musique_stratified as sampler  # noqa: E402


def _record(task_id, hops, *, answerable=True):
    return {
        "id": task_id,
        "question": f"Question for {task_id}?",
        "answer": "answer",
        "answer_aliases": ["answer"],
        "answerable": answerable,
        "question_decomposition": [{"question": f"subquestion {i}"} for i in range(hops)],
        "paragraphs": [{
            "idx": 0,
            "title": "Evidence",
            "paragraph_text": "A supporting passage.",
            "is_supporting": True,
        }],
    }


def _dataset(tmp_path, *, answerable=True):
    source = tmp_path / "musique_ans_v1.0_dev.jsonl"
    records = [
        _record("two_hop", 2),
        _record("three_hop", 3, answerable=answerable),
        _record("four_hop", 4),
    ]
    source.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )
    return source


def _config(source, destination):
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
            "dataset_filename": source.name,
            "dataset_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "sampling_method": sampler.SAMPLING_METHOD,
            "eligible_records": 3,
            "stratum_population": {"2": 1, "3": 1, "4": 1},
            "sample_size": 3,
            "seed": 20261223,
            "manifest_destination": str(destination),
            "manifest_sha256": None,
        },
    }


def _proposal(source):
    config = _config(source, source.parent / "manifest.json")
    config["status"] = "proposed"
    config["approval_protocol_version"] = None
    for key in config["approval"]:
        config["approval"][key] = False
    config["sampling"]["sample_size"] = None
    config["sampling"]["seed"] = None
    config["sampling"]["manifest_destination"] = None
    return config


def test_manifest_writer_rejects_unapproved_config_without_creating_file(tmp_path):
    source = _dataset(tmp_path)
    destination = tmp_path / "manifest.json"

    with pytest.raises(PermissionError, match="Manifest creation is blocked"):
        sampler.write_manifest({}, destination, config=_proposal(source))

    assert not destination.exists()


def test_manifest_writer_accepts_version_bound_approval_without_live_inference(tmp_path):
    source = _dataset(tmp_path)
    destination = tmp_path / "manifest.json"
    config = _config(source, destination)
    manifest = sampler.build_manifest(source, config=config)

    sampler.validate_sampling_config(config)
    sampler.require_manifest_approval(config)
    sampler.write_manifest(manifest, destination, config=config)

    assert destination.is_file()
    assert json.loads(destination.read_text(encoding="utf-8")) == manifest
    assert '"manifest_version": 2' in destination.read_text(encoding="utf-8")
    assert config["approval"]["live_inference_approved"] is False


def test_every_approval_flag_must_be_a_literal_boolean(tmp_path):
    source = _dataset(tmp_path)
    config = _config(source, tmp_path / "manifest.json")
    config["approval"]["sample_size_approved"] = 1

    with pytest.raises(ValueError, match="approval flags"):
        sampler.validate_sampling_config(config)


def test_manifest_creation_requires_explicit_live_inference_boolean(tmp_path):
    source = _dataset(tmp_path)
    config = _config(source, tmp_path / "manifest.json")
    config["approval"].pop("live_inference_approved")

    with pytest.raises(ValueError, match="approval flags"):
        sampler.validate_sampling_config(config)


def test_manifest_writer_never_overwrites_an_existing_manifest(tmp_path):
    source = _dataset(tmp_path)
    destination = tmp_path / "manifest.json"
    destination.write_bytes(b'{"preserve": true}\n')
    config = _config(source, destination)
    manifest = sampler.build_manifest(source, config=config)

    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        sampler.write_manifest(manifest, destination, config=config)

    assert destination.read_bytes() == b'{"preserve": true}\n'
    assert {item.name for item in tmp_path.iterdir()} == {source.name, destination.name}


def test_manifest_writer_publishes_valid_json_with_trailing_newline(tmp_path):
    source = _dataset(tmp_path)
    destination = tmp_path / "manifest.json"
    config = _config(source, destination)
    manifest = sampler.build_manifest(source, config=config)

    sampler.write_manifest(manifest, destination, config=config)

    raw = destination.read_bytes()
    assert raw.endswith(b"\n")
    assert json.loads(raw.decode("utf-8")) == manifest
    assert {item.name for item in tmp_path.iterdir()} == {source.name, destination.name}


def test_legacy_approval_config_cannot_authorize_manifest_creation(tmp_path):
    source = _dataset(tmp_path)
    legacy = {
        "status": "approved",
        "approval": {key: True for key in sampler.APPROVAL_KEYS},
        "pilot": {"protocol_version": "1.1", "tasks": 3, "sampling_seed": 20261223},
    }

    with pytest.raises(ValueError, match="Versioned 'sampling' configuration"):
        sampler.require_manifest_approval(legacy)


def test_manifest_writer_rejects_changed_stratum_population(tmp_path):
    source = _dataset(tmp_path)
    destination = tmp_path / "manifest.json"
    config = _config(source, destination)
    manifest = sampler.build_manifest(source, config=config)
    manifest["stratum_population"]["2"] = 2

    with pytest.raises(ValueError, match="does not match the approved sampling configuration"):
        sampler.write_manifest(manifest, destination, config=config)

    assert not destination.exists()


def test_manifest_writer_rejects_gold_fields(tmp_path):
    source = _dataset(tmp_path)
    destination = tmp_path / "manifest.json"
    config = _config(source, destination)
    manifest = sampler.build_manifest(source, config=config)
    manifest["tasks"][0]["answer"] = "not allowed"

    with pytest.raises(ValueError, match="invalid or non-ID-only"):
        sampler.write_manifest(manifest, destination, config=config)

    assert not destination.exists()


def test_manifest_writer_rejects_destination_mismatch(tmp_path):
    source = _dataset(tmp_path)
    approved_destination = tmp_path / "approved.json"
    config = _config(source, approved_destination)
    manifest = sampler.build_manifest(source, config=config)

    with pytest.raises(PermissionError, match="approved destination"):
        sampler.write_manifest(manifest, tmp_path / "other.json", config=config)


def test_build_manifest_rejects_unanswerable_records(tmp_path):
    source = _dataset(tmp_path, answerable=False)
    config = _config(source, tmp_path / "manifest.json")

    with pytest.raises(ValueError, match="answerable MuSiQue-Ans split"):
        sampler.build_manifest(source, config=config)
