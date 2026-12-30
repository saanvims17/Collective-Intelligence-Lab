"""Versioned, approval-gated, privacy-preserving MuSiQue stratified sampler.

Validation-only mode checks configuration and dataset identity but never parses
records for selection, samples task IDs, or writes a manifest. Actual sampling
requires fresh, version-bound Protocol 1.3 approval.
"""

import argparse
import hashlib
import json
import os
import random
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLING_PROTOCOL_VERSION = "1.3"
REQUIRED_APPROVALS = (
    "protocol_approved",
    "sample_size_approved",
    "sampling_seed_approved",
    "manifest_creation_approved",
    "runtime_model_approved",
    "resource_limits_approved",
    "cost_accounting_approved",
)
APPROVAL_KEYS = (*REQUIRED_APPROVALS, "live_inference_approved")
SAMPLING_METHOD = "proportional_stratified_random_sampling_by_decomposition_length"
MANIFEST_VERSION = 2


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_destination(value: str) -> Path:
    destination = Path(value)
    if not destination.is_absolute():
        destination = PROJECT_ROOT / destination
    return destination.resolve()


def validate_sampling_config(config: object) -> dict[str, Any]:
    """Validate the versioned sampling section without authorizing sampling."""
    if not isinstance(config, dict):
        raise ValueError("Sampling configuration must be a JSON object.")
    sampling = config.get("sampling")
    if not isinstance(sampling, dict):
        raise ValueError("Versioned 'sampling' configuration is required.")
    if sampling.get("protocol_version") != SAMPLING_PROTOCOL_VERSION:
        raise ValueError("Sampler requires an explicit Protocol 1.3 sampling configuration.")
    if (
        sampling.get("dataset") != "MuSiQue-Ans"
        or sampling.get("split") != "dev"
        or sampling.get("dataset_filename") != "musique_ans_v1.0_dev.jsonl"
        or sampling.get("sampling_method") != SAMPLING_METHOD
    ):
        raise ValueError("Sampling dataset, split, filename, or method is not supported.")
    if type(sampling.get("eligible_records")) is not int or sampling["eligible_records"] < 1:
        raise ValueError("Sampling eligible_records must be a positive integer.")
    populations = sampling.get("stratum_population")
    if (
        not isinstance(populations, dict)
        or set(populations) != {"2", "3", "4"}
        or any(type(value) is not int or value < 1 for value in populations.values())
        or sum(populations.values()) != sampling["eligible_records"]
    ):
        raise ValueError("Sampling hop-stratum population is invalid.")
    dataset_digest = sampling.get("dataset_sha256")
    if (
        not isinstance(dataset_digest, str)
        or len(dataset_digest) != 64
        or any(character not in "0123456789abcdef" for character in dataset_digest)
    ):
        raise ValueError("A lowercase dataset SHA-256 is required.")
    approvals = config.get("approval")
    if not isinstance(approvals, dict) or any(
        type(approvals.get(key)) is not bool for key in APPROVAL_KEYS
    ):
        raise ValueError("All seven approval flags must be explicitly true or false.")
    if config.get("status") not in {"proposed", "approved"}:
        raise ValueError("Configuration status must be 'proposed' or 'approved'.")
    approval_version = config.get("approval_protocol_version")
    if approval_version not in {None, SAMPLING_PROTOCOL_VERSION}:
        raise PermissionError("Approval version does not match the sampling protocol.")
    return sampling


