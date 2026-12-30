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


def test_failure_artifact_exposes_request_diagnostics():
    diagnostics = {
        "request_bytes": 15852,
        "preflight_limit_bytes": 15000,
        "hard_limit_bytes": 16384,
    }
    ledger_failure_record = {
        "config": {"request_diagnostics_on_failure": diagnostics},
        "observed_usage_on_failure": None,
    }

    artifact = pilot._build_failure_artifact(
        failed_at="2026-12-30T00:00:00+00:00",
        task_id="task-1",
        run_id="run-1",
        exception_type="ValueError",
        message="preflight rejected request",
        active_executor_attempts=[],
        ledger_failure_record=ledger_failure_record,
        observed_usage=None,
        summary={},
    )

    assert artifact["request_diagnostics_on_failure"] == diagnostics
    assert artifact["ledger_failure_record"] == ledger_failure_record




def test_protocol_13_historical_approval_is_consumed_after_halted_pilot():
    config = json.loads(
        (PROJECT_ROOT / "configs" / "qwen_technical_pilot_protocol_1_3_proposal.json")
        .read_text(encoding="utf-8")
    )
    limits = pilot.protocol_limits_from_config(config)
    assert limits.version == "1.3"
    assert limits.max_input_tokens_per_call == 3456
    assert limits.max_preflight_request_bytes_per_call == 16000
    assert limits.context_headroom_tokens == 128
    assert limits.condition_input_token_limit == 13824
    # Preserve the historical fact that the user approved this exact pilot.
    assert config["status"] == "approved"
    assert config["approval_protocol_version"] == "1.3"
    assert all(config["approval"][key] is True for key in pilot.APPROVALS)
    assert config["authorization"]["status"] == "consumed_halted_incomplete"
    pilot.validate_config(config, require_approval=False)
    with pytest.raises(PermissionError, match="authorization was consumed"):
        pilot.validate_config(config, require_approval=True)


def test_protocol_13_unapproved_proposal_cannot_authorize_inference():
    config = json.loads(
        (PROJECT_ROOT / "configs" / "qwen_technical_pilot_protocol_1_3_proposal.json")
        .read_text(encoding="utf-8")
    )
    config["status"] = "proposed"
    config["approval_protocol_version"] = None
    config["approval"] = {key: False for key in pilot.APPROVALS}
    config["authorization"]["status"] = "proposed_not_approved"
    pilot.validate_config(config, require_approval=False)
    with pytest.raises(PermissionError):
        pilot.validate_config(config, require_approval=True)


def test_protocol_13_attempt_audit_uses_its_own_byte_and_token_limits():
    proposal = json.loads(
        (PROJECT_ROOT / "configs" / "qwen_technical_pilot_protocol_1_3_proposal.json")
        .read_text(encoding="utf-8")
    )
    limits = pilot.protocol_limits_from_config(proposal)
    attempts = _attempts(1)
    attempts[0]["request_bytes"] = 15852
    attempts[1]["counted_input_tokens"] = 3229
    attempts[1]["counted_output_tokens"] = 190
    usage = pilot._validate_attempt_group(attempts, 1, "protocol-1.3-fixture", limits)
    assert usage[0]["request_bytes"] == 15852
    assert usage[0]["input_tokens"] == 3229


def test_current_protocol_12_config_is_valid_but_its_inference_authorization_is_consumed():
    config = _config()
    pilot.validate_config(config, require_approval=False)
    with pytest.raises(PermissionError, match="authorization was consumed"):
        pilot.validate_config(config, require_approval=True)


