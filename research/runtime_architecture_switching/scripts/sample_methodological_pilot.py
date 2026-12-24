"""Approval-gated ID-only sampler for the repeated C/D methodological pilot.

This module is intentionally independent of sample_musique_stratified.py, whose
approval and manifest contract is permanently bound to the three-task technical
pilot. This module creates metadata only; it never invokes model inference.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_DATASET = "musique_ans_v1.0_dev.jsonl"
EXPECTED_POPULATION = {"2": 1252, "3": 760, "4": 405}
EXPECTED_ELIGIBLE = 2417
EXPECTED_SAMPLE_SIZE = 24
EXPECTED_ALLOCATION = {"2": 12, "3": 8, "4": 4}
EXPECTED_REPETITIONS_PER_ARM = 3
EXPECTED_ARMS = ["C", "D"]
EXPECTED_RETRY_POLICY = "no_retries"
MANIFEST_VERSION = 1
APPROVAL_FLAGS = (
    "protocol_approved",
    "sample_size_approved",
    "proportional_allocation_approved",
    "repetitions_approved",
    "sampling_seed_approved",
    "execution_order_seed_approved",
    "dataset_checksum_approved",
    "resource_limits_approved",
    "retry_policy_approved",
    "manifest_creation_approved",
)


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_approval_config(config: object) -> dict[str, Any]:
    """Validate this stage's manifest-only approvals; live inference must be false."""
    if not isinstance(config, dict) or config.get("status") != "approved":
        raise PermissionError("Methodological-pilot manifest creation requires an approved config.")
    approvals = config.get("approval")
    if not isinstance(approvals, dict) or any(approvals.get(flag) is not True for flag in APPROVAL_FLAGS):
        raise PermissionError("All methodological-pilot manifest-stage approvals must be literal true.")
    if approvals.get("live_inference_approved") is not False:
        raise PermissionError("Manifest-stage config must explicitly keep live_inference_approved false.")
    pilot = config.get("methodological_pilot")
    if not isinstance(pilot, dict):
        raise PermissionError("Missing methodological_pilot approval block.")
    if (
        pilot.get("protocol_version") != "1.0"
        or type(pilot.get("sample_size")) is not int
        or pilot["sample_size"] != EXPECTED_SAMPLE_SIZE
        or type(pilot.get("repetitions_per_arm")) is not int
        or pilot["repetitions_per_arm"] != EXPECTED_REPETITIONS_PER_ARM
        or pilot.get("arms") != EXPECTED_ARMS
        or pilot.get("retry_policy") != EXPECTED_RETRY_POLICY
        or pilot.get("sampling_method") != "proportional_stratified_random_sampling_by_decomposition_length"
        or pilot.get("stratum_population") != EXPECTED_POPULATION
        or pilot.get("stratum_allocation") != EXPECTED_ALLOCATION
        or pilot.get("eligible_records") != EXPECTED_ELIGIBLE
    ):
        raise PermissionError("Approved design does not match the locked 24-task, 3-repetition C/D pilot.")
    for key in ("sampling_seed", "execution_order_seed"):
        if type(pilot.get(key)) is not int or pilot[key] < 0:
            raise PermissionError(f"{key} must be explicitly approved as a non-negative integer.")
    if pilot["sampling_seed"] == pilot["execution_order_seed"]:
        raise PermissionError("Sampling and execution-order seeds must be distinct.")
    checksum = pilot.get("dataset_sha256")
    if not isinstance(checksum, str) or re.fullmatch(r"[0-9a-f]{64}", checksum) is None:
        raise PermissionError("An explicitly approved dataset SHA-256 is required.")
    if pilot.get("manifest_destination") != "data/manifests/musique_methodological_pilot_24x3.json":
        raise PermissionError("Manifest destination differs from the dedicated methodological-pilot path.")
    resources = pilot.get("resource_policy")
    if not isinstance(resources, dict) or not resources.get("approved") is True:
        raise PermissionError("A separately approved C/D resource policy is required.")
    if type(resources.get("generation_calls_per_execution")) is not int or resources["generation_calls_per_execution"] != 4:
        raise PermissionError("Expected four generation-call opportunities per C/D execution.")
    if type(resources.get("per_arm_input_token_ceiling")) is not int or resources["per_arm_input_token_ceiling"] <= 0:
        raise PermissionError("A positive aggregate input-token ceiling per arm is required.")
    if type(resources.get("per_arm_output_token_ceiling")) is not int or resources["per_arm_output_token_ceiling"] <= 0:
        raise PermissionError("A positive aggregate output-token ceiling per arm is required.")
    if type(resources.get("per_call_input_token_ceiling")) is not int or resources["per_call_input_token_ceiling"] <= 0:
        raise PermissionError("A positive per-call input-token ceiling is required.")
    if type(resources.get("per_call_output_token_ceiling")) is not int or resources["per_call_output_token_ceiling"] <= 0:
        raise PermissionError("A positive per-call output-token ceiling is required.")
    if type(resources.get("timeout_seconds")) is not int or resources["timeout_seconds"] <= 0:
        raise PermissionError("A positive request timeout is required.")
    return pilot


