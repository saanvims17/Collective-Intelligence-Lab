"""Build the approved offline six-execution schedule for the methodological pilot.

This is metadata-only: it validates the immutable ID manifest, creates one
random permutation of C1/C2/C3/D1/D2/D3 per task, and never calls a model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import tempfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_PROTOCOL = "methodological_pilot"
EXPECTED_PROTOCOL_VERSION = "1.0"
EXPECTED_TASKS = 24
EXPECTED_REPETITIONS = 3
EXPECTED_SEED = 20261225
EXPECTED_LABELS = ("C1", "C2", "C3", "D1", "D2", "D3")
EXPECTED_MANIFEST = "data/manifests/musique_methodological_pilot_24x3.json"
EXPECTED_OUTPUT = "data/schedules/musique_methodological_pilot_24x3_execution_schedule.json"
TASK_FIELDS = {"task_id", "source_line", "hop_count", "condition_order"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_and_validate_manifest(path: str | Path) -> tuple[dict[str, Any], str]:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Manifest not found: {source}")
    raw = source.read_bytes()
    manifest = json.loads(raw.decode("utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a JSON object.")
    expected = {
        "manifest_version", "protocol", "protocol_version", "dataset", "split",
        "dataset_filename", "dataset_sha256", "sampling_method", "sampling_seed",
        "execution_order_seed", "eligible_records", "sample_size", "stratum_population",
        "stratum_allocation", "arms", "repetitions_per_arm", "retry_policy", "tasks",
    }
    if set(manifest) != expected:
        raise ValueError("Manifest top-level fields differ from the frozen ID-only schema.")
    if (
        manifest["protocol"] != EXPECTED_PROTOCOL
        or manifest["protocol_version"] != EXPECTED_PROTOCOL_VERSION
        or manifest["sample_size"] != EXPECTED_TASKS
        or manifest["repetitions_per_arm"] != EXPECTED_REPETITIONS
        or manifest["arms"] != ["C", "D"]
        or manifest["execution_order_seed"] != EXPECTED_SEED
    ):
        raise ValueError("Manifest does not match the approved methodological-pilot schedule design.")
    tasks = manifest["tasks"]
    if not isinstance(tasks, list) or len(tasks) != EXPECTED_TASKS:
        raise ValueError("Manifest must contain exactly 24 tasks.")
    ids: set[str] = set()
    lines: set[int] = set()
    counts = {2: 0, 3: 0, 4: 0}
    for task in tasks:
        if not isinstance(task, dict) or set(task) != TASK_FIELDS:
            raise ValueError("Manifest task rows must contain ID/line/hop/order metadata only.")
        task_id, line, hops, order = (
            task["task_id"], task["source_line"], task["hop_count"], task["condition_order"]
        )
        if not isinstance(task_id, str) or not task_id.strip() or task_id in ids:
            raise ValueError("Task IDs must be non-empty and unique.")
        if type(line) is not int or line < 1 or line in lines:
            raise ValueError("Source lines must be positive unique integers.")
        if type(hops) is not int or hops not in counts:
            raise ValueError("Unexpected hop stratum.")
        if order not in (["C", "D"], ["D", "C"]):
            raise ValueError("Each task must retain its original randomized C/D block order.")
        ids.add(task_id)
        lines.add(line)
        counts[hops] += 1
    if counts != {2: 12, 3: 8, 4: 4}:
        raise ValueError("Manifest task allocation is not the approved 12/8/4.")
    return manifest, sha256_bytes(raw)


def build_schedule(manifest: dict[str, Any], manifest_sha256: str, *, seed: int) -> dict[str, Any]:
    if type(seed) is not int or seed != EXPECTED_SEED:
        raise ValueError(f"Execution-order seed must be the approved value {EXPECTED_SEED}.")
    rng = random.Random(seed)
    scheduled_tasks = []
    for task in manifest["tasks"]:
        executions = list(EXPECTED_LABELS)
        rng.shuffle(executions)
        scheduled_tasks.append({
            "task_id": task["task_id"],
            "hop_count": task["hop_count"],
            "executions": executions,
        })
    return {
        "schedule_version": 1,
        "protocol": EXPECTED_PROTOCOL,
        "protocol_version": EXPECTED_PROTOCOL_VERSION,
        "manifest_path": EXPECTED_MANIFEST,
        "manifest_sha256": manifest_sha256,
        "execution_order_seed": seed,
        "tasks": scheduled_tasks,
    }


def write_schedule(schedule: dict[str, Any], output_path: str | Path) -> str:
    destination = Path(output_path)
    expected = (PROJECT_ROOT / EXPECTED_OUTPUT).resolve()
    if destination.resolve() != expected:
        raise PermissionError(f"Schedule output must be {expected}.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        fd, name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent)
        temp_path = Path(name)
        payload = (json.dumps(schedule, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temp_path, destination)
        dir_fd = os.open(destination.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
        return sha256_bytes(payload)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the offline six-execution C/D schedule.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        manifest, manifest_digest = load_and_validate_manifest(args.manifest)
        schedule = build_schedule(manifest, manifest_digest, seed=manifest["execution_order_seed"])
        digest = write_schedule(schedule, args.output)
    except (OSError, ValueError, PermissionError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(f"Tasks: {len(schedule['tasks'])}")
    print(f"Executions per task: {len(EXPECTED_LABELS)}")
    print(f"Execution-order seed: {schedule['execution_order_seed']}")
    print(f"Manifest SHA-256: {manifest_digest}")
    print(f"Schedule SHA-256: {digest}")
    print("No model calls performed.")


if __name__ == "__main__":
    main()
