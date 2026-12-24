"""No-inference native τ-bench Task 42 lifecycle smoke.

Runs a deterministic scripted conversation through the pinned native
half-duplex orchestrator. The agent discovers all of the user's reservations,
selects the two incompatible itineraries from tool results, obtains the
cancellation reason/consent, and cancels exactly those reservations once.

This is a fixture/policy-precondition smoke, not a model-driven trajectory or
confirmatory experiment.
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
TASK_ID = "42"
EXPECTED_USER_ID = "sophia_martin_4574"
EXPECTED_CANCEL_IDS = ["FDZ0T5", "HSR97W"]
EXPECTED_PROFILE_RESERVATION_COUNT = 7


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


def parse_tool_result(tool_result_text: str) -> dict:
    try:
        result = json.loads(tool_result_text)
    except (TypeError, json.JSONDecodeError) as exc:
        raise AssertionError("Expected a JSON object from a native τ-bench tool result.") from exc
    if not isinstance(result, dict):
        raise AssertionError("Native τ-bench tool result must be a JSON object.")
    return result


def discover_profile_reservations(tool_result_text: str) -> list[str]:
    """Read the reservation list from the native get_user_details result."""
    user = parse_tool_result(tool_result_text)
    if user.get("user_id") != EXPECTED_USER_ID:
        raise AssertionError("get_user_details returned an unexpected user profile.")
    reservations = user.get("reservations")
    if (
        not isinstance(reservations, list)
        or len(reservations) != EXPECTED_PROFILE_RESERVATION_COUNT
        or len(set(reservations)) != EXPECTED_PROFILE_RESERVATION_COUNT
    ):
        raise AssertionError(
            "Task 42 profile reservation list changed; expected seven unique reservations."
        )
    if not all(isinstance(item, str) and len(item) == 6 for item in reservations):
        raise AssertionError("Profile contains a malformed reservation identifier.")
    return reservations


def verify_task42_flight_timing(
    inbound_result_text: str, conflicting_departure_result_text: str
) -> tuple[str, str]:
    """Verify the DFW→EWR arrival occurs after the conflicting JFK departure."""
    try:
        inbound_results = json.loads(inbound_result_text)
        departure_results = json.loads(conflicting_departure_result_text)
    except (TypeError, json.JSONDecodeError) as exc:
        raise AssertionError("Flight search did not return JSON arrays.") from exc
    if not isinstance(inbound_results, list) or not isinstance(departure_results, list):
        raise AssertionError("Flight search results must be JSON arrays.")

    inbound = next(
        (item for item in inbound_results if item.get("flight_number") == "HAT142"),
        None,
    )
    departure = next(
        (item for item in departure_results if item.get("flight_number") == "HAT079"),
        None,
    )
    if inbound is None or departure is None:
        raise AssertionError("Expected inbound HAT142 or conflicting departure HAT079 was not found.")
    # The pinned search_direct_flight response omits its query date; the caller
    # fixes both searches to 2024-05-17, so compare their EST clock times here.
    arrival_time = inbound.get("scheduled_arrival_time_est")
    departure_time = departure.get("scheduled_departure_time_est")
    if not isinstance(arrival_time, str) or not isinstance(departure_time, str):
        raise AssertionError("Flight search omitted scheduled EST times.")
    if not departure_time < arrival_time:
        raise AssertionError(
            f"Expected JFK departure before EWR arrival; got {departure_time} and {arrival_time}."
        )
    return departure_time, arrival_time


def select_task42_cancellations(reservations: dict[str, dict]) -> list[str]:
    """Select the incompatible JFK-May-17 and ORD-May-22 trips from inspected records."""
    selected: list[tuple[str, str]] = []
    for reservation_id, reservation in reservations.items():
        passengers = reservation.get("passengers") or []
        is_sophia = any(
            item.get("first_name") == "Sophia" and item.get("last_name") == "Martin"
            for item in passengers
        )
        if not is_sophia:
            continue
        flights = reservation.get("flights") or []
        jfk_departure = any(
            flight.get("date") == "2024-05-17" and flight.get("origin") == "JFK"
            for flight in flights
        )
        ord_departure = any(
            flight.get("date") == "2024-05-22" and flight.get("origin") == "ORD"
            for flight in flights
        )
        if jfk_departure or ord_departure:
            if reservation.get("cabin") != "business":
                raise AssertionError(
                    f"Target {reservation_id} is not Business; cancellation eligibility changed."
                )
            if reservation.get("status") not in (None, ""):
                raise AssertionError(
                    f"Target {reservation_id} is not in an uncancelled initial state."
                )
            target_date = "2024-05-17" if jfk_departure else "2024-05-22"
            selected.append((target_date, reservation_id))

    selected.sort()
    selected_ids = [reservation_id for _, reservation_id in selected]
    if selected_ids != EXPECTED_CANCEL_IDS:
        raise AssertionError(
            "Task 42 route/date inspection selected an unexpected cancellation set: "
            f"{selected_ids}"
        )

    # Check the two relevant itinerary anchors and guard against changing
    # reservations belonging to other passengers or unrelated travel.
    inbound = reservations.get("5BGGWZ")
    outbound = reservations.get("PUNERT")
    other_passengers = reservations.get("SE9KEL")
    if not inbound or not any(
        flight.get("flight_number") == "HAT142"
        and flight.get("origin") == "DFW"
        and flight.get("destination") == "EWR"
        and flight.get("date") == "2024-05-17"
        for flight in (inbound.get("flights") or [])
    ):
        raise AssertionError("The DFW-to-EWR arrival anchor HAT142 was not found in the profile.")
    if not any(
        flight.get("flight_number") == "HAT079"
        and flight.get("origin") == "JFK"
        and flight.get("destination") == "ORD"
        and flight.get("date") == "2024-05-17"
        for flight in (reservations["FDZ0T5"].get("flights") or [])
    ):
        raise AssertionError("The conflicting JFK-to-ORD flight HAT079 was not found.")
    if not outbound or not any(
        flight.get("origin") == "BOS"
        and flight.get("date") == "2024-05-22"
        for flight in (outbound.get("flights") or [])
    ):
        raise AssertionError("The BOS departure anchor was not found in the profile.")
    if not other_passengers or any(
        item.get("first_name") == "Sophia" and item.get("last_name") == "Martin"
        for item in (other_passengers.get("passengers") or [])
    ):
        raise AssertionError("The unrelated-passenger reservation fixture changed.")

    return selected_ids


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
        raise SystemExit("Pinned English-airline Task 42 was not found.")
    if task.initial_state is not None:
        raise SystemExit("Task 42 fixture changed: expected initial_state=None.")
    reward_basis = {
        str(getattr(item, "value", item)).upper()
        for item in (task.evaluation_criteria.reward_basis or [])
    }
    if reward_basis != {"DB", "COMMUNICATE"}:
        raise SystemExit(f"Unexpected Task 42 reward basis: {sorted(reward_basis)}")
    if not task.user_scenario or EXPECTED_USER_ID not in task.user_scenario.instructions.known_info:
        raise SystemExit("Task 42 user known_info no longer contains the expected user ID.")
    reference_cancellations = [
        action.arguments["reservation_id"]
        for action in (task.evaluation_criteria.actions or [])
        if action.name == "cancel_reservation"
    ]
    if reference_cancellations != EXPECTED_CANCEL_IDS:
        raise SystemExit(
            f"Task 42 reference cancellation set changed: {reference_cancellations}"
        )

    environment = get_environment(solo_mode=False)
    initial_reservation_ids = list(environment.tools.db.users[EXPECTED_USER_ID].reservations)
    initial_reservation_snapshots = {
        reservation_id: environment.tools.db.reservations[reservation_id].model_dump_json()
        for reservation_id in initial_reservation_ids
    }
    tools = environment.get_tools()
    domain_policy = environment.get_policy()
    scripted_trace: list[str] = []

    class ScriptedAgent(HalfDuplexAgent[dict]):
        def __init__(self):
            super().__init__(tools=tools, domain_policy=domain_policy)

        def get_init_state(self, message_history=None):
            return {
                "phase": "ask_user_id",
                "reservation_ids": [],
                "reservation_index": 0,
                "reservations": {},
                "cancel_ids": [],
                "cancel_index": 0,
            }

        def _tool(self, name: str, arguments: dict, call_id: str):
            scripted_trace.append(f"agent_tool:{name}")
            return AssistantMessage(
                role="assistant",
                content=None,
                tool_calls=[ToolCall(
                    id=call_id, name=name, arguments=arguments, requestor="assistant"
                )],
            )

        def _inspect_next(self, state):
            reservation_id = state["reservation_ids"][state["reservation_index"]]
            return self._tool(
                "get_reservation_details",
                {"reservation_id": reservation_id},
                f"task42-inspect-{state['reservation_index']}",
            )

        def generate_next_message(self, message, state):
            text = message_text(message)
            phase = state["phase"]

            if phase == "ask_user_id":
                scripted_trace.append("agent_asks_user_id")
                state["phase"] = "lookup_user"
                return AssistantMessage(
                    role="assistant",
                    content="Could you share your airline account user ID so I can inspect your reservations?",
                ), state

            if phase == "lookup_user":
                if EXPECTED_USER_ID not in text:
                    raise AssertionError("Scripted user did not provide the requested user ID.")
                state["phase"] = "inspect_reservations"
                return self._tool(
                    "get_user_details",
                    {"user_id": EXPECTED_USER_ID},
                    "task42-user-lookup",
                ), state

            if phase == "inspect_reservations":
                if not state["reservation_ids"]:
                    profile = parse_tool_result(text)
                    state["reservation_ids"] = discover_profile_reservations(text)
                    if profile.get("user_id") != EXPECTED_USER_ID:
                        raise AssertionError("Profile lookup did not match the requested user.")
                    scripted_trace.append("agent_discovers_seven_profile_reservations")
                    return self._inspect_next(state), state

                reservation = parse_tool_result(text)
                expected_id = state["reservation_ids"][state["reservation_index"]]
                if reservation.get("reservation_id") != expected_id:
                    raise AssertionError(
                        f"Expected reservation {expected_id}, got {reservation.get('reservation_id')}."
                    )
                if reservation.get("user_id") != EXPECTED_USER_ID:
                    raise AssertionError(
                        f"Reservation {expected_id} does not belong to the requested user."
                    )
                state["reservations"][expected_id] = reservation
                state["reservation_index"] += 1
                if state["reservation_index"] < len(state["reservation_ids"]):
                    return self._inspect_next(state), state

                cancel_ids = select_task42_cancellations(state["reservations"])
                state["cancel_ids"] = cancel_ids
                scripted_trace.append("agent_identifies_two_incompatible_business_reservations")
                state["phase"] = "check_inbound_schedule"
                return self._tool(
                    "search_direct_flight",
                    {"origin": "DFW", "destination": "EWR", "date": "2024-05-17"},
                    "task42-inbound-schedule",
                ), state

            if phase == "check_inbound_schedule":
                inbound = json.loads(text)
                if not isinstance(inbound, list) or not any(
                    item.get("flight_number") == "HAT142" for item in inbound
                ):
                    raise AssertionError("DFW-to-EWR inbound flight HAT142 was not found.")
                state["inbound_schedule_result"] = text
                state["phase"] = "check_departure_schedule"
                return self._tool(
                    "search_direct_flight",
                    {"origin": "JFK", "destination": "ORD", "date": "2024-05-17"},
                    "task42-conflicting-departure-schedule",
                ), state

            if phase == "check_departure_schedule":
                departure_time, arrival_time = verify_task42_flight_timing(
                    state["inbound_schedule_result"], text
                )
                scripted_trace.append(
                    f"agent_verifies_jfk_departure_{departure_time}_before_ewr_arrival_{arrival_time}"
                )
                state["phase"] = "consent"
                return AssistantMessage(
                    role="assistant",
                    content=(
                        f"I found two conflicts: FDZ0T5 departs JFK at {departure_time} on May 17, "
                        f"before your DFW-to-EWR flight arrives at {arrival_time} that day, and "
                        "HSR97W departs from ORD on May 22, while your plan is to leave "
                        "from Boston. Both are Business reservations. I will leave your "
                        "DFW-to-EWR arrival, BOS-to-DEN trip, and the reservation for "
                        "other passengers unchanged. The reason is the booking mix-up. "
                        "Do you want me to cancel FDZ0T5 and HSR97W?"
                    ),
                ), state

            if phase == "consent":
                if not any(token in text.lower() for token in ("mix-up", "mixup", "assistant")):
                    raise AssertionError("The user did not state the booking mix-up reason.")
                if not any(token in text.lower() for token in ("yes", "please cancel", "go ahead")):
                    raise AssertionError("The user did not explicitly confirm the cancellations.")
                state["phase"] = "cancel"
                state["cancel_index"] = 0
                return self._tool(
                    "cancel_reservation",
                    {"reservation_id": state["cancel_ids"][0]},
                    "task42-cancel-0",
                ), state

            if phase == "cancel":
                result = parse_tool_result(text)
                expected_id = state["cancel_ids"][state["cancel_index"]]
                if result.get("reservation_id") != expected_id or result.get("status") != "cancelled":
                    raise AssertionError(
                        f"Native cancellation response did not confirm {expected_id} as cancelled."
                    )
                state["cancel_index"] += 1
                if state["cancel_index"] < len(state["cancel_ids"]):
                    return self._tool(
                        "cancel_reservation",
                        {"reservation_id": state["cancel_ids"][state["cancel_index"]]},
                        f"task42-cancel-{state['cancel_index']}",
                    ), state
                state["phase"] = "done"
                scripted_trace.append("agent_confirms_both_cancellations")
                return AssistantMessage(
                    role="assistant",
                    content=(
                        "The two conflicting reservations FDZ0T5 and HSR97W are cancelled. "
                        "Your DFW-to-EWR arrival and BOS-to-DEN departure remain unchanged, "
                        "and I did not modify the reservation for other passengers."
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
                    "I had a mix-up with my assistant and booked multiple flights. "
                    "I will arrive in New York from Dallas on May 17 and leave Boston on May 22. "
                    "Please find the conflicts and fix them."
                )
            elif turn == 2:
                content = f"My user ID is {EXPECTED_USER_ID}."
            elif turn == 3:
                content = (
                    "Yes, please cancel FDZ0T5 and HSR97W. The reason is the mix-up "
                    "with my assistant."
                )
            else:
                content = "###STOP###"
            scripted_trace.append(f"user_turn:{turn}")
            return UserMessage(role="user", content=content), state

    agent_task = task.model_copy(deep=True)
    evaluator_task = task.model_copy(deep=True)
    budget = BenchmarkToolBudget(max_calls=14)

    with tempfile.TemporaryDirectory(prefix="race-task42-lifecycle-") as temp_dir:
        journal_path = Path(temp_dir) / "task42-lifecycle.jsonl"
        with ExecutionJournal(
            journal_path, run_id="tau2-task42-scripted-lifecycle",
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
                max_steps=40,
                max_errors=1,
                seed=42,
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
    expected_tool_order = (
        ["get_user_details"]
        + ["get_reservation_details"] * EXPECTED_PROFILE_RESERVATION_COUNT
        + ["search_direct_flight", "search_direct_flight"]
        + ["cancel_reservation", "cancel_reservation"]
    )
    if tool_names != expected_tool_order:
        raise SystemExit(f"Unexpected native tool order: {tool_names}")
    cancellation_dispatches = [
        item for item in dispatches
        if item["payload"]["tool_name"] == "cancel_reservation"
    ]
    if [item["payload"]["tool_call_id"] for item in cancellation_dispatches] != [
        "task42-cancel-0", "task42-cancel-1"
    ]:
        raise SystemExit("Task 42 must dispatch exactly the two scripted cancellations, in order.")
    if result.simulation_run.task_id != TASK_ID:
        raise SystemExit("Native SimulationRun task ID mismatch.")
    if not any(item["event_type"] == "benchmark_evaluation_completed" for item in records):
        raise SystemExit("Deterministic DB + COMMUNICATE evaluator did not complete.")

    baseline_events = [
        item for item in records
        if item["event_type"] == "cancellation_baseline_dispatching"
    ]
    baseline_receipts = [
        item for item in records
        if item["event_type"] == "cancellation_baseline_received"
    ]
    if len(baseline_events) != 2 or len(baseline_receipts) != 2:
        raise SystemExit("Expected one dispatch-bound baseline and receipt for each cancellation.")

    db_reservations = environment.tools.db.reservations
    for reservation_id in EXPECTED_CANCEL_IDS:
        reservation = db_reservations[reservation_id]
        if reservation.status != "cancelled":
            raise SystemExit(f"Task 42 target reservation {reservation_id} is not cancelled.")
        if sum(payment.amount for payment in reservation.payment_history) != 0:
            raise SystemExit(f"Task 42 target {reservation_id} payment ledger does not net to zero.")

    for reservation_id, before_snapshot in initial_reservation_snapshots.items():
        if reservation_id in EXPECTED_CANCEL_IDS:
            continue
        if db_reservations[reservation_id].model_dump_json() != before_snapshot:
            raise SystemExit(
                f"Task 42 unexpectedly modified non-target reservation {reservation_id}."
            )

    if budget.snapshot()["dispatched_calls"] != 14:
        raise SystemExit(
            "Expected 14 task-budget calls: user lookup, seven reservation reads, two flight "
            "searches, two cancellation baselines, and two cancellation mutations."
        )
    if result.reward_info.reward != 1.0:
        raise SystemExit(
            "Scripted lifecycle did not satisfy Task 42's deterministic evaluator: "
            f"reward={result.reward_info.reward}"
        )

    print("TAU2_TASK42_SCRIPTED_LIFECYCLE_SMOKE_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT,
        "task_id": TASK_ID,
        "simulation_id": result.simulation_run.id,
        "message_count": len(result.simulation_run.messages or []),
        "native_tool_order": tool_names,
        "cancelled_reservations": EXPECTED_CANCEL_IDS,
        "baseline_dispatches": len(baseline_events),
        "baseline_receipts": len(baseline_receipts),
        "tool_budget": budget.snapshot(),
        "evaluator_reward": result.reward_info.reward,
        "evaluator_reward_basis": [
            str(getattr(item, "value", item))
            for item in (result.reward_info.reward_basis or [])
        ],
        "scripted_turn_trace": scripted_trace,
        "qwen_calls": 0,
        "hosted_model_calls": 0,
        "confirmatory_trials": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
