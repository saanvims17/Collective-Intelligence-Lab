"""Approval-boundary tests for the MuSiQue manifest writer."""

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.sample_musique_stratified import (  # noqa: E402
    validate_pilot_approval_config,
    write_manifest,
)


def approved_config():
    return {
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


def test_manifest_writer_rejects_unapproved_config_without_creating_file(tmp_path):
    destination = tmp_path / "manifest.json"

    with pytest.raises(PermissionError, match="approved in full"):
        write_manifest({"tasks": []}, destination, approval_config={
            "status": "proposed_not_approved",
            "approval": {},
        })

    assert not destination.exists()


def test_manifest_writer_accepts_only_complete_approval_config(tmp_path):
    destination = tmp_path / "manifest.json"
    config = approved_config()

    validate_pilot_approval_config(config)
    write_manifest(
        {"manifest_version": 1, "tasks": []},
        destination,
        approval_config=config,
    )

    assert destination.is_file()
    assert '"manifest_version": 1' in destination.read_text(encoding="utf-8")


def test_manifest_approval_requires_literal_true_for_every_flag():
    config = approved_config()
    config["approval"]["live_inference_approved"] = 1

    with pytest.raises(PermissionError, match="approved in full"):
        validate_pilot_approval_config(config)

def test_manifest_writer_never_overwrites_an_existing_manifest(tmp_path):
    destination = tmp_path / "manifest.json"
    original = b'{"seed": 1, "tasks": []}\\n'
    destination.write_bytes(original)

    with pytest.raises(FileExistsError):
        write_manifest(
            {"manifest_version": 1, "seed": 20261223, "tasks": []},
            destination,
            approval_config=approved_config(),
        )

    assert destination.read_bytes() == original
    assert list(tmp_path.iterdir()) == [destination]


def test_manifest_writer_publishes_valid_json_with_a_trailing_newline(tmp_path):
    destination = tmp_path / "manifest.json"
    write_manifest(
        {"manifest_version": 1, "seed": 20261223, "tasks": []},
        destination,
        approval_config=approved_config(),
    )

    raw = destination.read_bytes()
    assert raw.endswith(b"\\n")
    assert json.loads(raw.decode("utf-8"))["seed"] == 20261223
    assert list(tmp_path.iterdir()) == [destination]
