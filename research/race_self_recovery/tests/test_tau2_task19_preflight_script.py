from pathlib import Path
import runpy

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "inspect_tau2_task19_preflight.py"
)


def test_task19_preflight_script_is_importable_without_tau2_installed():
    namespace = runpy.run_path(str(SCRIPT))
    assert namespace["PINNED_TAU2_COMMIT"] == "9daa383b5fe51615248e320759c86a9e100ba5fa"
    assert namespace["TARGET_TASK_ID"] == "19"
    assert namespace["TARGET_RESERVATION_ID"] == "Z7GOZK"
    assert callable(namespace["verify_tau2_checkout"])


def test_task19_preflight_refuses_missing_tau2_checkout(tmp_path):
    namespace = runpy.run_path(str(SCRIPT))
    with pytest.raises(SystemExit, match="source directory does not exist"):
        namespace["verify_tau2_checkout"](tmp_path / "missing-tau2")
