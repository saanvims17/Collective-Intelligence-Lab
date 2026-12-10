"""Exact combined sensitivity to initial integrity, dependencies, and shared context."""

from __future__ import annotations

import math
import statistics
from typing import Any, Iterable

from race.v2.baselines import independent_integrity_belief
from race.v2.correlation_sensitivity import (
    DEFAULT_JOINT_VALIDITY_VALUES,
    joint_belief_from_marginals,
)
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


DEFAULT_COMPLETENESS_TARGETS = tuple(round(0.70 + 0.01 * i, 2) for i in range(21))
ARTIFACT_IDS = ("A", "B", "C")


def _build_initial_belief(
    marginal_a: float,
    marginal_b: float,
    marginal_c: float,
    joint_ab: float,
) -> JointIntegrityBelief:
    """Build P(A,B) from its joint belief and make C independent of that pair."""
    ab = joint_belief_from_marginals(marginal_a, marginal_b, joint_ab)
    probabilities: dict[tuple[bool, bool, bool], float] = {}
    for state, probability in ab.iter_states():
        for c_valid, c_probability in (
            (True, marginal_c),
            (False, 1.0 - marginal_c),
        ):
            if c_probability == 0.0:
                continue
            key = (state.values[0], state.values[1], c_valid)
            probabilities[key] = probabilities.get(key, 0.0) + probability * c_probability
    return JointIntegrityBelief(ARTIFACT_IDS, probabilities)


def _model_components(
    marginal_a: float,
    marginal_b: float,
    marginal_c: float,
    joint_ab: float,
    completeness_target: float,
):
    belief = _build_initial_belief(
        marginal_a, marginal_b, marginal_c, joint_ab
    )
    context = SharedExecutionContext((
        ExecutionContextState("healthy", 0.90),
        ExecutionContextState("degraded", 0.10),
    ))
    graph = DependencyGraph({
        "A": (),
        "B": ("A",),
        "C": ("B",),
    })
    reliability = RecomputeReliability({
        artifact: {"healthy": 0.99, "degraded": 0.20}
        for artifact in ARTIFACT_IDS
    })
    costs = RecoveryCostModel(
        preserve_costs={"A": 0.0, "B": 0.0, "C": 0.0},
        recompute_costs={"A": 1.5, "B": 1.0, "C": 0.7},
    )
    targets = ReliabilityTargets(all_artifacts=completeness_target)
    return belief, context, graph, reliability, costs, targets


def _record_plan(
    result,
    reference_belief: JointIntegrityBelief,
    context: SharedExecutionContext,
    graph: DependencyGraph,
    reliability: RecomputeReliability,
    costs: RecoveryCostModel,
    targets: ReliabilityTargets,
) -> dict[str, Any]:
    if result.status is OptimizationStatus.INFEASIBLE:
        return {
            "planner_status": result.status.value,
            "selected_actions": None,
            "planner_predicted_all_artifact_reliability": None,
            "reference_all_artifact_reliability": None,
            "direct_cost": None,
            "reference_feasible": None,
            "plans_evaluated": result.plans_evaluated,
            "feasible_plan_count": result.feasible_plan_count,
        }

    plan = result.selected_plan
    final_reference = exact_transition(
        reference_belief, context, graph, plan, reliability
    )
    reference_evaluation = evaluate_recovery(
        final_reference,
        plan,
        task_artifact_id="C",
        critical_artifact_ids=ARTIFACT_IDS,
        cost_model=costs,
        targets=targets,
    )
    return {
        "planner_status": result.status.value,
        "selected_actions": {
            artifact: action.value for artifact, action in plan.actions.items()
        },
        "planner_predicted_all_artifact_reliability": (
            result.evaluation.all_artifact_reliability
        ),
        "reference_all_artifact_reliability": (
            reference_evaluation.all_artifact_reliability
        ),
        "direct_cost": reference_evaluation.direct_action_cost,
        "reference_feasible": reference_evaluation.feasible,
        "plans_evaluated": result.plans_evaluated,
        "feasible_plan_count": result.feasible_plan_count,
    }


