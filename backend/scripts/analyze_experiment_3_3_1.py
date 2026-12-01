
import json
from pathlib import Path
from collections import Counter, defaultdict
from statistics import mean


BASE_DIR = Path(__file__).resolve().parents[1]

RESULTS_DIR = BASE_DIR / "data" / "experiment_3_3_results"
BENCHMARK_PATH = BASE_DIR / "data" / "experiment_3_2_benchmark.json"

OUTPUT_PATH = RESULTS_DIR / "analysis_3_3_1.json"

CONDITION = "C_three_agents_diverse_evidence"


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def main():
    benchmark = load_json(BENCHMARK_PATH)

    tasks = {
        task["task_id"]: task
        for task in benchmark["tasks"]
    }

    result_files = sorted(
        RESULTS_DIR.glob(f"trial_*/*/{CONDITION}.json")
    )

    if not result_files:
        raise FileNotFoundError(
            f"No result files found for {CONDITION}"
        )

    incorrect_agents = []
    tie_cases = []

    correct_confidences = []
    incorrect_confidences = []

    category_stats = defaultdict(
        lambda: {
            "total_agent_runs": 0,
            "correct_agent_runs": 0,
            "incorrect_agent_runs": 0,
            "total_task_trials": 0,
            "majority_decisions": 0,
            "ties": 0,
        }
    )

    answer_distribution = Counter()
    agent_error_counts = Counter()

    total_agent_runs = 0
    total_correct_agents = 0
    total_task_trials = 0
    total_majority_decisions = 0
    correct_majority_decisions = 0
    total_ties = 0

    for path in result_files:
        data = load_json(path)

        experiment = data["experiment_result"]
        analysis = data["analysis"]

        task_id = experiment["task_id"]
        task = tasks[task_id]

        gold_answer = task["gold_answer"]
        category = task["category"]

        trial_number = analysis.get("trial_number")

        agents = experiment["agents"]

        total_task_trials += 1

        category_stats[category]["total_task_trials"] += 1

        correct_peer_evidence = set()

        for agent in agents:
            response = agent.get("response")

            if response and response["answer"] == gold_answer:
                correct_peer_evidence.update(
                    agent["assigned_evidence_ids"]
                )

        for agent in agents:
            response = agent.get("response")

            if not response:
                continue

            total_agent_runs += 1
            category_stats[category]["total_agent_runs"] += 1

            agent_id = agent["agent_id"]
            answer = response["answer"]
            confidence = response["confidence"]

            assigned = set(agent["assigned_evidence_ids"])
            cited = set()

            for claim in response.get("claims", []):
                cited.update(
                    claim.get("supporting_evidence_ids", [])
                )

            is_correct = answer == gold_answer

            answer_distribution[answer] += 1

            if is_correct:
                total_correct_agents += 1
                category_stats[category]["correct_agent_runs"] += 1
                correct_confidences.append(confidence)

            else:
                category_stats[category]["incorrect_agent_runs"] += 1
                incorrect_confidences.append(confidence)

                agent_error_counts[agent_id.split("-")[-1]] += 1

                missing_evidence = (
                    set(e["id"] for e in task["evidence"])
                    - assigned
                )

                missing_evidence_seen_by_correct_peers = (
                    missing_evidence & correct_peer_evidence
                )

                correct_peers = []

                for peer in agents:
                    if peer["agent_id"] == agent_id:
                        continue

                    peer_response = peer.get("response")

                    if (
                        peer_response
                        and peer_response["answer"] == gold_answer
                    ):
                        peer_assigned = set(
                            peer["assigned_evidence_ids"]
                        )

                        correct_peers.append({
                            "agent_id": peer["agent_id"],
                            "answer": peer_response["answer"],
                            "confidence": peer_response["confidence"],
                            "assigned_evidence_ids": sorted(peer_assigned),
                            "additional_evidence_vs_incorrect_agent": sorted(
                                peer_assigned - assigned
                            ),
                        })

                incorrect_agents.append({
                    "task_id": task_id,
                    "category": category,
                    "trial_number": trial_number,
                    "agent_id": agent_id,
                    "gold_answer": gold_answer,
                    "agent_answer": answer,
                    "confidence": confidence,
                    "assigned_evidence_ids": sorted(assigned),
                    "cited_evidence_ids": sorted(cited),
                    "missing_evidence_ids": sorted(missing_evidence),
                    "missing_evidence_available_to_correct_peers": sorted(
                        missing_evidence_seen_by_correct_peers
                    ),
                    "correct_peers": correct_peers,
                    "reasoning": response.get("reasoning", ""),
                    "uncertainty": response.get("uncertainty", ""),
                })

        decision = analysis.get("decision_analysis", {})
        majority_answer = decision.get("majority_answer")

        if majority_answer is None:
            total_ties += 1
            category_stats[category]["ties"] += 1

            tie_cases.append({
                "task_id": task_id,
                "category": category,
                "trial_number": trial_number,
                "gold_answer": gold_answer,
                "answer_distribution": decision.get(
                    "answer_distribution", {}
                ),
                "agent_answers": [
                    {
                        "agent_id": agent["agent_id"],
                        "answer": agent["response"]["answer"],
                        "confidence": agent["response"]["confidence"],
                        "assigned_evidence_ids": agent[
                            "assigned_evidence_ids"
                        ],
                    }
                    for agent in agents
                    if agent.get("response")
                ],
            })

        else:
            total_majority_decisions += 1
            category_stats[category]["majority_decisions"] += 1

            if majority_answer == gold_answer:
                correct_majority_decisions += 1

    for category, stats in category_stats.items():
        stats["individual_accuracy"] = (
            stats["correct_agent_runs"] / stats["total_agent_runs"]
            if stats["total_agent_runs"] else None
        )

    summary = {
        "experiment": "Experiment 3.3.1 - Disagreement and Failure Analysis",
        "condition": CONDITION,
        "total_task_trials": total_task_trials,
        "total_agent_runs": total_agent_runs,
        "correct_agent_runs": total_correct_agents,
        "incorrect_agent_runs": len(incorrect_agents),
        "individual_accuracy": (
            total_correct_agents / total_agent_runs
            if total_agent_runs else None
        ),
        "answer_distribution": dict(answer_distribution),
        "agent_error_counts": dict(agent_error_counts),
        "confidence_analysis": {
            "mean_correct_confidence": (
                mean(correct_confidences)
                if correct_confidences else None
            ),
            "mean_incorrect_confidence": (
                mean(incorrect_confidences)
                if incorrect_confidences else None
            ),
            "correct_confidence_count": len(correct_confidences),
            "incorrect_confidence_count": len(incorrect_confidences),
        },
        "majority_analysis": {
            "total_task_trials": total_task_trials,
            "majority_decisions": total_majority_decisions,
            "correct_majority_decisions": correct_majority_decisions,
            "ties": total_ties,
            "decision_coverage": (
                total_majority_decisions / total_task_trials
                if total_task_trials else None
            ),
            "conditional_majority_accuracy": (
                correct_majority_decisions / total_majority_decisions
                if total_majority_decisions else None
            ),
        },
        "category_analysis": dict(category_stats),
        "incorrect_agent_cases": incorrect_agents,
        "tie_cases": tie_cases,
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2)

    print("\n" + "=" * 65)
    print("EXPERIMENT 3.3.1 - DISAGREEMENT AND FAILURE ANALYSIS")
    print("=" * 65)

    print(f"\nTask-trials analysed: {total_task_trials}")
    print(f"Agent runs analysed: {total_agent_runs}")
    print(f"Correct agent runs: {total_correct_agents}")
    print(f"Incorrect agent runs: {len(incorrect_agents)}")

    print(
        f"Individual accuracy: "
        f"{summary['individual_accuracy']:.2%}"
    )

    print("\nCONFIDENCE")
    print(
        "Mean correct confidence:",
        summary["confidence_analysis"]["mean_correct_confidence"]
    )
    print(
        "Mean incorrect confidence:",
        summary["confidence_analysis"]["mean_incorrect_confidence"]
    )

    print("\nMAJORITY DECISIONS")
    print(f"Majority decisions: {total_majority_decisions}")
    print(f"Correct majority decisions: {correct_majority_decisions}")
    print(f"Ties: {total_ties}")

    print("\nAGENT ERROR COUNTS")
    for agent, count in sorted(agent_error_counts.items()):
        print(f"{agent}: {count}")

    print("\nCATEGORY ANALYSIS")
    for category, stats in sorted(category_stats.items()):
        print(
            f"{category}: "
            f"{stats['correct_agent_runs']}/"
            f"{stats['total_agent_runs']} correct, "
            f"{stats['ties']} ties"
        )

    print("\nINCORRECT AGENT CASES")
    for case in incorrect_agents:
        print(
            f"{case['task_id']} | Trial {case['trial_number']} | "
            f"{case['agent_id']} | "
            f"Answer: {case['agent_answer']} | "
            f"Gold: {case['gold_answer']} | "
            f"Confidence: {case['confidence']}"
        )

        print(
            "  Missing evidence:",
            case["missing_evidence_ids"]
        )

        print(
            "  Missing evidence available to correct peers:",
            case["missing_evidence_available_to_correct_peers"]
        )

    print("\nTIE CASES")
    for case in tie_cases:
        print(
            f"{case['task_id']} | Trial {case['trial_number']} | "
            f"Distribution: {case['answer_distribution']}"
        )

    print(f"\nDetailed report saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
