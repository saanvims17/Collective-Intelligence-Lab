"""Approval-boundary tests for the MuSiQue manifest writer."""

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts import sample_musique_stratified as sampler  # noqa: E402
from scripts.sample_musique_stratified import (
    build_manifest,
    validate_pilot_approval_config,
    write_manifest,
)


def approved_config():
    return {
        "status": "approved",
        "provider": "local_ollama",
        "model_tag": "qwen3.5:9b",
        "model_digest": "d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911",
        "ollama_base_url": "http://localhost:11434",
        "ollama_server_version": "0.40.25",
        "ollama_client_version": "0.40.25",
        "num_ctx": 4096,
        "max_input_tokens_per_call": 3072,
        "max_request_bytes_per_call": 16384,
        "max_output_tokens_per_call": 512,
        "temperature": 0,
        "think": False,
        "timeout_seconds": 120,
        "keep_alive": "5m",
        "runtime_observation": {
            "cli_path": "/usr/local/bin/ollama",
            "cli_reported_version": "0.40.25",
            "server_api_version": "0.40.25",
        },
        "client_server_version_discrepancy": {
            "recommended_cli_target": "/Applications/Ollama.app/Contents/Resources/ollama",
        },
        "hardware_runtime": {
            "platform_architecture": "arm64",
            "memory_bytes": 17179869184,
            "cpu": "Apple M3",
        },
        "cost_accounting": {
            "provider_token_charge_inr": 0,
            "do_not_use_openai_budget_json": True,
        },
        "pilot": {
            "protocol_version": "1.1",
            "tasks": 3,
            "sampling_seed": 20261223,
            "manifest_destination": "data/manifests/qwen_technical_pilot_seed_20261223.json",
            "planned_generation_calls": 33,
            "eligible_records": 2417,
            "stratum_population": {"2": 1252, "3": 760, "4": 405},
            "retry_policy": "No retries in this technical pilot. Ambiguous failures halt.",
            "dataset_sha256": "a" * 64,
            "manifest_sha256": None,
            "condition_c_budget": {
                "input_token_limit": 12288,
                "output_token_limit": 2048,
                "generation_call_opportunities": 4,
            },
            "condition_d_budget": {
                "input_token_limit": 12288,
                "output_token_limit": 2048,
                "generation_call_opportunities": 4,
            },
        },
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




def _sample_manifest():
    return {
        "manifest_version": 1,
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "dataset_filename": "musique_ans_v1.0_dev.jsonl",
        "dataset_sha256": "a" * 64,
        "sampling_method": "proportional_stratified_random_sampling_by_decomposition_length",
        "seed": 20261223,
        "eligible_records": 2417,
        "sample_size": 3,
        "stratum_population": {"2": 1252, "3": 760, "4": 405},
        "stratum_allocation": {"2": 1, "3": 1, "4": 1},
        "tasks": [
            {"task_id": "task_two", "source_line": 1, "hop_count": 2},
            {"task_id": "task_three", "source_line": 2, "hop_count": 3},
            {"task_id": "task_four", "source_line": 3, "hop_count": 4},
        ],
    }

def test_manifest_writer_rejects_unapproved_config_without_creating_file(tmp_path):
    destination = tmp_path / "manifest.json"

    with pytest.raises(PermissionError, match="Manifest creation requires approval"):
        write_manifest({"tasks": []}, destination, approval_config={
            "status": "proposed_not_approved",
            "approval": {},
        })

    assert not destination.exists()


def test_manifest_writer_accepts_only_complete_approval_config(tmp_path, monkeypatch):
    monkeypatch.setattr(sampler, "PROJECT_ROOT", tmp_path)
    destination = tmp_path / "data/manifests/qwen_technical_pilot_seed_20261223.json"
    config = approved_config()

    validate_pilot_approval_config(config)
    write_manifest(
        _sample_manifest(),
        destination,
        approval_config=config,
    )

    assert destination.is_file()
    assert '"manifest_version": 1' in destination.read_text(encoding="utf-8")


def test_manifest_approval_requires_literal_true_for_every_flag():
    config = approved_config()
    config["approval"]["live_inference_approved"] = 1

    with pytest.raises(PermissionError, match="live-inference flag"):
        validate_pilot_approval_config(config)

def test_manifest_creation_does_not_require_live_inference_approval(tmp_path, monkeypatch):
    monkeypatch.setattr(sampler, "PROJECT_ROOT", tmp_path)
    destination = tmp_path / "data/manifests/qwen_technical_pilot_seed_20261223.json"
    config = approved_config()
    config["approval"]["live_inference_approved"] = False

    validate_pilot_approval_config(config)
    write_manifest(_sample_manifest(), destination, approval_config=config)

    assert destination.is_file()


def test_manifest_creation_requires_explicit_boolean_live_inference_decision():
    config = approved_config()
    config["approval"].pop("live_inference_approved")

    with pytest.raises(PermissionError, match="live-inference flag"):
        validate_pilot_approval_config(config)


def test_manifest_approval_rejects_boolean_zero_cost():
    config = approved_config()
    config["cost_accounting"]["provider_token_charge_inr"] = False

    with pytest.raises(PermissionError, match="cost accounting"):
        validate_pilot_approval_config(config)

def test_manifest_writer_never_overwrites_an_existing_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(sampler, "PROJECT_ROOT", tmp_path)
    destination = tmp_path / "data/manifests/qwen_technical_pilot_seed_20261223.json"
    destination.parent.mkdir(parents=True)
    original = b'{"seed": 1, "tasks": []}\n'
    destination.write_bytes(original)

    with pytest.raises(FileExistsError):
        write_manifest(
            _sample_manifest(),
            destination,
            approval_config=approved_config(),
        )

    assert destination.read_bytes() == original
    assert list(destination.parent.iterdir()) == [destination]


def test_manifest_writer_publishes_valid_json_with_a_trailing_newline(tmp_path, monkeypatch):
    monkeypatch.setattr(sampler, "PROJECT_ROOT", tmp_path)
    destination = tmp_path / "data/manifests/qwen_technical_pilot_seed_20261223.json"
    write_manifest(
        _sample_manifest(),
        destination,
        approval_config=approved_config(),
    )

    raw = destination.read_bytes()
    assert raw.endswith(b"\n")
    assert json.loads(raw.decode("utf-8"))["seed"] == 20261223
    assert list(destination.parent.iterdir()) == [destination]

def test_legacy_approved_config_cannot_authorize_manifest_creation():
    legacy = approved_config()
    legacy["pilot"].pop("protocol_version")
    legacy["pilot"].pop("dataset_sha256")
    legacy["pilot"].pop("manifest_sha256")
    legacy["pilot"]["retry_policy"] = (
        "SAP policy only; any retry must be logged and must not silently replace a task or execution"
    )

    with pytest.raises(PermissionError, match="Legacy or mismatched"):
        validate_pilot_approval_config(legacy)


def test_manifest_writer_rejects_unverified_stratum_population(tmp_path, monkeypatch):
    monkeypatch.setattr(sampler, "PROJECT_ROOT", tmp_path)
    manifest = _sample_manifest()
    manifest["stratum_population"]["2"] -= 1
    manifest["stratum_population"]["3"] += 1

    with pytest.raises(ValueError, match="stratum population/allocation"):
        write_manifest(
            manifest,
            tmp_path / "data/manifests/qwen_technical_pilot_seed_20261223.json",
            approval_config=approved_config(),
        )


def test_manifest_writer_rejects_gold_fields_even_with_approved_config(tmp_path, monkeypatch):
    monkeypatch.setattr(sampler, "PROJECT_ROOT", tmp_path)
    manifest = _sample_manifest()
    manifest["tasks"][0]["answer"] = "not allowed in the manifest"

    with pytest.raises(ValueError, match="only ID/line/hop metadata"):
        write_manifest(
            manifest,
            tmp_path / "manifest.json",
            approval_config=approved_config(),
        )
    assert not (tmp_path / "manifest.json").exists()

def _musique_record(task_id, hops, *, answerable=True):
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


def test_build_manifest_selects_answerable_records_and_only_id_line_hop_fields(tmp_path):
    source = tmp_path / "musique_ans_v1.0_dev.jsonl"
    records = [
        _musique_record("two_hop", 2),
        _musique_record("three_hop", 3),
        _musique_record("four_hop", 4),
    ]
    source.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )

    manifest = build_manifest(source, sample_size=3, seed=20261223)

    assert manifest["sample_size"] == 3
    assert sorted(item["hop_count"] for item in manifest["tasks"]) == [2, 3, 4]
    assert all(set(item) == {"task_id", "source_line", "hop_count"} for item in manifest["tasks"])
    assert {item["task_id"] for item in manifest["tasks"]} == {
        "two_hop", "three_hop", "four_hop"
    }


def test_build_manifest_rejects_unanswerable_records(tmp_path):
    source = tmp_path / "musique_ans_v1.0_dev.jsonl"
    records = [
        _musique_record("two_hop", 2),
        _musique_record("three_hop", 3, answerable=False),
        _musique_record("four_hop", 4),
    ]
    source.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="answerable MuSiQue-Ans split"):
        build_manifest(source, sample_size=3, seed=20261223)
