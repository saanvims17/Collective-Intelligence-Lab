"""Deterministic group-level data splits for leakage-resistant evaluation."""
from __future__ import annotations

import hashlib
import math
from typing import Iterable


def assign_group_split(
    group_id: str,
    *,
    seed: int,
    train_fraction: float = 0.6,
    calibration_fraction: float = 0.2,
) -> str:
    """Assign a whole task/repository group to train, calibration, or test.

    The stable hash ensures all artifacts from one group remain in one split.
    Fractions apply to hash space, not exact sample counts; inspect realized
    split sizes and class distributions before running an experiment.
    """
    if not group_id:
        raise ValueError("group_id must be non-empty")
    if not 0.0 < train_fraction < 1.0:
        raise ValueError("train_fraction must be in (0, 1)")
    if not 0.0 < calibration_fraction < 1.0:
        raise ValueError("calibration_fraction must be in (0, 1)")
    if train_fraction + calibration_fraction >= 1.0:
        raise ValueError("train and calibration fractions must sum to less than 1")
    digest = hashlib.sha256(f"{seed}:{group_id}".encode("utf-8")).digest()
    bucket = int.from_bytes(digest[:8], "big") / 2**64
    if bucket < train_fraction:
        return "train"
    if bucket < train_fraction + calibration_fraction:
        return "calibration"
    return "test"


def split_groups(
    group_ids: Iterable[str],
    *,
    seed: int,
    train_fraction: float = 0.6,
    calibration_fraction: float = 0.2,
) -> dict[str, tuple[str, ...]]:
    """Return sorted, disjoint group IDs for each split."""
    groups = tuple(group_ids)
    if len(groups) != len(set(groups)):
        raise ValueError("group_ids must be unique")
    result = {"train": [], "calibration": [], "test": []}
    for group_id in groups:
        result[assign_group_split(
            group_id,
            seed=seed,
            train_fraction=train_fraction,
            calibration_fraction=calibration_fraction,
        )].append(group_id)
    if not groups:
        raise ValueError("At least one group ID is required")
    if any(not values for values in result.values()):
        raise ValueError(
            "At least one split is empty; increase the number of groups or adjust fractions/seed"
        )
    return {key: tuple(sorted(value)) for key, value in result.items()}
