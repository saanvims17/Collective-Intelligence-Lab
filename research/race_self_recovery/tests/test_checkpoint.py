import pytest
from race_recovery.checkpoint import load_state_checkpoint, save_state_checkpoint
from race_recovery.models import ExecutionState


def test_checkpoint_round_trip_and_integrity(tmp_path):
    state = ExecutionState(task_id="t1", run_id="r1", current_step=2)
    path = save_state_checkpoint(state, "cp1", tmp_path)
    assert load_state_checkpoint(path) == state


def test_checkpoint_does_not_overwrite(tmp_path):
    state = ExecutionState(task_id="t1", run_id="r1")
    save_state_checkpoint(state, "cp1", tmp_path)
    with pytest.raises(FileExistsError):
        save_state_checkpoint(state, "cp1", tmp_path)


def test_tampered_checkpoint_is_rejected(tmp_path):
    state = ExecutionState(task_id="t1", run_id="r1")
    path = save_state_checkpoint(state, "cp1", tmp_path)
    payload = path.read_text().replace('"current_step": 0', '"current_step": 1')
    path.write_text(payload)
    with pytest.raises(ValueError, match="integrity"):
        load_state_checkpoint(path)
