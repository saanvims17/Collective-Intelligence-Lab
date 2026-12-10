"""Exact sensitivity analysis for dependence in initial artifact integrity beliefs."""

from __future__ import annotations

import math
import statistics
from typing import Any, Iterable

from race.v2.baselines import independent_integrity_belief
from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets, evaluate_recovery
from race.v2.optimizer import OptimizationStatus, optimize_recovery
from race.v2.probability_models import (
    ExecutionContextState,
    JointIntegrityBelief,
    SharedExecutionContext,
)
from race.v2.transition_engine import (
    DependencyGraph,
    RecomputeReliability,
    exact_transition,
)


DEFAULT_JOINT_VALIDITY_VALUES = tuple(round(0.80 + 0.01 * i, 2) for i in range(11))
DEFAULT_COMPLETENESS_TARGETS = tuple(round(0.80 + 0.01 * i, 2) for i in range(16))


def joint_belief_from_marginals(
    marginal_a: float,
    marginal_b: float,
    joint_validity: float,
) -> JointIntegrityBelief:
    """Construct a binary joint belief from two marginals and P(A=1,B=1).

    The Fréchet bounds are enforced:
    max(0, pA+pB-1) <= P(A=1,B=1) <= min(pA,pB).
    State order is (A, B).
    """
    values = (marginal_a, marginal_b, joint_validity)
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in values):
        raise TypeError("marginals and joint_validity must be real numbers")
    p_a, p_b, q = (float(value) for value in values)
    if any(not math.isfinite(value) or not 0.0 <= value <= 1.0 for value in (p_a, p_b, q)):
        raise ValueError("marginals and joint_validity must be finite probabilities")
    lower = max(0.0, p_a + p_b - 1.0)
    upper = min(p_a, p_b)
    if q < lower - 1e-12 or q > upper + 1e-12:
        raise ValueError(f"joint_validity must satisfy Frechet bounds [{lower}, {upper}]")
    probabilities = {
        (True, True): q,
        (True, False): p_a - q,
        (False, True): p_b - q,
        (False, False): 1.0 - p_a - p_b + q,
    }
    probabilities = {state: probability for state, probability in probabilities.items() if probability > 0.0}
    return JointIntegrityBelief(("A", "B"), probabilities)


def _scenario_components(marginal_a: float, marginal_b: float, joint_validity: float, completeness_target: float):
    belief = joint_belief_from_marginals(marginal_a, marginal_b, joint_validity)
    context = SharedExecutionContext((ExecutionContextState("normal", 1.0),))
    graph = DependencyGraph({"A": (), "B": ()})
    reliability = RecomputeReliability({
        "A": {"normal": 0.99},
        "B": {"normal": 0.99},
    })
    costs = RecoveryCostModel(
        {"A": 0.0, "B": 0.0},
        {"A": 1.0, "B": 1.0},
    )
    targets = ReliabilityTargets(all_artifacts=completeness_target)
    return belief, context, graph, reliability, costs, targets


def _plan_record(result, reference_belief, context, graph, reliability, costs, target):
    if result.status is OptimizationStatus.INFEASIBLE:
        return {
            "planner_status": result.status.value,
            "selected_actions": None,
            "direct_cost": None,
            "reference_all_artifact_reliability": None,
            "reference_feasible": False,
            "plans_evaluated": result.plans_evaluated,
            "feasible_plan_count": result.feasible_plan_count,
        }
    plan = result.selected_plan
    final_belief = exact_transition(reference_belief, context, graph, plan, reliability)
    evaluation = evaluate_recovery(
        final_belief,
        plan,
        task_artifact_id="A",
        critical_artifact_ids=("A", "B"),
        cost_model=costs,
        targets=target,
    )
    return {
        "planner_status": result.status.value,
        "selected_actions": {key: value.value for key, value in plan.actions.items()},
        "direct_cost": evaluation.direct_action_cost,
        "reference_all_artifact_reliability": evaluation.all_artifact_reliability,
        "reference_feasible": evaluation.feasible,
        "plans_evaluated": result.plans_evaluated,
        "feasible_plan_count": result.feasible_plan_count,
    }


