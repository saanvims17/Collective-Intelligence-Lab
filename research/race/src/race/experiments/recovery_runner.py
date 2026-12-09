"""Controlled synthetic execution of recovery strategies.

The policy receives only an agent-visible observation and declared task
semantics. The executor joins oracle labels only after decisions are fixed,
then records deterministic synthetic action outcomes and costs.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Iterable, Mapping

from race.evaluation.recovery import (
    ArtifactRecoveryOutcome,
    RecoveryCost,
    RecoveryMethod,
    RecoveryRun,
)
from race.faults.models import AgentArtifactView
from race.recovery.planner import RecoveryAction
from race.recovery.conditioned_strategy import PosteriorConditionedRecoveryStrategy
from race.recovery.strategies import (
    SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS,
    RecoveryDecision,
    StrategyContext,
    build_recovery_strategy,
)


DEFAULT_METHODS = tuple(RecoveryMethod)


@dataclass(frozen=True)
class ControlledRecoveryExecution:
    run: RecoveryRun
    policy_version: str
    decisions: tuple[RecoveryDecision, ...]
    strategy_notes: tuple[str, ...]
    # Backward-compatible plan metric remains all-artifact success.
    predicted_plan_success_probability: float | None = None
    predicted_task_success_probability: float | None = None
    predicted_objective_success_probability: float | None = None
    predicted_all_artifact_success_probability: float | None = None
    objective_scope_id: str = "TASK_ONLY"
    objective_artifact_ids: tuple[str, ...] = ("final_result",)
    objective_reliability_margin: float | None = None
    minimum_all_artifact_reliability: float | None = None
    all_artifact_reliability_margin: float | None = None
    reliability_target: float | None = None
    expected_recovery_cost: float | None = None
    optimizer_version: str | None = None
    evaluated_combinations: int = 0
    feasible_combinations: int = 0
    posterior_state_count: int = 0
    validity_model_version: str | None = None
    recovery_model_version: str | None = None
    conditioned_model_parameters: dict[str, float] | None = None

    @property
    def realized_plan_success(self) -> bool:
        """Whether every artifact action produced a valid final artifact."""
        return all(item.finally_valid for item in self.run.artifact_outcomes)

    @property
    def realized_objective_success(self) -> bool:
        """Whether every artifact in the declared objective scope is valid."""
        outcomes = {item.artifact_id: item.finally_valid for item in self.run.artifact_outcomes}
        return all(outcomes[item] for item in self.objective_artifact_ids)


def _topological_order(
    artifacts: dict[str, AgentArtifactView],
) -> tuple[str, ...]:
    children: dict[str, set[str]] = {item: set() for item in artifacts}
    indegree = {item: 0 for item in artifacts}
    for child, artifact in artifacts.items():
        for parent in artifact.dependencies:
            children[parent].add(child)
            indegree[child] += 1
    ready = sorted(item for item, degree in indegree.items() if degree == 0)
    order: list[str] = []
    while ready:
        current = ready.pop(0)
        order.append(current)
        for child in sorted(children[current]):
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)
                ready.sort()
    if len(order) != len(artifacts):
        raise ValueError("Observed artifact dependencies must form a DAG")
    return tuple(order)


def _execute_synthetic_actions(
    artifacts: dict[str, AgentArtifactView],
    decisions: tuple[RecoveryDecision, ...],
    initially_valid: dict[str, bool],
    semantic_dependency_pairs: tuple[tuple[str, str], ...],
) -> tuple[ArtifactRecoveryOutcome, ...]:
    """Apply the declared synthetic action semantics in dependency order.

    RECOMPUTE and ROLLBACK rebuild an artifact from its semantic prerequisites.
    PRESERVE, VERIFY, and COMPENSATE do not change artifact content validity.
    This is a deterministic simulator, not a real repository executor.
    """
    action_by_id = {item.artifact_id: item.action for item in decisions}
    semantic_parents: dict[str, set[str]] = {item: set() for item in artifacts}
    for parent, child in semantic_dependency_pairs:
        semantic_parents[child].add(parent)

    final_valid: dict[str, bool] = {}
    for artifact_id in _topological_order(artifacts):
        action = action_by_id[artifact_id]
        if action in {RecoveryAction.RECOMPUTE, RecoveryAction.ROLLBACK}:
            final_valid[artifact_id] = all(
                final_valid[parent] for parent in semantic_parents[artifact_id]
            )
        else:
            final_valid[artifact_id] = initially_valid[artifact_id]

    return tuple(
        ArtifactRecoveryOutcome(
            artifact_id=artifact_id,
            initially_valid=initially_valid[artifact_id],
            action=action_by_id[artifact_id],
            finally_valid=final_valid[artifact_id],
        )
        for artifact_id in sorted(artifacts)
    )


def _measure_synthetic_cost(
    decisions: tuple[RecoveryDecision, ...],
) -> RecoveryCost:
    counts = {
        action: sum(item.action == action for item in decisions)
        for action in RecoveryAction
    }
    return RecoveryCost(
        verification_cost=0.2 * counts[RecoveryAction.VERIFY],
        recomputation_cost=1.0 * counts[RecoveryAction.RECOMPUTE],
        recovery_cost=0.8 * counts[RecoveryAction.ROLLBACK],
        compensation_cost=0.6 * counts[RecoveryAction.COMPENSATE],
        tool_calls=(
            counts[RecoveryAction.VERIFY]
            + counts[RecoveryAction.RECOMPUTE]
            + counts[RecoveryAction.ROLLBACK]
            + counts[RecoveryAction.COMPENSATE]
        ),
        verification_runs=counts[RecoveryAction.VERIFY],
        latency_seconds=(
            0.01 * counts[RecoveryAction.PRESERVE]
            + 0.05 * counts[RecoveryAction.VERIFY]
            + 0.10 * counts[RecoveryAction.RECOMPUTE]
            + 0.08 * counts[RecoveryAction.ROLLBACK]
            + 0.06 * counts[RecoveryAction.COMPENSATE]
        ),
    )


def run_controlled_recovery(
    scenarios: Iterable[object],
    *,
    methods: Iterable[RecoveryMethod] = DEFAULT_METHODS,
    replicate_ids: Iterable[str] = ("rep-0",),
    reliability_target: float = 0.90,
    conditioned_strategy_kwargs: Mapping[str, float] | None = None,
    objective_scope_id: str = "TASK_ONLY",
    objective_artifact_ids: tuple[str, ...] | None = None,
) -> tuple[ControlledRecoveryExecution, ...]:
    """Run each selected strategy on each scenario/replicate.

    The strategy API is deliberately passed no scenario manifest, fault types,
    direct-corruption labels, or oracle invalidity labels. The evaluator/executor
    accesses oracle truth only after strategy decisions have been produced.
    """
    scenario_values = tuple(scenarios)
    method_values = tuple(methods)
    replicate_values = tuple(replicate_ids)
    if not scenario_values:
        raise ValueError("At least one benchmark scenario is required")
    if not method_values or any(not isinstance(item, RecoveryMethod) for item in method_values):
        raise ValueError("methods must contain RecoveryMethod values")
    if len(set(method_values)) != len(method_values):
        raise ValueError("methods must be unique")
    if not replicate_values or any(not item for item in replicate_values):
        raise ValueError("At least one non-empty replicate ID is required")
    if len(set(replicate_values)) != len(replicate_values):
        raise ValueError("replicate IDs must be unique")
    if len(replicate_values) != 1:
        raise ValueError(
            "This deterministic synthetic runner supports one replicate; "
            "repeated IDs would duplicate identical outcomes rather than add independent runs."
        )

    if not isinstance(objective_scope_id, str) or not objective_scope_id:
        raise ValueError("objective_scope_id must be a non-empty string")
    objective_ids = (
        tuple(objective_artifact_ids)
        if objective_artifact_ids is not None
        else ("final_result",)
    )
    if not objective_ids or len(set(objective_ids)) != len(objective_ids):
        raise ValueError("objective_artifact_ids must be unique and non-empty")
    if objective_artifact_ids is not None and RecoveryMethod.CONDITIONED_RACE not in method_values:
        raise ValueError("Explicit objective scopes require CONDITIONED_RACE")

    conditioned_kwargs = dict(conditioned_strategy_kwargs or {})
    allowed_conditioned_kwargs = {
        "minimum_all_artifact_reliability", "prior_probability_valid", "base_conditional_failure",
        "propagated_failure", "verifier_sensitivity", "verifier_specificity",
        "recompute_residual_failure", "failure_impact_cost",
    }
    unknown_conditioned_kwargs = set(conditioned_kwargs) - allowed_conditioned_kwargs
    if unknown_conditioned_kwargs:
        raise ValueError(
            f"Unknown conditioned strategy parameters: {sorted(unknown_conditioned_kwargs)}"
        )

    executions: list[ControlledRecoveryExecution] = []
    seen_scenarios: set[str] = set()
    for scenario in scenario_values:
        scenario_id = scenario.scenario_id
        if scenario_id in seen_scenarios:
            raise ValueError("Scenario IDs must be unique in one runner invocation")
        seen_scenarios.add(scenario_id)
        agent_view = dict(scenario.record.agent_view)
        context = StrategyContext(
            # Scenario IDs encode injected fault types; use an opaque group-level
            # task identifier so that label metadata cannot leak through the policy API.
            task_id=f"synthetic-task-{scenario.seed:08d}",
            artifacts=agent_view,
            semantic_dependency_pairs=SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS,
            required_artifact_ids=("final_result",),
        )

        for replicate_id in replicate_values:
            for method in method_values:
                if method == RecoveryMethod.CONDITIONED_RACE:
                    conditioned_result = PosteriorConditionedRecoveryStrategy(
                        reliability_target=reliability_target,
                        objective_artifact_ids=objective_ids,
                        **conditioned_kwargs,
                    ).decide(context)
                    decisions = conditioned_result.decisions
                    policy_version = conditioned_result.policy_version
                    strategy_notes = conditioned_result.notes
                    predicted_plan_success_probability = (
                        conditioned_result.predicted_plan_success_probability
                    )
                    predicted_task_success_probability = (
                        conditioned_result.predicted_task_success_probability
                    )
                    predicted_objective_success_probability = (
                        conditioned_result.predicted_objective_success_probability
                    )
                    objective_reliability_margin = conditioned_result.objective_reliability_margin
                    minimum_all_artifact_reliability = conditioned_result.minimum_all_artifact_reliability
                    all_artifact_reliability_margin = conditioned_result.all_artifact_reliability_margin
                    predicted_all_artifact_success_probability = (
                        conditioned_result.predicted_all_artifact_success_probability
                    )
                    conditioned_reliability_target = conditioned_result.reliability_target
                    expected_recovery_cost = conditioned_result.expected_recovery_cost
                    optimizer_version = conditioned_result.optimizer_version
                    evaluated_combinations = conditioned_result.evaluated_combinations
                    feasible_combinations = conditioned_result.feasible_combinations
                    posterior_state_count = len(conditioned_result.assessment.joint_states)
                    validity_model_version = conditioned_result.assessment.estimator_version
                    recovery_model_version = conditioned_result.recovery_model_version
                    conditioned_model_parameters = conditioned_result.model_parameters
                else:
                    strategy = build_recovery_strategy(
                        method, reliability_target=reliability_target
                    )
                    result = strategy.decide(context)
                    decisions = result.decisions
                    policy_version = result.policy_version
                    strategy_notes = result.notes
                    predicted_plan_success_probability = None
                    predicted_task_success_probability = None
                    predicted_objective_success_probability = None
                    objective_reliability_margin = None
                    minimum_all_artifact_reliability = None
                    all_artifact_reliability_margin = None
                    predicted_all_artifact_success_probability = None
                    conditioned_reliability_target = None
                    expected_recovery_cost = None
                    optimizer_version = None
                    evaluated_combinations = 0
                    feasible_combinations = 0
                    posterior_state_count = 0
                    validity_model_version = None
                    recovery_model_version = None
                    conditioned_model_parameters = None
                decision_ids = {item.artifact_id for item in decisions}
                if decision_ids != set(agent_view):
                    raise ValueError("Strategy must decide exactly once for every artifact")

                # The evaluator joins oracle truth only after this method has
                # returned its complete action set. No oracle labels are
                # included in StrategyContext or passed back to the policy.
                invalid_ids = scenario.record.oracle.actually_invalid_artifact_ids
                initially_valid = {
                    artifact_id: artifact_id not in invalid_ids for artifact_id in agent_view
                }
                outcomes = _execute_synthetic_actions(
                    agent_view,
                    decisions,
                    initially_valid,
                    SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS,
                )
                run = RecoveryRun(
                    task_id=scenario_id,
                    group_id=scenario.group_id,
                    replicate_id=replicate_id,
                    method=method,
                    fault_types=tuple(scenario.fault_types),
                    required_artifact_ids=("final_result",),
                    artifact_outcomes=outcomes,
                    cost=_measure_synthetic_cost(decisions),
                )
                executions.append(ControlledRecoveryExecution(
                    run=run,
                    policy_version=policy_version,
                    decisions=decisions,
                    strategy_notes=strategy_notes,
                    predicted_plan_success_probability=predicted_plan_success_probability,
                    predicted_task_success_probability=predicted_task_success_probability,
                    predicted_objective_success_probability=predicted_objective_success_probability,
                    predicted_all_artifact_success_probability=predicted_all_artifact_success_probability,
                    objective_scope_id=objective_scope_id,
                    objective_artifact_ids=objective_ids,
                    objective_reliability_margin=objective_reliability_margin,
                    minimum_all_artifact_reliability=minimum_all_artifact_reliability,
                    all_artifact_reliability_margin=all_artifact_reliability_margin,
                    reliability_target=conditioned_reliability_target,
                    expected_recovery_cost=expected_recovery_cost,
                    optimizer_version=optimizer_version,
                    evaluated_combinations=evaluated_combinations,
                    feasible_combinations=feasible_combinations,
                    posterior_state_count=posterior_state_count,
                    validity_model_version=validity_model_version,
                    recovery_model_version=recovery_model_version,
                    conditioned_model_parameters=conditioned_model_parameters,
                ))
    return tuple(executions)


def write_recovery_executions(
    executions: Iterable[ControlledRecoveryExecution],
    output_dir: str | Path,
) -> Path:
    """Write evaluator-side JSON records; do not provide this directory to agents."""
    records = tuple(executions)
    if not records:
        raise ValueError("At least one execution is required")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=False)
    payload = []
    for execution in records:
        payload.append({
            "run": asdict(execution.run),
            "policy_version": execution.policy_version,
            "decisions": [
                {"artifact_id": item.artifact_id, "action": item.action.value}
                for item in execution.decisions
            ],
            "strategy_notes": list(execution.strategy_notes),
            "predicted_plan_success_probability": execution.predicted_plan_success_probability,
            "predicted_task_success_probability": execution.predicted_task_success_probability,
            "predicted_objective_success_probability": execution.predicted_objective_success_probability,
            "predicted_all_artifact_success_probability": execution.predicted_all_artifact_success_probability,
            "objective_scope_id": execution.objective_scope_id,
            "objective_artifact_ids": list(execution.objective_artifact_ids),
            "objective_reliability_margin": execution.objective_reliability_margin,
            "minimum_all_artifact_reliability": execution.minimum_all_artifact_reliability,
            "all_artifact_reliability_margin": execution.all_artifact_reliability_margin,
            "reliability_target": execution.reliability_target,
            "expected_recovery_cost": execution.expected_recovery_cost,
            "optimizer_version": execution.optimizer_version,
            "evaluated_combinations": execution.evaluated_combinations,
            "feasible_combinations": execution.feasible_combinations,
            "posterior_state_count": execution.posterior_state_count,
            "validity_model_version": execution.validity_model_version,
            "recovery_model_version": execution.recovery_model_version,
            "conditioned_model_parameters": execution.conditioned_model_parameters,
            "realized_plan_success": execution.realized_plan_success,
            "realized_objective_success": execution.realized_objective_success,
        })
    target = destination / "recovery_executions.json"
    target.write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=lambda value: value.value) + "\n",
        encoding="utf-8",
    )
    return target
