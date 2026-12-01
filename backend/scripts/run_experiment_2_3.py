
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from collections import defaultdict

from app.config import settings
from app.services.structured_claim_evaluator import (
    evaluate_structured_claim,
)


# ============================================================
# EXPERIMENT CONFIGURATION
# ============================================================

INPUT_PATH = Path("data/evaluator_reliability_cases.json")

OUTPUT_PATH = Path(
    "data/experiment_2_3_full_benchmark_validation.json"
)

EXPECTED_CASE_COUNT = 19
REPETITIONS = 3

EXPECTED_CASE_IDS = {
    f"ER-{number:03d}"
    for number in range(1, 20)
}

EXPERIMENT_NAME = (
    "Experiment 2.3 - Full Benchmark Regression Validation"
)


# ============================================================
# BENCHMARK LOADING AND VALIDATION
# ============================================================

def load_benchmark():

    if not INPUT_PATH.exists():
        raise FileNotFoundError(
            f"Benchmark not found: {INPUT_PATH}"
        )

    benchmark = json.loads(
        INPUT_PATH.read_text(encoding="utf-8")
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

        evidence_ids = [
            item["id"]
            for item in case["evidence"]
        ]

        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError(
                f"Duplicate evidence IDs: {case['case_id']}"
            )

    return cases


# ============================================================
# RESULT SAVING
# ============================================================

def save_results(output):

    output["updated_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_PATH.write_text(
        json.dumps(output, indent=4),
        encoding="utf-8",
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

    expected_verdict = case["expected_verdict"]

    print("\n" + "=" * 65)
    print(f"CASE: {case['case_id']}")
    print(f"CLAIM: {case['claim']}")
    print(f"EXPECTED: {expected_verdict}")
    print("=" * 65)

    for repetition in range(1, REPETITIONS + 1):

        print(
            f"\n    Evaluation {repetition}/{REPETITIONS}"
        )

        try:

            result = await evaluate_structured_claim(
                claim=case["claim"],
                evidence=evidence,
                model=settings.DEFAULT_MODEL,
            )

            assessment = result.assessment

            proposed_verdict = assessment.proposed_verdict
            final_verdict = result.final_verdict

            proposed_correct = (
                proposed_verdict == expected_verdict
            )

            final_correct = (
                final_verdict == expected_verdict
            )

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

                "proposed_verdict": proposed_verdict,
                "final_verdict": final_verdict,

                "expected_verdict": expected_verdict,

                "proposed_verdict_correct": proposed_correct,
                "final_verdict_correct": final_correct,

                "safeguard_changed_verdict": (
                    proposed_verdict != final_verdict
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
                f"      Proposed: {proposed_verdict}"
            )

            print(
                f"      Final: {final_verdict}"
            )

            print(
                f"      Proposed correct: {proposed_correct}"
            )

            print(
                f"      Final correct: {final_correct}"
            )

            print(
                f"      Safeguard changed verdict: "
                f"{record['safeguard_changed_verdict']}"
            )

        except Exception as error:

            record = {
                "repetition": repetition,
                "status": "failed",
                "error": str(error),
                "expected_verdict": expected_verdict,
                "proposed_verdict": None,
                "final_verdict": None,
                "proposed_verdict_correct": False,
                "final_verdict_correct": False,
                "safeguard_changed_verdict": False,
            }

            print(f"      ERROR: {error}")

        repetitions.append(record)

    successful = [
        item
        for item in repetitions
        if item["status"] == "success"
    ]

    correct = sum(
        item["final_verdict_correct"]
        for item in successful
    )

    proposed_correct = sum(
        item["proposed_verdict_correct"]
        for item in successful
    )

    verdicts = [
        item["final_verdict"]
        for item in successful
    ]

    agreement = (
        len(set(verdicts)) == 1
        if verdicts
        else None
    )

    return {
        "case_id": case["case_id"],
        "category": case["category"],
        "claim": case["claim"],
        "expected_verdict": expected_verdict,

        "total_repetitions": REPETITIONS,
        "successful_evaluations": len(successful),
        "failed_evaluations": REPETITIONS - len(successful),

        "proposed_correct_evaluations": proposed_correct,
        "final_correct_evaluations": correct,

        "proposed_accuracy": (
            proposed_correct / len(successful)
            if successful else None
        ),

        "final_accuracy": (
            correct / len(successful)
            if successful else None
        ),

        "verdict_agreement": agreement,
        "verdict_sequence": verdicts,

        "repetitions": repetitions,
    }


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

    total_evaluations = len(all_evaluations)
    successful_count = len(successful)
    failed_count = total_evaluations - successful_count

    proposed_correct = sum(
        item["proposed_verdict_correct"]
        for item in successful
    )

    final_correct = sum(
        item["final_verdict_correct"]
        for item in successful
    )

    safeguard_changes = sum(
        item["safeguard_changed_verdict"]
        for item in successful
    )

    input_tokens = sum(
        item.get("input_tokens", 0)
        for item in successful
    )

    output_tokens = sum(
        item.get("output_tokens", 0)
        for item in successful
    )

    known_costs = [
        item["estimated_cost"]
        for item in successful
        if item.get("estimated_cost") is not None
    ]

    total_cost = (
        sum(known_costs)
        if known_costs
        else None
    )

    perfectly_accurate_cases = sum(
        case["final_accuracy"] == 1.0
        for case in case_results
        if case["final_accuracy"] is not None
    )

    perfectly_agreeing_cases = sum(
        case["verdict_agreement"] is True
        for case in case_results
    )

    # --------------------------------------------------------
    # Category-level metrics
    # --------------------------------------------------------

    category_groups = defaultdict(list)

    for case in case_results:
        category_groups[case["category"]].append(case)

    category_metrics = {}

    for category, cases in category_groups.items():

        evaluations = [
            repetition
            for case in cases
            for repetition in case["repetitions"]
            if repetition["status"] == "success"
        ]

        category_proposed_correct = sum(
            item["proposed_verdict_correct"]
            for item in evaluations
        )

        category_final_correct = sum(
            item["final_verdict_correct"]
            for item in evaluations
        )

        category_metrics[category] = {
            "cases": len(cases),
            "successful_evaluations": len(evaluations),

            "proposed_correct": category_proposed_correct,
            "final_correct": category_final_correct,

            "proposed_accuracy": (
                category_proposed_correct / len(evaluations)
                if evaluations else None
            ),

            "final_accuracy": (
                category_final_correct / len(evaluations)
                if evaluations else None
            ),
        }

    return {
        "total_cases": len(case_results),
        "planned_evaluations": total_evaluations,
        "successful_evaluations": successful_count,
        "failed_evaluations": failed_count,

        "proposed_correct_evaluations": proposed_correct,
        "final_correct_evaluations": final_correct,

        "proposed_verdict_accuracy": (
            proposed_correct / successful_count
            if successful_count else None
        ),

        "final_verdict_accuracy": (
            final_correct / successful_count
            if successful_count else None
        ),

        "end_to_end_final_accuracy": (
            final_correct / total_evaluations
            if total_evaluations else None
        ),

        "perfectly_accurate_cases": perfectly_accurate_cases,
        "perfectly_agreeing_cases": perfectly_agreeing_cases,

        "safeguard_changed_verdict_count": safeguard_changes,

        "total_input_tokens": input_tokens,
        "total_output_tokens": output_tokens,
        "total_estimated_cost": total_cost,

        "category_metrics": category_metrics,
    }


# ============================================================
# MAIN EXPERIMENT
# ============================================================

async def main():

    cases = load_benchmark()

    print("\n" + "=" * 65)
    print(EXPERIMENT_NAME.upper())
    print("=" * 65)

    print(f"Cases: {len(cases)}")
    print(f"Repetitions per case: {REPETITIONS}")
    print(f"Planned evaluations: {len(cases) * REPETITIONS}")
    print(f"Model: {settings.DEFAULT_MODEL}")

    output = {
        "experiment": EXPERIMENT_NAME,

        "description": (
            "Full 19-case benchmark regression validation "
            "of the refined structured evidence evaluator. "
            "Measures proposed-verdict accuracy, final-verdict "
            "accuracy, repeatability, category performance, "
            "token usage and estimated cost."
        ),

        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "model": settings.DEFAULT_MODEL,
        "temperature": 0,

        "benchmark": str(INPUT_PATH),
        "repetitions_per_case": REPETITIONS,

        "planned_evaluations": len(cases) * REPETITIONS,
        "completed_cases": 0,

        "case_results": [],
        "summary": {},
    }

    # Save initial experiment metadata.
    save_results(output)

    # --------------------------------------------------------
    # Evaluate every benchmark case
    # --------------------------------------------------------

    for index, case in enumerate(cases, start=1):

        print(
            f"\n\nBENCHMARK PROGRESS: {index}/{len(cases)}"
        )

        case_result = await evaluate_case(case)

        output["case_results"].append(case_result)

        output["completed_cases"] += 1

        # Save progress after each completed case.
        output["summary"] = calculate_summary(
            output["case_results"]
        )

        save_results(output)

    # --------------------------------------------------------
    # Final summary
    # --------------------------------------------------------

    output["summary"] = calculate_summary(
        output["case_results"]
    )

    output["completed_at_utc"] = datetime.now(
        timezone.utc
    ).isoformat()

    save_results(output)

    summary = output["summary"]

    print("\n" + "=" * 65)
    print("EXPERIMENT 2.3 COMPLETED")
    print("=" * 65)

    print(f"Total cases: {summary['total_cases']}")
    print(
        f"Successful evaluations: "
        f"{summary['successful_evaluations']}"
    )
    print(
        f"Failed evaluations: "
        f"{summary['failed_evaluations']}"
    )

    if summary["proposed_verdict_accuracy"] is not None:
        print(
            f"Proposed-verdict accuracy: "
            f"{summary['proposed_verdict_accuracy'] * 100:.2f}%"
        )

    if summary["final_verdict_accuracy"] is not None:
        print(
            f"Final-verdict accuracy: "
            f"{summary['final_verdict_accuracy'] * 100:.2f}%"
        )

    if summary["end_to_end_final_accuracy"] is not None:
        print(
            f"End-to-end accuracy: "
            f"{summary['end_to_end_final_accuracy'] * 100:.2f}%"
        )

    print(
        f"Perfectly accurate cases: "
        f"{summary['perfectly_accurate_cases']}/{len(cases)}"
    )

    print(
        f"Perfectly agreeing cases: "
        f"{summary['perfectly_agreeing_cases']}/{len(cases)}"
    )

    print(
        f"Safeguard changed verdicts: "
        f"{summary['safeguard_changed_verdict_count']}"
    )

    print(
        f"Input tokens: {summary['total_input_tokens']}"
    )

    print(
        f"Output tokens: {summary['total_output_tokens']}"
    )

    if summary["total_estimated_cost"] is not None:
        print(
            f"Estimated cost: "
            f"${summary['total_estimated_cost']:.8f}"
        )

    print("\nCATEGORY PERFORMANCE")

    for category, metrics in summary["category_metrics"].items():

        accuracy = metrics["final_accuracy"]

        accuracy_text = (
            f"{accuracy * 100:.2f}%"
            if accuracy is not None
            else "N/A"
        )

        print(
            f"{category}: "
            f"{metrics['final_correct']}/"
            f"{metrics['successful_evaluations']} "
            f"({accuracy_text})"
        )

    print(f"\nResults saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
