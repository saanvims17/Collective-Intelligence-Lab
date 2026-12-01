
import asyncio
import json
from pathlib import Path

from app.config import settings
from app.services.evidence_distributor import EvidenceDistributor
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


async def main():

    distributor = EvidenceDistributor(
        evidence_pool=EVIDENCE_POOL,
        agent_configs=AGENT_CONFIGS,
    )

    distributed_agents = distributor.distribute()

    output_directory = Path("data/experiment_3_0_trials")
    output_directory.mkdir(parents=True, exist_ok=True)

    trial_summaries = []

    print("=" * 65)
    print(EXPERIMENT_NAME)
    print(f"Repeated trials: {NUMBER_OF_TRIALS}")
    print(f"Model: {settings.DEFAULT_MODEL}")
    print("=" * 65)

    for trial_number in range(1, NUMBER_OF_TRIALS + 1):

        print(
            f"\nStarting trial {trial_number}/{NUMBER_OF_TRIALS}"
        )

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
            total_evidence_ids=[
                item.id for item in EVIDENCE_POOL
            ],
            reference_answer=REFERENCE_ANSWER,
        )

        report["trial_number"] = trial_number
        report["model"] = settings.DEFAULT_MODEL
        report["temperature"] = 0.2

        trial_path = (
            output_directory
            / f"trial_{trial_number:02d}.json"
        )

        with trial_path.open("w", encoding="utf-8") as file:
            json.dump(
                {
                    "experiment_result": result_data,
                    "analysis": report,
                },
                file,
                indent=4,
                ensure_ascii=False,
            )

        summary = {
            "trial": trial_number,
            "accuracy": report["agent_performance"][
                "individual_accuracy"
            ],
            "majority_answer": report["decision_analysis"][
                "majority_answer"
            ],
            "majority_correct": report["decision_analysis"][
                "majority_answer_correct"
            ],
            "disagreement": report["decision_analysis"][
                "pairwise_disagreement_rate"
            ],
            "cost": report["resource_usage"][
                "total_estimated_cost_usd"
            ],
        }

        trial_summaries.append(summary)

        print(
            f"Accuracy: {summary['accuracy']:.2%} | "
            f"Majority: {summary['majority_answer']} | "
            f"Majority correct: {summary['majority_correct']}"
        )

    # Save the combined trial summary.
    summary_path = output_directory / "all_trials_summary.json"

    with summary_path.open("w", encoding="utf-8") as file:
        json.dump(
            trial_summaries,
            file,
            indent=4,
        )

    total_agent_runs = NUMBER_OF_TRIALS * len(distributed_agents)

    total_correct = sum(
        round(item["accuracy"] * len(distributed_agents))
        for item in trial_summaries
    )

    majority_correct_count = sum(
        item["majority_correct"] is True
        for item in trial_summaries
    )

    print("\n" + "=" * 65)
    print("REPEATED EXPERIMENT SUMMARY")
    print("=" * 65)

    print(f"Trials completed: {NUMBER_OF_TRIALS}")
    print(f"Total agent runs: {total_agent_runs}")
    print(f"Correct agent runs: {total_correct}")
    print(f"Overall individual accuracy: {total_correct / total_agent_runs:.2%}")
    print(
        f"Correct majority decisions: "
        f"{majority_correct_count}/{NUMBER_OF_TRIALS}"
    )

    print(f"\nResults directory: {output_directory}")
    print(f"Combined summary: {summary_path}")


if __name__ == "__main__":
    asyncio.run(main())
