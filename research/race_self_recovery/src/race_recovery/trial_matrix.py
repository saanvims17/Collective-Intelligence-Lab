"""Deterministic, no-inference paired trial-matrix planning for RACE.

The planner creates assignments and manifests only. It never creates model
clients, invokes benchmark environments, injects faults, or authorizes runs.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Iterable

from .condition_runner import (
    ConditionId,
    ConditionPlan,
    TrialConfig,
    build_condition_plan,
)


@dataclass(frozen=True)
class TrialUnit:
    """One task/replicate/seed/fault-world block to be paired across conditions."""

    config: TrialConfig
    replicate: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.config, TrialConfig):
            raise ValueError("config must be a TrialConfig.")
        if type(self.replicate) is not int or self.replicate < 0:
            raise ValueError("replicate must be a non-negative integer.")


@dataclass(frozen=True)
class TrialAssignment:
    """One condition assignment within a paired trial unit."""

    trial_id: str
    pair_id: str
    replicate: int
    condition_id: ConditionId
    plan: ConditionPlan

    def to_manifest(self) -> dict:
        return {
            "trial_id": self.trial_id,
            "pair_id": self.pair_id,
            "replicate": self.replicate,
            "condition_id": self.condition_id.value,
            "plan": self.plan.to_manifest(),
        }


def _stable_id(prefix: str, payload: dict) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"{prefix}-{hashlib.sha256(encoded).hexdigest()[:16]}"


def _unit_payload(unit: TrialUnit) -> dict:
    # Include the complete frozen configuration so identifiers cannot collide
    # across model, prompt, schema, benchmark-revision or budget variants.
    return {
        "replicate": unit.replicate,
        "config": asdict(unit.config),
    }


def _condition_order(condition: ConditionId) -> int:
    return tuple(ConditionId).index(condition)


def build_trial_matrix(
    units: Iterable[TrialUnit],
    conditions: Iterable[ConditionId | str] = tuple(ConditionId),
) -> dict:
    """Build a deterministic paired matrix; metadata only, with inference disabled.

    C3 and C4 are a matched comparison and must be selected together. Every
    assignment within a pair shares the same TrialConfig, including model,
    prompt/schema hashes, seed, resource limits and fault-world label.
    """
    selected: list[ConditionId] = []
    for raw in conditions:
        try:
            condition = raw if isinstance(raw, ConditionId) else ConditionId(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Unsupported condition: {raw!r}") from exc
        if condition in selected:
            raise ValueError(f"Duplicate condition: {condition.value}")
        selected.append(condition)
    if not selected:
        raise ValueError("At least one condition must be selected.")
    if (ConditionId.C3 in selected) != (ConditionId.C4 in selected):
        raise ValueError("C3 and C4 must be selected together for paired comparison.")
    selected.sort(key=_condition_order)

    trial_units = list(units)
    if not trial_units:
        raise ValueError("At least one trial unit is required.")
    keys = [_unit_payload(unit) for unit in trial_units]
    serialized_keys = [
        json.dumps(key, sort_keys=True, separators=(",", ":")) for key in keys
    ]
    if len(serialized_keys) != len(set(serialized_keys)):
        raise ValueError("Duplicate task/replicate/seed/fault-world trial unit.")

    assignments: list[TrialAssignment] = []
    for unit, key in sorted(
        zip(trial_units, keys),
        key=lambda item: (
            item[0].config.task_id,
            item[0].replicate,
            item[0].config.seed,
            item[0].config.fault_world or "",
            json.dumps(item[1], sort_keys=True, separators=(",", ":")),
        ),
    ):
        pair_id = _stable_id("pair", key)
        for condition in selected:
            plan = build_condition_plan(condition, unit.config)
            trial_id = _stable_id(
                "trial",
                {"pair_id": pair_id, "condition_id": condition.value},
            )
            assignments.append(
                TrialAssignment(
                    trial_id=trial_id,
                    pair_id=pair_id,
                    replicate=unit.replicate,
                    condition_id=condition,
                    plan=plan,
                )
            )

    pair_sizes: dict[str, int] = {}
    for assignment in assignments:
        pair_sizes[assignment.pair_id] = pair_sizes.get(assignment.pair_id, 0) + 1
    expected_size = len(selected)
    if any(size != expected_size for size in pair_sizes.values()):
        raise AssertionError("Internal planner error: incomplete paired assignment.")

    return {
        "schema_version": 1,
        "status": "DRY_RUN_ONLY",
        "inference_authorized": False,
        "planner": "race_trial_matrix",
        "conditions": [condition.value for condition in selected],
        "trial_unit_count": len(trial_units),
        "assignment_count": len(assignments),
        "pair_count": len(trial_units),
        "assignments": [assignment.to_manifest() for assignment in assignments],
    }
