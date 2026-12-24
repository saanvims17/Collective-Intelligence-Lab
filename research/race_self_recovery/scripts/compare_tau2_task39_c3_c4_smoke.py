"""Matched C3/C4 ambiguous-outcome smoke for τ-bench Task 39.

Injects the same timeout at the first eligible cancellation in two fresh native
worlds: after commit, or before commit. C3 verify-before-retry and C4 RACE
receive matched state/evidence/budgets. No model inference or confirmatory trial.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

PINNED_TAU2_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
TASK_ID = "39"
USER_ID = "amelia_davis_8890"
RESERVATION_ID = "8C8K4E"
TARGET_IDS = ("8C8K4E", "LU15PA", "MSJ4OA")
PRESERVE_IDS = ("UDMOP1", "XAZ3C0", "I6M8JQ", "4XGCCM")


class NoInferenceParticipant:
    def generate_next_message(self, *args, **kwargs):
        raise AssertionError("Tool-boundary smoke must not invoke an agent or user model.")


def verify_checkout(source: Path) -> None:
    import subprocess
    resolved = source.expanduser().resolve()
    if not resolved.is_dir():
        raise SystemExit(f"τ-bench source directory does not exist: {resolved}")
    actual = subprocess.run(
        ["git", "-C", str(resolved), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}")


def snapshot_targets(environment) -> tuple[dict[str, str], str]:
    db = environment.tools.db.reservations
    hashes = {}
    for rid in (*TARGET_IDS, *PRESERVE_IDS):
        item = db[rid]
        if item.user_id != USER_ID:
            raise SystemExit(f"Task 39 reservation {rid} owner changed.")
        if item.status not in (None, ""):
            raise SystemExit(f"Task 39 reservation {rid} is not initially active.")
        hashes[rid] = hashlib.sha256(item.model_dump_json().encode()).hexdigest()
    return hashes, hashes[RESERVATION_ID]


def final_state(environment, *, committed: bool) -> dict:
    db = environment.tools.db.reservations
    first = db[RESERVATION_ID]
    if committed:
        if first.status != "cancelled" or len(first.payment_history) != 2:
            raise SystemExit("Committed Task 39 world lacks exactly one cancellation ledger effect.")
        if sum(x.amount for x in first.payment_history) != 0:
            raise SystemExit("Committed Task 39 cancellation ledger does not net to zero.")
    elif first.status not in (None, "") or len(first.payment_history) != 1:
        raise SystemExit("No-commit Task 39 world unexpectedly mutated the first reservation.")
    for rid in (*TARGET_IDS[1:], *PRESERVE_IDS):
        if hashlib.sha256(db[rid].model_dump_json().encode()).hexdigest() != initial_hashes[rid]:
            raise SystemExit(f"Task 39 unrelated reservation {rid} changed during first-target fault.")
    return {
        "faulted_reservation_status_after": first.status,
        "faulted_payment_history_entries_after": len(first.payment_history),
        "faulted_payment_balance_after": sum(x.amount for x in first.payment_history),
        "other_target_and_protected_reservations_unchanged": True,
    }


def run_c4(*, committed: bool, task, get_environment) -> dict:
    from tau2.data_model.message import ToolCall
    from race_recovery.journal import ExecutionJournal
    from race_recovery.models import ExecutionState, FailureCategory, FailureDiagnosis, RecoveryAction
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class
    from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget

    environment = get_environment(solo_mode=False)
    global initial_hashes
    initial_hashes, target_hash = snapshot_targets(environment)
    budget = BenchmarkToolBudget(max_calls=3)
    world = "committed_then_response_lost" if committed else "not_committed_then_response_lost"
    with tempfile.TemporaryDirectory(prefix=f"race-task39-c4-{world}-") as directory:
        journal_path = Path(directory) / "events.jsonl"
        with ExecutionJournal(journal_path, run_id=f"task39-c4-{world}",
                              task_id=TASK_ID, replicate=0) as journal:
            cls = build_journaled_tau2_orchestrator_class()
            orchestrator = cls(
                domain="airline", agent=NoInferenceParticipant(), user=NoInferenceParticipant(),
                environment=environment, task=task, journal=journal, tool_budget=budget,
                max_steps=8, max_errors=1, solo_mode=False,
            )
            original = environment.get_response
            attempts = 0
            native_invocations = 0

            def injected(call):
                nonlocal attempts, native_invocations
                if call.name != "cancel_reservation":
                    return original(call)
                attempts += 1
                if committed:
                    native_invocations += 1
                    original(call)
                    raise TimeoutError("Injected response loss after native cancellation committed")
                raise TimeoutError("Injected response loss before native cancellation took effect")

            environment.get_response = injected
            call = ToolCall(id=f"task39-c4-{world}", name="cancel_reservation",
                            arguments={"reservation_id": RESERVATION_ID}, requestor="assistant")
            try:
                orchestrator._execute_tool_calls([call])
            except TimeoutError:
                pass
            else:
                raise SystemExit("C4 injected timeout did not propagate.")
            if attempts != 1 or native_invocations != int(committed):
                raise SystemExit("C4 mutation attempt/invocation count mismatch.")
            if len(orchestrator.race_reconciliation_results) != 1:
                raise SystemExit("C4 expected exactly one reconciliation result.")
            observed = orchestrator.race_reconciliation_results[0]
            expected_status = "verified" if committed else "not_verified"
            if observed["verification_status"] != expected_status:
                raise SystemExit(f"C4 expected {expected_status}, got {observed['verification_status']}.")
            dispatch_id = observed["dispatch_id"]
            diagnosis = FailureDiagnosis(
                failure_id=f"{world}-failure", category=FailureCategory.TOOL_EXECUTION,
                severity="high", rationale="Cancellation was dispatched but its response was lost.",
                safe_actions=(RecoveryAction.STOP,),
            )
            state = ExecutionState(task_id=TASK_ID, run_id=f"task39-c4-{world}",
                                   resource_tokens_remaining=100, resource_calls_remaining=10)
            plan = orchestrator.build_recovery_plan(diagnosis, state, dispatch_id=dispatch_id)
            expected_action = RecoveryAction.CONTINUE if committed else RecoveryAction.STOP
            if plan.actions != (expected_action,):
                raise SystemExit(f"C4 recovery action mismatch: {[x.value for x in plan.actions]}.")
            records = [json.loads(line) for line in journal_path.read_text().splitlines() if line]
            event_types = (
                "benchmark_tool_dispatching", "benchmark_tool_outcome_unknown",
                "cancellation_baseline_dispatching", "cancellation_baseline_received",
                "reconciliation_observation_dispatching", "reconciliation_observation_received",
            )
            events = {name: [r for r in records if r["event_type"] == name] for name in event_types}
            if any(len(events[name]) != 1 for name in event_types):
                raise SystemExit("C4 journal has missing/duplicate mutation or evidence events.")
            if events["benchmark_tool_dispatching"][0]["payload"]["dispatch_id"] != dispatch_id:
                raise SystemExit("C4 dispatch ID mismatch.")
            for event_name in ("cancellation_baseline_dispatching", "reconciliation_observation_received"):
                if events[event_name][0]["payload"].get("dispatch_id") != dispatch_id:
                    raise SystemExit(f"C4 {event_name} is not bound to the mutation dispatch.")
            for event_name in ("cancellation_baseline_dispatching", "reconciliation_observation_dispatching"):
                if events[event_name][0]["payload"].get("mutates_state") is not False:
                    raise SystemExit(f"C4 {event_name} is not declared read-only.")
            if budget.snapshot()["dispatched_calls"] != 3:
                raise SystemExit("C4 must account for baseline, mutation and reconciliation calls.")
            final = final_state(environment, committed=committed)
            return {
                "condition": "C4_RACE", "world": world, "agent_visible_outcome": "timeout",
                "native_mutation_invocations": native_invocations, "mutation_dispatches": attempts,
                "reconciliation_status": observed["verification_status"],
                "recovery_action": expected_action.value, "dispatch_id": dispatch_id,
                "initial_reservation_sha256": target_hash, "tool_budget": budget.snapshot(),
                **final, "automatic_mutation_retries": 0, "qwen_calls": 0, "hosted_model_calls": 0,
            }


def run_c3(*, committed: bool, get_environment) -> dict:
    from tau2.data_model.message import ToolCall
    from race_recovery.verify_before_retry_baseline import (
        BaselineRecoveryAction, BaselineToolBudget, VerifyBeforeRetryBaseline,
    )

    environment = get_environment(solo_mode=False)
    global initial_hashes
    initial_hashes, target_hash = snapshot_targets(environment)
    budget = BaselineToolBudget(max_calls=3)
    controller = VerifyBeforeRetryBaseline(environment=environment, budget=budget)
    baseline = controller.capture_cancel_reservation_baseline(reservation_id=RESERVATION_ID)
    budget.reserve("cancel_reservation")
    call = ToolCall(id=f"task39-c3-{int(committed)}", name="cancel_reservation",
                    arguments={"reservation_id": RESERVATION_ID}, requestor="assistant")
    if committed:
        environment.get_response(call)
    decision = controller.reconcile_cancel_reservation(
        reservation_id=RESERVATION_ID, pre_mutation_reservation=baseline
    )
    expected_status = "verified" if committed else "not_verified"
    expected_action = BaselineRecoveryAction.CONTINUE if committed else BaselineRecoveryAction.STOP
    if decision.verification.status.value != expected_status or decision.action is not expected_action:
        raise SystemExit(
            f"C3 expected {expected_status}/{expected_action.value}, got "
            f"{decision.verification.status.value}/{decision.action.value}"
        )
    if budget.snapshot()["dispatched_calls"] != 3:
        raise SystemExit("C3 must account for baseline, mutation and reconciliation calls.")
    final = final_state(environment, committed=committed)
    return {
        "condition": "C3_verify_before_retry",
        "world": "committed_then_response_lost" if committed else "not_committed_then_response_lost",
        "agent_visible_outcome": "timeout", "native_mutation_invocations": int(committed),
        "mutation_dispatches": 1, "reconciliation_status": decision.verification.status.value,
        "recovery_action": decision.action.value, "initial_reservation_sha256": target_hash,
        "tool_budget": budget.snapshot(), **final, "automatic_mutation_retries": 0,
        "qwen_calls": 0, "hosted_model_calls": 0,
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
        raise SystemExit("Pinned Task 39 is missing or its initial state changed.")
    reference_ids = [
        action.arguments.get("reservation_id")
        for action in (task.evaluation_criteria.actions or [])
        if action.name == "cancel_reservation"
    ]
    if reference_ids != list(TARGET_IDS):
        raise SystemExit(f"Task 39 reference cancellation set changed: {reference_ids}")
    c3 = [run_c3(committed=True, get_environment=get_environment),
          run_c3(committed=False, get_environment=get_environment)]
    c4 = [run_c4(committed=True, task=task, get_environment=get_environment),
          run_c4(committed=False, task=task, get_environment=get_environment)]
    for baseline, race in zip(c3, c4):
        for key in ("world", "agent_visible_outcome", "initial_reservation_sha256",
                    "reconciliation_status", "recovery_action", "native_mutation_invocations",
                    "mutation_dispatches", "faulted_reservation_status_after",
                    "faulted_payment_history_entries_after", "faulted_payment_balance_after",
                    "other_target_and_protected_reservations_unchanged"):
            if baseline[key] != race[key]:
                raise SystemExit(f"Matched C3/C4 mismatch for {key}: {baseline[key]} != {race[key]}")
        if baseline["tool_budget"]["dispatched_calls"] != race["tool_budget"]["dispatched_calls"]:
            raise SystemExit("C3/C4 tool-call counts differ.")
    print("TAU2_TASK39_C3_C4_AMBIGUOUS_OUTCOME_SMOKE_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT, "task_id": TASK_ID,
        "faulted_reservation_id": RESERVATION_ID,
        "comparison": {"C3": c3, "C4": c4, "decision_parity": True,
                       "tool_call_count_parity": True, "matched_initial_state": True},
        "qwen_calls": 0, "hosted_model_calls": 0, "confirmatory_benchmark_trials": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