def test_manifest_stage_approval_cannot_authorize_protocol_13_live_inference():
    config = json.loads(
        (PROJECT_ROOT / "configs" / "qwen_technical_pilot_protocol_1_3_proposal.json")
        .read_text(encoding="utf-8")
    )
    config["status"] = "approved"
    config["approval_protocol_version"] = "1.3"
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
            "pilot": {"protocol_version": "1.2", "condition_c_budget": {"input_token_limit": 12288, "output_token_limit": 2048, "generation_call_opportunities": 4}, "condition_d_budget": {"input_token_limit": 12288, "output_token_limit": 2048, "generation_call_opportunities": 4}},
            "num_ctx": 4096,
            "max_input_tokens_per_call": 3072,
            "max_output_tokens_per_call": 512,
            "max_preflight_request_bytes_per_call": 15000,
            "max_request_bytes_per_call": 16384,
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




def test_successful_run_validator_uses_protocol_13_condition_pool_limits():
    proposal = json.loads(
        (PROJECT_ROOT / "configs" / "qwen_technical_pilot_protocol_1_3_proposal.json")
        .read_text(encoding="utf-8")
    )
    stages = pilot.EXPECTED_STAGE_CALLS
    attempt_map = {stage: _attempts(count) for stage, count in stages.items()}
    metrics_map = {stage: _metrics(count) for stage, count in stages.items()}
    budget_snapshot = {
        "input_token_limit": 13824,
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
            "pilot": proposal["pilot"],
            "num_ctx": proposal["num_ctx"],
            "max_input_tokens_per_call": proposal["max_input_tokens_per_call"],
            "max_output_tokens_per_call": proposal["max_output_tokens_per_call"],
            "max_preflight_request_bytes_per_call": proposal["max_preflight_request_bytes_per_call"],
            "max_request_bytes_per_call": proposal["max_request_bytes_per_call"],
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
            "pilot": {"protocol_version": "1.2", "condition_c_budget": {"input_token_limit": 12288, "output_token_limit": 2048, "generation_call_opportunities": 4}, "condition_d_budget": {"input_token_limit": 12288, "output_token_limit": 2048, "generation_call_opportunities": 4}},
            "num_ctx": 4096,
            "max_input_tokens_per_call": 3072,
            "max_output_tokens_per_call": 512,
            "max_preflight_request_bytes_per_call": 15000,
            "max_request_bytes_per_call": 16384,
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
            "pilot": {"protocol_version": "1.2", "condition_c_budget": {"input_token_limit": 12288, "output_token_limit": 2048, "generation_call_opportunities": 4}, "condition_d_budget": {"input_token_limit": 12288, "output_token_limit": 2048, "generation_call_opportunities": 4}},
            "num_ctx": 4096,
            "max_input_tokens_per_call": 3072,
            "max_output_tokens_per_call": 512,
            "max_preflight_request_bytes_per_call": 15000,
            "max_request_bytes_per_call": 16384,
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



def test_approved_execution_rejects_an_unpinned_manifest_digest():
    config = _config()
    config["pilot"]["manifest_sha256"] = None
    with pytest.raises(PermissionError, match="manifest SHA-256 to be pinned"):
        pilot.validate_config(config, require_approval=True)


def test_protocol_12_rejects_runtime_version_other_than_verified_04026():
    config = _config()
    config["ollama_client_version"] = "0.40.25"
    config["ollama_server_version"] = "0.40.25"
    config["runtime_observation"]["cli_reported_version"] = "0.40.25"
    config["runtime_observation"]["server_api_version"] = "0.40.25"
    config["client_server_version_discrepancy"]["recommended_cli_version"] = "0.40.25"
    config["client_server_version_discrepancy"]["desktop_app_version"] = "0.40.25"
    config["client_server_version_discrepancy"]["server_api_version"] = "0.40.25"
    with pytest.raises(ValueError, match="0.40.26"):
        pilot.validate_config(config)


def test_agent_sample_loader_rejects_manifest_task_id_mismatch(tmp_path):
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
    manifest = {"tasks": tasks}
    manifest["tasks"][1]["task_id"] = "wrong_task_id"

    with pytest.raises(ValueError, match="Task ID mismatch"):
        pilot.load_agent_samples(manifest, dataset)
