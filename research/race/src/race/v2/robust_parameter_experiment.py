"""Exact factorial comparison of nominal and robust parameter recovery (M6.5-D)."""

from __future__ import annotations

from itertools import product
import math
import statistics
from typing import Any, Iterable

from race.v2.evaluation import RecoveryCostModel, ReliabilityTargets
from race.v2.optimizer import OptimizationStatus
from race.v2.robust_optimizer import all_artifact_reliability, optimize_robust_recovery
from race.v2.robust_parameters import (
    PARAMETER_NAMES,
    ParameterInterval,
    RectangularAmbiguitySet,
    RobustParameterPoint,
    build_ambiguity_set,
)
from race.v2.transition_engine import DependencyGraph, RecoveryAction, RecoveryPlan

ARTIFACT_IDS = ("A", "B", "C")
METHODS = ("oracle_joint", "nominal_joint", "robust_joint", "nominal_independent")
DEFAULT_Q_VALUES = (0.80, 0.85, 0.90)
DEFAULT_GAMMAS = (0.70, 0.75, 0.80, 0.85, 0.90)
DEFAULT_Q_BIASES = (-0.02, 0.0, 0.02)
DEFAULT_LOGIT_SHIFTS = (-0.5, 0.0, 0.5)
DEFAULT_WIDTHS = (0.5, 1.0, 1.5)
_REFERENCE_MU = 0.90
_REFERENCE_RHO_H = 0.99
_REFERENCE_RHO_D = 0.20
_COSTS = RecoveryCostModel(
    preserve_costs={"A": 0.0, "B": 0.0, "C": 0.0},
    recompute_costs={"A": 1.5, "B": 1.0, "C": 0.7},
)
_GRAPH = DependencyGraph({"A": (), "B": ("A",), "C": ("B",)})


def _validated_grid(values: Iterable[float], *, name: str, probability: bool = False) -> tuple[float, ...]:
    result = tuple(values)
    if not result:
        raise ValueError(f"{name} must not be empty")
    normalized = []
    for value in result:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} values must be real numbers")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"{name} values must be finite")
        if probability and not 0.0 <= number <= 1.0:
            raise ValueError(f"{name} values must lie in [0, 1]")
        if not probability and not -20.0 <= number <= 20.0:
            raise ValueError(f"{name} values must lie in [-20, 20]")
        normalized.append(number)
    if len(set(normalized)) != len(normalized):
        raise ValueError(f"{name} values must be unique")
    return tuple(normalized)


def _logit(probability: float) -> float:
    return math.log(probability / (1.0 - probability))


def _sigmoid(value: float) -> float:
    if value >= 0:
        z = math.exp(-value)
        return 1.0 / (1.0 + z)
    z = math.exp(value)
    return z / (1.0 + z)


def _reference_point(q: float) -> RobustParameterPoint:
    return RobustParameterPoint(
        q=q, mu=_REFERENCE_MU,
        rho_a_healthy=_REFERENCE_RHO_H, rho_a_degraded=_REFERENCE_RHO_D,
        rho_b_healthy=_REFERENCE_RHO_H, rho_b_degraded=_REFERENCE_RHO_D,
        rho_c_healthy=_REFERENCE_RHO_H, rho_c_degraded=_REFERENCE_RHO_D,
    )


def _estimated_point(q: float, q_bias: float, context_shift: float, recompute_shift: float) -> RobustParameterPoint:
    q_hat = min(0.90, max(0.80, q + q_bias))
    mu_hat = _sigmoid(_logit(_REFERENCE_MU) + context_shift)
    rho_h = _sigmoid(_logit(_REFERENCE_RHO_H) + recompute_shift)
    rho_d = _sigmoid(_logit(_REFERENCE_RHO_D) + recompute_shift)
    return RobustParameterPoint(
        q=q_hat, mu=mu_hat,
        rho_a_healthy=rho_h, rho_a_degraded=rho_d,
        rho_b_healthy=rho_h, rho_b_degraded=rho_d,
        rho_c_healthy=rho_h, rho_c_degraded=rho_d,
    )


