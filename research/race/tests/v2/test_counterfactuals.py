"""Analytical contract tests for the CF-01 to CF-08 scenario generator."""

import pytest

from race.v2.counterfactuals import (
    COUNTERFACTUAL_SCENARIO_IDS,
    build_counterfactual_scenarios,
)
from race.v2.evaluation import evaluate_recovery
from race.v2.optimizer import OptimizationStatus, optimize_recovery
from race.v2.transition_engine import (
    RecoveryAction,
    RecoveryPlan,
    exact_transition,
)


def _by_id():
    return {
        scenario.scenario_id: scenario
        for scenario in build_counterfactual_scenarios()
    }


def _optimize(scenario, *, independent=False):
    from race.v2.baselines import optimize_independent_integrity_approximation

    optimizer = (
        optimize_independent_integrity_approximation
        if independent
        else optimize_recovery
    )
    return optimizer(
        scenario.observed_belief,
        scenario.execution_context,
        scenario.graph,
        scenario.recompute_reliability,
        task_artifact_id=scenario.task_artifact_id,
        critical_artifact_ids=scenario.critical_artifact_ids,
        cost_model=scenario.cost_model,
        targets=scenario.targets,
    )


def test_generator_returns_all_documented_counterfactuals_and_variants():
    scenarios = build_counterfactual_scenarios()
    assert tuple(item.scenario_id for item in scenarios) == COUNTERFACTUAL_SCENARIO_IDS
    assert len(scenarios) == 10
    assert len({item.group_id for item in scenarios}) == 8

    # CF-04 intentionally models hidden corruption: the policy-visible belief
    # differs from the evaluator-only reference. Other scenarios use matched
    # observed/reference beliefs so their counterfactual isolates its stated
    # variable rather than introducing an additional belief-misspecification.
    for item in scenarios:
        if item.scenario_id == "CF-04-upstream-corruption":
            assert item.reference_belief != item.observed_belief
        else:
            assert item.reference_belief == item.observed_belief


def test_cf01_preserves_valid_artifact_and_cf02_repairs_invalid_artifact():
    scenarios = _by_id()
    cf01 = _optimize(scenarios["CF-01-preserve-valid"])
    cf02 = _optimize(scenarios["CF-02-repair-invalid"])

    assert cf01.status is OptimizationStatus.OPTIMAL
    assert cf01.selected_plan.actions["final"] is RecoveryAction.PRESERVE
    assert cf01.evaluation.task_reliability == pytest.approx(0.99)

    assert cf02.status is OptimizationStatus.OPTIMAL
    assert cf02.selected_plan.actions["final"] is RecoveryAction.RECOMPUTE
    assert cf02.evaluation.task_reliability == pytest.approx(0.99)


def test_cf03_shared_context_matches_analytic_joint_recovery_probabilities():
    scenario = _by_id()["CF-03-correlated-recovery"]
    plan = RecoveryPlan({
        "A": RecoveryAction.RECOMPUTE,
        "B": RecoveryAction.RECOMPUTE,
    })
    final = exact_transition(
        scenario.observed_belief,
        scenario.execution_context,
        scenario.graph,
        plan,
        scenario.recompute_reliability,
    )
    assert final.probability_all_valid(("A", "B")) == pytest.approx(0.88309)
    assert final.state_probability((False, False)) == pytest.approx(0.08109)
    assert final.marginal_validity("A") == pytest.approx(0.901)
    assert final.marginal_validity("B") == pytest.approx(0.901)


