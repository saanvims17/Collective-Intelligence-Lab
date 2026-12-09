"""Small public entry point for reproducible synthetic RACE experiments."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict
import json
from pathlib import Path

from race.experiments.workflow import build_synthetic_workflow
from race.faults.injector import inject_faults
from race.faults.models import ExperimentRecord, FaultType


def run_synthetic_experiment(
    *, seed: int, fault_types: Iterable[FaultType]
) -> ExperimentRecord:
    workflow = build_synthetic_workflow(seed)
    return inject_faults(workflow, fault_types, seed=seed)


def write_experiment_record(
    record: ExperimentRecord, output_dir: str | Path
) -> dict[str, Path]:
    """Persist the three trust boundaries as separate JSON files.

    The agent view is deliberately written separately from evaluator-only
    manifest and oracle labels. Only pass agent_view.json to an agent.
    """
    destination = Path(output_dir) / record.manifest.task_id
    destination.mkdir(parents=True, exist_ok=True)
    payloads = {
        "agent_view.json": {
            key: asdict(value) for key, value in record.agent_view.items()
        },
        "manifest.json": asdict(record.manifest),
        "oracle_labels.json": {
            "directly_corrupted_artifact_ids": sorted(
                record.oracle.directly_corrupted_artifact_ids
            ),
            "actually_invalid_artifact_ids": sorted(
                record.oracle.actually_invalid_artifact_ids
            ),
        },
    }
    paths: dict[str, Path] = {}
    for filename, payload in payloads.items():
        target = destination / filename
        target.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\\n",
            encoding="utf-8",
        )
        paths[filename] = target
    return paths
