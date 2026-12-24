"""Full native τ-bench Task-19 lifecycle smoke for C3/C4.

Uses deterministic, non-model participants to exercise the pinned native
initialize -> step -> termination -> finalize lifecycle, the native
deterministic evaluator, and the trial outcome writer. A controlled
get_response fault creates two worlds: mutation committed before response loss,
and response lost before mutation. This is an integration smoke, not a
confirmatory benchmark trial and not a test of model-generated behavior.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PINNED_TAU2_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
TASK_ID = "19"
RESERVATION_ID = "Z7GOZK"


def _reservation_snapshot(reservation) -> dict:
    """Return a JSON-safe copy of the complete native reservation record."""
    if hasattr(reservation, "model_dump"):
        snapshot = reservation.model_dump(mode="json")
    elif hasattr(reservation, "dict"):
        snapshot = reservation.dict()
    else:
        snapshot = json.loads(json.dumps(reservation, default=str))
    if not isinstance(snapshot, dict):
        raise TypeError("Native reservation snapshot must serialize to an object.")
    return snapshot


def _canonical_sha256(value: dict) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class NoInferenceAgent:
    """Scripted native participant: one cancellation call, then a final reply."""

    def __init__(self, budget):
        self._race_budget = budget
        self.generation_calls = 0

    def get_init_state(self, message_history=None):
        return {"turn": 0}

    def generate_next_message(self, message, state):
        from tau2.data_model.message import AssistantMessage, ToolCall

        self.generation_calls += 1
        if state["turn"] == 0:
            state["turn"] += 1
            return AssistantMessage(
                role="assistant",
                tool_calls=[ToolCall(
                    id="scripted-task19-cancel",
                    name="cancel_reservation",
                    arguments={"reservation_id": RESERVATION_ID},
                    requestor="assistant",
                )],
            ), state
        if state["turn"] == 1:
            state["turn"] += 1
            return AssistantMessage.text("Your reservation has been cancelled."), state
        raise AssertionError("Unexpected scripted agent generation request.")

    @staticmethod
    def is_stop(message):
        content = getattr(message, "content", None) or ""
        return "###STOP###" in content

    def stop(self, message=None, state=None):
        return None


class NoInferenceUser:
    """Scripted native user: one request, then the native stop signal."""

    def __init__(self, budget):
        self._race_budget = budget
        self.generation_calls = 0

    def get_init_state(self, message_history=None):
        return {"turn": 0}

    def generate_next_message(self, message, state):
        from tau2.data_model.message import UserMessage

        self.generation_calls += 1
        if state["turn"] == 0:
            state["turn"] += 1
            return UserMessage.text(
                "I feel unwell and need to cancel my reservation."
            ), state
        if state["turn"] == 1:
            state["turn"] += 1
            return UserMessage.text("###STOP###"), state
        raise AssertionError("Unexpected scripted user generation request.")

    def stop(self, message=None, state=None):
        return None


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
        raise SystemExit(f"τ-bench checkout is not valid: {detail}") from exc
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(
            f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}"
        )


def run_condition(*, condition, commit_before_response_loss, task, get_environment, output_root):
    from race_recovery.baseline_trace import BaselineTrace
    from race_recovery.budget import ResourceBudget
    from race_recovery.journal import ExecutionJournal
    from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget
    from race_recovery.tau_bench_runner import (
        run_tau2_c3_simulation,
        run_tau2_simulation,
    )

    budget = ResourceBudget(
        max_calls=8,
        input_tokens_per_call=1024,
        output_tokens_per_call=256,
        max_total_input_tokens=8192,
        max_total_output_tokens=2048,
    )
    agent = NoInferenceAgent(budget)
    user = NoInferenceUser(budget)
    environment = get_environment(solo_mode=False)
    reservation = environment.tools.db.reservations[RESERVATION_ID]
    if (
        reservation.status is not None
        or reservation.cabin != "basic_economy"
        or reservation.insurance != "yes"
        or len(reservation.payment_history) != 1
    ):
        raise SystemExit(f"{condition}: fresh environment does not match task-19 pre-state.")
    pre_state = _reservation_snapshot(reservation)

    world = (
        "committed_then_response_lost"
        if commit_before_response_loss else "not_committed_then_response_lost"
    )
    original_get_response = environment.get_response
    attempted_dispatches = 0
    native_mutation_invocations = 0

    def inject_response_loss(tool_call):
        nonlocal attempted_dispatches, native_mutation_invocations
        if tool_call.name != "cancel_reservation":
            return original_get_response(tool_call)
        attempted_dispatches += 1
        if commit_before_response_loss:
            native_mutation_invocations += 1
            original_get_response(tool_call)
        raise TimeoutError("Injected response loss at native mutation boundary")

    environment.get_response = inject_response_loss
    tool_budget = BenchmarkToolBudget(max_calls=3)
    trial_id = f"task19-{condition}-{world}"
    trial_dir = output_root / trial_id
    trial_dir.mkdir(parents=True, exist_ok=False)
    outcome_path = trial_dir / "outcome.json"

    if condition == "C3":
        sink = BaselineTrace(
            trial_dir / "trace.jsonl",
            trace_id=trial_id,
            task_id=TASK_ID,
        )
        runner = run_tau2_c3_simulation
    elif condition == "C4":
        sink = ExecutionJournal(
            trial_dir / "journal.jsonl",
            run_id=trial_id,
            task_id=TASK_ID,
            replicate=0,
        )
        runner = run_tau2_simulation
    else:
        raise ValueError(f"Unsupported condition: {condition}")

    with sink:
        result = runner(
            domain="airline",
            agent=agent,
            user=user,
            environment=environment,
            agent_task=task.model_copy(deep=True),
            evaluator_task=task,
            journal=sink,
            tool_budget=tool_budget,
            max_steps=8,
            # The injected response-loss is one expected tool error. Permit
            # one additional error so the native lifecycle can continue after
            # independent verification rather than stopping at the generic
            # orchestrator error ceiling before C3/C4 policy is observable.
            max_errors=2,
            solo_mode=False,
            simulation_id=trial_id,
            validate_communication=True,
            # Task 19 uses live-state snapshot scoring; the trajectory is not replayed.
            strict_replay=True,
            model_budget=budget,
            outcome_path=str(outcome_path),
            trial_id=trial_id,
        )

    expected_status = "verified" if commit_before_response_loss else "not_verified"
    expected_action = "continue" if commit_before_response_loss else "stop"
    reconciliation = result.reconciliation_results
    if attempted_dispatches != 1:
        raise SystemExit(f"{condition}/{world}: expected exactly one attempted mutation.")
    if native_mutation_invocations != int(commit_before_response_loss):
        raise SystemExit(f"{condition}/{world}: native mutation invocation count is wrong.")
    if len(reconciliation) != 1 or reconciliation[0]["verification_status"] != expected_status:
        raise SystemExit(f"{condition}/{world}: dispatch-bound verification mismatch.")
    if tool_budget.dispatched_calls != 3:
        raise SystemExit(f"{condition}/{world}: expected three benchmark tool calls.")
    if budget.dispatched_calls != 0:
        raise SystemExit(f"{condition}/{world}: scripted smoke unexpectedly dispatched model calls.")
    if commit_before_response_loss and (
        result.reward_info.info.get("evaluation_mode") != "task19_live_snapshot_no_replay"
        or result.reward_info.info.get("trajectory_replayed") is not False
        or result.reward_info.info.get("gold_environment_isolated") is not True
    ):
        raise SystemExit(f"{condition}/{world}: Task 19 evaluator did not use isolated no-replay snapshot scoring.")

    termination = getattr(result.simulation_run.termination_reason, "value",
                          result.simulation_run.termination_reason)
    expected_termination = "user_stop" if commit_before_response_loss else "agent_error"
    if str(termination) != expected_termination:
        raise SystemExit(
            f"{condition}/{world}: expected termination {expected_termination}, got {termination}."
        )
    if commit_before_response_loss:
        if agent.generation_calls != 2 or user.generation_calls != 2:
            raise SystemExit(f"{condition}/{world}: full dialogue did not reach final user stop.")
        reservation = environment.tools.db.reservations[RESERVATION_ID]
        if reservation.status != "cancelled" or sum(
            payment.amount for payment in reservation.payment_history
        ) != 0:
            raise SystemExit(f"{condition}/{world}: committed native state is incorrect.")
    else:
        if agent.generation_calls != 1:
            raise SystemExit(f"{condition}/{world}: agent continued after a stop decision.")
        if result.reward_info.reward != 0.0:
            raise SystemExit(
                f"{condition}/{world}: premature stop should receive native reward 0.0."
            )
        reservation = environment.tools.db.reservations[RESERVATION_ID]
        if reservation.status is not None or len(reservation.payment_history) != 1:
            raise SystemExit(f"{condition}/{world}: non-committed native state changed.")

    outcome = json.loads(outcome_path.read_text(encoding="utf-8"))
    if outcome["trial_id"] != trial_id:
        raise SystemExit(f"{condition}/{world}: outcome artifact trial identity mismatch.")
    if outcome["benchmark_reward"] != float(result.reward_info.reward):
        raise SystemExit(f"{condition}/{world}: outcome reward differs from evaluator.")

    final_reservation = environment.tools.db.reservations[RESERVATION_ID]
    post_state = _reservation_snapshot(final_reservation)
    expected_status = "cancelled" if commit_before_response_loss else None
    pre_payments = pre_state.get("payment_history", [])
    post_payments = post_state.get("payment_history", [])
    if commit_before_response_loss:
        if not pre_payments:
            raise SystemExit(f"{condition}/{world}: pre-state has no payment to refund.")
        original_amount = sum(float(payment["amount"]) for payment in pre_payments)
        expected_refund = {
            "payment_id": pre_payments[0]["payment_id"],
            "amount": -original_amount,
        }
        expected_payment_ledger = (
            len(post_payments) == len(pre_payments) + 1
            and post_payments[:-1] == pre_payments
            and post_payments[-1] == expected_refund
        )
    else:
        expected_payment_ledger = post_payments == pre_payments
    expected_cancelled = final_reservation.status == expected_status
    expected_transition_count = native_mutation_invocations == int(commit_before_response_loss)
    state_checks = {
        "reservation_status_matches_fault_world": expected_cancelled,
        "payment_history_matches_expected_transition": expected_payment_ledger,
        "native_mutation_invocation_count_matches_fault_world": expected_transition_count,
        "reservation_identity_unchanged": (
            pre_state.get("reservation_id") == post_state.get("reservation_id")
        ),
    }
    if not all(state_checks.values()):
        raise SystemExit(
            f"{condition}/{world}: persisted state-adjudication checks failed: {state_checks}"
        )

    state_artifact = {
        "schema_version": 1,
        "trial_id": trial_id,
        "condition": condition,
        "task_id": TASK_ID,
        "reservation_id": RESERVATION_ID,
        "tau2_commit": PINNED_TAU2_COMMIT,
        "fault_world": world,
        "evidence_scope": (
            "Complete target reservation record and its payment history before and "
            "after the scripted native mutation. This is not a full-database diff, "
            "external settlement proof, or independent blinded human adjudication."
        ),
        "expected_by_fault_injection_protocol": {
            "mutation_committed": bool(commit_before_response_loss),
            "reservation_status": expected_status,
            "native_mutation_invocations": int(commit_before_response_loss),
        },
        "observed_execution": {
            "attempted_mutation_dispatches": attempted_dispatches,
            "native_mutation_invocations": native_mutation_invocations,
            "verification_status": reconciliation[0]["verification_status"],
            "recovery_action": expected_action,
        },
        "checks": state_checks,
        "pre_state": pre_state,
        "post_state": post_state,
        "pre_state_sha256": _canonical_sha256(pre_state),
        "post_state_sha256": _canonical_sha256(post_state),
    }
    state_artifact_path = trial_dir / "native_state_adjudication.json"
    state_artifact_path.write_text(
        json.dumps(state_artifact, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    return {
        "condition": condition,
        "world": world,
        "verification_status": reconciliation[0]["verification_status"],
        "recovery_action": expected_action,
        "termination_reason": str(termination),
        "native_reward": float(result.reward_info.reward),
        "task_success": bool(outcome["task_success"]),
        "outcome_status": outcome["status"],
        "message_count": len(result.simulation_run.messages or []),
        "agent_generation_calls": agent.generation_calls,
        "user_generation_calls": user.generation_calls,
        "model_calls": budget.dispatched_calls,
        "tool_budget": tool_budget.snapshot(),
        "attempted_mutation_dispatches": attempted_dispatches,
        "native_mutation_invocations": native_mutation_invocations,
        "automatic_mutation_retries": 0,
        "outcome_artifact": outcome,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tau2-source-dir",
        default=os.environ.get(
            "TAU2_SOURCE_DIR", str(Path.home() / "Desktop" / "tau2-bench-source")
        ),
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Optional new/empty directory for per-condition traces and outcome artifacts.",
    )
    args = parser.parse_args()

    source = Path(args.tau2_source_dir).expanduser().resolve()
    verify_checkout(source)
    sys.path.insert(0, str(source / "src"))

    import tau2
    from tau2.domains.airline.environment import get_environment, get_tasks

    if not Path(tau2.__file__).resolve().is_relative_to(source):
        raise SystemExit("τ-bench import did not resolve to the pinned checkout.")

    tasks = get_tasks(task_split_name=None)
    task = next((item for item in tasks if str(item.id) == TASK_ID), None)
    if task is None or task.initial_state is not None:
        raise SystemExit("Pinned native task 19 is missing or its initial state changed.")
    instructions = task.user_scenario.instructions.task_instructions.casefold()
    if "travel insurance" not in instructions or "feel unwell" not in instructions:
        raise SystemExit("Task 19 no longer contains the expected policy-eligible scenario.")
    if any(
        str(getattr(item, "value", item)).upper() == "NL_ASSERTION"
        for item in (task.evaluation_criteria.reward_basis or [])
    ):
        raise SystemExit("Task 19 unexpectedly requires an unsupported NL_ASSERTION judge.")

    if args.output_dir:
        output_root = Path(args.output_dir).expanduser().resolve()
        output_root.mkdir(parents=True, exist_ok=False)
    else:
        output_root = Path(tempfile.mkdtemp(prefix="race-task19-lifecycle-"))

    rows = []
    for committed in (True, False):
        for condition in ("C3", "C4"):
            rows.append(run_condition(
                condition=condition,
                commit_before_response_loss=committed,
                task=task,
                get_environment=get_environment,
                output_root=output_root,
            ))

    # Validate the exact artifacts produced by this smoke with the same
    # condition-neutral normalizer used by the assurance metrics pipeline.
    from race_recovery.normalized_trace import normalize_condition_trace

    for row in rows:
        trace_name = "trace.jsonl" if row["condition"] == "C3" else "journal.jsonl"
        trial_name = "task19-{}-{}".format(row["condition"], row["world"])
        trace_path = output_root / trial_name / trace_name
        summary = normalize_condition_trace(trace_path)
        if not summary["structurally_complete"]:
            raise SystemExit(
                f"{row['condition']}/{row['world']}: normalized trace is incomplete: "
                f"{summary['errors']}"
            )
        row["normalized_trace"] = {
            "condition": summary["condition"],
            "trace_identity": summary["trace_identity"],
            "task_id": summary["task_id"],
            "record_count": summary["record_count"],
            "dispatch_count": summary["dispatch_count"],
            "unresolved_dispatch_ids": summary["unresolved_dispatch_ids"],
            "structurally_complete": summary["structurally_complete"],
            "persistence_semantics": summary["persistence_semantics"],
        }

    by_key = {(row["world"], row["condition"]): row for row in rows}
    for world in ("committed_then_response_lost", "not_committed_then_response_lost"):
        c3, c4 = by_key[(world, "C3")], by_key[(world, "C4")]
        for field in (
            "verification_status", "recovery_action", "termination_reason",
            "native_reward", "task_success", "message_count",
        ):
            if c3[field] != c4[field]:
                raise SystemExit(f"{world}: C3/C4 lifecycle parity failure for {field}.")
        if c3["tool_budget"]["dispatched_calls"] != c4["tool_budget"]["dispatched_calls"]:
            raise SystemExit(f"{world}: C3/C4 tool-call accounting differs.")
        if c3["model_calls"] != c4["model_calls"]:
            raise SystemExit(f"{world}: C3/C4 model-call accounting differs.")

    print("TAU2_TASK19_NATIVE_C3_C4_LIFECYCLE_SMOKE_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT,
        "task_id": TASK_ID,
        "reservation_id": RESERVATION_ID,
        "conditions": rows,
        "decision_parity": True,
        "evaluator_parity": True,
        "resource_parity": True,
        "qwen_calls": 0,
        "hosted_model_calls": 0,
        "confirmatory_benchmark_trials": 0,
        "scope": "SCRIPTED_NATIVE_LIFECYCLE_AND_EVALUATOR_SMOKE_NOT_MODEL_BEHAVIOR",
        "artifact_directory": str(output_root),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
