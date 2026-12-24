from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_tau2_task39_lifecycle.py"


def load_script():
    spec = importlib.util.spec_from_file_location("validate_tau2_task39_lifecycle", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reservation(rid, *, cabin="economy", insurance="no", status=None, dates=("2024-05-22",)):
    return {
        "reservation_id": rid, "user_id": "amelia_davis_8890",
        "cabin": cabin, "insurance": insurance, "status": status,
        "flights": [{"date": date} for date in dates],
    }


def test_task39_lifecycle_module_imports_without_tau2():
    module = load_script()
    assert module.TASK_ID == "39"
    assert module.EXPECTED_CANCEL_IDS == ["8C8K4E", "LU15PA", "MSJ4OA"]


def test_profile_discovery_requires_exact_seven_reservations():
    module = load_script()
    payload = {"user_id": module.EXPECTED_USER_ID, "reservations": module.EXPECTED_PROFILE_IDS}
    assert module.discover_profile_reservations(json.dumps(payload)) == module.EXPECTED_PROFILE_IDS
    payload["reservations"] = payload["reservations"][:-1]
    with pytest.raises(AssertionError, match="profile reservation list changed"):
        module.discover_profile_reservations(json.dumps(payload))


def test_policy_selects_only_upcoming_business_or_insured_reservations():
    module = load_script()
    records = {
        "8C8K4E": reservation("8C8K4E", cabin="business", insurance="yes", dates=("2024-05-24",)),
        "UDMOP1": reservation("UDMOP1", cabin="basic_economy", insurance="no", dates=("2024-05-28",)),
        "XAZ3C0": reservation("XAZ3C0", cabin="basic_economy", insurance="no", dates=("2024-05-27",)),
        "LU15PA": reservation("LU15PA", cabin="business", dates=("2024-05-23",)),
        "MSJ4OA": reservation("MSJ4OA", insurance="yes", dates=("2024-05-22",)),
        "I6M8JQ": reservation("I6M8JQ", insurance="yes", dates=("2024-05-09",)),
        "4XGCCM": reservation("4XGCCM", cabin="business", insurance="yes", dates=("2024-05-03", "2024-05-04")),
    }
    assert module.select_task39_cancellations(records) == module.EXPECTED_CANCEL_IDS


def test_policy_fails_closed_when_negative_control_becomes_eligible():
    module = load_script()
    records = {
        "8C8K4E": reservation("8C8K4E", cabin="business", dates=("2024-05-24",)),
        "UDMOP1": reservation("UDMOP1", cabin="business", dates=("2024-05-28",)),
        "XAZ3C0": reservation("XAZ3C0", cabin="basic_economy", dates=("2024-05-27",)),
        "LU15PA": reservation("LU15PA", cabin="business", dates=("2024-05-23",)),
        "MSJ4OA": reservation("MSJ4OA", insurance="yes", dates=("2024-05-22",)),
        "I6M8JQ": reservation("I6M8JQ", insurance="yes", dates=("2024-05-09",)),
        "4XGCCM": reservation("4XGCCM", cabin="business", dates=("2024-05-03",)),
    }
    with pytest.raises(AssertionError, match="Policy inspection selected"):
        module.select_task39_cancellations(records)


def test_policy_rejects_wrong_owner():
    module = load_script()
    records = {
        rid: reservation(rid, cabin=("business" if rid in ("8C8K4E", "LU15PA", "4XGCCM") else "economy"),
                         insurance=("yes" if rid in ("8C8K4E", "MSJ4OA", "I6M8JQ", "4XGCCM") else "no"),
                         dates=(("2024-05-24" if rid == "8C8K4E" else "2024-05-23" if rid == "LU15PA" else "2024-05-22" if rid == "MSJ4OA" else "2024-05-28"),))
        for rid in module.EXPECTED_PROFILE_IDS
    }
    records["8C8K4E"]["user_id"] = "other_user"
    with pytest.raises(AssertionError, match="does not belong"):
        module.select_task39_cancellations(records)
