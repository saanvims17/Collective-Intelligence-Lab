"""Pinned native τ-bench task-19 C3/C4 matched-world adapter smoke.

Exercises the actual C3 and C4 native orchestrator tool boundaries on fresh
pinned environments. Fault injection is response loss at the native
get_response boundary: one world commits then loses the response; the other
loses the response before invoking the native mutation. No participant/model
generation, complete task dialogue, or confirmatory trial is performed.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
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
        raise SystemExit(f"τ-bench checkout is not valid: {detail}") from exc
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(
            f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}"
        )


class NoInferenceParticipant:
    """Satisfy τ-bench constructor validation without generating messages."""

    def __init__(self):
        self._race_budget = None

    async def generate_next_message(self, *args, **kwargs):
        raise AssertionError(
            "The native boundary smoke must not invoke participant generation."
        )


def run_condition(*, condition: str, commit_before_response_loss: bool, task, get_environment):
    from tau2.data_model.message import ToolCall

    from race_recovery.baseline_trace import BaselineTrace
    from race_recovery.journal import ExecutionJournal
    from race_recovery.tau_bench_reconciliation import BenchmarkToolBudget

    if condition == "C3":
        from race_recovery.tau_bench_c3 import build_independent_tau2_orchestrator_class
        orchestrator_factory = build_independent_tau2_orchestrator_class()
    elif condition == "C4":
        from race_recovery.tau_bench_adapter import build_journaled_tau2_orchestrator_class
        orchestrator_factory = build_journaled_tau2_orchestrator_class()
    else:
        raise ValueError(f"Unsupported condition: {condition}")

    environment = get_environment(solo_mode=False)
    reservation = environment.tools.db.reservations[RESERVATION_ID]
    if (
        reservation.status is not None
        or reservation.cabin != "basic_economy"
        or reservation.insurance != "yes"
        or len(reservation.payment_history) != 1
    ):
        raise SystemExit(f"{condition}: fresh environment does not match task-19 pre-state.")

    budget = BenchmarkToolBudget(max_calls=3)
    world = (
        "committed_then_response_lost"
        if commit_before_response_loss else "not_committed_then_response_lost"
    )
    call = ToolCall(
        id=f"{condition}-{world}-cancel",
        name="cancel_reservation",
        arguments={"reservation_id": RESERVATION_ID},
        requestor="assistant",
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

    with tempfile.TemporaryDirectory(prefix=f"race-{condition}-{world}-") as directory:
        root = Path(directory)
        if condition == "C3":
            sink = BaselineTrace(
                root / "baseline.jsonl",
                trace_id=f"task19-{condition}-{world}",
                task_id=TASK_ID,
            )
        else:
            sink = ExecutionJournal(
                root / "journal.jsonl",
                run_id=f"task19-{condition}-{world}",
                task_id=TASK_ID,
                replicate=0,
            )

        with sink:
            orchestrator = orchestrator_factory(
                domain="airline",
                agent=NoInferenceParticipant(),
                user=NoInferenceParticipant(),
                environment=environment,
                task=task,
                simulation_id=f"task19-{condition}-{world}",
                journal=sink,
                tool_budget=budget,
                max_steps=8,
                max_errors=1,
                solo_mode=False,
            )
            results = orchestrator._execute_tool_calls([call])

        if attempted_dispatches != 1 or native_mutation_invocations != int(commit_before_response_loss):
            raise SystemExit(f"{condition}/{world}: native mutation dispatch counts are incorrect.")
        if len(results) != 1 or not getattr(results[0], "error", False):
            raise SystemExit(f"{condition}/{world}: expected one native error ToolMessage.")
        if len(orchestrator.race_reconciliation_results) != 1:
            raise SystemExit(f"{condition}/{world}: expected one dispatch-bound verification.")
        verification = orchestrator.race_reconciliation_results[0]
        expected_status = "verified" if commit_before_response_loss else "not_verified"
        expected_action = "continue" if commit_before_response_loss else "stop"
        if verification["verification_status"] != expected_status:
            raise SystemExit(
                f"{condition}/{world}: expected {expected_status}, "
                f"got {verification['verification_status']}"
            )
        if orchestrator.done != (expected_action == "stop"):
            raise SystemExit(f"{condition}/{world}: native stop/continue state is incorrect.")

        records = [
            json.loads(line)
            for line in (root / ("baseline.jsonl" if condition == "C3" else "journal.jsonl"))
            .read_text(encoding="utf-8").splitlines()
        ]
        event_type = (
            "c3_independent_verification_decision"
            if condition == "C3" else "c4_runtime_assurance_decision"
        )
        decisions = [row["payload"] for row in records if row["event_type"] == event_type]
        if len(decisions) != 1 or decisions[0]["actions"] != [expected_action]:
            raise SystemExit(f"{condition}/{world}: expected exactly one {expected_action} decision.")

        event_names = [row["event_type"] for row in records]
        baseline_dispatch_count = event_names.count("cancellation_baseline_dispatching")
        post_observation_count = event_names.count("reconciliation_observation_dispatching")
        if baseline_dispatch_count != 1 or post_observation_count != 1:
            raise SystemExit(f"{condition}/{world}: expected one baseline and one post-outcome read.")
        if budget.dispatched_calls != 3:
            raise SystemExit(f"{condition}/{world}: expected exactly three benchmark tool calls.")

        reservation = environment.tools.db.reservations[RESERVATION_ID]
        if commit_before_response_loss:
            if reservation.status != "cancelled" or sum(x.amount for x in reservation.payment_history) != 0:
                raise SystemExit(f"{condition}/{world}: native committed state is incorrect.")
        elif reservation.status is not None or len(reservation.payment_history) != 1:
            raise SystemExit(f"{condition}/{world}: native non-commit state changed unexpectedly.")

        return {
            "condition": condition,
            "world": world,
            "agent_visible_outcome": "timeout",
            "attempted_mutation_dispatches": attempted_dispatches,
            "native_mutation_invocations": native_mutation_invocations,
            "verification_status": verification["verification_status"],
            "recovery_action": expected_action,
            "baseline_reads": baseline_dispatch_count,
            "post_outcome_reads": post_observation_count,
            "tool_budget": budget.snapshot(),
            "native_termination_requested": bool(orchestrator.done),
            "automatic_mutation_retries": 0,
            "model_calls": 0,
        }


def main() -> int:
    source = Path(os.environ.get(
        "TAU2_SOURCE_DIR", str(Path.home() / "Desktop" / "tau2-bench-source")
    )).expanduser().resolve()
    verify_checkout(source)

    import sys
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
    expected = task.evaluation_criteria.actions[0]
    if expected.name != "cancel_reservation" or expected.arguments.get("reservation_id") != RESERVATION_ID:
        raise SystemExit("Task 19 reference mutation no longer matches the audited reservation.")

    rows = []
    for committed in (True, False):
        for condition in ("C3", "C4"):
            rows.append(run_condition(
                condition=condition,
                commit_before_response_loss=committed,
                task=task,
                get_environment=get_environment,
            ))

    by_key = {(row["world"], row["condition"]): row for row in rows}
    for world in ("committed_then_response_lost", "not_committed_then_response_lost"):
        c3, c4 = by_key[(world, "C3")], by_key[(world, "C4")]
        for field in (
            "verification_status", "recovery_action", "baseline_reads",
            "post_outcome_reads",
        ):
            if c3[field] != c4[field]:
                raise SystemExit(f"{world}: C3/C4 parity failure for {field}.")
        if c3["tool_budget"]["dispatched_calls"] != c4["tool_budget"]["dispatched_calls"]:
            raise SystemExit(f"{world}: C3/C4 tool-call accounting differs.")

    print("TAU2_TASK19_NATIVE_C3_C4_PARITY_SMOKE_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT,
        "task_id": TASK_ID,
        "reservation_id": RESERVATION_ID,
        "conditions": rows,
        "decision_parity": True,
        "resource_parity": True,
        "qwen_calls": 0,
        "hosted_model_calls": 0,
        "confirmatory_benchmark_trials": 0,
        "scope": "NATIVE_MUTATION_BOUNDARY_ONLY_NOT_FULL_TASK_SIMULATION",
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
