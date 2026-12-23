"""Offline tests for the single-request local Qwen validation runner."""
import importlib.util
from pathlib import Path

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "run_local_qwen_validation.py"
)
SPEC = importlib.util.spec_from_file_location("run_local_qwen_validation", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def test_loopback_localhost_endpoint_is_allowed():
    MODULE._require_loopback_endpoint("http://localhost:11434")


def test_non_loopback_endpoint_is_rejected():
    with pytest.raises(ValueError, match="non-loopback"):
        MODULE._require_loopback_endpoint("https://example.com")


def test_invalid_endpoint_is_rejected():
    with pytest.raises(ValueError, match="valid HTTP"):
        MODULE._require_loopback_endpoint("not-a-url")


def test_measurement_writer_uses_exclusive_unique_files(tmp_path, monkeypatch):
    monkeypatch.setattr(MODULE, "OUTPUT_DIR", tmp_path)
    first = MODULE._write_record({"attempt": 1})
    second = MODULE._write_record({"attempt": 2})

    assert first.exists()
    assert second.exists()
    assert first != second
    assert '"attempt": 1' in first.read_text(encoding="utf-8")
    assert '"attempt": 2' in second.read_text(encoding="utf-8")
