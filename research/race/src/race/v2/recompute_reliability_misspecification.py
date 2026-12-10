"""Exact sensitivity to recomputation-reliability estimation error (M6.3-A)."""

from __future__ import annotations

import math
import statistics
from typing import Any, Iterable

from race.v2.correlation_sensitivity import DEFAULT_JOINT_VALIDITY_VALUES
from race.v2.dependency_context_sensitivity import (
    ARTIFACT_IDS,
    DEFAULT_COMPLETENESS_TARGETS,
    _build_initial_belief,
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


REFERENCE_RECOMPUTE_BY_CONTEXT = {"healthy": 0.99, "degraded": 0.20}
DEFAULT_LOGIT_SHIFTS = (-1.0, -0.5, 0.0, 0.5, 1.0)


def _logit_shift(probability: float, shift: float) -> float:
    """Apply an additive shift in log-odds, preserving [0, 1] bounds."""
    if isinstance(shift, bool) or not isinstance(shift, (int, float)):
        raise TypeError("logit shift must be a real number")
    shift = float(shift)
    if not math.isfinite(shift):
        raise ValueError("logit shift must be finite")
    if not 0.0 < probability < 1.0:
        raise ValueError("logit-shift input probability must be strictly between 0 and 1")
    log_odds = math.log(probability / (1.0 - probability)) + shift
    if log_odds >= 0.0:
        return 1.0 / (1.0 + math.exp(-log_odds))
    exp_value = math.exp(log_odds)
    return exp_value / (1.0 + exp_value)


def _reliability_table(logit_shift: float) -> RecomputeReliability:
    shifted = {
        context: _logit_shift(probability, logit_shift)
        for context, probability in REFERENCE_RECOMPUTE_BY_CONTEXT.items()
    }
    return RecomputeReliability({
        artifact: dict(shifted) for artifact in ARTIFACT_IDS
    })


def _fixed_components(
    joint_ab: float,
    completeness_target: float,
):
    belief = _build_initial_belief(0.90, 0.90, 0.90, joint_ab)
    context = SharedExecutionContext((
        ExecutionContextState("healthy", 0.90),
        ExecutionContextState("degraded", 0.10),
    ))
    graph = DependencyGraph({
        "A": (),
        "B": ("A",),
        "C": ("B",),
    })
    costs = RecoveryCostModel(
        preserve_costs={"A": 0.0, "B": 0.0, "C": 0.0},
        recompute_costs={"A": 1.5, "B": 1.0, "C": 0.7},
    )
    targets = ReliabilityTargets(all_artifacts=completeness_target)
    return belief, context, graph, costs, targets


def _evaluate_selected_plan(
    result,
    reference_belief: JointIntegrityBelief,
    context: SharedExecutionContext,
    graph: DependencyGraph,
    reference_reliability: RecomputeReliability,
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
            "reference_feasible": False,
            "plans_evaluated": result.plans_evaluated,
            "feasible_plan_count": result.feasible_plan_count,
        }

    plan = result.selected_plan
    reference_final = exact_transition(
        reference_belief, context, graph, plan, reference_reliability
    )
    reference_evaluation = evaluate_recovery(
        reference_final,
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


def run_recompute_reliability_misspecification(
    *,
    joint_ab_values: Iterable[float] = DEFAULT_JOINT_VALIDITY_VALUES,
    completeness_targets: Iterable[float] = DEFAULT_COMPLETENESS_TARGETS,
    logit_shifts: Iterable[float] = DEFAULT_LOGIT_SHIFTS,
) -> dict[str, Any]:
    """Compare nominal and oracle joint planners under recompute-model error.

    Only the planner's recomputation success probabilities are perturbed.
    The initial joint integrity belief, dependency graph, shared context
    distribution, direct costs, and reliability target are identical between
    the nominal and oracle planners. Every selected plan is evaluated using
    the fixed reference recomputation table.
    """
    joint_values = tuple(float(value) for value in joint_ab_values)
    target_values = tuple(float(value) for value in completeness_targets)
    raw_shifts = tuple(logit_shifts)
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in raw_shifts):
        raise TypeError("logit shifts must be real numbers")
    shifts = tuple(float(value) for value in raw_shifts)
    if not joint_values or not target_values or not shifts:
        raise ValueError("all experiment grids must be non-empty")
    if len(set(joint_values)) != len(joint_values):
        raise ValueError("joint_ab_values must be unique")
    if len(set(target_values)) != len(target_values):
        raise ValueError("completeness_targets must be unique")
    if len(set(shifts)) != len(shifts):
        raise ValueError("logit_shifts must be unique")
    for shift in shifts:
        if not math.isfinite(shift):
            raise ValueError("logit shifts must be finite")

    reference_reliability = _reliability_table(0.0)
    rows: list[dict[str, Any]] = []
    for shift in shifts:
        planner_reliability = _reliability_table(shift)
        for joint_ab in joint_values:
            for gamma in target_values:
                belief, context, graph, costs, targets = _fixed_components(
                    joint_ab, gamma
                )
                nominal_result = optimize_recovery(
                    belief, context, graph, planner_reliability,
                    task_artifact_id="C",
                    critical_artifact_ids=ARTIFACT_IDS,
                    cost_model=costs,
                    targets=targets,
                )
                oracle_result = optimize_recovery(
                    belief, context, graph, reference_reliability,
                    task_artifact_id="C",
                    critical_artifact_ids=ARTIFACT_IDS,
                    cost_model=costs,
                    targets=targets,
                )
                nominal = _evaluate_selected_plan(
                    nominal_result, belief, context, graph,
                    reference_reliability, costs, targets,
                )
                oracle = _evaluate_selected_plan(
                    oracle_result, belief, context, graph,
                    reference_reliability, costs, targets,
                )
                paired_regret = None
                if nominal["reference_feasible"] and oracle["reference_feasible"]:
                    paired_regret = nominal["direct_cost"] - oracle["direct_cost"]

                rows.append({
                    "scenario_id": (
                        f"shift-{shift:+.2f}__qAB-{joint_ab:.3f}__gamma-{gamma:.3f}"
                    ),
                    "logit_shift": shift,
                    "joint_validity_probability_AB": joint_ab,
                    "completeness_target": gamma,
                    "reference_recompute_reliability": dict(
                        REFERENCE_RECOMPUTE_BY_CONTEXT
                    ),
                    "planner_recompute_reliability": dict(
                        planner_reliability.probabilities["A"]
                    ),
                    "nominal_joint_race": nominal,
                    "oracle_joint": oracle,
                    "decision_disagreement": (
                        nominal["selected_actions"] != oracle["selected_actions"]
                    ),
                    "nominal_false_feasible": (
                        nominal["planner_status"] == "optimal"
                        and not nominal["reference_feasible"]
                    ),
                    "nominal_false_infeasible": (
                        nominal["planner_status"] == "infeasible"
                        and oracle["reference_feasible"]
                    ),
                    "cost_regret_vs_oracle_when_both_reference_feasible": paired_regret,
                })

    by_shift: dict[str, Any] = {}
    for shift in shifts:
        selected = [row for row in rows if math.isclose(row["logit_shift"], shift)]
        regrets = [
            row["cost_regret_vs_oracle_when_both_reference_feasible"]
            for row in selected
            if row["cost_regret_vs_oracle_when_both_reference_feasible"] is not None
        ]
        by_shift[f"{shift:+.2f}"] = {
            "scenario_count": len(selected),
            "decision_disagreement_count": sum(
                row["decision_disagreement"] for row in selected
            ),
            "nominal_false_feasible_count": sum(
                row["nominal_false_feasible"] for row in selected
            ),
            "nominal_false_infeasible_count": sum(
                row["nominal_false_infeasible"] for row in selected
            ),
            "paired_reference_feasible_count": len(regrets),
            "mean_cost_regret_vs_oracle": (
                statistics.fmean(regrets) if regrets else None
            ),
            "maximum_cost_regret_vs_oracle": max(regrets) if regrets else None,
        }

    all_regrets = [
        row["cost_regret_vs_oracle_when_both_reference_feasible"]
        for row in rows
        if row["cost_regret_vs_oracle_when_both_reference_feasible"] is not None
    ]
    return {
        "schema_version": "race-v2-recompute-reliability-misspecification-0.1.0",
        "methodology": {
            "artifact_ids": list(ARTIFACT_IDS),
            "dependency_edges": [["A", "B"], ["B", "C"]],
            "joint_ab_values": list(joint_values),
            "completeness_targets": list(target_values),
            "logit_shifts": list(shifts),
            "reference_recompute_reliability": dict(
                REFERENCE_RECOMPUTE_BY_CONTEXT
            ),
            "shared_context": [
                {"name": "healthy", "probability": 0.90},
                {"name": "degraded", "probability": 0.10},
            ],
            "recompute_reliability_perturbation": (
                "same additive log-odds shift applied to each context and artifact"
            ),
            "methods": ["nominal_joint_race", "oracle_joint"],
            "evaluation_distribution": "fixed reference recomputation reliability",
            "monte_carlo": False,
            "synthetic_parameters": True,
        },
        "summary": {
            "scenario_count": len(rows),
            "decision_disagreement_count": sum(
                row["decision_disagreement"] for row in rows
            ),
            "nominal_false_feasible_count": sum(
                row["nominal_false_feasible"] for row in rows
            ),
            "nominal_false_infeasible_count": sum(
                row["nominal_false_infeasible"] for row in rows
            ),
            "paired_reference_feasible_count": sum(
                row["cost_regret_vs_oracle_when_both_reference_feasible"] is not None
                for row in rows
            ),
            "mean_cost_regret_vs_oracle": (
                statistics.fmean(all_regrets) if all_regrets else None
            ),
            "maximum_cost_regret_vs_oracle": max(all_regrets) if all_regrets else None,
        },
        "by_logit_shift": by_shift,
        "results": rows,
    }
