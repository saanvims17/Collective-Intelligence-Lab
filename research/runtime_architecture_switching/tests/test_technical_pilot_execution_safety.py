"""Offline safety tests for the fail-closed local Qwen pilot runner."""

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
import run_technical_pilot as pilot  # noqa: E402


def _config():
    return json.loads(
        (PROJECT_ROOT / "configs" / "qwen_technical_pilot.json").read_text(encoding="utf-8")
    )


def test_run_provenance_records_git_revision_config_digest_and_effective_limits(tmp_path, monkeypatch):
    config = _config()
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        if args[1:3] == ["rev-parse", "HEAD"]:
            return SimpleNamespace(returncode=0, stdout="a" * 40 + "\n", stderr="")
        if args[1:3] == ["status", "--porcelain"]:
            return SimpleNamespace(
                returncode=0,
                stdout=" M research/runtime_architecture_switching/configs/qwen_technical_pilot.json\n",
                stderr="",
            )
        raise AssertionError(f"Unexpected git command: {args}")

    monkeypatch.setattr(pilot.subprocess, "run", fake_run)
    provenance = pilot.collect_run_provenance(tmp_path, config_path, config)

    assert provenance["source_revision"]["git_commit"] == "a" * 40
    assert provenance["source_revision"]["tracked_worktree_dirty"] is True
    assert provenance["source_revision"]["tracked_modified_paths"] == [
        "research/runtime_architecture_switching/configs/qwen_technical_pilot.json"
    ]
    assert provenance["config_sha256"] == hashlib.sha256(config_path.read_bytes()).hexdigest()
    assert provenance["protocol_version"] == "1.2"
    limits = provenance["effective_resource_limits"]
    assert limits["max_input_tokens_per_call"] == 3072
    assert limits["max_preflight_request_bytes_per_call"] == 15000
    assert limits["max_request_bytes_per_call"] == 16384
    assert limits["max_output_tokens_per_call"] == 512
    assert limits["condition_c_budget"] == config["pilot"]["condition_c_budget"]
    assert provenance["approval_state"]["status"] == config["status"]
    assert len(calls) == 2


def test_run_provenance_fails_closed_when_git_revision_is_unavailable(tmp_path, monkeypatch):
    config = _config()
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    def fake_run(args, **kwargs):
        return SimpleNamespace(returncode=128, stdout="", stderr="not a git repository")

    monkeypatch.setattr(pilot.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="exact Git source revision"):
        pilot.collect_run_provenance(tmp_path, config_path, config)


def _attempts(count):
    records = []
    for _ in range(count):
        records.append({
            "phase": "preflight",
            "status": "succeeded",
            "latency_ms": 1.25,
            "request_bytes": 400,
        })
        records.append({
            "phase": "generation",
            "status": "succeeded",
            "latency_ms": 12.5,
            "counted_input_tokens": 100,
            "counted_output_tokens": 20,
        })
    return records


def _metrics(count):
    return [
        {
            "preflight_latency_ms": 1.25,
            "generation_latency_ms": 8.0,
            "generation_http_latency_ms": 12.5,
            "counted_input_tokens": 100,
            "generation_input_tokens": 100,
            "output_tokens": 20,
        }
        for _ in range(count)
    ]


def test_unapproved_config_is_valid_but_cannot_authorize_live_execution():
    config = _config()
    config["status"] = "proposed"
    config["approval_protocol_version"] = None
    config["approval"] = {name: False for name in pilot.APPROVALS}

    pilot.validate_config(config, require_approval=False)
    with pytest.raises(PermissionError, match="Live inference is blocked"):
        pilot.validate_config(config, require_approval=True)


def test_manifest_stage_approval_cannot_authorize_live_inference():
    config = _config()
    config["status"] = "approved"
    config["approval"] = {name: True for name in pilot.APPROVALS}
    config["approval"]["live_inference_approved"] = False

    with pytest.raises(PermissionError, match="Live inference is blocked"):
        pilot.validate_config(config, require_approval=True)


