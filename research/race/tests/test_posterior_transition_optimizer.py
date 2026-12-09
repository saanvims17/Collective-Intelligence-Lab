from __future__ import annotations

from dataclasses import replace
import math

import pytest

from race.recovery.planner import RecoveryAction, RecoveryActionOption, RecoveryProblem
from race.recovery.posterior_transition import PosteriorTransitionRecoveryOptimizer
from race.validity.conditioned import (
    ConditionalFailureRow,
    ConditionalFailureTable,
    DependencyConditionedEvidenceEstimator,
)
from race.validity.observations import ArtifactObservationBatch, ArtifactValidityInput


def _assessment():
    batch = ArtifactObservationBatch(
        task_id="transition-test",
        artifacts=(
            ArtifactValidityInput(artifact_id="parent", prior_probability_valid=0.9),
            ArtifactValidityInput(
                artifact_id="child",
                dependency_artifact_ids=("parent",),
            ),
        ),
    )
    table = ConditionalFailureTable(
        artifact_id="child",
        parent_artifact_ids=("parent",),
        rows=(
            ConditionalFailureRow(parent_invalid_ids=(), probability_invalid=1.0 / 3.0),
            ConditionalFailureRow(parent_invalid_ids=("parent",), probability_invalid=1.0),
        ),
    )
    return DependencyConditionedEvidenceEstimator().assess(
        batch=batch,
        conditional_tables=(table,),
        include_pairwise=False,
    )


def _problem():
    options = []
    for artifact_id in ("parent", "child"):
        options.extend((
            RecoveryActionOption(
                option_id=f"{artifact_id}:preserve",
                artifact_id=artifact_id,
                action=RecoveryAction.PRESERVE,
                direct_cost=0.0,
                residual_failure_probability=0.4,
                failure_impact_cost=10.0,
            ),
            RecoveryActionOption(
                option_id=f"{artifact_id}:recompute",
                artifact_id=artifact_id,
                action=RecoveryAction.RECOMPUTE,
                direct_cost=1.0,
                residual_failure_probability=0.001,
                failure_impact_cost=10.0,
            ),
        ))
    return RecoveryProblem(artifact_ids=("parent", "child"), options=tuple(options))


def _optimize(target):
    return PosteriorTransitionRecoveryOptimizer().optimize(
        _assessment(),
        _problem(),
        semantic_dependency_pairs=(("parent", "child"),),
        required_artifact_ids=("child",),
        target_reliability=target,
    )



def test_bitmask_probability_aggregation_matches_direct_posterior_sum():
    probabilities = tuple(
        (index + 1) / 210.0 for index in range(20)
    )
    tables = PosteriorTransitionRecoveryOptimizer._probability_chunk_tables(
        probabilities
    )
    masks = (
        0,
        (1 << 20) - 1,
        0b10101010101010101010,
        0b11110000111100001111,
        1 << 19,
    )
    for mask in masks:
        expected = math.fsum(
            probability
            for index, probability in enumerate(probabilities)
            if mask & (1 << index)
        )
        actual = PosteriorTransitionRecoveryOptimizer._probability_mass(
            mask, tables
        )
        assert actual == pytest.approx(expected, abs=1e-15)


def test_recompute_child_can_preserve_already_valid_parent():
    plan = _optimize(0.90)
    selected = {item.artifact_id: item.action for item in plan.selected_options}
    assert selected == {
        "parent": RecoveryAction.PRESERVE,
        "child": RecoveryAction.RECOMPUTE,
    }
    assert plan.expected_cost == pytest.approx(1.0)
    assert plan.predicted_task_success_probability == pytest.approx(0.9)


def test_recompute_child_does_not_repair_invalid_preserved_parent():
    plan = _optimize(0.70)
    selected = {item.artifact_id: item.action for item in plan.selected_options}
    assert selected["parent"] == RecoveryAction.PRESERVE
    assert plan.predicted_task_success_probability == pytest.approx(0.9)
    assert plan.predicted_all_artifact_success_probability == pytest.approx(0.9)


