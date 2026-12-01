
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
from app.services.multi_agent_runner import run_experiment_3_0


BASE_DIR = Path(__file__).resolve().parents[1]

RESULTS_DIR = BASE_DIR / "data" / "experiment_3_3_results"

MANIFEST_PATH = (
    RESULTS_DIR / "experiment_3_3_2_failure_manifest.json"
)

OUTPUT_DIR = RESULTS_DIR / "experiment_3_3_2"

NUMBER_OF_REPETITIONS = 3
TEMPERATURE = 0.2

CONDITIONS = {
    "A_original_evidence": "original_evidence",
    "B_restored_full_evidence": "restored_evidence",
}


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(data, path):
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)


async def run_single_condition(case, condition_name, evidence_field, repetition):
    case_id = case["case_id"]

    agent_id = f"{case_id}-R{repetition}-{condition_name}"

    evidence_data = case[evidence_field]

    evidence_pool = [
        EvidenceItem(
            id=item["id"],
            text=item["text"]
        )
        for item in evidence_data
    ]

    evidence_ids = [
        item["id"]
        for item in evidence_data
    ]

    agent_config = AgentEvidenceConfig(
        agent_id=agent_id,
        evidence_ids=evidence_ids
    )

    distributor = EvidenceDistributor(
        evidence_pool=evidence_pool,
        agent_configs=[agent_config]
    )

    distributed_agents = distributor.distribute()

    result = await run_experiment_3_0(
        question=case["question"],
        options=case["options"],
        distributed_agents=distributed_agents,
        model=settings.DEFAULT_MODEL,
        task_id=case["task_id"],
        temperature=TEMPERATURE,
    )

    if len(result.agents) != 1:
        raise ValueError(
            f"Expected one agent, received {len(result.agents)}"
        )

    agent_result = result.agents[0]
    response = agent_result.response

    gold_answer = case["gold_answer"]

    cited_evidence_ids = sorted({
        evidence_id
        for claim in response.claims
        for evidence_id in claim.supporting_evidence_ids
    })

    return {
        "case_id": case_id,
        "task_id": case["task_id"],
        "category": case["category"],
        "trial_number": case["trial_number"],
        "repetition": repetition,
        "condition": condition_name,

        "agent_id": agent_id,
        "model": settings.DEFAULT_MODEL,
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
        "uncertainty": response.uncertainty,

        "input_tokens": agent_result.input_tokens,
        "output_tokens": agent_result.output_tokens,
        "estimated_cost": agent_result.estimated_cost,
        "latency_seconds": agent_result.latency_seconds,

        "status": "success",
        "error": None,
    }


async def execute_experiment(manifest):
    all_results = []

    cases = manifest["cases"]

    total_planned = (
        len(cases)
        * len(CONDITIONS)
        * NUMBER_OF_REPETITIONS
    )

    completed = 0

    print("=" * 70)
    print("EXPERIMENT 3.3.2 - COUNTERFACTUAL EVIDENCE RESTORATION")
    print("=" * 70)

    print(f"Failure cases: {len(cases)}")
    print(f"Repetitions: {NUMBER_OF_REPETITIONS}")
    print(f"Planned API calls: {total_planned}")
    print(f"Model: {settings.DEFAULT_MODEL}")
    print(f"Temperature: {TEMPERATURE}")

    for case_index, case in enumerate(cases, start=1):

        print("\n" + "-" * 70)
        print(
            f"CASE {case_index}/{len(cases)}: "
            f"{case['case_id']}"
        )
        print(f"Category: {case['category']}")
        print(f"Original answer: {case['original_answer']}")
        print(f"Gold answer: {case['gold_answer']}")
        print(
            "Restored evidence:",
            case["missing_evidence_ids"]
        )

        for repetition in range(1, NUMBER_OF_REPETITIONS + 1):

            for condition_name, evidence_field in CONDITIONS.items():

                completed += 1

                print(
                    f"\n[{completed}/{total_planned}] "
                    f"{condition_name} | "
                    f"Repetition {repetition}"
                )

                try:
                    result = await run_single_condition(
                        case=case,
                        condition_name=condition_name,
                        evidence_field=evidence_field,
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
                        "case_id": case["case_id"],
                        "task_id": case["task_id"],
                        "category": case["category"],
                        "trial_number": case["trial_number"],
                        "repetition": repetition,
                        "condition": condition_name,
                        "gold_answer": case["gold_answer"],
                        "status": "failed",
                        "error": str(exc),
                    }

                    print(f"FAILED: {exc}")

                all_results.append(result)

                # Save after each call to protect completed results.
                save_json(
                    {
                        "experiment": (
                            "Experiment 3.3.2 - "
                            "Counterfactual Evidence Restoration"
                        ),
                        "updated_at": datetime.now(
                            timezone.utc
                        ).isoformat(),
                        "results": all_results,
                    },
                    OUTPUT_DIR / "interim_results.json",
                )

    return all_results


