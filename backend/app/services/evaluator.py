
import re


def normalize_answer(answer: str) -> str:
    """Normalize answer labels before comparison."""
    return re.sub(r"\s+", " ", answer.strip().upper())


def evaluate_agent_results(results, gold_answer):
    """
    Evaluate successful agent responses against the ground truth.

    Failed agents are excluded from the accuracy denominator.
    """

    correct_agents = 0
    successful_agents = 0

    for result in results:

        if result.status != "success" or result.response is None:
            result.is_correct = None
            continue

        successful_agents += 1

        is_correct = (
            normalize_answer(result.response.answer)
            == normalize_answer(gold_answer)
        )

        result.is_correct = is_correct

        if is_correct:
            correct_agents += 1

    failed_agents = len(results) - successful_agents

    accuracy = (
        correct_agents / successful_agents
        if successful_agents > 0
        else 0.0
    )

    return {
        "correct_agents": correct_agents,
        "successful_agents": successful_agents,
        "failed_agents": failed_agents,
        "accuracy": accuracy,
    }
