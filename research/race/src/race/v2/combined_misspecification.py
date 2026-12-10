"""Exact factorial study of combined recovery-model misspecification (M6.4)."""

from __future__ import annotations

import statistics
from typing import Any, Iterable

from race.v2.correlation_sensitivity import DEFAULT_JOINT_VALIDITY_VALUES
from race.v2.dependency_context_sensitivity import (
    ARTIFACT_IDS,
    DEFAULT_COMPLETENESS_TARGETS,
)
from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets, evaluate_recovery
from race.v2.optimizer import OptimizationStatus, optimize_recovery
from race.v2.probability_models import JointIntegrityBelief, SharedExecutionContext
from race.v2.recompute_reliability_misspecification import (
    DEFAULT_LOGIT_SHIFTS,
    REFERENCE_RECOMPUTE_BY_CONTEXT,
    _fixed_components,
    _reliability_table,
)
from race.v2.shared_context_misspecification import (
    DEFAULT_CONTEXT_LOGIT_SHIFTS,
    REFERENCE_CONTEXT_PROBABILITIES,
    _context_distribution,
    _validated_grid,
)
from race.v2.transition_engine import (
    DependencyGraph,
    RecomputeReliability,
    exact_transition,
)

METHODS = ("oracle_joint", "context_only", "recompute_only", "joint_misspecified")


def _evaluate_plan(
    result,
    belief: JointIntegrityBelief,
    reference_context: SharedExecutionContext,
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
            "reference_feasible": None,
            "plans_evaluated": result.plans_evaluated,
            "feasible_plan_count": result.feasible_plan_count,
        }

    plan = result.selected_plan
    final_belief = exact_transition(
        belief, reference_context, graph, plan, reference_reliability
    )
    evaluation = evaluate_recovery(
        final_belief,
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
        "reference_all_artifact_reliability": evaluation.all_artifact_reliability,
        "direct_cost": evaluation.direct_action_cost,
        "reference_feasible": evaluation.feasible,
        "plans_evaluated": result.plans_evaluated,
        "feasible_plan_count": result.feasible_plan_count,
    }


def _summarize(rows: list[dict[str, Any]], method: str) -> dict[str, Any]:
    selected = [row[method] for row in rows]
    oracle_actions = [row["oracle_joint"]["selected_actions"] for row in rows]
    regrets = [
        result["direct_cost"] - row["oracle_joint"]["direct_cost"]
        for row, result in zip(rows, selected)
        if result["reference_feasible"] is True
        and row["oracle_joint"]["reference_feasible"] is True
    ]
    return {
        "scenario_count": len(rows),
        "decision_disagreement_count": sum(
            result["selected_actions"] != oracle_actions[index]
            for index, result in enumerate(selected)
        ),
        "false_feasible_count": sum(
            result["planner_status"] == "optimal"
            and result["reference_feasible"] is False
            for result in selected
        ),
        "false_infeasible_count": sum(
            result["planner_status"] == "infeasible"
            and rows[index]["oracle_joint"]["reference_feasible"] is True
            for index, result in enumerate(selected)
        ),
        "paired_reference_feasible_count": len(regrets),
        "mean_cost_regret_vs_oracle": statistics.fmean(regrets) if regrets else None,
        "maximum_cost_regret_vs_oracle": max(regrets) if regrets else None,
    }


