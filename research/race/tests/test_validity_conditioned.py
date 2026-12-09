from __future__ import annotations

import pytest
from pydantic import ValidationError

from race.validity import (
    ArtifactObservationBatch,
    ArtifactValidityInput,
    ConditionalFailureRow,
    ConditionalFailureTable,
    DependencyConditionedEvidenceEstimator,
    EvidenceObservation,
)


def _batch(*artifacts):
    return ArtifactObservationBatch(task_id="conditioned-test", artifacts=tuple(artifacts))


def _table(artifact_id, parents, probabilities):
    rows = []
    for mask in range(1 << len(parents)):
        failed = tuple(parent for index, parent in enumerate(parents) if mask & (1 << index))
        rows.append(ConditionalFailureRow(
            parent_invalid_ids=failed,
            probability_invalid=probabilities[mask],
        ))
    return ConditionalFailureTable(
        artifact_id=artifact_id,
        parent_artifact_ids=tuple(parents),
        rows=tuple(rows),
    )


def _evidence(evidence_id, result="pass", group="g1", sensitivity=0.9, specificity=0.9):
    return EvidenceObservation(
        evidence_id=evidence_id,
        verifier_id=f"verifier-{evidence_id}",
        verifier_family="test-family",
        verification_type="unit-test",
        result=result,
        dependence_group=group,
        assumed_sensitivity=sensitivity,
        assumed_specificity=specificity,
    )


def test_root_only_posterior_matches_existing_bayesian_evidence_estimator():
    from race.validity import BayesianEvidenceEstimator

    observations = (_evidence("e1"), _evidence("e2", result="fail", group="g2"))
    batch = _batch(ArtifactValidityInput(
        artifact_id="root", prior_probability_valid=0.7, evidence=observations,
    ))
    actual = DependencyConditionedEvidenceEstimator().assess(batch=batch).by_artifact_id()["root"]
    expected = BayesianEvidenceEstimator().assess(
        artifact_id="root", prior_probability_valid=0.7, evidence=observations,
    )
    assert actual.probability_valid == pytest.approx(expected.probability_valid)
    assert actual.evidence_ids_used == expected.evidence_ids_used


def test_no_parent_child_cpt_identity_is_rejected_and_root_prior_is_used():
    batch = _batch(ArtifactValidityInput(artifact_id="root", prior_probability_valid=0.8))
    result = DependencyConditionedEvidenceEstimator().assess(batch=batch)
    assert result.by_artifact_id()["root"].probability_invalid == pytest.approx(0.2)


def test_parent_invalidation_conditions_child_posterior():
    batch = _batch(
        ArtifactValidityInput(artifact_id="parent", prior_probability_valid=0.8),
        ArtifactValidityInput(
            artifact_id="child", prior_probability_valid=0.5,
            dependency_artifact_ids=("parent",),
        ),
    )
    table = _table("child", ("parent",), (0.1, 0.8))
    result = DependencyConditionedEvidenceEstimator().assess(
        batch=batch, conditional_tables=(table,),
    )
    assert result.by_artifact_id()["parent"].probability_invalid == pytest.approx(0.2)
    assert result.by_artifact_id()["child"].probability_invalid == pytest.approx(0.24)


def test_certain_and_zero_conditional_propagation_are_exact():
    batch = _batch(
        ArtifactValidityInput(artifact_id="parent", prior_probability_valid=0.0),
        ArtifactValidityInput(artifact_id="child", dependency_artifact_ids=("parent",)),
    )
    certain = _table("child", ("parent",), (0.0, 1.0))
    zero = _table("child", ("parent",), (0.0, 0.0))
    estimator = DependencyConditionedEvidenceEstimator()
    assert estimator.assess(batch=batch, conditional_tables=(certain,)).by_artifact_id()["child"].probability_invalid == 1.0
    assert estimator.assess(batch=batch, conditional_tables=(zero,)).by_artifact_id()["child"].probability_invalid == 0.0


def test_multiple_parent_joint_state_is_used_not_independent_marginal_product():
    batch = _batch(
        ArtifactValidityInput(artifact_id="a", prior_probability_valid=0.5),
        ArtifactValidityInput(artifact_id="b", prior_probability_valid=0.5),
        ArtifactValidityInput(
            artifact_id="child", dependency_artifact_ids=("a", "b"),
        ),
    )
    # Mask order: neither, a, b, both. Only both-invalid state has high risk.
    table = _table("child", ("a", "b"), (0.1, 0.1, 0.1, 0.9))
    result = DependencyConditionedEvidenceEstimator().assess(
        batch=batch, conditional_tables=(table,),
    )
    assert result.by_artifact_id()["child"].probability_invalid == pytest.approx(0.3)


