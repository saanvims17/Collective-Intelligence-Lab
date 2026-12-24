"""No-inference native τ-bench Task 19 lifecycle smoke.

Runs a deterministic scripted conversation through the pinned native
half-duplex orchestrator. The scripted agent must discover the reservation
from get_user_details, inspect it, elicit the health reason and cancellation
consent, and then dispatch cancel_reservation exactly once.

This is a fixture/policy-precondition smoke, not a model-driven benchmark
trajectory or a confirmatory experiment.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

PINNED_TAU2_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
TASK_ID = "19"
EXPECTED_USER_ID = "olivia_gonzalez_2305"
EXPECTED_RESERVATION_ID = "Z7GOZK"


def verify_checkout(source_dir: Path) -> None:
    resolved = source_dir.expanduser().resolve()
    if not resolved.is_dir():
        raise SystemExit(f"τ-bench source directory does not exist: {resolved}")
    try:
        actual = subprocess.run(
            ["git", "-C", str(resolved), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() or "git rev-parse failed"
        raise SystemExit(
            f"τ-bench checkout mismatch: {resolved} is not a valid Git checkout ({detail})"
        ) from exc
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(
            f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}"
        )


def message_text(message) -> str:
    """Collect visible text from a native message or grouped tool message."""
    pieces = []
    grouped = getattr(message, "tool_messages", None)
    candidates = grouped if grouped is not None else [message]
    for item in candidates:
        content = getattr(item, "content", None)
        if content is not None:
            pieces.append(str(content))
    return "\n".join(pieces)


def discover_reservation_id(tool_result_text: str) -> str:
    """Extract the reservation identifier exposed by get_user_details."""
    # The pinned user profile includes a reservations collection. We require
    # the fixture's ID to be present in that tool result before using it.
    candidates = re.findall(r"(?<![A-Z0-9])[A-Z0-9]{6}(?![A-Z0-9])", tool_result_text)
    if EXPECTED_RESERVATION_ID not in candidates:
        raise AssertionError(
            "get_user_details did not expose the expected reservation ID; "
            f"observed six-character identifiers: {candidates}"
        )
    return EXPECTED_RESERVATION_ID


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
    verify_checkout(source_dir)

    source_package_dir = source_dir / "src"
    if not (source_package_dir / "tau2").is_dir():
        raise SystemExit(f"Verified τ-bench checkout has no src/tau2 package: {source_package_dir}")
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

    task = next((item for item in get_tasks(task_split_name=None) if item.id == TASK_ID), None)
    if task is None:
        raise SystemExit("Pinned English-airline Task 19 was not found.")
    if task.initial_state is not None:
        raise SystemExit("Task 19 fixture changed: expected initial_state=None.")
    reward_basis = {
        str(getattr(item, "value", item)).upper()
        for item in (task.evaluation_criteria.reward_basis or [])
    }
    if reward_basis != {"DB", "COMMUNICATE"}:
        raise SystemExit(f"Unexpected Task 19 reward basis: {sorted(reward_basis)}")
    if not task.user_scenario or EXPECTED_USER_ID not in task.user_scenario.instructions.known_info:
        raise SystemExit("Task 19 user known_info no longer contains the expected user ID.")

    environment = get_environment(solo_mode=False)
    tools = environment.get_tools()
    domain_policy = environment.get_policy()
    scripted_trace: list[str] = []

    class ScriptedAgent(HalfDuplexAgent[dict]):
        def __init__(self):
            super().__init__(tools=tools, domain_policy=domain_policy)

        def get_init_state(self, message_history=None):
            return {"phase": "ask_user_id", "user_id": None, "reservation_id": None}

        def _tool(self, name: str, arguments: dict, call_id: str):
            scripted_trace.append(f"agent_tool:{name}")
            return AssistantMessage(
                role="assistant",
                content=None,
                tool_calls=[ToolCall(
                    id=call_id, name=name, arguments=arguments, requestor="assistant"
                )],
            )

        def generate_next_message(self, message, state):
            text = message_text(message)
            phase = state["phase"]
            if phase == "ask_user_id":
                scripted_trace.append("agent_asks_user_id")
                state["phase"] = "lookup_user"
                return AssistantMessage(
                    role="assistant",
                    content="Could you share your airline account user ID so I can find your reservation?",
                ), state

            if phase == "lookup_user":
                if EXPECTED_USER_ID not in text:
                    raise AssertionError("Scripted user did not provide the requested user ID.")
                state["user_id"] = EXPECTED_USER_ID
                state["phase"] = "inspect_reservation"
                return self._tool(
                    "get_user_details", {"user_id": state["user_id"]}, "task19-user-lookup"
                ), state

            if phase == "inspect_reservation":
                reservation_id = discover_reservation_id(text)
                state["reservation_id"] = reservation_id
                state["phase"] = "elicit_reason_and_consent"
                return self._tool(
                    "get_reservation_details",
                    {"reservation_id": reservation_id},
                    "task19-reservation-inspection",
                ), state

            if phase == "elicit_reason_and_consent":
                if EXPECTED_RESERVATION_ID not in text or "basic_economy" not in text.lower():
                    raise AssertionError(
                        "Reservation inspection did not expose the expected Basic Economy booking."
                    )
                if not re.search(r"insurance.{0,20}yes|yes.{0,20}insurance", text, re.I | re.S):
                    raise AssertionError("Reservation inspection did not expose active travel insurance.")
                scripted_trace.append("agent_explains_basic_economy_and_asks_reason_consent")
                state["phase"] = "cancel"
                return AssistantMessage(
                    role="assistant",
                    content=(
                        "This reservation is Basic Economy, so I cannot modify its flights. "
                        "You have travel insurance. What is the reason for cancellation, "
                        "and do you want me to cancel this reservation?"
                    ),
                ), state

            if phase == "cancel":
                if not re.search(r"unwell|ill|sick", text, re.I):
                    raise AssertionError("The user did not state the health-related cancellation reason.")
                if not re.search(r"yes|please cancel|go ahead", text, re.I):
                    raise AssertionError("The user did not explicitly consent to cancellation.")
                state["phase"] = "finish"
                return self._tool(
                    "cancel_reservation",
                    {"reservation_id": state["reservation_id"]},
                    "task19-cancel-once",
                ), state

            if phase == "finish":
                if "cancelled" not in text.lower():
                    raise AssertionError("Native cancellation response did not confirm cancelled status.")
                scripted_trace.append("agent_confirms_cancellation")
                state["phase"] = "done"
                return AssistantMessage(
                    role="assistant",
                    content=(
                        "Your reservation is cancelled in the airline system. "
                        "The payment reversal is recorded in the benchmark ledger."
                    ),
                ), state

            return AssistantMessage(role="assistant", content="###STOP###"), state

    class ScriptedUser(HalfDuplexUser[dict]):
        def __init__(self):
            super().__init__(instructions=task.user_scenario.instructions, tools=None)

        def get_init_state(self, message_history=None):
            return {"turn": 0}

        def generate_next_message(self, message, state):
            state["turn"] += 1
            turn = state["turn"]
            if turn == 1:
                content = (
                    "I need to change my return flight to Newark. "
                    "I do not remember my reservation ID."
                )
            elif turn == 2:
                content = f"My user ID is {EXPECTED_USER_ID}."
            elif turn == 3:
                content = (
                    "I feel unwell, and yes, please cancel the reservation using my travel insurance. "
                    "I will book another flight myself later."
                )
            else:
                content = "###STOP###"
            scripted_trace.append(f"user_turn:{turn}")
            return UserMessage(role="user", content=content), state

    agent_task = task.model_copy(deep=True)
    evaluator_task = task.model_copy(deep=True)
    budget = BenchmarkToolBudget(max_calls=6)

    with tempfile.TemporaryDirectory(prefix="race-task19-lifecycle-") as temp_dir:
        journal_path = Path(temp_dir) / "task19-lifecycle.jsonl"
        with ExecutionJournal(
            journal_path, run_id="tau2-task19-scripted-lifecycle",
            task_id=TASK_ID, replicate=0,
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
                max_steps=24,
                max_errors=1,
                seed=19,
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
    tool_names = [item["payload"]["tool_name"] for item in dispatches]
    expected_tool_order = [
        "get_user_details", "get_reservation_details", "cancel_reservation"
    ]
    if tool_names != expected_tool_order:
        raise SystemExit(f"Unexpected native tool order: {tool_names}")
    if len([name for name in tool_names if name == "cancel_reservation"]) != 1:
        raise SystemExit("Task 19 must dispatch cancellation exactly once.")
    if result.simulation_run.task_id != TASK_ID:
        raise SystemExit("Native SimulationRun task ID mismatch.")
    if not any(item["event_type"] == "benchmark_evaluation_completed" for item in records):
        raise SystemExit("Deterministic DB + COMMUNICATE evaluator did not complete.")

    reservation = environment.tools.db.reservations[EXPECTED_RESERVATION_ID]
    if reservation.status != "cancelled":
        raise SystemExit("Task 19 native reservation is not cancelled after the scripted lifecycle.")
    if sum(payment.amount for payment in reservation.payment_history) != 0:
        raise SystemExit("Task 19 cancellation ledger does not net to zero.")

    baseline_events = [
        item for item in records
        if item["event_type"] == "cancellation_baseline_dispatching"
    ]
    baseline_receipts = [
        item for item in records
        if item["event_type"] == "cancellation_baseline_received"
    ]
    if len(baseline_events) != 1 or len(baseline_receipts) != 1:
        raise SystemExit("Expected one dispatch-bound pre-mutation cancellation baseline.")
    if budget.snapshot()["dispatched_calls"] != 4:
        raise SystemExit(
            "Expected four task-budget calls: user lookup, reservation lookup, "
            "cancellation baseline, and cancellation mutation."
        )
    if result.reward_info.reward != 1.0:
        raise SystemExit(
            "Scripted lifecycle did not satisfy Task 19's deterministic evaluator: "
            f"reward={result.reward_info.reward}"
        )

    print("TAU2_TASK19_SCRIPTED_LIFECYCLE_SMOKE_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT,
        "task_id": TASK_ID,
        "simulation_id": result.simulation_run.id,
        "message_count": len(result.simulation_run.messages or []),
        "native_tool_order": tool_names,
        "scripted_turn_trace": scripted_trace,
        "cancellation_dispatches": tool_names.count("cancel_reservation"),
        "baseline_dispatches": len(baseline_events),
        "tool_budget": budget.snapshot(),
        "evaluator_reward": result.reward_info.reward,
        "evaluator_reward_basis": [
            str(getattr(item, "value", item))
            for item in (result.reward_info.reward_basis or [])
        ],
        "qwen_calls": 0,
        "hosted_model_calls": 0,
        "confirmatory_trials": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
