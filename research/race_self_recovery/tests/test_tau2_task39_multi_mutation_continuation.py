from pathlib import Path
import runpy

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_tau2_task39_multi_mutation_continuation.py"


def test_task39_multi_mutation_continuation_imports_without_tau2():
    namespace = runpy.run_path(str(SCRIPT))
    assert namespace["PINNED_TAU2_COMMIT"] == "9daa383b5fe51615248e320759c86a9e100ba5fa"
    assert namespace["TASK_ID"] == "39"
    assert namespace["FIRST_RESERVATION_ID"] == "8C8K4E"
    assert namespace["SUBSEQUENT_RESERVATION_IDS"] == ("LU15PA", "MSJ4OA")
    assert namespace["EXPECTED_PRESERVE_IDS"] == ("UDMOP1", "XAZ3C0", "I6M8JQ", "4XGCCM")
    assert callable(namespace["run_c3"])
    assert callable(namespace["run_c4"])
