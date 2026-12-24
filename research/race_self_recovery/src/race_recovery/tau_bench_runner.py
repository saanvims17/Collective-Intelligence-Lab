"""Lifecycle runner for journaled, deterministic τ-bench simulations.

Agent/user task objects are stripped of evaluator criteria. The untouched
evaluator task is passed only after the native simulation has completed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .journal import ExecutionJournal
from .tau_bench_adapter import build_journaled_tau2_orchestrator_class
from .tau_bench_evaluator import (
    evaluate_tau2_simulation_deterministic,
    validate_deterministic_tau2_task,
)
from .tau_bench_reconciliation import BenchmarkToolBudget


@dataclass(frozen=True)
class TauBenchRunResult:
    simulation_run: Any
    reward_info: Any
    orchestrator: Any

    @property
    def reconciliation_results(self) -> tuple[dict[str, Any], ...]:
        return tuple(self.orchestrator.race_reconciliation_results)


def _task_value(task: Any, field: str) -> Any:
    if isinstance(task, dict):
        return task.get(field)
    return getattr(task, field, None)


def _agent_visible_task(task: Any) -> Any:
    """Return a task copy with evaluator-only criteria removed."""
    copier = getattr(task, "model_copy", None)
    if not callable(copier):
        raise TypeError(
            "τ-bench Task must support model_copy(update=...) so evaluator "
            "criteria can be removed before agent/user initialization."
        )
    visible = copier(update={"evaluation_criteria": None})
    if _task_value(visible, "evaluation_criteria") is not None:
        raise ValueError("Evaluator criteria leaked into the agent-visible task.")
    return visible


def run_tau2_simulation(
    *,
    domain: str,
    agent: Any,
    user: Any,
    environment: Any,
    agent_task: Any,
    evaluator_task: Any,
    journal: ExecutionJournal,
    tool_budget: BenchmarkToolBudget,
    max_steps: int = 100,
    max_errors: int = 10,
    seed: int | None = None,
    solo_mode: bool = False,
    simulation_id: str | None = None,
    validate_communication: bool = True,
    timeout: float | None = None,
    env_kwargs: dict | None = None,
    strict_replay: bool = True,
) -> TauBenchRunResult:
    """Run native τ-bench half-duplex lifecycle, then evaluate separately.

    The caller supplies preconstructed agent/user transports. This function
    does not create an LLM client or initiate model generation itself. Agent
    and user adapters must already share their task-level model ResourceBudget;
    the supplied BenchmarkToolBudget is shared by agent, user, and observer
    tool dispatches through the journaled orchestrator.
    """
    if agent_task is evaluator_task:
        raise ValueError("Agent-visible and evaluator Task objects must be distinct.")
    agent_task_id = _task_value(agent_task, "id")
    evaluator_task_id = _task_value(evaluator_task, "id")
    if agent_task_id is None or str(agent_task_id) != str(evaluator_task_id):
        raise ValueError("Agent-visible and evaluator Task IDs must match.")

    validate_deterministic_tau2_task(evaluator_task)
    visible_task = _agent_visible_task(agent_task)

    journal.append("tau_bench_simulation_lifecycle_started", {
        "domain": domain,
        "task_id": str(agent_task_id),
        "max_steps": max_steps,
        "max_errors": max_errors,
        "solo_mode": solo_mode,
        "evaluation_criteria_visible_to_agents": False,
    })

    orchestrator_class = build_journaled_tau2_orchestrator_class()
    orchestrator = orchestrator_class(
        domain=domain,
        agent=agent,
        user=user,
        environment=environment,
        task=visible_task,
        max_steps=max_steps,
        max_errors=max_errors,
        seed=seed,
        solo_mode=solo_mode,
        simulation_id=simulation_id,
        validate_communication=validate_communication,
        timeout=timeout,
        journal=journal,
        tool_budget=tool_budget,
    )

    try:
        # Invoke τ-bench's actual template lifecycle: initialize -> step loop
        # -> termination checks -> finalize. No custom simulation loop here.
        simulation_run = orchestrator.run()
        if str(_task_value(simulation_run, "task_id")) != str(evaluator_task_id):
            raise ValueError("Native τ-bench run returned a mismatched task ID.")

        journal.append("tau_bench_simulation_lifecycle_completed", {
            "task_id": str(evaluator_task_id),
            "simulation_id": _task_value(simulation_run, "id"),
            "termination_reason": str(
                getattr(_task_value(simulation_run, "termination_reason"), "value",
                        _task_value(simulation_run, "termination_reason"))
            ),
            "message_count": len(_task_value(simulation_run, "messages") or []),
            "reconciliation_count": len(orchestrator.race_reconciliation_results),
        })

        # Evaluator task is first used after native run completion. The
        # evaluator adapter refuses NL_ASSERTION and uses substring comms.
        reward_info = evaluate_tau2_simulation_deterministic(
            simulation=simulation_run,
            evaluator_task=evaluator_task,
            domain=domain,
            solo_mode=solo_mode,
            env_kwargs=env_kwargs,
            journal=journal,
            strict_replay=strict_replay,
        )
        journal.append("tau_bench_run_and_evaluation_completed", {
            "task_id": str(evaluator_task_id),
            "reward": reward_info.reward,
            "reconciliation_count": len(orchestrator.race_reconciliation_results),
        })
        return TauBenchRunResult(
            simulation_run=simulation_run,
            reward_info=reward_info,
            orchestrator=orchestrator,
        )
    except Exception as exc:
        journal.append("tau_bench_run_and_evaluation_failed", {
            "task_id": str(evaluator_task_id),
            "error_type": type(exc).__name__,
        })
        raise