def require_manifest_approval(config: object) -> dict[str, Any]:
    """Require fresh, explicit Protocol 1.3 approval before task selection."""
    sampling = validate_sampling_config(config)
    approvals = config["approval"]
    if (
        config.get("status") != "approved"
        or config.get("approval_protocol_version") != SAMPLING_PROTOCOL_VERSION
        or any(approvals.get(key) is not True for key in REQUIRED_APPROVALS)
    ):
        raise PermissionError(
            "Manifest creation is blocked: Protocol 1.3, sample size, sampling seed, manifest, "
            "runtime, resource, and cost approvals must all be explicitly approved."
        )
    if type(sampling.get("sample_size")) is not int or sampling["sample_size"] < 3:
        raise PermissionError("An explicitly approved sample_size of at least 3 is required.")
    if type(sampling.get("seed")) is not int:
        raise PermissionError("An explicitly approved integer sampling seed is required.")
    destination = sampling.get("manifest_destination")
    if not isinstance(destination, str) or not destination.strip():
        raise PermissionError("An explicitly approved manifest destination is required.")
    if sampling.get("manifest_sha256") is not None:
        raise PermissionError("A manifest digest is already pinned; refusing to create a replacement.")
    return sampling


def _allocate_proportionally(strata_sizes: dict[int, int], sample_size: int) -> dict[int, int]:
    """Hamilton largest-remainder allocation, guaranteeing one per observed stratum."""
    strata = sorted(strata_sizes)
    if not strata or sample_size < len(strata):
        raise ValueError("Sample size must include at least one task from every hop stratum.")
    total = sum(strata_sizes.values())
    if sample_size > total:
        raise ValueError("Sample size cannot exceed the eligible dataset size.")

    quotas = {hop: sample_size * strata_sizes[hop] / total for hop in strata}
    allocation = {hop: int(quotas[hop]) for hop in strata}
    for hop in strata:
        if allocation[hop] == 0:
            allocation[hop] = 1

    while sum(allocation.values()) > sample_size:
        candidates = [hop for hop in strata if allocation[hop] > 1]
        if not candidates:
            raise ValueError("Cannot allocate requested sample across all strata.")
        hop = max(candidates, key=lambda item: (allocation[item] - quotas[item], -item))
        allocation[hop] -= 1

    ranked = sorted(
        strata,
        key=lambda hop: (quotas[hop] - int(quotas[hop]), -hop),
        reverse=True,
    )
    while sum(allocation.values()) < sample_size:
        candidates = [hop for hop in ranked if allocation[hop] < strata_sizes[hop]]
        if not candidates:
            raise ValueError("Unable to complete proportional allocation.")
        hop = candidates[0]
        allocation[hop] += 1
        ranked = ranked[1:] + ranked[:1]
    return allocation


def _read_strata(dataset_path: str | Path) -> tuple[dict[int, list[dict[str, Any]]], int]:
    source = Path(dataset_path)
    if not source.is_file():
        raise FileNotFoundError(f"MuSiQue JSONL file does not exist: {source}")

    source_root = PROJECT_ROOT / "src"
    source_path = str(source_root)
    if source_path not in sys.path:
        sys.path.insert(0, source_path)
    from benchmark.musique import parse_musique_record

    strata: dict[int, list[dict[str, Any]]] = defaultdict(list)
    seen_ids: set[str] = set()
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
            if not isinstance(task_id, str) or not task_id.strip():
                raise ValueError(f"Missing or invalid task ID at source line {line_number}.")
            if task_id in seen_ids:
                raise ValueError("Duplicate task IDs found; refusing to create a manifest.")
            seen_ids.add(task_id)
            if record.get("answerable") is not True:
                raise ValueError("This sampler is defined for the answerable MuSiQue-Ans split.")
            if not isinstance(decomposition, list) or not decomposition:
                raise ValueError(f"Missing or invalid decomposition at source line {line_number}.")
            try:
                parse_musique_record(record, line_number=line_number)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"Schema-invalid MuSiQue record at source line {line_number}: {exc}"
                ) from exc
            hop_count = len(decomposition)
            if hop_count not in {2, 3, 4}:
                raise ValueError(f"Unsupported decomposition length at source line {line_number}.")
            strata[hop_count].append(
                {"task_id": task_id, "source_line": line_number, "hop_count": hop_count}
            )
            valid_records += 1

    if not strata:
        raise ValueError("No eligible MuSiQue records were found.")
    return strata, valid_records


