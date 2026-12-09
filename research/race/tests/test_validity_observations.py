from __future__ import annotations

import pytest
from pydantic import ValidationError

from race.artifacts.models import VerificationResult
from race.faults.models import AgentArtifactView
from race.validity import (
    ArtifactObservationBatch,
    ArtifactValidityInput,
    EvidenceObservation,
    build_observation_batch,
)


def _artifacts():
    return {
        "requirements": AgentArtifactView("requirements", "requirements", "spec", ()),
        "plan": AgentArtifactView("plan", "planning", "plan", ("requirements",)),
    }


def _evidence(evidence_id="test-1", source_ids=("requirements",)):
    return EvidenceObservation(
        evidence_id=evidence_id,
        verifier_id="unit-test-runner",
        verifier_family="automated-test",
        verification_type="unit",
        result=VerificationResult.PASS,
        dependence_group="ci-run-1",
        assumed_sensitivity=0.9,
        assumed_specificity=0.95,
        source_artifact_ids=source_ids,
    )


def test_build_observation_batch_maps_agent_visible_dependencies_and_explicit_evidence():
    batch = build_observation_batch(
        task_id="task-1",
        artifacts=_artifacts(),
        evidence_by_artifact={"plan": (_evidence(),)},
        prior_probabilities={"plan": 0.7},
    )
    by_id = batch.by_artifact_id()
    assert batch.task_id == "task-1"
    assert by_id["requirements"].prior_probability_valid == 0.5
    assert by_id["plan"].prior_probability_valid == 0.7
    assert by_id["plan"].dependency_artifact_ids == ("requirements",)
    assert by_id["plan"].evidence == (_evidence(),)


def test_builder_does_not_create_evidence_or_infer_prior_from_payload():
    artifacts = {
        "a": AgentArtifactView("a", "stage", "-observed-result-fault-marker-", ())
    }
    batch = build_observation_batch(task_id="t", artifacts=artifacts)
    record = batch.artifacts[0]
    assert record.prior_probability_valid == 0.5
    assert record.evidence == ()


def test_builder_rejects_unknown_evidence_and_prior_artifact_keys():
    with pytest.raises(ValueError, match="unknown artifacts"):
        build_observation_batch(
            task_id="t", artifacts=_artifacts(),
            evidence_by_artifact={"missing": (_evidence(),)},
        )
    with pytest.raises(ValueError, match="unknown artifacts"):
        build_observation_batch(
            task_id="t", artifacts=_artifacts(),
            prior_probabilities={"missing": 0.8},
        )


def test_batch_rejects_unknown_dependency_reference():
    with pytest.raises(ValidationError, match="unknown dependencies"):
        ArtifactObservationBatch(
            task_id="t",
            artifacts=(ArtifactValidityInput(
                artifact_id="a", dependency_artifact_ids=("missing",)
            ),),
        )


def test_batch_rejects_duplicate_evidence_ids_across_artifacts():
    shared = _evidence()
    with pytest.raises(ValidationError, match="unique across"):
        ArtifactObservationBatch(
            task_id="t",
            artifacts=(
                ArtifactValidityInput(artifact_id="requirements", evidence=(shared,)),
                ArtifactValidityInput(artifact_id="plan", evidence=(shared,)),
            ),
        )


def test_batch_rejects_unknown_evidence_source():
    with pytest.raises(ValidationError, match="unknown source artifacts"):
        ArtifactObservationBatch(
            task_id="t",
            artifacts=(
                ArtifactValidityInput(
                    artifact_id="a",
                    evidence=(_evidence(source_ids=("missing",)),),
                ),
            ),
        )


def test_artifact_input_rejects_self_dependency_and_duplicate_evidence():
    with pytest.raises(ValidationError, match="cannot depend on itself"):
        ArtifactValidityInput(artifact_id="a", dependency_artifact_ids=("a",))
    with pytest.raises(ValidationError, match="unique within"):
        ArtifactValidityInput(
            artifact_id="a", evidence=(_evidence(), _evidence())
        )


def test_prior_probability_must_be_strictly_between_zero_and_one():
    with pytest.raises(ValidationError):
        ArtifactValidityInput(artifact_id="a", prior_probability_valid=1.0)
