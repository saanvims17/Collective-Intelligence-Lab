"""Reproducible scenario generation and serialization for the RACE benchmark.

Each seed identifies one base workflow group. Clean, single-fault, and
compound-fault variants of that workflow are kept in the same data split.
Agent observations and evaluator-only labels are written to separate files.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from typing import Iterable

from race.evaluation.splits import assign_group_split
from race.experiments.runner import run_synthetic_experiment
from race.experiments.workflow import build_synthetic_workflow
from race.faults.models import (
    AgentArtifactView,
    ExperimentManifest,
    ExperimentRecord,
    FaultType,
    OracleLabels,
)


GENERATOR_VERSION = "race-synthetic-benchmark-v1"


@dataclass(frozen=True)
class BenchmarkScenario:
    """One clean, single-fault, or compound-fault workflow execution."""

    scenario_id: str
    group_id: str
    split: str
    seed: int
    fault_types: tuple[str, ...]
    record: ExperimentRecord


@dataclass(frozen=True)
class BenchmarkDataset:
    """In-memory benchmark dataset with evaluator and agent views separated."""

    dataset_id: str
    generator_version: str
    split_seed: int
    scenarios: tuple[BenchmarkScenario, ...]

    def __post_init__(self) -> None:
        if not self.scenarios:
            raise ValueError("A benchmark dataset must contain at least one scenario")
        scenario_ids = [scenario.scenario_id for scenario in self.scenarios]
        if len(scenario_ids) != len(set(scenario_ids)):
            raise ValueError("scenario_id values must be unique")
        group_splits: dict[str, set[str]] = {}
        for scenario in self.scenarios:
            if not scenario.scenario_id or not scenario.group_id:
                raise ValueError("scenario_id and group_id must be non-empty")
            if scenario.split not in {"train", "calibration", "test"}:
                raise ValueError("scenario split must be train, calibration, or test")
            if scenario.record.manifest.task_id != scenario.scenario_id:
                raise ValueError("Scenario ID must match its experiment manifest task_id")
            artifact_ids = set(scenario.record.agent_view)
            if not scenario.record.oracle.actually_invalid_artifact_ids <= artifact_ids:
                raise ValueError("Oracle labels reference an unknown artifact")
            if not scenario.record.oracle.directly_corrupted_artifact_ids <= (
                scenario.record.oracle.actually_invalid_artifact_ids
            ):
                raise ValueError("Directly corrupted artifacts must be labeled invalid")
            group_splits.setdefault(scenario.group_id, set()).add(scenario.split)
        if any(len(splits) != 1 for splits in group_splits.values()):
            raise ValueError("All scenarios from one group must share the same split")

    @property
    def split_summary(self) -> dict[str, dict[str, int]]:
        """Return scenario, group, and artifact-label counts per split."""
        summary = {
            split: {
                "scenario_count": 0,
                "group_count": 0,
                "artifact_count": 0,
                "valid_artifact_count": 0,
                "invalid_artifact_count": 0,
            }
            for split in ("train", "calibration", "test")
        }
        groups: dict[str, set[str]] = {key: set() for key in summary}
        for scenario in self.scenarios:
            item = summary[scenario.split]
            item["scenario_count"] += 1
            groups[scenario.split].add(scenario.group_id)
            labels = scenario.record.oracle.actually_invalid_artifact_ids
            item["artifact_count"] += len(scenario.record.agent_view)
            item["invalid_artifact_count"] += len(labels)
            item["valid_artifact_count"] += len(scenario.record.agent_view) - len(labels)
        for split, values in groups.items():
            summary[split]["group_count"] = len(values)
        return summary


def _clean_record(seed: int, scenario_id: str) -> ExperimentRecord:
    workflow = build_synthetic_workflow(seed)
    agent_view = {
        artifact_id: AgentArtifactView(
            artifact_id=artifact.artifact_id,
            stage=artifact.stage,
            payload=artifact.payload,
            dependencies=artifact.dependencies,
        )
        for artifact_id, artifact in workflow.artifacts.items()
    }
    manifest = ExperimentManifest(
        task_id=scenario_id,
        seed=seed,
        injected_faults=(),
        directly_corrupted_artifact_ids=(),
        potentially_affected_artifact_ids=(),
    )
    oracle = OracleLabels(
        directly_corrupted_artifact_ids=frozenset(),
        actually_invalid_artifact_ids=frozenset(),
    )
    return ExperimentRecord(agent_view=agent_view, manifest=manifest, oracle=oracle)


def generate_benchmark_dataset(
    seeds: Iterable[int],
    *,
    fault_types: Iterable[FaultType] | None = None,
    max_faults_per_scenario: int = 2,
    include_clean_control: bool = True,
    split_seed: int = 0,
    train_fraction: float = 0.6,
    calibration_fraction: float = 0.2,
) -> BenchmarkDataset:
    """Generate deterministic clean, single-fault, and compound-fault cases.

    All variants derived from one seed share a group_id and therefore remain
    in one split. Split proportions are hash-space targets, not exact quotas.
    """
    seed_values = tuple(seeds)
    if not seed_values:
        raise ValueError("At least one workflow seed is required")
    if any(isinstance(seed, bool) or not isinstance(seed, int) for seed in seed_values):
        raise ValueError("Workflow seeds must be integers")
    if len(seed_values) != len(set(seed_values)):
        raise ValueError("Workflow seeds must be unique")
    if isinstance(max_faults_per_scenario, bool) or not isinstance(max_faults_per_scenario, int):
        raise ValueError("max_faults_per_scenario must be an integer")
    if max_faults_per_scenario < 1:
        raise ValueError("max_faults_per_scenario must be at least one")

    raw_faults = tuple(FaultType) if fault_types is None else tuple(fault_types)
    if any(not isinstance(item, FaultType) for item in raw_faults):
        raise ValueError("fault_types must contain FaultType values")
    if len(raw_faults) != len(set(raw_faults)):
        raise ValueError("fault_types must not contain duplicates")
    selected_faults = tuple(sorted(raw_faults, key=lambda item: item.value))
    if isinstance(split_seed, bool) or not isinstance(split_seed, int):
        raise ValueError("split_seed must be an integer")
    if not selected_faults and not include_clean_control:
        raise ValueError("At least one fault type or clean control is required")
    if max_faults_per_scenario > len(selected_faults) and selected_faults:
        max_faults_per_scenario = len(selected_faults)

    configuration = {
        "generator_version": GENERATOR_VERSION,
        "seeds": seed_values,
        "fault_types": [item.value for item in selected_faults],
        "max_faults_per_scenario": max_faults_per_scenario,
        "include_clean_control": include_clean_control,
        "split_seed": split_seed,
        "train_fraction": train_fraction,
        "calibration_fraction": calibration_fraction,
    }
    dataset_id = "race-" + sha256(
        json.dumps(configuration, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]

    scenarios: list[BenchmarkScenario] = []
    for seed in seed_values:
        group_id = f"synthetic-workflow-{seed:08d}"
        split = assign_group_split(
            group_id,
            seed=split_seed,
            train_fraction=train_fraction,
            calibration_fraction=calibration_fraction,
        )
        specifications: list[tuple[FaultType, ...]] = []
        if include_clean_control:
            specifications.append(())
        for count in range(1, min(max_faults_per_scenario, len(selected_faults)) + 1):
            specifications.extend(combinations(selected_faults, count))

        for faults in specifications:
            suffix = "clean" if not faults else "+".join(item.value for item in faults)
            scenario_id = f"seed-{seed:08d}__{suffix}"
            if faults:
                record = run_synthetic_experiment(seed=seed, fault_types=faults)
                record = replace(
                    record,
                    manifest=replace(record.manifest, task_id=scenario_id),
                )
            else:
                record = _clean_record(seed, scenario_id)
            scenarios.append(
                BenchmarkScenario(
                    scenario_id=scenario_id,
                    group_id=group_id,
                    split=split,
                    seed=seed,
                    fault_types=tuple(item.value for item in faults),
                    record=record,
                )
            )

    return BenchmarkDataset(
        dataset_id=dataset_id,
        generator_version=GENERATOR_VERSION,
        split_seed=split_seed,
        scenarios=tuple(scenarios),
    )


def write_benchmark_dataset(
    dataset: BenchmarkDataset, output_dir: str | Path
) -> Path:
    """Write a new dataset directory; refuse to overwrite an existing run.

    Each scenario contains agent_view.json, manifest.json, and
    oracle_labels.json. Only agent_view.json is suitable for agent input.
    The root dataset_manifest.json is evaluator-side metadata.
    """
    root = Path(output_dir) / dataset.dataset_id
    root.mkdir(parents=True, exist_ok=False)

    scenario_index: list[dict[str, object]] = []
    for scenario in dataset.scenarios:
        scenario_dir = root / "scenarios" / scenario.scenario_id
        scenario_dir.mkdir(parents=True, exist_ok=False)
        record = scenario.record

        agent_payload = {
            key: asdict(value) for key, value in sorted(record.agent_view.items())
        }
        manifest_payload = {
            "scenario_id": scenario.scenario_id,
            "group_id": scenario.group_id,
            "split": scenario.split,
            "seed": scenario.seed,
            "fault_types": list(scenario.fault_types),
            "injected_faults": list(record.manifest.injected_faults),
            "directly_corrupted_artifact_ids": list(
                record.manifest.directly_corrupted_artifact_ids
            ),
            "potentially_affected_artifact_ids": list(
                record.manifest.potentially_affected_artifact_ids
            ),
        }
        oracle_payload = {
            "directly_corrupted_artifact_ids": sorted(
                record.oracle.directly_corrupted_artifact_ids
            ),
            "actually_invalid_artifact_ids": sorted(
                record.oracle.actually_invalid_artifact_ids
            ),
        }
        for filename, payload in (
            ("agent_view.json", agent_payload),
            ("manifest.json", manifest_payload),
            ("oracle_labels.json", oracle_payload),
        ):
            (scenario_dir / filename).write_text(
                json.dumps(payload, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        scenario_index.append({
            "scenario_id": scenario.scenario_id,
            "group_id": scenario.group_id,
            "split": scenario.split,
            "fault_types": list(scenario.fault_types),
            "agent_view": f"scenarios/{scenario.scenario_id}/agent_view.json",
            "manifest": f"scenarios/{scenario.scenario_id}/manifest.json",
            "oracle_labels": f"scenarios/{scenario.scenario_id}/oracle_labels.json",
        })

    root_manifest = {
        "dataset_id": dataset.dataset_id,
        "generator_version": dataset.generator_version,
        "split_seed": dataset.split_seed,
        "scenario_count": len(dataset.scenarios),
        "split_summary": dataset.split_summary,
        "scenarios": scenario_index,
        "agent_input_policy": (
            "Provide only each scenario's agent_view path to the agent. "
            "The dataset manifest, scenario manifest, and oracle labels are evaluator-only."
        ),
    }
    (root / "dataset_manifest.json").write_text(
        json.dumps(root_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return root