def build_manifest(dataset_path: str | Path, *, config: object) -> dict[str, Any]:
    """Select tasks only after explicit approval has been validated."""
    sampling = require_manifest_approval(config)
    source = Path(dataset_path)
    if source.name != sampling["dataset_filename"]:
        raise PermissionError("Dataset filename differs from the approved sampling configuration.")
    if sha256_file(source) != sampling["dataset_sha256"]:
        raise PermissionError("Dataset SHA-256 differs from the approved sampling configuration.")

    strata, valid_records = _read_strata(source)
    observed_population = {str(hop): len(items) for hop, items in sorted(strata.items())}
    if (
        valid_records != sampling["eligible_records"]
        or observed_population != sampling["stratum_population"]
    ):
        raise ValueError("Dataset record count or hop-stratum population differs from approved metadata.")

    sample_size = sampling["sample_size"]
    seed = sampling["seed"]
    allocation = _allocate_proportionally(
        {hop: len(items) for hop, items in strata.items()},
        sample_size,
    )
    rng = random.Random(seed)
    selected: list[dict[str, Any]] = []
    for hop in sorted(strata):
        selected.extend(rng.sample(strata[hop], allocation[hop]))
    rng.shuffle(selected)

    return {
        "manifest_version": MANIFEST_VERSION,
        "protocol_version": SAMPLING_PROTOCOL_VERSION,
        "dataset": "MuSiQue-Ans",
        "split": "dev",
        "dataset_filename": source.name,
        "dataset_sha256": sha256_file(source),
        "sampling_method": SAMPLING_METHOD,
        "seed": seed,
        "eligible_records": valid_records,
        "sample_size": sample_size,
        "stratum_population": observed_population,
        "stratum_allocation": {str(hop): allocation[hop] for hop in sorted(allocation)},
        "tasks": selected,
    }


