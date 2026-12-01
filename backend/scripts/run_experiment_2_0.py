
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.services.structured_claim_evaluator import (
    evaluate_structured_claim,
)


INPUT_PATH = Path("data/evaluator_reliability_cases.json")
OUTPUT_PATH = Path("data/experiment_2_0_structured_evaluation.json")

TARGET_CASE_ID = "ER-011"
REPETITIONS = 3


def load_target_case():
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Benchmark not found: {INPUT_PATH}")

    benchmark = json.loads(INPUT_PATH.read_text())

    cases = benchmark["test_cases"]

    matches = [
        case for case in cases
        if case["case_id"] == TARGET_CASE_ID
    ]

    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one {TARGET_CASE_ID} case; "
            f"found {len(matches)}."
        )

    case = matches[0]

    if case["expected_verdict"] != "insufficient":
        raise ValueError("Unexpected ER-011 reference verdict.")

    return case


async def main():
    case = load_target_case()

    evidence = [
        {
            "id": item["id"],
            "text": item["content"],
        }
        for item in case["evidence"]
    ]

    output = {
        "experiment": "Experiment 2.0 - Structured Evidence Evaluation",
        "description": (
            "Evaluation of structured evidence assessment, "
            "cross-evidence comparison, conflict detection, "
            "and deterministic final verdict enforcement."
        ),
        "case_id": TARGET_CASE_ID,
        "claim": case["claim"],
        "expected_verdict": case["expected_verdict"],
        "model": settings.DEFAULT_MODEL,
        "temperature": 0,
        "repetitions": REPETITIONS,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "results": [],
    }

    print("\n" + "=" * 65)
    print("EXPERIMENT 2.0 - STRUCTURED EVIDENCE EVALUATION")
    print("=" * 65)

    print(f"Case: {TARGET_CASE_ID}")
    print(f"Claim: {case['claim']}")
    print(f"Model: {settings.DEFAULT_MODEL}")
    print(f"Repetitions: {REPETITIONS}")

    for repetition in range(1, REPETITIONS + 1):
        print(f"\nEvaluation {repetition}/{REPETITIONS}")

        try:
            result = await evaluate_structured_claim(
                claim=case["claim"],
                evidence=evidence,
            )

            record = {
                "repetition": repetition,
                "status": "success",
                "assessment": result.assessment.model_dump(),
                "final_verdict": result.final_verdict,
                "expected_verdict": case["expected_verdict"],
                "correct": (
                    result.final_verdict == case["expected_verdict"]
                ),
                "model": result.model,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "estimated_cost": result.estimated_cost,
            }

            print(
                f"Conflict status: "
                f"{result.assessment.conflict_status}"
            )
            print(
                f"Proposed verdict: "
                f"{result.assessment.proposed_verdict}"
            )
            print(f"Final verdict: {result.final_verdict}")
            print(f"Correct: {record['correct']}")

        except Exception as error:
            record = {
                "repetition": repetition,
                "status": "failed",
                "error": str(error),
                "expected_verdict": case["expected_verdict"],
                "correct": False,
            }

            print(f"Evaluation failed: {error}")

        output["results"].append(record)

        # Save progress after every repetition.
        output["updated_at"] = datetime.now(
            timezone.utc
        ).isoformat()

        OUTPUT_PATH.write_text(
            json.dumps(output, indent=2)
        )

    successful = [
        item for item in output["results"]
        if item["status"] == "success"
    ]

    correct = sum(
        item["correct"] for item in successful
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

    output["summary"] = {
        "total_repetitions": REPETITIONS,
        "successful_evaluations": len(successful),
        "failed_evaluations": REPETITIONS - len(successful),
        "correct_evaluations": correct,
        "accuracy": (
            correct / len(successful)
            if successful else None
        ),
        "verdict_sequence": [
            item["final_verdict"]
            for item in successful
        ],
        "verdict_agreement": (
            len(set(item["final_verdict"] for item in successful))
            == 1
            if successful else None
        ),
        "conflict_detection_count": sum(
            item["assessment"]["conflict_status"]
            != "absent"
            for item in successful
        ),
        "unresolved_conflict_count": sum(
            item["assessment"]["conflict_status"]
            == "present_and_unresolved"
            for item in successful
        ),
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "total_estimated_cost": (
            sum(known_costs)
            if len(known_costs) == len(successful)
            else None
        ),
    }

    output["completed_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    OUTPUT_PATH.write_text(
        json.dumps(output, indent=2)
    )

    print("\n" + "=" * 65)
    print("EXPERIMENT 2.0 COMPLETED")
    print("=" * 65)

    print(
        f"Successful evaluations: "
        f"{output['summary']['successful_evaluations']}/"
        f"{REPETITIONS}"
    )
    print(f"Correct evaluations: {correct}")
    print(f"Accuracy: {output['summary']['accuracy']}")
    print(
        "Unresolved conflicts detected: "
        f"{output['summary']['unresolved_conflict_count']}"
    )
    print(
        "Verdict sequence: "
        f"{output['summary']['verdict_sequence']}"
    )
    print(f"Input tokens: {total_input_tokens}")
    print(f"Output tokens: {total_output_tokens}")
    print(
        f"Estimated cost: "
        f"{output['summary']['total_estimated_cost']}"
    )
    print(f"\nResults saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
