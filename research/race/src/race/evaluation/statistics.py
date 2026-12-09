"""Group-level paired bootstrap utilities for RACE comparisons."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import math
import random
from typing import Iterable


@dataclass(frozen=True)
class PairedMetricObservation:
    """Paired baseline/candidate metric values from one independent task group."""

    group_id: str
    baseline_value: float
    candidate_value: float


@dataclass(frozen=True)
class PairedBootstrapResult:
    """Percentile interval for candidate-minus-baseline group-mean difference."""

    group_count: int
    observation_count: int
    mean_difference: float
    confidence_level: float
    lower_bound: float
    upper_bound: float
    bootstrap_replicates: int
    seed: int
    probability_candidate_better: float
    higher_is_better: bool

    @property
    def interval_excludes_zero(self) -> bool:
        return self.lower_bound > 0.0 or self.upper_bound < 0.0


def _percentile(sorted_values: list[float], probability: float) -> float:
    position = (len(sorted_values) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    weight = position - lower
    return sorted_values[lower] * (1.0 - weight) + sorted_values[upper] * weight


def paired_group_bootstrap(
    observations: Iterable[PairedMetricObservation],
    *,
    confidence_level: float = 0.95,
    bootstrap_replicates: int = 5000,
    seed: int = 0,
    higher_is_better: bool = True,
) -> PairedBootstrapResult:
    """Bootstrap paired differences by resampling independent groups.

    Multiple rows from one task/repository group are first averaged within
    that group. The bootstrap then resamples groups, never individual
    artifacts or repeated observations. The interval is percentile-based.
    probability_candidate_better is a bootstrap fraction, not a p-value.
    """
    rows = tuple(observations)
    if not rows:
        raise ValueError("At least one paired observation is required")
    if not 0.0 < confidence_level < 1.0:
        raise ValueError("confidence_level must be in (0, 1)")
    if isinstance(bootstrap_replicates, bool) or not isinstance(bootstrap_replicates, int) or bootstrap_replicates < 100:
        raise ValueError("bootstrap_replicates must be an integer of at least 100")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")

    grouped: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        if not row.group_id:
            raise ValueError("group_id must be non-empty")
        if not math.isfinite(row.baseline_value) or not math.isfinite(row.candidate_value):
            raise ValueError("paired metric values must be finite")
        grouped[row.group_id].append(row.candidate_value - row.baseline_value)

    group_differences = [
        sum(values) / len(values) for _, values in sorted(grouped.items())
    ]
    if len(group_differences) < 2:
        raise ValueError("At least two independent groups are required")

    observed = sum(group_differences) / len(group_differences)
    rng = random.Random(seed)
    count = len(group_differences)
    samples: list[float] = []
    better_count = 0
    for _ in range(bootstrap_replicates):
        sample = [group_differences[rng.randrange(count)] for _ in range(count)]
        difference = sum(sample) / count
        samples.append(difference)
        if (difference > 0.0 if higher_is_better else difference < 0.0):
            better_count += 1

    samples.sort()
    tail = (1.0 - confidence_level) / 2.0
    return PairedBootstrapResult(
        group_count=count,
        observation_count=len(rows),
        mean_difference=observed,
        confidence_level=confidence_level,
        lower_bound=_percentile(samples, tail),
        upper_bound=_percentile(samples, 1.0 - tail),
        bootstrap_replicates=bootstrap_replicates,
        seed=seed,
        probability_candidate_better=better_count / bootstrap_replicates,
        higher_is_better=higher_is_better,
    )
