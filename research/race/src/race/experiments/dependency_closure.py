"""Graph utilities for auditing artifact dependency closures."""
from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable


def backward_dependency_closure(
    target_artifact_ids: Iterable[str],
    semantic_dependency_pairs: Iterable[tuple[str, str]],
    known_artifact_ids: Iterable[str],
) -> frozenset[str]:
    """Return targets and all transitive semantic prerequisites.

    Edges are directed prerequisite -> dependent. The result therefore walks
    the graph backwards from each target. This is a graph-structure audit; it
    does not assert that every prerequisite is operationally necessary in
    every execution.
    """
    known = set(known_artifact_ids)
    targets = set(target_artifact_ids)
    if not known:
        raise ValueError("known_artifact_ids must be non-empty")
    if not targets or not targets.issubset(known):
        raise ValueError("target_artifact_ids must be non-empty and known")

    parents: dict[str, set[str]] = defaultdict(set)
    seen_edges: set[tuple[str, str]] = set()
    for parent, child in semantic_dependency_pairs:
        if parent not in known or child not in known:
            raise ValueError("Semantic dependency edges must reference known artifacts")
        if parent == child or (parent, child) in seen_edges:
            raise ValueError("Semantic dependency edges must be unique and non-reflexive")
        seen_edges.add((parent, child))
        parents[child].add(parent)

    closure = set(targets)
    queue = deque(sorted(targets))
    while queue:
        child = queue.popleft()
        for parent in sorted(parents[child]):
            if parent not in closure:
                closure.add(parent)
                queue.append(parent)
    return frozenset(closure)
