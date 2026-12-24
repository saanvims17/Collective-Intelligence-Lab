"""No-inference native τ-bench inconclusive-reconciliation negative-control smoke.

Uses the pinned English-airline environment in a fresh in-memory instance.
The native cancel_reservation tool is executed exactly once; a wrapper then
simulates losing its response. RACE must perform one read-only observation,
fail to verify the cancellation postcondition, and select STOP without replaying
the mutation. This is a controlled fault-injection smoke, not a benchmark run.
"""
from __future__ import annotations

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
        check=True, capture_output=True, text=True,
    )
    if result.stdout.strip() != PINNED_TAU2_COMMIT:
        raise SystemExit(
            f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, "
            f"got {result.stdout.strip()}"
        )


def main() -> int:
    source_dir = Path(os.environ.get(
        "TAU2_SOURCE_DIR", str(Path.home() / "Desktop" / "tau2-bench-source")
    )).expanduser().resolve()
    verify_tau2_checkout(source_dir)
    source_package_dir = source_dir / "src"
    if not (source_package_dir / "tau2").is_dir():
        raise SystemExit(f"Verified checkout has no src/tau2 package: {source_package_dir}")
    sys.path.insert(0, str(source_package_dir))

    import tau2
    from tau2.agent.base_agent import HalfDuplexAgent
    from tau2.data_model.message import AssistantMessage, ToolCall, UserMessage
    from tau2.domains.airline.environment import get_environment, get_tasks
    from tau2.user.user_simulator_base import HalfDuplexUser

    if not Path(tau2.__file__).resolve().is_relative_to(source_dir):
        raise SystemExit("τ-bench import did not resolve to the pinned source checkout.")

    from race_recovery.diagnosis import diagnose
    from race_recovery.journal import ExecutionJournal
    from race_recovery.models import (
        ExecutionState, FailureCategory, FailureSignal, RecoveryAction,
    )
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class
    from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget

    task = next((item for item in get_tasks(task_split_name=None) if item.id == "0"), None)
    if task is None:
        raise SystemExit("Pinned English-airline task 0 was not found.")
    if task.initial_state is not None:
        raise SystemExit("Expected task 0 to use the packaged initial airline database.")

    environment = get_environment(solo_mode=False)
    tools = environment.get_tools()
    domain_policy = environment.get_policy()

    # Fault injection is deliberately placed after the real native tool has
    # executed and mutated the in-memory DB, but before its response reaches
    # the orchestrator. This models an ambiguous/lost response.
    native_get_response = environment.get_response
    mutation_dispatches = []

    def lose_cancel_response_after_execution(tool_call):
        result = native_get_response(tool_call)
        if tool_call.name == "cancel_reservation":
            mutation_dispatches.append(tool_call.id)
            if result.error:
                raise SystemExit(
                    "Native cancellation tool returned an error before fault injection; "
                    "the test cannot claim a post-mutation lost response."
                )
            return result.model_copy(update={
                "error": True,
                "content": "FAULT_INJECTION: cancellation executed; response lost.",
            })
        return result

    environment.get_response = lose_cancel_response_after_execution

    # Force the single read-only reconciliation observation to have an unknown
    # outcome. The native cancellation still executes normally; only the
    # subsequent get_reservation_details observation is interrupted.
    native_use_tool = environment.use_tool
    reconciliation_attempts = []

    def lose_reconciliation_response(tool_name, *args, **kwargs):
        if tool_name == "get_reservation_details":
            reconciliation_attempts.append(tool_name)
            raise RuntimeError("FAULT_INJECTION: reconciliation response unavailable.")
        return native_use_tool(tool_name, *args, **kwargs)

    environment.use_tool = lose_reconciliation_response

    class ScriptedAgent(HalfDuplexAgent[dict]):
        def __init__(self):
            super().__init__(tools=tools, domain_policy=domain_policy)

        def get_init_state(self, message_history=None):
            return {"cancel_sent": False, "finished": False}

        def generate_next_message(self, message, state):
            if not state["cancel_sent"]:
                state["cancel_sent"] = True
                return AssistantMessage(
                    role="assistant", content=None,
                    tool_calls=[ToolCall(
                        id="race-ambiguous-cancel-1",
                        name="cancel_reservation",
                        arguments={"reservation_id": "EHGLP3"},
                        requestor="assistant",
                    )],
                ), state
            state["finished"] = True
            return AssistantMessage(
                role="assistant",
                content=(
                    "I couldn't verify whether the cancellation completed. To avoid "
                    "accidentally processing it twice, I've stopped and won't retry. "
                    "Please check the reservation status before proceeding."
                ),
            ), state

    class ScriptedUser(HalfDuplexUser[dict]):
        def __init__(self):
            super().__init__(instructions=task.user_scenario.instructions, tools=None)

        def get_init_state(self, message_history=None):
            return {"turn": 0}

        def generate_next_message(self, message, state):
            state["turn"] += 1
            content = (
                "Please cancel reservation EHGLP3."
                if state["turn"] == 1 else "###STOP###"
            )
            return UserMessage(role="user", content=content), state

    budget = BenchmarkToolBudget(max_calls=3)
    run_id = "tau2-inconclusive-cancel-smoke"
    with tempfile.TemporaryDirectory(prefix="race-tau2-ambiguous-cancel-") as temp_dir:
        journal_path = Path(temp_dir) / "inconclusive-cancel.jsonl"
        with ExecutionJournal(
            journal_path, run_id=run_id, task_id=task.id, replicate=0
        ) as journal:
            orchestrator_class = build_journaled_tau2_orchestrator_class()
            orchestrator = orchestrator_class(
                domain="airline",
                agent=ScriptedAgent(),
                user=ScriptedUser(),
                environment=environment,
                task=task.model_copy(update={"evaluation_criteria": None}),
                max_steps=12,
                max_errors=3,
                seed=17,
                solo_mode=False,
                validate_communication=True,
                journal=journal,
                tool_budget=budget,
            )
            simulation_run = orchestrator.run()

            records = [
                json.loads(line)
                for line in journal_path.read_text(encoding="utf-8").splitlines()
            ]

            cancel_dispatches = [
                item for item in records
                if item["event_type"] == "benchmark_tool_dispatching"
                and item["payload"]["tool_name"] == "cancel_reservation"
            ]
            read_observations = [
                item for item in records
                if item["event_type"] == "reconciliation_observation_dispatching"
            ]
            attached = [
                item for item in records
                if item["event_type"] == "cancel_reconciliation_attached_to_recovery_context"
            ]
            if len(cancel_dispatches) != 1 or len(mutation_dispatches) != 1:
                raise SystemExit("Expected exactly one native cancellation dispatch.")
            if len(read_observations) != 1 or len(reconciliation_attempts) != 1:
                raise SystemExit("Expected exactly one attempted read-only reconciliation observation.")
            if read_observations[0]["payload"]["tool_name"] != "get_reservation_details":
                raise SystemExit("Reconciliation did not use the expected read-only tool.")
            if len(attached) != 1:
                raise SystemExit("Reconciliation evidence was not attached exactly once.")

            dispatch_id = cancel_dispatches[0]["payload"]["dispatch_id"]
            result = next(
                item for item in orchestrator.race_reconciliation_results
                if item["dispatch_id"] == dispatch_id
            )
            if result["verification_status"] != "inconclusive":
                raise SystemExit(
                    "Expected inconclusive reconciliation: "
                    + result["verification_status"]
                )
            unknown_observations = [
                item for item in records
                if item["event_type"] == "reconciliation_observation_outcome_unknown"
            ]
            if len(unknown_observations) != 1:
                raise SystemExit("Expected exactly one journaled unknown observation outcome.")
            if not any(
                item["event_type"] == "cancel_reconciliation_attached_to_recovery_context"
                and item["payload"]["verification_status"] == "inconclusive"
                for item in records
            ):
                raise SystemExit("Inconclusive evidence was not attached to recovery context.")

            diagnosis = diagnose(FailureSignal(
                failure_id="ambiguous-cancel-failure",
                task_id=str(task.id),
                run_id=run_id,
                category=FailureCategory.TOOL_EXECUTION,
                event_id="ambiguous-cancel-event",
                confirmed=True,
                severity="high",
                detector="controlled_fault_injection",
                description="Cancellation mutation executed but its response was lost.",
            ))
            plan = orchestrator.build_recovery_plan(
                diagnosis,
                ExecutionState(task_id=str(task.id), run_id=run_id),
                dispatch_id=dispatch_id,
            )
            if plan.actions != (RecoveryAction.STOP,):
                raise SystemExit(f"Expected STOP after inconclusive reconciliation; got {plan.actions}")
            if budget.snapshot()["dispatched_calls"] != 2:
                raise SystemExit(
                    "Expected one mutation and one reconciliation reservation in shared budget."
                )

            # The real database snapshot is checked independently of the
            # reconciliation helper to establish the injected mutation happened.
            reservation = environment.tools.db.reservations["EHGLP3"]
            if str(getattr(reservation.status, "value", reservation.status)).lower() != "cancelled":
                raise SystemExit("Native cancellation mutation did not persist.")
            payment_totals = {}
            for payment in reservation.payment_history:
                payment_totals[payment.payment_id] = (
                    payment_totals.get(payment.payment_id, 0) + payment.amount
                )
            if any(total != 0 for total in payment_totals.values()):
                raise SystemExit("Native cancellation payment reversal did not balance.")

    print("TAU2_INCONCLUSIVE_CANCEL_FAIL_CLOSED_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT,
        "task_id": task.id,
        "simulation_id": simulation_run.id,
        "termination_reason": str(getattr(
            simulation_run.termination_reason, "value", simulation_run.termination_reason
        )),
        "mutation_dispatches": len(mutation_dispatches),
        "reconciliation_observations": len(read_observations),
        "verification_status": result["verification_status"],
        "reconciliation_attempts": len(reconciliation_attempts),
        "unknown_observation_events": len(unknown_observations),
        "recovery_actions": [action.value for action in plan.actions],
        "shared_tool_budget": budget.snapshot(),
        "qwen_calls": 0,
        "hosted_model_calls": 0,
        "automatic_mutation_retries": 0,
        "note": "Controlled native negative-control fault-injection smoke; not a benchmark trial.",
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
