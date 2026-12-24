"""Offline C3-versus-C4 matched-world comparison for native τ-bench task 19.

Runs the existing RACE (C4) smoke and a separate C3 baseline on fresh,
deterministically reconstructed native environments. Scripted fault injection
only: no Qwen, hosted model, or confirmatory benchmark trial.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys

SCRIPT_DIR = str(Path(__file__).resolve().parent)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from run_tau2_task19_ambiguous_outcome_smoke import (
    PINNED_TAU2_COMMIT,
    RESERVATION_ID,
    TASK_ID,
    run_world as run_c4_world,
    verify_checkout,
)


def run_c3_world(*, commit_before_response_loss: bool, task, get_environment):
    from tau2.data_model.message import ToolCall

    from race_recovery.verify_before_retry_baseline import (
        BaselineRecoveryAction,
        BaselineToolBudget,
        VerifyBeforeRetryBaseline,
    )

    environment = get_environment(solo_mode=False)
    reservation = environment.tools.db.reservations[RESERVATION_ID]
    if (
        reservation.status is not None
        or reservation.cabin != "basic_economy"
        or reservation.insurance != "yes"
        or len(reservation.payment_history) != 1
    ):
        raise SystemExit("C3 fresh environment does not match task-19 pre-intervention state.")

    budget = BaselineToolBudget(max_calls=3)
    mutation_call = ToolCall(
        id=f"c3-task19-cancel-{int(commit_before_response_loss)}",
        name="cancel_reservation",
        arguments={"reservation_id": RESERVATION_ID},
        requestor="assistant",
    )
    baseline = VerifyBeforeRetryBaseline(environment=environment, budget=budget)
    pre_mutation_reservation = baseline.capture_cancel_reservation_baseline(
        reservation_id=RESERVATION_ID
    )
    budget.reserve("cancel_reservation")
    original_get_response = environment.get_response
    native_mutation_invocations = 0

    if commit_before_response_loss:
        native_mutation_invocations += 1
        original_get_response(mutation_call)
    # In the paired no-commit world the same dispatch is attempted, but the
    # injected failure occurs before the native mutation function is invoked.
    agent_visible_outcome = "timeout"

    decision = baseline.reconcile_cancel_reservation(
        reservation_id=RESERVATION_ID,
        pre_mutation_reservation=pre_mutation_reservation,
    )

    expected_status = "verified" if commit_before_response_loss else "not_verified"
    expected_action = (
        BaselineRecoveryAction.CONTINUE
        if commit_before_response_loss else BaselineRecoveryAction.STOP
    )
    if decision.verification.status.value != expected_status:
        raise SystemExit(
            f"C3 status mismatch: expected {expected_status}, "
            f"got {decision.verification.status.value}"
        )
    if decision.action is not expected_action:
        raise SystemExit(
            f"C3 action mismatch: expected {expected_action.value}, "
            f"got {decision.action.value}"
        )

    after = environment.tools.db.reservations[RESERVATION_ID]
    if commit_before_response_loss:
        if after.status != "cancelled" or sum(p.amount for p in after.payment_history) != 0:
            raise SystemExit("C3 committed world failed native cancellation postcondition.")
    elif after.status is not None or len(after.payment_history) != 1:
        raise SystemExit("C3 no-commit world unexpectedly changed native state.")

    if budget.dispatched_calls != 3:
        raise SystemExit("C3 must account for baseline read, mutation dispatch, and post-outcome read.")

    return {
        "condition": "C3_verify_before_retry",
        "world": (
            "committed_then_response_lost"
            if commit_before_response_loss
            else "not_committed_then_response_lost"
        ),
        "agent_visible_outcome": agent_visible_outcome,
        "native_mutation_invocations": native_mutation_invocations,
        "reconciliation_status": decision.verification.status.value,
        "recovery_action": decision.action.value,
        "observer_calls": int(decision.observation_received),
        "tool_budget": budget.snapshot(),
        "reservation_status_after": after.status,
        "payment_history_entries_after": len(after.payment_history),
        "automatic_mutation_retries": 0,
        "qwen_calls": 0,
        "hosted_model_calls": 0,
    }


def main() -> int:
    source = Path(os.environ.get(
        "TAU2_SOURCE_DIR", str(Path.home() / "Desktop" / "tau2-bench-source")
    )).expanduser().resolve()
    verify_checkout(source)
    sys.path.insert(0, str(source / "src"))
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)

    import tau2
    from tau2.domains.airline.environment import get_environment, get_tasks

    if not Path(tau2.__file__).resolve().is_relative_to(source):
        raise SystemExit("τ-bench import did not resolve to the pinned checkout.")

    tasks = get_tasks(task_split_name=None)
    task = next((item for item in tasks if str(item.id) == TASK_ID), None)
    if task is None or task.initial_state is not None:
        raise SystemExit("Pinned native task 19 is missing or initial state changed.")

    c4_worlds = [
        run_c4_world(commit_before_response_loss=True, task=task, get_environment=get_environment),
        run_c4_world(commit_before_response_loss=False, task=task, get_environment=get_environment),
    ]
    c3_worlds = [
        run_c3_world(commit_before_response_loss=True, task=task, get_environment=get_environment),
        run_c3_world(commit_before_response_loss=False, task=task, get_environment=get_environment),
    ]

    for c3, c4 in zip(c3_worlds, c4_worlds):
        for field in ("world", "reconciliation_status", "recovery_action"):
            if c3[field] != c4[field]:
                raise SystemExit(
                    f"Matched condition mismatch for {field}: C3={c3[field]}, C4={c4[field]}"
                )
        if c3["tool_budget"]["dispatched_calls"] != c4["tool_budget"]["dispatched_calls"]:
            raise SystemExit("C3 and C4 used different tool-call counts.")

    print("TAU2_TASK19_C3_C4_COMPARISON_SMOKE_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT,
        "task_id": TASK_ID,
        "reservation_id": RESERVATION_ID,
        "comparison": {
            "C3": c3_worlds,
            "C4": c4_worlds,
            "decision_parity": True,
            "tool_call_count_parity": True,
        },
        "qwen_calls": 0,
        "hosted_model_calls": 0,
        "confirmatory_benchmark_trials": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
