
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.services.evidence_distributor import (
    EvidenceItem,
    AgentEvidenceConfig,
    EvidenceDistributor,
)
from app.services.multi_agent_runner import (
    SYSTEM_PROMPT,
    run_experiment_3_0,
)


# =========================================================
# PATHS AND CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parents[1]

BENCHMARK_PATH = (
    BASE_DIR
    / "data"
    / "experiment_3_3_3_conflict_benchmark.json"
)

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "experiment_3_3_results"
    / "experiment_3_3_3"
)

NUMBER_OF_REPETITIONS = 3
TEMPERATURE = 0.2

MODEL = settings.DEFAULT_MODEL


# =========================================================
# EXPERIMENTAL SYSTEM PROMPTS
# =========================================================

CONDITION_A_PROMPT = SYSTEM_PROMPT


CONDITION_B_PROMPT = SYSTEM_PROMPT + """

ADDITIONAL REASONING INSTRUCTIONS:

Before selecting an answer, explicitly compare the available
evidence items.

1. Identify the principal claim made by each evidence item.
2. Compare the reported values, metrics, sources and periods.
3. Identify where evidence agrees and where it disagrees.
4. Check whether apparent disagreements involve different
   reporting periods, definitions or scopes.
5. Explain whether the available evidence supports a reliable
   conclusion.

Do not automatically treat every difference as a contradiction.
Do not assume that one source is more reliable unless the
provided evidence supports that conclusion.

Provide a concise explanation in the required JSON response.
"""


CONDITION_C_PROMPT = SYSTEM_PROMPT + """

STRUCTURED CONFLICT-AWARE REASONING PROCEDURE:

Before selecting an answer, perform the following analysis:

STEP 1 — CLAIM IDENTIFICATION
Identify the factual claims made by each evidence item.

STEP 2 — EVIDENCE RELATIONSHIPS
Determine which claims support one another and which claims
contradict one another.

STEP 3 — SOURCE RELIABILITY
Compare source authority and reliability only when the
provided evidence gives a basis for doing so.

STEP 4 — TEMPORAL CONSISTENCY
Check whether the evidence refers to the same reporting
period. Determine whether newer evidence explicitly
supersedes older evidence.

STEP 5 — SCOPE AND DEFINITION
Check whether the evidence refers to the same metric,
population, department, geographical area or measurement
definition.

STEP 6 — CONFLICT CLASSIFICATION
Distinguish between:
- A genuine unresolved contradiction.
- A disagreement resolvable through source authority.
- A disagreement resolvable through reporting time.
- An apparent disagreement caused by scope or definition.
- Insufficient evidence due to missing information.
- Evidence that is consistent.

STEP 7 — RESOLUTION
If the disagreement can be resolved using information
explicitly provided, explain the resolution.

If the contradiction remains unresolved, do not arbitrarily
select one conflicting claim.

If evidence is insufficient, do not invent information
about missing departments, periods or measurements.

STEP 8 — FINAL DECISION
Select the answer option best supported by the available
evidence.

Do not assume that every disagreement is unresolved.
Do not assume that every conflict can be resolved.
Do not invent source hierarchies or temporal relationships.

Provide a concise explanation in the required JSON response.
"""


CONDITIONS = {
    "A_standard_reasoning": CONDITION_A_PROMPT,
    "B_explicit_evidence_comparison": CONDITION_B_PROMPT,
    "C_structured_conflict_reasoning": CONDITION_C_PROMPT,
}


# =========================================================
# JSON UTILITIES
# =========================================================

def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(data, path):
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)


# =========================================================
# SINGLE EXPERIMENTAL CALL
# =========================================================

