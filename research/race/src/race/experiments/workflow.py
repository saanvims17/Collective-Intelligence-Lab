"""Deterministic synthetic workflow DAG used by the RACE fault benchmark.

The graph encodes whether an upstream semantic error necessarily invalidates a
particular downstream artifact. Ordinary dependency reachability is broader.
"""
from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Iterable


@dataclass(frozen=True)
class DependencyEdge:
    prerequisite_id: str
    dependent_id: str
    propagates_invalidity: bool


@dataclass(frozen=True)
class WorkflowArtifact:
    artifact_id: str
    stage: str
    payload: str
    dependencies: tuple[str, ...] = ()


@dataclass(frozen=True)
class SyntheticWorkflow:
    task_id: str
    seed: int
    artifacts: dict[str, WorkflowArtifact]
    edges: tuple[DependencyEdge, ...]

    def __post_init__(self) -> None:
        ids = set(self.artifacts)
        for key, artifact in self.artifacts.items():
            if key != artifact.artifact_id:
                raise ValueError("Artifact mapping key must match artifact_id")
        for edge in self.edges:
            if edge.prerequisite_id not in ids or edge.dependent_id not in ids:
                raise ValueError("Dependency edge references an unknown artifact")
            if edge.prerequisite_id == edge.dependent_id:
                raise ValueError("Self-dependencies are not allowed")
        self.topological_order()  # validates acyclicity

    def topological_order(self) -> tuple[str, ...]:
        indegree = {artifact_id: 0 for artifact_id in self.artifacts}
        outgoing: dict[str, list[str]] = {artifact_id: [] for artifact_id in self.artifacts}
        for edge in self.edges:
            outgoing[edge.prerequisite_id].append(edge.dependent_id)
            indegree[edge.dependent_id] += 1
        ready = sorted(node for node, degree in indegree.items() if degree == 0)
        order: list[str] = []
        while ready:
            node = ready.pop(0)
            order.append(node)
            for child in sorted(outgoing[node]):
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
                    ready.sort()
        if len(order) != len(self.artifacts):
            raise ValueError("Workflow dependency graph must be acyclic")
        return tuple(order)

    def descendants(self, source_ids: Iterable[str], *, propagation_only: bool = False) -> set[str]:
        source_ids = tuple(source_ids)
        unknown = set(source_ids) - set(self.artifacts)
        if unknown:
            raise KeyError(f"Unknown source artifact(s): {sorted(unknown)}")
        outgoing: dict[str, list[str]] = {artifact_id: [] for artifact_id in self.artifacts}
        for edge in self.edges:
            if not propagation_only or edge.propagates_invalidity:
                outgoing[edge.prerequisite_id].append(edge.dependent_id)
        seen = set(source_ids)
        frontier = list(seen)
        while frontier:
            current = frontier.pop()
            for child in outgoing[current]:
                if child not in seen:
                    seen.add(child)
                    frontier.append(child)
        seen.difference_update(source_ids)
        return seen


def build_synthetic_workflow(seed: int) -> SyntheticWorkflow:
    """Create the same task graph and payloads for the same integer seed."""
    rng = random.Random(seed)
    stages = [
        ("requirements", "requirements"),
        ("retrieval", "retrieved_evidence"),
        ("planning", "plan"),
        ("schema", "schema"),
        ("code_generation", "backend_code"),
        ("tool_execution", "tool_output"),
        ("testing", "test_suite"),
        ("verification", "verification_report"),
        ("execution", "execution_state"),
        ("delivery", "final_result"),
    ]
    artifacts = {
        artifact_id: WorkflowArtifact(
            artifact_id=artifact_id,
            stage=stage,
            payload=f"{stage}-reference-{rng.randrange(1_000_000):06d}",
        )
        for stage, artifact_id in stages
    }
    edge_specs = [
        ("requirements", "plan", True),
        ("retrieved_evidence", "plan", True),
        ("plan", "schema", True),
        ("plan", "backend_code", True),
        ("schema", "backend_code", True),
        ("schema", "test_suite", False),
        ("backend_code", "tool_output", True),
        ("backend_code", "test_suite", True),
        ("tool_output", "verification_report", False),
        ("test_suite", "verification_report", True),
        ("verification_report", "final_result", True),
        ("execution_state", "final_result", False),
    ]
    edges = tuple(DependencyEdge(*spec) for spec in edge_specs)
    dependencies: dict[str, list[str]] = {artifact_id: [] for artifact_id in artifacts}
    for edge in edges:
        dependencies[edge.dependent_id].append(edge.prerequisite_id)
    artifacts = {
        artifact_id: WorkflowArtifact(
            artifact_id=item.artifact_id,
            stage=item.stage,
            payload=item.payload,
            dependencies=tuple(sorted(dependencies[artifact_id])),
        )
        for artifact_id, item in artifacts.items()
    }
    return SyntheticWorkflow(
        task_id=f"race-synthetic-{seed:08d}",
        seed=seed,
        artifacts=artifacts,
        edges=edges,
    )
