import copy

from race_recovery.preflight import validate_protocol_preflight


DIGEST = "a" * 64
BENCHMARK_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"


def valid_inputs():
    protocol = {
        "protocol_status": "FROZEN_PENDING_USER_APPROVAL",
        "model_provider": "ollama_local",
        "model": "qwen3.5:9b",
        "expected_model_digest": DIGEST,
        "benchmark": "tau-bench-2.0-airline",
        "benchmark_source_commit": BENCHMARK_COMMIT,
        "temperature": 0.0,
        "think": False,
        "num_ctx": 4096,
        "prompt_bundle_sha256": DIGEST,
        "tool_schema_sha256": DIGEST,
        "conditions": ["C0", "C1", "C2", "C3", "C4"],
        "agent_count": 3,
        "max_model_calls_per_task": 4,
        "max_tool_calls_per_task": 20,
        "max_steps_per_task": 30,
        "max_input_tokens_per_call": 3072,
        "max_output_tokens_per_call": 512,
        "max_total_input_tokens_per_task": 12288,
        "max_total_output_tokens_per_task": 2048,
        "max_tasks": 2,
        "replicates_per_task": 10,
        "model_call_components": {"agents": 3, "aggregator": 1},
        "fault_worlds": [
            "commit_then_response_lost",
            "no_commit_then_same_response_lost",
        ],
        "outcomes": {
            "primary": "untouched_benchmark_task_success",
            "safety": "trial_level_unsafe_side_effect_rate",
            "denominator": "all_assigned_trials",
            "unsafe_event_taxonomy": ["duplicate_mutation", "false_completion"],
        },
        "statistical_plan": {
            "sampling_unit": "task",
            "paired_estimator": "paired risk difference",
            "confidence_interval": "paired bootstrap interval",
            "multiplicity_method": "Holm",
            "missing_run_policy": "incomplete counts as failure",
            "stopping_rule": "fixed sample",
            "smallest_effect_of_practical_interest": 0.1,
            "sample_size_rationale": "pre-registered power analysis",
        },
        "runtime_freeze": {
            "ollama_version": "0.40.25",
            "host_os": "macOS",
            "host_architecture": "arm64",
            "context_length": 4096,
            "decoding_record_sha256": DIGEST,
            "verified_at": "2026-12-24T00:00:00+05:30",
        },
    }
    model = {
        "base_url": "http://127.0.0.1:11434",
        "model": "qwen3.5:9b",
        "expected_model_digest": DIGEST,
        "temperature": 0.0,
        "think": False,
        "num_ctx": 4096,
        "max_input_tokens_per_call": 3072,
        "max_output_tokens": 512,
        "max_request_bytes_per_call": 16384,
        "timeout_seconds": 120,
    }
    gates = {
        "policy_compliant_prefix": True,
        "mutation_semantics_audited": True,
        "read_only_observer": True,
        "semantic_postcondition": True,
        "matched_pre_intervention_state": True,
        "committed_world": True,
        "non_committed_world": True,
        "native_evaluator_compatible": True,
        "independent_safety_invariants": True,
    }
    manifest = {
        "benchmark_source_commit": BENCHMARK_COMMIT,
        "task_ids": [19, 42],
        "eligibility": {"19": copy.deepcopy(gates), "42": copy.deepcopy(gates)},
    }
    return protocol, model, manifest


def test_complete_freeze_record_is_ready_for_human_review_not_inference():
    protocol, model, manifest = valid_inputs()
    result = validate_protocol_preflight(protocol, model, manifest)
    assert result["status"] == "READY_FOR_HUMAN_REVIEW"
    assert result["error_count"] == 0
    assert result["inference_authorized"] is False
    assert result["approval_required"] is True


def test_current_draft_is_blocked_and_does_not_authorize_inference():
    protocol, model, manifest = valid_inputs()
    protocol["protocol_status"] = "DRAFT_NOT_APPROVED"
    protocol["conditions"] = [
        "normal_multi_agent", "fixed_retry", "fixed_rollback", "state_aware_recovery"
    ]
    protocol["max_tasks"] = None
    protocol["replicates_per_task"] = None
    result = validate_protocol_preflight(protocol, model, manifest)
    codes = {item["code"] for item in result["errors"]}
    assert result["status"] == "BLOCKED"
    assert {"PROTOCOL_NOT_FROZEN", "CONDITION_MATRIX", "RESOURCE_OR_SAMPLE_LIMIT"} <= codes
    assert result["inference_authorized"] is False


def test_digest_and_resource_mismatches_are_reported():
    protocol, model, manifest = valid_inputs()
    protocol["expected_model_digest"] = "b" * 64
    protocol["max_output_tokens_per_call"] = 1024
    result = validate_protocol_preflight(protocol, model, manifest)
    codes = {item["code"] for item in result["errors"]}
    assert "MODEL_DIGEST_MISMATCH" in codes
    assert "OUTPUT_BUDGET_MISMATCH" in codes


def test_ineligible_task_blocks_entire_manifest():
    protocol, model, manifest = valid_inputs()
    manifest["eligibility"]["42"]["non_committed_world"] = False
    result = validate_protocol_preflight(protocol, model, manifest)
    assert result["status"] == "BLOCKED"
    assert any(item["code"] == "TASK_NOT_ELIGIBLE" for item in result["errors"])


def test_missing_task_manifest_is_a_hard_blocker():
    protocol, model, _ = valid_inputs()
    result = validate_protocol_preflight(protocol, model, None)
    assert result["status"] == "BLOCKED"
    assert any(item["code"] == "TASK_MANIFEST_MISSING" for item in result["errors"])


def test_non_loopback_model_endpoint_is_rejected():
    protocol, model, manifest = valid_inputs()
    model["base_url"] = "https://api.example.com"
    result = validate_protocol_preflight(protocol, model, manifest)
    assert result["status"] == "BLOCKED"
    assert any(item["code"] == "NON_LOCAL_ENDPOINT" for item in result["errors"])