def run_correlation_sensitivity(
    *,
    marginal_a: float = 0.90,
    marginal_b: float = 0.90,
    joint_validity_values: Iterable[float] = DEFAULT_JOINT_VALIDITY_VALUES,
    completeness_targets: Iterable[float] = DEFAULT_COMPLETENESS_TARGETS,
) -> dict[str, Any]:
    """Compare joint-belief and factorized-belief planners over a parameter grid.

    Both selected plans are always evaluated against the original joint belief.
    The independent baseline receives only the product-of-marginals approximation
    for planning. No Monte Carlo sampling is used; all calculations are exact.
    """
    q_values = tuple(float(value) for value in joint_validity_values)
    targets = tuple(float(value) for value in completeness_targets)
    if not q_values or not targets:
        raise ValueError("joint_validity_values and completeness_targets must be non-empty")
    if len(set(q_values)) != len(q_values) or len(set(targets)) != len(targets):
        raise ValueError("parameter grid values must be unique")

    rows: list[dict[str, Any]] = []
    for q in q_values:
        for gamma in targets:
            belief, context, graph, reliability, costs, target = _scenario_components(marginal_a, marginal_b, q, gamma)
            # This validates every q against the specified fixed marginals.
            if not math.isclose(belief.marginal_validity("A"), marginal_a, abs_tol=1e-10):
                raise AssertionError("constructed A marginal differs from requested marginal")
            if not math.isclose(belief.marginal_validity("B"), marginal_b, abs_tol=1e-10):
                raise AssertionError("constructed B marginal differs from requested marginal")
            joint_result = optimize_recovery(
                belief, context, graph, reliability,
                task_artifact_id="A", critical_artifact_ids=("A", "B"),
                cost_model=costs, targets=target,
            )
            independent_belief = independent_integrity_belief(belief)
            independent_result = optimize_recovery(
                independent_belief, context, graph, reliability,
                task_artifact_id="A", critical_artifact_ids=("A", "B"),
                cost_model=costs, targets=target,
            )
            joint = _plan_record(joint_result, belief, context, graph, reliability, costs, target)
            independent = _plan_record(independent_result, belief, context, graph, reliability, costs, target)
            delta = None
            if joint["reference_feasible"] and independent["reference_feasible"]:
                delta = independent["direct_cost"] - joint["direct_cost"]
            rows.append({
                "scenario_id": f"q-{q:.3f}__gamma-{gamma:.3f}",
                "joint_validity_probability": q,
                "completeness_target": gamma,
                "marginal_validity_A": marginal_a,
                "marginal_validity_B": marginal_b,
                "initial_joint_distribution": [
                    {"state": list(state), "probability": probability}
                    for state, probability in belief.probabilities.items()
                ],
                "initial_all_artifact_reliability": belief.probability_all_valid(),
                "independent_approximation_all_artifact_reliability": independent_belief.probability_all_valid(),
                "joint_stochastic_race": joint,
                "independent_integrity": independent,
                "paired_cost_difference_independent_minus_race": delta,
                "decision_disagreement": joint["selected_actions"] != independent["selected_actions"],
                "independent_false_feasible": (
                    independent["planner_status"] == "optimal"
                    and not independent["reference_feasible"]
                ),
                "independent_false_infeasible": (
                    independent["planner_status"] == "infeasible"
                    and joint["reference_feasible"]
                ),
            })

    comparable = [row for row in rows if row["paired_cost_difference_independent_minus_race"] is not None]
    by_q: dict[str, Any] = {}
    for q in q_values:
        selected = [row for row in rows if math.isclose(row["joint_validity_probability"], q)]
        deltas = [
            row["paired_cost_difference_independent_minus_race"]
            for row in selected
            if row["paired_cost_difference_independent_minus_race"] is not None
        ]
        by_q[f"{q:.3f}"] = {
            "scenario_count": len(selected),
            "decision_disagreement_count": sum(row["decision_disagreement"] for row in selected),
            "independent_false_feasible_count": sum(row["independent_false_feasible"] for row in selected),
            "independent_false_infeasible_count": sum(row["independent_false_infeasible"] for row in selected),
            "paired_feasible_count": len(deltas),
            "mean_paired_cost_difference_independent_minus_race": (
                statistics.fmean(deltas) if deltas else None
            ),
            "paired_cost_savings_count_for_race": sum(value > 1e-12 for value in deltas),
        }

    return {
        "schema_version": "race-v2-correlation-sensitivity-0.1.0",
        "methodology": {
            "marginal_validity_A": marginal_a,
            "marginal_validity_B": marginal_b,
            "joint_validity_values": list(q_values),
            "completeness_targets": list(targets),
            "scenario_count": len(rows),
            "methods": ["joint_stochastic_race", "independent_integrity"],
            "evaluation_distribution": "original joint initial integrity belief",
            "monte_carlo": False,
            "synthetic_parameters": True,
            "recompute_success_probability_per_artifact": 0.99,
            "recompute_cost_per_artifact": 1.0,
            "preserve_cost_per_artifact": 0.0,
        },
        "summary": {
            "scenario_count": len(rows),
            "decision_disagreement_count": sum(row["decision_disagreement"] for row in rows),
            "independent_false_feasible_count": sum(row["independent_false_feasible"] for row in rows),
            "independent_false_infeasible_count": sum(row["independent_false_infeasible"] for row in rows),
            "paired_feasible_count": len(comparable),
            "mean_paired_cost_difference_independent_minus_race": (
                statistics.fmean(row["paired_cost_difference_independent_minus_race"] for row in comparable)
                if comparable else None
            ),
            "paired_cost_savings_count_for_race": sum(
                row["paired_cost_difference_independent_minus_race"] > 1e-12
                for row in comparable
            ),
        },
        "by_joint_validity_probability": by_q,
        "results": rows,
    }
