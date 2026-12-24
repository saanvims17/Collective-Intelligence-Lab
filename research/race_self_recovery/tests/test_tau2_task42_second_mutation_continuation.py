from pathlib import Path
import runpy


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "validate_tau2_task42_second_mutation_continuation.py"
)


def test_task42_second_mutation_continuation_script_imports_without_tau2():
    namespace = runpy.run_path(str(SCRIPT))
    assert namespace["PINNED_TAU2_COMMIT"] == "9daa383b5fe51615248e320759c86a9e100ba5fa"
    assert namespace["TASK_ID"] == "42"
    assert namespace["FIRST_RESERVATION_ID"] == "FDZ0T5"
    assert namespace["SECOND_RESERVATION_ID"] == "HSR97W"
    assert callable(namespace["run_c3"])
    assert callable(namespace["run_c4"])
