"""Exact sensitivity to shared execution-context probability misspecification (M6.3-B)."""

from __future__ import annotations

import math
import statistics
from typing import Any, Iterable

from race.v2.correlation_sensitivity import DEFAULT_JOINT_VALIDITY_VALUES
from race.v2.dependency_context_sensitivity import ARTIFACT_IDS, DEFAULT_COMPLETENESS_TARGETS, _build_initial_belief
from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets, evaluate_recovery
from race.v2.optimizer import OptimizationStatus, optimize_recovery
from race.v2.probability_models import ExecutionContextState, JointIntegrityBelief, SharedExecutionContext
from race.v2.recompute_reliability_misspecification import REFERENCE_RECOMPUTE_BY_CONTEXT, _reliability_table
from race.v2.transition_engine import DependencyGraph, exact_transition

REFERENCE_CONTEXT_PROBABILITIES = {"healthy": 0.90, "degraded": 0.10}
DEFAULT_CONTEXT_LOGIT_SHIFTS = (-1.0, -0.5, 0.0, 0.5, 1.0)


def _shift_context_probability(probability: float, shift: float) -> float:
    """Shift the healthy-context probability in log-odds space."""
    if isinstance(shift, bool) or not isinstance(shift, (int, float)):
        raise TypeError("context logit shift must be a real number")
    shift = float(shift)
    if not math.isfinite(shift):
        raise ValueError("context logit shift must be finite")
    if not 0.0 < probability < 1.0:
        raise ValueError("healthy-context probability must be strictly between 0 and 1")
    log_odds = math.log(probability / (1.0 - probability)) + shift
    if log_odds >= 0.0:
        return 1.0 / (1.0 + math.exp(-log_odds))
    exp_value = math.exp(log_odds)
    return exp_value / (1.0 + exp_value)


def _context_distribution(logit_shift: float) -> SharedExecutionContext:
    healthy = _shift_context_probability(
        REFERENCE_CONTEXT_PROBABILITIES["healthy"], logit_shift
    )
    return SharedExecutionContext((
        ExecutionContextState("healthy", healthy),
        ExecutionContextState("degraded", 1.0 - healthy),
    ))


def _validated_grid(
    values: Iterable[float], *, field_name: str, probability: bool = False
) -> tuple[float, ...]:
    """Validate raw grid values before conversion, preventing bool-as-int inputs."""
    raw_values = tuple(values)
    if not raw_values:
        raise ValueError(f"{field_name} must be non-empty")
    validated: list[float] = []
    for value in raw_values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{field_name} values must be real numbers")
        numeric = float(value)
        if not math.isfinite(numeric):
            raise ValueError(f"{field_name} values must be finite")
        if probability and not 0.0 <= numeric <= 1.0:
            raise ValueError(f"{field_name} values must be between 0 and 1")
        validated.append(numeric)
    if len(set(validated)) != len(validated):
        raise ValueError(f"{field_name} values must be unique")
    return tuple(validated)


def _fixed_components(joint_ab: float, completeness_target: float):
    belief = _build_initial_belief(0.90, 0.90, 0.90, joint_ab)
    graph = DependencyGraph({"A": (), "B": ("A",), "C": ("B",)})
    costs = RecoveryCostModel(
        preserve_costs={"A": 0.0, "B": 0.0, "C": 0.0},
        recompute_costs={"A": 1.5, "B": 1.0, "C": 0.7},
    )
    targets = ReliabilityTargets(all_artifacts=completeness_target)
    return belief, graph, costs, targets