def test_cf04_preserves_documented_upstream_conditional_probabilities():
    scenario = _by_id()["CF-04-upstream-corruption"]
    observed = scenario.observed_belief
    reference = scenario.reference_belief

    # The policy's belief is deliberately overconfident about upstream integrity.
    assert observed.marginal_validity("E") == pytest.approx(0.95)
    assert observed.marginal_validity("F") == pytest.approx(0.9425)
    assert reference.marginal_validity("E") == pytest.approx(0.8)

    p_e_valid = reference.marginal_validity("E")
    p_p_valid = reference.marginal_validity("P")
    p_p_and_e = reference.state_probability((True, True, True)) + reference.state_probability(
        (True, True, False)
    )
    assert p_e_valid == pytest.approx(0.8)
    assert p_p_and_e / p_e_valid == pytest.approx(0.99)
    assert (p_p_valid - p_p_and_e) / (1.0 - p_e_valid) == pytest.approx(0.05)
    assert reference.marginal_validity("F") == pytest.approx(0.802)


def test_cf05_distinguishes_task_success_from_all_artifact_completeness():
    scenarios = _by_id()
    task_only = _optimize(scenarios["CF-05-task-only"])
    complete = _optimize(scenarios["CF-05-completeness"])

    assert task_only.selected_plan.actions["L"] is RecoveryAction.PRESERVE
    assert task_only.evaluation.task_reliability == pytest.approx(1.0)
    assert task_only.evaluation.all_artifact_reliability == pytest.approx(0.0)

    assert complete.selected_plan.actions["L"] is RecoveryAction.RECOMPUTE
    assert complete.evaluation.all_artifact_reliability == pytest.approx(1.0)


def test_cf06_meets_exact_action_budget_and_cf07_is_explicitly_infeasible():
    scenarios = _by_id()
    cf06 = _optimize(scenarios["CF-06-budget"])
    cf07 = _optimize(scenarios["CF-07-infeasible"])

    assert cf06.status is OptimizationStatus.OPTIMAL
    assert cf06.selected_plan.actions["final"] is RecoveryAction.RECOMPUTE
    assert cf06.evaluation.direct_action_cost == pytest.approx(1.0)
    assert cf06.evaluation.budget_met is True

    assert cf07.status is OptimizationStatus.INFEASIBLE
    assert cf07.selected_plan is None
    assert cf07.evaluation is None


def test_cf08_same_marginals_have_different_joint_completeness_and_decisions():
    scenarios = _by_id()
    correlated = scenarios["CF-08-correlated-belief"]
    independent = scenarios["CF-08-independent-belief"]

    for artifact_id in ("A", "B"):
        assert correlated.observed_belief.marginal_validity(artifact_id) == pytest.approx(0.9)
        assert independent.observed_belief.marginal_validity(artifact_id) == pytest.approx(0.9)

    assert correlated.observed_belief.probability_all_valid() == pytest.approx(0.90)
    assert independent.observed_belief.probability_all_valid() == pytest.approx(0.81)

    correlated_result = _optimize(correlated)
    independent_result = _optimize(independent)
    factorized_result = _optimize(correlated, independent=True)

    assert correlated_result.status is OptimizationStatus.OPTIMAL
    assert correlated_result.evaluation.direct_action_cost == pytest.approx(0.0)
    assert all(
        action is RecoveryAction.PRESERVE
        for action in correlated_result.selected_plan.actions.values()
    )

    assert independent_result.status is OptimizationStatus.OPTIMAL
    assert independent_result.evaluation.direct_action_cost == pytest.approx(1.0)
    assert independent_result.evaluation.all_artifact_reliability >= 0.85

    assert factorized_result.status is OptimizationStatus.OPTIMAL
    assert factorized_result.evaluation.direct_action_cost == pytest.approx(1.0)


def test_generated_scenario_evaluation_uses_each_scenario_target_contract():
    scenario = _by_id()["CF-06-budget"]
    plan = RecoveryPlan({
        "final": RecoveryAction.RECOMPUTE,
    })
    final = exact_transition(
        scenario.observed_belief,
        scenario.execution_context,
        scenario.graph,
        plan,
        scenario.recompute_reliability,
    )
    evaluation = evaluate_recovery(
        final,
        plan,
        task_artifact_id=scenario.task_artifact_id,
        critical_artifact_ids=scenario.critical_artifact_ids,
        cost_model=scenario.cost_model,
        targets=scenario.targets,
    )
    assert evaluation.feasible is True
