
import asyncio
import json
from pathlib import Path

from app.config import settings
from app.services.evidence_distributor import (
    EvidenceDistributor,
    AgentEvidenceConfig,
)
from app.services.experiment_3_0_config import (
    EXPERIMENT_NAME,
    TASK_ID,
    QUESTION,
    OPTIONS,
    EVIDENCE_POOL,
    AGENT_CONFIGS,
    REFERENCE_ANSWER,
)
from app.services.multi_agent_runner import run_experiment_3_0
from app.services.multi_agent_analyzer import analyze_multi_agent_result


NUMBER_OF_TRIALS = 10

ALL_EVIDENCE_IDS = [
    item.id for item in EVIDENCE_POOL
]


def build_conditions():

    # Condition A: One agent with complete evidence.
    condition_a = [
        AgentEvidenceConfig(
            agent_id="Agent-A1",
            evidence_ids=ALL_EVIDENCE_IDS,
        )
    ]

    # Condition B: Three agents with identical complete evidence.
    condition_b = [
        AgentEvidenceConfig(
            agent_id=f"Agent-B{i}",
            evidence_ids=ALL_EVIDENCE_IDS,
        )
        for i in range(1, 4)
    ]

    # Condition C: Three agents with diverse evidence.
    condition_c = AGENT_CONFIGS

    return {
        "A_single_agent_full_evidence": condition_a,
        "B_three_agents_identical_evidence": condition_b,
        "C_three_agents_diverse_evidence": condition_c,
    }


async def run_condition(
    condition_name,
    agent_configs,
    trial_number,
    output_directory,
):

    distributor = EvidenceDistributor(
        evidence_pool=EVIDENCE_POOL,
        agent_configs=agent_configs,
    )

    distributed_agents = distributor.distribute()

    result = await run_experiment_3_0(
        question=QUESTION,
        options=OPTIONS,
        distributed_agents=distributed_agents,
        model=settings.DEFAULT_MODEL,
        task_id=TASK_ID,
    )

    result_data = result.model_dump(mode="json")

    report = analyze_multi_agent_result(
        result_data=result_data,
        total_evidence_ids=ALL_EVIDENCE_IDS,
        reference_answer=REFERENCE_ANSWER,
    )

    report["trial_number"] = trial_number
    report["condition"] = condition_name
    report["model"] = settings.DEFAULT_MODEL
    report["temperature"] = 0.2

    output_path = (
        output_directory
        / f"trial_{trial_number:02d}_{condition_name}.json"
    )

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            {
                "experiment_result": result_data,
                "analysis": report,
            },
            file,
            indent=4,
            ensure_ascii=False,
        )

    return report


async def main():

    output_directory = Path("data/experiment_3_1")
    output_directory.mkdir(parents=True, exist_ok=True)

    conditions = build_conditions()

    all_results = {
        condition: []
        for condition in conditions
    }

    print("=" * 70)
    print("EXPERIMENT 3.1 - CONTROLLED COMPARISON")
    print("=" * 70)

    print(f"Task: {TASK_ID}")
    print(f"Model: {settings.DEFAULT_MODEL}")
    print(f"Trials per condition: {NUMBER_OF_TRIALS}")
    print(f"Conditions: {len(conditions)}")

    for trial_number in range(1, NUMBER_OF_TRIALS + 1):

        print(
            f"\n{'=' * 60}\n"
            f"TRIAL {trial_number}/{NUMBER_OF_TRIALS}\n"
            f"{'=' * 60}"
        )

        for condition_name, agent_configs in conditions.items():

            print(f"\nRunning condition: {condition_name}")

            report = await run_condition(
                condition_name=condition_name,
                agent_configs=agent_configs,
                trial_number=trial_number,
                output_directory=output_directory,
            )

            all_results[condition_name].append(report)

            performance = report["agent_performance"]
            decision = report["decision_analysis"]

            print(
                f"Individual accuracy: "
                f"{performance['individual_accuracy']:.2%}"
            )

            print(
                f"Majority answer: "
                f"{decision['majority_answer']}"
            )

            print(
                f"Majority correct: "
                f"{decision['majority_answer_correct']}"
            )

    # Aggregate metrics for each condition.
    final_summary = {}

    for condition_name, reports in all_results.items():

        total_agents = sum(
            report["agent_performance"]["successful_agents"]
            for report in reports
        )

        total_correct = sum(
            report["agent_performance"]["correct_agents"]
            for report in reports
        )

        majority_correct = sum(
            report["decision_analysis"]["majority_answer_correct"]
            is True
            for report in reports
        )

        total_majority_decisions = sum(
            report["decision_analysis"]["majority_answer"] is not None
            for report in reports
        )

        costs = [
            report["resource_usage"]["total_estimated_cost_usd"]
            for report in reports
        ]

        final_summary[condition_name] = {
            "trials": len(reports),
            "total_agent_runs": total_agents,
            "correct_agent_runs": total_correct,
            "individual_accuracy": (
                total_correct / total_agents
                if total_agents else None
            ),
            "correct_majority_decisions": majority_correct,
            "valid_majority_decisions": total_majority_decisions,
            "majority_accuracy": (
                majority_correct / total_majority_decisions
                if total_majority_decisions else None
            ),
            "total_estimated_cost_usd": (
                sum(costs)
                if all(cost is not None for cost in costs)
                else None
            ),
        }

    summary_path = output_directory / "comparison_summary.json"

    with summary_path.open("w", encoding="utf-8") as file:
        json.dump(
            final_summary,
            file,
            indent=4,
            ensure_ascii=False,
        )

    print("\n" + "=" * 70)
    print("EXPERIMENT 3.1 FINAL COMPARISON")
    print("=" * 70)

    for condition, metrics in final_summary.items():

        print(f"\n{condition}")
        print("-" * 50)

        print(
            f"Individual accuracy: "
            f"{metrics['individual_accuracy']:.2%}"
        )

        print(
            f"Majority accuracy: "
            f"{metrics['majority_accuracy']}"
        )

        print(
            f"Correct agent runs: "
            f"{metrics['correct_agent_runs']}/"
            f"{metrics['total_agent_runs']}"
        )

        print(
            f"Total cost: "
            f"{metrics['total_estimated_cost_usd']}"
        )

    print(f"\nResults saved to: {output_directory}")
    print(f"Summary saved to: {summary_path}")


if __name__ == "__main__":
    asyncio.run(main())
