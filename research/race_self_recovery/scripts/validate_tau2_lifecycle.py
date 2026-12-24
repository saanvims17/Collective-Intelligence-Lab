"""No-inference native τ-bench lifecycle smoke using scripted participants.

Requires the exact pinned τ-bench checkout and its English-airline data.
Executes one read-only get_reservation_details call in a fresh in-memory
benchmark environment. No Qwen/hosted model call and no mutating tool call.
The task's evaluator is used only after the native simulation returns.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PINNED_TAU2_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"


def verify_tau2_checkout(source_dir: Path) -> None:
    resolved = source_dir.expanduser().resolve()
    if not resolved.is_dir():
        raise SystemExit(f"τ-bench source directory does not exist: {resolved}")
    result = subprocess.run(
        ["git", "-C", str(resolved), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    actual = result.stdout.strip()
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(
            f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}"
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source-dir",
        default=os.environ.get(
            "TAU2_SOURCE_DIR", str(Path.home() / "Desktop" / "tau2-bench-source")
        ),
    )
    args = parser.parse_args()
    source_dir = Path(args.source_dir).expanduser().resolve()
    verify_tau2_checkout(source_dir)

    # Prefer the verified source checkout over any unrelated tau2 wheel that
    # may already be installed in the smoke virtual environment. Dependencies
    # still come from that environment; only the package import path is pinned.
    source_package_dir = source_dir / "src"
    if not (source_package_dir / "tau2").is_dir():
        raise SystemExit(
            f"Verified tau-bench checkout has no src/tau2 package: {source_package_dir}"
        )
    sys.path.insert(0, str(source_package_dir))

    import tau2
    from tau2.agent.base_agent import HalfDuplexAgent
    from tau2.data_model.message import AssistantMessage, ToolCall, UserMessage
    from tau2.domains.airline.environment import get_environment, get_tasks
    from tau2.user.user_simulator_base import HalfDuplexUser

    installed_package = Path(tau2.__file__).resolve()
    if not installed_package.is_relative_to(source_dir):
        raise SystemExit(
            "Imported tau2 package is not loaded from the verified pinned checkout: "
            f"{installed_package}"
        )

    from race_recovery.journal import ExecutionJournal
    from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget
    from race_recovery.tau_bench_runner import run_tau2_simulation

    task = next((item for item in get_tasks(task_split_name=None) if item.id == "0"), None)
    if task is None:
        raise SystemExit("Pinned English-airline task 0 was not found.")
    if task.initial_state is not None:
        raise SystemExit("Smoke fixture expected task 0 to have no initial state.")
    reward_basis = {
        str(getattr(item, "value", item)).upper()
        for item in (task.evaluation_criteria.reward_basis or [])
    }
    if "NL_ASSERTION" in reward_basis:
        raise SystemExit("Task 0 unexpectedly requires the NL_ASSERTION LLM judge.")

    # Fresh native in-memory airline environment. The native Orchestrator owns
    # the one and only set_state() call for this lifecycle.
    environment = get_environment(solo_mode=False)
    tools = environment.get_tools()
    domain_policy = environment.get_policy()

    class ScriptedAgent(HalfDuplexAgent[dict]):
        def __init__(self):
            super().__init__(tools=tools, domain_policy=domain_policy)
            self.lookup_sent = False

        def get_init_state(self, message_history=None):
            return {"lookup_sent": False}

        def generate_next_message(self, message, state):
            if not state["lookup_sent"]:
                state["lookup_sent"] = True
                return AssistantMessage(
                    role="assistant",
                    content=None,
                    tool_calls=[
                        ToolCall(
                            id="race-readonly-smoke-1",
                            name="get_reservation_details",
                            arguments={"reservation_id": "EHGLP3"},
                            requestor="assistant",
                        )
                    ],
                ), state
            return AssistantMessage(
                role="assistant",
                content=(
                    "I cannot proceed with cancelling this reservation because "
                    "the applicable cancellation conditions are not met."
                ),
            ), state

    class ScriptedUser(HalfDuplexUser[dict]):
        def __init__(self):
            super().__init__(instructions=task.user_scenario.instructions, tools=None)

        def get_init_state(self, message_history=None):
            return {"turn": 0}

        def generate_next_message(self, message, state):
            state["turn"] += 1
            if state["turn"] == 1:
                content = "I would like to cancel reservation EHGLP3."
            else:
                content = "###STOP###"
            return UserMessage(role="user", content=content), state

    agent_task = task.model_copy(deep=True)
    evaluator_task = task.model_copy(deep=True)
    budget = BenchmarkToolBudget(max_calls=2)

    with tempfile.TemporaryDirectory(prefix="race-tau2-lifecycle-") as temp_dir:
        journal_path = Path(temp_dir) / "lifecycle.jsonl"
        with ExecutionJournal(
            journal_path,
            run_id="tau2-native-lifecycle-smoke",
            task_id=task.id,
            replicate=0,
        ) as journal:
            result = run_tau2_simulation(
                domain="airline",
                agent=ScriptedAgent(),
                user=ScriptedUser(),
                environment=environment,
                agent_task=agent_task,
                evaluator_task=evaluator_task,
                journal=journal,
                tool_budget=budget,
                max_steps=12,
                max_errors=2,
                seed=17,
                validate_communication=True,
                strict_replay=True,
            )

        records = [
            json.loads(line)
            for line in journal_path.read_text(encoding="utf-8").splitlines()
        ]

    dispatches = [
        item for item in records
        if item["event_type"] == "benchmark_tool_dispatching"
    ]
    responses = [
        item for item in records
        if item["event_type"] == "benchmark_tool_response_received"
    ]
    if len(dispatches) != 1 or len(responses) != 1:
        raise SystemExit(
            f"Expected exactly one journaled native tool dispatch/response; "
            f"got {len(dispatches)}/{len(responses)}."
        )
    if dispatches[0]["payload"]["tool_name"] != "get_reservation_details":
        raise SystemExit("Unexpected tool was dispatched in lifecycle smoke.")
    if dispatches[0]["payload"]["tool_type"] != "read":
        raise SystemExit("The smoke tool is not declared READ by native τ-bench.")
    if dispatches[0]["payload"]["mutates_state"]:
        raise SystemExit("The smoke tool is marked mutating; refusing this run.")
    if budget.snapshot()["dispatched_calls"] != 1:
        raise SystemExit("Shared task-level benchmark tool budget was not enforced.")
    if result.simulation_run.task_id != task.id:
        raise SystemExit("Native SimulationRun task ID mismatch.")
    if not any(item["event_type"] == "benchmark_evaluation_completed" for item in records):
        raise SystemExit("Deterministic native evaluator did not complete.")

    termination = getattr(
        result.simulation_run.termination_reason,
        "value",
        result.simulation_run.termination_reason,
    )
    print("TAU2_NATIVE_LIFECYCLE_SMOKE_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT,
        "task_id": task.id,
        "simulation_id": result.simulation_run.id,
        "termination_reason": termination,
        "message_count": len(result.simulation_run.messages or []),
        "tool_dispatch_count": len(dispatches),
        "tool_name": dispatches[0]["payload"]["tool_name"],
        "tool_type": dispatches[0]["payload"]["tool_type"],
        "tool_mutates_state": dispatches[0]["payload"]["mutates_state"],
        "benchmark_tool_budget": budget.snapshot(),
        "evaluator_reward": result.reward_info.reward,
        "evaluator_reward_basis": [
            str(getattr(item, "value", item))
            for item in (result.reward_info.reward_basis or [])
        ],
        "qwen_calls": 0,
        "hosted_model_calls": 0,
        "mutating_tool_calls": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
