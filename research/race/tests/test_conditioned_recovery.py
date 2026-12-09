from __future__ import annotations

import pytest
from pydantic import ValidationError

from race.recovery import RecoveryAction, RecoveryActionOption, RecoveryProblem
from race.recovery.conditioned import (
    ConditionedOptionSuccessRule,
    ConditionedRecoveryReliabilityAdapter,
    optimize_conditioned_recovery,
)
from race.validity import (
    ArtifactObservationBatch,
    ArtifactValidityInput,
    ConditionalFailureRow,
    ConditionalFailureTable,
    DependencyConditionedEvidenceEstimator,
)


def _table(artifact_id, parent_id):
    return ConditionalFailureTable(
        artifact_id=artifact_id,
        parent_artifact_ids=(parent_id,),
        rows=(
            ConditionalFailureRow(parent_invalid_ids=(), probability_invalid=0.0),
            ConditionalFailureRow(parent_invalid_ids=(parent_id,), probability_invalid=1.0),
        ),
    )


def _assessment():
    batch = ArtifactObservationBatch(
        task_id="joint-recovery",
        artifacts=(
            ArtifactValidityInput(artifact_id="shared-cause", prior_probability_valid=0.7),
            ArtifactValidityInput(
                artifact_id="left", dependency_artifact_ids=("shared-cause",),
            ),
            ArtifactValidityInput(
                artifact_id="right", dependency_artifact_ids=("shared-cause",),
            ),
        ),
    )
    return DependencyConditionedEvidenceEstimator().assess(
        batch=batch,
        conditional_tables=(
            _table("left", "shared-cause"),
            _table("right", "shared-cause"),
        ),
    )


def _problem():
    options = []
    for artifact_id in ("left", "right"):
        options.extend((
            RecoveryActionOption(
                option_id=f"{artifact_id}:preserve",
                artifact_id=artifact_id,
                action=RecoveryAction.PRESERVE,
                direct_cost=0.0,
                residual_failure_probability=0.3,
                failure_impact_cost=10.0,
            ),
            RecoveryActionOption(
                option_id=f"{artifact_id}:recompute",
                artifact_id=artifact_id,
                action=RecoveryAction.RECOMPUTE,
                direct_cost=1.0,
                residual_failure_probability=0.05,
                failure_impact_cost=10.0,
            ),
        ))
    return RecoveryProblem(artifact_ids=("left", "right"), options=tuple(options))


def _rules():
    assessment = _assessment()
    states = [tuple(state.invalid_artifact_ids) for state in assessment.joint_states]
    left_valid = tuple(state for state in states if "left" not in state)
    right_valid = tuple(state for state in states if "right" not in state)
    return (
        ConditionedOptionSuccessRule(option_id="left:preserve", successful_invalid_states=left_valid),
        ConditionedOptionSuccessRule(option_id="right:preserve", successful_invalid_states=right_valid),
        ConditionedOptionSuccessRule(option_id="left:recompute", successful_invalid_states=tuple(sorted(states))),
        ConditionedOptionSuccessRule(option_id="right:recompute", successful_invalid_states=tuple(sorted(states))),
    )


def test_conditioned_assessment_exposes_normalized_joint_states():
    result = _assessment()
    assert sum(item.probability for item in result.joint_states) == pytest.approx(1.0)
    by_state = {frozenset(item.invalid_artifact_ids): item.probability for item in result.joint_states}
    assert by_state[frozenset()] == pytest.approx(0.7)
    assert by_state[frozenset({"shared-cause", "left", "right"})] == pytest.approx(0.3)


def test_adapter_preserves_correlated_joint_posterior_not_marginal_product():
    assessment = _assessment()
    model = ConditionedRecoveryReliabilityAdapter().build_model(
        assessment, _problem(), _rules(),
    )
    preserve_ids = {"left:preserve", "right:preserve"}
    joint_success = sum(
        scenario.probability
        for scenario in model.scenarios
        if preserve_ids.issubset(set(scenario.successful_option_ids))
    )
    assert joint_success == pytest.approx(0.7)
    assert joint_success != pytest.approx(0.7 * 0.7)


def test_adapter_maps_each_posterior_state_to_explicit_option_outcomes():
    model = ConditionedRecoveryReliabilityAdapter().build_model(
        _assessment(), _problem(), _rules(),
    )
    assert len(model.scenarios) == 2
    clean = next(item for item in model.scenarios if item.scenario_id.endswith("00000"))
    failed = next(item for item in model.scenarios if item.scenario_id.endswith("00001"))
    assert set(clean.successful_option_ids) == {
        "left:preserve", "right:preserve", "left:recompute", "right:recompute",
    }
    assert set(failed.successful_option_ids) == {"left:recompute", "right:recompute"}


def test_optimizer_consumes_conditioned_posterior_and_returns_reliability_plan():
    plan = optimize_conditioned_recovery(
        _assessment(), _problem(), _rules(), target_reliability=0.7,
    )
    assert plan.estimated_task_success_probability == pytest.approx(1.0)
    assert {item.action for item in plan.selected_options} == {RecoveryAction.RECOMPUTE}
    assert plan.calibrated is False
    assert "conditioned-posterior-recovery-adapter" in plan.reliability_model_version


def test_optimizer_can_preserve_when_joint_posterior_meets_target():
    problem = _problem()
    # Give preservation zero expected-loss proxy and make recomputation costly.
    from pydantic import BaseModel
    options = tuple(
        item.model_copy(update={
            "direct_cost": 10.0 if item.action == RecoveryAction.RECOMPUTE else 0.0,
            "residual_failure_probability": 0.0,
        })
        for item in problem.options
    )
    problem = RecoveryProblem(artifact_ids=problem.artifact_ids, options=options)
    plan = optimize_conditioned_recovery(
        _assessment(), problem, _rules(), target_reliability=0.7,
    )
    assert {item.action for item in plan.selected_options} == {RecoveryAction.PRESERVE}
    assert plan.estimated_task_success_probability == pytest.approx(0.7)


def test_adapter_rejects_missing_or_extra_option_rules():
    adapter = ConditionedRecoveryReliabilityAdapter()
    with pytest.raises(ValueError, match="cover recovery options exactly"):
        adapter.build_model(_assessment(), _problem(), _rules()[:-1])
    extra = _rules() + (
        ConditionedOptionSuccessRule(option_id="unknown:option", successful_invalid_states=()),
    )
    with pytest.raises(ValueError, match="cover recovery options exactly"):
        adapter.build_model(_assessment(), _problem(), extra)


def test_adapter_rejects_success_rule_for_state_not_in_posterior():
    bad = list(_rules())
    bad[0] = ConditionedOptionSuccessRule(
        option_id="left:preserve",
        successful_invalid_states=(("left",),),
    )
    with pytest.raises(ValueError, match="absent from posterior"):
        ConditionedRecoveryReliabilityAdapter().build_model(
            _assessment(), _problem(), tuple(bad),
        )


def test_option_success_rule_rejects_duplicate_or_noncanonical_states():
    with pytest.raises(ValidationError, match="sorted"):
        ConditionedOptionSuccessRule(
            option_id="x", successful_invalid_states=(("z", "a"),),
        )
    with pytest.raises(ValidationError, match="unique"):
        ConditionedOptionSuccessRule(
            option_id="x", successful_invalid_states=(("a",), ("a",)),
        )


def test_adapter_rejects_duplicate_option_rules():
    rules = _rules()
    with pytest.raises(ValueError, match="exactly one success rule"):
        ConditionedRecoveryReliabilityAdapter().build_model(
            _assessment(), _problem(), rules + (rules[0],),
        )
