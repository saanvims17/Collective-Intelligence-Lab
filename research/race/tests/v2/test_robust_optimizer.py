"""Mathematical and contract tests for the M6.5 robust optimizer."""

from itertools import product

import pytest

from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets
from race.v2.optimizer import OptimizationStatus
from race.v2.robust_optimizer import (
    all_artifact_reliability,
    build_m65_transition_inputs,
    optimize_robust_recovery,
)
from race.v2.robust_parameters import (
    RobustParameterPoint,
    build_ambiguity_set,
)
from race.v2.transition_engine import (
    DependencyGraph,
    RecoveryAction,
    RecoveryPlan,
    exact_transition,
)


@pytest.fixture
def parameters():
    return RobustParameterPoint(
        q=0.85,
        mu=0.90,
        rho_a_healthy=0.99,
        rho_a_degraded=0.20,
        rho_b_healthy=0.99,
        rho_b_degraded=0.20,
        rho_c_healthy=0.99,
        rho_c_degraded=0.20,
    )


@pytest.fixture
def graph():
    return DependencyGraph(
        {
            "A": (),
            "B": ("A",),
            "C": ("B",),
        }
    )


@pytest.fixture
def costs():
    return RecoveryCostModel(
        preserve_costs={"A": 0.0, "B": 0.0, "C": 0.0},
        recompute_costs={"A": 1.5, "B": 1.0, "C": 0.7},
    )


def test_closed_form_matches_exact_transition_for_all_eight_plans(parameters, graph):
    initial, context, reliability = build_m65_transition_inputs(parameters)

    for actions in product(
        (RecoveryAction.PRESERVE, RecoveryAction.RECOMPUTE),
        repeat=3,
    ):
        plan = RecoveryPlan(dict(zip(("A", "B", "C"), actions)))
        final_belief = exact_transition(
            initial, context, graph, plan, reliability
        )
        simulator_probability = final_belief.probability_all_valid()
        analytical_probability = all_artifact_reliability(plan, parameters)

        assert analytical_probability == pytest.approx(
            simulator_probability,
            abs=1e-12,
        )


@pytest.mark.parametrize("q", [0.80, 0.83, 0.85, 0.90])
@pytest.mark.parametrize("mu", [0.0, 0.37, 0.90, 1.0])
def test_closed_form_matches_transition_at_parameter_boundaries(q, mu, graph):
    point = RobustParameterPoint(
        q=q,
        mu=mu,
        rho_a_healthy=0.99,
        rho_a_degraded=0.20,
        rho_b_healthy=0.97,
        rho_b_degraded=0.15,
        rho_c_healthy=0.95,
        rho_c_degraded=0.25,
    )
    initial, context, reliability = build_m65_transition_inputs(point)

    for actions in product(
        (RecoveryAction.PRESERVE, RecoveryAction.RECOMPUTE),
        repeat=3,
    ):
        plan = RecoveryPlan(dict(zip(("A", "B", "C"), actions)))
        final = exact_transition(initial, context, graph, plan, reliability)
        assert all_artifact_reliability(plan, point) == pytest.approx(
            final.probability_all_valid(),
            abs=1e-12,
        )


@pytest.mark.parametrize("q", [0.80, 0.90])
@pytest.mark.parametrize("mu", [0.0, 1.0])
@pytest.mark.parametrize("rho", [0.0, 1.0])
def test_closed_form_matches_transition_at_probability_boundaries(
    q, mu, rho, graph
):
    point = RobustParameterPoint(
        q=q,
        mu=mu,
        rho_a_healthy=rho,
        rho_a_degraded=rho,
        rho_b_healthy=rho,
        rho_b_degraded=rho,
        rho_c_healthy=rho,
        rho_c_degraded=rho,
    )
    initial, context, reliability = build_m65_transition_inputs(point)

    for actions in product(
        (RecoveryAction.PRESERVE, RecoveryAction.RECOMPUTE),
        repeat=3,
    ):
        plan = RecoveryPlan(dict(zip(("A", "B", "C"), actions)))
        final = exact_transition(initial, context, graph, plan, reliability)
        assert all_artifact_reliability(plan, point) == pytest.approx(
            final.probability_all_valid(),
            abs=1e-12,
        )


def test_robust_optimizer_enumerates_all_plans_and_vertices(
    parameters, graph, costs
):
    ambiguity = build_ambiguity_set(parameters)
    result = optimize_robust_recovery(
        ambiguity,
        graph,
        cost_model=costs,
        targets=ReliabilityTargets(all_artifacts=0.80),
    )

    assert result.plans_evaluated == 8
    assert result.vertices_per_plan == 256
    assert result.vertex_evaluations == 2048


