"""Configuration assertions for the explicitly approved Protocol 1.2 technical pilot."""

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "configs" / "qwen_technical_pilot.json"


def test_technical_pilot_config_records_explicit_protocol_12_approval() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    assert config["status"] == "approved"
    assert config["approval_protocol_version"] == "1.2"
    assert config["pilot"]["protocol_version"] == "1.2"
    assert config["pilot"]["manifest_sha256"] == (
        "470a6bc7298ecbc63c4e2d8402cbe0735ddbac252c5da1134de2d75b749389b0"
    )
    assert config["authorization"]["approved_by"] == "explicit_user_approval_in_chat"
    assert "exactly 33" in config["authorization"]["approved_scope"]
    required_approvals = (
        "protocol_approved",
        "sampling_seed_approved",
        "manifest_creation_approved",
        "runtime_model_approved",
        "resource_limits_approved",
        "cost_accounting_approved",
        "live_inference_approved",
    )
    assert all(config["approval"][name] is True for name in required_approvals)


def test_technical_pilot_config_freezes_local_resource_limits() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    assert config["provider"] == "local_ollama"
    assert config["num_ctx"] == 4096
    assert config["max_input_tokens_per_call"] == 3072
    assert config["max_output_tokens_per_call"] == 512
    assert config["max_preflight_request_bytes_per_call"] == 15000
    assert config["max_request_bytes_per_call"] == 16384
    assert config["pilot"]["planned_generation_calls"] == 33
    assert config["pilot"]["condition_c_budget"] == {
        "input_token_limit": 12288,
        "output_token_limit": 2048,
        "generation_call_opportunities": 4,
    }
    assert config["pilot"]["condition_d_budget"] == config["pilot"]["condition_c_budget"]
    assert config["pilot"]["retry_policy"].startswith("No retries")
    assert config["ollama_client_version"] == "0.40.26"
    assert config["ollama_server_version"] == "0.40.26"
