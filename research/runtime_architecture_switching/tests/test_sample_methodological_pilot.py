"""Tests for the isolated methodological-pilot manifest gate."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import sample_methodological_pilot as sampler


def config():
    flags = {key: True for key in sampler.APPROVAL_FLAGS}
    flags["live_inference_approved"] = False
    return {
        "status": "approved",
        "approval": flags,
        "methodological_pilot": {
            "protocol_version": "1.0",
            "sample_size": 24,
            "repetitions_per_arm": 3,
            "arms": ["C", "D"],
            "retry_policy": "no_retries",
            "sampling_method": "proportional_stratified_random_sampling_by_decomposition_length",
            "eligible_records": 2417,
            "stratum_population": {"2": 1252, "3": 760, "4": 405},
            "stratum_allocation": {"2": 12, "3": 8, "4": 4},
            "sampling_seed": 111,
            "execution_order_seed": 222,
            "dataset_sha256": "a" * 64,
            "manifest_destination": "data/manifests/musique_methodological_pilot_24x3.json",
            "resource_policy": {
                "approved": True,
                "generation_calls_per_execution": 4,
                "per_arm_input_token_ceiling": 12288,
                "per_arm_output_token_ceiling": 2048,
                "per_call_input_token_ceiling": 3072,
                "per_call_output_token_ceiling": 512,
                "timeout_seconds": 120,
            },
        },
    }


def test_proportional_allocation_is_12_8_4():
    assert sampler.proportional_allocation({2: 1252, 3: 760, 4: 405}, 24) == {
        "2": 12, "3": 8, "4": 4
    }


def test_gate_rejects_unapproved_config():
    cfg = config()
    cfg["status"] = "proposed"
    with pytest.raises(PermissionError):
        sampler.validate_approval_config(cfg)


def test_gate_requires_literal_true_and_live_false():
    cfg = config()
    cfg["approval"]["sample_size_approved"] = 1
    with pytest.raises(PermissionError):
        sampler.validate_approval_config(cfg)
    cfg = config()
    cfg["approval"]["live_inference_approved"] = True
    with pytest.raises(PermissionError, match="live_inference_approved false"):
        sampler.validate_approval_config(cfg)


def test_gate_requires_distinct_seeds_and_checksum():
    cfg = config()
    cfg["methodological_pilot"]["execution_order_seed"] = 111
    with pytest.raises(PermissionError, match="distinct"):
        sampler.validate_approval_config(cfg)
    cfg = config()
    cfg["methodological_pilot"]["dataset_sha256"] = None
    with pytest.raises(PermissionError, match="SHA-256"):
        sampler.validate_approval_config(cfg)


def test_gate_requires_explicit_resource_policy():
    cfg = config()
    cfg["methodological_pilot"]["resource_policy"]["approved"] = False
    with pytest.raises(PermissionError, match="resource policy"):
        sampler.validate_approval_config(cfg)


def _manifest():
    tasks = []
    for hop, count in ((2, 12), (3, 8), (4, 4)):
        for i in range(count):
            tasks.append({"task_id": f"h{hop}_{i}", "source_line": len(tasks) + 1, "hop_count": hop, "condition_order": ["C", "D"] if i % 2 == 0 else ["D", "C"]})
    return {
        "manifest_version": 1,
        "protocol": "methodological_pilot",
        "protocol_version": "1.0",
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "dataset_filename": "musique_ans_v1.0_dev.jsonl",
        "dataset_sha256": "a" * 64,
        "sampling_method": "proportional_stratified_random_sampling_by_decomposition_length",
        "sampling_seed": 111,
        "execution_order_seed": 222,
        "eligible_records": 2417,
        "sample_size": 24,
        "stratum_population": {"2": 1252, "3": 760, "4": 405},
        "stratum_allocation": {"2": 12, "3": 8, "4": 4},
        "arms": ["C", "D"],
        "repetitions_per_arm": 3,
        "retry_policy": "no_retries",
        "tasks": tasks,
    }


def test_writer_rejects_unapproved_config_without_file(tmp_path):
    with pytest.raises(PermissionError):
        sampler.write_manifest(_manifest(), tmp_path / "manifest.json", approval_config={"status": "proposed"})
    assert not list(tmp_path.iterdir())


def test_writer_rejects_wrong_destination_and_never_overwrites(tmp_path, monkeypatch):
    monkeypatch.setattr(sampler, "PROJECT_ROOT", tmp_path)
    cfg = config()
    wrong = tmp_path / "wrong.json"
    with pytest.raises(PermissionError, match="destination"):
        sampler.write_manifest(_manifest(), wrong, approval_config=cfg)
    destination = tmp_path / cfg["methodological_pilot"]["manifest_destination"]
    destination.parent.mkdir(parents=True)
    original = b"immutable\n"
    destination.write_bytes(original)
    with pytest.raises(FileExistsError):
        sampler.write_manifest(_manifest(), destination, approval_config=cfg)
    assert destination.read_bytes() == original


def test_writer_rejects_gold_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(sampler, "PROJECT_ROOT", tmp_path)
    cfg = config()
    manifest = _manifest()
    manifest["tasks"][0]["answer"] = "gold"
    destination = tmp_path / cfg["methodological_pilot"]["manifest_destination"]
    with pytest.raises(ValueError, match="only task_id"):
        sampler.write_manifest(manifest, destination, approval_config=cfg)
    assert not destination.exists()


def test_writer_rejects_wrong_allocation(tmp_path, monkeypatch):
    monkeypatch.setattr(sampler, "PROJECT_ROOT", tmp_path)
    manifest = _manifest()
    manifest["stratum_allocation"] = {"2": 11, "3": 9, "4": 4}
    with pytest.raises(ValueError, match="approved methodological-pilot"):
        sampler.write_manifest(
            manifest,
            tmp_path / "data/manifests/musique_methodological_pilot_24x3.json",
            approval_config=config(),
        )


def test_manifest_writer_accepts_only_approved_metadata(tmp_path, monkeypatch):
    monkeypatch.setattr(sampler, "PROJECT_ROOT", tmp_path)
    cfg = config()
    destination = tmp_path / cfg["methodological_pilot"]["manifest_destination"]
    sampler.write_manifest(_manifest(), destination, approval_config=cfg)
    loaded = json.loads(destination.read_text(encoding="utf-8"))
    assert len(loaded["tasks"]) == 24
    assert loaded["repetitions_per_arm"] == 3
    assert loaded["stratum_allocation"] == {"2": 12, "3": 8, "4": 4}
    assert all(t["condition_order"] in (["C", "D"], ["D", "C"]) for t in loaded["tasks"])
    assert all(set(t) == {"task_id", "source_line", "hop_count", "condition_order"} for t in loaded["tasks"])