async def run_single_condition(
    task,
    condition_name,
    system_prompt,
    repetition,
):
    task_id = task["task_id"]

    agent_id = (
        f"{task_id}-R{repetition}-{condition_name}"
    )

    # All conditions receive the same complete evidence.
    evidence_pool = [
        EvidenceItem(
            id=item["id"],
            text=item["text"],
        )
        for item in task["evidence"]
    ]

    evidence_ids = [
        item["id"]
        for item in task["evidence"]
    ]

    agent_config = AgentEvidenceConfig(
        agent_id=agent_id,
        evidence_ids=evidence_ids,
    )

    distributor = EvidenceDistributor(
        evidence_pool=evidence_pool,
        agent_configs=[agent_config],
    )

    distributed_agents = distributor.distribute()

    result = await run_experiment_3_0(
        question=task["question"],
        options=task["options"],
        distributed_agents=distributed_agents,
        model=MODEL,
        task_id=task_id,
        temperature=TEMPERATURE,
        system_prompt=system_prompt,
    )

    if len(result.agents) != 1:
        raise ValueError(
            f"Expected one agent, received {len(result.agents)}"
        )

    agent_result = result.agents[0]
    response = agent_result.response

    # Gold answer is used only by the experiment's evaluator.
    gold_answer = task["gold_answer"]

    cited_evidence_ids = sorted({
        evidence_id
        for claim in response.claims
        for evidence_id in claim.supporting_evidence_ids
    })

    return {
        "task_id": task_id,
        "category": task["category"],
        "repetition": repetition,
        "condition": condition_name,

        "agent_id": agent_id,
        "model": MODEL,
        "temperature": TEMPERATURE,

        "gold_answer": gold_answer,
        "answer": response.answer,
        "is_correct": response.answer == gold_answer,
        "confidence": response.confidence,

        "assigned_evidence_ids": sorted(
            agent_result.assigned_evidence_ids
        ),
        "cited_evidence_ids": cited_evidence_ids,

        "reasoning": response.reasoning,
        "claims": [
            claim.model_dump()
            for claim in response.claims
        ],
        "uncertainty": response.uncertainty,

        "input_tokens": agent_result.input_tokens,
        "output_tokens": agent_result.output_tokens,
        "estimated_cost": agent_result.estimated_cost,
        "latency_seconds": agent_result.latency_seconds,

        "status": "success",
        "error": None,
    }


# =========================================================
# EXPERIMENT EXECUTION
# =========================================================

async def execute_experiment(benchmark):

    all_results = []

    tasks = benchmark["tasks"]

    total_planned = (
        len(tasks)
        * len(CONDITIONS)
        * NUMBER_OF_REPETITIONS
    )

    completed = 0

    print("=" * 75)
    print("EXPERIMENT 3.3.3 - CONFLICT-AWARE REASONING")
    print("=" * 75)

    print(f"Benchmark: {benchmark['benchmark_id']}")
    print(f"Tasks: {len(tasks)}")
    print(f"Conditions: {len(CONDITIONS)}")
    print(f"Repetitions: {NUMBER_OF_REPETITIONS}")
    print(f"Planned API calls: {total_planned}")
    print(f"Model: {MODEL}")
    print(f"Temperature: {TEMPERATURE}")

    # Sequential execution makes progress and partial
    # result recovery easier to track.

    for task_index, task in enumerate(tasks, start=1):

        print("\n" + "-" * 75)
        print(
            f"TASK {task_index}/{len(tasks)}: "
            f"{task['task_id']}"
        )
        print(f"Category: {task['category']}")

        for repetition in range(
            1,
            NUMBER_OF_REPETITIONS + 1,
        ):

            for condition_name, system_prompt in CONDITIONS.items():

                completed += 1

                print(
                    f"\n[{completed}/{total_planned}] "
                    f"{condition_name} | "
                    f"Repetition {repetition}"
                )

                try:
                    result = await run_single_condition(
                        task=task,
                        condition_name=condition_name,
                        system_prompt=system_prompt,
                        repetition=repetition,
                    )

                    print(
                        f"Answer: {result['answer']} | "
                        f"Gold: {result['gold_answer']} | "
                        f"Correct: {result['is_correct']} | "
                        f"Confidence: {result['confidence']}"
                    )

                except Exception as exc:

                    result = {
                        "task_id": task["task_id"],
                        "category": task["category"],
                        "repetition": repetition,
                        "condition": condition_name,
                        "gold_answer": task["gold_answer"],
                        "status": "failed",
                        "error": str(exc),
                    }

                    print(f"FAILED: {exc}")

                all_results.append(result)

                # Save after every call.
                save_json(
                    {
                        "experiment": (
                            "Experiment 3.3.3 - "
                            "Conflict-Aware Reasoning"
                        ),
                        "benchmark_id": benchmark["benchmark_id"],
                        "updated_at": datetime.now(
                            timezone.utc
                        ).isoformat(),
                        "completed_calls": completed,
                        "planned_calls": total_planned,
                        "results": all_results,
                    },
                    OUTPUT_DIR / "interim_results.json",
                )

    return all_results


# =========================================================
# RESULT ANALYSIS
# =========================================================

