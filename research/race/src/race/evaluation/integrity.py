"""Integrity, prevalence, and trust-boundary audits for RACE datasets."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

from race.experiments.benchmark import BenchmarkDataset


_RESERVED_AGENT_KEYS = {
    "scenario_id", "group_id", "split", "seed", "fault_types",
    "injected_faults", "directly_corrupted_artifact_ids",
    "potentially_affected_artifact_ids", "actually_invalid_artifact_ids",
    "oracle", "oracle_labels", "manifest",
}


@dataclass(frozen=True)
class BenchmarkIntegrityReport:
    """Machine-readable audit result; warnings are not integrity failures."""

    dataset_id: str
    scenario_count: int
    group_count: int
    split_summary: dict[str, dict[str, int]]
    fault_scenario_counts: dict[str, int]
    issues: tuple[str, ...]
    warnings: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return not self.issues

    def to_dict(self) -> dict[str, Any]:
        return asdict(self) | {"passed": self.passed}


def _find_reserved_keys(value: Any, path: str = "$") -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).lower() in _RESERVED_AGENT_KEYS:
                found.append(f"{path}.{key}")
            found.extend(_find_reserved_keys(child, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(_find_reserved_keys(child, f"{path}[{index}]"))
    return found


def audit_benchmark_dataset(
    dataset: BenchmarkDataset,
    *,
    serialized_root: str | Path | None = None,
) -> BenchmarkIntegrityReport:
    """Audit group isolation, labels, dependencies, prevalence, and serialization.

    serialized_root must be the dataset directory returned by
    write_benchmark_dataset (the directory containing dataset_manifest.json).
    """
    issues: list[str] = []
    warnings: list[str] = []
    groups_by_split: dict[str, set[str]] = {
        "train": set(), "calibration": set(), "test": set()
    }
    fault_counts: Counter[str] = Counter()
    observed_groups: set[str] = set()

    for scenario in dataset.scenarios:
        observed_groups.add(scenario.group_id)
        groups_by_split.setdefault(scenario.split, set()).add(scenario.group_id)
        fault_counts.update(scenario.fault_types)

        view = scenario.record.agent_view
        artifact_ids = set(view)
        for key, artifact in view.items():
            if key != artifact.artifact_id:
                issues.append(
                    f"{scenario.scenario_id}: agent-view key {key!r} does not "
                    f"match artifact_id {artifact.artifact_id!r}"
                )
            missing = set(artifact.dependencies) - artifact_ids
            if missing:
                issues.append(
                    f"{scenario.scenario_id}: {key!r} has unknown dependencies "
                    f"{sorted(missing)}"
                )
        invalid = scenario.record.oracle.actually_invalid_artifact_ids
        direct = scenario.record.oracle.directly_corrupted_artifact_ids
        if not invalid <= artifact_ids:
            issues.append(f"{scenario.scenario_id}: oracle references unknown artifacts")
        if not direct <= invalid:
            issues.append(f"{scenario.scenario_id}: direct-corruption labels are not a subset of invalid labels")

    for group_id, splits in groups_by_split.items():
        if len(splits) > 1:
            issues.append(f"group {group_id!r} appears in multiple data splits")

    summary = dataset.split_summary
    for split, values in summary.items():
        if values["group_count"] == 0:
            warnings.append(f"{split} split is empty")
        if values["artifact_count"] and (
            values["valid_artifact_count"] == 0 or values["invalid_artifact_count"] == 0
        ):
            warnings.append(f"{split} split does not contain both artifact classes")
    if len(observed_groups) < 30:
        warnings.append(
            "Fewer than 30 independent workflow groups: split estimates and "
            "group-bootstrap intervals may be unstable"
        )
    if not fault_counts:
        warnings.append("Dataset contains no faulted scenarios")

    if serialized_root is not None:
        root = Path(serialized_root)
        root_manifest_path = root / "dataset_manifest.json"
        if not root_manifest_path.is_file():
            issues.append("serialized dataset_manifest.json is missing")
        else:
            try:
                root_manifest = json.loads(root_manifest_path.read_text(encoding="utf-8"))
                if root_manifest.get("dataset_id") != dataset.dataset_id:
                    issues.append("serialized dataset ID does not match in-memory dataset")
                if root_manifest.get("scenario_count") != len(dataset.scenarios):
                    issues.append("serialized scenario count does not match in-memory dataset")
            except (OSError, json.JSONDecodeError) as exc:
                issues.append(f"cannot read serialized dataset manifest: {exc}")

        for scenario in dataset.scenarios:
            folder = root / "scenarios" / scenario.scenario_id
            paths = {
                "agent_view": folder / "agent_view.json",
                "manifest": folder / "manifest.json",
                "oracle_labels": folder / "oracle_labels.json",
            }
            for label, path in paths.items():
                if not path.is_file():
                    issues.append(f"{scenario.scenario_id}: serialized {label} file is missing")
            agent_path = paths["agent_view"]
            if agent_path.is_file():
                try:
                    agent_payload = json.loads(agent_path.read_text(encoding="utf-8"))
                    leaked = _find_reserved_keys(agent_payload)
                    if leaked:
                        issues.append(
                            f"{scenario.scenario_id}: evaluator-only keys in agent view: "
                            + ", ".join(leaked)
                        )
                except (OSError, json.JSONDecodeError) as exc:
                    issues.append(f"{scenario.scenario_id}: invalid agent_view JSON: {exc}")

    return BenchmarkIntegrityReport(
        dataset_id=dataset.dataset_id,
        scenario_count=len(dataset.scenarios),
        group_count=len(observed_groups),
        split_summary=summary,
        fault_scenario_counts=dict(sorted(fault_counts.items())),
        issues=tuple(issues),
        warnings=tuple(warnings),
    )
