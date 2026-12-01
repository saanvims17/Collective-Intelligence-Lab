
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.services.structured_claim_evaluator import (
    evaluate_structured_claim,
)


# ============================================================
# CONFIGURATION
# ============================================================

INPUT_PATH = Path("data/evaluator_reliability_cases.json")

OUTPUT_PATH = Path(
    "data/experiment_2_2_targeted_refinement.json"
)

TARGET_CASE_IDS = {
    "ER-009",
    "ER-016",
    "ER-018",
}

REPETITIONS = 3

EXPERIMENT_NAME = "Experiment 2.2 - Targeted Evaluator Refinement"


# ============================================================
# FILE HANDLING
# ============================================================

def load_test_cases() -> list[dict]:

    if not INPUT_PATH.exists():
        raise FileNotFoundError(
            f"Benchmark file not found: {INPUT_PATH}"
        )

    data = json.loads(
        INPUT_PATH.read_text(encoding="utf-8")
    )

    if "test_cases" not in data:
        raise ValueError(
            "Benchmark JSON must contain a test_cases field."
        )

    all_cases = data["test_cases"]

    selected_cases = [
        case
        for case in all_cases
        if case["case_id"] in TARGET_CASE_IDS
    ]

    selected_ids = {
        case["case_id"]
        for case in selected_cases
    }

    if selected_ids != TARGET_CASE_IDS:
        missing = TARGET_CASE_IDS - selected_ids

        raise ValueError(
            f"Missing required benchmark cases: {sorted(missing)}"
        )

    if len(selected_cases) != len(TARGET_CASE_IDS):
        raise ValueError(
            "Duplicate or unexpected target cases found."
        )

    return selected_cases


def save_results(results: dict) -> None:

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_PATH.write_text(
        json.dumps(results, indent=4),
        encoding="utf-8",
    )


# ============================================================
# CASE EVALUATION
# ============================================================

async def evaluate_case(
    case: dict,
    repetitions: int,
) -> dict:

    case_id = case["case_id"]

    claim = case["claim"]

    evidence = [
        {
            "id": item["id"],
            "text": item["content"],
        }
        for item in case["evidence"]
    ]

    expected_verdict = case["expected_verdict"]

    print("\n" + "=" * 65)
    print(f"CASE: {case_id}")
    print(f"CLAIM: {claim}")
    print(f"EXPECTED: {expected_verdict}")
    print("=" * 65)

    evaluations = []

    for repetition in range(1, repetitions + 1):

        print(
            f"\n[{case_id}] Repetition "
            f"{repetition}/{repetitions}"
        )

        try:

            result = await evaluate_structured_claim(
                claim=claim,
                evidence=evidence,
                model=settings.DEFAULT_MODEL,
            )

            actual_verdict = result.final_verdict

            is_correct = (
                actual_verdict == expected_verdict
            )

            evaluation = {
                "repetition": repetition,
                "status": "success",
                "expected_verdict": expected_verdict,
                "actual_verdict": actual_verdict,
                "correct": is_correct,
                "proposed_verdict": (
                    result.assessment.proposed_verdict
                ),
                "conflict_status": (
                    result.assessment.conflict_status
                ),
                "conflict_explanation": (
                    result.assessment.conflict_explanation
                ),
                "verdict_explanation": (
                    result.assessment.verdict_explanation
                ),
                "evidence_assessments": [
                    item.model_dump()
                    for item in result.assessment.evidence_assessments
                ],
                "evidence_comparisons": [
                    item.model_dump()
                    for item in result.assessment.evidence_comparisons
                ],
                "model": result.model,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "estimated_cost": result.estimated_cost,
            }

            print(f"Expected: {expected_verdict}")
            print(f"Actual:   {actual_verdict}")
            print(f"Correct:  {is_correct}")
            print(
                f"Conflict: "
                f"{result.assessment.conflict_status}"
            )

        except Exception as error:

            evaluation = {
                "repetition": repetition,
                "status": "failed",
                "error": str(error),
                "expected_verdict": expected_verdict,
                "actual_verdict": None,
                "correct": False,
            }

            print(f"ERROR: {error}")

        evaluations.append(evaluation)

    successful = [
        item
        for item in evaluations
        if item["status"] == "success"
    ]

    correct_count = sum(
        item["correct"]
        for item in successful
    )

    successful_count = len(successful)

    accuracy = (
        correct_count / successful_count
        if successful_count
        else None
    )

    agreement = None

    actual_verdicts = [
        item["actual_verdict"]
        for item in successful
    ]

    if actual_verdicts:
        agreement = (
            max(
                actual_verdicts.count(verdict)
                for verdict in set(actual_verdicts)
            )
            / len(actual_verdicts)
        )

    return {
        "case_id": case_id,
        "category": case.get("category"),
        "claim": claim,
        "expected_verdict": expected_verdict,
        "evidence": evidence,
        "repetitions": evaluations,
        "summary": {
            "planned_evaluations": repetitions,
            "successful_evaluations": successful_count,
            "failed_evaluations": repetitions - successful_count,
            "correct_evaluations": correct_count,
            "accuracy": accuracy,
            "verdict_agreement": agreement,
            "perfect_accuracy": (
                successful_count == repetitions
                and correct_count == repetitions
            ),
        },
    }