def test_legacy_approved_original_workspace_config_is_rejected():
    legacy = _config()
    legacy["status"] = "approved"
    legacy["approval"] = {name: True for name in pilot.APPROVALS}
    legacy["pilot"]["retry_policy"] = (
        "SAP policy only; any retry must be logged and must not silently replace a task or execution"
    )
    legacy["pilot"].pop("protocol_version")
    legacy["pilot"].pop("dataset_sha256")
    legacy["pilot"].pop("manifest_sha256")
    with pytest.raises(ValueError, match="protocol version"):
        pilot.validate_config(legacy, require_approval=True)


@pytest.mark.parametrize(
    "url",
    [
        "https://localhost:11434",
        "http://example.com:11434",
        "http://localhost:11435",
        "http://localhost:11434/proxy",
    ],
)
def test_non_pinned_or_non_loopback_ollama_urls_are_rejected(url):
    with pytest.raises(ValueError, match="loopback"):
        pilot._require_loopback_url(url)


def test_pinned_local_ollama_url_is_accepted():
    assert pilot._require_loopback_url("http://localhost:11434") == "http://localhost:11434"

def test_config_rejects_boolean_cost_and_unpinned_hardware_values():
    config = _config()
    config["cost_accounting"]["provider_token_charge_inr"] = False
    with pytest.raises(ValueError, match="cost accounting"):
        pilot.validate_config(config)

    config = _config()
    config["hardware_runtime"]["memory_bytes"] = 16 * 1024**3 + 1
    with pytest.raises(ValueError, match="hardware provenance"):
        pilot.validate_config(config)


def test_manifest_requires_exact_seed_digest_and_one_task_per_hop_stratum(tmp_path):
    config = _config()
    manifest = {
        "manifest_version": 1,
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "dataset_filename": "musique_ans_v1.0_dev.jsonl",
        "dataset_sha256": config["pilot"]["dataset_sha256"],
        "sampling_method": "proportional_stratified_random_sampling_by_decomposition_length",
        "seed": config["pilot"]["sampling_seed"],
        "eligible_records": 2417,
        "sample_size": 3,
        "stratum_population": {"2": 1252, "3": 760, "4": 405},
        "stratum_allocation": {"2": 1, "3": 1, "4": 1},
        "tasks": [
            {"task_id": "task_two", "source_line": 2, "hop_count": 2},
            {"task_id": "task_three", "source_line": 3, "hop_count": 3},
            {"task_id": "task_four", "source_line": 4, "hop_count": 4},
        ],
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    config["pilot"]["manifest_sha256"] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    assert pilot.validate_manifest(manifest_path, config) == manifest

    manifest["tasks"][2]["hop_count"] = 3
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    config["pilot"]["manifest_sha256"] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="one task from each"):
        pilot.validate_manifest(manifest_path, config)


