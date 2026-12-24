"""Deterministic, evaluator-only bridge to the native τ-bench evaluator.

This adapter never invokes τ-bench's LLM reviewer or semantic/NL judges.
The caller must keep the evaluator Task object separate from all agent/user
prompts and pass it only after a simulation has completed.
"""
from __future__ import annotations

from typing import Any


class UnsupportedEvaluationProtocol(RuntimeError):
    """Raised when a task requires an LLM-based or unsupported judge."""


def _enum_value(value: Any) -> str:
    return str(getattr(value, "value", value))


def validate_deterministic_tau2_task(task: Any) -> None:
    """Fail closed if the task's reward basis requires an LLM judge."""
    criteria = getattr(task, "evaluation_criteria", None)
    if criteria is None:
        return

    reward_basis = getattr(criteria, "reward_basis", None) or []
    normalized_basis = {_enum_value(item).upper() for item in reward_basis}
    if "NL_ASSERTION" in normalized_basis:
        raise UnsupportedEvaluationProtocol(
            "Task reward_basis includes NL_ASSERTION, which invokes τ-bench's "
            "LLM judge. This local-only evaluator refuses the task."
        )


def evaluate_tau2_simulation_deterministic(
    *,
    simulation: Any,
    evaluator_task: Any,
    domain: str,
    solo_mode: bool = False,
    env_kwargs: dict | None = None,
    journal: Any | None = None,
    strict_replay: bool = True,
    native_environment: Any | None = None,
):
    """Run native τ-bench reward evaluation without any model-backed judge.

    Only half-duplex simulations are supported in this initial integration.
    The caller must provide the evaluator-side Task separately; never pass
    evaluation criteria, reference actions, or target state to an agent.
    """
    validate_deterministic_tau2_task(evaluator_task)

    if getattr(simulation, "ticks", None):
        raise UnsupportedEvaluationProtocol(
            "The deterministic RACE τ-bench evaluator currently supports "
            "half-duplex message trajectories only."
        )
    if getattr(simulation, "messages", None) is None:
        raise ValueError("Simulation has no half-duplex message trajectory.")

    try:
        from tau2.data_model.semantic_communication import (
            CommunicateScorer,
            CommunicateScoring,
        )
        from tau2.evaluator.evaluator import EvaluationType, evaluate_simulation
        from tau2.orchestrator.modes import CommunicationMode
    except ImportError as exc:
        raise RuntimeError(
            "τ-bench is optional. Install the pinned τ-bench 2.0 package "
            "to use deterministic evaluation."
        ) from exc

    task_id = str(getattr(evaluator_task, "id", ""))
    if task_id == "19":
        if native_environment is None:
            raise ValueError("Task 19 snapshot evaluation requires the live native environment.")
        return _evaluate_task19_without_replay(
            simulation=simulation,
            task=evaluator_task,
            environment=native_environment,
            domain=domain,
            solo_mode=solo_mode,
            env_kwargs=env_kwargs or {},
            scoring=CommunicateScoring(scorer=CommunicateScorer.SUBSTRING, judge=None),
            journal=journal,
        )

    scoring = CommunicateScoring(
        scorer=CommunicateScorer.SUBSTRING,
        judge=None,
    )
    if journal is not None:
        journal.append("benchmark_evaluation_started", {
            "domain": domain,
            "evaluation_type": EvaluationType.ALL.value,
            "communication_scorer": CommunicateScorer.SUBSTRING.value,
            "reward_basis": [
                _enum_value(item)
                for item in (
                    getattr(
                        getattr(evaluator_task, "evaluation_criteria", None),
                        "reward_basis",
                        None,
                    ) or []
                )
            ],
            "strict_replay": strict_replay,
        })

    try:
        reward_info = evaluate_simulation(
            simulation=simulation,
            task=evaluator_task,
            evaluation_type=EvaluationType.ALL,
            solo_mode=solo_mode,
            domain=domain,
            mode=CommunicationMode.HALF_DUPLEX,
            env_kwargs=env_kwargs or {},
            strict_replay=strict_replay,
            communicate_scoring=scoring,
        )
    except Exception as exc:
        if journal is not None:
            journal.append("benchmark_evaluation_failed", {
                "domain": domain,
                "error_type": type(exc).__name__,
            })
        raise

    if journal is not None:
        journal.append("benchmark_evaluation_completed", {
            "domain": domain,
            "reward": reward_info.reward,
            "reward_basis": [
                _enum_value(item)
                for item in (reward_info.reward_basis or [])
            ],
            "has_db_check": reward_info.db_check is not None,
            "environment_assertion_count": len(reward_info.env_assertions or []),
            "action_check_count": len(reward_info.action_checks or []),
            "communication_check_count": len(reward_info.communicate_checks or []),
            "has_nl_assertions": bool(reward_info.nl_assertions),
        })
    return reward_info



