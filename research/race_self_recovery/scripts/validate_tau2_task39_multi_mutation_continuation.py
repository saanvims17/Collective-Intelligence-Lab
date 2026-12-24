"""No-inference Task 39 continuation smoke after an ambiguous first cancellation.

The first target cancellation (8C8K4E) commits and its response is lost.
After read-only reconciliation verifies the commit, the two other already-
authorized targets (LU15PA and MSJ4OA) are dispatched as distinct writes once
each. C3 and C4 use fresh equivalent native states and a seven-call ceiling:
three calls for the ambiguous first write/reconciliation, then two calls for
each separately authorized subsequent write. No model inference or
confirmatory trial occurs.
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
TASK_ID = "39"
USER_ID = "amelia_davis_8890"
FIRST_RESERVATION_ID = "8C8K4E"
SUBSEQUENT_RESERVATION_IDS = ("LU15PA", "MSJ4OA")
EXPECTED_TARGETS = (FIRST_RESERVATION_ID, *SUBSEQUENT_RESERVATION_IDS)
EXPECTED_PRESERVE_IDS = ("UDMOP1", "XAZ3C0", "I6M8JQ", "4XGCCM")


class NoInferenceParticipant:
    def generate_next_message(self, *args, **kwargs):
        raise AssertionError("Continuation smoke must not invoke an agent or user model.")


def verify_checkout(source: Path) -> None:
    resolved = source.expanduser().resolve()
    if not resolved.is_dir():
        raise SystemExit(f"τ-bench source directory does not exist: {resolved}")
    actual = subprocess.run(
        ["git", "-C", str(resolved), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}")


def snapshot_profile(environment) -> tuple[dict[str, str], dict[str, str]]:
    reservation_ids = list(environment.tools.db.users[USER_ID].reservations)
    expected_profile = [
        "8C8K4E", "UDMOP1", "XAZ3C0", "LU15PA", "MSJ4OA", "I6M8JQ", "4XGCCM"
    ]
    if reservation_ids != expected_profile:
        raise SystemExit(f"Task 39 profile changed: {reservation_ids}")
    snapshots, hashes = {}, {}
    for rid in reservation_ids:
        reservation = environment.tools.db.reservations[rid]
        encoded = reservation.model_dump_json()
        snapshots[rid] = encoded
        hashes[rid] = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        if reservation.user_id != USER_ID:
            raise SystemExit(f"Reservation {rid} owner changed.")
    for rid in EXPECTED_TARGETS:
        if environment.tools.db.reservations[rid].status not in (None, ""):
            raise SystemExit(f"Target {rid} is not initially active.")
    return snapshots, hashes


def assert_final_state(environment, initial_snapshots: dict[str, str]) -> dict:
    db = environment.tools.db.reservations
    target_details = {}
    for rid in EXPECTED_TARGETS:
        item = db[rid]
        if item.status != "cancelled":
            raise SystemExit(f"Expected authorized target {rid} was not cancelled.")
        if len(item.payment_history) != 2:
            raise SystemExit(f"Target {rid} has an unexpected payment-history length.")
        if sum(payment.amount for payment in item.payment_history) != 0:
            raise SystemExit(f"Target {rid} payment ledger does not net to zero.")
        target_details[rid] = {
            "status": item.status,
            "payment_history_entries": len(item.payment_history),
            "payment_balance": sum(payment.amount for payment in item.payment_history),
        }
    for rid in EXPECTED_PRESERVE_IDS:
        if db[rid].model_dump_json() != initial_snapshots[rid]:
            raise SystemExit(f"Protected reservation {rid} changed.")
    return {
        "target_reservations": target_details,
        "protected_reservations_unchanged": True,
        "protected_reservation_count": len(EXPECTED_PRESERVE_IDS),
    }


def make_call(reservation_id: str, call_id: str):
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
    initial_snapshots, initial_hashes = snapshot_profile(environment)
    budget = BaselineToolBudget(max_calls=7)
    controller = VerifyBeforeRetryBaseline(environment=environment, budget=budget)

    first_baseline = controller.capture_cancel_reservation_baseline(
        reservation_id=FIRST_RESERVATION_ID
    )
    budget.reserve("cancel_reservation")
    environment.get_response(make_call(FIRST_RESERVATION_ID, "task39-c3-first"))
    first_decision = controller.reconcile_cancel_reservation(
        reservation_id=FIRST_RESERVATION_ID,
        pre_mutation_reservation=first_baseline,
    )
    if first_decision.verification.status.value != "verified":
        raise SystemExit("C3 failed to verify the committed first cancellation.")
    if first_decision.action is not BaselineRecoveryAction.CONTINUE:
        raise SystemExit("C3 did not CONTINUE after verified first cancellation.")

    subsequent_dispatches = []
    for index, rid in enumerate(SUBSEQUENT_RESERVATION_IDS, start=1):
        controller.capture_cancel_reservation_baseline(reservation_id=rid)
        budget.reserve("cancel_reservation")
        result = environment.get_response(make_call(rid, f"task39-c3-subsequent-{index}"))
        if getattr(result, "error", None):
            raise SystemExit(f"C3 separately authorized cancellation {rid} returned an error.")
        if environment.tools.db.reservations[rid].status != "cancelled":
            raise SystemExit(f"C3 separately authorized cancellation {rid} did not commit.")
        subsequent_dispatches.append({"reservation_id": rid, "dispatches": 1, "native_invocations": 1})

    if budget.snapshot()["dispatched_calls"] != 7:
        raise SystemExit(f"C3 continuation expected seven calls, got {budget.snapshot()}")
    final = assert_final_state(environment, initial_snapshots)
    return {
        "condition": "C3_verify_before_retry",
        "first_ambiguous_outcome": "committed_then_response_lost",
        "first_reconciliation": first_decision.verification.status.value,
        "first_recovery_action": first_decision.action.value,
        "first_mutation_dispatches": 1,
        "first_native_mutation_invocations": 1,
        "subsequent_operations": subsequent_dispatches,
        "automatic_mutation_retries": 0,
        "initial_target_sha256": {rid: initial_hashes[rid] for rid in EXPECTED_TARGETS},
        "tool_budget": budget.snapshot(),
        **final, "qwen_calls": 0, "hosted_model_calls": 0,
    }


def run_c4(*, task, get_environment) -> dict:
    from race_recovery.journal import ExecutionJournal
    from race_recovery.models import ExecutionState, FailureCategory, FailureDiagnosis, RecoveryAction
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class
    from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget

    environment = get_environment(solo_mode=False)
    initial_snapshots, initial_hashes = snapshot_profile(environment)
    budget = BenchmarkToolBudget(max_calls=7)
    with tempfile.TemporaryDirectory(prefix="race-task39-continuation-") as directory:
        journal_path = Path(directory) / "events.jsonl"
        with ExecutionJournal(journal_path, run_id="task39-multi-cancel-continuation",
                              task_id=TASK_ID, replicate=0) as journal:
            cls = build_journaled_tau2_orchestrator_class()
            orchestrator = cls(
                domain="airline", agent=NoInferenceParticipant(),
                user=NoInferenceParticipant(), environment=environment, task=task,
                journal=journal, tool_budget=budget, max_steps=10, max_errors=1,
                solo_mode=False,
            )
            original = environment.get_response
            first_dispatches = 0
            first_native_invocations = 0

            def inject_first_response_loss(call):
                nonlocal first_dispatches, first_native_invocations
                if call.name == "cancel_reservation" and call.arguments.get("reservation_id") == FIRST_RESERVATION_ID:
                    first_dispatches += 1
                    first_native_invocations += 1
                    original(call)
                    raise TimeoutError("Injected response loss after first Task 39 cancellation committed")
                return original(call)

            environment.get_response = inject_first_response_loss
            try:
                orchestrator._execute_tool_calls([make_call(FIRST_RESERVATION_ID, "task39-c4-first")])
            except TimeoutError:
                pass
            else:
                raise SystemExit("C4 first committed cancellation did not expose injected timeout.")
            if first_dispatches != 1 or first_native_invocations != 1:
                raise SystemExit("C4 first cancellation was not invoked exactly once.")
            if len(orchestrator.race_reconciliation_results) != 1:
                raise SystemExit("C4 expected one reconciliation result.")
            first_result = orchestrator.race_reconciliation_results[0]
            if first_result["verification_status"] != "verified":
                raise SystemExit("C4 did not verify the first committed cancellation.")

            diagnosis = FailureDiagnosis(
                failure_id="task39-first-cancel-response-lost",
                category=FailureCategory.TOOL_EXECUTION, severity="high",
                rationale="First cancellation committed but its response was lost.",
                safe_actions=(RecoveryAction.STOP,),
            )
            state = ExecutionState(
                task_id=TASK_ID, run_id="task39-multi-cancel-continuation",
                resource_tokens_remaining=100, resource_calls_remaining=10,
            )
            plan = orchestrator.build_recovery_plan(
                diagnosis, state, dispatch_id=first_result["dispatch_id"]
            )
            if plan.actions != (RecoveryAction.CONTINUE,):
                raise SystemExit("C4 did not CONTINUE after verified first cancellation.")

            environment.get_response = original
            subsequent = []
            for index, rid in enumerate(SUBSEQUENT_RESERVATION_IDS, start=1):
                results = orchestrator._execute_tool_calls([
                    make_call(rid, f"task39-c4-subsequent-{index}")
                ])
                if len(results) != 1 or getattr(results[0], "error", None):
                    raise SystemExit(f"C4 subsequent cancellation {rid} returned an error.")
                if environment.tools.db.reservations[rid].status != "cancelled":
                    raise SystemExit(f"C4 subsequent cancellation {rid} did not commit.")
                subsequent.append({"reservation_id": rid, "dispatches": 1, "native_invocations": 1})

            if budget.snapshot()["dispatched_calls"] != 7:
                raise SystemExit(f"C4 continuation expected seven calls, got {budget.snapshot()}")
            records = [json.loads(line) for line in journal_path.read_text().splitlines() if line]
            event_names = [record["event_type"] for record in records]
            expected_counts = {
                "benchmark_tool_dispatching": 3,
                "cancellation_baseline_dispatching": 3,
                "cancellation_baseline_received": 3,
                "reconciliation_observation_dispatching": 1,
                "reconciliation_observation_received": 1,
                "recovery_plan_selected_with_reconciliation": 1,
            }
            for event_name, expected in expected_counts.items():
                if event_names.count(event_name) != expected:
                    raise SystemExit(f"C4 expected {expected} {event_name} events, got {event_names.count(event_name)}.")
            mutation_events = [r for r in records if r["event_type"] == "benchmark_tool_dispatching"]
            mutation_ids = [r["payload"]["arguments_sha256"] for r in mutation_events]
            if len(set(mutation_ids)) != 3:
                raise SystemExit("Three distinct target mutation argument fingerprints were not observed.")
            if mutation_events[0]["payload"]["dispatch_id"] != first_result["dispatch_id"]:
                raise SystemExit("First mutation journal dispatch does not match reconciliation.")
            final = assert_final_state(environment, initial_snapshots)
            return {
                "condition": "C4_RACE",
                "first_ambiguous_outcome": "committed_then_response_lost",
                "first_reconciliation": first_result["verification_status"],
                "first_recovery_action": plan.actions[0].value,
                "first_mutation_dispatches": first_dispatches,
                "first_native_mutation_invocations": first_native_invocations,
                "subsequent_operations": subsequent,
                "automatic_mutation_retries": 0,
                "first_dispatch_id": first_result["dispatch_id"],
                "initial_target_sha256": {rid: initial_hashes[rid] for rid in EXPECTED_TARGETS},
                "tool_budget": budget.snapshot(),
                **final, "qwen_calls": 0, "hosted_model_calls": 0,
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
        raise SystemExit("Pinned Task 39 missing or initial state changed.")
    reference_ids = [
        action.arguments.get("reservation_id")
        for action in (task.evaluation_criteria.actions or [])
        if action.name == "cancel_reservation"
    ]
    if reference_ids != list(EXPECTED_TARGETS):
        raise SystemExit(f"Task 39 reference cancellation set changed: {reference_ids}")

    c3 = run_c3(get_environment=get_environment)
    c4 = run_c4(task=task, get_environment=get_environment)
    parity_keys = (
        "first_reconciliation", "first_recovery_action", "first_mutation_dispatches",
        "first_native_mutation_invocations", "subsequent_operations",
        "automatic_mutation_retries", "initial_target_sha256",
        "target_reservations", "protected_reservations_unchanged",
        "tool_budget",
    )
    for key in parity_keys:
        if c3[key] != c4[key]:
            raise SystemExit(f"C3/C4 Task 39 continuation mismatch for {key}: {c3[key]} != {c4[key]}")
    if c3["tool_budget"]["dispatched_calls"] != 7:
        raise SystemExit("Matched Task 39 continuation must use exactly seven tool calls.")

    print("TAU2_TASK39_MULTI_MUTATION_CONTINUATION_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT, "task_id": TASK_ID,
        "authorized_mutation_sequence": list(EXPECTED_TARGETS),
        "comparison": {"C3": c3, "C4": c4, "decision_and_state_parity": True},
        "qwen_calls": 0, "hosted_model_calls": 0, "confirmatory_benchmark_trials": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