def run_combined_misspecification(
    *,
    joint_ab_values: Iterable[float] = DEFAULT_JOINT_VALIDITY_VALUES,
    completeness_targets: Iterable[float] = DEFAULT_COMPLETENESS_TARGETS,
    context_logit_shifts: Iterable[float] = DEFAULT_CONTEXT_LOGIT_SHIFTS,
    recompute_logit_shifts: Iterable[float] = DEFAULT_LOGIT_SHIFTS,
) -> dict[str, Any]:
    """Run a 2-factor misspecification experiment with isolated-error ablations.

    Four planners are compared: reference oracle, context-only error,
    recompute-only error, and simultaneous context plus recompute error.
    All selected plans are evaluated under the same reference model.
    """
    joint_values = _validated_grid(
        joint_ab_values, field_name="joint_ab_values", probability=True
    )
    target_values = _validated_grid(
        completeness_targets, field_name="completeness_targets", probability=True
    )
    context_shifts = _validated_grid(
        context_logit_shifts, field_name="context_logit_shifts"
    )
    recompute_shifts = _validated_grid(
        recompute_logit_shifts, field_name="recompute_logit_shifts"
    )

    reference_context = _context_distribution(0.0)
    reference_reliability = _reliability_table(0.0)
    rows: list[dict[str, Any]] = []

    for context_index, context_shift in enumerate(context_shifts):
        estimated_context = _context_distribution(context_shift)
        for recompute_index, recompute_shift in enumerate(recompute_shifts):
            estimated_reliability = _reliability_table(recompute_shift)
            for joint_index, joint_ab in enumerate(joint_values):
                for target_index, gamma in enumerate(target_values):
                    belief, reference_context, graph, costs, targets = _fixed_components(joint_ab, gamma)
                    planner_inputs = {
                        "oracle_joint": (reference_context, reference_reliability),
                        "context_only": (estimated_context, reference_reliability),
                        "recompute_only": (reference_context, estimated_reliability),
                        "joint_misspecified": (estimated_context, estimated_reliability),
                    }
                    outcomes: dict[str, dict[str, Any]] = {}
                    for method, (planner_context, planner_reliability) in planner_inputs.items():
                        result = optimize_recovery(
                            belief,
                            planner_context,
                            graph,
                            planner_reliability,
                            task_artifact_id="C",
                            critical_artifact_ids=ARTIFACT_IDS,
                            cost_model=costs,
                            targets=targets,
                        )
                        outcomes[method] = _evaluate_plan(
                            result,
                            belief,
                            reference_context,
                            graph,
                            reference_reliability,
                            costs,
                            targets,
                        )

                    oracle_actions = outcomes["oracle_joint"]["selected_actions"]
                    row: dict[str, Any] = {
                        "scenario_id": (
                            f"ctx-{context_index:02d}__recomp-{recompute_index:02d}"
                            f"__qAB-{joint_index:02d}__gamma-{target_index:02d}"
                        ),
                        "context_shift_index": context_index,
                        "recompute_shift_index": recompute_index,
                        "context_logit_shift": context_shift,
                        "recompute_logit_shift": recompute_shift,
                        "joint_validity_probability_AB": joint_ab,
                        "completeness_target": gamma,
                        "planner_healthy_context_probability": (
                            estimated_context.probability("healthy")
                        ),
                        "planner_recompute_reliability": dict(
                            estimated_reliability.probabilities["A"]
                        ),
                        **outcomes,
                    }
                    for method in METHODS:
                        row[f"{method}_decision_disagreement"] = (
                            outcomes[method]["selected_actions"] != oracle_actions
                        )
                        row[f"{method}_false_feasible"] = (
                            outcomes[method]["planner_status"] == "optimal"
                            and outcomes[method]["reference_feasible"] is False
                        )
                        row[f"{method}_false_infeasible"] = (
                            outcomes[method]["planner_status"] == "infeasible"
                            and outcomes["oracle_joint"]["reference_feasible"] is True
                        )

                    comparable = all(
                        outcomes[name]["reference_feasible"] is True
                        for name in ("oracle_joint", "context_only", "recompute_only", "joint_misspecified")
                    )
                    row["all_methods_reference_feasible"] = comparable
                    if comparable:
                        oracle_cost = outcomes["oracle_joint"]["direct_cost"]
                        row["cost_regret"] = {
                            name: outcomes[name]["direct_cost"] - oracle_cost
                            for name in METHODS
                        }
                        row["joint_cost_interaction"] = (
                            row["cost_regret"]["joint_misspecified"]
                            - row["cost_regret"]["context_only"]
                            - row["cost_regret"]["recompute_only"]
                        )
                    else:
                        row["cost_regret"] = None
                        row["joint_cost_interaction"] = None
                    rows.append(row)

    summary = {
        method: _summarize(rows, method)
        for method in METHODS
    }
    interactions = [
        row["joint_cost_interaction"]
        for row in rows
        if row["joint_cost_interaction"] is not None
    ]
    by_shift_pair: dict[str, Any] = {}
    for context_index, context_shift in enumerate(context_shifts):
        for recompute_index, recompute_shift in enumerate(recompute_shifts):
            cell = [
                row for row in rows
                if row["context_shift_index"] == context_index
                and row["recompute_shift_index"] == recompute_index
            ]
            cell_interactions = [
                row["joint_cost_interaction"]
                for row in cell
                if row["joint_cost_interaction"] is not None
            ]
            key = f"context-{context_index:02d}__recompute-{recompute_index:02d}"
            by_shift_pair[key] = {
                "context_logit_shift": context_shift,
                "recompute_logit_shift": recompute_shift,
                "scenario_count": len(cell),
                "by_method": {
                    method: _summarize(cell, method)
                    for method in METHODS
                },
                "all_methods_reference_feasible_count": len(cell_interactions),
                "mean_joint_cost_interaction": (
                    statistics.fmean(cell_interactions) if cell_interactions else None
                ),
            }
    return {
        "schema_version": "race-v2-combined-misspecification-0.1.0",
        "methodology": {
            "artifact_ids": list(ARTIFACT_IDS),
            "dependency_edges": [["A", "B"], ["B", "C"]],
            "joint_ab_values": list(joint_values),
            "completeness_targets": list(target_values),
            "context_logit_shifts": list(context_shifts),
            "recompute_logit_shifts": list(recompute_shifts),
            "reference_context_probabilities": dict(REFERENCE_CONTEXT_PROBABILITIES),
            "reference_recompute_reliability": dict(REFERENCE_RECOMPUTE_BY_CONTEXT),
            "perturbations": {
                "context": "additive log-odds shift to healthy-context probability",
                "recompute": "same additive log-odds shift to each artifact/context success probability",
            },
            "methods": list(METHODS),
            "evaluation_distribution": "fixed reference context and recompute reliability",
            "scenarios_use_exact_enumeration": True,
            "monte_carlo": False,
            "synthetic_parameters": True,
            "plan_evaluations": len(rows) * len(METHODS) * 8,
            "cost_interaction_definition": (
                "joint regret minus context-only regret minus recompute-only regret; "
                "computed only when all four methods are reference-feasible"
            ),
        },
        "summary": {
            "scenario_count": len(rows),
            "by_method": summary,
            "by_shift_pair": by_shift_pair,
            "all_methods_reference_feasible_count": len(interactions),
            "mean_joint_cost_interaction": (
                statistics.fmean(interactions) if interactions else None
            ),
            "minimum_joint_cost_interaction": min(interactions) if interactions else None,
            "maximum_joint_cost_interaction": max(interactions) if interactions else None,
        },
        "results": rows,
    }