def _evaluate_selected_plan(
    result,
    reference_belief: JointIntegrityBelief,
    reference_context: SharedExecutionContext,
    graph: DependencyGraph,
    reliability,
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
    reference_final = exact_transition(
        reference_belief, reference_context, graph, plan, reliability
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
        "planner_predicted_all_artifact_reliability": result.evaluation.all_artifact_reliability,
        "reference_all_artifact_reliability": reference_evaluation.all_artifact_reliability,
        "direct_cost": reference_evaluation.direct_action_cost,
        "reference_feasible": reference_evaluation.feasible,
        "plans_evaluated": result.plans_evaluated,
        "feasible_plan_count": result.feasible_plan_count,
    }


def run_shared_context_misspecification(
    *,
    joint_ab_values: Iterable[float] = DEFAULT_JOINT_VALIDITY_VALUES,
    completeness_targets: Iterable[float] = DEFAULT_COMPLETENESS_TARGETS,
    logit_shifts: Iterable[float] = DEFAULT_CONTEXT_LOGIT_SHIFTS,
) -> dict[str, Any]:
    """Compare a context-misspecified planner with a reference-model oracle.

    Only the planner's healthy/degraded context probabilities are perturbed.
    Both selected plans are evaluated using the fixed reference context.
    """
    joint_values = _validated_grid(
        joint_ab_values, field_name="joint_ab_values", probability=True
    )
    target_values = _validated_grid(
        completeness_targets, field_name="completeness_targets", probability=True
    )
    shifts = _validated_grid(logit_shifts, field_name="logit_shifts")

    reference_context = _context_distribution(0.0)
    reference_reliability = _reliability_table(0.0)
    rows: list[dict[str, Any]] = []

    for shift_index, shift in enumerate(shifts):
        planner_context = _context_distribution(shift)
        for joint_index, joint_ab in enumerate(joint_values):
            for target_index, gamma in enumerate(target_values):
                belief, graph, costs, targets = _fixed_components(joint_ab, gamma)
                nominal_result = optimize_recovery(
                    belief, planner_context, graph, reference_reliability,
                    task_artifact_id="C", critical_artifact_ids=ARTIFACT_IDS,
                    cost_model=costs, targets=targets,
                )
                oracle_result = optimize_recovery(
                    belief, reference_context, graph, reference_reliability,
                    task_artifact_id="C", critical_artifact_ids=ARTIFACT_IDS,
                    cost_model=costs, targets=targets,
                )
                nominal = _evaluate_selected_plan(
                    nominal_result, belief, reference_context, graph,
                    reference_reliability, costs, targets,
                )
                oracle = _evaluate_selected_plan(
                    oracle_result, belief, reference_context, graph,
                    reference_reliability, costs, targets,
                )
                paired_regret = None
                if nominal["reference_feasible"] is True and oracle["reference_feasible"] is True:
                    paired_regret = nominal["direct_cost"] - oracle["direct_cost"]

                rows.append({
                    "scenario_id": (
                        f"context-{shift_index:03d}__qAB-{joint_index:03d}"
                        f"__gamma-{target_index:03d}"
                    ),
                    "context_logit_shift": shift,
                    "reference_context_probabilities": dict(REFERENCE_CONTEXT_PROBABILITIES),
                    "planner_context_probabilities": {
                        state.name: state.probability for state in planner_context
                    },
                    "joint_validity_probability_AB": joint_ab,
                    "completeness_target": gamma,
                    "recompute_reliability": dict(REFERENCE_RECOMPUTE_BY_CONTEXT),
                    "nominal_joint_race": nominal,
                    "oracle_joint": oracle,
                    "decision_disagreement": nominal["selected_actions"] != oracle["selected_actions"],
                    "nominal_false_feasible": (
                        nominal["planner_status"] == "optimal"
                        and nominal["reference_feasible"] is False
                    ),
                    "nominal_false_infeasible": (
                        nominal["planner_status"] == "infeasible"
                        and oracle["reference_feasible"] is True
                    ),
                    "cost_regret_vs_oracle_when_both_reference_feasible": paired_regret,
                })

    by_shift: dict[str, Any] = {}
    for shift in shifts:
        selected = [row for row in rows if math.isclose(row["context_logit_shift"], shift)]
        regrets = [
            row["cost_regret_vs_oracle_when_both_reference_feasible"]
            for row in selected
            if row["cost_regret_vs_oracle_when_both_reference_feasible"] is not None
        ]
        by_shift[f"{shift:+.2f}"] = {
            "scenario_count": len(selected),
            "decision_disagreement_count": sum(row["decision_disagreement"] for row in selected),
            "nominal_false_feasible_count": sum(row["nominal_false_feasible"] for row in selected),
            "nominal_false_infeasible_count": sum(row["nominal_false_infeasible"] for row in selected),
            "paired_reference_feasible_count": len(regrets),
            "mean_cost_regret_vs_oracle": statistics.fmean(regrets) if regrets else None,
            "maximum_cost_regret_vs_oracle": max(regrets) if regrets else None,
        }

    all_regrets = [
        row["cost_regret_vs_oracle_when_both_reference_feasible"]
        for row in rows
        if row["cost_regret_vs_oracle_when_both_reference_feasible"] is not None
    ]
    return {
        "schema_version": "race-v2-shared-context-misspecification-0.1.0",
        "methodology": {
            "artifact_ids": list(ARTIFACT_IDS),
            "dependency_edges": [["A", "B"], ["B", "C"]],
            "joint_ab_values": list(joint_values),
            "completeness_targets": list(target_values),
            "context_logit_shifts": list(shifts),
            "reference_context_probabilities": dict(REFERENCE_CONTEXT_PROBABILITIES),
            "reference_recompute_reliability": dict(REFERENCE_RECOMPUTE_BY_CONTEXT),
            "perturbation": (
                "additive log-odds shift applied only to planner healthy-context probability; "
                "degraded probability is its complement"
            ),
            "methods": ["nominal_joint_race", "oracle_joint"],
            "evaluation_distribution": "fixed reference context and conditional recompute reliability",
            "monte_carlo": False,
            "synthetic_parameters": True,
        },
        "summary": {
            "scenario_count": len(rows),
            "decision_disagreement_count": sum(row["decision_disagreement"] for row in rows),
            "nominal_false_feasible_count": sum(row["nominal_false_feasible"] for row in rows),
            "nominal_false_infeasible_count": sum(row["nominal_false_infeasible"] for row in rows),
            "paired_reference_feasible_count": sum(
                row["cost_regret_vs_oracle_when_both_reference_feasible"] is not None
                for row in rows
            ),
            "mean_cost_regret_vs_oracle": statistics.fmean(all_regrets) if all_regrets else None,
            "maximum_cost_regret_vs_oracle": max(all_regrets) if all_regrets else None,
        },
        "by_context_logit_shift": by_shift,
        "results": rows,
    }
