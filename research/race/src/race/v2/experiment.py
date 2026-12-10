"""Paired, reproducible evaluation for RACE v2 recovery policies.

The runner separates the belief supplied to a policy from the evaluator's
reference belief. This allows approximation baselines to be judged against
the same reference distribution without exposing it to the policy.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
import random
import statistics
from typing import Any, Iterable

from race.v2.baselines import (
    deterministic_threshold_recovery,
    independent_integrity_belief,
    optimize_independent_integrity_approximation,
    preserve_all,
    recompute_all,
)
from race.v2.evaluation import (
    RecoveryCostModel,
    ReliabilityTargets,
    evaluate_recovery,
)
from race.v2.optimizer import OptimizationStatus, optimize_recovery
from race.v2.probability_models import (
    JointIntegrityBelief,
    SharedExecutionContext,
)
from race.v2.transition_engine import (
    DependencyGraph,
    RecomputeReliability,
    RecoveryPlan,
    exact_transition,
)


METHODS = (
    "preserve_all",
    "recompute_all",
    "deterministic_threshold",
    "independent_integrity",
    "joint_stochastic_race",
)


@dataclass(frozen=True, slots=True)
class RecoveryScenario:
    """One paired scenario and its evaluator-only reference belief."""

    scenario_id: str
    group_id: str
    observed_belief: JointIntegrityBelief
    graph: DependencyGraph
    execution_context: SharedExecutionContext
    recompute_reliability: RecomputeReliability
    cost_model: RecoveryCostModel
    task_artifact_id: str
    critical_artifact_ids: tuple[str, ...]
    targets: ReliabilityTargets = ReliabilityTargets()
    reference_belief: JointIntegrityBelief | None = None
    deterministic_threshold: float = 0.5

    def __post_init__(self) -> None:
        if not isinstance(self.scenario_id, str) or not self.scenario_id.strip():
            raise ValueError("scenario_id must be a non-empty string")
        if not isinstance(self.group_id, str) or not self.group_id.strip():
            raise ValueError("group_id must be a non-empty string")
        if set(self.observed_belief.artifact_ids) != set(self.graph.artifact_ids):
            raise ValueError("observed belief and graph must contain the same artifacts")
        reference = self.observed_belief if self.reference_belief is None else self.reference_belief
        if set(reference.artifact_ids) != set(self.graph.artifact_ids):
            raise ValueError("reference belief and graph must contain the same artifacts")
        if set(self.cost_model.artifact_ids) != set(self.graph.artifact_ids):
            raise ValueError("cost model and graph must contain the same artifacts")
        if self.task_artifact_id not in self.graph.artifact_ids:
            raise KeyError(f"unknown task artifact ID: {self.task_artifact_id}")
        if set(self.critical_artifact_ids).difference(self.graph.artifact_ids):
            raise KeyError("critical artifact IDs must belong to the graph")
        if isinstance(self.deterministic_threshold, bool) or not isinstance(
            self.deterministic_threshold, (int, float)
        ):
            raise TypeError("deterministic_threshold must be a real number")
        threshold = float(self.deterministic_threshold)
        if not math.isfinite(threshold) or not 0.0 <= threshold <= 1.0:
            raise ValueError("deterministic_threshold must be finite and between 0 and 1")
        object.__setattr__(self, "critical_artifact_ids", tuple(self.critical_artifact_ids))
        object.__setattr__(self, "reference_belief", reference)
        object.__setattr__(self, "deterministic_threshold", threshold)


def _scenario_manifest(scenario: RecoveryScenario) -> dict[str, Any]:
    """Serialize policy-visible and evaluator-only scenario inputs separately."""
    return {
        "scenario_id": scenario.scenario_id,
        "group_id": scenario.group_id,
        "graph": {
            "artifact_ids": list(scenario.graph.artifact_ids),
            "prerequisites": {
                artifact_id: list(parents)
                for artifact_id, parents in scenario.graph.prerequisites.items()
            },
        },
        "policy_visible": {
            "observed_joint_belief": [
                {"state": list(state), "probability": probability}
                for state, probability in scenario.observed_belief.probabilities.items()
            ],
        },
        "evaluator_only": {
            "reference_joint_belief": [
                {"state": list(state), "probability": probability}
                for state, probability in scenario.reference_belief.probabilities.items()
            ],
        },
        "execution_context": [
            {"name": state.name, "probability": state.probability}
            for state in scenario.execution_context
        ],
        "recompute_reliability": {
            artifact_id: dict(contexts)
            for artifact_id, contexts in scenario.recompute_reliability.probabilities.items()
        },
        "costs": {
            "preserve": dict(scenario.cost_model.preserve_costs),
            "recompute": dict(scenario.cost_model.recompute_costs),
        },
        "task_artifact_id": scenario.task_artifact_id,
        "critical_artifact_ids": list(scenario.critical_artifact_ids),
        "targets": {
            "task": scenario.targets.task,
            "critical": scenario.targets.critical,
            "all_artifacts": scenario.targets.all_artifacts,
            "action_budget": scenario.targets.action_budget,
        },
        "deterministic_threshold": scenario.deterministic_threshold,
    }


def _stable_seed(master_seed: int, scenario_id: str, method: str) -> int:
    payload = f"{master_seed}|{scenario_id}|{method}".encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def _sample_belief(
    belief: JointIntegrityBelief, *, sample_count: int, seed: int
) -> dict[str, Any]:
    rng = random.Random(seed)
    states = tuple(belief.probabilities.items())
    cumulative: list[tuple[float, tuple[bool, ...]]] = []
    running = 0.0
    for values, probability in states:
        running += probability
        cumulative.append((running, values))

    counts = {values: 0 for values, _ in states}
    all_success = 0
    # The returned state distribution is sampled here; event rates are added
    # by the caller because task/critical events are scenario-specific.
    for _ in range(sample_count):
        draw = rng.random()
        selected = cumulative[-1][1]
        for upper, values in cumulative:
            if draw <= upper:
                selected = values
                break
        counts[selected] = counts.get(selected, 0) + 1
        if all(selected):
            all_success += 1
    return {
        "sample_count": sample_count,
        "state_counts": [
            {"state": list(values), "count": count}
            for values, count in counts.items()
            if count
        ],
        "all_artifact_success_rate": all_success / sample_count,
    }


def _normal_group_summary(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {
            "group_count": 0,
            "mean": None,
            "standard_error": None,
            "ci95_low": None,
            "ci95_high": None,
        }
    mean = statistics.fmean(values)
    if len(values) < 2:
        return {
            "group_count": len(values),
            "mean": mean,
            "standard_error": None,
            "ci95_low": None,
            "ci95_high": None,
        }
    standard_error = statistics.stdev(values) / math.sqrt(len(values))
    return {
        "group_count": len(values),
        "mean": mean,
        "standard_error": standard_error,
        "ci95_low": mean - 1.96 * standard_error,
        "ci95_high": mean + 1.96 * standard_error,
    }


def _plan_for_method(
    method: str,
    scenario: RecoveryScenario,
    *,
    max_plans: int,
) -> tuple[RecoveryPlan | None, str, int | None, int | None]:
    observed = scenario.observed_belief
    common = {
        "task_artifact_id": scenario.task_artifact_id,
        "critical_artifact_ids": scenario.critical_artifact_ids,
        "cost_model": scenario.cost_model,
        "targets": scenario.targets,
        "max_plans": max_plans,
    }
    if method == "preserve_all":
        return preserve_all(scenario.graph), "fixed_policy", None, None
    if method == "recompute_all":
        return recompute_all(scenario.graph), "fixed_policy", None, None
    if method == "deterministic_threshold":
        return (
            deterministic_threshold_recovery(
                observed, scenario.graph,
                recompute_below=scenario.deterministic_threshold,
            ),
            "fixed_policy",
            None,
            None,
        )
    if method == "independent_integrity":
        result = optimize_independent_integrity_approximation(
            observed,
            scenario.execution_context,
            scenario.graph,
            scenario.recompute_reliability,
            **common,
        )
    elif method == "joint_stochastic_race":
        result = optimize_recovery(
            observed,
            scenario.execution_context,
            scenario.graph,
            scenario.recompute_reliability,
            **common,
        )
    else:
        raise ValueError(f"unknown method: {method}")
    if result.status is OptimizationStatus.INFEASIBLE:
        return None, result.status.value, result.plans_evaluated, result.feasible_plan_count
    return (
        result.selected_plan,
        result.status.value,
        result.plans_evaluated,
        result.feasible_plan_count,
    )


def run_paired_experiment(
    scenarios: Iterable[RecoveryScenario],
    *,
    master_seed: int,
    samples_per_plan: int = 2_000,
    max_plans: int = 1_000_000,
    methods: tuple[str, ...] = METHODS,
) -> dict[str, Any]:
    """Run each method on each scenario and evaluate plans under one reference.

    Sampling estimates the evaluator-model outcome distribution. It is not
    ground-truth field evidence. Statistical summaries use scenario groups,
    not individual Monte Carlo draws, as the independent unit.
    """
    if isinstance(master_seed, bool) or not isinstance(master_seed, int):
        raise TypeError("master_seed must be an integer")
    if isinstance(samples_per_plan, bool) or not isinstance(samples_per_plan, int):
        raise TypeError("samples_per_plan must be an integer")
    if samples_per_plan < 1:
        raise ValueError("samples_per_plan must be at least 1")
    if isinstance(max_plans, bool) or not isinstance(max_plans, int) or max_plans < 1:
        raise ValueError("max_plans must be a positive integer")
    selected_methods = tuple(methods)
    if not selected_methods or len(set(selected_methods)) != len(selected_methods):
        raise ValueError("methods must be non-empty and unique")
    unknown_methods = set(selected_methods).difference(METHODS)
    if unknown_methods:
        raise ValueError(f"unknown methods: {sorted(unknown_methods)}")

    scenario_list = tuple(scenarios)
    if not scenario_list:
        raise ValueError("at least one scenario is required")
    scenario_ids = [scenario.scenario_id for scenario in scenario_list]
    if len(set(scenario_ids)) != len(scenario_ids):
        raise ValueError("scenario_id values must be unique")

    scenario_records: list[dict[str, Any]] = []
    group_method_values: dict[str, dict[str, list[float]]] = {
        method: {} for method in selected_methods
    }
    for scenario in scenario_list:
        # Exact oracle is computed from the evaluator-only reference belief.
        oracle = optimize_recovery(
            scenario.reference_belief,
            scenario.execution_context,
            scenario.graph,
            scenario.recompute_reliability,
            task_artifact_id=scenario.task_artifact_id,
            critical_artifact_ids=scenario.critical_artifact_ids,
            cost_model=scenario.cost_model,
            targets=scenario.targets,
            max_plans=max_plans,
        )
        for method in selected_methods:
            plan, planner_status, plans_evaluated, feasible_plan_count = _plan_for_method(
                method, scenario, max_plans=max_plans
            )
            sample_seed = _stable_seed(master_seed, scenario.scenario_id, method)
            record: dict[str, Any] = {
                "scenario_id": scenario.scenario_id,
                "group_id": scenario.group_id,
                "method": method,
                "planner_status": planner_status,
                "selected_actions": None,
                "planner_predicted_reliability": None,
                "reference_predicted_reliability": None,
                "sample_seed": sample_seed,
                "sampled_reference_outcomes": None,
                "reference_feasible": None,
                "direct_cost": None,
                "recompute_count": None,
                "oracle_status": oracle.status.value,
                "oracle_cost": None if oracle.evaluation is None else oracle.evaluation.direct_action_cost,
                "cost_regret": None,
                "plans_evaluated": plans_evaluated,
                "feasible_plan_count": feasible_plan_count,
            }
            if plan is not None:
                final_belief = exact_transition(
                    scenario.reference_belief,
                    scenario.execution_context,
                    scenario.graph,
                    plan,
                    scenario.recompute_reliability,
                )
                evaluation = evaluate_recovery(
                    final_belief,
                    plan,
                    task_artifact_id=scenario.task_artifact_id,
                    critical_artifact_ids=scenario.critical_artifact_ids,
                    cost_model=scenario.cost_model,
                    targets=scenario.targets,
                )
                planner_belief = scenario.observed_belief
                if method == "independent_integrity":
                    planner_belief = independent_integrity_belief(scenario.observed_belief)
                planner_final_belief = exact_transition(
                    planner_belief,
                    scenario.execution_context,
                    scenario.graph,
                    plan,
                    scenario.recompute_reliability,
                )
                planner_evaluation = evaluate_recovery(
                    planner_final_belief,
                    plan,
                    task_artifact_id=scenario.task_artifact_id,
                    critical_artifact_ids=scenario.critical_artifact_ids,
                    cost_model=scenario.cost_model,
                    targets=scenario.targets,
                )
                sampled = _sample_belief(
                    final_belief, sample_count=samples_per_plan, seed=sample_seed
                )
                artifact_ids = final_belief.artifact_ids
                task_index = artifact_ids.index(scenario.task_artifact_id)
                critical_indices = tuple(
                    artifact_ids.index(item) for item in scenario.critical_artifact_ids
                )
                state_counts = sampled["state_counts"]
                sampled_task = 0
                sampled_critical = 0
                for state_record in state_counts:
                    state = state_record["state"]
                    count = state_record["count"]
                    sampled_task += count if state[task_index] else 0
                    sampled_critical += count if all(state[index] for index in critical_indices) else 0
                sampled["task_success_rate"] = sampled_task / samples_per_plan
                sampled["critical_success_rate"] = sampled_critical / samples_per_plan
                record.update({
                    "selected_actions": {
                        artifact_id: action.value
                        for artifact_id, action in plan.actions.items()
                    },
                    "planner_predicted_reliability": {
                        "task": planner_evaluation.task_reliability,
                        "critical": planner_evaluation.critical_reliability,
                        "all_artifacts": planner_evaluation.all_artifact_reliability,
                    },
                    "reference_predicted_reliability": {
                        "task": evaluation.task_reliability,
                        "critical": evaluation.critical_reliability,
                        "all_artifacts": evaluation.all_artifact_reliability,
                    },
                    "sampled_reference_outcomes": sampled,
                    "reference_feasible": evaluation.feasible,
                    "direct_cost": evaluation.direct_action_cost,
                    "recompute_count": evaluation.recompute_count,
                    "cost_regret": (
                        None
                        if oracle.evaluation is None or not evaluation.feasible
                        else evaluation.direct_action_cost - oracle.evaluation.direct_action_cost
                    ),
                })
                if evaluation.feasible:
                    group_method_values[method].setdefault(scenario.group_id, []).append(
                        evaluation.direct_action_cost
                    )
            scenario_records.append(record)

    summaries: dict[str, Any] = {}
    for method in selected_methods:
        group_cost_means = [
            statistics.fmean(costs)
            for costs in group_method_values[method].values()
        ]
        records = [item for item in scenario_records if item["method"] == method]
        feasible = [item for item in records if item["reference_feasible"] is True]
        summaries[method] = {
            "scenario_count": len(records),
            "selected_plan_count": sum(item["selected_actions"] is not None for item in records),
            "infeasible_plan_count": sum(item["selected_actions"] is None for item in records),
            "reference_feasible_count": len(feasible),
            "reference_infeasible_plan_count": sum(
                item["reference_feasible"] is False for item in records
            ),
            "mean_reference_predicted_task_reliability": (
                statistics.fmean(item["reference_predicted_reliability"]["task"] for item in feasible)
                if feasible else None
            ),
            "mean_reference_predicted_critical_reliability": (
                statistics.fmean(item["reference_predicted_reliability"]["critical"] for item in feasible)
                if feasible else None
            ),
            "mean_reference_predicted_all_artifact_reliability": (
                statistics.fmean(item["reference_predicted_reliability"]["all_artifacts"] for item in feasible)
                if feasible else None
            ),
            "mean_direct_cost": (
                statistics.fmean(item["direct_cost"] for item in feasible)
                if feasible else None
            ),
            "mean_cost_regret": (
                statistics.fmean(item["cost_regret"] for item in feasible if item["cost_regret"] is not None)
                if any(item["cost_regret"] is not None for item in feasible) else None
            ),
            "group_level_direct_cost": _normal_group_summary(group_cost_means),
        }

    return {
        "manifest": {
            "schema_version": "race-v2-paired-experiment-0.1.0",
            "master_seed": master_seed,
            "samples_per_plan": samples_per_plan,
            "max_plans": max_plans,
            "methods": list(selected_methods),
            "scenario_count": len(scenario_list),
            "independent_group_count": len({item.group_id for item in scenario_list}),
            "sampling_interpretation": (
                "Monte Carlo draws sample the evaluator reference model; "
                "they are not independent scenarios or external ground truth."
            ),
            "confidence_interval": (
                "Normal-approximation 95% interval over independent group means; "
                "interpret cautiously for small group counts."
            ),
        },
        "scenario_manifest": [_scenario_manifest(item) for item in scenario_list],
        "scenario_results": scenario_records,
        "method_summaries": summaries,
    }
