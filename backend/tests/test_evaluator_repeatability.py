
import asyncio
import json
from pathlib import Path
from collections import Counter, defaultdict

from app.schemas import EvidenceItem
from app.services.claim_evaluator import evaluate_claims


# ==================================================
# 1. EXPERIMENT CONFIGURATION
# ==================================================

INPUT_PATH = Path("data/evaluator_reliability_cases.json")

OUTPUT_PATH = Path(
    "data/experiment_1_7_conflict_consistency_results.json"
)

REPETITIONS = 3
EXPECTED_CASE_COUNT = 19


# ==================================================
# 2. EVALUATE ONE CASE REPEATEDLY
# ==================================================

async def evaluate_case(case):
    """
    Evaluate one claim repeatedly and measure:
    1. Verdict consistency.
    2. Accuracy against the expected verdict.
    """

    claim = case["claim"]

    evidence = [
        EvidenceItem(**item)
        for item in case["evidence"]
    ]

    results = []

    for repetition in range(1, REPETITIONS + 1):

        print(
            f"  Evaluation {repetition}/{REPETITIONS}: "
            f"{case['case_id']}"
        )

        evaluation = await evaluate_claims(
            claims=[claim],
            evidence=evidence,
        )

        if len(evaluation.assessments) != 1:
            raise ValueError(
                f"Expected exactly one assessment for "
                f"{case['case_id']}, received "
                f"{len(evaluation.assessments)}."
            )

        assessment = evaluation.assessments[0]

        expected = case["expected_verdict"]
        actual = assessment.verdict

        results.append({
            "repetition": repetition,
            "verdict": actual,
            "matches_expected": actual == expected,
            "supporting_evidence_ids": (
                assessment.supporting_evidence_ids
            ),
            "contradicting_evidence_ids": (
                assessment.contradicting_evidence_ids
            ),
            "explanation": assessment.explanation,
            "model": evaluation.model,
            "input_tokens": evaluation.input_tokens,
            "output_tokens": evaluation.output_tokens,
            "estimated_cost_usd": evaluation.estimated_cost_usd,
        })

    # --------------------------------------------------
    # Calculate case-level consistency and accuracy.
    # --------------------------------------------------

    verdicts = [
        result["verdict"]
        for result in results
    ]

    verdict_counts = Counter(verdicts)

    most_common_count = verdict_counts.most_common(1)[0][1]

    agreement_rate = (
        most_common_count / REPETITIONS
    ) * 100

    correct_count = sum(
        result["matches_expected"]
        for result in results
    )

    accuracy = (
        correct_count / REPETITIONS
    ) * 100

    return {
        "case_id": case["case_id"],
        "category": case["category"],
        "claim": claim,
        "expected_verdict": case["expected_verdict"],
        "repetitions": results,
        "verdict_counts": dict(verdict_counts),
        "agreement_rate": agreement_rate,
        "accuracy": accuracy,
        "perfect_agreement": len(verdict_counts) == 1,
    }


# ==================================================
# 3. MAIN EXPERIMENT
# ==================================================

