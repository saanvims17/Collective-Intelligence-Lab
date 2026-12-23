import json

import pytest

from race_recovery.journal import ExecutionJournal
from race_recovery.models import TaskRecord
from race_recovery.ollama import OllamaError
from race_recovery.orchestrator import TaskExecutionFailure, run_multi_agent_task


class FakeQwen:
    def chat(self, messages, schema=None, **kwargs):
        system = messages[0]["content"]
        if "aggregator" in system.lower():
            content = {"final_answer":"active","evidence_ids":["S1"],"uncertainties":[]}
        else:
            content = {"answer":"active","evidence_ids":["S1"],"uncertainties":[]}
        return {
            "message":{"content":json.dumps(content)},
            "prompt_eval_count":50,
            "eval_count":20,
        }


def test_multi_agent_execution_uses_three_agents_and_aggregator():
    task = TaskRecord(
        task_id="t1", question="What is the service status?",
        evidence=({"source_id":"S1","content":"The service is active."},),
    )
    result = run_multi_agent_task(FakeQwen(), task, agent_count=3)
    assert len(result.agent_outputs) == 3
    assert result.final_output["final_answer"] == "active"
    assert len(result.state.events) == 4
    assert result.input_tokens == 200
    assert result.output_tokens == 80


def test_ambiguous_agent_failure_stops_all_later_dispatches():
    class FailingQwen:
        def __init__(self):
            self.calls = 0

        def chat(self, messages, schema=None, **kwargs):
            self.calls += 1
            if self.calls == 2:
                raise OllamaError("ambiguous post-dispatch failure")
            return {
                "message":{"content":json.dumps({
                    "answer":"active","evidence_ids":["S1"],"uncertainties":[]
                })},
                "prompt_eval_count":50,
                "eval_count":20,
            }

    task = TaskRecord(
        task_id="t1", question="What is the service status?",
        evidence=({"source_id":"S1","content":"The service is active."},),
    )
    client = FailingQwen()
    with pytest.raises(TaskExecutionFailure, match="ambiguous") as captured:
        run_multi_agent_task(client, task, agent_count=3)
    assert client.calls == 2
    failure = captured.value
    assert failure.failed_stage == "agent"
    assert failure.failed_agent_id == "agent_2"
    assert len(failure.agent_outputs) == 1
    assert len(failure.events) == 2
    assert failure.events[-1].status.value == "unknown"
    assert failure.events[-1].metadata["outcome"] == "unknown_after_dispatch"
    assert failure.state.evidence_ids == ("S1",)


def test_ambiguous_aggregator_failure_preserves_all_agent_outputs():
    class AggregatorFailureQwen:
        def __init__(self):
            self.calls = 0

        def chat(self, messages, schema=None, **kwargs):
            self.calls += 1
            if "aggregator" in messages[0]["content"].lower():
                raise OllamaError("aggregator response lost")
            return {
                "message":{"content":json.dumps({
                    "answer":"active","evidence_ids":["S1"],"uncertainties":[]
                })},
                "prompt_eval_count":10,
                "eval_count":5,
            }

    task = TaskRecord(
        task_id="t2", question="What is the service status?",
        evidence=({"source_id":"S1","content":"The service is active."},),
    )
    client = AggregatorFailureQwen()
    with pytest.raises(TaskExecutionFailure) as captured:
        run_multi_agent_task(client, task, agent_count=3)
    failure = captured.value
    assert client.calls == 4
    assert len(failure.agent_outputs) == 3
    assert failure.failed_stage == "aggregation"
    assert failure.failed_agent_id == "aggregator"
    assert failure.events[-1].metadata["outcome"] == "unknown_after_dispatch"



def test_orchestrator_journals_agent_and_aggregator_events(tmp_path):
    journal_path = tmp_path / "successful.journal.jsonl"
    task = TaskRecord(
        task_id="t3", question="What is the service status?",
        evidence=({"source_id":"S1","content":"The service is active."},),
    )
    with ExecutionJournal(journal_path, run_id="run-3", task_id="t3", replicate=1) as journal:
        result = run_multi_agent_task(
            FakeQwen(), task, agent_count=3, journal=journal, run_id="run-3"
        )
    records = [json.loads(line) for line in journal_path.read_text().splitlines()]
    types = [record["event_type"] for record in records]
    assert types.count("agent_event_recorded") == 4
    assert "task_execution_completed" in types
    assert result.run_id == "run-3"
