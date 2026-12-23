"""Create a reproducible hop-stratified MuSiQue task manifest.

Only task IDs, source line numbers, and hop counts are written. Questions,
answers, passages, support labels, and decomposition contents are never copied.
The manifest is intended for pilot/task assignment, not a model result.
"""

import argparse
import hashlib
import json
import os
import random
import re
import tempfile
import sys
from collections import defaultdict
from pathlib import Path


MANIFEST_APPROVALS = (
    "protocol_approved",
    "sampling_seed_approved",
    "manifest_creation_approved",
    "runtime_model_approved",
    "resource_limits_approved",
    "cost_accounting_approved",
)
LIVE_INFERENCE_APPROVAL = "live_inference_approved"
EXPECTED_MODEL = "qwen3.5:9b"
EXPECTED_MODEL_DIGEST = "d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911"
EXPECTED_PROTOCOL_VERSION = "1.1"
EXPECTED_SEED = 20261223
EXPECTED_SAMPLE_SIZE = 3
EXPECTED_MANIFEST_DESTINATION = "data/manifests/qwen_technical_pilot_seed_20261223.json"
EXPECTED_RETRY_POLICY_PREFIX = "No retries"
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def validate_pilot_approval_config(approval_config: object) -> dict:
    """Reject stale or mismatched configs before sampling or manifest writes."""
    if not isinstance(approval_config, dict):
        raise ValueError("Pilot approval config must be a JSON object.")
    approvals = approval_config.get("approval")
    if (
        approval_config.get("status") != "approved"
        or not isinstance(approvals, dict)
        or any(approvals.get(key) is not True for key in MANIFEST_APPROVALS)
        or type(approvals.get(LIVE_INFERENCE_APPROVAL)) is not bool
    ):
        raise PermissionError(
            "Manifest creation requires approval of the protocol, sample, runtime, "
            "resource limits, and cost accounting; the live-inference flag must "
            "also be explicitly set to true or false."
        )
    pilot = approval_config.get("pilot")
    if not isinstance(pilot, dict):
        raise PermissionError("Manifest creation requires the reconciliation pilot configuration.")
    if (
        pilot.get("protocol_version") != EXPECTED_PROTOCOL_VERSION
        or approval_config.get("provider") != "local_ollama"
        or approval_config.get("model_tag") != EXPECTED_MODEL
        or approval_config.get("model_digest") != EXPECTED_MODEL_DIGEST
        or not isinstance(pilot.get("retry_policy"), str)
        or not pilot["retry_policy"].startswith(EXPECTED_RETRY_POLICY_PREFIX)
    ):
        raise PermissionError(
            "Legacy or mismatched configuration cannot authorize this manifest protocol."
        )
    fixed_runtime = {
        "ollama_base_url": "http://localhost:11434",
        "ollama_server_version": "0.40.25",
        "ollama_client_version": "0.40.25",
        "num_ctx": 4096,
        "max_input_tokens_per_call": 3072,
        "max_request_bytes_per_call": 16384,
        "max_output_tokens_per_call": 512,
        "temperature": 0,
        "think": False,
        "timeout_seconds": 120,
        "keep_alive": "5m",
    }
    if any(approval_config.get(key) != expected for key, expected in fixed_runtime.items()):
        raise PermissionError("Runtime identity or resource limits differ from the approved local-Qwen protocol.")
    runtime = approval_config.get("runtime_observation")
    discrepancy = approval_config.get("client_server_version_discrepancy")
    hardware = approval_config.get("hardware_runtime")
    if (
        not isinstance(runtime, dict)
        or runtime.get("cli_path") != "/usr/local/bin/ollama"
        or runtime.get("cli_reported_version") != "0.40.25"
        or runtime.get("server_api_version") != "0.40.25"
        or not isinstance(discrepancy, dict)
        or discrepancy.get("recommended_cli_target") != "/Applications/Ollama.app/Contents/Resources/ollama"
        or not isinstance(hardware, dict)
        or hardware.get("platform_architecture") != "arm64"
        or hardware.get("memory_bytes") != 17179869184
        or hardware.get("cpu") != "Apple M3"
    ):
        raise PermissionError("Pinned Ollama CLI/server and Apple M3 runtime provenance is incomplete.")
    if type(hardware.get("memory_bytes")) is not int:
        raise PermissionError("Pinned physical-memory size must be an integer.")
    if type(approval_config.get("num_ctx")) is not int:
        raise PermissionError("num_ctx must be an integer.")
    if (
        type(approval_config.get("max_input_tokens_per_call")) is not int
        or type(approval_config.get("max_request_bytes_per_call")) is not int
        or type(approval_config.get("max_output_tokens_per_call")) is not int
        or type(approval_config.get("timeout_seconds")) is not int
        or type(approval_config.get("temperature")) is not int
    ):
        raise PermissionError("Runtime limits must use strict integer values.")
    if (
        type(pilot.get("eligible_records")) is not int
        or pilot.get("eligible_records") != 2417
        or pilot.get("stratum_population") != {"2": 1252, "3": 760, "4": 405}
    ):
        raise PermissionError("Verified MuSiQue dev population/strata are not pinned in the pilot config.")
    if (
        type(pilot.get("tasks")) is not int
        or pilot.get("tasks") != EXPECTED_SAMPLE_SIZE
        or type(pilot.get("sampling_seed")) is not int
        or pilot.get("sampling_seed") != EXPECTED_SEED
        or type(pilot.get("planned_generation_calls")) is not int
        or pilot.get("planned_generation_calls") != 33
        or pilot.get("manifest_destination") != EXPECTED_MANIFEST_DESTINATION
    ):
        raise PermissionError("Manifest seed, size, call plan, or destination differs from protocol 1.1.")
    if not isinstance(pilot.get("dataset_sha256"), str) or re.fullmatch(
        r"[0-9a-f]{64}", pilot["dataset_sha256"]
    ) is None:
        raise PermissionError("A pinned dataset SHA-256 is required before manifest creation.")
    if pilot.get("manifest_sha256") is not None:
        raise PermissionError("A manifest digest is already pinned; refusing to create a replacement.")
    for key in ("condition_c_budget", "condition_d_budget"):
        budget = pilot.get(key)
        if budget != {
            "input_token_limit": 12288,
            "output_token_limit": 2048,
            "generation_call_opportunities": 4,
        }:
            raise PermissionError(f"{key} differs from the frozen resource protocol.")
    cost = approval_config.get("cost_accounting")
    if (
        not isinstance(cost, dict)
        or type(cost.get("provider_token_charge_inr")) is not int
        or cost.get("provider_token_charge_inr") != 0
        or cost.get("do_not_use_openai_budget_json") is not True
    ):
        raise PermissionError("Local-Qwen cost accounting differs from the frozen protocol.")
    return pilot


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _allocate_proportionally(strata_sizes: dict[int, int], sample_size: int) -> dict[int, int]:
    """Hamilton largest-remainder allocation, with at least one per stratum."""
    strata = sorted(strata_sizes)
    if sample_size < len(strata):
        raise ValueError("Sample size must include at least one task from every hop stratum.")
    total = sum(strata_sizes.values())
    if sample_size > total:
        raise ValueError("Sample size cannot exceed the eligible dataset size.")

    quotas = {hop: sample_size * strata_sizes[hop] / total for hop in strata}
    allocation = {hop: int(quotas[hop]) for hop in strata}
    # Guarantee representation of every observed stratum, then rebalance.
    for hop in strata:
        if allocation[hop] == 0:
            allocation[hop] = 1

    while sum(allocation.values()) > sample_size:
        candidates = [hop for hop in strata if allocation[hop] > 1]
        if not candidates:
            raise ValueError("Cannot allocate requested sample across all strata.")
        # Remove from the most over-allocated stratum relative to its quota.
        hop = max(candidates, key=lambda item: (allocation[item] - quotas[item], -item))
        allocation[hop] -= 1

    remainders = sorted(
        strata,
        key=lambda hop: (quotas[hop] - int(quotas[hop]), -hop),
        reverse=True,
    )
    while sum(allocation.values()) < sample_size:
        candidates = [hop for hop in remainders if allocation[hop] < strata_sizes[hop]]
        if not candidates:
            raise ValueError("Unable to complete proportional allocation.")
        hop = candidates[0]
        allocation[hop] += 1
        remainders = remainders[1:] + remainders[:1]
    return allocation


