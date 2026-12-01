
from collections import Counter
from itertools import combinations
from statistics import mean


def analyze_multi_agent_result(
    result_data: dict,
    total_evidence_ids: list[str],
    reference_answer: str,
) -> dict:
    """
    Analyse an independent multi-agent experiment.

    This module performs deterministic Python-based analysis.
    It does not make additional LLM calls.
    """

    agents = result_data.get("agents", [])

    if not agents:
        raise ValueError("Experiment contains no agent results.")

    if not total_evidence_ids:
        raise ValueError("The total evidence pool cannot be empty.")

    total_evidence_set = set(total_evidence_ids)

    if len(total_evidence_set) != len(total_evidence_ids):
        raise ValueError("Total evidence IDs must be unique.")

    successful_agents = []
    all_assigned_evidence = set()
    all_cited_evidence = set()

    answer_distribution = Counter()
    agent_metrics = []

    for agent in agents:

        response = agent.get("response")

        if response is None:
            continue

        assigned_ids = set(
            agent.get("assigned_evidence_ids", [])
        )

        # Check that the agent received valid evidence.
        unknown_assigned = assigned_ids - total_evidence_set

        if unknown_assigned:
            raise ValueError(
                f"{agent['agent_id']} received unknown evidence: "
                f"{sorted(unknown_assigned)}"
            )

        answer = response["answer"]
        confidence = response["confidence"]

        answer_distribution[answer] += 1

        all_assigned_evidence.update(assigned_ids)

        # Collect evidence citations from structured claims.
        cited_ids = set()

        for claim in response.get("claims", []):
            cited_ids.update(
                claim.get("supporting_evidence_ids", [])
            )

        invalid_citations = cited_ids - assigned_ids

        all_cited_evidence.update(cited_ids)

        successful_agents.append(agent)

        agent_metrics.append({
            "agent_id": agent["agent_id"],
            "answer": answer,
            "confidence": confidence,
            "is_correct": answer == reference_answer,
            "assigned_evidence_ids": sorted(assigned_ids),
            "cited_evidence_ids": sorted(cited_ids),
            "invalid_citations": sorted(invalid_citations),
            "citation_compliant": not invalid_citations,
            "evidence_count": len(assigned_ids),
        })

    if not successful_agents:
        raise ValueError("No successful agent responses to analyse.")

    # --------------------------------------------------
    # 1. Individual accuracy
    # --------------------------------------------------

    correct_agents = sum(
        item["is_correct"] for item in agent_metrics
    )

    total_successful = len(successful_agents)

    individual_accuracy = correct_agents / total_successful

    # --------------------------------------------------
    # 2. Answer distribution
    # --------------------------------------------------

    answer_distribution = dict(answer_distribution)

    highest_vote_count = max(answer_distribution.values())

    plurality_answers = [
        answer
        for answer, count in answer_distribution.items()
        if count == highest_vote_count
    ]

    majority_answer = (
        plurality_answers[0]
        if len(plurality_answers) == 1
        and highest_vote_count > total_successful / 2
        else None
    )

    majority_answer_correct = (
        majority_answer == reference_answer
        if majority_answer is not None
        else None
    )

    # --------------------------------------------------
    # 3. Pairwise disagreement
    # --------------------------------------------------

    answer_pairs = [
        (first["answer"], second["answer"])
        for first, second in combinations(agent_metrics, 2)
    ]

    total_pairs = len(answer_pairs)

    disagreement_pairs = sum(
        first != second
        for first, second in answer_pairs
    )

    pairwise_disagreement_rate = (
        disagreement_pairs / total_pairs
        if total_pairs
        else 0.0
    )

    # --------------------------------------------------
    # 4. Evidence availability coverage
    # --------------------------------------------------

    evidence_availability_coverage = (
        len(all_assigned_evidence) / len(total_evidence_set)
    )

    per_agent_evidence_coverage = {
        item["agent_id"]: (
            item["evidence_count"] / len(total_evidence_set)
        )
        for item in agent_metrics
    }

    # --------------------------------------------------
    # 5. Evidence citation compliance
    # --------------------------------------------------

    total_citation_compliant = sum(
        item["citation_compliant"]
        for item in agent_metrics
    )

    citation_compliance_rate = (
        total_citation_compliant / len(agent_metrics)
    )

    assigned_evidence_citation_coverage = (
        len(all_cited_evidence & all_assigned_evidence)
        / len(all_assigned_evidence)
        if all_assigned_evidence
        else 0.0
    )

    # --------------------------------------------------
    # 6. Confidence analysis
    # --------------------------------------------------

    correct_confidences = [
        item["confidence"]
        for item in agent_metrics
        if item["is_correct"]
    ]

    incorrect_confidences = [
        item["confidence"]
        for item in agent_metrics
        if not item["is_correct"]
    ]

    mean_correct_confidence = (
        mean(correct_confidences)
        if correct_confidences
        else None
    )

    mean_incorrect_confidence = (
        mean(incorrect_confidences)
        if incorrect_confidences
        else None
    )

    # --------------------------------------------------
    # 7. Resource usage
    # --------------------------------------------------

    input_tokens = sum(
        agent.get("input_tokens") or 0
        for agent in successful_agents
    )

    output_tokens = sum(
        agent.get("output_tokens") or 0
        for agent in successful_agents
    )

    costs = [
        agent["estimated_cost"]
        for agent in successful_agents
        if agent.get("estimated_cost") is not None
    ]

    total_cost = (
        sum(costs)
        if len(costs) == len(successful_agents)
        else None
    )

    latencies = [
        agent.get("latency_seconds", 0)
        for agent in successful_agents
    ]

    # --------------------------------------------------
    # 8. Final analysis report
    # --------------------------------------------------

    return {
        "experiment_id": result_data["experiment_id"],
        "task_id": result_data["task_id"],
        "experiment_name": result_data["experiment_name"],

        "agent_performance": {
            "total_agents": len(agents),
            "successful_agents": total_successful,
            "correct_agents": correct_agents,
            "individual_accuracy": individual_accuracy,
            "agent_results": agent_metrics,
        },

        "decision_analysis": {
            "answer_distribution": answer_distribution,
            "unique_answers": len(answer_distribution),
            "plurality_answers": plurality_answers,
            "majority_answer": majority_answer,
            "majority_answer_correct": majority_answer_correct,
            "total_agent_pairs": total_pairs,
            "disagreement_pairs": disagreement_pairs,
            "pairwise_disagreement_rate": (
                pairwise_disagreement_rate
            ),
        },

        "evidence_analysis": {
            "total_available_evidence": len(total_evidence_set),
            "unique_evidence_distributed": len(
                all_assigned_evidence
            ),
            "distributed_evidence_ids": sorted(
                all_assigned_evidence
            ),
            "evidence_availability_coverage": (
                evidence_availability_coverage
            ),
            "per_agent_evidence_coverage": (
                per_agent_evidence_coverage
            ),
            "unique_evidence_cited": len(
                all_cited_evidence
            ),
            "assigned_evidence_citation_coverage": (
                assigned_evidence_citation_coverage
            ),
            "citation_compliance_rate": (
                citation_compliance_rate
            ),
        },

        "confidence_analysis": {
            "mean_correct_confidence": mean_correct_confidence,
            "mean_incorrect_confidence": mean_incorrect_confidence,
        },

        "resource_usage": {
            "total_input_tokens": input_tokens,
            "total_output_tokens": output_tokens,
            "total_estimated_cost_usd": total_cost,
            "mean_latency_seconds": mean(latencies),
            "maximum_latency_seconds": max(latencies),
        },
    }
