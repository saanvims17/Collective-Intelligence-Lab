from pathlib import Path
import runpy

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "compare_tau2_task19_c3_c4_smoke.py"
)


def test_c3_c4_comparison_script_imports_without_tau2():
    namespace = runpy.run_path(str(SCRIPT))
    assert namespace["PINNED_TAU2_COMMIT"] == "9daa383b5fe51615248e320759c86a9e100ba5fa"
    assert namespace["TASK_ID"] == "19"
    assert callable(namespace["run_c3_world"])
    assert callable(namespace["run_c4_world"])


NATIVE_SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "compare_tau2_task19_native_c3_c4_smoke.py"
)


def test_native_c3_c4_comparison_script_imports_without_tau2():
    namespace = runpy.run_path(str(NATIVE_SCRIPT))
    assert namespace["PINNED_TAU2_COMMIT"] == "9daa383b5fe51615248e320759c86a9e100ba5fa"
    assert namespace["TASK_ID"] == "19"
    assert callable(namespace["run_condition"])
    participant = namespace["NoInferenceParticipant"]()
    assert callable(participant.generate_next_message)
    assert participant._race_budget is None
    with pytest.raises(AssertionError, match="must not invoke participant generation"):
        import asyncio
        asyncio.run(participant.generate_next_message())


LIFECYCLE_SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "compare_tau2_task19_native_c3_c4_lifecycle_smoke.py"
)


def test_native_c3_c4_lifecycle_script_imports_without_tau2():
    namespace = runpy.run_path(str(LIFECYCLE_SCRIPT))
    assert namespace["PINNED_TAU2_COMMIT"] == "9daa383b5fe51615248e320759c86a9e100ba5fa"
    assert namespace["TASK_ID"] == "19"
    assert callable(namespace["run_condition"])
    assert callable(namespace["NoInferenceAgent"])
    assert callable(namespace["NoInferenceUser"])