def test_recomputing_parent_and_child_meets_higher_reliability_target():
    plan = _optimize(1.0)
    selected = {item.artifact_id: item.action for item in plan.selected_options}
    assert selected == {
        "parent": RecoveryAction.RECOMPUTE,
        "child": RecoveryAction.RECOMPUTE,
    }
    assert plan.expected_cost == pytest.approx(2.0)
    assert plan.predicted_task_success_probability == pytest.approx(1.0)


def test_required_task_and_all_artifact_reliability_are_separate():
    problem = RecoveryProblem(
        artifact_ids=("parent", "child"),
        options=tuple(
            item for item in _problem().options
            if item.option_id != "parent:preserve"
        ),
    )
    plan = PosteriorTransitionRecoveryOptimizer().optimize(
        _assessment(),
        problem,
        semantic_dependency_pairs=(("parent", "child"),),
        required_artifact_ids=("parent",),
        target_reliability=0.7,
    )
    assert plan.predicted_task_success_probability == pytest.approx(1.0)
    assert plan.predicted_all_artifact_success_probability == pytest.approx(0.6)


def test_optimizer_rejects_target_that_no_candidate_plan_can_meet():
    # Remove recomputation from the parent; an invalid parent state remains.
    problem = RecoveryProblem(
        artifact_ids=("parent", "child"),
        options=tuple(
            item for item in _problem().options
            if item.option_id != "parent:recompute"
        ),
    )
    with pytest.raises(ValueError, match="No action plan meets"):
        PosteriorTransitionRecoveryOptimizer().optimize(
            _assessment(),
            problem,
            semantic_dependency_pairs=(("parent", "child"),),
            required_artifact_ids=("child",),
            target_reliability=1.0,
        )


def test_optimizer_normalizes_tiny_posterior_mass_rounding_error():
    assessment = _assessment()
    states = list(assessment.joint_states)
    last = states[-1]
    states[-1] = replace(last, probability=last.probability + 5e-13)
    rounded_assessment = replace(assessment, joint_states=tuple(states))

    plan = PosteriorTransitionRecoveryOptimizer().optimize(
        rounded_assessment,
        _problem(),
        semantic_dependency_pairs=(("parent", "child"),),
        required_artifact_ids=("parent", "child"),
        target_reliability=1.0,
    )

    assert plan.predicted_task_success_probability == 1.0
    assert 0.0 <= plan.predicted_task_success_probability <= 1.0
    assert 0.0 <= plan.predicted_all_artifact_success_probability <= 1.0


def test_optimizer_enforces_candidate_space_limit_and_dag():
    with pytest.raises(ValueError, match="Candidate space"):
        PosteriorTransitionRecoveryOptimizer().optimize(
            _assessment(),
            _problem(),
            semantic_dependency_pairs=(("parent", "child"),),
            required_artifact_ids=("child",),
            target_reliability=0.7,
            max_combinations=3,
        )
    with pytest.raises(ValueError, match="acyclic"):
        PosteriorTransitionRecoveryOptimizer().optimize(
            _assessment(),
            _problem(),
            semantic_dependency_pairs=(("parent", "child"), ("child", "parent")),
            required_artifact_ids=("child",),
            target_reliability=0.7,
        )



def test_objective_scope_defaults_to_required_task_for_backward_compatibility():
    plan = _optimize(0.90)
    assert plan.objective_artifact_ids == ("child",)
    assert plan.predicted_objective_success_probability == pytest.approx(
        plan.predicted_task_success_probability
    )
    assert plan.objective_reliability_margin == pytest.approx(
        plan.reliability_margin
    )


def test_optimizer_enforces_declared_objective_scope_separately_from_task():
    plan = PosteriorTransitionRecoveryOptimizer().optimize(
        _assessment(),
        _problem(),
        semantic_dependency_pairs=(("parent", "child"),),
        required_artifact_ids=("child",),
        objective_artifact_ids=("parent",),
        target_reliability=0.95,
    )
    selected = {item.artifact_id: item.action for item in plan.selected_options}
    assert selected == {
        "parent": RecoveryAction.RECOMPUTE,
        "child": RecoveryAction.PRESERVE,
    }
    assert plan.objective_artifact_ids == ("parent",)
    assert plan.predicted_objective_success_probability == pytest.approx(1.0)
    assert plan.predicted_task_success_probability == pytest.approx(0.6)
    assert plan.predicted_all_artifact_success_probability == pytest.approx(0.6)
    assert plan.objective_reliability_margin == pytest.approx(0.05)


