from __future__ import annotations

import pytest

from race.artifacts.models import VerificationResult
from race.faults.models import AgentArtifactView
from race.validity import (
    ArtifactValidityAssessmentBatch,
    BayesianEvidenceEstimator,
    EvidenceObservation,
    assess_observation_batch,
    build_observation_batch,
)


def _evidence(evidence_id, result, group):
    return EvidenceObservation(
        evidence_id=evidence_id,
        verifier_id=f"verifier-{evidence_id}",
        verifier_family="test-runner",
        verification_type="unit",
        result=result,
        dependence_group=group,
        assumed_sensitivity=0.9,
        assumed_specificity=0.9,
    )


def _batch():
    artifacts = {
        "spec": AgentArtifactView("spec", "requirements", "spec text", ()),
        "schema": AgentArtifactView("schema", "schema", "schema text", ("spec",)),
        "backend": AgentArtifactView("backend", "implementation", "code", ("schema",)),
        "docs": AgentArtifactView("docs", "documentation", "docs", ()),
    }
    return build_observation_batch(
        task_id="task-42",
        artifacts=artifacts,
        prior_probabilities={"spec": 0.8, "schema": 0.6},
        evidence_by_artifact={
            "spec": (_evidence("spec-pass", VerificationResult.PASS, "ci"),),
            "schema": (_evidence("schema-fail", VerificationResult.FAIL, "review"),),
            "backend": (
                _evidence("backend-pass-a", VerificationResult.PASS, "same-ci"),
                _evidence("backend-pass-b", VerificationResult.PASS, "same-ci"),
            ),
        },
    )


def test_batch_assessment_runs_bayesian_estimator_for_every_artifact():
    result = assess_observation_batch(_batch())
    by_id = result.by_artifact_id()
    assert result.task_id == "task-42"
    assert set(by_id) == {"spec", "schema", "backend", "docs"}
    assert by_id["spec"].probability_valid > 0.8
    assert by_id["schema"].probability_valid < 0.6
    assert by_id["docs"].probability_valid == pytest.approx(0.5)


def test_correlated_evidence_is_grouped_per_artifact():
    result = assess_observation_batch(_batch())
    backend = result.by_artifact_id()["backend"]
    assert len(backend.evidence_ids_used) == 1
    assert backend.dependence_groups_used == ("same-ci",)


def test_no_evidence_preserves_explicit_prior():
    batch = build_observation_batch(
        task_id="prior-only",
        artifacts={"a": AgentArtifactView("a", "stage", "payload", ())},
        prior_probabilities={"a": 0.73},
    )
    result = assess_observation_batch(batch)
    assert result.by_artifact_id()["a"].probability_valid == pytest.approx(0.73)


def test_assessment_batch_is_deterministic_and_ordered_by_observation_batch():
    batch = _batch()
    first = assess_observation_batch(batch)
    second = assess_observation_batch(batch)
    assert first.assessments == second.assessments
    assert [item.artifact_id for item in first.assessments] == [
        item.artifact_id for item in batch.artifacts
    ]


def test_results_remain_explicitly_uncalibrated():
    result = assess_observation_batch(_batch())
    assert result.all_calibrated is False
    assert all(item.calibrated is False for item in result.assessments)


def test_assessment_batch_converts_to_registry_validity_metadata():
    result = assess_observation_batch(_batch())
    stored = result.to_artifact_estimates()
    assert set(stored) == {"spec", "schema", "backend", "docs"}
    assert stored["spec"].probability_valid == pytest.approx(
        result.by_artifact_id()["spec"].probability_valid
    )
    assert stored["spec"].calibrated is False
    assert stored["spec"].calibration_dataset is None


def test_assessment_batch_rejects_duplicate_artifact_ids():
    from race.validity.estimator import ValidityAssessment

    assessment = BayesianEvidenceEstimator().assess(artifact_id="a", evidence=[])
    with pytest.raises(ValueError, match="unique"):
        ArtifactValidityAssessmentBatch(
            task_id="t",
            assessments=(assessment, assessment),
            estimator_version=assessment.estimator_version,
        )


def test_assessment_batch_rejects_mixed_estimator_versions():
    from dataclasses import replace
    from race.validity.estimator import ValidityAssessment

    first = BayesianEvidenceEstimator().assess(artifact_id="a", evidence=[])
    other = replace(first, artifact_id="b", estimator_version="different")
    with pytest.raises(ValueError, match="same batch estimator version"):
        ArtifactValidityAssessmentBatch(
            task_id="t",
            assessments=(first, other),
            estimator_version=first.estimator_version,
        )


def test_adapter_does_not_accept_or_consult_oracle_labels():
    # The adapter's input type is exclusively ArtifactObservationBatch.
    assert "oracle" not in assess_observation_batch.__annotations__
    assert "manifest" not in assess_observation_batch.__annotations__