def calculate_summary(results, manifest):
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
                if condition_results else None
            ),
            "mean_confidence": (
                sum(r["confidence"] for r in condition_results)
                / len(condition_results)
                if condition_results else None
            ),
            "total_input_tokens": sum(
                r["input_tokens"] for r in condition_results
            ),
            "total_output_tokens": sum(
                r["output_tokens"] for r in condition_results
            ),
            "estimated_cost_usd": (
                sum(r["estimated_cost"] for r in condition_results)
                if all(
                    r["estimated_cost"] is not None
                    for r in condition_results
                )
                and condition_results
                else None
            ),
        }

    # Pair original and restored calls using case ID and repetition.
    paired_results = {}

    for result in successful:
        key = (
            result["case_id"],
            result["repetition"]
        )

        paired_results.setdefault(key, {})[
            result["condition"]
        ] = result

    transitions = {
        "incorrect_to_correct": 0,
        "incorrect_to_incorrect": 0,
        "correct_to_incorrect": 0,
        "correct_to_correct": 0,
    }

    confidence_changes = []
    answer_changes = 0
    complete_pairs = 0

    for pair in paired_results.values():

        original = pair.get("A_original_evidence")
        restored = pair.get("B_restored_full_evidence")

        if not original or not restored:
            continue

        complete_pairs += 1

        original_correct = original["is_correct"]
        restored_correct = restored["is_correct"]

        if not original_correct and restored_correct:
            transitions["incorrect_to_correct"] += 1

        elif not original_correct and not restored_correct:
            transitions["incorrect_to_incorrect"] += 1

        elif original_correct and not restored_correct:
            transitions["correct_to_incorrect"] += 1

        else:
            transitions["correct_to_correct"] += 1

        if original["answer"] != restored["answer"]:
            answer_changes += 1

        confidence_changes.append(
            restored["confidence"] - original["confidence"]
        )

    restored_recovery_rate = (
        transitions["incorrect_to_correct"]
        / (
            transitions["incorrect_to_correct"]
            + transitions["incorrect_to_incorrect"]
        )
        if (
            transitions["incorrect_to_correct"]
            + transitions["incorrect_to_incorrect"]
        ) else None
    )

    return {
        "experiment": (
            "Experiment 3.3.2 - Counterfactual Evidence Restoration"
        ),
        "benchmark_id": manifest["benchmark_id"],
        "failure_cases": len(manifest["cases"]),
        "planned_calls": manifest["planned_api_calls"],
        "completed_calls": len(results),
        "successful_calls": len(successful),
        "failed_calls": len(failed),

        "condition_summary": condition_summary,

        "paired_analysis": {
            "complete_pairs": complete_pairs,
            "answer_changes": answer_changes,
            "transitions": transitions,
            "restoration_recovery_rate": restored_recovery_rate,
            "mean_confidence_change": (
                sum(confidence_changes) / len(confidence_changes)
                if confidence_changes else None
            ),
        },

        "failed_results": failed,
    }


def main():
    manifest = load_json(MANIFEST_PATH)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    results = asyncio.run(
        execute_experiment(manifest)
    )

    summary = calculate_summary(results, manifest)

    save_json(
        {
            "experiment": (
                "Experiment 3.3.2 - "
                "Counterfactual Evidence Restoration"
            ),
            "results": results,
        },
        OUTPUT_DIR / "all_results.json",
    )

    save_json(
        summary,
        OUTPUT_DIR / "final_summary.json",
    )

    print("\n" + "=" * 70)
    print("EXPERIMENT 3.3.2 FINAL SUMMARY")
    print("=" * 70)

    print(f"Successful calls: {summary['successful_calls']}")
    print(f"Failed calls: {summary['failed_calls']}")

    for condition, metrics in summary["condition_summary"].items():
        print(f"\n{condition}")
        print(f"Accuracy: {metrics['accuracy']}")
        print(
            f"Correct: {metrics['correct_calls']}/"
            f"{metrics['successful_calls']}"
        )
        print(f"Mean confidence: {metrics['mean_confidence']}")
        print(f"Estimated cost: {metrics['estimated_cost_usd']}")

    print("\nPAIRED ANALYSIS")
    print(
        json.dumps(
            summary["paired_analysis"],
            indent=2
        )
    )

    print(f"\nResults: {OUTPUT_DIR / 'all_results.json'}")
    print(f"Summary: {OUTPUT_DIR / 'final_summary.json'}")


if __name__ == "__main__":
    main()
