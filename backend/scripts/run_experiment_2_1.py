
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.services.structured_claim_evaluator import (
    evaluate_structured_claim,
)


# ============================================================
# EXPERIMENT CONFIGURATION
# ============================================================

INPUT_PATH = Path("data/evaluator_reliability_cases.json")

OUTPUT_PATH = Path(
    "data/experiment_2_1_full_benchmark_results.json"
)

EXPECTED_CASE_COUNT = 19
REPETITIONS = 3

EXPECTED_CASE_IDS = {
    f"ER-{number:03d}"
    for number in range(1, 20)
}


# ============================================================
# BENCHMARK LOADING AND VALIDATION
# ============================================================

def load_benchmark():

    if not INPUT_PATH.exists():
        raise FileNotFoundError(
            f"Benchmark not found: {INPUT_PATH}"
        )

    benchmark = json.loads(
        INPUT_PATH.read_text()
    )

    cases = benchmark["test_cases"]

    if len(cases) != EXPECTED_CASE_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_CASE_COUNT} cases, "
            f"found {len(cases)}."
        )

    case_ids = [
        case["case_id"]
        for case in cases
    ]

    if len(case_ids) != len(set(case_ids)):
        raise ValueError("Duplicate case IDs detected.")

    if set(case_ids) != EXPECTED_CASE_IDS:
        raise ValueError(
            "Benchmark case IDs do not match ER-001 to ER-019."
        )

    for case in cases:

        if case["expected_verdict"] not in {
            "supported",
            "contradicted",
            "insufficient",
        }:
            raise ValueError(
                f"Invalid expected verdict: {case['case_id']}"
            )

        if not case.get("claim") or not case.get("evidence"):
            raise ValueError(
                f"Missing claim or evidence: {case['case_id']}"
            )

    return cases


# ============================================================
# RESULT SAVING
# ============================================================

def save_results(output):

    output["updated_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    OUTPUT_PATH.write_text(
        json.dumps(output, indent=2)
    )


# ============================================================
# CASE EVALUATION
# ============================================================

async def evaluate_case(case):

    evidence = [
        {
            "id": item["id"],
            "text": item["content"],
        }
        for item in case["evidence"]
    ]

    repetitions = []

    for repetition in range(1, REPETITIONS + 1):

        print(
            f"    Evaluation {repetition}/{REPETITIONS}"
        )

        try:

            result = await evaluate_structured_claim(
                claim=case["claim"],
                evidence=evidence,
            )

            assessment = result.assessment

            record = {
                "repetition": repetition,
                "status": "success",

                "evidence_assessments": [
                    item.model_dump()
                    for item in assessment.evidence_assessments
                ],

                "evidence_comparisons": [
                    item.model_dump()
                    for item in assessment.evidence_comparisons
                ],

                "conflict_status": assessment.conflict_status,
                "conflict_explanation": assessment.conflict_explanation,

                "proposed_verdict": assessment.proposed_verdict,
                "final_verdict": result.final_verdict,

                "expected_verdict": case["expected_verdict"],

                "correct": (
                    result.final_verdict
                    == case["expected_verdict"]
                ),

                "model": result.model,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "estimated_cost": result.estimated_cost,
            }

            print(
                f"      Conflict: {assessment.conflict_status}"
            )

            print(
                f"      Proposed: {assessment.proposed_verdict}"
            )

            print(
                f"      Final: {result.final_verdict}"
            )

            print(
                f"      Correct: {record['correct']}"
            )

        except Exception as error:

            record = {
                "repetition": repetition,
                "status": "failed",
                "error": str(error),
                "expected_verdict": case["expected_verdict"],
                "correct": False,
            }

            print(f"      ERROR: {error}")

        repetitions.append(record)

    successful = [
        item
        for item in repetitions
        if item["status"] == "success"
    ]

    correct = sum(
        item["correct"]
        for item in successful
    )

    verdicts = [
        item["final_verdict"]
        for item in successful
    ]

    case_result = {
        "case_id": case["case_id"],
        "category": case["category"],
        "claim": case["claim"],
        "expected_verdict": case["expected_verdict"],

        "total_repetitions": REPETITIONS,
        "successful_evaluations": len(successful),
        "failed_evaluations": REPETITIONS - len(successful),

        "correct_evaluations": correct,

        "accuracy": (
            correct / len(successful)
            if successful else None
        ),

        "verdict_agreement": (
            len(set(verdicts)) == 1
            if successful else None
        ),

        "verdict_sequence": verdicts,

        "repetitions": repetitions,
    }

    return case_result