def test_optimizer_can_enforce_full_artifact_objective_scope():
    plan = PosteriorTransitionRecoveryOptimizer().optimize(
        _assessment(),
        _problem(),
        semantic_dependency_pairs=(("parent", "child"),),
        required_artifact_ids=("child",),
        objective_artifact_ids=("parent", "child"),
        target_reliability=0.90,
    )
    selected = {item.artifact_id: item.action for item in plan.selected_options}
    assert selected == {
        "parent": RecoveryAction.PRESERVE,
        "child": RecoveryAction.RECOMPUTE,
    }
    assert plan.predicted_task_success_probability == pytest.approx(0.9)
    assert plan.predicted_objective_success_probability == pytest.approx(0.9)
    assert plan.predicted_all_artifact_success_probability == pytest.approx(0.9)


@pytest.mark.parametrize(
    "objective_artifact_ids",
    [
        (),
        ("parent", "parent"),
        ("unknown",),
    ],
)
def test_optimizer_rejects_invalid_objective_scope(objective_artifact_ids):
    with pytest.raises(ValueError, match="Objective artifact IDs"):
        PosteriorTransitionRecoveryOptimizer().optimize(
            _assessment(),
            _problem(),
            semantic_dependency_pairs=(("parent", "child"),),
            required_artifact_ids=("child",),
            objective_artifact_ids=objective_artifact_ids,
            target_reliability=0.90,
        )



def test_optimizer_enforces_all_artifact_completeness_independently():
    plan = PosteriorTransitionRecoveryOptimizer().optimize(
        _assessment(),
        _problem(),
        semantic_dependency_pairs=(("parent", "child"),),
        required_artifact_ids=("child",),
        target_reliability=0.70,
        minimum_all_artifact_reliability=0.95,
    )
    selected = {item.artifact_id: item.action for item in plan.selected_options}
    assert selected == {
        "parent": RecoveryAction.RECOMPUTE,
        "child": RecoveryAction.RECOMPUTE,
    }
    assert plan.predicted_objective_success_probability >= 0.70
    assert plan.predicted_all_artifact_success_probability >= 0.95
    assert plan.minimum_all_artifact_reliability == pytest.approx(0.95)
    assert plan.all_artifact_reliability_margin >= -1e-12
    assert plan.joint_reliability_feasible_combinations > 0
    assert plan.completeness_feasible_combinations >= plan.joint_reliability_feasible_combinations


def test_optimizer_rejects_infeasible_completeness_target():
    problem = RecoveryProblem(
        artifact_ids=("parent", "child"),
        options=tuple(
            item for item in _problem().options
            if item.option_id != "parent:recompute"
        ),
    )
    with pytest.raises(ValueError, match="all-artifact reliability target"):
        PosteriorTransitionRecoveryOptimizer().optimize(
            _assessment(),
            problem,
            semantic_dependency_pairs=(("parent", "child"),),
            required_artifact_ids=("child",),
            target_reliability=0.70,
            minimum_all_artifact_reliability=0.95,
        )


@pytest.mark.parametrize("target", [-0.01, 1.01, float("nan"), float("inf"), True])
def test_optimizer_rejects_invalid_completeness_target(target):
    with pytest.raises(ValueError, match="minimum_all_artifact_reliability"):
        PosteriorTransitionRecoveryOptimizer().optimize(
            _assessment(),
            _problem(),
            semantic_dependency_pairs=(("parent", "child"),),
            required_artifact_ids=("child",),
            target_reliability=0.70,
            minimum_all_artifact_reliability=target,
        )


def test_zero_completeness_target_preserves_existing_optimizer_behavior():
    old_plan = _optimize(0.90)
    new_plan = PosteriorTransitionRecoveryOptimizer().optimize(
        _assessment(),
        _problem(),
        semantic_dependency_pairs=(("parent", "child"),),
        required_artifact_ids=("child",),
        target_reliability=0.90,
        minimum_all_artifact_reliability=0.0,
    )
    assert tuple(item.option_id for item in new_plan.selected_options) == tuple(
        item.option_id for item in old_plan.selected_options
    )
    assert new_plan.expected_cost == pytest.approx(old_plan.expected_cost)
