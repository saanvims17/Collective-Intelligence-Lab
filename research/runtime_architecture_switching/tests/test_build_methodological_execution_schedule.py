"""Tests for the offline methodological-pilot execution scheduler."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import build_methodological_execution_schedule as scheduler


def manifest():
    tasks = []
    for hops, count in ((2, 12), (3, 8), (4, 4)):
        for i in range(count):
            tasks.append({
                "task_id": f"h{hops}_{i}",
                "source_line": len(tasks) + 1,
                "hop_count": hops,
                "condition_order": ["C", "D"] if i % 2 == 0 else ["D", "C"],
            })
    return {
        "manifest_version": 1,
        "protocol": "methodological_pilot",
        "protocol_version": "1.0",
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "dataset_filename": "musique_ans_v1.0_dev.jsonl",
        "dataset_sha256": "a" * 64,
        "sampling_method": "proportional_stratified_random_sampling_by_decomposition_length",
        "sampling_seed": 20261224,
        "execution_order_seed": 20261225,
        "eligible_records": 2417,
        "sample_size": 24,
        "stratum_population": {"2": 1252, "3": 760, "4": 405},
        "stratum_allocation": {"2": 12, "3": 8, "4": 4},
        "arms": ["C", "D"],
        "repetitions_per_arm": 3,
        "retry_policy": "no_retries",
        "tasks": tasks,
    }


def test_schedule_has_six_unique_executions_per_task_and_is_reproducible():
    source = manifest()
    digest = "b" * 64
    first = scheduler.build_schedule(source, digest, seed=20261225)
    second = scheduler.build_schedule(source, digest, seed=20261225)
    assert first == second
    assert len(first["tasks"]) == 24
    for row in first["tasks"]:
        assert len(row["executions"]) == 6
        assert set(row["executions"]) == set(scheduler.EXPECTED_LABELS)
        assert sum(x.startswith("C") for x in row["executions"]) == 3
        assert sum(x.startswith("D") for x in row["executions"]) == 3


def test_schedule_rejects_unapproved_seed():
    with pytest.raises(ValueError, match="approved value"):
        scheduler.build_schedule(manifest(), "b" * 64, seed=7)


def test_manifest_loader_preserves_id_only_boundary(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest()), encoding="utf-8")
    loaded, digest = scheduler.load_and_validate_manifest(path)
    assert len(loaded["tasks"]) == 24
    assert digest == scheduler.sha256_bytes(path.read_bytes())


def test_manifest_loader_rejects_question_or_gold_fields(tmp_path):
    data = manifest()
    data["tasks"][0]["answer"] = "gold"
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="ID/line/hop/order"):
        scheduler.load_and_validate_manifest(path)


def test_manifest_loader_rejects_wrong_seed_or_allocation(tmp_path):
    data = manifest()
    data["execution_order_seed"] = 42
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="approved"):
        scheduler.load_and_validate_manifest(path)
    data = manifest()
    data["tasks"] = data["tasks"][:-1]
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="24 tasks"):
        scheduler.load_and_validate_manifest(path)


def test_writer_requires_exact_destination_and_never_overwrites(tmp_path, monkeypatch):
    monkeypatch.setattr(scheduler, "PROJECT_ROOT", tmp_path)
    output = tmp_path / scheduler.EXPECTED_OUTPUT
    schedule = scheduler.build_schedule(manifest(), "b" * 64, seed=20261225)
    wrong = tmp_path / "other.json"
    with pytest.raises(PermissionError, match="must be"):
        scheduler.write_schedule(schedule, wrong)
    output.parent.mkdir(parents=True)
    output.write_text("immutable", encoding="utf-8")
    with pytest.raises(FileExistsError):
        scheduler.write_schedule(schedule, output)
    assert output.read_text(encoding="utf-8") == "immutable"
