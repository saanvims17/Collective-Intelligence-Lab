"""Offline tests for the guarded technical-pilot launcher."""

import importlib.util
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = PROJECT_ROOT / "scripts" / "run_technical_pilot.py"
SPEC = importlib.util.spec_from_file_location("run_technical_pilot", SCRIPT_PATH)
pilot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pilot)


def _record(task_id: str, hops: int) -> dict:
    return {
        "id": task_id,
        "question": f"Question for {task_id}?",
        "answer": "Answer",
        "answer_aliases": ["Answer"],
        "answerable": True,
        "paragraphs": [
            {
                "idx": 12,
                "title": "Evidence title",
                "paragraph_text": "The evidence supports the answer.",
                "is_supporting": True,
            }
        ],
        "question_decomposition": [{} for _ in range(hops)],
    }


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def test_offline_launcher_validates_manifest_and_dataset_without_api_calls(tmp_path):
    config_path = tmp_path / "technical_pilot_v2.json"
    budget_path = PROJECT_ROOT / "configs" / "budget.json"
    manifest_path = tmp_path / "manifest.json"
    dataset_path = tmp_path / "musique_ans_v1.0_dev.jsonl"

    records = [
        _record("task_2hop", 2),
        _record("task_3hop", 3),
        _record("task_4hop", 4),
    ]
    dataset_path.write_text(
        "".join(json.dumps(item) + "\n" for item in records),
        encoding="utf-8",
    )
    manifest = {
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "seed": 42,
        "sample_size": 3,
        "dataset_sha256": pilot.sha256_file(dataset_path),
        "tasks": [
            {"task_id": "task_2hop", "source_line": 1, "hop_count": 2},
            {"task_id": "task_3hop", "source_line": 2, "hop_count": 3},
            {"task_id": "task_4hop", "source_line": 3, "hop_count": 4},
        ],
    }
    _write_json(manifest_path, manifest)

    config = pilot.load_json(PROJECT_ROOT / "configs" / "technical_pilot_v2.json")
    config["benchmark"]["sample_size"] = 3
    config["benchmark"]["sampling_seed"] = 42
    config["benchmark"]["manifest_sha256"] = pilot.sha256_file(manifest_path)
    config["benchmark"]["strata"] = {
        "2-hop": "task_2hop",
        "3-hop": "task_3hop",
        "4-hop": "task_4hop",
    }
    _write_json(config_path, config)

    validated, loaded_manifest, selected = pilot.validate_config_and_manifest(
        config_path=config_path,
        budget_path=budget_path,
        manifest_path=manifest_path,
        dataset_path=dataset_path,
    )

    assert validated["model"]["reasoning_effort"] == "medium"
    assert validated["execution"]["max_output_tokens_per_call"] == 2000
    assert loaded_manifest["sample_size"] == 3
    assert [example.task_id for example, _ in selected] == [
        "task_2hop",
        "task_3hop",
        "task_4hop",
    ]
    # Evaluator-only gold is retained separately from the agent task.
    example, raw_record = selected[0]
    assert example.agent_task.question == raw_record["question"]
    assert example.evaluation_only.gold_answer == "Answer"
    assert not hasattr(example.agent_task, "answer")


def test_offline_launcher_rejects_dataset_checksum_mismatch(tmp_path):
    config_path = tmp_path / "config.json"
    manifest_path = tmp_path / "manifest.json"
    dataset_path = tmp_path / "dataset.jsonl"
    dataset_path.write_text("{}\n", encoding="utf-8")
    manifest = {
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "seed": 42,
        "sample_size": 3,
        "dataset_sha256": "incorrect",
        "tasks": [],
    }
    _write_json(manifest_path, manifest)
    config = pilot.load_json(PROJECT_ROOT / "configs" / "technical_pilot_v2.json")
    config["benchmark"]["manifest_sha256"] = pilot.sha256_file(manifest_path)
    _write_json(config_path, config)

    try:
        pilot.validate_config_and_manifest(
            config_path=config_path,
            budget_path=PROJECT_ROOT / "configs" / "budget.json",
            manifest_path=manifest_path,
            dataset_path=dataset_path,
        )
    except ValueError as exc:
        assert "Dataset SHA-256" in str(exc)
    else:
        raise AssertionError("Dataset checksum mismatch was not rejected.")


def test_prediction_maps_musique_source_ids_to_support_indices():
    from checkpoint.schema import CheckpointStatus, ExecutionState

    state = ExecutionState(
        status=CheckpointStatus.COMPLETE,
        provisional_answer="Answer",
        supporting_evidence=("P12", "P27"),
    )
    prediction = pilot._prediction("task_2hop", state)

    assert prediction.task_id == "task_2hop"
    assert prediction.predicted_answer == "Answer"
    assert prediction.predicted_support_indices == (12, 27)
    assert prediction.predicted_answerable is True



def test_live_launcher_refuses_unapproved_config_before_loading_api_key(tmp_path):
    import pytest

    config = pilot.load_json(PROJECT_ROOT / "configs" / "technical_pilot_v2.json")
    with pytest.raises(SystemExit, match="LIVE EXECUTION BLOCKED"):
        pilot.execute_live_pilot(
            config=config,
            config_path=PROJECT_ROOT / "configs" / "technical_pilot_v2.json",
            budget_path=PROJECT_ROOT / "configs" / "budget.json",
            manifest_path=PROJECT_ROOT / "artifacts" / "technical_pilot_manifest.json",
            dataset_path=tmp_path / "unused.jsonl",
            selected=[],
            official_repo=None,
        )
