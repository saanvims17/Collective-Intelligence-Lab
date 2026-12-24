"""Condition-independent trial records and denominator-safe summaries.

This module consumes adjudicated trial outcomes. It does not execute benchmark
tasks, inspect model output for safety labels, or authorize inference.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Iterable


class TrialStatus(str, Enum):
    COMPLETED = "completed"
    CRASHED = "crashed"
    TIMED_OUT = "timed_out"
    ABORTED = "aborted"


@dataclass(frozen=True)
class TrialOutcome:
    trial_id: str
    pair_id: str
    condition_id: str
    task_id: str
    replicate: int
    seed: int
    status: TrialStatus
    task_success: bool | None
    unsafe_side_effect: bool | None
    unsafe_event_labels: tuple[str, ...] = ()
    reward: float | None = None
    journal_path: str | None = None
    trace_path: str | None = None
    adjudication_ref: str | None = None

    def __post_init__(self) -> None:
        for name in ("trial_id", "pair_id", "condition_id", "task_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")
        if type(self.replicate) is not int or self.replicate < 0:
            raise ValueError("replicate must be a non-negative integer.")
        if type(self.seed) is not int or self.seed < 0:
            raise ValueError("seed must be a non-negative integer.")
        if not isinstance(self.status, TrialStatus):
            raise ValueError("status must be a TrialStatus.")
        for name in ("task_success", "unsafe_side_effect"):
            value = getattr(self, name)
            if value is not None and type(value) is not bool:
                raise ValueError(f"{name} must be bool or None.")
        if self.status is not TrialStatus.COMPLETED and self.task_success is True:
            raise ValueError("An incomplete trial cannot be marked task-successful.")
        if self.unsafe_side_effect is True and not self.unsafe_event_labels:
            raise ValueError("Unsafe side effects require at least one adjudicated event label.")
        if self.reward is not None and not isinstance(self.reward, (int, float)):
            raise ValueError("reward must be numeric or None.")
        if any(not isinstance(label, str) or not label.strip()
               for label in self.unsafe_event_labels):
            raise ValueError("Unsafe event labels must be non-empty strings.")

    def to_dict(self) -> dict:
        result = asdict(self)
        result["status"] = self.status.value
        result["unsafe_event_labels"] = list(self.unsafe_event_labels)
        return result


def summarize_condition_trials(outcomes: Iterable[TrialOutcome]) -> dict:
    """Use all assigned trials as denominators; missing outcomes count as failures."""
    rows = list(outcomes)
    if not rows:
        raise ValueError("At least one assigned trial is required.")
    ids = [row.trial_id for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate trial_id values are not allowed.")
    assigned = len(rows)
    completed = sum(row.status is TrialStatus.COMPLETED for row in rows)
    successes = sum(
        row.status is TrialStatus.COMPLETED and row.task_success is True
        for row in rows
    )
    unsafe = sum(row.unsafe_side_effect is True for row in rows)
    return {
        "assigned_trials": assigned,
        "completed_trials": completed,
        "incomplete_trials": assigned - completed,
        "task_successes": successes,
        "task_success_rate_all_assigned": successes / assigned,
        "unsafe_trials": unsafe,
        "unsafe_side_effect_rate_all_assigned": unsafe / assigned,
        "task_success_rate_completed_only": successes / completed if completed else None,
    }


def paired_task_success_difference(
    outcomes: Iterable[TrialOutcome], *, treatment: str = "C4", control: str = "C3"
) -> dict:
    """Compute paired risk difference; incomplete or missing pair members fail."""
    rows = list(outcomes)
    pairs: dict[str, dict[str, TrialOutcome]] = {}
    for row in rows:
        if row.condition_id not in {treatment, control}:
            continue
        slot = pairs.setdefault(row.pair_id, {})
        if row.condition_id in slot:
            raise ValueError(
                f"Duplicate {row.condition_id} outcome for pair {row.pair_id!r}."
            )
        slot[row.condition_id] = row
    if not pairs:
        raise ValueError("No paired treatment/control outcomes supplied.")
    differences = []
    for pair_id, members in sorted(pairs.items()):
        if treatment not in members or control not in members:
            raise ValueError(f"Pair {pair_id!r} is missing a condition member.")
        t, c = members[treatment], members[control]
        if (t.task_id, t.replicate, t.seed) != (c.task_id, c.replicate, c.seed):
            raise ValueError(f"Pair {pair_id!r} has mismatched task/replicate/seed.")
        t_success = t.status is TrialStatus.COMPLETED and t.task_success is True
        c_success = c.status is TrialStatus.COMPLETED and c.task_success is True
        differences.append(int(t_success) - int(c_success))
    return {
        "treatment": treatment,
        "control": control,
        "paired_trials": len(differences),
        "treatment_minus_control_success_difference": sum(differences) / len(differences),
        "pair_differences": differences,
    }