def run_dependency_context_sensitivity(
    *,
    marginal_a: float = 0.90,
    marginal_b: float = 0.90,
    marginal_c: float = 0.90,
    joint_ab_values: Iterable[float] = DEFAULT_JOINT_VALIDITY_VALUES,
    completeness_targets: Iterable[float] = DEFAULT_COMPLETENESS_TARGETS,
) -> dict[str, Any]:
    """Compare joint and factorized planners under a chain and shared recovery context.

    Both selected plans are evaluated under the original initial joint belief.
    The independent baseline retains the same shared execution context and
    semantic dependency graph; only its initial belief is factorized.
    """
    joint_values = tuple(float(value) for value in joint_ab_values)
    targets_grid = tuple(float(value) for value in completeness_targets)
    if not joint_values or not targets_grid:
        raise ValueError("joint_ab_values and completeness_targets must be non-empty")
    if len(set(joint_values)) != len(joint_values):
        raise ValueError("joint_ab_values must be unique")
    if len(set(targets_grid)) != len(targets_grid):
        raise ValueError("completeness_targets must be unique")

    rows: list[dict[str, Any]] = []
    for joint_ab in joint_values:
        for gamma in targets_grid:
            belief, context, graph, reliability, costs, targets = _model_components(
                marginal_a, marginal_b, marginal_c, joint_ab, gamma
            )
            if not math.isclose(
                belief.marginal_validity("A"), marginal_a, abs_tol=1e-10
            ) or not math.isclose(
                belief.marginal_validity("B"), marginal_b, abs_tol=1e-10
            ) or not math.isclose(
                belief.marginal_validity("C"), marginal_c, abs_tol=1e-10
            ):
                raise AssertionError("constructed belief does not preserve requested marginals")

            joint_result = optimize_recovery(
                belief, context, graph, reliability,
                task_artifact_id="C",
                critical_artifact_ids=ARTIFACT_IDS,
                cost_model=costs,
                targets=targets,
            )
            independent_belief = independent_integrity_belief(belief)
            independent_result = optimize_recovery(
                independent_belief, context, graph, reliability,
                task_artifact_id="C",
                critical_artifact_ids=ARTIFACT_IDS,
                cost_model=costs,
                targets=targets,
            )
            joint = _record_plan(
                joint_result, belief, context, graph, reliability, costs, targets
            )
            independent = _record_plan(
                independent_result, belief, context, graph, reliability, costs, targets
            )
            paired_delta = None
            if joint["reference_feasible"] and independent["reference_feasible"]:
                paired_delta = independent["direct_cost"] - joint["direct_cost"]

            rows.append({
                "scenario_id": f"qAB-{joint_ab:.3f}__gamma-{gamma:.3f}",
                "joint_validity_probability_AB": joint_ab,
                "completeness_target": gamma,
                "marginal_validity": {
                    "A": marginal_a, "B": marginal_b, "C": marginal_c
                },
                "initial_true_all_artifact_reliability": (
                    belief.probability_all_valid()
                ),
                "independent_initial_all_artifact_reliability": (
                    independent_belief.probability_all_valid()
                ),
                "joint_stochastic_race": joint,
                "independent_integrity": independent,
                "paired_cost_difference_independent_minus_race": paired_delta,
                "decision_disagreement": (
                    joint["selected_actions"] != independent["selected_actions"]
                ),
                "independent_false_feasible": (
                    independent["planner_status"] == "optimal"
                    and independent["reference_feasible"] is False
                ),
                "independent_false_infeasible": (
                    independent["planner_status"] == "infeasible"
                    and joint["reference_feasible"] is True
                ),
            })

    comparable = [
        row for row in rows
        if row["paired_cost_difference_independent_minus_race"] is not None
    ]
    paired_deltas = [
        row["paired_cost_difference_independent_minus_race"]
        for row in comparable
    ]
    by_joint: dict[str, Any] = {}
    for joint_ab in joint_values:
        selected = [
            row for row in rows
            if math.isclose(row["joint_validity_probability_AB"], joint_ab)
        ]
        deltas = [
            row["paired_cost_difference_independent_minus_race"]
            for row in selected
            if row["paired_cost_difference_independent_minus_race"] is not None
        ]
        by_joint[f"{joint_ab:.3f}"] = {
            "scenario_count": len(selected),
            "decision_disagreement_count": sum(
                row["decision_disagreement"] for row in selected
            ),
            "independent_false_feasible_count": sum(
                row["independent_false_feasible"] for row in selected
            ),
            "independent_false_infeasible_count": sum(
                row["independent_false_infeasible"] for row in selected
            ),
            "paired_reference_feasible_count": len(deltas),
            "mean_paired_cost_difference_independent_minus_race": (
                statistics.fmean(deltas) if deltas else None
            ),
            "paired_cost_savings_count_for_race": sum(
                value > 1e-12 for value in deltas
            ),
        }

    return {
        "schema_version": "race-v2-dependency-context-sensitivity-0.1.0",
        "methodology": {
            "artifact_ids": list(ARTIFACT_IDS),
            "dependency_edges": [["A", "B"], ["B", "C"]],
            "marginal_validity": {
                "A": marginal_a, "B": marginal_b, "C": marginal_c
            },
            "joint_validity_AB_values": list(joint_values),
            "completeness_targets": list(targets_grid),
            "scenario_count": len(rows),
            "execution_context": [
                {"name": "healthy", "probability": 0.90},
                {"name": "degraded", "probability": 0.10},
            ],
            "recompute_success_by_context": {
                "healthy": 0.99, "degraded": 0.20
            },
            "recompute_costs": {"A": 1.5, "B": 1.0, "C": 0.7},
            "methods": ["joint_stochastic_race", "independent_integrity"],
            "evaluation_distribution": "original joint initial integrity belief",
            "monte_carlo": False,
            "synthetic_parameters": True,
        },
        "summary": {
            "scenario_count": len(rows),
            "decision_disagreement_count": sum(
                row["decision_disagreement"] for row in rows
            ),
            "independent_false_feasible_count": sum(
                row["independent_false_feasible"] for row in rows
            ),
            "independent_false_infeasible_count": sum(
                row["independent_false_infeasible"] for row in rows
            ),
            "paired_reference_feasible_count": len(comparable),
            "mean_paired_cost_difference_independent_minus_race": (
                statistics.fmean(paired_deltas) if paired_deltas else None
            ),
            "paired_cost_savings_count_for_race": sum(
                value > 1e-12 for value in paired_deltas
            ),
        },
        "by_joint_validity_probability_AB": by_joint,
        "results": rows,
    }
