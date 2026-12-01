
import asyncio
import json
from pathlib import Path
from datetime import datetime, timezone

from app.config import settings

from app.services.evidence_distributor import (
    EvidenceItem,
    EvidenceDistributor,
)

from app.services.benchmark_validator import (
    validate_benchmark_file,
)

from app.services.benchmark_evidence_allocator import (
    build_task_conditions,
)

from app.services.multi_agent_runner import (
    run_experiment_3_0,
)

from app.services.multi_agent_analyzer import (
    analyze_multi_agent_result,
)


# ---------------------------------------------------------
# EXPERIMENT CONFIGURATION
# ---------------------------------------------------------

BENCHMARK_PATH = Path(
    "data/experiment_3_2_benchmark.json"
)

OUTPUT_DIRECTORY = Path(
    "data/experiment_3_3_results"
)

NUMBER_OF_TRIALS = 5

TEMPERATURE = 0.2

CONDITION_NAMES = [
    "A_single_agent_full_evidence",
    "B_three_agents_identical_evidence",
    "C_three_agents_diverse_evidence",
]


# ---------------------------------------------------------
# TASK-CONDITION EXECUTION
# ---------------------------------------------------------

async def run_task_condition(
    task: dict,
    condition_name: str,
    agent_configs: list,
    trial_number: int,
):
    """
    Execute one task, condition and trial.

    Gold answer is accessed only after agent execution.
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
        temperature=TEMPERATURE,
    )

    result_data = result.model_dump(mode="json")

    # Evaluation occurs after agent execution.
    report = analyze_multi_agent_result(
        result_data=result_data,
        total_evidence_ids=[
            item["id"]
            for item in task["evidence"]
        ],
        reference_answer=task["gold_answer"],
    )

    report["condition"] = condition_name
    report["category"] = task["category"]
    report["benchmark_id"] = "CIL-MTB-001"
    report["trial_number"] = trial_number
    report["model"] = settings.DEFAULT_MODEL
    report["temperature"] = TEMPERATURE

    return {
        "experiment_result": result_data,
        "analysis": report,
    }


# ---------------------------------------------------------
# CONDITION METRICS
# ---------------------------------------------------------

def calculate_condition_summary(
    reports: list,
    total_tasks: int,
):
    """Aggregate individual and collective metrics."""

    total_agents = sum(
        item["agent_performance"]["successful_agents"]
        for item in reports
    )

    correct_agents = sum(
        item["agent_performance"]["correct_agents"]
        for item in reports
    )

    majority_reports = [
        item
        for item in reports
        if item["decision_analysis"]["majority_answer"]
        is not None
    ]

    correct_majority = sum(
        item["decision_analysis"]["majority_answer_correct"]
        is True
        for item in majority_reports
    )

    costs = [
        item["resource_usage"]["total_estimated_cost_usd"]
        for item in reports
    ]

    valid_costs = [
        cost
        for cost in costs
        if cost is not None
    ]

    return {
        "successful_task_trials": len(reports),

        "expected_task_trials": (
            total_tasks * NUMBER_OF_TRIALS
        ),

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
            sum(valid_costs)
            if len(valid_costs) == len(costs)
            else None
        ),

        "cost_records_available": len(valid_costs),
    }


# ---------------------------------------------------------
# CATEGORY-LEVEL ANALYSIS
# ---------------------------------------------------------

def calculate_category_summary(
    reports: list,
    categories: list,
):
    """Calculate performance for each reasoning category."""

    category_summary = {}

    for condition_name in CONDITION_NAMES:

        category_summary[condition_name] = {}

        for category in categories:

            category_reports = [
                item
                for item in reports
                if item["condition"] == condition_name
                and item["category"] == category
            ]

            total_agents = sum(
                item["agent_performance"]["successful_agents"]
                for item in category_reports
            )

            correct_agents = sum(
                item["agent_performance"]["correct_agents"]
                for item in category_reports
            )

            majority_reports = [
                item
                for item in category_reports
                if item["decision_analysis"]["majority_answer"]
                is not None
            ]

            correct_majority = sum(
                item["decision_analysis"]["majority_answer_correct"]
                is True
                for item in majority_reports
            )

            category_summary[condition_name][category] = {
                "task_trials": len(category_reports),

                "total_agent_runs": total_agents,

                "correct_agent_runs": correct_agents,

                "individual_accuracy": (
                    correct_agents / total_agents
                    if total_agents else None
                ),

                "valid_majority_decisions": len(majority_reports),

                "majority_accuracy": (
                    correct_majority / len(majority_reports)
                    if majority_reports else None
                ),
            }

    return category_summary


# ---------------------------------------------------------
# MAIN EXPERIMENT
# ---------------------------------------------------------

async def main():

    print("=" * 70)
    print(
        "EXPERIMENT 3.3 - ROBUSTNESS AND ALLOCATION SENSITIVITY"
    )
    print("=" * 70)

    # 1. Validate benchmark.
    validation = validate_benchmark_file(
        str(BENCHMARK_PATH)
    )

    print("\nBenchmark validation:")
    print(json.dumps(validation, indent=2))

    with BENCHMARK_PATH.open(
        "r",
        encoding="utf-8",
    ) as file:
        benchmark = json.load(file)

    OUTPUT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    all_reports = []
    failed_conditions = []

    # 2. Execute repeated trials.
    for trial_number in range(
        1,
        NUMBER_OF_TRIALS + 1,
    ):

        trial_directory = (
            OUTPUT_DIRECTORY
            / f"trial_{trial_number}"
        )

        trial_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        print("\n" + "=" * 70)
        print(
            f"TRIAL {trial_number}/{NUMBER_OF_TRIALS}"
        )
        print("=" * 70)

        for task_index, task in enumerate(
            benchmark["tasks"],
            start=1,
        ):

            print(
                f"\nTASK {task_index}/"
                f"{len(benchmark['tasks'])}: "
                f"{task['task_id']} "
                f"({task['category']})"
            )

            conditions = build_task_conditions(
                task=task,
                trial_number=trial_number,
            )

            for condition_name in CONDITION_NAMES:

                agent_configs = conditions[condition_name]

                print(f"\nRunning: {condition_name}")

                try:
                    output = await run_task_condition(
                        task=task,
                        condition_name=condition_name,
                        agent_configs=agent_configs,
                        trial_number=trial_number,
                    )

                    analysis = output["analysis"]

                    result_path = (
                        trial_directory
                        / task["task_id"]
                        / f"{condition_name}.json"
                    )

                    result_path.parent.mkdir(
                        parents=True,
                        exist_ok=True,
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
                        "Individual accuracy: "
                        f"{performance['individual_accuracy']:.2%}"
                    )

                    print(
                        "Majority answer: "
                        f"{decisions['majority_answer']}"
                    )

                    print(
                        "Majority correct: "
                        f"{decisions['majority_answer_correct']}"
                    )

                    all_reports.append(analysis)

                except Exception as error:

                    failure = {
                        "trial_number": trial_number,
                        "task_id": task["task_id"],
                        "category": task["category"],
                        "condition": condition_name,
                        "error_type": type(error).__name__,
                        "error": str(error),
                    }

                    failed_conditions.append(failure)

                    failure_path = (
                        trial_directory
                        / task["task_id"]
                        / f"{condition_name}_failure.json"
                    )

                    failure_path.parent.mkdir(
                        parents=True,
                        exist_ok=True,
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

    # 3. Aggregate overall condition metrics.
    condition_summary = {}

    for condition_name in CONDITION_NAMES:

        reports = [
            item
            for item in all_reports
            if item["condition"] == condition_name
        ]

        condition_summary[condition_name] = (
            calculate_condition_summary(
                reports=reports,
                total_tasks=len(benchmark["tasks"]),
            )
        )

    # 4. Category-level metrics.
    categories = sorted({
        task["category"]
        for task in benchmark["tasks"]
    })

    category_summary = calculate_category_summary(
        reports=all_reports,
        categories=categories,
    )

    # 5. Construct final output.
    expected_conditions = (
        len(benchmark["tasks"])
        * NUMBER_OF_TRIALS
        * len(CONDITION_NAMES)
    )

    final_output = {
        "experiment_name": (
            "Experiment 3.3 - Robustness and Allocation Sensitivity"
        ),

        "benchmark_id": benchmark["benchmark_id"],

        "benchmark_name": benchmark["benchmark_name"],

        "model": settings.DEFAULT_MODEL,

        "temperature": TEMPERATURE,

        "number_of_trials": NUMBER_OF_TRIALS,

        "total_tasks": len(benchmark["tasks"]),

        "expected_task_conditions": expected_conditions,

        "successful_task_conditions": len(all_reports),

        "failed_conditions": failed_conditions,

        "condition_summary": condition_summary,

        "category_summary": category_summary,

        "task_results": all_reports,

        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
    }

    summary_path = (
        OUTPUT_DIRECTORY / "final_summary.json"
    )

    with summary_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            final_output,
            file,
            indent=4,
            ensure_ascii=False,
        )

    # 6. Print final comparison.
    print("\n" + "=" * 70)
    print("EXPERIMENT 3.3 FINAL RESULTS")
    print("=" * 70)

    for condition_name, metrics in condition_summary.items():

        print(f"\n{condition_name}")
        print("-" * 50)

        print(
            f"Successful task trials: "
            f"{metrics['successful_task_trials']}"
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
        f"\nSuccessful conditions: {len(all_reports)}"
    )

    print(
        f"Failed conditions: {len(failed_conditions)}"
    )

    print(f"Results directory: {OUTPUT_DIRECTORY}")

    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    asyncio.run(main())
