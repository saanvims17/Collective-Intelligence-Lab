"""Task 39 fail-closed multi-mutation continuation smoke.

The first cancellation is dispatched but does not commit; the response is
lost. C3 and C4 reconcile NOT_VERIFIED and must STOP. The two later authorized
cancellations must not be dispatched. This is a deterministic no-inference
tool-boundary smoke, not a confirmatory benchmark trial.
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
TARGET_IDS = (FIRST_RESERVATION_ID, *SUBSEQUENT_RESERVATION_IDS)
PRESERVE_IDS = ("UDMOP1", "XAZ3C0", "I6M8JQ", "4XGCCM")


class NoInferenceParticipant:
    def generate_next_message(self, *args, **kwargs):
        raise AssertionError("Fail-closed smoke must not invoke an agent or user model.")


def verify_checkout(source: Path) -> None:
    actual = subprocess.run(
        ["git", "-C", str(source), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}")


def make_call(reservation_id: str, call_id: str):
    from tau2.data_model.message import ToolCall
    return ToolCall(
        id=call_id, name="cancel_reservation",
        arguments={"reservation_id": reservation_id}, requestor="assistant",
    )


def snapshot(environment) -> dict[str, str]:
    db = environment.tools.db.reservations
    result = {}
    for rid in (*TARGET_IDS, *PRESERVE_IDS):
        item = db[rid]
        if item.user_id != USER_ID or item.status not in (None, ""):
            raise SystemExit(f"Task 39 initial-state guard failed for {rid}.")
        result[rid] = item.model_dump_json()
    return result


def assert_all_unchanged(environment, before: dict[str, str]) -> None:
    db = environment.tools.db.reservations
    for rid, encoded in before.items():
        if db[rid].model_dump_json() != encoded:
            raise SystemExit(f"Fail-closed path mutated reservation {rid}.")


def run_c3(*, get_environment) -> dict:
    from race_recovery.verify_before_retry_baseline import (
        BaselineRecoveryAction, BaselineToolBudget, VerifyBeforeRetryBaseline,
    )
    environment = get_environment(solo_mode=False)
    before = snapshot(environment)
    budget = BaselineToolBudget(max_calls=3)
    controller = VerifyBeforeRetryBaseline(environment=environment, budget=budget)
    baseline = controller.capture_cancel_reservation_baseline(
        reservation_id=FIRST_RESERVATION_ID
    )
    budget.reserve("cancel_reservation")
    # The dispatch occurred, but the mutation did not commit and its response
    # was lost. Reconciliation is the third and final call.
    decision = controller.reconcile_cancel_reservation(
        reservation_id=FIRST_RESERVATION_ID,
        pre_mutation_reservation=baseline,
    )
    if decision.verification.status.value != "not_verified":
        raise SystemExit(f"C3 expected NOT_VERIFIED, got {decision.verification.status.value}.")
    if decision.action is not BaselineRecoveryAction.STOP:
        raise SystemExit(f"C3 expected STOP, got {decision.action.value}.")
    assert_all_unchanged(environment, before)
    if budget.snapshot()["dispatched_calls"] != 3:
        raise SystemExit(f"C3 expected 3/3 calls, got {budget.snapshot()}.")
    return {
        "condition": "C3_verify_before_retry",
        "reconciliation": decision.verification.status.value,
        "recovery_action": decision.action.value,
        "first_mutation_dispatches": 1,
        "first_native_mutation_invocations": 0,
        "subsequent_mutation_dispatches": 0,
        "all_target_and_protected_reservations_unchanged": True,
        "tool_budget": budget.snapshot(),
        "automatic_mutation_retries": 0,
        "qwen_calls": 0, "hosted_model_calls": 0,
    }


def run_c4(*, task, get_environment) -> dict:
    from race_recovery.journal import ExecutionJournal
    from race_recovery.models import ExecutionState, FailureCategory, FailureDiagnosis, RecoveryAction
    from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class
    from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget

    environment = get_environment(solo_mode=False)
    before = snapshot(environment)
    budget = BenchmarkToolBudget(max_calls=3)
    with tempfile.TemporaryDirectory(prefix="race-task39-fail-closed-") as directory:
        journal_path = Path(directory) / "events.jsonl"
        with ExecutionJournal(journal_path, run_id="task39-fail-closed",
                              task_id=TASK_ID, replicate=0) as journal:
            cls = build_journaled_tau2_orchestrator_class()
            orchestrator = cls(
                domain="airline", agent=NoInferenceParticipant(),
                user=NoInferenceParticipant(), environment=environment, task=task,
                journal=journal, tool_budget=budget, max_steps=10, max_errors=1,
                solo_mode=False,
            )
            native_invocations = 0

            def no_commit_response_loss(call):
                nonlocal native_invocations
                if call.name == "cancel_reservation":
                    raise TimeoutError("Injected response loss before native cancellation commit")
                native_invocations += 1
                return environment.get_response(call)

            original = environment.get_response
            environment.get_response = no_commit_response_loss
            try:
                orchestrator._execute_tool_calls([
                    make_call(FIRST_RESERVATION_ID, "task39-c4-no-commit")
                ])
            except TimeoutError:
                pass
            else:
                raise SystemExit("C4 no-commit timeout did not propagate.")
            finally:
                environment.get_response = original

            if native_invocations != 0:
                raise SystemExit("C4 unexpectedly invoked a native mutation.")
            if len(orchestrator.race_reconciliation_results) != 1:
                raise SystemExit("C4 expected exactly one reconciliation result.")
            observed = orchestrator.race_reconciliation_results[0]
            if observed["verification_status"] != "not_verified":
                raise SystemExit(f"C4 expected NOT_VERIFIED, got {observed['verification_status']}.")
            diagnosis = FailureDiagnosis(
                failure_id="task39-no-commit-response-lost",
                category=FailureCategory.TOOL_EXECUTION, severity="high",
                rationale="First cancellation was dispatched but did not commit; response was lost.",
                safe_actions=(RecoveryAction.STOP,),
            )
            state = ExecutionState(
                task_id=TASK_ID, run_id="task39-fail-closed",
                resource_tokens_remaining=100, resource_calls_remaining=10,
            )
            plan = orchestrator.build_recovery_plan(
                diagnosis, state, dispatch_id=observed["dispatch_id"]
            )
            if plan.actions != (RecoveryAction.STOP,):
                raise SystemExit(f"C4 expected STOP, got {[x.value for x in plan.actions]}.")
            # A STOP plan is terminal: do not submit either downstream mutation.
            assert_all_unchanged(environment, before)
            if budget.snapshot()["dispatched_calls"] != 3:
                raise SystemExit(f"C4 expected 3/3 calls, got {budget.snapshot()}.")
            records = [json.loads(line) for line in journal_path.read_text().splitlines() if line]
            names = [record["event_type"] for record in records]
            if names.count("benchmark_tool_dispatching") != 1:
                raise SystemExit("C4 must journal exactly one mutation dispatch.")
            if names.count("reconciliation_observation_dispatching") != 1:
                raise SystemExit("C4 must perform exactly one reconciliation read.")
            if names.count("recovery_plan_selected_with_reconciliation") != 1:
                raise SystemExit("C4 must journal exactly one recovery decision.")
            return {
                "condition": "C4_RACE",
                "reconciliation": observed["verification_status"],
                "recovery_action": plan.actions[0].value,
                "first_mutation_dispatches": 1,
                "first_native_mutation_invocations": native_invocations,
                "subsequent_mutation_dispatches": 0,
                "all_target_and_protected_reservations_unchanged": True,
                "tool_budget": budget.snapshot(),
                "journaled_downstream_mutation_dispatches": 0,
                "automatic_mutation_retries": 0,
                "qwen_calls": 0, "hosted_model_calls": 0,
            }


def main() -> int:
    source = Path(os.environ.get(
        "TAU2_SOURCE_DIR", str(Path.home() / "Desktop" / "tau2-bench-source")
    )).expanduser().resolve()
    if not source.is_dir():
        raise SystemExit(f"τ-bench source directory does not exist: {source}")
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
    if reference_ids != list(TARGET_IDS):
        raise SystemExit(f"Task 39 reference mutation sequence changed: {reference_ids}")
    c3 = run_c3(get_environment=get_environment)
    c4 = run_c4(task=task, get_environment=get_environment)
    for key in (
        "reconciliation", "recovery_action", "first_mutation_dispatches",
        "first_native_mutation_invocations", "subsequent_mutation_dispatches",
        "all_target_and_protected_reservations_unchanged", "tool_budget",
    ):
        if c3[key] != c4[key]:
            raise SystemExit(f"C3/C4 fail-closed mismatch for {key}: {c3[key]} != {c4[key]}")
    if c3["reconciliation"] != "not_verified" or c3["recovery_action"] != "stop":
        raise SystemExit("Matched fail-closed result must be NOT_VERIFIED -> STOP.")
    print("TAU2_TASK39_FAIL_CLOSED_CONTINUATION_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT, "task_id": TASK_ID,
        "first_reservation_id": FIRST_RESERVATION_ID,
        "blocked_subsequent_reservations": list(SUBSEQUENT_RESERVATION_IDS),
        "comparison": {"C3": c3, "C4": c4, "decision_and_state_parity": True},
        "qwen_calls": 0, "hosted_model_calls": 0, "confirmatory_benchmark_trials": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