def write_manifest(
    manifest: dict[str, Any],
    output_path: str | Path,
    *,
    config: object,
) -> None:
    """Atomically publish an approved ID-only manifest without overwriting."""
    sampling = require_manifest_approval(config)
    required_keys = {
        "manifest_version", "protocol_version", "dataset", "split",
        "dataset_filename", "dataset_sha256", "sampling_method", "seed",
        "eligible_records", "sample_size", "stratum_population",
        "stratum_allocation", "tasks",
    }
    if not isinstance(manifest, dict) or set(manifest) != required_keys:
        raise ValueError("Manifest must contain exactly the approved ID-only metadata fields.")
    if (
        type(manifest.get("manifest_version")) is not int
        or manifest["manifest_version"] != MANIFEST_VERSION
        or manifest.get("protocol_version") != SAMPLING_PROTOCOL_VERSION
        or manifest.get("dataset") != "MuSiQue-Ans"
        or manifest.get("split") != "dev"
        or manifest.get("dataset_filename") != sampling["dataset_filename"]
        or manifest.get("sampling_method") != SAMPLING_METHOD
        or manifest.get("seed") != sampling["seed"]
        or manifest.get("sample_size") != sampling["sample_size"]
        or manifest.get("dataset_sha256") != sampling["dataset_sha256"]
        or manifest.get("eligible_records") != sampling["eligible_records"]
        or manifest.get("stratum_population") != sampling["stratum_population"]
    ):
        raise ValueError("Manifest content does not match the approved sampling configuration.")

    allocation = manifest.get("stratum_allocation")
    if (
        not isinstance(allocation, dict)
        or set(allocation) != {"2", "3", "4"}
        or any(type(value) is not int or value < 1 for value in allocation.values())
        or sum(allocation.values()) != sampling["sample_size"]
    ):
        raise ValueError("Manifest stratum allocation is invalid.")
    tasks = manifest.get("tasks")
    if not isinstance(tasks, list) or len(tasks) != sampling["sample_size"]:
        raise ValueError("Manifest task count differs from the approved sample size.")
    if any(
        not isinstance(item, dict)
        or set(item) != {"task_id", "source_line", "hop_count"}
        or not isinstance(item.get("task_id"), str)
        or not item["task_id"].strip()
        or type(item.get("source_line")) is not int
        or item["source_line"] < 1
        or type(item.get("hop_count")) is not int
        or str(item["hop_count"]) not in allocation
    for item in tasks
    ):
        raise ValueError("Manifest contains invalid or non-ID-only task metadata.")
    if (
        len({item["task_id"] for item in tasks}) != len(tasks)
        or len({item["source_line"] for item in tasks}) != len(tasks)
        or {str(hop): sum(item["hop_count"] == hop for item in tasks) for hop in (2, 3, 4)}
        != allocation
    ):
        raise ValueError("Manifest task IDs, source lines, or stratum counts are inconsistent.")

    destination = Path(output_path).resolve()
    expected_destination = _resolve_destination(sampling["manifest_destination"])
    if destination != expected_destination:
        raise PermissionError("Manifest output path differs from the approved destination.")
    if destination.exists():
        raise FileExistsError(f"Manifest already exists; refusing to overwrite: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
        )
        temporary_path = Path(temporary_name)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        # Atomic hard-link publication fails if another process created the destination.
        os.link(temporary_path, destination)
        directory_fd = os.open(destination.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Create an approved, reproducible MuSiQue hop-stratified manifest."
    )
    parser.add_argument("jsonl_path", type=Path)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--n", type=int, help="Must match the explicitly approved sample size.")
    parser.add_argument("--seed", type=int, help="Must match the explicitly approved sampling seed.")
    parser.add_argument("--output", type=Path, help="Must match the explicitly approved destination.")
    args = parser.parse_args(argv)

    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        sampling = validate_sampling_config(config)
        source = args.jsonl_path
        if not source.is_file():
            raise FileNotFoundError(f"MuSiQue JSONL file does not exist: {source}")
        if source.name != sampling["dataset_filename"]:
            raise PermissionError("Dataset filename differs from the versioned sampling configuration.")
        if sha256_file(source) != sampling["dataset_sha256"]:
            raise PermissionError("Dataset SHA-256 differs from the versioned sampling configuration.")

        if args.validate_only:
            if any(value is not None for value in (args.n, args.seed, args.output)):
                raise ValueError("--validate-only cannot be combined with --n, --seed, or --output.")
            print("Sampling configuration validation: PASSED")
            print(f"Sampling protocol: {SAMPLING_PROTOCOL_VERSION}")
            print(f"Dataset identity: verified ({sampling['eligible_records']} expected records)")
            print("Task selection: NOT RUN")
            print("Manifest creation: NOT RUN")
            try:
                require_manifest_approval(config)
            except PermissionError as exc:
                print(f"Manifest gate: BLOCKED AS EXPECTED ({exc})")
            else:
                print("Manifest gate: APPROVED; validation-only mode still did not select tasks or write a manifest.")
            return 0

        approved = require_manifest_approval(config)
        if args.n != approved["sample_size"] or args.seed != approved["seed"]:
            raise PermissionError("--n and --seed must exactly match the explicitly approved sample size and seed.")
        if args.output is None:
            raise ValueError("--output is required when creating a manifest.")
        if _resolve_destination(approved["manifest_destination"]) != args.output.resolve():
            raise PermissionError("--output differs from the explicitly approved manifest destination.")

        manifest = build_manifest(source, config=config)
        write_manifest(manifest, args.output, config=config)
        print("MuSiQue stratified manifest created.")
        print(f"Eligible records: {manifest['eligible_records']}")
        print(f"Sample size: {manifest['sample_size']}")
        print(f"Seed: {manifest['seed']}")
        print(f"Dataset SHA-256: {manifest['dataset_sha256']}")
        print("Hop-stratum allocation:")
        for hop, count in manifest["stratum_allocation"].items():
            print(f"  {hop} hops: {count}")
        print(f"Manifest SHA-256: {sha256_file(args.output)}")
        print(f"Manifest written to: {args.output}")
        print("Manifest contains task IDs and hop counts only; no question or gold content.")
        return 0
    except (OSError, ValueError, PermissionError, FileExistsError) as exc:
        parser.error(str(exc))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
