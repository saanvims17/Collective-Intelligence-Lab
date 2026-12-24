from pathlib import Path
import runpy

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "validate_tau2_lifecycle.py"
)


def test_native_lifecycle_smoke_script_is_importable_without_tau2_installed():
    namespace = runpy.run_path(str(SCRIPT))
    assert namespace["PINNED_TAU2_COMMIT"] == "9daa383b5fe51615248e320759c86a9e100ba5fa"
    assert callable(namespace["verify_tau2_checkout"])


def test_native_lifecycle_smoke_refuses_missing_tau2_checkout(tmp_path):
    namespace = runpy.run_path(str(SCRIPT))
    with pytest.raises(SystemExit, match="source directory does not exist"):
        namespace["verify_tau2_checkout"](tmp_path / "missing-tau2")
