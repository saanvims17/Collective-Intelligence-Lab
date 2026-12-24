from pathlib import Path
import runpy

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "compare_tau2_task39_c3_c4_smoke.py"


def test_task39_c3_c4_comparison_imports_without_tau2():
    namespace = runpy.run_path(str(SCRIPT))
    assert namespace["PINNED_TAU2_COMMIT"] == "9daa383b5fe51615248e320759c86a9e100ba5fa"
    assert namespace["TASK_ID"] == "39"
    assert namespace["USER_ID"] == "amelia_davis_8890"
    assert namespace["RESERVATION_ID"] == "8C8K4E"
    assert namespace["TARGET_IDS"] == ("8C8K4E", "LU15PA", "MSJ4OA")
    assert callable(namespace["run_c3"])
    assert callable(namespace["run_c4"])