def proportional_allocation(population: dict[int, int], sample_size: int) -> dict[int, int]:
    """Hamilton largest-remainder allocation, guaranteeing one per observed stratum."""
    if not population or any(type(n) is not int or n <= 0 for n in population.values()):
        raise ValueError("Every observed hop stratum must have a positive integer population.")
    strata = sorted(population)
    if type(sample_size) is not int or sample_size < len(strata) or sample_size > sum(population.values()):
        raise ValueError("Sample size must cover every stratum and not exceed the population.")
    total = sum(population.values())
    quotas = {hop: sample_size * population[hop] / total for hop in strata}
    allocation = {hop: int(quotas[hop]) for hop in strata}
    for hop in strata:
        if allocation[hop] == 0:
            allocation[hop] = 1
    while sum(allocation.values()) > sample_size:
        candidates = [hop for hop in strata if allocation[hop] > 1]
        if not candidates:
            raise ValueError("Cannot allocate sample across all strata.")
        hop = max(candidates, key=lambda item: (allocation[item] - quotas[item], -item))
        allocation[hop] -= 1
    order = sorted(strata, key=lambda h: (quotas[h] - int(quotas[h]), -h), reverse=True)
    while sum(allocation.values()) < sample_size:
        for hop in order:
            if allocation[hop] < population[hop]:
                allocation[hop] += 1
                break
        else:
            raise ValueError("Unable to complete proportional allocation.")
    return {str(h): allocation[h] for h in strata}


