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
import tempfile
import sys
from collections import defaultdict
from pathlib import Path


REQUIRED_APPROVALS = (
    "protocol_approved",
    "sampling_seed_approved",
    "manifest_creation_approved",
    "runtime_model_approved",
    "resource_limits_approved",
    "cost_accounting_approved",
    "live_inference_approved",
)


def validate_pilot_approval_config(approval_config: object) -> None:
    """Reject manifest creation unless every explicit pilot approval is granted."""
    if not isinstance(approval_config, dict):
        raise ValueError("Pilot approval config must be a JSON object.")
    approvals = approval_config.get("approval")
    if (
        approval_config.get("status") != "approved"
        or not isinstance(approvals, dict)
        or any(approvals.get(key) is not True for key in REQUIRED_APPROVALS)
    ):
        raise PermissionError(
            "Manifest creation is blocked until the pilot config is approved in full."
        )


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
    """Write a manifest only after validating the complete pilot approval block."""
    validate_pilot_approval_config(approval_config)
    destination = Path(output_path)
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
            handle.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\\n")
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
        help="Approved pilot configuration JSON; all approval flags must be true.",
    )
    args = parser.parse_args()
    if args.n < 1:
        parser.error("--n must be positive.")
    try:
        approval_config = json.loads(args.approval_config.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        parser.error(f"Could not read approval config: {exc}")
    try:
        validate_pilot_approval_config(approval_config)
    except (ValueError, PermissionError) as exc:
        parser.error(str(exc))
    manifest = build_manifest(args.jsonl_path, args.n, args.seed)
    write_manifest(manifest, args.output, approval_config=approval_config)
    print("MuSiQue stratified manifest created.")
    print(f"Eligible records: {manifest['eligible_records']}")
    print(f"Sample size: {manifest['sample_size']}")
    print(f"Seed: {manifest['seed']}")
    print(f"Dataset SHA-256: {manifest['dataset_sha256']}")
    print("Hop-stratum allocation:")
    for hop, count in manifest["stratum_allocation"].items():
        print(f"  {hop} hops: {count}")
    print(f"Manifest written locally to: {args.output}")
    print("Manifest contains task IDs and hop counts only; no question or gold content.")


if __name__ == "__main__":
    main()
