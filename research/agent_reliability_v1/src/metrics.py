"""Matched multi-agent reliability metrics with explicit abstention handling."""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
from math import sqrt
from typing import Any

VALID_ANSWERS = {"A", "B", "C", "D"}
SUCCESS_STATUSES = {"success", "succeeded", "completed", "ok"}


def _phi(a: list[int], b: list[int]) -> float | None:
    if not a:
        return None
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if va == 0 or vb == 0:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / sqrt(va * vb)


def _classify(row: dict[str, Any], target: str) -> tuple[str, str | None]:
    status = str(row.get("execution_status", "success")).strip().lower()
    if status not in SUCCESS_STATUSES:
        return "execution_failure", None
    raw = row.get("predicted_answer")
    if not isinstance(raw, str) or not raw.strip():
        return "malformed", None
    answer = raw.strip().upper()
    if answer == "ABSTAIN":
        return "abstained", answer
    if answer not in VALID_ANSWERS:
        return "malformed", None
    return ("correct" if answer == target else "incorrect"), answer


def analyze_predictions(
    predictions: list[dict[str, Any]],
    gold: dict[str, str],
    expected_agents: int | None = None,
) -> dict[str, Any]:
    """Score cohorts; only valid A-D answers enter accuracy/error metrics.

    Abstentions, malformed outputs, and execution failures are reported separately.
    A strict majority is measured against the expected cohort size when supplied.
    Missing execution_status defaults to success for compatibility with old run files.
    """
    if expected_agents is not None and expected_agents < 1:
        raise ValueError("expected_agents must be positive")

    groups: dict[tuple[str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
    invalid = []
    for row in predictions:
        task, rep, agent = (row.get(k) for k in ("task_id", "replicate_id", "agent_id"))
        if task not in gold or not rep or not agent:
            invalid.append({"row": row, "reason": "missing identifier or unknown gold task"})
            continue
        key, agent_id = (str(task), str(rep)), str(agent)
        if agent_id in groups[key]:
            invalid.append({"row": row, "reason": "duplicate agent for task/replicate"})
            continue
        state, answer = _classify(row, gold[str(task)])
        groups[key][agent_id] = {"row": row, "state": state, "answer": answer}

    stats: dict[str, Counter[str]] = defaultdict(Counter)
    pair_errors: dict[str, list[tuple[int, int]]] = defaultdict(list)
    pair_same_wrong_answer: Counter[str] = Counter()
    pair_other: dict[str, Counter[str]] = defaultdict(Counter)
    conf_correct, conf_incorrect = [], []
    majority_decisions = majority_correct = majority_ties = majority_incomplete = 0
    group_details = []

    for (task, rep), agents in sorted(groups.items()):
        votes = Counter()
        failed = False
        for agent, entry in agents.items():
            state = entry["state"]
            stats[agent]["attempts"] += 1
            stats[agent][state] += 1
            failed |= state == "execution_failure"
            if state in {"correct", "incorrect"}:
                votes[entry["answer"]] += 1
                confidence = entry["row"].get("confidence")
                if isinstance(confidence, (int, float)) and 0 <= confidence <= 1:
                    (conf_correct if state == "correct" else conf_incorrect).append(float(confidence))

        for a, b in combinations(sorted(agents), 2):
            sa, sb = agents[a]["state"], agents[b]["state"]
            key = f"{a}|{b}"
            if sa in {"correct", "incorrect"} and sb in {"correct", "incorrect"}:
                pair_errors[key].append((int(sa == "incorrect"), int(sb == "incorrect")))
                if (
                    sa == sb == "incorrect"
                    and agents[a]["answer"] == agents[b]["answer"]
                ):
                    pair_same_wrong_answer[key] += 1
            elif sa in {"correct", "incorrect", "abstained"} and sb in {"correct", "incorrect", "abstained"}:
                if sa == sb == "abstained":
                    pair_other[key]["both_abstained"] += 1
                elif sa == "abstained" or sb == "abstained":
                    pair_other[key]["one_abstained"] += 1
            elif "malformed" in {sa, sb}:
                pair_other[key]["one_or_more_malformed"] += 1
            elif "execution_failure" in {sa, sb}:
                pair_other[key]["one_or_more_execution_failures"] += 1

        n = len(agents)
        cohort = expected_agents if expected_agents is not None else n
        complete = (n == cohort if expected_agents is not None else n >= 2) and not failed
        answer = correct_value = None
        no_majority = False
        if not complete:
            majority_incomplete += 1
        else:
            highest = max(votes.values(), default=0)
            winners = [v for v, count in votes.items() if count == highest]
            if len(winners) == 1 and highest > cohort / 2:
                answer = winners[0]
                correct_value = answer == gold[task]
                majority_decisions += 1
                majority_correct += int(correct_value)
            else:
                no_majority = True
                majority_ties += 1

        group_details.append({
            "task_id": task, "replicate_id": rep, "n_agents_observed": n,
            "expected_agents": expected_agents, "group_complete": complete,
            "execution_failures": sum(x["state"] == "execution_failure" for x in agents.values()),
            "malformed_outputs": sum(x["state"] == "malformed" for x in agents.values()),
            "abstentions": sum(x["state"] == "abstained" for x in agents.values()),
            "votes": dict(votes), "strict_majority_answer": answer,
            "strict_majority_correct": correct_value, "no_strict_majority": no_majority,
        })

    individual = {}
    for agent, c in sorted(stats.items()):
        correct, incorrect = c["correct"], c["incorrect"]
        answered = correct + incorrect
        successful = answered + c["abstained"] + c["malformed"]
        individual[agent] = {
            "total_attempts": c["attempts"], "successful_executions": successful,
            "correct": correct, "incorrect": incorrect, "answered": answered,
            "abstained": c["abstained"], "malformed_outputs": c["malformed"],
            "execution_failures": c["execution_failure"],
            "accuracy_among_valid_answers": correct / answered if answered else None,
            "error_rate_among_valid_answers": incorrect / answered if answered else None,
            "selective_answer_coverage": answered / successful if successful else None,
            "overall_answer_coverage": answered / c["attempts"] if c["attempts"] else None,
            # Backward-compatible alias: historically coverage meant valid answers
            # divided by successful executions (excluding execution failures).
            "coverage": answered / successful if successful else None,
            "abstention_rate": c["abstained"] / successful if successful else None,
            "malformed_rate": c["malformed"] / successful if successful else None,
            "execution_success_rate": successful / c["attempts"] if c["attempts"] else None,
        }

    pairwise = {}
    for key in sorted(set(pair_errors) | set(pair_other)):
        values, other = pair_errors[key], pair_other[key]
        if values:
            x, y = [v[0] for v in values], [v[1] for v in values]
            p1, p2 = sum(x) / len(x), sum(y) / len(y)
            joint = sum(a * b for a, b in values) / len(values)
        else:
            x = y = []
            p1 = p2 = joint = None
        agent_a, agent_b = key.split("|", 1)
        pairwise[key] = {
            "matched_valid_answer_observations": len(values),
            f"{agent_a}_error_rate_on_matched_answers": p1,
            f"{agent_b}_error_rate_on_matched_answers": p2,
            "observed_joint_failure_rate": joint,
            "independence_expected_joint_failure_rate": p1 * p2 if values else None,
            "excess_joint_failure": joint - p1 * p2 if values else None,
            "double_fault_count": sum(a * b for a, b in values),
            "same_wrong_answer_count": pair_same_wrong_answer[key],
            "exact_wrong_answer_overlap_rate_given_both_wrong": (
                pair_same_wrong_answer[key] / sum(a * b for a, b in values)
                if sum(a * b for a, b in values) > 0
                else None
            ),
            "error_phi_correlation": _phi(x, y),
            "both_abstained_observations": other["both_abstained"],
            "one_abstained_observations": other["one_abstained"],
            "one_or_more_malformed_observations": other["one_or_more_malformed"],
            "one_or_more_execution_failure_observations": other["one_or_more_execution_failures"],
        }

    tasks = sorted({task for task, _ in groups})
    return {
        "distinct_tasks_observed": len(tasks), "task_ids_observed": tasks,
        "task_replicate_groups": len(groups),
        "agent_attempts_observed": sum(len(g) for g in groups.values()),
        "invalid_rows": invalid, "individual": individual,
        "pairwise_error_dependence": pairwise,
        "collective": {
            "strict_majority_groups_with_decision": majority_decisions,
            "strict_majority_correct": majority_correct,
            "strict_majority_accuracy_when_decision": majority_correct / majority_decisions if majority_decisions else None,
            "ties_or_no_strict_majority": majority_ties, "incomplete_groups": majority_incomplete,
            "group_details": group_details,
        },
        "confidence": {
            "mean_correct": sum(conf_correct) / len(conf_correct) if conf_correct else None,
            "n_correct": len(conf_correct),
            "mean_incorrect": sum(conf_incorrect) / len(conf_incorrect) if conf_incorrect else None,
            "n_incorrect": len(conf_incorrect),
        },
        "interpretation_note": (
            "Accuracy and pairwise error-dependence use valid A-D answers only. "
            "Abstentions, malformed outputs, and execution failures are reported separately. "
            "Task-replicate observations are repeated measurements; use task-clustered "
            "uncertainty estimates for inferential claims."
        ),
    }