def build_manifest(dataset_path: str | Path, sample_size: int, seed: int) -> dict:
    source = Path(dataset_path)
    if not source.is_file():
        raise FileNotFoundError(f"MuSiQue JSONL file does not exist: {source}")
    if isinstance(sample_size, bool) or not isinstance(sample_size, int) or sample_size < 1:
        raise ValueError("sample_size must be a positive integer.")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer.")

    # Reuse the adapter's full schema validation so the sampler cannot select
    # records that the execution pipeline will later reject.
    source_root = Path(__file__).resolve().parents[1]
    source_path = str(source_root / "src")
    if source_path not in sys.path:
        sys.path.insert(0, source_path)
    from benchmark.musique import parse_musique_record

    strata: dict[int, list[dict]] = defaultdict(list)
    seen_ids = set()
    valid_records = 0
    with source.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Malformed JSON at source line {line_number}.") from exc
            if not isinstance(record, dict):
                raise ValueError(f"Record at source line {line_number} is not an object.")
            task_id = record.get("id")
            decomposition = record.get("question_decomposition")
            answerable = record.get("answerable")
            if not isinstance(task_id, str) or not task_id.strip():
                raise ValueError(f"Missing or invalid task ID at source line {line_number}.")
            if task_id in seen_ids:
                raise ValueError("Duplicate task IDs found; refusing to create a manifest.")
            seen_ids.add(task_id)
            if answerable is not True:
                raise ValueError(
                    "This pilot sampler is defined for the answerable MuSiQue-Ans split."
                )
            if not isinstance(decomposition, list) or not decomposition:
                raise ValueError(
                    f"Missing or invalid decomposition at source line {line_number}."
                )
            try:
                parse_musique_record(record, line_number=line_number)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"Schema-invalid MuSiQue record at source line {line_number}: {exc}"
                ) from exc
            hop_count = len(decomposition)
            strata[hop_count].append(
                {"task_id": task_id, "source_line": line_number, "hop_count": hop_count}
            )
            valid_records += 1

    if not strata:
        raise ValueError("No eligible MuSiQue records were found.")

    allocation = _allocate_proportionally(
        {hop: len(records) for hop, records in strata.items()},
        sample_size,
    )
    rng = random.Random(seed)
    selected = []
    for hop in sorted(strata):
        selected.extend(rng.sample(strata[hop], allocation[hop]))
    # Randomize execution/manifest order reproducibly, independent of hop grouping.
    rng.shuffle(selected)

    return {
        "manifest_version": 1,
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "dataset_filename": source.name,
        "dataset_sha256": _sha256(source),
        "sampling_method": "proportional_stratified_random_sampling_by_decomposition_length",
        "seed": seed,
        "eligible_records": valid_records,
        "sample_size": sample_size,
        "stratum_population": {
            str(hop): len(records) for hop, records in sorted(strata.items())
        },
        "stratum_allocation": {
            str(hop): allocation[hop] for hop in sorted(allocation)
        },
        "tasks": selected,
    }


