from __future__ import annotations

import pytest
from pydantic import ValidationError

from race.recovery.optimizer import (
    JointReliabilityModel,
    ReliabilityConstrainedRecoveryOptimizer,
    ReliabilityScenario,
)
from race.recovery.planner import (
    RecoveryAction,
    RecoveryActionOption,
    RecoveryInteraction,
    RecoveryProblem,
)


def option(option_id, artifact_id, action, cost, **kwargs):
    return RecoveryActionOption(
        option_id=option_id,
        artifact_id=artifact_id,
        action=action,
        direct_cost=cost,
        residual_failure_probability=0.0,
        failure_impact_cost=0.0,
        **kwargs,
    )


def model(*scenarios):
    return JointReliabilityModel(model_version="test-joint-outcomes-v1", scenarios=scenarios)


def test_optimizer_selects_lowest_cost_plan_meeting_reliability_target():
    problem = RecoveryProblem(
        artifact_ids=("a", "b"),
        options=(
            option("a-keep", "a", RecoveryAction.PRESERVE, 0),
            option("a-fix", "a", RecoveryAction.RECOMPUTE, 2),
            option("b-keep", "b", RecoveryAction.PRESERVE, 0),
            option("b-fix", "b", RecoveryAction.RECOMPUTE, 2),
        ),
    )
    reliability = model(
        ReliabilityScenario(
            scenario_id="ordinary", probability=0.7,
            successful_option_ids=("a-keep", "b-keep", "a-fix", "b-fix"),
        ),
        ReliabilityScenario(
            scenario_id="recovery-needed", probability=0.2,
            successful_option_ids=("a-fix", "b-fix"),
        ),
        ReliabilityScenario(scenario_id="systemic-failure", probability=0.1),
    )
    result = ReliabilityConstrainedRecoveryOptimizer().optimize(
        problem, reliability, target_reliability=0.85
    )
    assert {item.option_id for item in result.selected_options} == {"a-fix", "b-fix"}
    assert result.estimated_task_success_probability == pytest.approx(0.9)
    assert result.expected_cost == pytest.approx(4.0)
    assert result.reliability_margin == pytest.approx(0.05)


def test_optimizer_can_choose_preservation_when_target_allows_it():
    problem = RecoveryProblem(
        artifact_ids=("a",),
        options=(
            option("a-keep", "a", RecoveryAction.PRESERVE, 0),
            option("a-fix", "a", RecoveryAction.RECOMPUTE, 5),
        ),
    )
    reliability = model(
        ReliabilityScenario(
            scenario_id="normal", probability=0.96,
            successful_option_ids=("a-keep", "a-fix"),
        ),
        ReliabilityScenario(scenario_id="failure", probability=0.04),
    )
    result = ReliabilityConstrainedRecoveryOptimizer().optimize(
        problem, reliability, target_reliability=0.95
    )
    assert result.selected_options[0].option_id == "a-keep"
    assert result.estimated_task_success_probability == pytest.approx(0.96)


def test_joint_scenarios_capture_correlated_outcomes_without_multiplying_marginals():
    problem = RecoveryProblem(
        artifact_ids=("a", "b"),
        options=(
            option("a-action", "a", RecoveryAction.PRESERVE, 0),
            option("b-action", "b", RecoveryAction.PRESERVE, 0),
        ),
    )
    reliability = model(
        ReliabilityScenario(
            scenario_id="shared-success", probability=0.8,
            successful_option_ids=("a-action", "b-action"),
        ),
        ReliabilityScenario(scenario_id="shared-failure", probability=0.2),
    )
    result = ReliabilityConstrainedRecoveryOptimizer().optimize(
        problem, reliability, target_reliability=0.8
    )
    assert result.estimated_task_success_probability == pytest.approx(0.8)
    assert result.calibrated is False


def test_optimizer_respects_required_options_and_incompatibilities():
    problem = RecoveryProblem(
        artifact_ids=("a", "b"),
        options=(
            option("a-recompute", "a", RecoveryAction.RECOMPUTE, 1,
                   requires_option_ids=("b-verify",)),
            option("a-preserve", "a", RecoveryAction.PRESERVE, 0),
            option("b-verify", "b", RecoveryAction.VERIFY, 1),
            option("b-preserve", "b", RecoveryAction.PRESERVE, 0),
        ),
        interactions=(
            RecoveryInteraction(
                option_a="a-recompute", option_b="b-preserve", compatible=False
            ),
        ),
    )
    reliability = model(
        ReliabilityScenario(
            scenario_id="works", probability=1.0,
            successful_option_ids=("a-recompute", "b-verify"),
        ),
    )
    result = ReliabilityConstrainedRecoveryOptimizer().optimize(
        problem, reliability, target_reliability=1.0
    )
    assert {item.option_id for item in result.selected_options} == {
        "a-recompute", "b-verify"
    }