def build_manifest(dataset_path: str | Path, *, sampling_seed: int, execution_order_seed: int) -> dict[str, Any]:
    """Read/validate the dev JSONL and build an ID-only manifest in memory."""
    source = Path(dataset_path)
    if not source.is_file():
        raise FileNotFoundError(f"MuSiQue dev JSONL file does not exist: {source}")
    if source.name != EXPECTED_DATASET:
        raise ValueError(f"Only {EXPECTED_DATASET} may be sampled.")
    if type(sampling_seed) is not int or sampling_seed < 0:
        raise ValueError("sampling_seed must be a non-negative integer.")
    if type(execution_order_seed) is not int or execution_order_seed < 0 or execution_order_seed == sampling_seed:
        raise ValueError("execution_order_seed must be non-negative and distinct from sampling_seed.")
    source_root = Path(__file__).resolve().parents[1]
    src = str(source_root / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from benchmark.musique import parse_musique_record

    strata: dict[int, list[dict[str, Any]]] = defaultdict(list)
    seen: set[str] = set()
    with source.open("r", encoding="utf-8") as handle:
        for line_no, raw in enumerate(handle, start=1):
            if not raw.strip():
                continue
            try:
                record = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Malformed JSON at source line {line_no}.") from exc
            if not isinstance(record, dict):
                raise ValueError(f"Record at source line {line_no} is not an object.")
            task_id = record.get("id")
            decomposition = record.get("question_decomposition")
            if not isinstance(task_id, str) or not task_id.strip() or task_id in seen:
                raise ValueError(f"Missing, invalid, or duplicate task ID at source line {line_no}.")
            seen.add(task_id)
            if record.get("answerable") is not True:
                raise ValueError("This sampler requires the answerable MuSiQue-Ans dev split.")
            if not isinstance(decomposition, list) or not decomposition:
                raise ValueError(f"Invalid question decomposition at source line {line_no}.")
            try:
                parse_musique_record(record, line_number=line_no)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Schema-invalid MuSiQue record at source line {line_no}: {exc}") from exc
            hops = len(decomposition)
            strata[hops].append({"task_id": task_id, "source_line": line_no, "hop_count": hops})
    population = {str(h): len(rows) for h, rows in sorted(strata.items())}
    if population != EXPECTED_POPULATION or sum(population.values()) != EXPECTED_ELIGIBLE:
        raise ValueError(f"Dev population/strata differ from the approved frame: {population}")
    allocation = proportional_allocation({int(h): n for h, n in population.items()}, EXPECTED_SAMPLE_SIZE)
    if allocation != EXPECTED_ALLOCATION:
        raise ValueError(f"Proportional allocation differs from approved 12/8/4: {allocation}")
    sample_rng = random.Random(sampling_seed)
    selected = []
    for hop in sorted(strata):
        selected.extend(sample_rng.sample(strata[hop], allocation[str(hop)]))
    order_rng = random.Random(execution_order_seed)
    order_rng.shuffle(selected)
    for task in selected:
        condition_order = ["C", "D"]
        order_rng.shuffle(condition_order)
        task["condition_order"] = condition_order
    return {
        "manifest_version": MANIFEST_VERSION,
        "protocol": "methodological_pilot",
        "protocol_version": "1.0",
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "dataset_filename": source.name,
        "dataset_sha256": sha256_file(source),
        "sampling_method": "proportional_stratified_random_sampling_by_decomposition_length",
        "sampling_seed": sampling_seed,
        "execution_order_seed": execution_order_seed,
        "eligible_records": EXPECTED_ELIGIBLE,
        "sample_size": EXPECTED_SAMPLE_SIZE,
        "stratum_population": EXPECTED_POPULATION,
        "stratum_allocation": EXPECTED_ALLOCATION,
        "arms": EXPECTED_ARMS,
        "repetitions_per_arm": EXPECTED_REPETITIONS_PER_ARM,
        "retry_policy": EXPECTED_RETRY_POLICY,
        "tasks": selected,
    }


def write_manifest(manifest: dict[str, Any], output_path: str | Path, *, approval_config: object) -> None:
    """Atomically publish a manifest only after all design and checksum approvals."""
    pilot = validate_approval_config(approval_config)
    required = {
        "manifest_version", "protocol", "protocol_version", "dataset", "split",
        "dataset_filename", "dataset_sha256", "sampling_method", "sampling_seed",
        "execution_order_seed", "eligible_records", "sample_size", "stratum_population",
        "stratum_allocation", "arms", "repetitions_per_arm", "retry_policy", "tasks",
    }
    if not isinstance(manifest, dict) or set(manifest) != required:
        raise ValueError("Manifest contains missing or unapproved fields.")
    if (
        manifest["manifest_version"] != MANIFEST_VERSION
        or manifest["protocol"] != "methodological_pilot"
        or manifest["protocol_version"] != pilot["protocol_version"]
        or manifest["dataset"] != "MuSiQue-Ans"
        or manifest["split"] != "dev"
        or manifest["dataset_filename"] != EXPECTED_DATASET
        or manifest["sampling_method"] != "proportional_stratified_random_sampling_by_decomposition_length"
        or manifest["sampling_seed"] != pilot["sampling_seed"]
        or manifest["execution_order_seed"] != pilot["execution_order_seed"]
        or manifest["dataset_sha256"] != pilot["dataset_sha256"]
        or manifest["eligible_records"] != EXPECTED_ELIGIBLE
        or manifest["sample_size"] != EXPECTED_SAMPLE_SIZE
        or manifest["stratum_population"] != EXPECTED_POPULATION
        or manifest["stratum_allocation"] != EXPECTED_ALLOCATION
        or manifest["arms"] != EXPECTED_ARMS
        or manifest["repetitions_per_arm"] != EXPECTED_REPETITIONS_PER_ARM
        or manifest["retry_policy"] != EXPECTED_RETRY_POLICY
    ):
        raise ValueError("Manifest content differs from the approved methodological-pilot design.")
    tasks = manifest["tasks"]
    if not isinstance(tasks, list) or len(tasks) != EXPECTED_SAMPLE_SIZE:
        raise ValueError("Manifest must contain exactly 24 tasks.")
    if any(not isinstance(t, dict) or set(t) != {"task_id", "source_line", "hop_count", "condition_order"}
           or not isinstance(t["task_id"], str) or not t["task_id"].strip()
           or type(t["source_line"]) is not int or t["source_line"] < 1
           or type(t["hop_count"]) is not int or t["hop_count"] not in {2, 3, 4}
           or t["condition_order"] not in (["C", "D"], ["D", "C"])
           for t in tasks):
        raise ValueError("Task entries must contain only ID/line/hop metadata and a valid randomized C/D order.")
    if len({t["task_id"] for t in tasks}) != 24 or len({t["source_line"] for t in tasks}) != 24:
        raise ValueError("Task IDs and source lines must be unique.")
    if {str(h): sum(t["hop_count"] == h for t in tasks) for h in (2, 3, 4)} != EXPECTED_ALLOCATION:
        raise ValueError("Task entries do not match the approved 12/8/4 allocation.")
    destination = Path(output_path)
    expected = (PROJECT_ROOT / pilot["manifest_destination"]).resolve()
    if destination.resolve() != expected:
        raise PermissionError("Manifest output path differs from the dedicated approved destination.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        fd, name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent)
        temp_path = Path(name)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temp_path, destination)
        dir_fd = os.open(destination.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the separately approved 24-task C/D methodological-pilot manifest.")
    parser.add_argument("jsonl_path", type=Path)
    parser.add_argument("--approval-config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        config = json.loads(args.approval_config.read_text(encoding="utf-8"))
        pilot = validate_approval_config(config)
        expected_output = (PROJECT_ROOT / pilot["manifest_destination"]).resolve()
        if args.output.resolve() != expected_output:
            raise PermissionError("Output path differs from approved destination.")
        manifest = build_manifest(
            args.jsonl_path,
            sampling_seed=pilot["sampling_seed"],
            execution_order_seed=pilot["execution_order_seed"],
        )
        if manifest["dataset_sha256"] != pilot["dataset_sha256"]:
            raise PermissionError("Dataset SHA-256 differs from the explicitly approved checksum.")
        write_manifest(manifest, args.output, approval_config=config)
    except (OSError, ValueError, PermissionError) as exc:
        parser.error(str(exc))
    print("Methodological-pilot ID-only manifest created.")
    print(f"Tasks: {manifest['sample_size']} | repetitions/arm: {manifest['repetitions_per_arm']}")
    print(f"Allocation: {manifest['stratum_allocation']}")
    print(f"Dataset SHA-256: {manifest['dataset_sha256']}")
    print(f"Manifest SHA-256: {sha256_file(args.output)}")


if __name__ == "__main__":
    main()
