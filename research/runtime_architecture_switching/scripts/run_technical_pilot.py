#!/usr/bin/env python3
"""Fail-closed launcher for the proposed three-task local-Qwen feasibility pilot.

This launcher never creates a sampling manifest. It only accepts a previously
created, SHA-256-pinned manifest after all seven approvals are explicitly set
in the reconciliation-branch configuration. The original CIL workspace and
its untracked runner/configuration are not read or modified.

Run from this project root:
  python scripts/run_technical_pilot.py --validate-only
  python scripts/run_technical_pilot.py --validate-only --official-repo /path/to/musique-official
  python scripts/run_technical_pilot.py --confirm-live-run --official-repo /path/to/musique-official

The second and third commands perform no generation unless the third command
is used and every approval, identity, data, manifest, budget, and output gate
passes. No retries or task substitutions are permitted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from urllib.request import Request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent.c1 import C1Agent
from agent.experiment_runner import FourConditionRunner
from agent.ollama_aggregator import OllamaCentralAggregator
from agent.ollama_config import OllamaConfig
from agent.protocol_limits import ProtocolLimits, protocol_limits_from_config
from agent.ollama_executor import OllamaC1StepExecutor
from agent.ollama_client import open_local_url
from checkpoint.manager import load_checkpoint
from checkpoint.schema import TaskData
from benchmark.musique import parse_musique_record
from benchmark.musique_checkpoint import run_musique_example_to_checkpoint
from benchmark.musique_predictions import MuSiQuePrediction, write_musique_predictions
from benchmark.musique_scoring import score_musique_answer
from persistence.experiment_ledger import ExperimentLedger

CONFIG = ROOT / "configs" / "qwen_technical_pilot.json"
APPROVALS = (
    "protocol_approved",
    "sampling_seed_approved",
    "manifest_creation_approved",
    "runtime_model_approved",
    "resource_limits_approved",
    "cost_accounting_approved",
    "live_inference_approved",
)
EXPECTED_MODEL = "qwen3.5:9b"
EXPECTED_DIGEST = "d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911"
EXPECTED_OLLAMA_VERSION = "0.40.26"
EXPECTED_PREFLIGHT_REQUEST_BYTES = 15000
EXPECTED_HARD_REQUEST_BYTES = 16384
EXPECTED_DATASET_DIGEST = "15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b"
EXPECTED_CONDITION_BUDGET = {
    "input_token_limit": 12288,
    "output_token_limit": 2048,
    "generation_call_opportunities": 4,
}
EXPECTED_STAGE_CALLS = {
    "A": 1,
    "B": 1,
    "C": 4,
    "D1": 1,
    "D2": 1,
    "D3": 1,
    "D_aggregator": 1,
}
CONDITIONS = ("A", "B", "C", "D")
OUTPUT_ROOT = ROOT / "data"


@dataclass(frozen=True)
class AgentTaskSample:
    """Agent-only task view; evaluator labels are deliberately not retained."""

    task_id: str
    agent_task: TaskData
    hop_count: int


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def read_json_object(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value


def exclusive_json(path: Path, value: Any) -> None:
    """Create an evidence file once; never replace an existing artifact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def authorization_receipt_path(protocol_version: str) -> Path:
    """Return the exclusive one-time authorization receipt path."""
    if not isinstance(protocol_version, str) or not re.fullmatch(r"1\\.[0-9]+", protocol_version):
        raise ValueError("Invalid protocol version for authorization receipt.")
    slug = protocol_version.replace(".", "_")
    return ROOT / "configs" / "authorization_receipts" / f"protocol_{slug}_consumed.json"


def require_unconsumed_authorization(config: dict[str, Any]) -> None:
    pilot = config.get("pilot")
    if not isinstance(pilot, dict):
        raise ValueError("Pilot metadata is missing for authorization receipt check.")
    receipt = authorization_receipt_path(pilot.get("protocol_version"))
    if receipt.exists():
        raise PermissionError(
            f"Protocol {pilot['protocol_version']} authorization was already consumed "
            f"(receipt: {receipt.relative_to(ROOT)}); a fresh approved protocol is required."
        )


def consume_authorization(config: dict[str, Any]) -> Path:
    """Atomically consume a one-time authorization before any model request."""
    pilot = config.get("pilot")
    if not isinstance(pilot, dict):
        raise ValueError("Pilot metadata is missing for authorization consumption.")
    version = pilot.get("protocol_version")
    receipt = authorization_receipt_path(version)
    exclusive_json(
        receipt,
        {
            "protocol_version": version,
            "authorization_status": "consumed",
            "consumed_at": datetime.now(timezone.utc).isoformat(),
            "outcome": "started",
            "planned_generation_calls": pilot.get("planned_generation_calls"),
            "manifest_sha256": pilot.get("manifest_sha256"),
            "model_tag": config.get("model_tag"),
            "model_digest": config.get("model_digest"),
            "reason": "One-time live authorization consumed before run directory creation and model dispatch.",
        },
    )
    return receipt


def _build_failure_artifact(
    *,
    failed_at: str,
    task_id: str | None,
    run_id: str | None,
    exception_type: str,
    message: str,
    active_executor_attempts: list[dict[str, Any]],
    ledger_failure_record: dict[str, Any] | None,
    observed_usage: dict[str, Any] | None,
    summary: dict[str, Any],
) -> dict[str, Any]:
    """Build a failure artifact without hiding request diagnostics from the ledger."""
    artifact: dict[str, Any] = {
        "failed_at": failed_at,
        "task_id": task_id,
        "run_id": run_id,
        "exception_type": exception_type,
        "message": message,
        "retry_performed": False,
        "active_executor_attempts": active_executor_attempts,
        "ledger_failure_record": ledger_failure_record,
        "observed_usage_on_failure": observed_usage,
        "partial_summary": summary,
    }
    if isinstance(ledger_failure_record, dict):
        ledger_config = ledger_failure_record.get("config")
        if isinstance(ledger_config, dict):
            diagnostics = ledger_config.get("request_diagnostics_on_failure")
            if diagnostics is not None:
                artifact["request_diagnostics_on_failure"] = diagnostics
    return artifact


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _require_int(value: object, expected: int, field: str) -> None:
    if type(value) is not int or value != expected:
        raise ValueError(f"{field} must be exactly {expected} (integer, not boolean).")