def test_evidence_on_parent_updates_dependent_child_posterior():
    no_evidence = _batch(
        ArtifactValidityInput(artifact_id="parent", prior_probability_valid=0.5),
        ArtifactValidityInput(artifact_id="child", dependency_artifact_ids=("parent",)),
    )
    with_evidence = _batch(
        ArtifactValidityInput(
            artifact_id="parent", prior_probability_valid=0.5, evidence=(_evidence("pass"),),
        ),
        ArtifactValidityInput(artifact_id="child", dependency_artifact_ids=("parent",)),
    )
    table = _table("child", ("parent",), (0.1, 0.9))
    estimator = DependencyConditionedEvidenceEstimator()
    baseline = estimator.assess(batch=no_evidence, conditional_tables=(table,))
    updated = estimator.assess(batch=with_evidence, conditional_tables=(table,))
    assert updated.by_artifact_id()["parent"].probability_invalid < baseline.by_artifact_id()["parent"].probability_invalid
    assert updated.by_artifact_id()["child"].probability_invalid < baseline.by_artifact_id()["child"].probability_invalid


def test_shared_latent_parent_induces_joint_child_failure():
    batch = _batch(
        ArtifactValidityInput(artifact_id="cause", prior_probability_valid=0.7),
        ArtifactValidityInput(artifact_id="left", dependency_artifact_ids=("cause",)),
        ArtifactValidityInput(artifact_id="right", dependency_artifact_ids=("cause",)),
    )
    tables = (
        _table("left", ("cause",), (0.0, 1.0)),
        _table("right", ("cause",), (0.0, 1.0)),
    )
    result = DependencyConditionedEvidenceEstimator().assess(batch=batch, conditional_tables=tables)
    estimates = result.by_artifact_id()
    pair = next(x for x in result.pairwise_estimates if {x.artifact_a, x.artifact_b} == {"left", "right"})
    assert pair.joint_probability_invalid == pytest.approx(0.3)
    assert pair.joint_probability_invalid > estimates["left"].probability_invalid * estimates["right"].probability_invalid


def test_repeated_correlated_evidence_is_not_multiplied():
    one = _batch(ArtifactValidityInput(
        artifact_id="root", prior_probability_valid=0.5,
        evidence=(_evidence("strong", sensitivity=0.9, specificity=0.9),),
    ))
    repeated = _batch(ArtifactValidityInput(
        artifact_id="root", prior_probability_valid=0.5,
        evidence=(
            _evidence("strong", sensitivity=0.9, specificity=0.9),
            _evidence("weak", sensitivity=0.7, specificity=0.7),
        ),
    ))
    estimator = DependencyConditionedEvidenceEstimator()
    a = estimator.assess(batch=one).by_artifact_id()["root"]
    b = estimator.assess(batch=repeated).by_artifact_id()["root"]
    assert b.probability_valid == pytest.approx(a.probability_valid)
    assert b.evidence_ids_used == ("strong",)


def test_conditional_tables_must_cover_every_parent_state():
    with pytest.raises(ValidationError, match="exactly one row"):
        ConditionalFailureTable(
            artifact_id="child",
            parent_artifact_ids=("parent",),
            rows=(ConditionalFailureRow(parent_invalid_ids=(), probability_invalid=0.1),),
        )


def test_missing_or_mismatched_conditional_tables_are_rejected():
    batch = _batch(
        ArtifactValidityInput(artifact_id="parent"),
        ArtifactValidityInput(artifact_id="child", dependency_artifact_ids=("parent",)),
    )
    estimator = DependencyConditionedEvidenceEstimator()
    with pytest.raises(ValueError, match="Missing conditional"):
        estimator.assess(batch=batch)
    wrong = _table("child", ("other",), (0.1, 0.8))
    with pytest.raises(ValueError, match="match observed dependencies"):
        estimator.assess(batch=batch, conditional_tables=(wrong,))


def test_cycles_are_rejected():
    batch = _batch(
        ArtifactValidityInput(artifact_id="a", dependency_artifact_ids=("b",)),
        ArtifactValidityInput(artifact_id="b", dependency_artifact_ids=("a",)),
    )
    with pytest.raises(ValueError, match="acyclic"):
        DependencyConditionedEvidenceEstimator().assess(
            batch=batch,
            conditional_tables=(
                _table("a", ("b",), (0.1, 0.9)),
                _table("b", ("a",), (0.1, 0.9)),
            ),
        )


def test_exact_inference_is_deterministic_and_pairwise_can_be_disabled():
    batch = _batch(
        ArtifactValidityInput(artifact_id="a", prior_probability_valid=0.8),
        ArtifactValidityInput(artifact_id="b", prior_probability_valid=0.6),
    )
    estimator = DependencyConditionedEvidenceEstimator()
    first = estimator.assess(batch=batch)
    second = estimator.assess(batch=batch)
    assert first == second
    no_pairs = estimator.assess(batch=batch, include_pairwise=False)
    assert no_pairs.pairwise_estimates == ()


def test_exact_inference_enforces_artifact_limit():
    batch = _batch(
        ArtifactValidityInput(artifact_id="a"),
        ArtifactValidityInput(artifact_id="b"),
    )
    with pytest.raises(ValueError, match="at most 1"):
        DependencyConditionedEvidenceEstimator(max_artifacts=1).assess(batch=batch)
