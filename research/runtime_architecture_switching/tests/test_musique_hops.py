"""Offline tests for aggregate-only MuSiQue hop-count inspection."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from inspect_musique_hops import inspect_hop_distribution  # noqa: E402


def test_reports_hop_distribution_without_exposing_decomposition(tmp_path):
    source = tmp_path / "fixture.jsonl"
    source.write_text(
        '{"id":"secret1","question_decomposition":[{"question":"private q1"},{"question":"private q2"}]}\n'
        '{"id":"secret2","question_decomposition":[{"question":"private q"}]}\n'
        '{"id":"secret3","question_decomposition":[{"question":"a"},{"question":"b"},{"question":"c"}]}\n',
        encoding="utf-8",
    )

    result = inspect_hop_distribution(source)

    assert result["records_seen"] == 3
    assert result["valid_decomposition_records"] == 3
    assert result["hop_count_distribution"] == [
        {"hop_count": 1, "records": 1, "proportion": pytest.approx(1 / 3)},
        {"hop_count": 2, "records": 1, "proportion": pytest.approx(1 / 3)},
        {"hop_count": 3, "records": 1, "proportion": pytest.approx(1 / 3)},
    ]
    assert "private" not in str(result)
    assert "secret" not in str(result)


def test_counts_missing_decomposition_and_malformed_json(tmp_path):
    source = tmp_path / "fixture.jsonl"
    source.write_text(
        '{"question_decomposition":[]}\n'
        '{"question_decomposition":"not-a-list"}\n'
        '{"question_decomposition":[{}]}\n'
        '{broken json}\n',
        encoding="utf-8",
    )

    result = inspect_hop_distribution(source)

    assert result["records_seen"] == 4
    assert result["missing_or_invalid_decomposition"] == 2
    assert result["valid_decomposition_records"] == 1
    assert result["malformed_json_records"] == 1


def test_limit_counts_nonblank_records(tmp_path):
    source = tmp_path / "fixture.jsonl"
    source.write_text(
        '\n{"question_decomposition":[{},{}]}\n'
        '{"question_decomposition":[{}]}\n'
        '{"question_decomposition":[{},{},{}]}\n',
        encoding="utf-8",
    )

    result = inspect_hop_distribution(source, limit=2)

    assert result["records_seen"] == 2
    assert result["limited"] is True
    assert result["valid_decomposition_records"] == 2


def test_missing_file_fails_clearly(tmp_path):
    with pytest.raises(FileNotFoundError):
        inspect_hop_distribution(tmp_path / "missing.jsonl")


def test_nonpositive_limit_is_rejected(tmp_path):
    source = tmp_path / "fixture.jsonl"
    source.write_text('{"question_decomposition":[{}]}\n', encoding="utf-8")

    with pytest.raises(ValueError, match="at least 1"):
        inspect_hop_distribution(source, limit=0)