# ============================================================
# EXPERIMENT SUMMARY
# ============================================================

def calculate_summary(case_results):

    all_evaluations = [
        repetition
        for case in case_results
        for repetition in case["repetitions"]
    ]

    successful = [
        item
        for item in all_evaluations
        if item["status"] == "success"
    ]

    correct = sum(
        item["correct"]
        for item in successful
    )

    total_input_tokens = sum(
        item.get("input_tokens", 0)
        for item in successful
    )

    total_output_tokens = sum(
        item.get("output_tokens", 0)
        for item in successful
    )

    known_costs = [
        item["estimated_cost"]
        for item in successful
        if item.get("estimated_cost") is not None
    ]

    conflict_detected = sum(
        item["conflict_status"] != "absent"
        for item in successful
    )

    unresolved_conflicts = sum(
        item["conflict_status"] == "present_and_unresolved"
        for item in successful
    )

    conflict_cases = [
        item
        for item in successful
        if item["conflict_status"] != "absent"
    ]

    proposed_verdict_correct = sum(
        item["proposed_verdict"] == item["expected_verdict"]
        for item in successful
    )

    final_verdict_correct = sum(
        item["final_verdict"] == item["expected_verdict"]
        for item in successful
    )

    category_metrics = {}

    categories = sorted({
        case["category"]
        for case in case_results
    })

    for category in categories:

        category_cases = [
            case
            for case in case_results
            if case["category"] == category
        ]

        category_evaluations = [
            repetition
            for case in category_cases
            for repetition in case["repetitions"]
            if repetition["status"] == "success"
        ]

        category_correct = sum(
            item["correct"]
            for item in category_evaluations
        )

        category_metrics[category] = {
            "cases": len(category_cases),
            "successful_evaluations": len(category_evaluations),
            "correct_evaluations": category_correct,
            "accuracy": (
                category_correct / len(category_evaluations)
                if category_evaluations else None
            ),
        }

    return {
        "total_cases": len(case_results),
        "total_evaluations": len(all_evaluations),

        "successful_evaluations": len(successful),
        "failed_evaluations": (
            len(all_evaluations) - len(successful)
        ),

        "correct_evaluations": correct,

        "overall_accuracy": (
            correct / len(successful)
            if successful else None
        ),

        "perfectly_accurate_cases": sum(
            case["accuracy"] == 1.0
            for case in case_results
            if case["accuracy"] is not None
        ),

        "perfectly_agreeing_cases": sum(
            case["verdict_agreement"] is True
            for case in case_results
        ),

        "conflict_detected_evaluations": conflict_detected,
        "unresolved_conflict_evaluations": unresolved_conflicts,

        "conflict_case_proposed_verdict_accuracy": (
            sum(
                item["proposed_verdict"]
                == item["expected_verdict"]
                for item in conflict_cases
            ) / len(conflict_cases)
            if conflict_cases else None
        ),

        "proposed_verdict_accuracy": (
            proposed_verdict_correct / len(successful)
            if successful else None
        ),

        "final_verdict_accuracy": (
            final_verdict_correct / len(successful)
            if successful else None
        ),

        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,

        "total_estimated_cost": (
            sum(known_costs)
            if len(known_costs) == len(successful)
            else None
        ),

        "category_metrics": category_metrics,
    }