def calculate_summary(results, benchmark):

    successful = [
        result
        for result in results
        if result["status"] == "success"
    ]

    failed = [
        result
        for result in results
        if result["status"] != "success"
    ]

    condition_summary = {}

    for condition_name in CONDITIONS:

        condition_results = [
            result
            for result in successful
            if result["condition"] == condition_name
        ]

        correct = sum(
            result["is_correct"]
            for result in condition_results
        )

        condition_summary[condition_name] = {
            "successful_calls": len(condition_results),
            "correct_calls": correct,
            "incorrect_calls": len(condition_results) - correct,

            "accuracy": (
                correct / len(condition_results)
                if condition_results
                else None
            ),

            "mean_confidence": (
                sum(
                    result["confidence"]
                    for result in condition_results
                ) / len(condition_results)
                if condition_results
                else None
            ),

            "mean_latency_seconds": (
                sum(
                    result["latency_seconds"]
                    for result in condition_results
                ) / len(condition_results)
                if condition_results
                else None
            ),

            "total_input_tokens": sum(
                result["input_tokens"]
                for result in condition_results
            ),

            "total_output_tokens": sum(
                result["output_tokens"]
                for result in condition_results
            ),

            "estimated_cost_usd": (
                sum(
                    result["estimated_cost"]
                    for result in condition_results
                )
                if condition_results
                and all(
                    result["estimated_cost"] is not None
                    for result in condition_results
                )
                else None
            ),
        }

    # Category-level performance.
    category_summary = {}

    categories = sorted({
        task["category"]
        for task in benchmark["tasks"]
    })

    for category in categories:

        category_summary[category] = {}

        for condition_name in CONDITIONS:

            category_results = [
                result
                for result in successful
                if (
                    result["category"] == category
                    and result["condition"] == condition_name
                )
            ]

            correct = sum(
                result["is_correct"]
                for result in category_results
            )

            category_summary[category][condition_name] = {
                "successful_calls": len(category_results),
                "correct_calls": correct,
                "accuracy": (
                    correct / len(category_results)
                    if category_results
                    else None
                ),
            }

    return {
        "experiment": (
            "Experiment 3.3.3 - Conflict-Aware Reasoning"
        ),

        "benchmark_id": benchmark["benchmark_id"],
        "benchmark_name": benchmark["benchmark_name"],

        "model": MODEL,
        "temperature": TEMPERATURE,
        "repetitions_per_task": NUMBER_OF_REPETITIONS,

        "number_of_tasks": len(benchmark["tasks"]),
        "number_of_conditions": len(CONDITIONS),

        "planned_calls": (
            len(benchmark["tasks"])
            * len(CONDITIONS)
            * NUMBER_OF_REPETITIONS
        ),

        "completed_calls": len(results),
        "successful_calls": len(successful),
        "failed_calls": len(failed),

        "condition_summary": condition_summary,
        "category_summary": category_summary,

        "failed_results": failed,
    }


# =========================================================
# MAIN
# =========================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    benchmark = load_json(BENCHMARK_PATH)

    if len(benchmark["tasks"]) != 5:
        raise ValueError(
            "Expected exactly five benchmark tasks."
        )

    results = asyncio.run(
        execute_experiment(benchmark)
    )

    summary = calculate_summary(
        results,
        benchmark,
    )

    save_json(
        {
            "experiment": (
                "Experiment 3.3.3 - "
                "Conflict-Aware Reasoning"
            ),
            "benchmark_id": benchmark["benchmark_id"],
            "results": results,
        },
        OUTPUT_DIR / "all_results.json",
    )

    save_json(
        summary,
        OUTPUT_DIR / "final_summary.json",
    )

    print("\n" + "=" * 75)
    print("EXPERIMENT 3.3.3 FINAL SUMMARY")
    print("=" * 75)

    print(f"Successful calls: {summary['successful_calls']}")
    print(f"Failed calls: {summary['failed_calls']}")

    for condition, metrics in summary["condition_summary"].items():

        print(f"\n{condition}")

        print(
            f"Accuracy: {metrics['accuracy']}"
        )

        print(
            f"Correct: {metrics['correct_calls']}/"
            f"{metrics['successful_calls']}"
        )

        print(
            f"Mean confidence: {metrics['mean_confidence']}"
        )

        print(
            f"Estimated cost: {metrics['estimated_cost_usd']}"
        )

    print("\nCATEGORY-LEVEL ACCURACY")

    print(
        json.dumps(
            summary["category_summary"],
            indent=2,
        )
    )

    print(f"\nResults: {OUTPUT_DIR / 'all_results.json'}")
    print(f"Summary: {OUTPUT_DIR / 'final_summary.json'}")


if __name__ == "__main__":
    main()