def test_manifest_rejects_population_metadata_that_does_not_match_verified_split(tmp_path):
    config = _config()
    manifest = {
        "manifest_version": 1,
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "dataset_filename": "musique_ans_v1.0_dev.jsonl",
        "dataset_sha256": config["pilot"]["dataset_sha256"],
        "sampling_method": "proportional_stratified_random_sampling_by_decomposition_length",
        "seed": config["pilot"]["sampling_seed"],
        "eligible_records": 2417,
        "sample_size": 3,
        "stratum_population": {"2": 1251, "3": 761, "4": 405},
        "stratum_allocation": {"2": 1, "3": 1, "4": 1},
        "tasks": [
            {"task_id": "task_two", "source_line": 2, "hop_count": 2},
            {"task_id": "task_three", "source_line": 3, "hop_count": 3},
            {"task_id": "task_four", "source_line": 4, "hop_count": 4},
        ],
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    config["pilot"]["manifest_sha256"] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()

    with pytest.raises(ValueError, match="differ from the verified dev split"):
        pilot.validate_manifest(manifest_path, config)


def test_manifest_cannot_be_used_without_a_pinned_digest(tmp_path):
    config = _config()
    config["pilot"]["manifest_sha256"] = None
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text("{}", encoding="utf-8")
    with pytest.raises(PermissionError, match="not pinned"):
        pilot.validate_manifest(manifest_path, config)


def test_agent_sample_loader_does_not_copy_gold_or_support_labels_into_task(tmp_path):
    config = _config()
    rows = []
    tasks = []
    for line_number, hops in enumerate((2, 3, 4), start=1):
        task_id = f"sample_{hops}"
        tasks.append({"task_id": task_id, "source_line": line_number, "hop_count": hops})
        rows.append({
            "id": task_id,
            "question": f"Question for {hops} hops?",
            "answer": "GOLD_ANSWER_SECRET",
            "answer_aliases": ["GOLD_ALIAS_SECRET"],
            "answerable": True,
            "question_decomposition": [{"question": "hidden"} for _ in range(hops)],
            "paragraphs": [{
                "idx": 0,
                "title": "Evidence title",
                "paragraph_text": "Evidence passage.",
                "is_supporting": True,
            }],
        })
    dataset = tmp_path / "dev.jsonl"
    dataset.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    manifest = {
        "tasks": tasks,
        "seed": config["pilot"]["sampling_seed"],
        "sample_size": 3,
        "dataset_sha256": config["pilot"]["dataset_sha256"],
    }

    samples = pilot.load_agent_samples(manifest, dataset)
    assert [sample.task_id for sample in samples] == ["sample_2", "sample_3", "sample_4"]
    serialized_tasks = [sample.agent_task.model_dump(mode="json") for sample in samples]
    serialized = json.dumps(serialized_tasks)
    assert "GOLD_ANSWER_SECRET" not in serialized
    assert "GOLD_ALIAS_SECRET" not in serialized
    assert "is_supporting" not in serialized
    assert "question_decomposition" not in serialized


def test_successful_run_requires_exact_generation_attempts_latency_and_budget_reconciliation():
    stages = pilot.EXPECTED_STAGE_CALLS
    attempt_map = {stage: _attempts(count) for stage, count in stages.items()}
    metrics_map = {stage: _metrics(count) for stage, count in stages.items()}
    budget_snapshot = {
        "input_token_limit": 12288,
        "output_token_limit": 2048,
        "input_tokens_used": 400,
        "output_tokens_used": 80,
        "input_tokens_reserved": 0,
        "output_tokens_reserved": 0,
        "completed_calls": 4,
        "pending_calls": 0,
        "halted": False,
    }
    run_record = {
        "status": "completed",
        "usage_complete": True,
        "config": {
            "initial_request_attempts": _attempts(1),
            "initial_request_metrics": _metrics(1),
            "request_attempts": attempt_map,
            "request_metrics": metrics_map,
            "condition_token_budgets": {"C": budget_snapshot, "D": budget_snapshot},
        },
    }
    checkpoint = SimpleNamespace(metadata=SimpleNamespace(
        model_id=pilot.EXPECTED_MODEL,
        model_digest=pilot.EXPECTED_DIGEST,
        input_tokens=100,
        output_tokens=20,
    ))

    observed = pilot.validate_successful_run(checkpoint, run_record)
    assert observed["checkpoint"] == 1
    assert sum(observed.values()) == 11


def test_successful_run_rejects_extra_generation_attempt_as_retry():
    stages = pilot.EXPECTED_STAGE_CALLS
    attempt_map = {stage: _attempts(count) for stage, count in stages.items()}
    attempt_map["A"].extend(_attempts(1))
    metrics_map = {stage: _metrics(count) for stage, count in stages.items()}
    budget_snapshot = {
        "input_token_limit": 12288, "output_token_limit": 2048,
        "input_tokens_used": 400, "output_tokens_used": 80,
        "input_tokens_reserved": 0, "output_tokens_reserved": 0,
        "completed_calls": 4, "pending_calls": 0, "halted": False,
    }
    run_record = {
        "status": "completed", "usage_complete": True,
        "config": {
            "initial_request_attempts": _attempts(1),
            "initial_request_metrics": _metrics(1),
            "request_attempts": attempt_map,
            "request_metrics": metrics_map,
            "condition_token_budgets": {"C": budget_snapshot, "D": budget_snapshot},
        },
    }
    checkpoint = SimpleNamespace(metadata=SimpleNamespace(
        model_id=pilot.EXPECTED_MODEL, model_digest=pilot.EXPECTED_DIGEST,
        input_tokens=100, output_tokens=20,
    ))
    with pytest.raises(ValueError, match="exactly 1 preflight/generation pairs"):
        pilot.validate_successful_run(checkpoint, run_record)

def test_successful_run_rejects_budget_usage_that_does_not_match_attempts():
    stages = pilot.EXPECTED_STAGE_CALLS
    attempt_map = {stage: _attempts(count) for stage, count in stages.items()}
    metrics_map = {stage: _metrics(count) for stage, count in stages.items()}
    budget_snapshot = {
        "input_token_limit": 12288,
        "output_token_limit": 2048,
        "input_tokens_used": 399,
        "output_tokens_used": 80,
        "input_tokens_reserved": 0,
        "output_tokens_reserved": 0,
        "completed_calls": 4,
        "pending_calls": 0,
        "halted": False,
    }
    run_record = {
        "status": "completed",
        "usage_complete": True,
        "config": {
            "initial_request_attempts": _attempts(1),
            "initial_request_metrics": _metrics(1),
            "request_attempts": attempt_map,
            "request_metrics": metrics_map,
            "condition_token_budgets": {"C": budget_snapshot, "D": {
                **budget_snapshot, "input_tokens_used": 400
            }},
        },
    }
    checkpoint = SimpleNamespace(metadata=SimpleNamespace(
        model_id=pilot.EXPECTED_MODEL,
        model_digest=pilot.EXPECTED_DIGEST,
        input_tokens=100,
        output_tokens=20,
    ))
    with pytest.raises(RuntimeError, match="input_tokens_used"):
        pilot.validate_successful_run(checkpoint, run_record)

def test_manifest_rejects_extra_gold_or_agent_content_fields(tmp_path):
    config = _config()
    manifest = {
        "manifest_version": 1,
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "dataset_filename": "musique_ans_v1.0_dev.jsonl",
        "dataset_sha256": config["pilot"]["dataset_sha256"],
        "sampling_method": "proportional_stratified_random_sampling_by_decomposition_length",
        "seed": config["pilot"]["sampling_seed"],
        "eligible_records": 2417,
        "sample_size": 3,
        "stratum_population": {"2": 1252, "3": 760, "4": 405},
        "stratum_allocation": {"2": 1, "3": 1, "4": 1},
        "tasks": [
            {"task_id": "task_two", "source_line": 2, "hop_count": 2},
            {"task_id": "task_three", "source_line": 3, "hop_count": 3},
            {"task_id": "task_four", "source_line": 4, "hop_count": 4},
        ],
    }
    manifest["tasks"][0]["answer"] = "gold must never be in the manifest"
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    config["pilot"]["manifest_sha256"] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()

    with pytest.raises(ValueError, match="frozen sampler metadata fields|only task_id, source_line, and hop_count"):
        pilot.validate_manifest(manifest_path, config)



def test_config_pins_protocol_12_calibrated_preflight_threshold():
    config = _config()
    assert config["pilot"]["protocol_version"] == "1.2"
    assert config["max_preflight_request_bytes_per_call"] == 15000
    config["max_preflight_request_bytes_per_call"] = 15001
    with pytest.raises(ValueError, match="max_preflight_request_bytes_per_call"):
        pilot.validate_config(config)


def test_each_run_uses_a_unique_output_directory_and_preserves_prior_failure(tmp_path):
    previous = tmp_path / "technical_pilot_qwen_20261223"
    previous.mkdir()
    failure_artifact = previous / "pilot_failure.json"
    failure_artifact.write_text('{"preserve": true}', encoding="utf-8")

    first = pilot.create_run_output_directory(tmp_path)
    second = pilot.create_run_output_directory(tmp_path)

    assert first != second
    assert first.is_dir() and second.is_dir()
    assert json.loads(failure_artifact.read_text(encoding="utf-8")) == {"preserve": True}


def test_protocol_11_approval_cannot_authorize_protocol_12():
    config = _config()
    config["status"] = "approved"
    config["approval"] = {name: True for name in pilot.APPROVALS}
    config["approval_protocol_version"] = None
    with pytest.raises(PermissionError, match="Fresh approval"):
        pilot.validate_config(config, require_approval=True)

    config["approval_protocol_version"] = "1.1"
    with pytest.raises(PermissionError, match="Fresh approval"):
        pilot.validate_config(config, require_approval=True)

    config["approval_protocol_version"] = "1.2"
    # The version marker alone is not enough; Stage 2 still needs all seven flags.
    config["approval"]["live_inference_approved"] = False
    with pytest.raises(PermissionError, match="all seven flags"):
        pilot.validate_config(config, require_approval=True)
