"""Lifecycle runner for journaled, deterministic τ-bench simulations.

Agent/user task objects are stripped of evaluator criteria. The untouched
evaluator task is passed only after the native simulation has completed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .baseline_trace import BaselineTrace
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
    journal: Any,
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
    model_budget: Any | None = None,
    outcome_path: str | None = None,
    trial_id: str | None = None,
    orchestrator_factory: Any | None = None,
) -> TauBenchRunResult:
    """Run native τ-bench half-duplex lifecycle, then evaluate separately.

    The caller supplies preconstructed agent/user transports. This function
    does not create an LLM client or initiate model generation itself. Agent
    and user adapters must already share their task-level model ResourceBudget;
    the supplied BenchmarkToolBudget is shared by agent, user, and observer
    tool dispatches. The default factory is C4; C3 uses the explicit wrapper.
    """
    if agent_task is evaluator_task:
        raise ValueError("Agent-visible and evaluator Task objects must be distinct.")
    agent_task_id = _task_value(agent_task, "id")
    evaluator_task_id = _task_value(evaluator_task, "id")
    if agent_task_id is None or str(agent_task_id) != str(evaluator_task_id):
        raise ValueError("Agent-visible and evaluator Task IDs must match.")

    validate_deterministic_tau2_task(evaluator_task)
    visible_task = _agent_visible_task(agent_task)

    if (outcome_path is None) != (trial_id is None):
        raise ValueError("outcome_path and trial_id must be supplied together.")
    agent_budget = getattr(agent, "_race_budget", None)
    user_budget = getattr(user, "_race_budget", None)
    if model_budget is None:
        if agent_budget is not None or user_budget is not None:
            if agent_budget is None or agent_budget is not user_budget:
                raise ValueError("Agent and user must share the exact same model ResourceBudget.")
            model_budget = agent_budget
    elif (
        (agent_budget is not None and agent_budget is not model_budget)
        or (user_budget is not None and user_budget is not model_budget)
    ):
        raise ValueError("Supplied model_budget must be the exact participant ResourceBudget.")
    if outcome_path is not None and model_budget is None:
        raise ValueError("Outcome emission requires the shared measured model_budget.")
    if outcome_path is not None and (
        agent_budget is not model_budget or user_budget is not model_budget
    ):
        raise ValueError(
            "Outcome emission requires both model-backed participants to expose the exact shared model_budget."
        )

    journal.append("tau_bench_simulation_lifecycle_started", {
        "domain": domain,
        "task_id": str(agent_task_id),
        "max_steps": max_steps,
        "max_errors": max_errors,
        "solo_mode": solo_mode,
        "evaluation_criteria_visible_to_agents": False,
    })

    if orchestrator_factory is not None:
        orchestrator_class = orchestrator_factory
    else:
        # Import C4 only on its path so C3 does not load RACE journal code.
        from .tau_bench_adapter import build_journaled_tau2_orchestrator_class
        orchestrator_class = build_journaled_tau2_orchestrator_class()
    orchestrator_kwargs = dict(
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
    if orchestrator_factory is not None:
        orchestrator_kwargs["model_budget"] = model_budget
    orchestrator = orchestrator_class(**orchestrator_kwargs)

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
            native_environment=environment,
        )
        journal.append("tau_bench_run_and_evaluation_completed", {
            "task_id": str(evaluator_task_id),
            "reward": reward_info.reward,
            "reconciliation_count": len(orchestrator.race_reconciliation_results),
        })
        if outcome_path is not None:
            from .outcome_writer import write_trial_outcome

            reward = reward_info.reward
            reward_value = float(reward) if reward is not None else None
            write_trial_outcome(
                outcome_path,
                trial_id=trial_id,
                status=(
                    "timed_out"
                    if str(getattr(simulation_run.termination_reason, "value",
                                   simulation_run.termination_reason)).lower() == "timeout"
                    else "completed"
                ),
                resource_usage={
                    "model_calls": int(model_budget.dispatched_calls),
                    "tool_calls": int(tool_budget.dispatched_calls),
                    "steps": int(orchestrator.step_count),
                },
                benchmark_reward=reward_value,
                task_success=(reward_value == 1.0) if reward_value is not None else None,
            )
        return TauBenchRunResult(
            simulation_run=simulation_run,
            reward_info=reward_info,
            orchestrator=orchestrator,
        )
    except Exception as exc:
        if outcome_path is not None:
            from .outcome_writer import write_trial_outcome

            # Preserve the assigned trial as incomplete. If the file already
            # exists, let the exclusive writer fail rather than overwrite evidence.
            write_trial_outcome(
                outcome_path,
                trial_id=trial_id,
                status="crashed",
                resource_usage={
                    "model_calls": int(getattr(model_budget, "dispatched_calls", 0)),
                    "tool_calls": int(tool_budget.dispatched_calls),
                    "steps": int(getattr(orchestrator, "step_count", 0)),
                },
            )
        journal.append("tau_bench_run_and_evaluation_failed", {
            "task_id": str(evaluator_task_id),
            "error_type": type(exc).__name__,
        })
        raise


def run_tau2_c3_simulation(**kwargs: Any) -> TauBenchRunResult:
    """Run native τ-bench lifecycle with the independent C3 baseline adapter.

    The caller must supply a BaselineTrace as journal. All benchmark task,
    evaluator, resource-budget, and lifecycle checks are shared with C4.
    """
    from .tau_bench_c3 import build_independent_tau2_orchestrator_class

    trace = kwargs.get("journal")
    if not isinstance(trace, BaselineTrace):
        raise TypeError("C3 runner requires an independent BaselineTrace sink.")
    task = kwargs.get("agent_task")
    task_id = _task_value(task, "id")
    if task_id is None or trace.task_id != str(task_id):
        raise ValueError("C3 BaselineTrace task_id must match the assigned τ-bench task.")
    agent_budget = getattr(kwargs.get("agent"), "_race_budget", None)
    user_budget = getattr(kwargs.get("user"), "_race_budget", None)
    supplied_budget = kwargs.get("model_budget")
    effective_budget = supplied_budget or agent_budget
    if effective_budget is None or agent_budget is not effective_budget or user_budget is not effective_budget:
        raise ValueError("C3 requires agent and user to share the exact task-level model ResourceBudget.")
    if "orchestrator_factory" in kwargs:
        raise ValueError("C3 selects its own orchestrator; do not override the factory.")
    return run_tau2_simulation(
        **kwargs,
        orchestrator_factory=build_independent_tau2_orchestrator_class(),
    )