def _independent_point(estimated: RobustParameterPoint) -> RobustParameterPoint:
    """Factorize the estimated A/B marginals: q = 0.9 * 0.9 = 0.81."""
    values = estimated.as_mapping()
    values["q"] = 0.81
    return RobustParameterPoint.from_mapping(values)


def _nominal_optimize(point: RobustParameterPoint, gamma: float) -> dict[str, Any]:
    """Exact eight-plan point-estimate optimizer with the M6.5 tie-break."""
    candidates = []
    feasible_count = 0
    for actions in product(
        (RecoveryAction.PRESERVE, RecoveryAction.RECOMPUTE), repeat=3
    ):
        plan = RecoveryPlan(dict(zip(ARTIFACT_IDS, actions)))
        reliability = all_artifact_reliability(plan, point)
        cost = math.fsum(
            _COSTS.action_cost(artifact, action)
            for artifact, action in plan.actions.items()
        )
        if reliability + 1e-12 < gamma:
            continue
        feasible_count += 1
        recomputes = sum(action is RecoveryAction.RECOMPUTE for action in actions)
        signature = tuple(0 if action is RecoveryAction.PRESERVE else 1 for action in actions)
        candidates.append(((cost, recomputes, signature), plan, reliability, cost))
    if not candidates:
        return {
            "planner_status": OptimizationStatus.INFEASIBLE.value,
            "plan": None, "predicted_reliability": None,
            "direct_cost": None, "feasible_plan_count": 0,
            "plans_evaluated": 8,
        }
    _, plan, reliability, cost = min(candidates, key=lambda item: item[0])
    return {
        "planner_status": OptimizationStatus.OPTIMAL.value,
        "plan": plan, "predicted_reliability": reliability,
        "direct_cost": cost, "feasible_plan_count": feasible_count,
        "plans_evaluated": 8,
    }


def _plan_actions(plan: RecoveryPlan | None) -> dict[str, str] | None:
    if plan is None:
        return None
    return {artifact: action.value for artifact, action in plan.actions.items()}


def _evaluate_selected(
    planned: dict[str, Any],
    reference: RobustParameterPoint,
    gamma: float,
    *,
    robust_lower: float | None = None,
    vertex_count: int | None = None,
) -> dict[str, Any]:
    plan = planned["plan"]
    if plan is None:
        return {
            "planner_status": planned["planner_status"],
            "selected_actions": None,
            "planner_predicted_all_artifact_reliability": None,
            "robust_lower_all_artifact_reliability": robust_lower,
            "reference_all_artifact_reliability": None,
            "reference_feasible": None,
            "direct_cost": None,
            "plans_evaluated": planned["plans_evaluated"],
            "feasible_plan_count": planned["feasible_plan_count"],
            "vertices_evaluated_per_plan": vertex_count,
        }
    reference_reliability = all_artifact_reliability(plan, reference)
    return {
        "planner_status": planned["planner_status"],
        "selected_actions": _plan_actions(plan),
        "planner_predicted_all_artifact_reliability": planned["predicted_reliability"],
        "robust_lower_all_artifact_reliability": robust_lower,
        "reference_all_artifact_reliability": reference_reliability,
        "reference_feasible": reference_reliability + 1e-12 >= gamma,
        "direct_cost": planned["direct_cost"],
        "plans_evaluated": planned["plans_evaluated"],
        "feasible_plan_count": planned["feasible_plan_count"],
        "vertices_evaluated_per_plan": vertex_count,
    }


def _contains(ambiguity: RectangularAmbiguitySet, point: RobustParameterPoint) -> bool:
    return all(
        interval.lower - 1e-12 <= getattr(point, name) <= interval.upper + 1e-12
        for name, interval in zip(PARAMETER_NAMES, ambiguity.intervals)
    )


