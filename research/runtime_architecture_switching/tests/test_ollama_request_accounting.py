"""Offline regression tests for native local-Ollama accounting."""

import json

import pytest

from agent.ollama_budget import chat_with_condition_budget
from agent.ollama_config import OllamaConfig
from agent.ollama_executor import OllamaC1StepExecutor
from agent.request_metrics import RequestAttempt, ollama_request_metrics
from budget.guard import BudgetOverrunError
from checkpoint.schema import CheckpointStatus, ExecutionState, TaskData


class FakeOllamaClient:
    def __init__(self, response):
        self.response = response
        self.calls = 0

    def chat(self, **kwargs):
        self.calls += 1
        return self.response


def _request(client, attempts=None):
    return chat_with_condition_budget(
        client,
        messages=[{"role": "user", "content": "short request"}],
        output_schema={"type": "object"},
        condition_budget=None,
        max_input_tokens=3072,
        max_output_tokens=512,
        max_request_bytes=16384,
        request_attempts=attempts,
    )


@pytest.mark.parametrize(
    "response, message",
    [
        ({"prompt_eval_count": 3073, "eval_count": 10}, "input 3073/3072"),
        ({"prompt_eval_count": 10, "eval_count": 513}, "output 513/512"),
    ],
)
def test_unbudgeted_checkpoint_a_and_b_calls_enforce_actual_per_call_caps(response, message):
    client = FakeOllamaClient(response)
    attempts = []
    with pytest.raises(BudgetOverrunError, match=message):
        _request(client, attempts)
    assert client.calls == 1
    assert [item.phase for item in attempts] == ["preflight", "generation"]
    assert attempts[-1].status == "succeeded"
    assert attempts[0].request_bytes > 0
    assert attempts[-1].counted_input_tokens == response.get("prompt_eval_count")
    assert attempts[-1].counted_output_tokens == response.get("eval_count")


def test_unbudgeted_request_requires_actual_ollama_usage_counts():
    client = FakeOllamaClient({"done": True})
    with pytest.raises(RuntimeError, match="valid token counts"):
        _request(client)


def test_ollama_request_metrics_separate_preflight_http_and_model_eval_latency():
    attempts = [
        RequestAttempt("preflight", "succeeded", 4.25, request_bytes=640),
        RequestAttempt(
            "generation", "succeeded", 28.5,
            counted_input_tokens=120, counted_output_tokens=38,
        ),
    ]
    metrics = ollama_request_metrics(
        {
            "prompt_eval_count": 120,
            "eval_count": 38,
            "eval_duration": 7_500_000,
        },
        attempts,
    )
    assert metrics.preflight_latency_ms == 4.25
    assert metrics.generation_latency_ms == 7.5
    assert metrics.generation_http_latency_ms == 28.5
    assert metrics.total_request_latency_ms == 32.75
    assert metrics.counted_input_tokens == 120
    assert metrics.generation_input_tokens == 120
    assert metrics.output_tokens == 38


def test_ollama_request_metrics_fall_back_to_http_when_eval_duration_is_missing():
    attempts = [
        RequestAttempt("preflight", "succeeded", 2.0, request_bytes=600),
        RequestAttempt(
            "generation", "succeeded", 11.0,
            counted_input_tokens=20, counted_output_tokens=4,
        ),
    ]
    metrics = ollama_request_metrics(
        {"prompt_eval_count": 20, "eval_count": 4},
        attempts,
    )
    assert metrics.generation_latency_ms == 11.0
    assert metrics.generation_http_latency_ms == 11.0


def test_native_executor_persists_measured_preflight_and_http_latency():
    response = {
        "done": True,
        "done_reason": "stop",
        "message": {
            "role": "assistant",
            "content": json.dumps({
                "status": "incomplete",
                "completed_step": "Reviewed the supplied evidence.",
                "provisional_answer": "",
                "supporting_evidence": [],
                "uncertainties": [],
                "remaining_tasks": ["Continue checking the evidence."],
                "assumptions": [],
            }),
        },
        "prompt_eval_count": 120,
        "eval_count": 38,
        "eval_duration": 7_500_000,
    }
    executor = OllamaC1StepExecutor(
        config=OllamaConfig(),
        client=FakeOllamaClient(response),
    )
    execution = executor(
        TaskData(question="What happened?", evidence=()),
        ExecutionState(status=CheckpointStatus.INCOMPLETE),
        1,
    )
    metrics = execution.request_metrics
    assert metrics is not None
    assert metrics.preflight_latency_ms >= 0
    assert metrics.generation_http_latency_ms is not None
    assert metrics.generation_http_latency_ms >= 0
    assert metrics.generation_latency_ms == 7.5
    assert metrics.total_request_latency_ms == (
        metrics.preflight_latency_ms + metrics.generation_http_latency_ms
    )