def test_interaction_cost_is_included_in_constrained_objective():
    problem = RecoveryProblem(
        artifact_ids=("a", "b"),
        options=(
            option("a-one", "a", RecoveryAction.PRESERVE, 1),
            option("a-two", "a", RecoveryAction.RECOMPUTE, 2),
            option("b-one", "b", RecoveryAction.PRESERVE, 1),
            option("b-two", "b", RecoveryAction.RECOMPUTE, 2),
        ),
        interactions=(
            RecoveryInteraction(
                option_a="a-one", option_b="b-one", additional_cost=10
            ),
        ),
    )
    reliability = model(
        ReliabilityScenario(
            scenario_id="all-work", probability=1.0,
            successful_option_ids=("a-one", "a-two", "b-one", "b-two"),
        ),
    )
    result = ReliabilityConstrainedRecoveryOptimizer().optimize(
        problem, reliability, target_reliability=1.0
    )
    assert {item.option_id for item in result.selected_options} == {"a-one", "b-two"}
    assert result.expected_cost == pytest.approx(3.0)


def test_no_plan_meets_target_reports_maximum_candidate_reliability():
    problem = RecoveryProblem(
        artifact_ids=("a",),
        options=(option("a-only", "a", RecoveryAction.PRESERVE, 0),),
    )
    reliability = model(
        ReliabilityScenario(
            scenario_id="success", probability=0.7,
            successful_option_ids=("a-only",),
        ),
        ReliabilityScenario(scenario_id="failure", probability=0.3),
    )
    with pytest.raises(ValueError, match="maximum candidate reliability was 0.700000"):
        ReliabilityConstrainedRecoveryOptimizer().optimize(
            problem, reliability, target_reliability=0.9
        )


def test_scenario_probabilities_must_sum_to_one():
    with pytest.raises(ValidationError, match="must sum to 1"):
        model(
            ReliabilityScenario(
                scenario_id="partial", probability=0.8,
                successful_option_ids=("a",),
            ),
        )


def test_scenario_ids_and_successful_option_ids_must_be_unique():
    with pytest.raises(ValidationError, match="scenario IDs must be unique"):
        model(
            ReliabilityScenario(scenario_id="same", probability=0.5),
            ReliabilityScenario(scenario_id="same", probability=0.5),
        )
    with pytest.raises(ValidationError, match="option IDs must be unique"):
        ReliabilityScenario(
            scenario_id="duplicate", probability=1.0,
            successful_option_ids=("a", "a"),
        )


def test_unknown_option_in_joint_scenario_is_rejected():
    problem = RecoveryProblem(
        artifact_ids=("a",),
        options=(option("a-only", "a", RecoveryAction.PRESERVE, 0),),
    )
    reliability = model(
        ReliabilityScenario(
            scenario_id="bad", probability=1.0,
            successful_option_ids=("not-an-option",),
        ),
    )
    with pytest.raises(ValueError, match="references unknown options"):
        ReliabilityConstrainedRecoveryOptimizer().optimize(
            problem, reliability, target_reliability=0.9
        )


def test_search_space_limit_is_enforced():
    problem = RecoveryProblem(
        artifact_ids=("a",),
        options=(
            option("a-one", "a", RecoveryAction.PRESERVE, 0),
            option("a-two", "a", RecoveryAction.VERIFY, 1),
        ),
    )
    reliability = model(
        ReliabilityScenario(
            scenario_id="all", probability=1.0,
            successful_option_ids=("a-one", "a-two"),
        ),
    )
    with pytest.raises(ValueError, match="limit is 1"):
        ReliabilityConstrainedRecoveryOptimizer().optimize(
            problem, reliability, target_reliability=1.0, max_combinations=1
        )


def test_reliability_target_and_calibration_status_are_explicit():
    problem = RecoveryProblem(
        artifact_ids=("a",),
        options=(option("a-only", "a", RecoveryAction.PRESERVE, 0),),
    )
    reliability = model(
        ReliabilityScenario(
            scenario_id="all", probability=1.0,
            successful_option_ids=("a-only",),
        ),
    )
    result = ReliabilityConstrainedRecoveryOptimizer().optimize(
        problem, reliability, target_reliability=0.99
    )
    assert result.target_reliability == pytest.approx(0.99)
    assert result.reliability_margin == pytest.approx(0.01)
    assert result.calibrated is False


@pytest.mark.parametrize("target", [0.0, -0.1, 1.1])
def test_invalid_reliability_targets_are_rejected(target):
    problem = RecoveryProblem(
        artifact_ids=("a",),
        options=(option("a-only", "a", RecoveryAction.PRESERVE, 0),),
    )
    reliability = model(
        ReliabilityScenario(
            scenario_id="all", probability=1.0,
            successful_option_ids=("a-only",),
        ),
    )
    with pytest.raises(ValueError, match="target_reliability"):
        ReliabilityConstrainedRecoveryOptimizer().optimize(
            problem, reliability, target_reliability=target
        )