def _summarize(rows: list[dict[str, Any]], method: str) -> dict[str, Any]:
    outcomes = [row[method] for row in rows]
    oracle = [row["oracle_joint"] for row in rows]
    regrets = [
        item["direct_cost"] - base["direct_cost"]
        for item, base in zip(outcomes, oracle)
        if item["reference_feasible"] is True and base["reference_feasible"] is True
    ]
    selected = [item for item in outcomes if item["planner_status"] == "optimal"]
    nominal = [row["nominal_joint"] for row in rows]
    paired_vs_nominal = [
        item["direct_cost"] - baseline["direct_cost"]
        for item, baseline in zip(outcomes, nominal)
        if item["reference_feasible"] is True and baseline["reference_feasible"] is True
    ]
    return {
        "scenario_count": len(rows),
        "selected_plan_count": len(selected),
        "planner_infeasible_count": sum(item["planner_status"] == "infeasible" for item in outcomes),
        "reference_feasible_selected_count": sum(item["reference_feasible"] is True for item in outcomes),
        "false_feasible_count": sum(
            item["planner_status"] == "optimal" and item["reference_feasible"] is False
            for item in outcomes
        ),
        "false_infeasible_count": sum(
            item["planner_status"] == "infeasible" and base["reference_feasible"] is True
            for item, base in zip(outcomes, oracle)
        ),
        "decision_disagreement_count": sum(
            item["selected_actions"] != base["selected_actions"]
            for item, base in zip(outcomes, oracle)
        ),
        "paired_reference_feasible_count": len(regrets),
        "mean_cost_regret_vs_oracle": statistics.fmean(regrets) if regrets else None,
        "maximum_cost_regret_vs_oracle": max(regrets) if regrets else None,
        "paired_vs_nominal_reference_feasible_count": len(paired_vs_nominal),
        "mean_direct_cost_difference_vs_nominal_joint": (
            statistics.fmean(paired_vs_nominal) if paired_vs_nominal else None
        ),
        "mean_direct_cost_on_reference_feasible_selected": (
            statistics.fmean(item["direct_cost"] for item in outcomes if item["reference_feasible"] is True)
            if any(item["reference_feasible"] is True for item in outcomes) else None
        ),
    }


