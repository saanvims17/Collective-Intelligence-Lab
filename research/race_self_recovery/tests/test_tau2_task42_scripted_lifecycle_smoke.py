from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "validate_tau2_task42_lifecycle.py"
)


def load_script():
    spec = importlib.util.spec_from_file_location(
        "validate_tau2_task42_lifecycle", SCRIPT_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reservation(
    reservation_id: str,
    *,
    cabin: str = "business",
    passengers: list[dict] | None = None,
    flights: list[dict] | None = None,
) -> dict:
    return {
        "reservation_id": reservation_id,
        "cabin": cabin,
        "status": None,
        "passengers": passengers or [
            {"first_name": "Sophia", "last_name": "Martin"}
        ],
        "flights": flights or [],
    }


def task42_reservations() -> dict[str, dict]:
    return {
        "MFRB94": reservation(
            "MFRB94",
            flights=[{"origin": "MCO", "destination": "PHX", "date": "2024-05-27"}],
        ),
        "PUNERT": reservation(
            "PUNERT",
            flights=[{"origin": "BOS", "destination": "DEN", "date": "2024-05-22"}],
        ),
        "HSR97W": reservation(
            "HSR97W",
            flights=[
                {"origin": "ORD", "destination": "PHL", "date": "2024-05-22"},
                {"origin": "PHL", "destination": "SFO", "date": "2024-05-22"},
            ],
        ),
        "SE9KEL": reservation(
            "SE9KEL",
            passengers=[
                {"first_name": "Ivan", "last_name": "Brown"},
                {"first_name": "Emma", "last_name": "Li"},
            ],
            flights=[{"origin": "LAX", "destination": "SFO", "date": "2024-05-17"}],
        ),
        "FDZ0T5": reservation(
            "FDZ0T5",
            flights=[
                {"flight_number": "HAT079", "origin": "JFK", "destination": "ORD", "date": "2024-05-17"},
                {"origin": "ORD", "destination": "PHL", "date": "2024-05-17"},
            ],
        ),
        "HTR26G": reservation(
            "HTR26G",
            cabin="economy",
            flights=[{"origin": "MSP", "destination": "EWR", "date": "2024-05-16"}],
        ),
        "5BGGWZ": reservation(
            "5BGGWZ",
            cabin="economy",
            flights=[
                {"origin": "EWR", "destination": "DFW", "date": "2024-05-10"},
                {"flight_number": "HAT142", "origin": "DFW", "destination": "EWR", "date": "2024-05-17"},
            ],
        ),
    }


def test_task42_lifecycle_script_is_importable_without_tau2():
    module = load_script()
    assert module.TASK_ID == "42"
    assert module.EXPECTED_USER_ID == "sophia_martin_4574"


def test_discover_profile_reservations_reads_seven_ids_from_user_result():
    module = load_script()
    payload = {
        "user_id": module.EXPECTED_USER_ID,
        "reservations": [
            "MFRB94", "PUNERT", "HSR97W", "SE9KEL",
            "FDZ0T5", "HTR26G", "5BGGWZ",
        ],
    }
    assert module.discover_profile_reservations(json.dumps(payload)) == payload["reservations"]


def test_discover_profile_reservations_rejects_wrong_user_or_incomplete_profile():
    module = load_script()
    wrong_user = {
        "user_id": "someone_else",
        "reservations": ["MFRB94", "PUNERT", "HSR97W", "SE9KEL", "FDZ0T5", "HTR26G", "5BGGWZ"],
    }
    with pytest.raises(AssertionError, match="unexpected user"):
        module.discover_profile_reservations(json.dumps(wrong_user))

    incomplete = {
        "user_id": module.EXPECTED_USER_ID,
        "reservations": ["MFRB94", "PUNERT"],
    }
    with pytest.raises(AssertionError, match="seven unique"):
        module.discover_profile_reservations(json.dumps(incomplete))


def test_task42_selection_cancels_only_incompatible_sophia_reservations():
    module = load_script()
    assert module.select_task42_cancellations(task42_reservations()) == [
        "FDZ0T5", "HSR97W"
    ]


def test_task42_selection_fails_closed_if_target_is_not_business():
    module = load_script()
    reservations = task42_reservations()
    reservations["FDZ0T5"]["cabin"] = "economy"
    with pytest.raises(AssertionError, match="not Business"):
        module.select_task42_cancellations(reservations)


def test_task42_selection_rejects_unexpected_target_or_missing_itinerary_anchor():
    module = load_script()
    reservations = task42_reservations()
    reservations["5BGGWZ"]["flights"] = []
    with pytest.raises(AssertionError, match="DFW-to-EWR arrival anchor"):
        module.select_task42_cancellations(reservations)


def test_task42_flight_timing_verifies_jfk_departure_precedes_ewr_arrival():
    module = load_script()
    inbound = [{
        "flight_number": "HAT142",
        "scheduled_arrival_time_est": "21:30:00",
    }]
    departure = [{
        "flight_number": "HAT079",
        "scheduled_departure_time_est": "00:00:00",
    }]
    assert module.verify_task42_flight_timing(
        json.dumps(inbound), json.dumps(departure)
    ) == ("00:00:00", "21:30:00")


def test_task42_flight_timing_rejects_departure_after_arrival():
    module = load_script()
    inbound = [{
        "flight_number": "HAT142",
        "scheduled_arrival_time_est": "18:30:00",
    }]
    departure = [{
        "flight_number": "HAT079",
        "scheduled_departure_time_est": "20:00:00",
    }]
    with pytest.raises(AssertionError, match="Expected JFK departure before EWR arrival"):
        module.verify_task42_flight_timing(
            json.dumps(inbound), json.dumps(departure)
        )
