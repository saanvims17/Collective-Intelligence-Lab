from pathlib import Path
import runpy

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "run_tau2_task19_ambiguous_outcome_smoke.py"
)


def test_ambiguous_outcome_smoke_script_is_importable_without_tau2():
    namespace = runpy.run_path(str(SCRIPT))
    assert namespace["PINNED_TAU2_COMMIT"] == "9daa383b5fe51615248e320759c86a9e100ba5fa"
    assert namespace["TASK_ID"] == "19"
    assert namespace["RESERVATION_ID"] == "Z7GOZK"
    assert callable(namespace["run_world"])


def test_ambiguous_outcome_smoke_refuses_wrong_checkout(tmp_path):
    namespace = runpy.run_path(str(SCRIPT))
    with pytest.raises(SystemExit, match="τ-bench checkout mismatch"):
        namespace["verify_checkout"](tmp_path)
