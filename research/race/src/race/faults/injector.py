"""Seeded fault injection with isolated evaluator ground truth."""
from __future__ import annotations

from dataclasses import replace
import random
from typing import Iterable

from race.experiments.workflow import SyntheticWorkflow
from race.faults.models import (
    FAULT_STAGE,
    AgentArtifactView,
    ExperimentManifest,
    ExperimentRecord,
    FaultInjectionError,
    FaultType,
    OracleLabels,
)


def inject_faults(
    workflow: SyntheticWorkflow,
    fault_types: Iterable[FaultType],
    *,
    seed: int,
) -> ExperimentRecord:
    """Apply one or more reproducible faults and compute oracle labels.

    A fault directly corrupts its target. Potentially affected artifacts are all
    graph descendants; actual invalidity follows only edges explicitly marked
    as semantically validity-propagating. This is benchmark oracle logic, not
    an inference available to the agent.
    """
    requested = tuple(fault_types)
    if not requested:
        raise FaultInjectionError("At least one fault type is required")
    if len(set(requested)) != len(requested):
        raise FaultInjectionError("Duplicate fault types are not allowed")
    rng = random.Random(seed)
    mutable_artifacts = dict(workflow.artifacts)
    fault_records: list[tuple[str, str]] = []
    direct_ids: list[str] = []

    for fault_type in requested:
        stage = FAULT_STAGE[fault_type]
        candidates = sorted(
            artifact_id
            for artifact_id, artifact in mutable_artifacts.items()
            if artifact.stage == stage
        )
        if not candidates:
            raise FaultInjectionError(f"No artifact available for fault stage: {stage}")
        target_id = rng.choice(candidates)
        artifact = mutable_artifacts[target_id]
        marker = f"injected-perturbation-{rng.randrange(1_000_000):06d}"
        mutable_artifacts[target_id] = replace(
            artifact,
            payload=f"{artifact.stage}-observed-result-{marker[-6:]}",
        )
        fault_records.append((fault_type.value, target_id))
        direct_ids.append(target_id)

    potential = set(direct_ids)
    potential.update(workflow.descendants(direct_ids, propagation_only=False))
    invalid = set(direct_ids)
    invalid.update(workflow.descendants(direct_ids, propagation_only=True))

    agent_view = {
        artifact_id: AgentArtifactView(
            artifact_id=artifact.artifact_id,
            stage=artifact.stage,
            payload=artifact.payload,
            dependencies=artifact.dependencies,
        )
        for artifact_id, artifact in mutable_artifacts.items()
    }
    manifest = ExperimentManifest(
        task_id=workflow.task_id,
        seed=seed,
        injected_faults=tuple(fault_records),
        directly_corrupted_artifact_ids=tuple(sorted(set(direct_ids))),
        potentially_affected_artifact_ids=tuple(sorted(potential)),
    )
    oracle = OracleLabels(
        directly_corrupted_artifact_ids=frozenset(direct_ids),
        actually_invalid_artifact_ids=frozenset(invalid),
    )
    return ExperimentRecord(agent_view=agent_view, manifest=manifest, oracle=oracle)
