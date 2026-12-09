from __future__ import annotations

import hashlib

import pytest

from race.artifacts import (
    Artifact,
    ArtifactKind,
    ArtifactLifecycle,
    ArtifactRegistry,
    DependencyCycleError,
    DependencyRef,
    DependencyType,
    MissingArtifactError,
    Provenance,
    ValidityEstimate,
    VerificationEvidence,
    VerificationResult,
)


def make_artifact(
    artifact_id: str,
    *,
    dependencies: list[DependencyRef] | None = None,
) -> Artifact:
    return Artifact(
        artifact_id=artifact_id,
        task_id="task-001",
        execution_id="exec-001",
        kind=ArtifactKind.OTHER,
        content_ref=f"artifact://{artifact_id}",
        content_sha256=hashlib.sha256(artifact_id.encode()).hexdigest(),
        provenance=Provenance(producer="unit-test"),
        dependencies=dependencies or [],
    )


def test_register_and_round_trip_artifact():
    registry = ArtifactRegistry()
    artifact = make_artifact("requirements")

    registry.register(artifact)

    stored = registry.get("requirements")
    assert stored.artifact_id == artifact.artifact_id
    assert stored.content_sha256 == artifact.content_sha256
    assert stored.provenance.producer == "unit-test"


def test_duplicate_artifact_id_is_rejected():
    registry = ArtifactRegistry()
    registry.register(make_artifact("a"))

    with pytest.raises(ValueError, match="already exists"):
        registry.register(make_artifact("a"))


def test_missing_dependency_is_rejected_atomically():
    registry = ArtifactRegistry()
    artifact = make_artifact(
        "code",
        dependencies=[
            DependencyRef(
                artifact_id="missing",
                dependency_type=DependencyType.DATA,
            )
        ],
    )

    with pytest.raises(MissingArtifactError):
        registry.register(artifact)

    assert registry.list_artifacts() == []


def test_dependency_edges_and_transitive_descendants():
    registry = ArtifactRegistry()
    registry.register(make_artifact("requirements"))
    registry.register(
        make_artifact(
            "schema",
            dependencies=[
                DependencyRef(
                    artifact_id="requirements",
                    dependency_type=DependencyType.SEMANTIC,
                )
            ],
        )
    )
    registry.register(
        make_artifact(
            "backend",
            dependencies=[
                DependencyRef(
                    artifact_id="schema",
                    dependency_type=DependencyType.DATA,
                )
            ],
        )
    )
    registry.register(
        make_artifact(
            "tests",
            dependencies=[
                DependencyRef(
                    artifact_id="backend",
                    dependency_type=DependencyType.EXECUTION,
                )
            ],
        )
    )

    assert registry.descendants_of("requirements") == ["schema", "backend", "tests"]
    assert registry.dependencies_of("backend")[0].artifact_id == "schema"
    assert len(registry.dependency_edges()) == 3


def test_cycle_is_rejected():
    registry = ArtifactRegistry()
    registry.register(make_artifact("a"))
    registry.register(make_artifact("b"))
    registry.add_dependency("b", "a", DependencyType.DATA)

    with pytest.raises(DependencyCycleError):
        registry.add_dependency("a", "b", DependencyType.DATA)


def test_dynamic_dependency_is_reflected_in_artifact_record():
    registry = ArtifactRegistry()
    registry.register(make_artifact("schema"))
    registry.register(make_artifact("backend"))

    registry.add_dependency("backend", "schema", DependencyType.CONFIGURATION)

    assert registry.get("backend").dependencies == [
        DependencyRef(
            artifact_id="schema",
            dependency_type=DependencyType.CONFIGURATION,
        )
    ]


def test_registry_persists_to_sqlite(tmp_path):
    database = tmp_path / "race.sqlite"
    first = ArtifactRegistry(database)
    first.register(make_artifact("persisted"))
    first.close()

    second = ArtifactRegistry(database)
    assert second.get("persisted").artifact_id == "persisted"
    second.close()


def test_validity_and_verification_are_separate_from_lifecycle():
    artifact = make_artifact("tested").model_copy(
        update={
            "lifecycle": ArtifactLifecycle.AVAILABLE,
            "validity": ValidityEstimate(
                probability_valid=0.72,
                estimator_version="heuristic-0.1",
                calibrated=False,
            ),
            "verification": [
                VerificationEvidence(
                    evidence_id="unit-test-run-1",
                    verifier="pytest",
                    verification_type="unit",
                    result=VerificationResult.PASS,
                )
            ],
        }
    )

    assert artifact.lifecycle == ArtifactLifecycle.AVAILABLE
    assert artifact.validity is not None
    assert artifact.validity.calibrated is False
    assert artifact.verification[0].result == VerificationResult.PASS