def _evaluate_task19_without_replay(
    *,
    simulation: Any,
    task: Any,
    environment: Any,
    domain: str,
    solo_mode: bool,
    env_kwargs: dict,
    scoring: Any,
    journal: Any | None,
):
    """Score Task 19 against the live state; never replay its trajectory.

    The gold environment is isolated and receives only task initialization
    plus evaluator reference actions. The predicted state is the environment
    that completed the native trial.
    """
    from copy import deepcopy
    from tau2.data_model.simulation import DBCheck, RewardInfo
    from tau2.data_model.tasks import RewardType
    from tau2.evaluator.evaluator_communicate import CommunicateEvaluator
    from tau2.registry import registry

    criteria = task.evaluation_criteria
    basis = set(criteria.reward_basis or [])
    expected_basis = {RewardType.DB, RewardType.COMMUNICATE}
    if basis != expected_basis:
        raise UnsupportedEvaluationProtocol(
            "No-replay snapshot scoring is currently restricted to Task 19 "
            "with exactly DB and COMMUNICATE reward bases."
        )

    termination = getattr(simulation.termination_reason, "value", simulation.termination_reason)
    if str(termination) not in {"agent_stop", "user_stop"}:
        return RewardInfo(
            reward=0.0,
            reward_basis=None,
            info={"note": f"Simulation terminated prematurely. Termination reason: {termination}"},
        )

    constructor = registry.get_env_constructor(domain)
    gold_environment = constructor(**deepcopy(env_kwargs))
    initialization_data = None
    initialization_actions = None
    message_history = []
    if task.initial_state is not None:
        initialization_data = getattr(task.initial_state, "initialization_data", None)
        initialization_actions = getattr(task.initial_state, "initialization_actions", None)
        message_history = getattr(task.initial_state, "message_history", None) or []
    gold_environment.set_state(
        initialization_data=initialization_data,
        initialization_actions=initialization_actions,
        message_history=list(message_history),
        strict=True,
    )
    for action in criteria.actions or []:
        # Unlike the native evaluator's warning-and-continue behavior, a failed
        # reference action must fail closed rather than silently score a bad gold state.
        gold_environment.make_tool_call(
            tool_name=action.name,
            requestor=action.requestor,
            **action.arguments,
        )

    db_match = (
        environment.get_db_hash() == gold_environment.get_db_hash()
        and environment.get_user_db_hash() == gold_environment.get_user_db_hash()
    )
    db_reward = 1.0 if db_match else 0.0
    db_check = DBCheck(db_match=db_match, db_reward=db_reward)

    assertion_checks = []
    assertion_reward = 1.0
    for assertion in criteria.env_assertions or []:
        met = environment.run_env_assertion(assertion, raise_assertion_error=False)
        assertion_checks.append(met)
        assertion_reward *= 1.0 if met else 0.0
    if RewardType.ENV_ASSERTION in basis:
        raise UnsupportedEvaluationProtocol("Task 19 unexpected ENV_ASSERTION reward basis.")

    communicate = CommunicateEvaluator.calculate_reward(
        task=task,
        full_trajectory=simulation.messages,
        scoring=scoring,
    )
    reward = db_reward * communicate.reward
    reward_info = RewardInfo(
        reward=reward,
        db_check=db_check,
        communicate_checks=communicate.communicate_checks,
        reward_basis=criteria.reward_basis,
        reward_breakdown={
            RewardType.DB: db_reward,
            **(communicate.reward_breakdown or {}),
        },
        info={
            "evaluation_mode": "task19_live_snapshot_no_replay",
            "gold_environment_isolated": gold_environment is not environment,
            "trajectory_replayed": False,
            "communicate": communicate.info,
        },
    )
    if journal is not None:
        journal.append("benchmark_evaluation_completed", {
            "domain": domain,
            "reward": reward_info.reward,
            "reward_basis": [_enum_value(item) for item in criteria.reward_basis],
            "evaluation_mode": "task19_live_snapshot_no_replay",
            "trajectory_replayed": False,
            "db_match": db_match,
            "communication_check_count": len(communicate.communicate_checks or []),
        })
    return reward_info
