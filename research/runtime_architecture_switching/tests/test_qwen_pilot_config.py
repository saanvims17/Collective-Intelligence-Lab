"""Safety checks for the proposed, not-yet-authorized Qwen technical pilot."""

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "configs" / "qwen_technical_pilot.json"


def test_technical_pilot_config_approval_state_is_internally_consistent() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    assert config["status"] in {"proposed", "approved"}
    assert config["pilot"]["protocol_version"] == "1.2"
    assert config["max_preflight_request_bytes_per_call"] == 15000
    assert config["pilot"]["dataset_sha256"] == (
        "15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b"
    )
    required_approvals = (
        "protocol_approved",
        "sampling_seed_approved",
        "manifest_creation_approved",
        "runtime_model_approved",
        "resource_limits_approved",
        "cost_accounting_approved",
        "live_inference_approved",
    )
    if config["status"] == "proposed":
        assert config["approval_protocol_version"] is None
        assert all(config["approval"][name] is False for name in required_approvals)
    else:
        assert config["approval_protocol_version"] == "1.2"
        assert all(config["approval"][name] is True for name in required_approvals)


def test_technical_pilot_config_freezes_local_resource_limits() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    assert config["provider"] == "local_ollama"
    assert config["num_ctx"] == 4096
    assert config["max_input_tokens_per_call"] == 3072
    assert config["max_output_tokens_per_call"] == 512
    assert config["max_request_bytes_per_call"] == 16384
    assert config["pilot"]["planned_generation_calls"] == 33
    assert config["pilot"]["condition_c_budget"] == {
        "input_token_limit": 12288,
        "output_token_limit": 2048,
        "generation_call_opportunities": 4,
    }
    assert config["pilot"]["condition_d_budget"] == config["pilot"]["condition_c_budget"]
    assert "No retries" in config["pilot"]["retry_policy"]
