
import asyncio
import json
from pathlib import Path

from app.config import settings
from app.services.evidence_distributor import (
    EvidenceItem,
    EvidenceDistributor,
)
from app.services.benchmark_validator import validate_benchmark_file
from app.services.benchmark_evidence_allocator import build_task_conditions
from app.services.evidence_distributor import EvidenceDistributor
from app.services.multi_agent_runner import run_experiment_3_0
from app.services.multi_agent_analyzer import analyze_multi_agent_result


BENCHMARK_PATH = Path("data/experiment_3_2_benchmark.json")
OUTPUT_DIRECTORY = Path("data/experiment_3_2_results")


async def run_task_condition(
    task: dict,
    condition_name: str,
    agent_configs: list,
):
    """
    Execute one benchmark task under one evidence-allocation
    condition.

    The gold answer is accessed only after agent execution.
    """

    evidence_pool = [
    EvidenceItem(
        id=item["id"],
        text=item["text"],
    )
    for item in task["evidence"]
]
    distributor = EvidenceDistributor(
        evidence_pool=evidence_pool,
        agent_configs=agent_configs,
    )

    distributed_agents = distributor.distribute()

    result = await run_experiment_3_0(
        question=task["question"],
        options=task["options"],
        distributed_agents=distributed_agents,
        model=settings.DEFAULT_MODEL,
        task_id=task["task_id"],
    )

    result_data = result.model_dump(mode="json")

    report = analyze_multi_agent_result(
        result_data=result_data,
        total_evidence_ids=[
            item["id"] for item in task["evidence"]
        ],
        reference_answer=task["gold_answer"],
    )

    report["condition"] = condition_name
    report["category"] = task["category"]
    report["benchmark_id"] = "CIL-MTB-001"
    report["model"] = settings.DEFAULT_MODEL
    report["temperature"] = 0.2

    return {
        "experiment_result": result_data,
        "analysis": report,
    }


async def main():

    print("=" * 70)
    print("EXPERIMENT 3.2 - MULTI-TASK GENERALISATION")
    print("=" * 70)

    # 1. Validate benchmark before making API calls.
    validation = validate_benchmark_file(str(BENCHMARK_PATH))

    print("\nBenchmark validation:")
    print(json.dumps(validation, indent=2))

    with BENCHMARK_PATH.open("r", encoding="utf-8") as file:
        benchmark = json.load(file)

    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)

    all_results = []
    failed_conditions = []

    # 2. Iterate through every benchmark task.
    for task_index, task in enumerate(benchmark["tasks"], start=1):

        print("\n" + "=" * 70)
        print(
            f"TASK {task_index}/{len(benchmark['tasks'])}: "
            f"{task['task_id']}"
        )
        print(f"Category: {task['category']}")
        print("=" * 70)

        conditions = build_task_conditions(task)

        task_directory = OUTPUT_DIRECTORY / task["task_id"]
        task_directory.mkdir(parents=True, exist_ok=True)

        # 3. Run all three experimental conditions.
        for condition_name, agent_configs in conditions.items():

            print(f"\nRunning: {condition_name}")

            try:
                output = await run_task_condition(
                    task=task,
                    condition_name=condition_name,
                    agent_configs=agent_configs,
                )

                analysis = output["analysis"]

                result_path = (
                    task_directory / f"{condition_name}.json"
                )

                with result_path.open(
                    "w",
                    encoding="utf-8",
                ) as file:
                    json.dump(
                        output,
                        file,
                        indent=4,
                        ensure_ascii=False,
                    )

                performance = analysis["agent_performance"]
                decisions = analysis["decision_analysis"]

                print(
                    f"Individual accuracy: "
                    f"{performance['individual_accuracy']:.2%}"
                )

                print(
                    f"Majority answer: "
                    f"{decisions['majority_answer']}"
                )

                print(
                    f"Majority correct: "
                    f"{decisions['majority_answer_correct']}"
                )

                all_results.append(analysis)

            except Exception as error:

                failure = {
                    "task_id": task["task_id"],
                    "condition": condition_name,
                    "error_type": type(error).__name__,
                    "error": str(error),
                }

                failed_conditions.append(failure)

                failure_path = (
                    task_directory / f"{condition_name}_failure.json"
                )

                with failure_path.open(
                    "w",
                    encoding="utf-8",
                ) as file:
                    json.dump(
                        failure,
                        file,
                        indent=4,
                    )

                print(
                    f"FAILED: {type(error).__name__}: {error}"
                )

    # 4. Aggregate results by experimental condition.
    condition_summary = {}

    condition_names = [
        "A_single_agent_full_evidence",
        "B_three_agents_identical_evidence",
        "C_three_agents_diverse_evidence",
    ]

    for condition_name in condition_names:

        reports = [
            item
            for item in all_results
            if item["condition"] == condition_name
        ]

        total_agents = sum(
            item["agent_performance"]["successful_agents"]
            for item in reports
        )

        correct_agents = sum(
            item["agent_performance"]["correct_agents"]
            for item in reports
        )

        majority_reports = (
        [
        item
        for item in reports
        if item["decision_analysis"]["majority_answer"] is not None
        ]
        if condition_name != "A_single_agent_full_evidence"
        else []
)

        correct_majority = sum(
            item["decision_analysis"]["majority_answer_correct"]
            is True
            for item in majority_reports
        )

        costs = [
            item["resource_usage"]["total_estimated_cost_usd"]
            for item in reports
        ]

        condition_summary[condition_name] = {
            "successful_tasks": len(reports),
            "failed_tasks": len(benchmark["tasks"]) - len(reports),
            "total_agent_runs": total_agents,
            "correct_agent_runs": correct_agents,
            "individual_accuracy": (
                correct_agents / total_agents
                if total_agents else None
            ),
            "valid_majority_decisions": len(majority_reports),
            "correct_majority_decisions": correct_majority,
            "majority_accuracy": (
                correct_majority / len(majority_reports)
                if majority_reports else None
            ),
            "total_estimated_cost_usd": (
                sum(costs)
                if costs and all(
                    cost is not None for cost in costs
                )
                else None
            ),
        }

    # 5. Save complete benchmark summary.
    final_output = {
        "benchmark_id": benchmark["benchmark_id"],
        "benchmark_name": benchmark["benchmark_name"],
        "model": settings.DEFAULT_MODEL,
        "total_tasks": len(benchmark["tasks"]),
        "successful_conditions": len(all_results),
        "failed_conditions": failed_conditions,
        "condition_summary": condition_summary,
        "task_results": all_results,
    }

    summary_path = OUTPUT_DIRECTORY / "final_summary.json"

    with summary_path.open("w", encoding="utf-8") as file:
        json.dump(
            final_output,
            file,
            indent=4,
            ensure_ascii=False,
        )

    # 6. Print final comparison.
    print("\n" + "=" * 70)
    print("EXPERIMENT 3.2 FINAL RESULTS")
    print("=" * 70)

    for condition, metrics in condition_summary.items():

        print(f"\n{condition}")
        print("-" * 50)

        print(
            f"Successful tasks: "
            f"{metrics['successful_tasks']}"
        )

        print(
            f"Individual accuracy: "
            f"{metrics['individual_accuracy']}"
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
            f"Estimated cost: "
            f"{metrics['total_estimated_cost_usd']}"
        )

    print(
        f"\nFailed conditions: {len(failed_conditions)}"
    )

    print(f"Results directory: {OUTPUT_DIRECTORY}")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    asyncio.run(main())
