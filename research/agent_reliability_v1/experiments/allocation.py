"""Reproducible, balanced evidence allocation for Condition B."""
from __future__ import annotations

from itertools import permutations
import random
from collections.abc import Mapping, Sequence
from typing import Any


def generate_balanced_allocation(
    agent_ids: Sequence[str],
    evidence_roles: Mapping[str, Sequence[str]],
    trial_count: int = 20,
    seed: int = 2026,
) -> list[dict[str, Any]]:
    """Create a reproducible Condition B schedule for three agents.

    Every trial assigns each evidence role exactly once.
    Across trials, each agent receives each role either
    floor(n/3) or ceil(n/3) times.
    """
    if len(agent_ids) != 3:
        raise ValueError("Condition B requires exactly three agents.")

    if any(not isinstance(x, str) or not x.strip() for x in agent_ids):
        raise ValueError("agent_ids must be non-empty strings.")
    if len(set(agent_ids)) != 3:
        raise ValueError("agent_ids must contain three unique agents.")

    if (
        not isinstance(trial_count, int)
        or isinstance(trial_count, bool)
        or trial_count < 1
    ):
        raise ValueError("trial_count must be a positive integer.")

    if not isinstance(seed, int) or isinstance(seed, bool):
        raise ValueError("seed must be an integer.")

    if not isinstance(evidence_roles, Mapping) or len(evidence_roles) != 3:
        raise ValueError("evidence_roles must define exactly three roles.")

    roles = list(evidence_roles)

    for role, evidence_ids in evidence_roles.items():
        if not isinstance(role, str) or not role.strip():
            raise ValueError("Evidence role names must be non-empty strings.")

        if (
            isinstance(evidence_ids, (str, bytes))
            or not isinstance(evidence_ids, Sequence)
        ):
            raise ValueError(
                f"Evidence IDs for role {role!r} must be a sequence."
            )

        if (
            not evidence_ids
            or any(
                not isinstance(item, str) or not item.strip()
                for item in evidence_ids
            )
        ):
            raise ValueError(
                f"Evidence role {role!r} must contain non-empty evidence IDs."
            )

        if len(set(evidence_ids)) != len(evidence_ids):
            raise ValueError(
                f"Evidence IDs for role {role!r} must be unique."
            )

    rng = random.Random(seed)

    ordered_agents = list(agent_ids)
    ordered_roles = list(roles)

    rng.shuffle(ordered_agents)
    rng.shuffle(ordered_roles)

    all_permutations = list(permutations(ordered_roles))
    full_cycles, remainder = divmod(trial_count, 6)

    schedule = all_permutations * full_cycles

    # Three cyclic permutations give every agent each role once.
    cyclic_permutations = [
        tuple(ordered_roles[(index + shift) % 3] for index in range(3))
        for shift in range(3)
    ]

    if remainder <= 3:
        remainder_permutations = cyclic_permutations[:remainder]
    else:
        non_cyclic = [
            p for p in all_permutations
            if p not in cyclic_permutations
        ]
        remainder_permutations = (
            cyclic_permutations
            + rng.sample(non_cyclic, remainder - 3)
        )

    schedule.extend(remainder_permutations)
    rng.shuffle(schedule)

    result = []

    for trial_index, assignment in enumerate(schedule, start=1):
        assignments = {}

        for agent_id, role in zip(ordered_agents, assignment):
            assignments[agent_id] = {
                "role": role,
                "evidence_ids": list(evidence_roles[role]),
            }

        result.append({
            "trial_index": trial_index,
            "trial_id": f"trial_{trial_index:03d}",
            "assignments": assignments,
        })

    return result
