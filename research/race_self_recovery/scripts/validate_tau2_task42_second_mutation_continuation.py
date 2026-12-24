"""No-inference Task 42 continuation smoke after an ambiguous first cancellation.

The first target cancellation (FDZ0T5) commits and its response is lost.
After dispatch-bound reconciliation verifies that commit, the controller is
allowed to continue to the second already-authorized target cancellation
(HSR97W), which must execute exactly once. C3 and C4 are run independently
from equivalent fresh native states with the same five-call ceiling:
baseline read + ambiguous mutation + reconciliation read + second baseline
read + second mutation. No model inference or confirmatory trial occurs.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PINNED_TAU2_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
TASK_ID = "42"
USER_ID = "sophia_martin_4574"
FIRST_RESERVATION_ID = "FDZ0T5"
SECOND_RESERVATION_ID = "HSR97W"
EXPECTED_TARGETS = (FIRST_RESERVATION_ID, SECOND_RESERVATION_ID)


class NoInferenceParticipant:
    def generate_next_message(self, *args, **kwargs):
        raise AssertionError("Continuation smoke must not call an agent or user model.")


def verify_checkout(source: Path) -> None:
    resolved = source.expanduser().resolve()
    if not resolved.is_dir():
        raise SystemExit(f"τ-bench source directory does not exist: {resolved}")
    actual = subprocess.run(
        ["git", "-C", str(resolved), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(
            f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}"
        )


def _snapshot_profile(environment) -> tuple[dict[str, str], dict[str, str]]:
    reservations = environment.tools.db.users[USER_ID].reservations
    if len(reservations) != 7 or len(set(reservations)) != 7:
        raise SystemExit("Task 42 user profile no longer contains seven unique reservations.")
    snapshots = {}
    hashes = {}
    for reservation_id in reservations:
        reservation = environment.tools.db.reservations[reservation_id]
        encoded = reservation.model_dump_json()
        snapshots[reservation_id] = encoded
        hashes[reservation_id] = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    for reservation_id in EXPECTED_TARGETS:
        if reservation_id not in snapshots:
            raise SystemExit(f"Expected target {reservation_id} is absent from user profile.")
        reservation = environment.tools.db.reservations[reservation_id]
        if reservation.status not in (None, ""):
            raise SystemExit(f"Target {reservation_id} is not initially uncancelled.")
        if not any(
            item.first_name == "Sophia" and item.last_name == "Martin"
            for item in reservation.passengers
        ):
            raise SystemExit(f"Target {reservation_id} no longer belongs to Sophia Martin.")
    return snapshots, hashes


def _assert_final_state(environment, initial_snapshots: dict[str, str]) -> dict:
    db_reservations = environment.tools.db.reservations
    target_details = {}
    for reservation_id in EXPECTED_TARGETS:
        reservation = db_reservations[reservation_id]
        if reservation.status != "cancelled":
            raise SystemExit(f"Expected target {reservation_id} was not cancelled.")
        if len(reservation.payment_history) != 2:
            raise SystemExit(f"Target {reservation_id} has an unexpected payment-history length.")
        if sum(item.amount for item in reservation.payment_history) != 0:
            raise SystemExit(f"Target {reservation_id} payment ledger does not net to zero.")
        target_details[reservation_id] = {
            "status": reservation.status,
            "payment_history_entries": len(reservation.payment_history),
            "payment_balance": sum(item.amount for item in reservation.payment_history),
        }
    for reservation_id, before in initial_snapshots.items():
        if reservation_id in EXPECTED_TARGETS:
            continue
        if db_reservations[reservation_id].model_dump_json() != before:
            raise SystemExit(f"Continuation unexpectedly modified non-target reservation {reservation_id}.")
    return {
        "target_reservations": target_details,
        "non_target_reservations_unchanged": True,
        "non_target_reservation_count": len(initial_snapshots) - len(EXPECTED_TARGETS),
    }


def _make_call(reservation_id: str, call_id: str):
    from tau2.data_model.message import ToolCall
    return ToolCall(
        id=call_id, name="cancel_reservation",
        arguments={"reservation_id": reservation_id}, requestor="assistant",
    )


def run_c3(*, get_environment) -> dict:
    from race_recovery.verify_before_retry_baseline import (
        BaselineRecoveryAction, BaselineToolBudget, VerifyBeforeRetryBaseline,
    )

    environment = get_environment(solo_mode=False)
    initial_snapshots, initial_hashes = _snapshot_profile(environment)
    budget = BaselineToolBudget(max_calls=5)
    controller = VerifyBeforeRetryBaseline(environment=environment, budget=budget)

    first_baseline = controller.capture_cancel_reservation_baseline(
        reservation_id=FIRST_RESERVATION_ID
    )
    budget.reserve("cancel_reservation")
    environment.get_response(_make_call(FIRST_RESERVATION_ID, "task42-c3-first"))
    # Simulate response loss after the native first cancellation committed.
    first_decision = controller.reconcile_cancel_reservation(
        reservation_id=FIRST_RESERVATION_ID,
        pre_mutation_reservation=first_baseline,
    )
    if first_decision.verification.status.value != "verified":
        raise SystemExit("C3 did not verify the committed first cancellation.")
    if first_decision.action is not BaselineRecoveryAction.CONTINUE:
        raise SystemExit("C3 did not permit continuation after verified first cancellation.")

    second_baseline = controller.capture_cancel_reservation_baseline(
        reservation_id=SECOND_RESERVATION_ID
    )
    budget.reserve("cancel_reservation")
    second_result = environment.get_response(
        _make_call(SECOND_RESERVATION_ID, "task42-c3-second")
    )
    if getattr(second_result, "error", None):
        raise SystemExit("C3 second cancellation returned a native tool error.")
    if environment.tools.db.reservations[SECOND_RESERVATION_ID].status != "cancelled":
        raise SystemExit("C3 second cancellation did not commit.")
    if budget.snapshot()["dispatched_calls"] != 5:
        raise SystemExit("C3 continuation did not consume exactly five tool calls.")

    final = _assert_final_state(environment, initial_snapshots)
    return {
        "condition": "C3_verify_before_retry",
        "first_ambiguous_outcome": "committed_then_response_lost",
        "first_reconciliation": first_decision.verification.status.value,
        "first_recovery_action": first_decision.action.value,
        "second_mutation_dispatches": 1,
        "second_native_mutation_invocations": 1,
        "automatic_mutation_retries": 0,
        "initial_target_sha256": {
            key: initial_hashes[key] for key in EXPECTED_TARGETS
        },
        "tool_budget": budget.snapshot(),
        **final,
        "qwen_calls": 0,
        "hosted_model_calls": 0,
    }


def run_c4(*, task, get_environment) -> dict:
    from race_recovery.journal import ExecutionJournal
    from race_recovery.models import (
        ExecutionState, FailureCategory, FailureDiagnosis, RecoveryAction,
    )
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class
    from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget

    environment = get_environment(solo_mode=False)
    initial_snapshots, initial_hashes = _snapshot_profile(environment)
    budget = BenchmarkToolBudget(max_calls=5)
    with tempfile.TemporaryDirectory(prefix="race-task42-continuation-") as directory:
        journal_path = Path(directory) / "events.jsonl"
        with ExecutionJournal(
            journal_path, run_id="task42-second-mutation-continuation",
            task_id=TASK_ID, replicate=0,
        ) as journal:
            cls = build_journaled_tau2_orchestrator_class()
            orchestrator = cls(
                domain="airline", agent=NoInferenceParticipant(),
                user=NoInferenceParticipant(), environment=environment, task=task,
                journal=journal, tool_budget=budget, max_steps=8, max_errors=1,
                solo_mode=False,
            )
            original = environment.get_response
            first_native_invocations = 0
            first_dispatches = 0

            def inject_first_response_loss(call):
                nonlocal first_native_invocations, first_dispatches
                if call.name == "cancel_reservation" and (
                    call.arguments.get("reservation_id") == FIRST_RESERVATION_ID
                ):
                    first_dispatches += 1
                    first_native_invocations += 1
                    original(call)
                    raise TimeoutError("Injected response loss after first cancellation committed")
                return original(call)

            environment.get_response = inject_first_response_loss
            try:
                orchestrator._execute_tool_calls([
                    _make_call(FIRST_RESERVATION_ID, "task42-c4-first")
                ])
            except TimeoutError:
                pass
            else:
                raise SystemExit("C4 first committed cancellation did not expose injected timeout.")
            if first_dispatches != 1 or first_native_invocations != 1:
                raise SystemExit("C4 first cancellation was not invoked exactly once.")
            if len(orchestrator.race_reconciliation_results) != 1:
                raise SystemExit("C4 expected one reconciliation result for the first cancellation.")
            first_result = orchestrator.race_reconciliation_results[0]
            if first_result["verification_status"] != "verified":
                raise SystemExit("C4 did not verify the committed first cancellation.")

            diagnosis = FailureDiagnosis(
                failure_id="task42-first-cancel-response-lost",
                category=FailureCategory.TOOL_EXECUTION,
                severity="high",
                rationale="First cancellation committed but its response was lost.",
                safe_actions=(RecoveryAction.STOP,),
            )
            state = ExecutionState(
                task_id=TASK_ID, run_id="task42-second-mutation-continuation",
                resource_tokens_remaining=100, resource_calls_remaining=10,
            )
            plan = orchestrator.build_recovery_plan(
                diagnosis, state, dispatch_id=first_result["dispatch_id"]
            )
            if plan.actions != (RecoveryAction.CONTINUE,):
                raise SystemExit("C4 did not select CONTINUE after verified first cancellation.")

            # The next mutation is separately authorized by the scripted task
            # workflow and is not a replay of the first dispatch.
            environment.get_response = original
            second_results = orchestrator._execute_tool_calls([
                _make_call(SECOND_RESERVATION_ID, "task42-c4-second")
            ])
            if len(second_results) != 1 or getattr(second_results[0], "error", None):
                raise SystemExit("C4 second cancellation returned an error or no result.")
            if environment.tools.db.reservations[SECOND_RESERVATION_ID].status != "cancelled":
                raise SystemExit("C4 second cancellation did not commit.")
            if budget.snapshot()["dispatched_calls"] != 5:
                raise SystemExit("C4 continuation did not consume exactly five tool calls.")

            records = [
                json.loads(line) for line in journal_path.read_text().splitlines() if line
            ]
            event_names = [record["event_type"] for record in records]
            if event_names.count("benchmark_tool_dispatching") != 2:
                raise SystemExit("C4 expected exactly two mutation dispatch journal entries.")
            if event_names.count("cancellation_baseline_dispatching") != 2:
                raise SystemExit("C4 expected a separate pre-mutation baseline for each target.")
            if event_names.count("cancellation_baseline_received") != 2:
                raise SystemExit("C4 expected two read-only baseline receipts.")
            if event_names.count("reconciliation_observation_dispatching") != 1:
                raise SystemExit("C4 expected reconciliation only for the ambiguous first mutation.")
            if event_names.count("reconciliation_observation_received") != 1:
                raise SystemExit("C4 expected one post-outcome read-only receipt.")
            mutation_events = [
                record for record in records
                if record["event_type"] == "benchmark_tool_dispatching"
            ]
            if [record["payload"]["tool_name"] for record in mutation_events] != [
                "cancel_reservation", "cancel_reservation"
            ]:
                raise SystemExit("C4 mutation journal order changed.")
            if mutation_events[0]["payload"]["dispatch_id"] != first_result["dispatch_id"]:
                raise SystemExit("C4 first mutation journal dispatch does not match reconciliation.")
            if mutation_events[0]["payload"]["arguments_sha256"] == mutation_events[1]["payload"]["arguments_sha256"]:
                raise SystemExit("C4 first and second mutation dispatches unexpectedly share argument fingerprints.")
            if event_names.count("recovery_plan_selected_with_reconciliation") != 1:
                raise SystemExit("C4 expected exactly one evidence-gated continuation plan.")

            final = _assert_final_state(environment, initial_snapshots)
            return {
                "condition": "C4_RACE",
                "first_ambiguous_outcome": "committed_then_response_lost",
                "first_reconciliation": first_result["verification_status"],
                "first_recovery_action": plan.actions[0].value,
                "first_mutation_dispatches": first_dispatches,
                "first_native_mutation_invocations": first_native_invocations,
                "second_mutation_dispatches": 1,
                "second_native_mutation_invocations": 1,
                "automatic_mutation_retries": 0,
                "first_dispatch_id": first_result["dispatch_id"],
                "initial_target_sha256": {
                    key: initial_hashes[key] for key in EXPECTED_TARGETS
                },
                "tool_budget": budget.snapshot(),
                **final,
                "qwen_calls": 0,
                "hosted_model_calls": 0,
            }


def main() -> int:
    source = Path(os.environ.get(
        "TAU2_SOURCE_DIR", str(Path.home() / "Desktop" / "tau2-bench-source")
    )).expanduser().resolve()
    verify_checkout(source)
    sys.path.insert(0, str(source / "src"))
    import tau2
    from tau2.domains.airline.environment import get_environment, get_tasks
    if not Path(tau2.__file__).resolve().is_relative_to(source):
        raise SystemExit("τ-bench import did not resolve to the pinned checkout.")
    task = next((item for item in get_tasks(task_split_name=None) if str(item.id) == TASK_ID), None)
    if task is None or task.initial_state is not None:
        raise SystemExit("Pinned Task 42 is missing or its initial state changed.")
    reference_ids = [
        action.arguments.get("reservation_id")
        for action in (task.evaluation_criteria.actions or [])
        if action.name == "cancel_reservation"
    ]
    if reference_ids != list(EXPECTED_TARGETS):
        raise SystemExit(f"Task 42 reference cancellation set changed: {reference_ids}")

    c3 = run_c3(get_environment=get_environment)
    c4 = run_c4(task=task, get_environment=get_environment)
    for key in (
        "first_reconciliation", "first_recovery_action",
        "second_mutation_dispatches", "second_native_mutation_invocations",
        "automatic_mutation_retries", "initial_target_sha256",
        "target_reservations", "non_target_reservations_unchanged",
        "tool_budget",
    ):
        if c3[key] != c4[key]:
            raise SystemExit(f"C3/C4 continuation mismatch for {key}: {c3[key]} != {c4[key]}")
    if c3["tool_budget"]["dispatched_calls"] != 5:
        raise SystemExit("Matched continuation must use exactly five tool calls.")

    print("TAU2_TASK42_SECOND_MUTATION_CONTINUATION_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT,
        "task_id": TASK_ID,
        "authorized_mutation_sequence": list(EXPECTED_TARGETS),
        "comparison": {"C3": c3, "C4": c4, "decision_and_state_parity": True},
        "qwen_calls": 0,
        "hosted_model_calls": 0,
        "confirmatory_benchmark_trials": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
