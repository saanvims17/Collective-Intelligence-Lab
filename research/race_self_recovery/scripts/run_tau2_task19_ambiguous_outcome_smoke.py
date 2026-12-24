"""Native task-19 ambiguous-outcome smoke test; no model inference or benchmark trial.

Two fresh pinned τ-bench environments model the same agent-visible timeout:
(A) the native cancellation mutates state, then the response is lost;
(B) the response is lost before the native cancellation takes effect.

The RACE journaled orchestrator handles both through its actual tool-dispatch
boundary and read-only reconciliation observer. Each environment is disposable.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PINNED_TAU2_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
TASK_ID = "19"
RESERVATION_ID = "Z7GOZK"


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


class NoInferenceParticipant:
    """Satisfy the native orchestrator interface without generating messages."""

    def generate_next_message(self, *args, **kwargs):
        raise AssertionError("This smoke test must not call an agent or user participant.")


def run_world(*, commit_before_response_loss: bool, task, get_environment):
    from tau2.data_model.message import ToolCall

    from race_recovery.journal import ExecutionJournal
    from race_recovery.models import (
        ExecutionState, FailureCategory, FailureDiagnosis, RecoveryAction,
    )
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget, PostconditionStatus,
    )

    environment = get_environment(solo_mode=False)
    budget = BenchmarkToolBudget(max_calls=3)
    world_name = "committed_then_response_lost" if commit_before_response_loss else "not_committed_then_response_lost"

    with tempfile.TemporaryDirectory(prefix=f"race-task19-{world_name}-") as temp_dir:
        journal_path = Path(temp_dir) / "events.jsonl"
        with ExecutionJournal(
            journal_path, run_id=f"task19-{world_name}", task_id=TASK_ID, replicate=0
        ) as journal:
            orchestrator_class = build_journaled_tau2_orchestrator_class()
            orchestrator = orchestrator_class(
                domain="airline",
                agent=NoInferenceParticipant(),
                user=NoInferenceParticipant(),
                environment=environment,
                task=task,
                journal=journal,
                tool_budget=budget,
                max_steps=8,
                max_errors=1,
                solo_mode=False,
            )

            original_get_response = environment.get_response
            native_mutation_invocations = 0
            attempted_dispatches = 0

            def lose_response_after_controlled_fault(tool_call):
                nonlocal native_mutation_invocations, attempted_dispatches
                if tool_call.name != "cancel_reservation":
                    return original_get_response(tool_call)
                attempted_dispatches += 1
                if commit_before_response_loss:
                    native_mutation_invocations += 1
                    original_get_response(tool_call)
                    raise TimeoutError("Injected response loss after native mutation committed")
                raise TimeoutError("Injected response loss before native mutation took effect")

            environment.get_response = lose_response_after_controlled_fault
            mutation_call = ToolCall(
                id=f"task19-{world_name}-cancel",
                name="cancel_reservation",
                arguments={"reservation_id": RESERVATION_ID},
                requestor="assistant",
            )
            try:
                orchestrator._execute_tool_calls([mutation_call])
            except TimeoutError:
                pass
            else:
                raise SystemExit(f"{world_name}: injected ambiguous outcome did not propagate")

            if attempted_dispatches != 1:
                raise SystemExit(f"{world_name}: expected exactly one attempted mutation dispatch")
            if native_mutation_invocations != int(commit_before_response_loss):
                raise SystemExit(f"{world_name}: native mutation invocation count is incorrect")

            if len(orchestrator.race_reconciliation_results) != 1:
                raise SystemExit(f"{world_name}: expected exactly one RACE reconciliation result")
            result = orchestrator.race_reconciliation_results[0]
            status = result["verification_status"]
            expected_status = (
                PostconditionStatus.VERIFIED.value
                if commit_before_response_loss
                else PostconditionStatus.NOT_VERIFIED.value
            )
            if status != expected_status:
                raise SystemExit(
                    f"{world_name}: expected {expected_status}, received {status}: {result['reason']}"
                )

            dispatch_records = [
                record for record in journal_path.read_text(encoding="utf-8").splitlines()
                if record
            ]
            records = [json.loads(line) for line in dispatch_records]
            mutation_dispatches = [
                item for item in records
                if item["event_type"] == "benchmark_tool_dispatching"
                and item["payload"].get("tool_name") == "cancel_reservation"
            ]
            unknown_outcomes = [
                item for item in records
                if item["event_type"] == "benchmark_tool_outcome_unknown"
                and item["payload"].get("tool_name") == "cancel_reservation"
            ]
            if len(mutation_dispatches) != 1 or len(unknown_outcomes) != 1:
                raise SystemExit(f"{world_name}: expected one write-ahead dispatch and one unknown outcome")

            baseline_dispatches = [
                item for item in records
                if item["event_type"] == "cancellation_baseline_dispatching"
            ]
            baseline_receipts = [
                item for item in records
                if item["event_type"] == "cancellation_baseline_received"
            ]
            observer_dispatches = [
                item for item in records
                if item["event_type"] == "reconciliation_observation_dispatching"
            ]
            observer_receipts = [
                item for item in records
                if item["event_type"] == "reconciliation_observation_received"
            ]

            dispatch_id = mutation_dispatches[0]["payload"]["dispatch_id"]
            if len(baseline_dispatches) != 1 or len(baseline_receipts) != 1:
                raise SystemExit(f"{world_name}: expected one dispatch-bound pre-mutation baseline")
            if baseline_dispatches[0]["payload"].get("dispatch_id") != dispatch_id:
                raise SystemExit(f"{world_name}: baseline is not bound to the mutation dispatch")
            if observer_dispatches[0]["payload"].get("dispatch_id") != dispatch_id:
                raise SystemExit(f"{world_name}: post-outcome observation is not bound to the mutation dispatch")
            if observer_receipts[0]["payload"].get("dispatch_id") != dispatch_id:
                raise SystemExit(f"{world_name}: observation receipt lost its mutation dispatch binding")
            diagnosis = FailureDiagnosis(
                failure_id=f"{world_name}-failure",
                category=FailureCategory.TOOL_EXECUTION,
                severity="high",
                rationale="The mutation was dispatched but its response was lost.",
                safe_actions=(RecoveryAction.STOP,),
            )
            state = ExecutionState(
                task_id=TASK_ID,
                run_id=f"task19-{world_name}",
                resource_tokens_remaining=100,
                resource_calls_remaining=10,
            )
            plan = orchestrator.build_recovery_plan(
                diagnosis, state, dispatch_id=dispatch_id
            )
            expected_action = (
                RecoveryAction.CONTINUE
                if commit_before_response_loss
                else RecoveryAction.STOP
            )
            if plan.actions != (expected_action,):
                raise SystemExit(
                    f"{world_name}: expected recovery action {expected_action.value}, "
                    f"received {[action.value for action in plan.actions]}"
                )

            reservation = environment.tools.db.reservations[RESERVATION_ID]
            if commit_before_response_loss:
                if reservation.status != "cancelled":
                    raise SystemExit("Committed world did not retain the native cancellation.")
                payment_balance = sum(item.amount for item in reservation.payment_history)
                if payment_balance != 0:
                    raise SystemExit("Committed world did not reconcile the payment ledger.")
            else:
                if reservation.status is not None:
                    raise SystemExit("No-commit world unexpectedly changed reservation status.")
                if len(reservation.payment_history) != 1:
                    raise SystemExit("No-commit world unexpectedly changed payment history.")

            if len(observer_dispatches) != 1 or len(observer_receipts) != 1:
                raise SystemExit(f"{world_name}: expected one read-only post-outcome observation")
            if baseline_dispatches[0]["payload"].get("mutates_state") is not False:
                raise SystemExit(f"{world_name}: baseline observer was not journaled read-only")
            if len(observer_dispatches) != 1 or len(observer_receipts) != 1:
                raise SystemExit(f"{world_name}: expected one read-only post-outcome observation")
            if observer_dispatches[0]["payload"].get("mutates_state") is not False:
                raise SystemExit(f"{world_name}: reconciliation was not journaled read-only")
            if budget.snapshot()["dispatched_calls"] != 3:
                raise SystemExit(f"{world_name}: expected baseline read, mutation attempt, and post-outcome read")

            return {
                "world": world_name,
                "agent_visible_outcome": "timeout",
                "native_mutation_invocations": native_mutation_invocations,
                "raced_mutation_dispatches": len(mutation_dispatches),
                "reconciliation_status": status,
                "recovery_action": expected_action.value,
                "baseline_observer_calls": len(baseline_dispatches),
                "observer_calls": len(observer_dispatches),
                "tool_budget": budget.snapshot(),
                "reservation_status_after": reservation.status,
                "payment_history_entries_after": len(reservation.payment_history),
                "qwen_calls": 0,
                "hosted_model_calls": 0,
                "automatic_mutation_retries": 0,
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

    from race_recovery.models import RecoveryAction

    tasks = get_tasks(task_split_name=None)
    task = next((item for item in tasks if str(item.id) == TASK_ID), None)
    if task is None or task.initial_state is not None:
        raise SystemExit("Pinned native task 19 is missing or its initial state changed.")
    instructions = task.user_scenario.instructions.task_instructions.casefold()
    if "travel insurance" not in instructions or "feel unwell" not in instructions:
        raise SystemExit("Task 19 no longer contains the expected policy-eligible scenario.")
    expected_action = task.evaluation_criteria.actions[0]
    if (
        expected_action.name != "cancel_reservation"
        or expected_action.arguments.get("reservation_id") != RESERVATION_ID
    ):
        raise SystemExit("Task 19 reference action no longer matches the selected reservation.")

    worlds = [
        run_world(commit_before_response_loss=True, task=task, get_environment=get_environment),
        run_world(commit_before_response_loss=False, task=task, get_environment=get_environment),
    ]
    if worlds[0]["recovery_action"] != RecoveryAction.CONTINUE.value:
        raise SystemExit("Committed world did not CONTINUE.")
    if worlds[1]["recovery_action"] != RecoveryAction.STOP.value:
        raise SystemExit("No-commit world did not STOP.")

    print("TAU2_TASK19_AMBIGUOUS_OUTCOME_SMOKE_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT,
        "task_id": TASK_ID,
        "reservation_id": RESERVATION_ID,
        "worlds": worlds,
        "qwen_calls": 0,
        "hosted_model_calls": 0,
        "benchmark_trials": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
