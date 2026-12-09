from __future__ import annotations

import pytest
from pydantic import ValidationError

from race.validity.dependency import (
    CommonCauseEvent,
    DependencyAwareValidityEstimator,
    DependencyRiskEdge,
    DependencyRiskGraph,
)


def estimate_by_id(assessment):
    return {item.artifact_id: item for item in assessment.artifact_estimates}


def test_shared_common_cause_induces_correlated_artifact_failures():
    graph = DependencyRiskGraph(artifact_ids=("plan", "schema"))
    cause = CommonCauseEvent(
        cause_id="bad-requirement",
        event_probability=0.4,
        conditional_failure_probabilities={"plan": 1.0, "schema": 1.0},
    )
    result = DependencyAwareValidityEstimator().assess(
        graph=graph, common_causes=[cause], samples=5000, seed=17
    )
    estimates = estimate_by_id(result)
    pair = result.pairwise_estimates[0]
    assert estimates["plan"].probability_invalid == pytest.approx(0.4, abs=0.025)
    assert estimates["schema"].probability_invalid == pytest.approx(0.4, abs=0.025)
    assert pair.joint_probability_invalid == pytest.approx(0.4, abs=0.025)
    assert pair.failure_correlation == pytest.approx(1.0)


def test_invalidity_propagates_with_probability_one_when_edge_is_certain():
    graph = DependencyRiskGraph(
        artifact_ids=("requirements", "plan", "code"),
        edges=(
            DependencyRiskEdge(
                prerequisite_id="requirements", dependent_id="plan",
                propagation_probability=1.0
            ),
            DependencyRiskEdge(
                prerequisite_id="plan", dependent_id="code",
                propagation_probability=1.0
            ),
        ),
    )
    result = DependencyAwareValidityEstimator().assess(
        graph=graph,
        direct_failure_probabilities={"requirements": 1.0},
        samples=100,
        seed=2,
    )
    estimates = estimate_by_id(result)
    assert estimates["requirements"].probability_invalid == 1.0
    assert estimates["plan"].probability_invalid == 1.0
    assert estimates["code"].probability_invalid == 1.0


def test_zero_propagation_does_not_invalidate_dependent():
    graph = DependencyRiskGraph(
        artifact_ids=("tool_output", "verification"),
        edges=(DependencyRiskEdge(
            prerequisite_id="tool_output", dependent_id="verification",
            propagation_probability=0.0
        ),),
    )
    result = DependencyAwareValidityEstimator().assess(
        graph=graph,
        direct_failure_probabilities={"tool_output": 1.0},
        samples=100,
        seed=3,
    )
    estimates = estimate_by_id(result)
    assert estimates["tool_output"].probability_invalid == 1.0
    assert estimates["verification"].probability_invalid == 0.0


def test_probabilistic_edge_transmission_matches_configured_rate():
    graph = DependencyRiskGraph(
        artifact_ids=("upstream", "downstream"),
        edges=(DependencyRiskEdge(
            prerequisite_id="upstream", dependent_id="downstream",
            propagation_probability=0.3
        ),),
    )
    result = DependencyAwareValidityEstimator().assess(
        graph=graph,
        direct_failure_probabilities={"upstream": 1.0},
        samples=20_000,
        seed=9,
    )
    estimates = estimate_by_id(result)
    assert estimates["downstream"].probability_invalid == pytest.approx(0.3, abs=0.015)


def test_simulation_is_reproducible_for_fixed_seed():
    graph = DependencyRiskGraph(
        artifact_ids=("root", "left", "right"),
        edges=(
            DependencyRiskEdge(prerequisite_id="root", dependent_id="left", propagation_probability=0.6),
            DependencyRiskEdge(prerequisite_id="root", dependent_id="right", propagation_probability=0.6),
        ),
    )
    kwargs = dict(
        graph=graph,
        direct_failure_probabilities={"root": 0.3},
        samples=3000,
        seed=42,
    )
    estimator = DependencyAwareValidityEstimator()
    assert estimator.assess(**kwargs) == estimator.assess(**kwargs)


def test_cycle_is_rejected():
    with pytest.raises(ValidationError, match="acyclic"):
        DependencyRiskGraph(
            artifact_ids=("a", "b"),
            edges=(
                DependencyRiskEdge(prerequisite_id="a", dependent_id="b", propagation_probability=0.5),
                DependencyRiskEdge(prerequisite_id="b", dependent_id="a", propagation_probability=0.5),
            ),
        )


def test_unknown_artifact_in_common_cause_is_rejected():
    graph = DependencyRiskGraph(artifact_ids=("known",))
    cause = CommonCauseEvent(
        cause_id="bad-reference",
        event_probability=0.5,
        conditional_failure_probabilities={"missing": 0.5},
    )
    with pytest.raises(ValueError, match="unknown artifacts"):
        DependencyAwareValidityEstimator().assess(graph=graph, common_causes=[cause])


def test_duplicate_common_cause_ids_are_rejected():
    graph = DependencyRiskGraph(artifact_ids=("a",))
    cause = CommonCauseEvent(
        cause_id="shared",
        event_probability=0.5,
        conditional_failure_probabilities={"a": 0.5},
    )
    with pytest.raises(ValueError, match="unique"):
        DependencyAwareValidityEstimator().assess(
            graph=graph, common_causes=[cause, cause]
        )


def test_direct_failure_probabilities_are_validated():
    graph = DependencyRiskGraph(artifact_ids=("a",))
    with pytest.raises(ValueError, match="must be in \\[0, 1\\]"):
        DependencyAwareValidityEstimator().assess(
            graph=graph, direct_failure_probabilities={"a": 1.2}
        )


def test_monte_carlo_interval_is_bounded_and_not_marked_calibrated():
    graph = DependencyRiskGraph(artifact_ids=("a",))
    result = DependencyAwareValidityEstimator().assess(
        graph=graph, direct_failure_probabilities={"a": 0.25}, samples=1000, seed=8
    )
    item = result.artifact_estimates[0]
    lower, upper = item.monte_carlo_ci_95
    assert 0.0 <= lower <= upper <= 1.0
    assert item.monte_carlo_standard_error >= 0.0
    assert result.calibrated is False


def test_pairwise_statistics_can_be_disabled_for_larger_graphs():
    graph = DependencyRiskGraph(artifact_ids=("a", "b", "c"))
    result = DependencyAwareValidityEstimator().assess(
        graph=graph,
        samples=100,
        seed=11,
        include_pairwise=False,
    )
    assert len(result.artifact_estimates) == 3
    assert result.pairwise_estimates == ()
