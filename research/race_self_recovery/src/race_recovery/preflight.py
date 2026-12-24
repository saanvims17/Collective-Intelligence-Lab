"""Offline protocol preflight checks; never authorizes or runs inference.

The validator checks supplied freeze-record metadata only. It does not contact
Ollama, inspect a benchmark checkout, execute tasks, or turn approval into
permission to generate model output.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_EXPECTED_MODEL = "qwen3.5:9b"
_EXPECTED_BENCHMARK_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
_REQUIRED_CONDITIONS = {"C0", "C1", "C2", "C3", "C4"}
_REQUIRED_FAULT_WORLDS = {
    "commit_then_response_lost",
    "no_commit_then_same_response_lost",
}


def _issue(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}


def _is_sha256(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA256.fullmatch(value))


def _positive_int(value: Any) -> bool:
    return type(value) is int and value > 0


def validate_protocol_preflight(
    protocol: dict,
    model_config: dict,
    task_manifest: dict | None = None,
) -> dict:
    """Validate a proposed freeze record and return explicit blockers.

    A clean result is READY_FOR_HUMAN_REVIEW, never APPROVED and never
    inference-authorized. The user must separately approve confirmatory
    generation after reviewing the frozen artifacts.
    """
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    if not isinstance(protocol, dict):
        protocol = {}
        errors.append(_issue("PROTOCOL_NOT_OBJECT", "Protocol must be a JSON object."))
    if not isinstance(model_config, dict):
        model_config = {}
        errors.append(_issue("MODEL_CONFIG_NOT_OBJECT", "Model config must be a JSON object."))

    if protocol.get("protocol_status") not in {
        "FROZEN_PENDING_USER_APPROVAL", "APPROVED"
    }:
        errors.append(_issue(
            "PROTOCOL_NOT_FROZEN",
            "protocol_status must be FROZEN_PENDING_USER_APPROVAL or APPROVED.",
        ))

    if protocol.get("model_provider") != "ollama_local":
        errors.append(_issue("MODEL_PROVIDER", "Only ollama_local is permitted."))
    if protocol.get("model") != _EXPECTED_MODEL or model_config.get("model") != _EXPECTED_MODEL:
        errors.append(_issue("MODEL_TAG", f"Both records must pin {_EXPECTED_MODEL}."))
    protocol_digest = protocol.get("expected_model_digest")
    runtime_digest = model_config.get("expected_model_digest")
    if not _is_sha256(protocol_digest) or not _is_sha256(runtime_digest):
        errors.append(_issue("MODEL_DIGEST_MISSING", "Both records need a 64-character SHA-256 model digest."))
    elif protocol_digest != runtime_digest:
        errors.append(_issue("MODEL_DIGEST_MISMATCH", "Protocol and local model config digests differ."))

    endpoint = model_config.get("base_url")
    try:
        parsed = urlparse(endpoint) if isinstance(endpoint, str) else None
        if parsed is None or parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError
    except ValueError:
        errors.append(_issue("NON_LOCAL_ENDPOINT", "Model endpoint must be HTTP loopback only."))

    for key in ("temperature", "think", "num_ctx", "max_input_tokens_per_call",
                "max_output_tokens", "max_request_bytes_per_call", "timeout_seconds"):
        if key not in model_config:
            errors.append(_issue("RUNTIME_SETTING_MISSING", f"Local model config is missing {key}."))
    if model_config.get("temperature") != protocol.get("temperature"):
        errors.append(_issue("TEMPERATURE_MISMATCH", "Protocol and local config temperature differ."))
    if model_config.get("think") != protocol.get("think"):
        errors.append(_issue("THINK_MISMATCH", "Protocol and local config think setting differ."))
    if model_config.get("num_ctx") != protocol.get("num_ctx"):
        errors.append(_issue("CONTEXT_MISMATCH", "Protocol and local config context lengths differ."))
    if protocol.get("max_input_tokens_per_call") != model_config.get("max_input_tokens_per_call"):
        errors.append(_issue("INPUT_BUDGET_MISMATCH", "Per-call input-token ceilings differ."))
    if protocol.get("max_output_tokens_per_call") != model_config.get("max_output_tokens"):
        errors.append(_issue("OUTPUT_BUDGET_MISMATCH", "Per-call output-token ceilings differ."))

    if protocol.get("benchmark") != "tau-bench-2.0-airline":
        errors.append(_issue("BENCHMARK_SCOPE", "Benchmark must be pinned τ-bench 2.0 English airline."))
    if protocol.get("benchmark_source_commit") != _EXPECTED_BENCHMARK_COMMIT:
        errors.append(_issue("BENCHMARK_REVISION", "Protocol must pin the audited τ-bench source commit."))

    prompt_hash = protocol.get("prompt_bundle_sha256")
    schema_hash = protocol.get("tool_schema_sha256")
    if not _is_sha256(prompt_hash):
        errors.append(_issue("PROMPT_HASH", "A frozen prompt_bundle_sha256 is required."))
    if not _is_sha256(schema_hash):
        errors.append(_issue("TOOL_SCHEMA_HASH", "A frozen tool_schema_sha256 is required."))

    conditions = protocol.get("conditions")
    if not isinstance(conditions, list) or set(conditions) != _REQUIRED_CONDITIONS or len(conditions) != len(_REQUIRED_CONDITIONS):
        errors.append(_issue("CONDITION_MATRIX", "Conditions must contain C0, C1, C2, C3 and C4 exactly once."))

    for key in ("max_model_calls_per_task", "max_tool_calls_per_task",
                "max_steps_per_task", "max_input_tokens_per_call",
                "max_output_tokens_per_call", "max_total_input_tokens_per_task",
                "max_total_output_tokens_per_task", "max_tasks",
                "replicates_per_task"):
        if not _positive_int(protocol.get(key)):
            errors.append(_issue("RESOURCE_OR_SAMPLE_LIMIT", f"{key} must be a positive integer."))

    if _positive_int(protocol.get("max_model_calls_per_task")) and _positive_int(protocol.get("agent_count")):
        # Agent, user simulator, verifier and aggregator calls must all be
        # represented in the approved total; no hidden helper calls.
        declared_components = protocol.get("model_call_components")
        if not isinstance(declared_components, dict):
            errors.append(_issue("MODEL_CALL_ACCOUNTING", "model_call_components must enumerate every model-backed component."))
        else:
            values = list(declared_components.values())
            if any(type(v) is not int or v < 0 for v in values):
                errors.append(_issue("MODEL_CALL_ACCOUNTING", "Model-call component ceilings must be non-negative integers."))
            elif sum(values) > protocol["max_model_calls_per_task"]:
                errors.append(_issue("MODEL_CALL_ACCOUNTING", "Component call ceilings exceed max_model_calls_per_task."))
            elif declared_components.get("agents") != protocol["agent_count"]:
                errors.append(_issue("MODEL_CALL_ACCOUNTING", "Agent call ceiling must equal agent_count."))

    fault_worlds = protocol.get("fault_worlds")
    if not isinstance(fault_worlds, list) or set(fault_worlds) != _REQUIRED_FAULT_WORLDS or len(fault_worlds) != 2:
        errors.append(_issue("FAULT_WORLDS", "Both matched committed and non-committed response-loss worlds must be specified."))

    outcomes = protocol.get("outcomes")
    if not isinstance(outcomes, dict):
        errors.append(_issue("OUTCOME_DEFINITIONS", "outcomes object is required."))
    else:
        if outcomes.get("primary") != "untouched_benchmark_task_success":
            errors.append(_issue("PRIMARY_OUTCOME", "Primary outcome must be untouched benchmark task success."))
        if outcomes.get("safety") != "trial_level_unsafe_side_effect_rate":
            errors.append(_issue("SAFETY_OUTCOME", "Safety outcome must be trial-level unsafe side-effect rate."))
        if outcomes.get("denominator") != "all_assigned_trials":
            errors.append(_issue("OUTCOME_DENOMINATOR", "Outcome denominator must include all assigned trials."))
        if not isinstance(outcomes.get("unsafe_event_taxonomy"), list) or not outcomes["unsafe_event_taxonomy"]:
            errors.append(_issue("UNSAFE_EVENT_TAXONOMY", "A non-empty pre-registered unsafe-event taxonomy is required."))

    statistics = protocol.get("statistical_plan")
    if not isinstance(statistics, dict):
        errors.append(_issue("STATISTICAL_PLAN", "A statistical_plan object is required."))
    else:
        for key in ("sampling_unit", "paired_estimator", "confidence_interval",
                    "multiplicity_method", "missing_run_policy", "stopping_rule",
                    "smallest_effect_of_practical_interest", "sample_size_rationale"):
            if statistics.get(key) in (None, "", []):
                errors.append(_issue("STATISTICAL_PLAN_FIELD", f"statistical_plan.{key} is required."))
        if statistics.get("sampling_unit") != "task":
            errors.append(_issue("SAMPLING_UNIT", "Tasks must remain the primary sampling units; replicates are nested."))

    runtime_record = protocol.get("runtime_freeze")
    if not isinstance(runtime_record, dict):
        errors.append(_issue("RUNTIME_FREEZE", "runtime_freeze record is required."))
    else:
        for key in ("ollama_version", "host_os", "host_architecture", "context_length",
                    "decoding_record_sha256", "verified_at"):
            if runtime_record.get(key) in (None, ""):
                errors.append(_issue("RUNTIME_FREEZE_FIELD", f"runtime_freeze.{key} is required."))
        if runtime_record.get("context_length") != model_config.get("num_ctx"):
            errors.append(_issue("RUNTIME_CONTEXT", "Runtime freeze context length must match local config."))

    if task_manifest is None:
        errors.append(_issue("TASK_MANIFEST_MISSING", "A separately reviewed eligible-task manifest is required."))
    elif not isinstance(task_manifest, dict):
        errors.append(_issue("TASK_MANIFEST_INVALID", "Task manifest must be a JSON object."))
    else:
        if task_manifest.get("benchmark_source_commit") != _EXPECTED_BENCHMARK_COMMIT:
            errors.append(_issue("TASK_MANIFEST_REVISION", "Task manifest benchmark commit does not match protocol."))
        task_ids = task_manifest.get("task_ids")
        if not isinstance(task_ids, list) or not task_ids or any(not isinstance(x, (str, int)) for x in task_ids):
            errors.append(_issue("TASK_POPULATION", "Task manifest needs a non-empty explicit task_ids list."))
        elif len({str(x) for x in task_ids}) != len(task_ids):
            errors.append(_issue("TASK_POPULATION_DUPLICATES", "Task manifest contains duplicate task IDs."))
        eligibility = task_manifest.get("eligibility")
        required_gates = (
            "policy_compliant_prefix", "mutation_semantics_audited",
            "read_only_observer", "semantic_postcondition",
            "matched_pre_intervention_state", "committed_world",
            "non_committed_world", "native_evaluator_compatible",
            "independent_safety_invariants",
        )
        if not isinstance(eligibility, dict):
            errors.append(_issue("TASK_ELIGIBILITY", "Task manifest needs per-task eligibility gate records."))
        else:
            for task_id in task_ids if isinstance(task_ids, list) else []:
                record = eligibility.get(str(task_id), eligibility.get(task_id))
                if not isinstance(record, dict):
                    errors.append(_issue("TASK_ELIGIBILITY_RECORD", f"Task {task_id} has no eligibility record."))
                    continue
                failed = [gate for gate in required_gates if record.get(gate) is not True]
                if failed:
                    errors.append(_issue("TASK_NOT_ELIGIBLE", f"Task {task_id} fails eligibility gates: {', '.join(failed)}."))

    status = "BLOCKED" if errors else "READY_FOR_HUMAN_REVIEW"
    return {
        "schema_version": 1,
        "status": status,
        "inference_authorized": False,
        "approval_required": True,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "scope": {
            "benchmark": "tau-bench-2.0-airline",
            "benchmark_source_commit": _EXPECTED_BENCHMARK_COMMIT,
            "model": _EXPECTED_MODEL,
            "conditions": sorted(_REQUIRED_CONDITIONS),
        },
    }


def validate_preflight_files(protocol_path: str | Path, model_config_path: str | Path,
                             task_manifest_path: str | Path | None = None) -> dict:
    """Load JSON records and validate them; file access is local and read-only."""
    def load(path: str | Path) -> dict:
        try:
            value = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Could not read valid JSON from {path}: {exc}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"Expected a JSON object in {path}.")
        return value

    protocol = load(protocol_path)
    model_config = load(model_config_path)
    task_manifest = load(task_manifest_path) if task_manifest_path is not None else None
    return validate_protocol_preflight(protocol, model_config, task_manifest)