# ============================================================
# EXPERIMENT RUNNER
# ============================================================

async def main():

    cases = load_test_cases()

    print("\n" + "=" * 65)
    print(EXPERIMENT_NAME.upper())
    print("=" * 65)

    print(f"Cases: {len(cases)}")
    print(f"Repetitions per case: {REPETITIONS}")
    print(f"Planned evaluations: {len(cases) * REPETITIONS}")
    print(f"Model: {settings.DEFAULT_MODEL}")

    results = {
        "experiment": EXPERIMENT_NAME,
        "description": (
            "Targeted evaluation of the structured evaluator "
            "after claim-scope, temporal-alignment, relevance "
            "and claim-validation refinements."
        ),
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "model": settings.DEFAULT_MODEL,
        "temperature": 0,
        "repetitions_per_case": REPETITIONS,
        "target_case_ids": sorted(TARGET_CASE_IDS),
        "planned_evaluations": len(cases) * REPETITIONS,
        "completed_cases": 0,
        "case_results": [],
        "summary": {},
    }

    for case in cases:

        case_result = await evaluate_case(
            case=case,
            repetitions=REPETITIONS,
        )

        results["case_results"].append(case_result)

        results["completed_cases"] += 1

        # Save after every completed case.
        save_results(results)

    # --------------------------------------------------------
    # Overall metrics
    # --------------------------------------------------------

    all_evaluations = [
        evaluation
        for case in results["case_results"]
        for evaluation in case["repetitions"]
    ]

    successful = [
        item
        for item in all_evaluations
        if item["status"] == "success"
    ]

    total_correct = sum(
        item["correct"]
        for item in successful
    )

    total_successful = len(successful)

    total_failed = len(all_evaluations) - total_successful

    successful_accuracy = (
        total_correct / total_successful
        if total_successful
        else None
    )

    end_to_end_accuracy = (
        total_correct / len(all_evaluations)
        if all_evaluations
        else None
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

    total_estimated_cost = (
        sum(known_costs)
        if known_costs
        else None
    )

    perfect_cases = sum(
        case["summary"]["perfect_accuracy"]
        for case in results["case_results"]
    )

    results["summary"] = {
        "total_cases": len(cases),
        "planned_evaluations": len(all_evaluations),
        "successful_evaluations": total_successful,
        "failed_evaluations": total_failed,
        "correct_evaluations": total_correct,
        "incorrect_evaluations": (
            total_successful - total_correct
        ),
        "successful_call_accuracy": successful_accuracy,
        "end_to_end_accuracy": end_to_end_accuracy,
        "perfectly_accurate_cases": perfect_cases,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "total_estimated_cost": total_estimated_cost,
    }

    results["completed_at_utc"] = datetime.now(
        timezone.utc
    ).isoformat()

    save_results(results)

    # --------------------------------------------------------
    # Final report
    # --------------------------------------------------------

    print("\n" + "=" * 65)
    print("EXPERIMENT 2.2 COMPLETED")
    print("=" * 65)

    print(f"Total cases: {len(cases)}")
    print(f"Successful evaluations: {total_successful}")
    print(f"Failed evaluations: {total_failed}")
    print(f"Correct evaluations: {total_correct}")

    if successful_accuracy is not None:
        print(
            f"Successful-call accuracy: "
            f"{successful_accuracy * 100:.2f}%"
        )

    if end_to_end_accuracy is not None:
        print(
            f"End-to-end accuracy: "
            f"{end_to_end_accuracy * 100:.2f}%"
        )

    print(f"Perfectly accurate cases: {perfect_cases}/{len(cases)}")

    print(f"Input tokens: {total_input_tokens}")
    print(f"Output tokens: {total_output_tokens}")

    if total_estimated_cost is not None:
        print(
            f"Estimated cost: ${total_estimated_cost:.8f}"
        )

    print(f"\nResults saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