# ============================================================
# MAIN EXPERIMENT
# ============================================================

async def main():

    cases = load_benchmark()

    output = {
        "experiment": (
            "Experiment 2.1 - Structured Full Benchmark Evaluation"
        ),

        "description": (
            "Full evaluation of the structured evidence evaluator "
            "across 19 evidence-grounding benchmark cases, "
            "with three repetitions per case."
        ),

        "model": settings.DEFAULT_MODEL,
        "temperature": 0,

        "benchmark": str(INPUT_PATH),
        "expected_case_count": EXPECTED_CASE_COUNT,
        "repetitions_per_case": REPETITIONS,

        "started_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "case_results": [],
    }

    print("\n" + "=" * 70)
    print("EXPERIMENT 2.1 - STRUCTURED FULL BENCHMARK EVALUATION")
    print("=" * 70)

    print(f"Cases: {len(cases)}")
    print(f"Repetitions per case: {REPETITIONS}")
    print(f"Total planned evaluations: {len(cases) * REPETITIONS}")
    print(f"Model: {settings.DEFAULT_MODEL}")

    for index, case in enumerate(cases, start=1):

        print("\n" + "-" * 65)
        print(
            f"CASE {index}/{len(cases)}: {case['case_id']}"
        )
        print(f"Category: {case['category']}")
        print(f"Claim: {case['claim']}")
        print(f"Expected: {case['expected_verdict']}")

        case_result = await evaluate_case(case)

        output["case_results"].append(case_result)

        # Save after each completed case.
        output["summary"] = calculate_summary(
            output["case_results"]
        )

        save_results(output)

        print(
            f"Case accuracy: {case_result['accuracy']}"
        )

        print(
            f"Case agreement: {case_result['verdict_agreement']}"
        )

    # --------------------------------------------------------
    # Final summary
    # --------------------------------------------------------

    output["summary"] = calculate_summary(
        output["case_results"]
    )

    output["completed_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    save_results(output)

    summary = output["summary"]

    print("\n" + "=" * 70)
    print("EXPERIMENT 2.1 COMPLETED")
    print("=" * 70)

    print(
        f"Cases: {summary['total_cases']}"
    )

    print(
        f"Successful evaluations: "
        f"{summary['successful_evaluations']}/"
        f"{summary['total_evaluations']}"
    )

    print(
        f"Failed evaluations: "
        f"{summary['failed_evaluations']}"
    )

    print(
        f"Overall accuracy: "
        f"{summary['overall_accuracy']}"
    )

    print(
        f"Perfectly accurate cases: "
        f"{summary['perfectly_accurate_cases']}/"
        f"{summary['total_cases']}"
    )

    print(
        f"Perfectly agreeing cases: "
        f"{summary['perfectly_agreeing_cases']}/"
        f"{summary['total_cases']}"
    )

    print(
        f"Conflict detected: "
        f"{summary['conflict_detected_evaluations']}"
    )

    print(
        f"Unresolved conflicts: "
        f"{summary['unresolved_conflict_evaluations']}"
    )

    print(
        f"Proposed verdict accuracy: "
        f"{summary['proposed_verdict_accuracy']}"
    )

    print(
        f"Final verdict accuracy: "
        f"{summary['final_verdict_accuracy']}"
    )

    print(
        f"Input tokens: "
        f"{summary['total_input_tokens']}"
    )

    print(
        f"Output tokens: "
        f"{summary['total_output_tokens']}"
    )

    print(
        f"Estimated cost: "
        f"{summary['total_estimated_cost']}"
    )

    print("\nCATEGORY METRICS")

    for category, metrics in summary["category_metrics"].items():

        print(
            f"{category}: "
            f"{metrics['correct_evaluations']}/"
            f"{metrics['successful_evaluations']} "
            f"({metrics['accuracy']})"
        )

    print(f"\nResults saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
