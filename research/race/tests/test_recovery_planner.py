from __future__ import annotations

import pytest
from pydantic import ValidationError

from race.recovery.planner import (
    RecoveryAction,
    RecoveryActionOption,
    RecoveryInteraction,
    RecoveryPlanner,
    RecoveryProblem,
)


def option(option_id, artifact_id, action, cost, residual, impact, **kwargs):
    return RecoveryActionOption(
        option_id=option_id,
        artifact_id=artifact_id,
        action=action,
        direct_cost=cost,
        residual_failure_probability=residual,
        failure_impact_cost=impact,
        **kwargs,
    )


def test_planner_selects_preserve_when_recomputation_cost_exceeds_risk():
    problem = RecoveryProblem(
        artifact_ids=("plan",),
        options=(
            option("plan-preserve", "plan", RecoveryAction.PRESERVE, 0, 0.1, 10),
            option("plan-recompute", "plan", RecoveryAction.RECOMPUTE, 5, 0.01, 10),
        ),
    )
    result = RecoveryPlanner().plan(problem)
    assert result.selected_options[0].option_id == "plan-preserve"
    assert result.total_expected_loss == pytest.approx(1.0)


def test_planner_recomputes_when_expected_loss_is_lower():
    problem = RecoveryProblem(
        artifact_ids=("code",),
        options=(
            option("code-preserve", "code", RecoveryAction.PRESERVE, 0, 0.8, 100),
            option("code-recompute", "code", RecoveryAction.RECOMPUTE, 4, 0.02, 100),
        ),
    )
    result = RecoveryPlanner().plan(problem)
    assert result.selected_options[0].action == RecoveryAction.RECOMPUTE
    assert result.total_expected_loss == pytest.approx(6.0)


def test_joint_interaction_cost_can_change_selected_plan():
    problem = RecoveryProblem(
        artifact_ids=("a", "b"),
        options=(
            option("a-keep", "a", RecoveryAction.PRESERVE, 0, 0.2, 10),
            option("a-fix", "a", RecoveryAction.RECOMPUTE, 1, 0, 10),
            option("b-keep", "b", RecoveryAction.PRESERVE, 0, 0.2, 10),
            option("b-fix", "b", RecoveryAction.RECOMPUTE, 1, 0, 10),
        ),
        interactions=(
            RecoveryInteraction(
                option_a="a-fix", option_b="b-fix", additional_cost=10
            ),
        ),
    )
    result = RecoveryPlanner().plan(problem)
    selected = {item.option_id for item in result.selected_options}
    assert selected == {"a-fix", "b-keep"}


def test_incompatible_actions_are_never_selected_together():
    problem = RecoveryProblem(
        artifact_ids=("a", "b"),
        options=(
            option("a-x", "a", RecoveryAction.ROLLBACK, 0, 0, 0),
            option("a-y", "a", RecoveryAction.PRESERVE, 0, 0, 0),
            option("b-x", "b", RecoveryAction.COMPENSATE, 0, 0, 0),
            option("b-y", "b", RecoveryAction.PRESERVE, 0, 0, 0),
        ),
        interactions=(
            RecoveryInteraction(option_a="a-x", option_b="b-x", compatible=False),
        ),
    )
    result = RecoveryPlanner().plan(problem)
    selected = {item.option_id for item in result.selected_options}
    assert not {"a-x", "b-x"}.issubset(selected)


def test_required_action_option_must_be_selected():
    problem = RecoveryProblem(
        artifact_ids=("a", "b"),
        options=(
            option(
                "a-recompute", "a", RecoveryAction.RECOMPUTE, 1, 0, 1,
                requires_option_ids=("b-verify",),
            ),
            option("a-preserve", "a", RecoveryAction.PRESERVE, 0, 0.5, 1),
            option("b-verify", "b", RecoveryAction.VERIFY, 2, 0.1, 1),
            option("b-preserve", "b", RecoveryAction.PRESERVE, 0, 0.5, 1),
        ),
    )
    result = RecoveryPlanner().plan(problem)
    selected = {item.option_id for item in result.selected_options}
    assert "a-recompute" not in selected or "b-verify" in selected


def test_ties_are_broken_deterministically_by_option_id():
    problem = RecoveryProblem(
        artifact_ids=("a",),
        options=(
            option("z-option", "a", RecoveryAction.PRESERVE, 1, 0, 0),
            option("a-option", "a", RecoveryAction.VERIFY, 1, 0, 0),
        ),
    )
    result = RecoveryPlanner().plan(problem)
    assert result.selected_options[0].option_id == "a-option"


def test_no_feasible_joint_plan_raises_clear_error():
    problem = RecoveryProblem(
        artifact_ids=("a", "b"),
        options=(
            option("a-only", "a", RecoveryAction.PRESERVE, 0, 0, 0,
                   requires_option_ids=("b-only",)),
            option("b-only", "b", RecoveryAction.PRESERVE, 0, 0, 0,
                   requires_option_ids=("a-only",),
                   conflicts_with_option_ids=("a-only",)),
        ),
    )
    with pytest.raises(ValueError, match="No feasible recovery plan"):
        RecoveryPlanner().plan(problem)


def test_search_space_limit_prevents_unbounded_enumeration():
    problem = RecoveryProblem(
        artifact_ids=("a", "b"),
        options=(
            option("a-1", "a", RecoveryAction.PRESERVE, 0, 0, 0),
            option("a-2", "a", RecoveryAction.VERIFY, 0, 0, 0),
            option("b-1", "b", RecoveryAction.PRESERVE, 0, 0, 0),
            option("b-2", "b", RecoveryAction.VERIFY, 0, 0, 0),
        ),
    )
    with pytest.raises(ValueError, match="limit is 3"):
        RecoveryPlanner().plan(problem, max_combinations=3)


def test_problem_rejects_unknown_option_references():
    with pytest.raises(ValidationError, match="unknown options"):
        RecoveryProblem(
            artifact_ids=("a",),
            options=(
                option("a-option", "a", RecoveryAction.PRESERVE, 0, 0, 0,
                       requires_option_ids=("missing",)),
            ),
        )


def test_every_artifact_must_have_at_least_one_option():
    with pytest.raises(ValidationError, match="needs at least one action option"):
        RecoveryProblem(
            artifact_ids=("a", "b"),
            options=(option("a-option", "a", RecoveryAction.PRESERVE, 0, 0, 0),),
        )


def test_recovery_plan_is_not_marked_calibrated():
    problem = RecoveryProblem(
        artifact_ids=("a",),
        options=(option("a-option", "a", RecoveryAction.PRESERVE, 0, 0.2, 10),),
    )
    result = RecoveryPlanner().plan(problem)
    assert result.calibrated is False
    assert result.optimal_within_candidate_set is True
