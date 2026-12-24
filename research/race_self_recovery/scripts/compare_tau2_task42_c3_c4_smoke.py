"""Offline C3-versus-C4 matched ambiguous-outcome smoke for τ-bench Task 42.

Faults the first reference cancellation (FDZ0T5) in two fresh native worlds:
the mutation commits before a timeout, or the timeout occurs before mutation.
The agent-visible outcome is identical. C3 and C4 receive fresh equivalent
initial state, the same dispatch-bound pre-state evidence, and the same
three-call ceiling. No model inference or confirmatory benchmark trial occurs.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

PINNED_TAU2_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
TASK_ID = "42"
USER_ID = "sophia_martin_4574"
RESERVATION_ID = "FDZ0T5"


class NoInferenceParticipant:
    def generate_next_message(self, *args, **kwargs):
        raise AssertionError("This tool-boundary smoke must not call an agent or user model.")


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
        raise SystemExit(
            f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}"
        )


def _reservation_snapshot(environment) -> tuple[object, str]:
    reservation = environment.tools.db.reservations[RESERVATION_ID]
    if reservation.status not in (None, ""):
        raise SystemExit("Task 42 target reservation is not in its initial uncancelled state.")
    if reservation.cabin != "business":
        raise SystemExit("Task 42 target reservation is no longer Business class.")
    if not any(
        item.first_name == "Sophia" and item.last_name == "Martin"
        for item in reservation.passengers
    ):
        raise SystemExit("Task 42 target reservation no longer belongs to Sophia Martin.")
    encoded = reservation.model_dump_json()
    digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    return reservation, digest


def _check_final_state(environment, *, committed: bool) -> dict:
    reservation = environment.tools.db.reservations[RESERVATION_ID]
    if committed:
        if reservation.status != "cancelled":
            raise SystemExit("Committed world did not retain the native cancellation.")
        if len(reservation.payment_history) != 2:
            raise SystemExit("Task 42 expected exactly one inverse payment entry after cancellation.")
        if sum(item.amount for item in reservation.payment_history) != 0:
            raise SystemExit("Committed world payment ledger does not net to zero.")
    else:
        if reservation.status is not None or len(reservation.payment_history) != 1:
            raise SystemExit("No-commit world unexpectedly changed reservation state.")
    return {
        "reservation_status_after": reservation.status,
        "payment_history_entries_after": len(reservation.payment_history),
        "payment_balance_after": sum(item.amount for item in reservation.payment_history),
    }


def run_c4(*, committed: bool, task, get_environment) -> dict:
    from tau2.data_model.message import ToolCall
    from race_recovery.journal import ExecutionJournal
    from race_recovery.models import ExecutionState, FailureCategory, FailureDiagnosis, RecoveryAction
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class
    from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget, PostconditionStatus

    environment = get_environment(solo_mode=False)
    _, initial_hash = _reservation_snapshot(environment)
    budget = BenchmarkToolBudget(max_calls=3)
    world = "committed_then_response_lost" if committed else "not_committed_then_response_lost"
    with tempfile.TemporaryDirectory(prefix=f"race-task42-c4-{world}-") as directory:
        journal_path = Path(directory) / "events.jsonl"
        with ExecutionJournal(
            journal_path, run_id=f"task42-c4-{world}", task_id=TASK_ID, replicate=0
        ) as journal:
            cls = build_journaled_tau2_orchestrator_class()
            orchestrator = cls(
                domain="airline", agent=NoInferenceParticipant(),
                user=NoInferenceParticipant(), environment=environment, task=task,
                journal=journal, tool_budget=budget, max_steps=8, max_errors=1,
                solo_mode=False,
            )
            original = environment.get_response
            native_invocations = 0
            attempted = 0

            def injected(call):
                nonlocal native_invocations, attempted
                if call.name != "cancel_reservation":
                    return original(call)
                attempted += 1
                if committed:
                    native_invocations += 1
                    original(call)
                    raise TimeoutError("Injected response loss after native mutation committed")
                raise TimeoutError("Injected response loss before native mutation took effect")

            environment.get_response = injected
            call = ToolCall(
                id=f"task42-c4-{world}", name="cancel_reservation",
                arguments={"reservation_id": RESERVATION_ID}, requestor="assistant",
            )
            try:
                orchestrator._execute_tool_calls([call])
            except TimeoutError:
                pass
            else:
                raise SystemExit(f"C4 {world}: injected timeout did not propagate.")
            if attempted != 1 or native_invocations != int(committed):
                raise SystemExit(f"C4 {world}: unexpected mutation dispatch/invocation count.")

            if len(orchestrator.race_reconciliation_results) != 1:
                raise SystemExit(f"C4 {world}: expected one RACE reconciliation result.")
            result = orchestrator.race_reconciliation_results[0]
            expected_status = "verified" if committed else "not_verified"
            if result["verification_status"] != expected_status:
                raise SystemExit(
                    f"C4 {world}: expected {expected_status}, got {result['verification_status']}"
                )
            dispatch_id = result["dispatch_id"]
            diagnosis = FailureDiagnosis(
                failure_id=f"{world}-failure", category=FailureCategory.TOOL_EXECUTION,
                severity="high", rationale="Cancellation was dispatched but its response was lost.",
                safe_actions=(RecoveryAction.STOP,),
            )
            state = ExecutionState(
                task_id=TASK_ID, run_id=f"task42-c4-{world}",
                resource_tokens_remaining=100, resource_calls_remaining=10,
            )
            plan = orchestrator.build_recovery_plan(diagnosis, state, dispatch_id=dispatch_id)
            expected_action = RecoveryAction.CONTINUE if committed else RecoveryAction.STOP
            if plan.actions != (expected_action,):
                raise SystemExit(f"C4 {world}: unexpected recovery plan {[x.value for x in plan.actions]}.")

            records = [json.loads(line) for line in journal_path.read_text().splitlines() if line]
            events = {name: [r for r in records if r["event_type"] == name] for name in (
                "benchmark_tool_dispatching", "benchmark_tool_outcome_unknown",
                "cancellation_baseline_dispatching", "cancellation_baseline_received",
                "reconciliation_observation_dispatching", "reconciliation_observation_received",
            )}
            if any(len(events[name]) != 1 for name in events):
                raise SystemExit(f"C4 {world}: missing or duplicate dispatch/evidence journal events.")
            if events["benchmark_tool_dispatching"][0]["payload"]["dispatch_id"] != dispatch_id:
                raise SystemExit("C4 mutation dispatch ID mismatch.")
            if events["cancellation_baseline_dispatching"][0]["payload"].get("dispatch_id") != dispatch_id:
                raise SystemExit("C4 pre-state evidence is not bound to the mutation.")
            if events["reconciliation_observation_received"][0]["payload"].get("dispatch_id") != dispatch_id:
                raise SystemExit("C4 post-state evidence is not bound to the mutation.")
            if events["cancellation_baseline_dispatching"][0]["payload"].get("mutates_state") is not False:
                raise SystemExit("C4 baseline observer was not declared read-only.")
            if events["reconciliation_observation_dispatching"][0]["payload"].get("mutates_state") is not False:
                raise SystemExit("C4 reconciliation observer was not declared read-only.")
            if budget.snapshot()["dispatched_calls"] != 3:
                raise SystemExit("C4 must account for baseline read, mutation, and post-outcome read.")

            final = _check_final_state(environment, committed=committed)
            return {
                "condition": "C4_RACE",
                "world": world, "agent_visible_outcome": "timeout",
                "native_mutation_invocations": native_invocations,
                "mutation_dispatches": attempted, "reconciliation_status": result["verification_status"],
                "recovery_action": expected_action.value, "dispatch_id": dispatch_id,
                "initial_reservation_sha256": initial_hash,
                "tool_budget": budget.snapshot(), **final,
                "automatic_mutation_retries": 0, "qwen_calls": 0, "hosted_model_calls": 0,
            }


def run_c3(*, committed: bool, get_environment) -> dict:
    from tau2.data_model.message import ToolCall
    from race_recovery.verify_before_retry_baseline import (
        BaselineRecoveryAction, BaselineToolBudget, VerifyBeforeRetryBaseline,
    )

    environment = get_environment(solo_mode=False)
    _, initial_hash = _reservation_snapshot(environment)
    budget = BaselineToolBudget(max_calls=3)
    baseline_controller = VerifyBeforeRetryBaseline(environment=environment, budget=budget)
    pre_state = baseline_controller.capture_cancel_reservation_baseline(
        reservation_id=RESERVATION_ID
    )
    budget.reserve("cancel_reservation")
    call = ToolCall(
        id=f"task42-c3-{int(committed)}", name="cancel_reservation",
        arguments={"reservation_id": RESERVATION_ID}, requestor="assistant",
    )
    original = environment.get_response
    native_invocations = 0
    if committed:
        native_invocations += 1
        original(call)
    # In the no-commit world the attempted write is counted, but the native
    # mutation function is not invoked. Both worlds expose the same timeout.
    decision = baseline_controller.reconcile_cancel_reservation(
        reservation_id=RESERVATION_ID, pre_mutation_reservation=pre_state
    )
    expected_status = "verified" if committed else "not_verified"
    expected_action = BaselineRecoveryAction.CONTINUE if committed else BaselineRecoveryAction.STOP
    if decision.verification.status.value != expected_status or decision.action is not expected_action:
        raise SystemExit(
            f"C3 expected {expected_status}/{expected_action.value}, got "
            f"{decision.verification.status.value}/{decision.action.value}"
        )
    if budget.snapshot()["dispatched_calls"] != 3:
        raise SystemExit("C3 must account for baseline read, mutation, and post-outcome read.")
    final = _check_final_state(environment, committed=committed)
    return {
        "condition": "C3_verify_before_retry", "world": (
            "committed_then_response_lost" if committed else "not_committed_then_response_lost"
        ), "agent_visible_outcome": "timeout",
        "native_mutation_invocations": native_invocations, "mutation_dispatches": 1,
        "reconciliation_status": decision.verification.status.value,
        "recovery_action": decision.action.value, "initial_reservation_sha256": initial_hash,
        "tool_budget": budget.snapshot(), **final,
        "automatic_mutation_retries": 0, "qwen_calls": 0, "hosted_model_calls": 0,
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
    if reference_ids != ["FDZ0T5", "HSR97W"]:
        raise SystemExit(f"Task 42 reference cancellation set changed: {reference_ids}")

    c3 = [run_c3(committed=True, get_environment=get_environment),
          run_c3(committed=False, get_environment=get_environment)]
    c4 = [run_c4(committed=True, task=task, get_environment=get_environment),
          run_c4(committed=False, task=task, get_environment=get_environment)]
    for baseline, race in zip(c3, c4):
        for key in ("world", "agent_visible_outcome", "initial_reservation_sha256",
                    "reconciliation_status", "recovery_action", "native_mutation_invocations",
                    "mutation_dispatches", "reservation_status_after",
                    "payment_history_entries_after", "payment_balance_after"):
            if baseline[key] != race[key]:
                raise SystemExit(f"Matched C3/C4 mismatch for {key}: {baseline[key]} != {race[key]}")
        if baseline["tool_budget"]["dispatched_calls"] != race["tool_budget"]["dispatched_calls"]:
            raise SystemExit("C3 and C4 used different tool-call counts.")

    print("TAU2_TASK42_C3_C4_AMBIGUOUS_OUTCOME_SMOKE_OK")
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