async def main():

    # --------------------------------------------------
    # Load benchmark.
    # --------------------------------------------------

    with INPUT_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    test_cases = dataset["test_cases"]

    if not test_cases:
        raise ValueError(
            "The benchmark contains no test cases."
        )

    if len(test_cases) != EXPECTED_CASE_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_CASE_COUNT} benchmark cases, "
            f"found {len(test_cases)}."
        )

    case_ids = [
        case["case_id"]
        for case in test_cases
    ]

    if len(case_ids) != len(set(case_ids)):
        raise ValueError(
            "Duplicate benchmark case IDs detected."
        )

    print("\n" + "=" * 60)
    print("EXPERIMENT 1.7 — CONFLICT RESOLUTION CONSISTENCY")
    print("=" * 60)

    print("Benchmark cases:", len(test_cases))
    print("Repetitions per case:", REPETITIONS)
    print(
        "Total planned evaluations:",
        len(test_cases) * REPETITIONS
    )

    # --------------------------------------------------
    # Initialize experiment output.
    # --------------------------------------------------

    output = {
        "experiment": (
            "Experiment 1.7 - Conflict Resolution Consistency"
        ),
        "description": dataset["description"],
        "input_file": str(INPUT_PATH),
        "output_file": str(OUTPUT_PATH),
        "repetitions_per_case": REPETITIONS,
        "cases_evaluated": 0,
        "total_evaluations": 0,
        "overall_agreement_rate": 0,
        "overall_accuracy": 0,
        "perfectly_consistent_cases": 0,
        "total_input_tokens": 0,
        "total_output_tokens": 0,
        "total_estimated_cost_usd": 0,
        "category_results": {},
        "results": [],
    }

    # --------------------------------------------------
    # Evaluate every test case.
    # --------------------------------------------------

    for case in test_cases:

        print("\n" + "=" * 60)
        print("Testing:", case["case_id"])
        print("Category:", case["category"])
        print("Claim:", case["claim"])
        print("=" * 60)

        result = await evaluate_case(case)

        output["results"].append(result)

        output["cases_evaluated"] += 1

        output["total_evaluations"] += REPETITIONS

        print(
            "Verdict counts:",
            result["verdict_counts"]
        )

        print(
            "Agreement rate:",
            f"{result['agreement_rate']:.2f}%"
        )

        print(
            "Expected-verdict accuracy:",
            f"{result['accuracy']:.2f}%"
        )

        print(
            "Perfect agreement:",
            result["perfect_agreement"]
        )

        # Save after each completed case.
        OUTPUT_PATH.write_text(
            json.dumps(output, indent=4),
            encoding="utf-8",
        )

        print("Progress saved.")

    # --------------------------------------------------
    # Calculate overall metrics.
    # --------------------------------------------------

    agreement_rates = [
        result["agreement_rate"]
        for result in output["results"]
    ]

    accuracy_rates = [
        result["accuracy"]
        for result in output["results"]
    ]

    output["overall_agreement_rate"] = (
        sum(agreement_rates) / len(agreement_rates)
    )

    output["overall_accuracy"] = (
        sum(accuracy_rates) / len(accuracy_rates)
    )

    output["perfectly_consistent_cases"] = sum(
        result["perfect_agreement"]
        for result in output["results"]
    )

    # --------------------------------------------------
    # Calculate token usage and estimated cost.
    # --------------------------------------------------

    for result in output["results"]:

        for repetition in result["repetitions"]:

            output["total_input_tokens"] += (
                repetition["input_tokens"]
            )

            output["total_output_tokens"] += (
                repetition["output_tokens"]
            )

            estimated_cost = (
                repetition["estimated_cost_usd"]
            )

            if estimated_cost is not None:
                output["total_estimated_cost_usd"] += (
                    estimated_cost
                )

    # --------------------------------------------------
    # Calculate category-wise metrics.
    # --------------------------------------------------

    category_groups = defaultdict(list)

    for result in output["results"]:
        category_groups[result["category"]].append(result)

    for category, cases in category_groups.items():

        category_results = {
            "cases": len(cases),

            "evaluations": sum(
                len(case["repetitions"])
                for case in cases
            ),

            "average_agreement_rate": (
                sum(
                    case["agreement_rate"]
                    for case in cases
                ) / len(cases)
            ),

            "average_accuracy": (
                sum(
                    case["accuracy"]
                    for case in cases
                ) / len(cases)
            ),

            "perfectly_consistent_cases": sum(
                case["perfect_agreement"]
                for case in cases
            ),
        }

        output["category_results"][category] = (
            category_results
        )

    # --------------------------------------------------
    # Save final results.
    # --------------------------------------------------

    OUTPUT_PATH.write_text(
        json.dumps(output, indent=4),
        encoding="utf-8",
    )

    # --------------------------------------------------
    # Print final experiment summary.
    # --------------------------------------------------

    print("\n" + "=" * 60)
    print("EXPERIMENT 1.7 COMPLETED")
    print("=" * 60)

    print(
        "Cases evaluated:",
        output["cases_evaluated"]
    )

    print(
        "Total evaluations:",
        output["total_evaluations"]
    )

    print(
        "Overall verdict agreement:",
        f"{output['overall_agreement_rate']:.2f}%"
    )

    print(
        "Overall expected-verdict accuracy:",
        f"{output['overall_accuracy']:.2f}%"
    )

    print(
        "Perfectly consistent cases:",
        output["perfectly_consistent_cases"]
    )

    print("\nCATEGORY-WISE RESULTS")

    for category, metrics in output["category_results"].items():

        print("\nCategory:", category)

        print("Cases:", metrics["cases"])

        print(
            "Agreement:",
            f"{metrics['average_agreement_rate']:.2f}%"
        )

        print(
            "Accuracy:",
            f"{metrics['average_accuracy']:.2f}%"
        )

    print(
        "\nTOTAL INPUT TOKENS:",
        output["total_input_tokens"]
    )

    print(
        "TOTAL OUTPUT TOKENS:",
        output["total_output_tokens"]
    )

    print(
        "TOTAL ESTIMATED COST:",
        f"${output['total_estimated_cost_usd']:.8f}"
    )

    print(
        "\nResults saved to:",
        OUTPUT_PATH
    )


# ==================================================
# 4. ENTRY POINT
# ==================================================

if __name__ == "__main__":
    asyncio.run(main())
