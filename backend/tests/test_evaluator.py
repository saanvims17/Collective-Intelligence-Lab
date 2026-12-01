
from app.services.evaluator import (
    normalize_answer,
    evaluate_agent_results,
)


def test_normalize_answer():
    assert normalize_answer("  c  ") == "C"
    assert normalize_answer("Strong   Financial Health") == (
        "STRONG FINANCIAL HEALTH"
    )


def test_evaluator_counts_correct_and_failed_agents():
    class MockResponse:
        def __init__(self, answer):
            self.answer = answer

    class MockResult:
        def __init__(self, status, answer=None):
            self.status = status
            self.response = (
                MockResponse(answer) if answer is not None else None
            )
            self.is_correct = None

    results = [
        MockResult("success", "C"),
        MockResult("success", "B"),
        MockResult("failed"),
    ]

    metrics = evaluate_agent_results(results, "C")

    assert metrics["correct_agents"] == 1
    assert metrics["successful_agents"] == 2
    assert metrics["failed_agents"] == 1
    assert metrics["accuracy"] == 0.5

    assert results[0].is_correct is True
    assert results[1].is_correct is False
    assert results[2].is_correct is None


def test_evaluator_with_all_failed_agents():
    class MockResult:
        status = "failed"
        response = None
        is_correct = None

    metrics = evaluate_agent_results(
        [MockResult(), MockResult()],
        "C",
    )

    assert metrics["correct_agents"] == 0
    assert metrics["successful_agents"] == 0
    assert metrics["failed_agents"] == 2
    assert metrics["accuracy"] == 0.0
