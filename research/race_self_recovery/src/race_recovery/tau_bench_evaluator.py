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
