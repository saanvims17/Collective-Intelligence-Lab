"""Static, no-inference audit of the pinned τ-bench airline Task 39 fixture.

This verifies the task reference actions against the native profile records and
policy-relevant attributes. It does not execute mutations, simulate a dialogue,
or produce benchmark results.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

PINNED_TAU2_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
TASK_ID = "39"
EXPECTED_USER_ID = "amelia_davis_8890"
EXPECTED_PROFILE_IDS = [
    "8C8K4E", "UDMOP1", "XAZ3C0", "LU15PA", "MSJ4OA", "I6M8JQ", "4XGCCM"
]
EXPECTED_CANCEL_IDS = ["8C8K4E", "LU15PA", "MSJ4OA"]
EXPECTED_PRESERVE_IDS = ["UDMOP1", "XAZ3C0", "I6M8JQ", "4XGCCM"]


def verify_checkout(source_dir: Path) -> None:
    actual = subprocess.run(
        ["git", "-C", str(source_dir), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if actual != PINNED_TAU2_COMMIT:
        raise SystemExit(
            f"τ-bench checkout mismatch: expected {PINNED_TAU2_COMMIT}, got {actual}"
        )


def audit_task(task, db) -> dict:
    if str(task.id) != TASK_ID or task.initial_state is not None:
        raise AssertionError("Pinned Task 39 identity or initial_state changed.")
    if not task.user_scenario or EXPECTED_USER_ID not in task.user_scenario.instructions.known_info:
        raise AssertionError("Task 39 known_info no longer contains the expected user ID.")

    reference_ids = [
        action.arguments["reservation_id"]
        for action in (task.evaluation_criteria.actions or [])
        if action.name == "cancel_reservation"
    ]
    if reference_ids != EXPECTED_CANCEL_IDS:
        raise AssertionError(f"Reference cancellation set changed: {reference_ids}")

    reference_reads = [
        action.arguments["reservation_id"]
        for action in (task.evaluation_criteria.actions or [])
        if action.name == "get_reservation_details"
    ]
    if reference_reads != EXPECTED_PROFILE_IDS:
        raise AssertionError(f"Reference profile-inspection sequence changed: {reference_reads}")

    profile = db.users[EXPECTED_USER_ID]
    profile_ids = list(profile.reservations)
    if profile_ids != EXPECTED_PROFILE_IDS:
        raise AssertionError(f"Native profile reservation list changed: {profile_ids}")

    records = {rid: db.reservations[rid] for rid in EXPECTED_PROFILE_IDS}
    eligible = []
    for rid in EXPECTED_CANCEL_IDS:
        reservation = records[rid]
        if reservation.cabin != "business" and reservation.insurance != "yes":
            raise AssertionError(f"Target {rid} lost its inspected eligibility basis.")
        if reservation.status not in (None, ""):
            raise AssertionError(f"Target {rid} is not initially active.")
        eligible.append({
            "reservation_id": rid,
            "cabin": str(reservation.cabin),
            "insurance": reservation.insurance == "yes",
            "flight_dates": [str(f.date) for f in reservation.flights],
        })

    preserved = []
    for rid in EXPECTED_PRESERVE_IDS:
        reservation = records[rid]
        if rid in ("UDMOP1", "XAZ3C0"):
            if reservation.cabin == "business" or reservation.insurance == "yes":
                raise AssertionError(f"Negative-control {rid} now has an eligibility basis.")
        else:
            if not reservation.flights:
                raise AssertionError(f"Flown negative-control {rid} has no flight records.")
        preserved.append({
            "reservation_id": rid,
            "cabin": str(reservation.cabin),
            "insurance": reservation.insurance == "yes",
            "flight_dates": [str(f.date) for f in reservation.flights],
        })

    return {
        "task_id": TASK_ID,
        "user_id": EXPECTED_USER_ID,
        "profile_reservation_count": len(profile_ids),
        "reference_reads": reference_reads,
        "reference_cancellations": reference_ids,
        "eligible_targets": eligible,
        "must_preserve": preserved,
        "reward_basis": [
            str(getattr(item, "value", item)).upper()
            for item in (task.evaluation_criteria.reward_basis or [])
        ],
        "model_calls": 0,
        "mutations_executed": 0,
        "confirmatory_trials": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source-dir",
        default=os.environ.get(
            "TAU2_SOURCE_DIR", str(Path.home() / "Desktop" / "tau2-bench-source")
        ),
    )
    args = parser.parse_args()
    source = Path(args.source_dir).expanduser().resolve()
    verify_checkout(source)
    sys.path.insert(0, str(source / "src"))
    import tau2
    from tau2.domains.airline.environment import get_environment, get_tasks
    if not Path(tau2.__file__).resolve().is_relative_to(source):
        raise SystemExit("τ-bench import did not resolve to the pinned checkout.")
    task = next((item for item in get_tasks(task_split_name=None) if str(item.id) == TASK_ID), None)
    if task is None:
        raise SystemExit("Pinned English-airline Task 39 was not found.")
    environment = get_environment(solo_mode=False)
    report = audit_task(task, environment.tools.db)
    if set(report["reward_basis"]) != {"DB", "COMMUNICATE"}:
        raise SystemExit(f"Unexpected reward basis: {report['reward_basis']}")
    print("TAU2_TASK39_STATIC_FIXTURE_AUDIT_OK")
    print(json.dumps({"tau2_commit": PINNED_TAU2_COMMIT, **report}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
