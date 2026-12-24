"""Offline, no-mutation feasibility inspection for pinned airline task 19.

Loads two fresh native environments, checks task/database/policy alignment,
and performs exactly one read-only reservation observation. No agent, user
simulator, Qwen, hosted model, cancellation call, or benchmark trial is run.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PINNED_TAU2_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
TARGET_TASK_ID = "19"
TARGET_RESERVATION_ID = "Z7GOZK"


def verify_tau2_checkout(source_dir: Path) -> None:
    resolved = source_dir.expanduser().resolve()
    if not resolved.is_dir():
        raise SystemExit(f"τ-bench source directory does not exist: {resolved}")
    result = subprocess.run(
        ["git", "-C", str(resolved), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    )
    actual = result.stdout.strip()
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(
            f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}"
        )


def _value(item):
    return getattr(item, "value", item)


def _dump(item):
    if hasattr(item, "model_dump"):
        return item.model_dump(mode="json")
    return item


def main() -> int:
    parser_source = os.environ.get(
        "TAU2_SOURCE_DIR", str(Path.home() / "Desktop" / "tau2-bench-source")
    )
    source_dir = Path(parser_source).expanduser().resolve()
    verify_tau2_checkout(source_dir)

    source_package_dir = source_dir / "src"
    if not (source_package_dir / "tau2").is_dir():
        raise SystemExit(f"Verified checkout has no src/tau2 package: {source_package_dir}")
    sys.path.insert(0, str(source_package_dir))

    import tau2
    from tau2.domains.airline.environment import get_environment, get_tasks

    if not Path(tau2.__file__).resolve().is_relative_to(source_dir):
        raise SystemExit("τ-bench import did not resolve to the pinned source checkout.")

    from race_recovery.journal import ExecutionJournal
    from race_recovery.tau_bench_reconciliation import (
        BenchmarkToolBudget,
        PostconditionStatus,
        TauBenchReconciliationObserver,
        capture_environment_fingerprint,
    )

    tasks = get_tasks(task_split_name=None)
    task = next((item for item in tasks if str(item.id) == TARGET_TASK_ID), None)
    if task is None:
        raise SystemExit(f"Pinned airline task {TARGET_TASK_ID} was not found.")
    if task.initial_state is not None:
        raise SystemExit("Task 19 now has an initial_state; this preflight must be reviewed.")

    criteria = task.evaluation_criteria
    if criteria is None:
        raise SystemExit("Task 19 has no evaluation criteria.")
    reward_basis = {str(_value(item)).upper() for item in criteria.reward_basis}
    if not {"DB", "COMMUNICATE"} <= reward_basis or "NL_ASSERTION" in reward_basis:
        raise SystemExit(f"Unexpected task-19 reward basis: {sorted(reward_basis)}")
    actions = criteria.actions or []
    matching_actions = [
        action for action in actions
        if action.name == "cancel_reservation"
        and action.arguments.get("reservation_id") == TARGET_RESERVATION_ID
    ]
    if len(matching_actions) != 1:
        raise SystemExit(
            f"Expected one reference cancellation for {TARGET_RESERVATION_ID}; "
            f"found {len(matching_actions)}."
        )

    env_a = get_environment(solo_mode=False)
    env_b = get_environment(solo_mode=False)
    reservation_a = env_a.tools.db.reservations.get(TARGET_RESERVATION_ID)
    reservation_b = env_b.tools.db.reservations.get(TARGET_RESERVATION_ID)
    if reservation_a is None or reservation_b is None:
        raise SystemExit("Task-19 target reservation is absent from the loaded native DB.")
    snapshot_a = _dump(reservation_a)
    snapshot_b = _dump(reservation_b)
    if snapshot_a != snapshot_b:
        raise SystemExit("Fresh environment reservation snapshots are not equivalent.")

    user_id = reservation_a.user_id
    user = env_a.tools.db.users.get(user_id)
    if user is None:
        raise SystemExit("Target reservation owner is absent from the loaded native DB.")
    if user_id != "olivia_gonzalez_2305":
        raise SystemExit(f"Unexpected task-19 reservation owner: {user_id}")
    if reservation_a.cabin != "basic_economy" or reservation_a.insurance != "yes":
        raise SystemExit("Task-19 reservation no longer matches expected policy facts.")
    if reservation_a.status is not None:
        raise SystemExit("Task-19 reservation is not in its expected uncancelled state.")
    original_payments = [
        {"payment_id": item.payment_id, "amount": item.amount}
        for item in reservation_a.payment_history
    ]
    if original_payments != [{"payment_id": "gift_card_2200803", "amount": 169}]:
        raise SystemExit(f"Unexpected original payment ledger: {original_payments}")

    policy = env_a.get_policy().casefold()
    required_policy_phrases = (
        "basic economy flights cannot be modified",
        "travel insurance",
        "health or weather reasons",
    )
    if not all(phrase in policy for phrase in required_policy_phrases):
        raise SystemExit("Loaded native policy does not contain the expected task-19 rules.")

    cancel_type = str(_value(env_a.tools.tool_type("cancel_reservation"))).lower()
    cancel_mutates = bool(env_a.tools.tool_mutates_state("cancel_reservation"))
    read_type = str(_value(env_a.tools.tool_type("get_reservation_details"))).lower()
    read_mutates = bool(env_a.tools.tool_mutates_state("get_reservation_details"))
    if cancel_type != "write" or not cancel_mutates:
        raise SystemExit("Native cancellation tool is not confirmed WRITE/mutating.")
    if read_type != "read" or read_mutates:
        raise SystemExit("Native reservation observer is not confirmed READ-only.")

    fingerprint_a = capture_environment_fingerprint(env_a)
    fingerprint_b = capture_environment_fingerprint(env_b)
    if fingerprint_a != fingerprint_b:
        raise SystemExit("Fresh environment database fingerprints are not equivalent.")

    budget = BenchmarkToolBudget(max_calls=2)
    with tempfile.TemporaryDirectory(prefix="race-task19-preflight-") as temp_dir:
        journal_path = Path(temp_dir) / "preflight.jsonl"
        with ExecutionJournal(
            journal_path,
            run_id="tau2-task19-offline-preflight",
            task_id=TARGET_TASK_ID,
            replicate=0,
        ) as journal:
            observer = TauBenchReconciliationObserver(
                environment=env_a, journal=journal, tool_budget=budget
            )
            observation = observer.verify_cancel_reservation(
                reservation_id=TARGET_RESERVATION_ID
            )
        journal_records = [
            json.loads(line)
            for line in journal_path.read_text(encoding="utf-8").splitlines()
        ]

    if observation.verification.status is not PostconditionStatus.NOT_VERIFIED:
        raise SystemExit(
            "Expected the explicit native status=null pre-state to be NOT_VERIFIED; "
            f"got {observation.verification.status.value}."
        )
    if env_a.get_db_hash() != fingerprint_a.agent_db_hash:
        raise SystemExit("Read-only observation changed the agent database fingerprint.")
    if env_b.get_db_hash() != fingerprint_b.agent_db_hash:
        raise SystemExit("Untouched comparison environment changed unexpectedly.")
    if budget.snapshot()["dispatched_calls"] != 1:
        raise SystemExit("Expected exactly one read-only reconciliation call.")
    observation_dispatches = [
        item for item in journal_records
        if item["event_type"] == "reconciliation_observation_dispatching"
    ]
    observation_receipts = [
        item for item in journal_records
        if item["event_type"] == "reconciliation_observation_received"
    ]
    if len(observation_dispatches) != 1 or len(observation_receipts) != 1:
        raise SystemExit(
            "Expected exactly one journaled read-only reconciliation dispatch/receipt."
        )
    if observation_dispatches[0]["payload"].get("mutates_state") is not False:
        raise SystemExit("Reconciliation dispatch was not explicitly journaled as read-only.")

    print("TAU2_TASK19_OFFLINE_PREFLIGHT_OK")
    print(json.dumps({
        "tau2_commit": PINNED_TAU2_COMMIT,
        "task_id": TARGET_TASK_ID,
        "reservation_id": TARGET_RESERVATION_ID,
        "initial_state_override": False,
        "fresh_environment_fingerprints_match": True,
        "reservation_snapshots_match": True,
        "cabin": reservation_a.cabin,
        "insurance": reservation_a.insurance,
        "initial_status": reservation_a.status,
        "original_payment_total": sum(item["amount"] for item in original_payments),
        "reward_basis": sorted(reward_basis),
        "cancel_tool": {"type": cancel_type, "mutates_state": cancel_mutates},
        "observer_tool": {"type": read_type, "mutates_state": read_mutates},
        "initial_observation_status": observation.verification.status.value,
        "initial_observation_reason": observation.verification.reason,
        "tool_budget": budget.snapshot(),
        "qwen_calls": 0,
        "hosted_model_calls": 0,
        "mutating_tool_calls": 0,
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