def write_manifest(
    manifest: dict,
    output_path: str | Path,
    *,
    approval_config: object,
) -> None:
    """Write a manifest after design approval, independently of live-run approval."""
    pilot = validate_pilot_approval_config(approval_config)
    required_manifest_keys = {
        "manifest_version", "dataset", "split", "dataset_filename",
        "dataset_sha256", "sampling_method", "seed", "eligible_records",
        "sample_size", "stratum_population", "stratum_allocation", "tasks",
    }
    if set(manifest) != required_manifest_keys:
        raise ValueError("Manifest must contain exactly the approved ID-only metadata fields.")
    if (
        type(manifest.get("manifest_version")) is not int
        or manifest.get("manifest_version") != 1
        or manifest.get("dataset") != "MuSiQue-Ans"
        or manifest.get("split") != "dev"
        or manifest.get("dataset_filename") != "musique_ans_v1.0_dev.jsonl"
        or manifest.get("sampling_method") != "proportional_stratified_random_sampling_by_decomposition_length"
        or manifest.get("seed") != pilot["sampling_seed"]
        or manifest.get("sample_size") != pilot["tasks"]
        or manifest.get("dataset_sha256") != pilot["dataset_sha256"]
    ):
        raise ValueError("Manifest content does not match the approved dataset, seed, and sample design.")
    eligible = manifest.get("eligible_records")
    population = manifest.get("stratum_population")
    allocation = manifest.get("stratum_allocation")
    strata = {"2", "3", "4"}
    if type(eligible) is not int or eligible != pilot["eligible_records"]:
        raise ValueError("Manifest eligible_records differs from the verified dev population.")
    if (
        not isinstance(population, dict)
        or set(population) != strata
        or any(type(value) is not int or value < 1 for value in population.values())
        or population != pilot["stratum_population"]
        or sum(population.values()) != eligible
        or not isinstance(allocation, dict)
        or allocation != {"2": 1, "3": 1, "4": 1}
    ):
        raise ValueError("Manifest stratum population/allocation is inconsistent with the three-task design.")
    tasks = manifest.get("tasks")
    if not isinstance(tasks, list) or len(tasks) != pilot["tasks"]:
        raise ValueError("Manifest must contain exactly three task entries.")
    if any(
        not isinstance(item, dict)
        or set(item) != {"task_id", "source_line", "hop_count"}
        or not isinstance(item.get("task_id"), str)
        or not item["task_id"].strip()
        or type(item.get("source_line")) is not int
        or item["source_line"] < 1
        or type(item.get("hop_count")) is not int
        or item["hop_count"] not in {2, 3, 4}
    for item in tasks
    ) or sorted(item["hop_count"] for item in tasks) != [2, 3, 4]:
        raise ValueError("Manifest must contain only ID/line/hop metadata and one task per hop stratum.")
    if (
        len({item["task_id"] for item in tasks}) != 3
        or len({item["source_line"] for item in tasks}) != 3
    ):
        raise ValueError("Manifest task IDs and source lines must be unique.")
    destination = Path(output_path)
    expected_destination = (PROJECT_ROOT / pilot["manifest_destination"]).resolve()
    if destination.resolve() != expected_destination:
        raise PermissionError("Manifest output path differs from the approved protocol destination.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.name}.",
            suffix=".tmp",
            dir=destination.parent,
        )
        temporary_path = Path(temporary_name)
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        # Hard-link publication is atomic and fails if destination already
        # exists; unlike replace(), it cannot overwrite an earlier manifest.
        os.link(temporary_path, destination)
        directory_fd = os.open(destination.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a reproducible, proportional hop-stratified MuSiQue manifest."
    )
    parser.add_argument("jsonl_path", type=Path)
    parser.add_argument("--n", type=int, required=True, help="Number of tasks to sample.")
    parser.add_argument("--seed", type=int, required=True, help="Explicit reproducibility seed.")
    parser.add_argument("--output", type=Path, required=True, help="Local manifest JSON path.")
    parser.add_argument(
        "--approval-config",
        type=Path,
        required=True,
        help="Pilot configuration with manifest-stage approvals; live-inference approval is separate.",
    )
    args = parser.parse_args()
    if args.n < 1:
        parser.error("--n must be positive.")
    try:
        approval_config = json.loads(args.approval_config.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        parser.error(f"Could not read approval config: {exc}")
    try:
        pilot = validate_pilot_approval_config(approval_config)
        if args.n != pilot["tasks"] or args.seed != pilot["sampling_seed"]:
            raise PermissionError("Requested sample size/seed differ from the explicitly approved config.")
        expected_output = (PROJECT_ROOT / pilot["manifest_destination"]).resolve()
        if args.output.resolve() != expected_output:
            raise PermissionError("Manifest output path differs from the approved local destination.")
        if args.jsonl_path.name != "musique_ans_v1.0_dev.jsonl":
            raise PermissionError("Only the frozen MuSiQue-Ans dev dataset may be sampled.")
    except (ValueError, PermissionError) as exc:
        parser.error(str(exc))
    manifest = build_manifest(args.jsonl_path, args.n, args.seed)
    if manifest["dataset_sha256"] != pilot["dataset_sha256"]:
        parser.error("Dataset SHA-256 differs from the approved config.")
    write_manifest(manifest, args.output, approval_config=approval_config)
    print("MuSiQue stratified manifest created.")
    print(f"Eligible records: {manifest['eligible_records']}")
    print(f"Sample size: {manifest['sample_size']}")
    print(f"Seed: {manifest['seed']}")
    print(f"Dataset SHA-256: {manifest['dataset_sha256']}")
    print("Hop-stratum allocation:")
    for hop, count in manifest["stratum_allocation"].items():
        print(f"  {hop} hops: {count}")
    print(f"Manifest SHA-256: {_sha256(args.output)}")
    print(f"Manifest written locally to: {args.output}")
    print("Manifest contains task IDs and hop counts only; no question or gold content.")


if __name__ == "__main__":
    main()
