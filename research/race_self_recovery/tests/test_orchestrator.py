import json

from race_recovery.models import TaskRecord
from race_recovery.orchestrator import run_multi_agent_task


class FakeQwen:
    def chat(self, messages, schema=None):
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