def run_robust_parameter_experiment(
    *,
    q_values: Iterable[float] = DEFAULT_Q_VALUES,
    completeness_targets: Iterable[float] = DEFAULT_GAMMAS,
    q_biases: Iterable[float] = DEFAULT_Q_BIASES,
    context_logit_shifts: Iterable[float] = DEFAULT_LOGIT_SHIFTS,
    recompute_logit_shifts: Iterable[float] = DEFAULT_LOGIT_SHIFTS,
    ambiguity_widths: Iterable[float] = DEFAULT_WIDTHS,
) -> dict[str, Any]:
    """Run the complete deterministic M6.5 factorial experiment."""
    qs = _validated_grid(q_values, name="q_values", probability=True)
    gammas = _validated_grid(completeness_targets, name="completeness_targets", probability=True)
    biases = _validated_grid(q_biases, name="q_biases")
    context_shifts = _validated_grid(context_logit_shifts, name="context_logit_shifts")
    recompute_shifts = _validated_grid(recompute_logit_shifts, name="recompute_logit_shifts")
    widths = _validated_grid(ambiguity_widths, name="ambiguity_widths")
    if any(not 0.80 <= q <= 0.90 for q in qs):
        raise ValueError("q_values must lie in the M6.5 support [0.8, 0.9]")
    if any(width <= 0 for width in widths):
        raise ValueError("ambiguity widths must be positive")

    rows: list[dict[str, Any]] = []
    scenario_manifest: list[dict[str, Any]] = []
    for qi, q in enumerate(qs):
        for gi, gamma in enumerate(gammas):
            for bi, q_bias in enumerate(biases):
                for ci, context_shift in enumerate(context_shifts):
                    for ri, recompute_shift in enumerate(recompute_shifts):
                        for wi, width in enumerate(widths):
                            scenario_id = (
                                f"q-{qi:02d}__gamma-{gi:02d}__qb-{bi:02d}"
                                f"__ctx-{ci:02d}__recomp-{ri:02d}__width-{wi:02d}"
                            )
                            reference = _reference_point(q)
                            estimate = _estimated_point(q, q_bias, context_shift, recompute_shift)
                            ambiguity = build_ambiguity_set(estimate, width_multiplier=width)
                            covered = _contains(ambiguity, reference)

                            oracle_plan = _nominal_optimize(reference, gamma)
                            nominal_plan = _nominal_optimize(estimate, gamma)
                            independent_plan = _nominal_optimize(_independent_point(estimate), gamma)
                            robust_result = optimize_robust_recovery(
                                ambiguity, _GRAPH, cost_model=_COSTS,
                                targets=ReliabilityTargets(all_artifacts=gamma),
                            )
                            robust_plan = {
                                "planner_status": robust_result.status.value,
                                "plan": robust_result.selected_plan,
                                "predicted_reliability": (
                                    all_artifact_reliability(robust_result.selected_plan, estimate)
                                    if robust_result.selected_plan is not None else None
                                ),
                                "direct_cost": robust_result.direct_action_cost,
                                "feasible_plan_count": robust_result.feasible_plan_count,
                                "plans_evaluated": robust_result.plans_evaluated,
                            }

                            outcomes = {
                                "oracle_joint": _evaluate_selected(oracle_plan, reference, gamma),
                                "nominal_joint": _evaluate_selected(nominal_plan, reference, gamma),
                                "robust_joint": _evaluate_selected(
                                    robust_plan, reference, gamma,
                                    robust_lower=robust_result.worst_case_all_artifact_reliability,
                                    vertex_count=robust_result.vertices_per_plan,
                                ),
                                "nominal_independent": _evaluate_selected(independent_plan, reference, gamma),
                            }
                            oracle_feasible = outcomes["oracle_joint"]["reference_feasible"] is True
                            row = {
                                "scenario_id": scenario_id,
                                "factor_indices": {
                                    "q": qi, "gamma": gi, "q_bias": bi,
                                    "context_shift": ci, "recompute_shift": ri, "width": wi,
                                },
                                "factors": {
                                    "true_q": q, "gamma": gamma, "q_bias": q_bias,
                                    "context_logit_shift": context_shift,
                                    "recompute_logit_shift": recompute_shift,
                                    "ambiguity_width_multiplier": width,
                                },
                                "estimated_parameters": estimate.as_mapping(),
                                "ambiguity_intervals": {
                                    name: {"lower": interval.lower, "upper": interval.upper}
                                    for name, interval in zip(PARAMETER_NAMES, ambiguity.intervals)
                                },
                                "true_parameter_covered": covered,
                                "oracle_reference_feasible": oracle_feasible,
                                **outcomes,
                            }
                            for method in METHODS:
                                item = outcomes[method]
                                item["decision_disagreement_vs_oracle"] = (
                                    item["selected_actions"] != outcomes["oracle_joint"]["selected_actions"]
                                )
                                item["false_feasible"] = (
                                    item["planner_status"] == "optimal"
                                    and item["reference_feasible"] is False
                                )
                                item["false_infeasible"] = (
                                    item["planner_status"] == "infeasible" and oracle_feasible
                                )
                                item["paired_cost_regret_vs_oracle"] = (
                                    item["direct_cost"] - outcomes["oracle_joint"]["direct_cost"]
                                    if item["reference_feasible"] is True and oracle_feasible else None
                                )
                            rows.append(row)
                            scenario_manifest.append({
                                "scenario_id": scenario_id,
                                "factor_indices": row["factor_indices"],
                                "factors": row["factors"],
                                "true_parameters": reference.as_mapping(),
                                "estimated_parameters": estimate.as_mapping(),
                                "ambiguity_intervals": row["ambiguity_intervals"],
                                "true_parameter_covered": covered,
                            })

    summaries = {method: _summarize(rows, method) for method in METHODS}
    factor_values = {
        "true_q": qs,
        "gamma": gammas,
        "q_bias": biases,
        "context_logit_shift": context_shifts,
        "recompute_logit_shift": recompute_shifts,
        "ambiguity_width_multiplier": widths,
    }
    by_factor: dict[str, Any] = {}
    for factor_name, values in factor_values.items():
        by_factor[factor_name] = {}
        for value_index, value in enumerate(values):
            cell = [
                row for row in rows
                if row["factor_indices"][{
                    "true_q": "q", "gamma": "gamma", "q_bias": "q_bias",
                    "context_logit_shift": "context_shift",
                    "recompute_logit_shift": "recompute_shift",
                    "ambiguity_width_multiplier": "width",
                }[factor_name]] == value_index
            ]
            by_factor[factor_name][str(value)] = {
                "scenario_count": len(cell),
                "by_method": {
                    method: _summarize(cell, method) for method in METHODS
                },
                "ambiguity_coverage_count": sum(
                    row["true_parameter_covered"] for row in cell
                ),
            }
    covered_rows = [row for row in rows if row["true_parameter_covered"]]
    robust_covered = [row["robust_joint"] for row in covered_rows]
    robust_uncovered = [row["robust_joint"] for row in rows if not row["true_parameter_covered"]]
    summary = {
        "scenario_count": len(rows),
        "method_count": len(METHODS),
        "by_method": summaries,
        "by_factor": by_factor,
        "ambiguity_coverage": {
            "covered_scenario_count": len(covered_rows),
            "uncovered_scenario_count": len(rows) - len(covered_rows),
            "coverage_fraction": len(covered_rows) / len(rows),
        },
        "robust_conditional_diagnostics": {
            "covered_scenario_count": len(covered_rows),
            "false_feasible_when_covered_count": sum(
                item["false_feasible"] for item in robust_covered
            ),
            "infeasible_when_oracle_feasible_and_covered_count": sum(
                item["false_infeasible"] for item in robust_covered
            ),
            "false_feasible_when_uncovered_count": sum(
                item["false_feasible"] for item in robust_uncovered
            ),
        },
    }
    return {
        "schema_version": "race-v2-m65-robust-parameter-experiment-0.1.0",
        "methodology": {
            "study": "M6.5-D controlled robust-versus-nominal factorial experiment",
            "artifact_ids": list(ARTIFACT_IDS),
            "dependency_edges": [["A", "B"], ["B", "C"]],
            "methods": list(METHODS),
            "q_values": list(qs),
            "completeness_targets": list(gammas),
            "q_biases": list(biases),
            "context_logit_shifts": list(context_shifts),
            "recompute_logit_shifts": list(recompute_shifts),
            "ambiguity_widths": list(widths),
            "reference_mu": _REFERENCE_MU,
            "reference_recompute_healthy": _REFERENCE_RHO_H,
            "reference_recompute_degraded": _REFERENCE_RHO_D,
            "costs": {"A": 1.5, "B": 1.0, "C": 0.7},
            "independent_approximation": "factorized initial A/B marginals, q=0.81; all other estimated parameters unchanged",
            "evaluation_model": "same true reference parameter point for every method within a scenario",
            "exact_enumeration": True,
            "monte_carlo": False,
            "synthetic_parameters": True,
            "ambiguity_radii_are_confidence_intervals": False,
            "robust_guarantee_condition": "true parameter point lies in the ambiguity set and the specified transition model is correct",
            "plan_evaluations": len(rows) * len(METHODS) * 8,
            "robust_vertex_evaluations": sum(
                row["robust_joint"]["vertices_evaluated_per_plan"] * 8
                for row in rows
            ),
        },
        "summary": summary,
        "scenario_manifest": scenario_manifest,
        "results": rows,
    }
