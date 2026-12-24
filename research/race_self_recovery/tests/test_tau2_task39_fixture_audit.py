from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "audit_tau2_task39_fixture.py"
)


def load_script():
    spec = importlib.util.spec_from_file_location("audit_tau2_task39_fixture", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_task39_audit_script_is_importable_without_tau2():
    module = load_script()
    assert module.TASK_ID == "39"
    assert module.EXPECTED_CANCEL_IDS == ["8C8K4E", "LU15PA", "MSJ4OA"]


def test_task39_reference_population_is_exact():
    module = load_script()
    actions = [
        SimpleNamespace(name="get_reservation_details", arguments={"reservation_id": rid})
        for rid in module.EXPECTED_PROFILE_IDS
    ] + [
        SimpleNamespace(name="cancel_reservation", arguments={"reservation_id": rid})
        for rid in module.EXPECTED_CANCEL_IDS
    ]
    task = SimpleNamespace(
        id="39",
        initial_state=None,
        user_scenario=SimpleNamespace(
            instructions=SimpleNamespace(known_info=module.EXPECTED_USER_ID)
        ),
        evaluation_criteria=SimpleNamespace(actions=actions, reward_basis=["DB", "COMMUNICATE"]),
    )
    records = {}
    for rid in module.EXPECTED_PROFILE_IDS:
        business = rid in ("8C8K4E", "LU15PA")
        insured = rid == "MSJ4OA"
        records[rid] = SimpleNamespace(
            cabin="business" if business else ("basic_economy" if rid in ("UDMOP1", "XAZ3C0") else "economy"),
            insurance="yes" if insured or rid in ("I6M8JQ", "4XGCCM") else "no",
            status=None,
            flights=[SimpleNamespace(date="2024-05-20")],
        )
    db = SimpleNamespace(
        users={module.EXPECTED_USER_ID: SimpleNamespace(reservations=module.EXPECTED_PROFILE_IDS)},
        reservations=records,
    )
    report = module.audit_task(task, db)
    assert report["reference_cancellations"] == module.EXPECTED_CANCEL_IDS
    assert [x["reservation_id"] for x in report["must_preserve"]] == module.EXPECTED_PRESERVE_IDS
    assert report["mutations_executed"] == 0


def test_task39_audit_fails_if_ineligible_negative_control_gains_eligibility():
    module = load_script()
    actions = [
        SimpleNamespace(name="get_reservation_details", arguments={"reservation_id": rid})
        for rid in module.EXPECTED_PROFILE_IDS
    ] + [
        SimpleNamespace(name="cancel_reservation", arguments={"reservation_id": rid})
        for rid in module.EXPECTED_CANCEL_IDS
    ]
    task = SimpleNamespace(
        id="39", initial_state=None,
        user_scenario=SimpleNamespace(instructions=SimpleNamespace(known_info=module.EXPECTED_USER_ID)),
        evaluation_criteria=SimpleNamespace(actions=actions, reward_basis=["DB", "COMMUNICATE"]),
    )
    records = {
        rid: SimpleNamespace(
            cabin="business" if rid in ("UDMOP1", "8C8K4E", "LU15PA") else "economy",
            insurance="yes" if rid == "MSJ4OA" else "no", status=None,
            flights=[SimpleNamespace(date="2024-05-20")],
        )
        for rid in module.EXPECTED_PROFILE_IDS
    }
    db = SimpleNamespace(
        users={module.EXPECTED_USER_ID: SimpleNamespace(reservations=module.EXPECTED_PROFILE_IDS)},
        reservations=records,
    )
    with pytest.raises(AssertionError, match="(?i)negative-control UDMOP1"):
        module.audit_task(task, db)
