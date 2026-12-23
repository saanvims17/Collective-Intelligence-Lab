import json
import pytest
from race_recovery.dataset import iter_task_records


def test_agent_dataset_loads(tmp_path):
    path = tmp_path / "tasks.jsonl"
    path.write_text(json.dumps({"task_id":"t1","question":"Q","evidence":[]}) + "\n")
    assert next(iter_task_records(path)).task_id == "t1"


def test_agent_dataset_rejects_gold_leakage(tmp_path):
    path = tmp_path / "tasks.jsonl"
    path.write_text(json.dumps({"task_id":"t1","question":"Q","gold_answer":"A"}) + "\n")
    with pytest.raises(ValueError, match="evaluator-only"):
        list(iter_task_records(path))
