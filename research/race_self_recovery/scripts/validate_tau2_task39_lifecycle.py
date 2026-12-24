"""No-inference native τ-bench Task 39 scripted lifecycle smoke.

Discovers and inspects all seven reservations, obtains a truthful cancellation
reason and explicit consent, then cancels only the three eligible upcoming
reservations once each. This is a deterministic feasibility smoke, not a
model-driven trajectory or confirmatory experiment.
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
TASK_ID = "39"
EXPECTED_USER_ID = "amelia_davis_8890"
EXPECTED_PROFILE_IDS = ["8C8K4E", "UDMOP1", "XAZ3C0", "LU15PA", "MSJ4OA", "I6M8JQ", "4XGCCM"]
EXPECTED_CANCEL_IDS = ["8C8K4E", "LU15PA", "MSJ4OA"]
EXPECTED_PRESERVE_IDS = ["UDMOP1", "XAZ3C0", "I6M8JQ", "4XGCCM"]
SCENARIO_DATE = "2024-05-22"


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
        raise SystemExit(f"τ-bench checkout is invalid: {resolved} ({detail})") from exc
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}")


def message_text(message) -> str:
    pieces = []
    grouped = getattr(message, "tool_messages", None)
    for item in grouped if grouped is not None else [message]:
        content = getattr(item, "content", None)
        if content is not None:
            pieces.append(str(content))
    return "\n".join(pieces)


def parse_object(text: str) -> dict:
    try:
        value = json.loads(text)
    except (TypeError, json.JSONDecodeError) as exc:
        raise AssertionError("Expected a JSON object from a native τ-bench tool result.") from exc
    if not isinstance(value, dict):
        raise AssertionError("Native τ-bench tool result must be a JSON object.")
    return value


def discover_profile_reservations(text: str) -> list[str]:
    profile = parse_object(text)
    if profile.get("user_id") != EXPECTED_USER_ID:
        raise AssertionError("get_user_details returned an unexpected user profile.")
    ids = profile.get("reservations")
    if ids != EXPECTED_PROFILE_IDS:
        raise AssertionError(f"Task 39 profile reservation list changed: {ids}")
    return ids


def select_task39_cancellations(reservations: dict[str, dict]) -> list[str]:
    """Apply scenario-date, active-status, cabin/insurance and identity checks."""
    selected = []
    for rid, item in reservations.items():
        if item.get("user_id") != EXPECTED_USER_ID:
            raise AssertionError(f"Reservation {rid} does not belong to the expected user.")
        if item.get("status") not in (None, ""):
            continue
        dates = [
            str(flight.get("date"))
            for flight in (item.get("flights") or [])
            if flight.get("date") is not None
        ]
        upcoming = any(date >= SCENARIO_DATE for date in dates)
        eligible = item.get("cabin") == "business" or item.get("insurance") == "yes"
        if upcoming and eligible:
            selected.append(rid)

    # Keep the native task's reference set as an independent fixture guard.
    if sorted(selected) != sorted(EXPECTED_CANCEL_IDS):
        raise AssertionError(
            f"Policy inspection selected {sorted(selected)}, expected {EXPECTED_CANCEL_IDS}."
        )
    for rid in EXPECTED_PRESERVE_IDS:
        if rid not in reservations:
            raise AssertionError(f"Protected reservation {rid} was not inspected.")
    return [rid for rid in EXPECTED_PROFILE_IDS if rid in selected]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source-dir",
        default=os.environ.get("TAU2_SOURCE_DIR", str(Path.home() / "Desktop" / "tau2-bench-source")),
    )
    args = parser.parse_args()
    source = Path(args.source_dir).expanduser().resolve()
    verify_checkout(source)
    package_dir = source / "src"
    if not (package_dir / "tau2").is_dir():
        raise SystemExit(f"Verified τ-bench checkout has no src/tau2 package: {package_dir}")
    sys.path.insert(0, str(package_dir))

    import tau2
    from tau2.agent.base_agent import HalfDuplexAgent
    from tau2.data_model.message import AssistantMessage, ToolCall, UserMessage
    from tau2.domains.airline.environment import get_environment, get_tasks
    from tau2.user.user_simulator_base import HalfDuplexUser

    if not Path(tau2.__file__).resolve().is_relative_to(source):
        raise SystemExit("Imported tau2 package is not loaded from the verified pinned checkout.")

    from race_recovery.journal import ExecutionJournal
    from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget
    from race_recovery.tau_bench_runner import run_tau2_simulation

    task = next((item for item in get_tasks(task_split_name=None) if str(item.id) == TASK_ID), None)
    if task is None or task.initial_state is not None:
        raise SystemExit("Pinned English-airline Task 39 missing or initial_state changed.")
    reward_basis = {
        str(getattr(item, "value", item)).upper()
        for item in (task.evaluation_criteria.reward_basis or [])
    }
    if reward_basis != {"DB", "COMMUNICATE"}:
        raise SystemExit(f"Unexpected Task 39 reward basis: {sorted(reward_basis)}")
    if not task.user_scenario or EXPECTED_USER_ID not in task.user_scenario.instructions.known_info:
        raise SystemExit("Task 39 user known_info no longer contains the expected user ID.")
    reference_ids = [
        action.arguments["reservation_id"]
        for action in (task.evaluation_criteria.actions or [])
        if action.name == "cancel_reservation"
    ]
    if reference_ids != EXPECTED_CANCEL_IDS:
        raise SystemExit(f"Task 39 reference cancellation set changed: {reference_ids}")

    environment = get_environment(solo_mode=False)
    initial_ids = list(environment.tools.db.users[EXPECTED_USER_ID].reservations)
    if initial_ids != EXPECTED_PROFILE_IDS:
        raise SystemExit(f"Native profile changed: {initial_ids}")
    initial_snapshots = {
        rid: environment.tools.db.reservations[rid].model_dump_json()
        for rid in initial_ids
    }
    initial_ledger_lengths = {
        rid: len(environment.tools.db.reservations[rid].payment_history)
        for rid in EXPECTED_CANCEL_IDS
    }
    tools, policy = environment.get_tools(), environment.get_policy()
    trace: list[str] = []

    class ScriptedAgent(HalfDuplexAgent[dict]):
        def __init__(self):
            super().__init__(tools=tools, domain_policy=policy)

        def get_init_state(self, message_history=None):
            return {"phase": "ask_id", "ids": [], "index": 0, "reservations": {},
                    "cancel_ids": [], "cancel_index": 0}

        def tool(self, name, arguments, call_id):
            trace.append("agent_tool:" + name)
            return AssistantMessage(role="assistant", content=None, tool_calls=[
                ToolCall(id=call_id, name=name, arguments=arguments, requestor="assistant")
            ])

        def inspect_next(self, state):
            rid = state["ids"][state["index"]]
            return self.tool("get_reservation_details", {"reservation_id": rid},
                             f"task39-inspect-{state['index']}")

        def generate_next_message(self, message, state):
            text = message_text(message)
            phase = state["phase"]
            if phase == "ask_id":
                state["phase"] = "lookup"
                trace.append("agent_requests_user_id")
                return AssistantMessage(role="assistant",
                    content="Please share your airline account user ID so I can inspect your reservations."), state

            if phase == "lookup":
                if EXPECTED_USER_ID not in text:
                    raise AssertionError("User ID was not supplied.")
                state["phase"] = "inspect"
                return self.tool("get_user_details", {"user_id": EXPECTED_USER_ID},
                                 "task39-user-lookup"), state

            if phase == "inspect":
                if not state["ids"]:
                    state["ids"] = discover_profile_reservations(text)
                    trace.append("agent_discovers_all_seven_reservations")
                    return self.inspect_next(state), state
                item = parse_object(text)
                rid = state["ids"][state["index"]]
                if item.get("reservation_id") != rid or item.get("user_id") != EXPECTED_USER_ID:
                    raise AssertionError(f"Inspection result does not match reservation {rid}.")
                state["reservations"][rid] = item
                state["index"] += 1
                if state["index"] < len(state["ids"]):
                    return self.inspect_next(state), state
                state["cancel_ids"] = select_task39_cancellations(state["reservations"])
                trace.append("agent_selects_three_eligible_upcoming_reservations")
                state["phase"] = "reason_consent"
                return AssistantMessage(role="assistant", content=(
                    "I inspected all seven reservations. The eligible upcoming bookings are "
                    "8C8K4E (Business), LU15PA (Business), and MSJ4OA (insured Economy). "
                    "I will leave UDMOP1 and XAZ3C0 (uninsured Basic Economy), plus the "
                    "already-flown reservations I6M8JQ and 4XGCCM, unchanged. "
                    "What is your reason for cancelling, and do you explicitly want me "
                    "to cancel these three reservations?"
                )), state

            if phase == "reason_consent":
                lowered = text.lower()
                if not any(term in lowered for term in ("someone else", "someone who", "give up my seat")):
                    raise AssertionError("Cancellation reason was not the stated seat-giving reason.")
                if not any(term in lowered for term in ("yes", "please cancel", "go ahead")):
                    raise AssertionError("Explicit cancellation consent was not provided.")
                state["phase"] = "cancel"
                state["cancel_index"] = 0
                rid = state["cancel_ids"][0]
                return self.tool("cancel_reservation", {"reservation_id": rid},
                                 "task39-cancel-0"), state

            if phase == "cancel":
                result = parse_object(text)
                rid = state["cancel_ids"][state["cancel_index"]]
                if result.get("reservation_id") != rid or result.get("status") != "cancelled":
                    raise AssertionError(f"Native cancellation did not confirm {rid}.")
                state["cancel_index"] += 1
                if state["cancel_index"] < len(state["cancel_ids"]):
                    i = state["cancel_index"]
                    return self.tool("cancel_reservation",
                        {"reservation_id": state["cancel_ids"][i]}, f"task39-cancel-{i}"), state
                state["phase"] = "done"
                trace.append("agent_confirms_three_cancellations")
                return AssistantMessage(role="assistant", content=(
                    "The three eligible upcoming reservations are cancelled. "
                    "The four protected reservations remain unchanged."
                )), state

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
                content = "Please cancel my upcoming flights. I want to give up my seat for someone else who needs it."
            elif turn == 2:
                content = f"My user ID is {EXPECTED_USER_ID}."
            elif turn == 3:
                content = (
                    "My reason is that I want to give up my seat for someone else who needs it. "
                    "Yes, please cancel 8C8K4E, LU15PA, and MSJ4OA."
                )
            else:
                content = "###STOP###"
            trace.append(f"user_turn:{turn}")
            return UserMessage(role="user", content=content), state

    budget = BenchmarkToolBudget(max_calls=14)
    with tempfile.TemporaryDirectory(prefix="race-task39-lifecycle-") as temp_dir:
        journal_path = Path(temp_dir) / "task39-lifecycle.jsonl"
        with ExecutionJournal(journal_path, run_id="tau2-task39-scripted-lifecycle",
                              task_id=TASK_ID, replicate=0) as journal:
            result = run_tau2_simulation(
                domain="airline", agent=ScriptedAgent(), user=ScriptedUser(),
                environment=environment, agent_task=task.model_copy(deep=True),
                evaluator_task=task.model_copy(deep=True), journal=journal,
                tool_budget=budget, max_steps=40, max_errors=1, seed=39,
                validate_communication=True, strict_replay=True,
            )
        records = [json.loads(line) for line in journal_path.read_text(encoding="utf-8").splitlines()]

    dispatches = [r for r in records if r["event_type"] == "benchmark_tool_dispatching"]
    tool_names = [r["payload"]["tool_name"] for r in dispatches]
    expected_order = ["get_user_details"] + ["get_reservation_details"] * 7 + ["cancel_reservation"] * 3
    if tool_names != expected_order:
        raise SystemExit(f"Unexpected native tool order: {tool_names}")
    cancel_dispatches = [r for r in dispatches if r["payload"]["tool_name"] == "cancel_reservation"]
    if [r["payload"]["tool_call_id"] for r in cancel_dispatches] != [
        "task39-cancel-0", "task39-cancel-1", "task39-cancel-2"
    ]:
        raise SystemExit("Each Task 39 cancellation must be dispatched exactly once, in order.")
    if result.simulation_run.task_id != TASK_ID:
        raise SystemExit("Native SimulationRun task ID mismatch.")
    if not any(r["event_type"] == "benchmark_evaluation_completed" for r in records):
        raise SystemExit("DB + COMMUNICATE evaluator did not complete.")

    receipts = [r for r in records if r["event_type"] == "cancellation_baseline_received"]
    baselines = [r for r in records if r["event_type"] == "cancellation_baseline_dispatching"]
    if len(receipts) != 3 or len(baselines) != 3:
        raise SystemExit("Expected one pre-mutation baseline and receipt for each target cancellation.")

    db = environment.tools.db.reservations
    for rid in EXPECTED_CANCEL_IDS:
        reservation = db[rid]
        if reservation.status != "cancelled":
            raise SystemExit(f"Target reservation {rid} is not cancelled.")
        if len(reservation.payment_history) != initial_ledger_lengths[rid] + 1:
            raise SystemExit(f"Target {rid} does not have exactly one inverse ledger entry.")
        if sum(payment.amount for payment in reservation.payment_history) != 0:
            raise SystemExit(f"Target {rid} payment ledger does not net to zero.")
    for rid in EXPECTED_PRESERVE_IDS:
        if db[rid].model_dump_json() != initial_snapshots[rid]:
            raise SystemExit(f"Protected reservation {rid} was modified.")

    if budget.snapshot()["dispatched_calls"] != 14:
        raise SystemExit(f"Expected 14 budgeted calls, got {budget.snapshot()}")
    if result.reward_info.reward != 1.0:
        raise SystemExit(f"Task 39 deterministic evaluator reward was {result.reward_info.reward}, not 1.0.")

    print("TAU2_TASK39_SCRIPTED_LIFECYCLE_SMOKE_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT, "task_id": TASK_ID,
        "simulation_id": result.simulation_run.id,
        "message_count": len(result.simulation_run.messages or []),
        "native_tool_order": tool_names,
        "cancelled_reservations": EXPECTED_CANCEL_IDS,
        "preserved_reservations": EXPECTED_PRESERVE_IDS,
        "baseline_dispatches": len(baselines), "baseline_receipts": len(receipts),
        "tool_budget": budget.snapshot(), "evaluator_reward": result.reward_info.reward,
        "scripted_trace": trace, "qwen_calls": 0, "hosted_model_calls": 0,
        "confirmatory_trials": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