def test_robust_optimizer_selects_minimum_cost_robust_feasible_plan(
    parameters, graph, costs
):
    ambiguity = build_ambiguity_set(parameters)
    result = optimize_robust_recovery(
        ambiguity,
        graph,
        cost_model=costs,
        targets=ReliabilityTargets(all_artifacts=0.80),
    )

    assert result.status is OptimizationStatus.OPTIMAL
    assert result.selected_plan is not None
    assert all(
        result.selected_plan.actions[item] is RecoveryAction.RECOMPUTE
        for item in ("A", "B", "C")
    )
    assert result.worst_case_all_artifact_reliability >= 0.80
    assert result.direct_action_cost == pytest.approx(3.2)
    assert result.feasible_plan_count >= 1


def test_robust_optimizer_reports_explicit_infeasibility(
    parameters, graph, costs
):
    result = optimize_robust_recovery(
        build_ambiguity_set(parameters),
        graph,
        cost_model=costs,
        targets=ReliabilityTargets(all_artifacts=0.99),
    )

    assert result.status is OptimizationStatus.INFEASIBLE
    assert result.selected_plan is None
    assert result.worst_case_all_artifact_reliability is None
    assert result.feasible_plan_count == 0
    assert result.plans_evaluated == 8


def test_robust_action_budget_is_enforced(parameters, graph, costs):
    result = optimize_robust_recovery(
        build_ambiguity_set(parameters),
        graph,
        cost_model=costs,
        targets=ReliabilityTargets(
            all_artifacts=0.80,
            action_budget=3.0,
        ),
    )

    assert result.status is OptimizationStatus.INFEASIBLE


def test_robust_optimizer_rejects_non_m65_dependency_graph(costs):
    graph = DependencyGraph(
        {"A": (), "B": (), "C": ("A", "B")}
    )
    with pytest.raises(ValueError, match="dependency chain"):
        optimize_robust_recovery(
            build_ambiguity_set(
                RobustParameterPoint(
                    q=0.85,
                    mu=0.90,
                    rho_a_healthy=0.99,
                    rho_a_degraded=0.20,
                    rho_b_healthy=0.99,
                    rho_b_degraded=0.20,
                    rho_c_healthy=0.99,
                    rho_c_degraded=0.20,
                )
            ),
            graph,
            cost_model=costs,
            targets=ReliabilityTargets(all_artifacts=0.80),
        )


def test_robust_optimizer_requires_all_artifact_target(parameters, graph, costs):
    with pytest.raises(ValueError, match="all_artifact"):
        optimize_robust_recovery(
            build_ambiguity_set(parameters),
            graph,
            cost_model=costs,
            targets=ReliabilityTargets(task=0.90),
        )


def test_robust_optimizer_rejects_other_reliability_targets(
    parameters, graph, costs
):
    with pytest.raises(ValueError, match="task/critical"):
        optimize_robust_recovery(
            build_ambiguity_set(parameters),
            graph,
            cost_model=costs,
            targets=ReliabilityTargets(
                task=0.90,
                all_artifacts=0.80,
            ),
        )


def test_robust_optimizer_rejects_insufficient_enumeration_guard(
    parameters, graph, costs
):
    with pytest.raises(ValueError, match="exceeding max_plans"):
        optimize_robust_recovery(
            build_ambiguity_set(parameters),
            graph,
            cost_model=costs,
            targets=ReliabilityTargets(all_artifacts=0.80),
            max_plans=7,
        )


def test_worst_case_value_equals_minimum_over_all_vertices(
    parameters, graph, costs
):
    ambiguity = build_ambiguity_set(parameters)
    result = optimize_robust_recovery(
        ambiguity,
        graph,
        cost_model=costs,
        targets=ReliabilityTargets(all_artifacts=0.80),
    )

    assert result.selected_plan is not None
    exact_minimum = min(
        all_artifact_reliability(result.selected_plan, vertex)
        for vertex in ambiguity.vertices()
    )
    assert result.worst_case_all_artifact_reliability == pytest.approx(
        exact_minimum
    )
    assert result.worst_case_parameters in ambiguity.vertices()
    assert all_artifact_reliability(
        result.selected_plan,
        result.worst_case_parameters,
    ) == pytest.approx(exact_minimum)
