from __future__ import annotations


import pytest
from pydantic import ValidationError

from race.faults.models import AgentArtifactView
from race.validity import (
    CommonCauseEvent,
    DependencyRiskEdge,
    DependencyRiskGraph,
    LocalFailureRisk,
    assess_dependency_integrated_validity,
    assess_observation_batch,
    build_observation_batch,
    local_failure_risk_from_assessment,
)


def _assessments():
    observed = build_observation_batch(
        task_id="integrated-task",
        artifacts={
            "root": AgentArtifactView("root", "spec", "requirements", ()),
            "child": AgentArtifactView("child", "code", "implementation", ("root",)),
            "independent": AgentArtifactView("independent", "docs", "documentation", ()),
        },
        prior_probabilities={"root": 0.8, "child": 0.9, "independent": 0.7},
    )
    return assess_observation_batch(observed)


def _local_risks(batch):
    return tuple(
        local_failure_risk_from_assessment(
            item, interpretation="local_residual_evidence_only"
        )
        for item in batch.assessments
    )


def test_local_risk_conversion_requires_explicit_local_only_interpretation():
    assessment = _assessments().assessments[0]
    with pytest.raises(TypeError):
        local_failure_risk_from_assessment(assessment)
    risk = local_failure_risk_from_assessment(
        assessment, interpretation="local_residual_evidence_only"
    )
    assert risk.probability_invalid == pytest.approx(1 - assessment.probability_valid)
    assert risk.risk_scope == "local_residual_evidence_only"


def test_no_edges_preserves_local_failure_marginals_within_mc_error():
    batch = _assessments()
    risks = _local_risks(batch)
    graph = DependencyRiskGraph(artifact_ids=("root", "child", "independent"))
    result = assess_dependency_integrated_validity(
        local_assessments=batch, graph=graph, local_failure_risks=risks,
        samples=30_000, seed=19,
    )
    observed = result.by_artifact_id()
    for risk in risks:
        assert observed[risk.artifact_id].probability_invalid == pytest.approx(
            risk.probability_invalid, abs=0.012
        )
    assert result.local_assessments == batch
    assert result.dependency_assessment.calibrated is False


def test_certain_semantic_propagation_invalidates_dependent():
    batch = _assessments()
    risks = tuple(
        item.model_copy(update={"probability_invalid": 1.0 if item.artifact_id == "root" else 0.0})
        for item in _local_risks(batch)
    )
    graph = DependencyRiskGraph(
        artifact_ids=("root", "child", "independent"),
        edges=(DependencyRiskEdge(
            prerequisite_id="root", dependent_id="child",
            propagation_probability=1.0,
        ),),
    )
    result = assess_dependency_integrated_validity(
        local_assessments=batch, graph=graph, local_failure_risks=risks,
        samples=100, seed=4,
    )
    estimates = result.by_artifact_id()
    assert estimates["root"].probability_invalid == 1.0
    assert estimates["child"].probability_invalid == 1.0
    assert estimates["independent"].probability_invalid == 0.0


def test_zero_edge_probability_does_not_propagate_local_failure():
    batch = _assessments()
    risks = tuple(
        item.model_copy(update={"probability_invalid": 1.0 if item.artifact_id == "root" else 0.0})
        for item in _local_risks(batch)
    )
    graph = DependencyRiskGraph(
        artifact_ids=("root", "child", "independent"),
        edges=(DependencyRiskEdge(
            prerequisite_id="root", dependent_id="child",
            propagation_probability=0.0,
        ),),
    )
    result = assess_dependency_integrated_validity(
        local_assessments=batch, graph=graph, local_failure_risks=risks,
        samples=100, seed=5,
    )
    assert result.by_artifact_id()["child"].probability_invalid == 0.0


def test_common_cause_is_preserved_as_joint_risk_not_marginal_product():
    batch = _assessments()
    risks = tuple(item.model_copy(update={"probability_invalid": 0.0}) for item in _local_risks(batch))
    cause = CommonCauseEvent(
        cause_id="shared-requirement-source",
        event_probability=0.35,
        conditional_failure_probabilities={"root": 1.0, "independent": 1.0},
    )
    graph = DependencyRiskGraph(artifact_ids=("root", "child", "independent"))
    result = assess_dependency_integrated_validity(
        local_assessments=batch, graph=graph, local_failure_risks=risks,
        common_causes=(cause,), samples=10_000, seed=23,
    )
    estimates = result.by_artifact_id()
    pair = next(
        item for item in result.dependency_assessment.pairwise_estimates
        if {item.artifact_a, item.artifact_b} == {"root", "independent"}
    )
    assert estimates["root"].probability_invalid == pytest.approx(0.35, abs=0.02)
    assert pair.joint_probability_invalid == pytest.approx(0.35, abs=0.02)
    assert pair.joint_probability_invalid > (
        estimates["root"].probability_invalid
        * estimates["independent"].probability_invalid
    ) + 0.1


def test_graph_must_match_assessment_artifact_set_exactly():
    batch = _assessments()
    graph = DependencyRiskGraph(artifact_ids=("root", "child"))
    with pytest.raises(ValueError, match="exactly match"):
        assess_dependency_integrated_validity(
            local_assessments=batch, graph=graph,
            local_failure_risks=_local_risks(batch),
        )


def test_local_risk_inputs_must_cover_batch_exactly():
    batch = _assessments()
    with pytest.raises(ValueError, match="cover the assessment batch exactly"):
        assess_dependency_integrated_validity(
            local_assessments=batch,
            graph=DependencyRiskGraph(artifact_ids=("root", "child", "independent")),
            local_failure_risks=_local_risks(batch)[:-1],
        )


def test_duplicate_local_risk_artifacts_are_rejected():
    batch = _assessments()
    risks = _local_risks(batch)
    with pytest.raises(ValueError, match="must be unique"):
        assess_dependency_integrated_validity(
            local_assessments=batch,
            graph=DependencyRiskGraph(artifact_ids=("root", "child", "independent")),
            local_failure_risks=(risks[0], risks[0], risks[2]),
        )


def test_seeded_integrated_assessment_is_reproducible():
    batch = _assessments()
    kwargs = dict(
        local_assessments=batch,
        graph=DependencyRiskGraph(
            artifact_ids=("root", "child", "independent"),
            edges=(DependencyRiskEdge(
                prerequisite_id="root", dependent_id="child",
                propagation_probability=0.4,
            ),),
        ),
        local_failure_risks=_local_risks(batch),
        samples=2_000,
        seed=71,
    )
    assert assess_dependency_integrated_validity(**kwargs) == (
        assess_dependency_integrated_validity(**kwargs)
    )


def test_local_risk_rejects_out_of_range_probability():
    with pytest.raises(ValidationError):
        LocalFailureRisk(
            artifact_id="root", probability_invalid=1.2,
            risk_scope="local_residual_evidence_only", source_estimator_version="test",
        )


def test_local_risk_provenance_must_match_assessment_batch_version():
    batch = _assessments()
    risks = list(_local_risks(batch))
    risks[0] = risks[0].model_copy(update={"source_estimator_version": "unrelated-version"})
    with pytest.raises(ValueError, match="source versions must match"):
        assess_dependency_integrated_validity(
            local_assessments=batch,
            graph=DependencyRiskGraph(artifact_ids=("root", "child", "independent")),
            local_failure_risks=risks,
        )
