import importlib.util
from pathlib import Path


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "validate_tau2_task19_lifecycle.py"
)


def test_task19_scripted_lifecycle_smoke_is_importable_without_tau2_runtime():
    spec = importlib.util.spec_from_file_location(
        "validate_tau2_task19_lifecycle", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    assert module.TASK_ID == "19"
    assert module.EXPECTED_USER_ID == "olivia_gonzalez_2305"
    assert module.EXPECTED_RESERVATION_ID == "Z7GOZK"


def test_task19_reservation_id_must_be_discovered_from_user_lookup_result():
    spec = importlib.util.spec_from_file_location(
        "validate_tau2_task19_lifecycle", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    assert module.discover_reservation_id(
        '{"user_id":"olivia_gonzalez_2305","reservations":["Z7GOZK"]}'
    ) == "Z7GOZK"