def _require_loopback_url(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("ollama_base_url must be a string.")
    parsed = urlsplit(value)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        or parsed.port != 11434
        or parsed.path not in {"", "/"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("The technical pilot permits only a plain-HTTP loopback Ollama endpoint.")
    return value.rstrip("/")


def validate_config(config: dict[str, Any], *, require_approval: bool = False) -> None:
    """Validate the frozen local-only protocol and optionally require approval."""
    if config.get("provider") != "local_ollama":
        raise ValueError("Only the local_ollama provider is permitted.")
    if config.get("model_tag") != EXPECTED_MODEL or config.get("model_digest") != EXPECTED_DIGEST:
        raise ValueError("The configured Qwen model tag/digest differs from the pinned runtime.")
    _require_loopback_url(config.get("ollama_base_url"))

    limits = protocol_limits_from_config(config)
    _require_int(config.get("num_ctx"), limits.num_ctx, "num_ctx")
    _require_int(config.get("max_input_tokens_per_call"), limits.max_input_tokens_per_call, "max_input_tokens_per_call")
    _require_int(config.get("max_preflight_request_bytes_per_call"), limits.max_preflight_request_bytes_per_call, "max_preflight_request_bytes_per_call")
    _require_int(config.get("max_request_bytes_per_call"), limits.max_request_bytes_per_call, "max_request_bytes_per_call")
    _require_int(config.get("max_output_tokens_per_call"), limits.max_output_tokens_per_call, "max_output_tokens_per_call")
    _require_int(config.get("temperature"), 0, "temperature")
    if config.get("think") is not False:
        raise ValueError("Qwen thinking must remain disabled.")
    _require_int(config.get("timeout_seconds"), 120, "timeout_seconds")
    if config.get("keep_alive") != "5m":
        raise ValueError("keep_alive must remain 5m.")

    pilot = config.get("pilot")
    if not isinstance(pilot, dict):
        raise ValueError("Pilot configuration is missing.")
    if pilot.get("protocol_version") not in {"1.2", "1.3"}:
        raise ValueError("Pilot config must select a supported explicit protocol version.")
    _require_int(pilot.get("tasks"), 3, "pilot.tasks")
    _require_int(pilot.get("sampling_seed"), 20261223, "pilot.sampling_seed")
    _require_int(pilot.get("planned_generation_calls"), 33, "pilot.planned_generation_calls")
    _require_int(pilot.get("eligible_records"), 2417, "pilot.eligible_records")
    if pilot.get("stratum_population") != {"2": 1252, "3": 760, "4": 405}:
        raise ValueError("Pinned MuSiQue hop-stratum population differs from the verified dev split.")
    if pilot.get("manifest_destination") != "data/manifests/qwen_technical_pilot_seed_20261223.json":
        raise ValueError("Unexpected manifest destination.")
    if pilot.get("dataset_sha256") != EXPECTED_DATASET_DIGEST:
        raise ValueError("Dataset SHA-256 is missing or differs from the frozen protocol.")
    manifest_digest = pilot.get("manifest_sha256")
    if manifest_digest is not None and not _is_sha256(manifest_digest):
        raise ValueError("pilot.manifest_sha256 must be null or a lowercase SHA-256 digest.")
    if require_approval and not _is_sha256(manifest_digest):
        raise PermissionError("Approved Protocol 1.2 execution requires the existing manifest SHA-256 to be pinned.")
    if not isinstance(pilot.get("retry_policy"), str) or not pilot["retry_policy"].startswith("No retries"):
        raise ValueError("This protocol requires the explicit no-retry failure policy.")
    for key in ("condition_c_budget", "condition_d_budget"):
        expected_budget = {
            "input_token_limit": limits.condition_input_token_limit,
            "output_token_limit": limits.condition_output_token_limit,
            "generation_call_opportunities": limits.generation_call_opportunities,
        }
        if pilot.get(key) != expected_budget:
            raise ValueError(f"{key} differs from the Protocol {limits.version} matched C/D resource policy.")

    cost = config.get("cost_accounting")
    if (
        not isinstance(cost, dict)
        or type(cost.get("provider_token_charge_inr")) is not int
        or cost.get("provider_token_charge_inr") != 0
        or cost.get("do_not_use_openai_budget_json") is not True
    ):
        raise ValueError("Local cost accounting is inconsistent with the protocol.")

    approval = config.get("approval")
    if not isinstance(approval, dict) or any(type(approval.get(key)) is not bool for key in APPROVALS):
        raise ValueError("All seven explicit approval flags must be present as booleans.")
    if config.get("status") not in {"proposed", "approved"}:
        raise ValueError("Config status must be proposed or approved.")
    approval_protocol_version = config.get("approval_protocol_version")
    if require_approval and approval_protocol_version != limits.version:
        raise PermissionError(
            "Live inference is blocked. Fresh approval must be explicitly bound to "
            f"Protocol {limits.version} by setting approval_protocol_version to {limits.version!r}."
        )
    if approval_protocol_version not in {None, limits.version}:
        raise ValueError(
            f"approval_protocol_version must be null or match Protocol {limits.version}."
        )
    if config.get("status") == "proposed" and any(approval.get(key) is not False for key in APPROVALS):
        raise ValueError("A proposed protocol must keep all seven approval flags false.")
    if require_approval and (
        config.get("status") != "approved"
        or any(approval.get(key) is not True for key in APPROVALS)
    ):
        pending = [key for key in APPROVALS if approval.get(key) is not True]
        raise PermissionError(
            "Live inference is blocked. Config must be approved and all seven flags true; "
            f"pending: {', '.join(pending)}."
        )

    runtime = config.get("runtime_observation")
    discrepancy = config.get("client_server_version_discrepancy")
    if not isinstance(runtime, dict) or not isinstance(discrepancy, dict):
        raise ValueError("Pinned Ollama runtime observation is missing.")
    if runtime.get("cli_path") != "/usr/local/bin/ollama":
        raise ValueError("Ollama CLI path differs from the verified local executable.")
    if runtime.get("cli_reported_version") != config.get("ollama_client_version"):
        raise ValueError("Configured Ollama CLI/client version fields disagree.")
    if runtime.get("server_api_version") != config.get("ollama_server_version"):
        raise ValueError("Configured Ollama server version fields disagree.")
    if config.get("ollama_server_version") != config.get("ollama_client_version"):
        raise ValueError("Ollama CLI and server versions must match for this frozen runtime.")
    if (
        config.get("ollama_server_version") != EXPECTED_OLLAMA_VERSION
        or runtime.get("cli_reported_version") != EXPECTED_OLLAMA_VERSION
        or runtime.get("server_api_version") != EXPECTED_OLLAMA_VERSION
        or discrepancy.get("recommended_cli_version") != EXPECTED_OLLAMA_VERSION
        or discrepancy.get("desktop_app_version") != EXPECTED_OLLAMA_VERSION
        or discrepancy.get("server_api_version") != EXPECTED_OLLAMA_VERSION
    ):
        raise ValueError(f"Protocol {limits.version} is pinned to the verified Ollama {EXPECTED_OLLAMA_VERSION} runtime.")
    if discrepancy.get("recommended_cli_target") != "/Applications/Ollama.app/Contents/Resources/ollama":
        raise ValueError("Unexpected Ollama CLI target.")

    hardware = config.get("hardware_runtime")
    if (
        not isinstance(hardware, dict)
        or hardware.get("platform_architecture") != "arm64"
        or type(hardware.get("memory_bytes")) is not int
        or hardware.get("memory_bytes") != 17179869184
        or hardware.get("cpu") != "Apple M3"
    ):
        raise ValueError("Pinned Apple M3 hardware provenance is missing or inconsistent.")

    # Keep the consumed-authorization gate last: malformed or stale approval
    # metadata should still produce its specific validation error, while a
    # fully valid Protocol 1.2 config remains blocked before any execution.
    if require_approval and limits.version == "1.2":
        raise PermissionError(
            "Protocol 1.2 authorization was consumed by the halted 2026-12-30 attempt; "
            "no further inference is permitted under that approval."
        )
    if require_approval:
        require_unconsumed_authorization(config)


def create_run_output_directory(output_root: Path, protocol_version: str = "1.2") -> Path:
    """Create a version-labelled run folder without touching prior evidence."""
    if protocol_version not in {"1.2", "1.3"}:
        raise ValueError(f"Unsupported protocol version for output directory: {protocol_version!r}.")
    output_root.mkdir(parents=True, exist_ok=True)
    run_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    version_slug = protocol_version.replace(".", "_")
    output_directory = output_root / (
        f"technical_pilot_qwen_{version_slug}_{run_stamp}_{uuid.uuid4().hex[:8]}"
    )
    output_directory.mkdir(parents=False, exist_ok=False)
    return output_directory


def resolve_project_path(relative_path: str) -> Path:
    candidate = (ROOT / relative_path).resolve()
    if not candidate.is_relative_to(ROOT.resolve()):
        raise ValueError(f"Configured path escapes the project root: {relative_path}")
    return candidate


def validate_manifest(path: Path, config: dict[str, Any]) -> dict[str, Any]:
    expected_digest = config["pilot"].get("manifest_sha256")
    if not _is_sha256(expected_digest):
        raise PermissionError("Manifest SHA-256 is not pinned in the approved config.")
    if not path.is_file():
        raise FileNotFoundError(f"Approved sampling manifest is missing: {path}")
    actual_digest = sha256_file(path)
    if actual_digest != expected_digest:
        raise ValueError("Sampling manifest SHA-256 mismatch; refusing to run.")
    manifest = read_json_object(path)
    required_keys = {
        "manifest_version", "dataset", "split", "dataset_filename",
        "dataset_sha256", "sampling_method", "seed", "eligible_records",
        "sample_size", "stratum_population", "stratum_allocation", "tasks",
    }
    if set(manifest) != required_keys:
        raise ValueError("Manifest must contain exactly the frozen sampler metadata fields.")
    _require_int(manifest.get("manifest_version"), 1, "manifest.manifest_version")
    if manifest.get("dataset") != "MuSiQue-Ans" or manifest.get("split") != "dev":
        raise ValueError("Manifest dataset/split identity is not MuSiQue-Ans dev.")
    if manifest.get("dataset_filename") != "musique_ans_v1.0_dev.jsonl":
        raise ValueError("Manifest dataset filename differs from the frozen dev split.")
    if manifest.get("sampling_method") != "proportional_stratified_random_sampling_by_decomposition_length":
        raise ValueError("Manifest sampling method differs from the frozen sampler.")
    if manifest.get("dataset_sha256") != config["pilot"]["dataset_sha256"]:
        raise ValueError("Manifest dataset digest differs from the approved config.")
    _require_int(manifest.get("seed"), config["pilot"]["sampling_seed"], "manifest.seed")
    _require_int(manifest.get("sample_size"), 3, "manifest.sample_size")
    eligible = manifest.get("eligible_records")
    if type(eligible) is not int or eligible != config["pilot"]["eligible_records"]:
        raise ValueError("Manifest eligible_records differs from the verified MuSiQue dev population.")
    population = manifest.get("stratum_population")
    allocation = manifest.get("stratum_allocation")
    expected_strata = {"2", "3", "4"}
    if not isinstance(population, dict) or set(population) != expected_strata:
        raise ValueError("Manifest population must contain exactly the 2/3/4-hop strata.")
    if not isinstance(allocation, dict) or set(allocation) != expected_strata:
        raise ValueError("Manifest allocation must contain exactly the 2/3/4-hop strata.")
    for hop in expected_strata:
        if type(population[hop]) is not int or population[hop] < 1:
            raise ValueError(f"Manifest population for {hop} hops must be positive.")
        if type(allocation[hop]) is not int or allocation[hop] != 1:
            raise ValueError("A three-task manifest must allocate exactly one task per hop stratum.")
    if population != config["pilot"]["stratum_population"]:
        raise ValueError("Manifest hop-stratum populations differ from the verified dev split.")
    if sum(population.values()) != eligible:
        raise ValueError("Manifest stratum populations do not sum to eligible_records.")
    tasks = manifest.get("tasks")
    if not isinstance(tasks, list) or len(tasks) != 3:
        raise ValueError("Manifest must contain exactly three task entries.")
    hop_counts = []
    source_lines = []
    task_ids = []
    for item in tasks:
        if not isinstance(item, dict) or set(item) != {"task_id", "source_line", "hop_count"}:
            raise ValueError("Manifest task entries must contain only task_id, source_line, and hop_count.")
        source_line = item.get("source_line")
        hop_count = item.get("hop_count")
        task_id = item.get("task_id")
        if type(source_line) is not int or source_line < 1:
            raise ValueError("Manifest source_line values must be positive integers.")
        if type(hop_count) is not int or hop_count not in {2, 3, 4}:
            raise ValueError("Manifest hop_count must be 2, 3, or 4.")
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("Manifest task_id must be a non-empty string.")
        source_lines.append(source_line)
        hop_counts.append(hop_count)
        task_ids.append(task_id)
    if sorted(hop_counts) != [2, 3, 4]:
        raise ValueError("Manifest must select exactly one task from each 2/3/4-hop stratum.")
    if len(set(source_lines)) != 3 or len(set(task_ids)) != 3:
        raise ValueError("Manifest source lines and task IDs must be unique.")
    return manifest


def validate_dataset_and_evaluator(official_repo: Path, config: dict[str, Any]) -> tuple[Path, Path]:
    official_repo = official_repo.resolve()
    dataset = official_repo / "data" / "musique_ans_v1.0_dev.jsonl"
    evaluator = official_repo / "evaluate_v1.0.py"
    if not evaluator.is_file() or not (official_repo / "metrics").is_dir():
        raise FileNotFoundError("Official MuSiQue evaluator or metrics directory is missing.")
    if not dataset.is_file():
        raise FileNotFoundError(f"MuSiQue dev dataset is missing: {dataset}")
    actual_digest = sha256_file(dataset)
    if actual_digest != config["pilot"]["dataset_sha256"]:
        raise ValueError("MuSiQue dataset SHA-256 mismatch; refusing to run.")
    return dataset, evaluator


def _read_local_json(url: str, timeout: float) -> dict[str, Any]:
    request = Request(url, headers={"Accept": "application/json"}, method="GET")
    with open_local_url(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Local Ollama endpoint did not return a JSON object: {url}")
    return payload


def verify_local_runtime(config: dict[str, Any]) -> dict[str, Any]:
    """Verify loopback endpoint, CLI/server versions, and immutable model digest."""
    base_url = _require_loopback_url(config["ollama_base_url"])
    timeout = float(config["timeout_seconds"])
    runtime = config["runtime_observation"]
    cli_path = Path(runtime["cli_path"])
    resolved_cli = cli_path.resolve(strict=True)
    expected_target = Path(config["client_server_version_discrepancy"]["recommended_cli_target"]).resolve(strict=True)
    if resolved_cli != expected_target:
        raise ValueError("Resolved Ollama CLI does not match the pinned Desktop-bundled executable.")
    completed = subprocess.run(
        [str(cli_path), "--version"],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    version_output = (completed.stdout + "\n" + completed.stderr).strip()
    expected_cli_version = runtime["cli_reported_version"]
    version_match = re.search(r"^ollama version is ([0-9]+\.[0-9]+\.[0-9]+)\s*$", version_output, re.MULTILINE)
    if completed.returncode != 0 or version_match is None or version_match.group(1) != expected_cli_version:
        raise RuntimeError(
            f"Ollama CLI version check failed; expected {expected_cli_version!r}, "
            f"exit={completed.returncode}, output={version_output!r}."
        )

    server_payload = _read_local_json(base_url + "/api/version", timeout)
    server_version = server_payload.get("version")
    if server_version != config["ollama_server_version"]:
        raise RuntimeError(
            f"Ollama server version mismatch: {server_version!r} != "
            f"{config['ollama_server_version']!r}."
        )
    hardware_config = config.get("hardware_runtime")
    if not isinstance(hardware_config, dict):
        raise ValueError("Pinned hardware/runtime metadata is missing.")
    if platform.system() != "Darwin":
        raise RuntimeError("The approved pilot runtime is pinned to macOS.")
    actual_architecture = platform.machine()
    if actual_architecture != hardware_config.get("platform_architecture"):
        raise RuntimeError(
            f"Hardware architecture mismatch: {actual_architecture!r} != "
            f"{hardware_config.get('platform_architecture')!r}."
        )
    try:
        actual_memory_bytes = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, OSError, ValueError) as exc:
        raise RuntimeError("Unable to verify physical memory size.") from exc
    if actual_memory_bytes != hardware_config.get("memory_bytes"):
        raise RuntimeError(
            f"Physical memory mismatch: {actual_memory_bytes} != "
            f"{hardware_config.get('memory_bytes')}."
        )
    cpu_query = subprocess.run(
        ["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    actual_cpu = cpu_query.stdout.strip()
    if cpu_query.returncode != 0 or actual_cpu != hardware_config.get("cpu"):
        raise RuntimeError(
            f"CPU model mismatch: {actual_cpu!r} != {hardware_config.get('cpu')!r}."
        )

    tags_payload = _read_local_json(base_url + "/api/tags", timeout)
    models = tags_payload.get("models")
    if not isinstance(models, list):
        raise RuntimeError("Ollama /api/tags response is missing its models list.")
    matches = [
        item for item in models
        if isinstance(item, dict)
        and config["model_tag"] in {item.get("name"), item.get("model")}
    ]
    if len(matches) != 1 or matches[0].get("digest") != config["model_digest"]:
        raise RuntimeError("Installed Ollama model tag does not resolve to the pinned SHA-256 digest.")

    return {
        "base_url": base_url,
        "cli_path": str(resolved_cli),
        "cli_version": expected_cli_version,
        "server_api_version": server_version,
        "model_tag": config["model_tag"],
        "model_digest": matches[0]["digest"],
        "hardware": {
            "os": platform.system(),
            "architecture": actual_architecture,
            "memory_bytes": actual_memory_bytes,
            "cpu": actual_cpu,
        },
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }


def make_ollama_config(raw: dict[str, Any]) -> OllamaConfig:
    return OllamaConfig(
        base_url=raw["ollama_base_url"],
        model=raw["model_tag"],
        expected_model_digest=raw["model_digest"],
        keep_alive=raw["keep_alive"],
        num_ctx=raw["num_ctx"],
        max_input_tokens_per_call=raw["max_input_tokens_per_call"],
        max_preflight_request_bytes_per_call=raw["max_preflight_request_bytes_per_call"],
        max_request_bytes_per_call=raw["max_request_bytes_per_call"],
        max_output_tokens=raw["max_output_tokens_per_call"],
        temperature=raw["temperature"],
        think=raw["think"],
        timeout_seconds=raw["timeout_seconds"],
    )


def load_agent_samples(manifest: dict[str, Any], dataset: Path) -> list[AgentTaskSample]:
    """Resolve selected records while retaining only the agent-facing task view."""
    by_line = {item["source_line"]: item for item in manifest["tasks"]}
    found: dict[str, AgentTaskSample] = {}
    with dataset.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            item = by_line.get(line_number)
            if item is None:
                continue
            record = json.loads(line)
            decomposition = record.get("question_decomposition")
            if not isinstance(decomposition, list) or len(decomposition) != item["hop_count"]:
                raise ValueError(f"Hop-count mismatch at MuSiQue source line {line_number}.")
            # Reuse the canonical adapter for complete source-record validation,
            # but retain only its agent-facing TaskData view. Evaluator labels and
            # decomposition contents are never placed in AgentTaskSample.
            parsed = parse_musique_record(record, line_number=line_number)
            if parsed.evaluation_only.answerable is not True:
                raise ValueError(
                    f"Pilot task at MuSiQue source line {line_number} is not answerable."
                )
            task_id = parsed.task_id
            if task_id != item["task_id"]:
                raise ValueError(f"Task ID mismatch at MuSiQue source line {line_number}.")
            if task_id in found:
                raise ValueError(f"Duplicate task ID in dataset: {task_id}")
            found[task_id] = AgentTaskSample(
                task_id=task_id,
                agent_task=parsed.agent_task,
                hop_count=item["hop_count"],
            )
    expected_ids = [item["task_id"] for item in manifest["tasks"]]
    if len(found) != 3 or set(found) != set(expected_ids):
        raise ValueError("Could not resolve the three manifest tasks from the dataset.")
    return [found[task_id] for task_id in expected_ids]


def load_evaluator_records(manifest: dict[str, Any], dataset: Path) -> dict[str, dict[str, Any]]:
    """Read gold/evaluator rows separately; this function is called after inference."""
    by_line = {item["source_line"]: item for item in manifest["tasks"]}
    found: dict[str, dict[str, Any]] = {}
    with dataset.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            item = by_line.get(line_number)
            if item is None:
                continue
            record = json.loads(line)
            parsed = parse_musique_record(record, line_number=line_number)
            if parsed.task_id != item["task_id"]:
                raise ValueError(f"Evaluator task ID mismatch at source line {line_number}.")
            if parsed.evaluation_only.answerable is not True:
                raise ValueError(
                    f"Evaluator task at source line {line_number} is not answerable."
                )
            found[item["task_id"]] = record
    if len(found) != 3:
        raise ValueError("Could not resolve exactly three evaluator records.")
    return found


def prediction(task_id: str, state: Any, valid_evidence: set[str]) -> MuSiQuePrediction:
    answer = getattr(state, "provisional_answer", "")
    if not isinstance(answer, str):
        raise ValueError(f"{task_id}: provisional_answer is not a string.")
    cited = getattr(state, "supporting_evidence", ())
    if not isinstance(cited, (tuple, list)):
        raise ValueError(f"{task_id}: supporting_evidence is not a sequence.")
    indices = []
    seen = set()
    for source_id in cited:
        if (
            not isinstance(source_id, str)
            or source_id not in valid_evidence
            or not source_id.startswith("P")
            or not source_id[1:].isdigit()
        ):
            raise ValueError(f"{task_id}: invalid MuSiQue evidence ID {source_id!r}.")
        index = int(source_id[1:])
        if index in seen:
            raise ValueError(f"{task_id}: duplicate support evidence ID {source_id!r}.")
        seen.add(index)
        indices.append(index)
    return MuSiQuePrediction(task_id, answer, tuple(indices), True)


def _validate_attempt_group(
    attempts: object, expected_calls: int, label: str, limits: ProtocolLimits
) -> list[dict[str, float | int]]:
    """Validate an exact no-retry attempt sequence and return per-call usage."""
    if not isinstance(attempts, list):
        raise ValueError(f"Missing request-attempt records for {label}.")
    expected_phases = ["preflight", "generation"] * expected_calls
    phases = [item.get("phase") for item in attempts if isinstance(item, dict)]
    if len(phases) != len(attempts) or phases != expected_phases:
        raise ValueError(f"{label} must contain exactly {expected_calls} preflight/generation pairs.")
    usage: list[dict[str, float | int]] = []
    for index in range(expected_calls):
        preflight, generation = attempts[index * 2:index * 2 + 2]
        for item in (preflight, generation):
            if item.get("status") != "succeeded":
                raise RuntimeError(f"{label} contains a failed attempt; no retry is permitted.")
            latency = item.get("latency_ms")
            if isinstance(latency, bool) or not isinstance(latency, (int, float)) or not math.isfinite(latency) or latency < 0:
                raise ValueError(f"{label} contains an invalid attempt latency.")
        request_bytes = preflight.get("request_bytes")
        input_tokens = generation.get("counted_input_tokens")
        output_tokens = generation.get("counted_output_tokens")
        if (
            type(request_bytes) is not int
            or not 1 <= request_bytes <= limits.max_preflight_request_bytes_per_call
            or request_bytes > limits.max_request_bytes_per_call
        ):
            raise ValueError(
                f"{label} request bytes must be within Protocol {limits.version} preflight "
                f"threshold {limits.max_preflight_request_bytes_per_call} "
                f"(hard ceiling {limits.max_request_bytes_per_call})."
            )
        if type(input_tokens) is not int or not 0 <= input_tokens <= limits.max_input_tokens_per_call:
            raise ValueError(f"{label} contains a missing or over-limit actual input token count.")
        if type(output_tokens) is not int or not 0 <= output_tokens <= limits.max_output_tokens_per_call:
            raise ValueError(f"{label} contains a missing or over-limit actual output token count.")
        usage.append({
            "request_bytes": request_bytes,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "preflight_latency_ms": preflight["latency_ms"],
            "generation_http_latency_ms": generation["latency_ms"],
        })
    return usage


def _validate_metric_group(
    metrics: object,
    expected_calls: int,
    label: str,
    attempt_usage: list[dict[str, float | int]],
) -> None:
    if not isinstance(metrics, list) or len(metrics) != expected_calls:
        raise ValueError(f"{label} must contain exactly {expected_calls} request metrics.")
    for index, item in enumerate(metrics):
        if not isinstance(item, dict):
            raise ValueError(f"{label} contains a malformed metric.")
        for field in ("preflight_latency_ms", "generation_latency_ms", "generation_http_latency_ms"):
            value = item.get(field)
            if value is None or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{label} is missing a valid {field} measurement.")
        for field in ("counted_input_tokens", "generation_input_tokens", "output_tokens"):
            value = item.get(field)
            if type(value) is not int or value < 0:
                raise ValueError(f"{label} is missing a valid {field} count.")
        observed = attempt_usage[index]
        if (
            item["preflight_latency_ms"] != observed["preflight_latency_ms"]
            or item["generation_http_latency_ms"] != observed["generation_http_latency_ms"]
            or item["counted_input_tokens"] != observed["input_tokens"]
            or item["generation_input_tokens"] != observed["input_tokens"]
            or item["output_tokens"] != observed["output_tokens"]
        ):
            raise RuntimeError(f"{label} persisted metrics do not match the recorded request attempts.")


def validate_successful_run(checkpoint: Any, run_record: dict[str, Any]) -> dict[str, int]:
    """Verify persisted generation attempts, latency, C/D pools, and total calls."""
    if run_record.get("status") != "completed" or run_record.get("usage_complete") is not True:
        raise RuntimeError("Experiment ledger does not contain a complete successful run.")
    run_config = run_record.get("config")
    if not isinstance(run_config, dict):
        raise ValueError("Experiment ledger run configuration is missing.")

    limits = protocol_limits_from_config(run_config)
    initial_usage = _validate_attempt_group(
        run_config.get("initial_request_attempts"), 1, "checkpoint", limits
    )
    _validate_metric_group(
        run_config.get("initial_request_metrics"), 1, "checkpoint", initial_usage
    )
    if (
        checkpoint.metadata.input_tokens != initial_usage[0]["input_tokens"]
        or checkpoint.metadata.output_tokens != initial_usage[0]["output_tokens"]
    ):
        raise RuntimeError("Checkpoint metadata token totals do not match the initial generation attempt.")

    attempts = run_config.get("request_attempts")
    metrics = run_config.get("request_metrics")
    if not isinstance(attempts, dict) or not isinstance(metrics, dict):
        raise ValueError("Persisted branch request attempts/metrics are missing.")
    actual = {"checkpoint": 1}
    stage_usage: dict[str, list[dict[str, float | int]]] = {}
    for stage, count in EXPECTED_STAGE_CALLS.items():
        stage_usage[stage] = _validate_attempt_group(attempts.get(stage), count, stage, limits)
        actual[stage] = count
        metric_value = metrics.get(stage)
        metric_group = [metric_value] if isinstance(metric_value, dict) else metric_value
        _validate_metric_group(metric_group, count, stage, stage_usage[stage])

    total = sum(actual.values())
    if total != 11:
        raise RuntimeError(f"Expected 11 generation calls per task; recorded {total}.")

    budgets = run_config.get("condition_token_budgets")
    if not isinstance(budgets, dict) or set(budgets) != {"C", "D"}:
        raise ValueError("Persisted matched C/D token-budget snapshots are missing.")
    pool_usage = {
        "C": stage_usage["C"],
        "D": stage_usage["D1"] + stage_usage["D2"] + stage_usage["D3"] + stage_usage["D_aggregator"],
    }
    for condition in ("C", "D"):
        snapshot = budgets[condition]
        if not isinstance(snapshot, dict):
            raise ValueError(f"Condition {condition} budget snapshot is malformed.")
        expected_input = sum(item["input_tokens"] for item in pool_usage[condition])
        expected_output = sum(item["output_tokens"] for item in pool_usage[condition])
        for field, expected in (
            ("input_token_limit", limits.condition_input_token_limit),
            ("output_token_limit", limits.condition_output_token_limit),
            ("completed_calls", limits.generation_call_opportunities),
            ("pending_calls", 0),
            ("input_tokens_reserved", 0),
            ("output_tokens_reserved", 0),
            ("input_tokens_used", expected_input),
            ("output_tokens_used", expected_output),
        ):
            value = snapshot.get(field)
            if type(value) is not int or value != expected:
                raise RuntimeError(
                    f"Condition {condition} budget field {field}={value!r}; expected {expected}."
                )
        if snapshot.get("halted") is not False:
            raise RuntimeError(f"Condition {condition} token budget is halted or malformed.")
    if checkpoint.metadata.model_id != EXPECTED_MODEL or checkpoint.metadata.model_digest != EXPECTED_DIGEST:
        raise RuntimeError("Checkpoint model provenance differs from the pinned Qwen model.")
    return actual

def run_official_evaluator(evaluator: Path, official_repo: Path, prediction_path: Path, gold_path: Path) -> dict[str, Any]:
    completed = subprocess.run(
        [sys.executable, str(evaluator), str(prediction_path), str(gold_path)],
        cwd=official_repo,
        capture_output=True,
        text=True,
        check=True,
        timeout=180,
    )
    try:
        metrics = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "Official evaluator did not return JSON on stdout. "
            f"stdout={completed.stdout[-4000:]!r}; stderr={completed.stderr[-4000:]!r}"
        ) from exc
    required = ("answer_f1", "answer_em", "support_f1")
    missing = [key for key in required if key not in metrics]
    if missing:
        raise RuntimeError(f"Official evaluator output missing {missing}: {metrics!r}")
    return metrics


def validate_only(raw: dict[str, Any], official_repo: Path | None, check_runtime: bool) -> int:
    validate_config(raw, require_approval=False)
    dataset: Path | None = None
    print("Configuration validation: PASSED")
    print("Provider/model: local Ollama / pinned Qwen 3.5 9B")
    limits = protocol_limits_from_config(raw)
    print(
        f"Protocol: {limits.version}; preflight byte threshold: "
        f"{limits.max_preflight_request_bytes_per_call} bytes (not a tokenizer); "
        f"per-call input/output: {limits.max_input_tokens_per_call}/{limits.max_output_tokens_per_call}; "
        f"context headroom: {limits.context_headroom_tokens}; retry policy: none"
    )
    if official_repo is not None:
        dataset, evaluator = validate_dataset_and_evaluator(official_repo, raw)
        print(f"Dataset checksum: PASSED ({dataset})")
        print(f"Official evaluator: PRESENT ({evaluator})")
    manifest_path = resolve_project_path(raw["pilot"]["manifest_destination"])
    manifest_digest = raw["pilot"].get("manifest_sha256")
    if manifest_path.is_file():
        if _is_sha256(manifest_digest):
            manifest = validate_manifest(manifest_path, raw)
            print("Sampling manifest checksum/schema: PASSED")
            if dataset is not None:
                resolved_samples = load_agent_samples(manifest, dataset)
                hop_summary = ", ".join(str(sample.hop_count) for sample in resolved_samples)
                print(
                    "Manifest task-to-dataset resolution: PASSED "
                    f"({len(resolved_samples)} tasks; hop counts in manifest order: {hop_summary})"
                )
        else:
            print("Sampling manifest present but NOT PINNED; live execution remains blocked.")
    else:
        print("Sampling manifest: not present in this worktree; none was created.")
    if check_runtime:
        provenance = verify_local_runtime(raw)
        print("Local Ollama runtime identity: PASSED")
        print(f"Server: {provenance['server_api_version']}; model digest: {provenance['model_digest']}")
    try:
        validate_config(raw, require_approval=True)
    except PermissionError as exc:
        print(f"Execution gate: BLOCKED AS EXPECTED ({exc})")
    else:
        print("Execution gate: approvals complete; live execution still requires --confirm-live-run.")
    print("No model generation calls made. No manifest created.")
    return 0


def execute_live_run(raw: dict[str, Any], official_repo: Path) -> int:
    validate_config(raw, require_approval=True)
    dataset, evaluator = validate_dataset_and_evaluator(official_repo, raw)
    manifest_path = resolve_project_path(raw["pilot"]["manifest_destination"])
    manifest = validate_manifest(manifest_path, raw)
    samples = load_agent_samples(manifest, dataset)
    if len(samples) != 3:
        raise RuntimeError("Exactly three agent-facing tasks must be resolved.")

    # All static and local-runtime checks complete before the first generation.
    runtime_before = verify_local_runtime(raw)
    ollama = make_ollama_config(raw)
    # Exclusive receipt creation closes the concurrent/repeated-run window.
    # It occurs after all static/runtime checks and before any generation.
    consume_authorization(raw)
    output_directory = create_run_output_directory(OUTPUT_ROOT, raw["pilot"]["protocol_version"])

    ledger: ExperimentLedger | None = None
    active_run_id: str | None = None
    all_predictions: dict[str, list[MuSiQuePrediction]] = {condition: [] for condition in CONDITIONS}
    summary: dict[str, Any] = {
        "pilot": "qwen_technical_pilot_20261223",
        "protocol_version": raw["pilot"]["protocol_version"],
        "started_at": datetime.now(timezone.utc).isoformat(),
        "model": ollama.model,
        "model_digest": ollama.expected_model_digest,
        "dataset_sha256": raw["pilot"]["dataset_sha256"],
        "manifest_sha256": raw["pilot"]["manifest_sha256"],
        "seed": manifest["seed"],
        "planned_generation_calls": 33,
        "observed_generation_calls": 0,
        "output_directory": str(output_directory.relative_to(ROOT)),
        "task_results": [],
        "retry_policy": "none",
    }
    active_executor: OllamaC1StepExecutor | None = None
    active_task_id: str | None = None
    try:
        exclusive_json(
            output_directory / "runtime_provenance.json",
            {
                "before": runtime_before,
                "config_model": ollama.model,
                "config_digest": ollama.expected_model_digest,
            },
        )
        ledger = ExperimentLedger(str(output_directory / "experiments.sqlite3"))
        for index, sample in enumerate(samples, start=1):
            slug = f"task{index}_{sample.task_id}"
            active_task_id = sample.task_id
            checkpoint_id = f"qwenpilot_{slug}_{uuid.uuid4().hex}"
            run_id = f"qwenpilot_{slug}_{uuid.uuid4().hex}"
            active_run_id = run_id
            original = OllamaC1StepExecutor(config=ollama)
            active_executor = original
            checkpoint, checkpoint_path = run_musique_example_to_checkpoint(
                sample,
                c1_agent=C1Agent(checkpoint_directory=output_directory / "checkpoints"),
                step_executor=original,
                checkpoint_id=checkpoint_id,
                checkpoint_after_steps=1,
                model_id=ollama.model,
                model_version=raw["ollama_server_version"],
                model_digest=ollama.expected_model_digest,
                prompt_version="ollama-qwen-c1-v1",
            )
            # Reloading performs the persisted checkpoint envelope/hash check
            # before any experimental branch is allowed to issue a request.
            checkpoint = load_checkpoint(checkpoint_path)
            runner = FourConditionRunner(
                executor_factory=lambda: OllamaC1StepExecutor(config=ollama),
                aggregator=OllamaCentralAggregator(config=ollama),
                post_checkpoint_steps=1,
            )
            saved_id, result = runner.run_and_persist(
                checkpoint=checkpoint,
                original_executor=original,
                ledger=ledger,
                run_id=run_id,
                config=raw,
            )
            if saved_id != run_id:
                raise RuntimeError("Unexpected run ID returned by the experiment ledger.")

            observed_steps = {
                "checkpoint": len(checkpoint.metadata.request_metrics),
                "A": result.condition_a.steps,
                "B": result.condition_b.steps,
                "C": result.condition_c.steps,
                "D_agents": sum(agent.steps for agent in result.condition_d_agents),
                "D_aggregator": 1,
            }
            if observed_steps != {
                "checkpoint": 1, "A": 1, "B": 1, "C": 4, "D_agents": 3, "D_aggregator": 1,
            }:
                raise RuntimeError(f"Observed branch step counts violate the protocol: {observed_steps}")

            run_record = ledger.get_run(run_id)
            if run_record is None:
                raise RuntimeError("Experiment ledger did not return the persisted run.")
            call_counts = validate_successful_run(checkpoint, run_record)
            summary["observed_generation_calls"] += sum(call_counts.values())
            states = {
                "A": result.condition_a.state,
                "B": result.condition_b.state,
                "C": result.condition_c.state,
                "D": result.condition_d_aggregation.state,
            }
            valid_ids = {item.source_id for item in sample.agent_task.evidence}
            task_dir = output_directory / slug
            task_dir.mkdir(parents=False, exist_ok=False)
            for condition in CONDITIONS:
                pred = prediction(sample.task_id, states[condition], valid_ids)
                all_predictions[condition].append(pred)
                write_musique_predictions(
                    [pred],
                    task_dir / f"condition_{condition}.jsonl",
                    expected_task_ids=[sample.task_id],
                )
                # Gold records are deliberately not loaded until all agents
                # have completed this task.
            exclusive_json(
                task_dir / "observable_outputs.json",
                {key: value.model_dump(mode="json") for key, value in states.items()},
            )
            summary["task_results"].append({
                "task_id": sample.task_id,
                "hop_count": sample.hop_count,
                "checkpoint_id": checkpoint.checkpoint_id,
                "checkpoint_sha256": sha256_file(checkpoint_path),
                "checkpoint_path": str(checkpoint_path.relative_to(ROOT)),
                "run_id": saved_id,
                "generation_calls": sum(call_counts.values()),
                "generation_calls_by_stage": call_counts,
                "condition_token_budgets": run_record["config"]["condition_token_budgets"],
                "output_directory": str(task_dir.relative_to(ROOT)),
            })
            exclusive_json(
                output_directory / f"{slug}_completion.json",
                {"task_id": sample.task_id, "run_id": saved_id, "generation_calls": call_counts},
            )
            print(f"[{index}/3] {sample.task_id}: persisted and audited ({sum(call_counts.values())} generation calls).")

        if summary["observed_generation_calls"] != 33:
            raise RuntimeError(
                f"Expected exactly 33 generation calls; observed {summary['observed_generation_calls']}."
            )

        # Gold-side rows are loaded only after all model work has completed.
        gold_records = load_evaluator_records(manifest, dataset)
        for item in summary["task_results"]:
            task_id = item["task_id"]
            raw_gold = gold_records[task_id]
            evaluation = parse_musique_record(raw_gold).evaluation_only
            task_predictions = {
                condition: next(pred for pred in all_predictions[condition] if pred.task_id == task_id)
                for condition in CONDITIONS
            }
            item["answer_scores"] = {}
            for condition, pred in task_predictions.items():
                score = score_musique_answer(pred.predicted_answer, evaluation)
                item["answer_scores"][condition] = {
                    "exact_match": score.exact_match,
                    "answer_f1": score.answer_f1,
                    "matched_gold_alias": score.matched_gold_alias,
                }
            score_path = ROOT / item["output_directory"] / "answer_scores.json"
            exclusive_json(score_path, item["answer_scores"])

        combined_dir = output_directory / "combined_predictions"
        combined_dir.mkdir(parents=False, exist_ok=False)
        expected_ids = [item["task_id"] for item in manifest["tasks"]]
        combined_paths: dict[str, Path] = {}
        for condition in CONDITIONS:
            path = combined_dir / f"condition_{condition}.jsonl"
            write_musique_predictions(all_predictions[condition], path, expected_task_ids=expected_ids)
            combined_paths[condition] = path

        with tempfile.TemporaryDirectory(prefix="qwen_pilot_gold_") as temp_dir:
            gold_path = Path(temp_dir) / "sampled_gold.jsonl"
            with gold_path.open("x", encoding="utf-8") as handle:
                for task in manifest["tasks"]:
                    handle.write(json.dumps(gold_records[task["task_id"]], ensure_ascii=False) + "\n")
            official_metrics = {
                condition: run_official_evaluator(evaluator, official_repo, path, gold_path)
                for condition, path in combined_paths.items()
            }

        runtime_after = verify_local_runtime(raw)
        exclusive_json(
            output_directory / "runtime_provenance_after.json",
            runtime_after,
        )
        exclusive_json(output_directory / "official_evaluator_metrics.json", official_metrics)
        summary["official_evaluator_metrics"] = official_metrics
        summary["combined_prediction_files"] = {
            condition: str(path.relative_to(ROOT)) for condition, path in combined_paths.items()
        }
        summary["finished_at"] = datetime.now(timezone.utc).isoformat()
        exclusive_json(output_directory / "pilot_summary.json", summary)
        print(f"Pilot complete: {output_directory.relative_to(ROOT)}")
        return 0
    except Exception as exc:
        ledger_failure_record = None
        if ledger is not None and active_run_id is not None:
            try:
                ledger_failure_record = ledger.get_run(active_run_id)
            except Exception as ledger_error:
                ledger_failure_record = {
                    "read_error": type(ledger_error).__name__,
                    "message": str(ledger_error),
                }
        observed_usage = (
            ledger_failure_record.get("observed_usage_on_failure")
            if isinstance(ledger_failure_record, dict)
            else None
        )
        if isinstance(observed_usage, dict):
            summary["observed_generation_calls"] += observed_usage["generation_attempts"]
            summary["observed_generation_usage_on_failed_task"] = observed_usage
        failure = _build_failure_artifact(
            failed_at=datetime.now(timezone.utc).isoformat(),
            task_id=active_task_id,
            run_id=active_run_id,
            exception_type=type(exc).__name__,
            message=str(exc),
            active_executor_attempts=[
                item.__dict__ for item in getattr(active_executor, "request_attempts", [])
            ],
            ledger_failure_record=ledger_failure_record,
            observed_usage=observed_usage,
            summary=summary,
        )
        exclusive_json(output_directory / "pilot_failure.json", failure)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--validate-only", action="store_true", help="Validate offline configuration and optional local inputs; no inference.")
    mode.add_argument("--confirm-live-run", action="store_true", help="Acknowledge exactly 33 local generation calls after every approval gate passes.")
    parser.add_argument("--config", type=Path, default=CONFIG, help="Explicit protocol configuration file; defaults to historical Protocol 1.2.")
    parser.add_argument("--official-repo", type=Path, default=os.environ.get("MUSIQUE_OFFICIAL_REPO"), help="Path to the official MuSiQue repository.")
    parser.add_argument("--check-runtime", action="store_true", help="With --validate-only, check local Ollama CLI/server/model identity without generation.")
    args = parser.parse_args()
    if args.check_runtime and not args.validate_only:
        parser.error("--check-runtime is available only with --validate-only.")

    raw = read_json_object(args.config)
    official_repo = Path(args.official_repo) if args.official_repo is not None else None
    if args.validate_only:
        return validate_only(raw, official_repo, args.check_runtime)
    if official_repo is None:
        parser.error("--confirm-live-run requires --official-repo or MUSIQUE_OFFICIAL_REPO.")
    validate_config(raw, require_approval=True)
    return execute_live_run(raw, official_repo)


if __name__ == "__main__":
    raise SystemExit(main())
