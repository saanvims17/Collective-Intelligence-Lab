
import asyncio
import json
from pathlib import Path

from app.schemas import EvidenceItem
from app.services.claim_evaluator import evaluate_claims


# ==================================================
# 1. EXPERIMENT CONFIGURATION
# ==================================================

INPUT_PATH = Path("data/evaluator_reliability_cases.json")

OUTPUT_PATH = Path(
    "data/experiment_1_8_order_sensitivity.json"
)

TARGET_CASE_ID = "ER-011"
REPETITIONS = 3


# ==================================================
# 2. EVALUATE ONE EVIDENCE ORDER
# ==================================================

async def evaluate_order(
    claim,
    evidence,
    order_name,
):

    results = []

    print(f"\nTesting configuration: {order_name}")

    for repetition in range(1, REPETITIONS + 1):

        print(
            f"  Evaluation {repetition}/{REPETITIONS}"
        )

        evaluation = await evaluate_claims(
            claims=[claim],
            evidence=evidence,
        )

        if len(evaluation.assessments) != 1:
            raise ValueError(
                "Expected exactly one claim assessment."
            )

        assessment = evaluation.assessments[0]

        results.append({
            "repetition": repetition,
            "verdict": assessment.verdict,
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

    verdict_counts = {}

    for result in results:
        verdict = result["verdict"]

        verdict_counts[verdict] = (
            verdict_counts.get(verdict, 0) + 1
        )

    return {
        "configuration": order_name,
        "evidence_order": [
            item.id for item in evidence
        ],
        "verdict_counts": verdict_counts,
        "results": results,
    }


# ==================================================
# 3. MAIN EXPERIMENT
# ==================================================

async def main():

    with INPUT_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    matching_cases = [
        case
        for case in dataset["test_cases"]
        if case["case_id"] == TARGET_CASE_ID
    ]

    if len(matching_cases) != 1:
        raise ValueError(
            f"Expected exactly one {TARGET_CASE_ID} case, "
            f"found {len(matching_cases)}."
        )

    case = matching_cases[0]

    claim = case["claim"]

    evidence = [
        EvidenceItem(**item)
        for item in case["evidence"]
    ]

    if len(evidence) != 2:
        raise ValueError(
            f"Expected exactly two evidence items, "
            f"found {len(evidence)}."
        )

    if {item.id for item in evidence} != {"E1", "E2"}:
        raise ValueError(
            "ER-011 must contain exactly E1 and E2."
        )

    # Original and reversed evidence orders.
    original_order = evidence
    reversed_order = list(reversed(evidence))

    print("\n" + "=" * 60)
    print("EXPERIMENT 1.8 — EVIDENCE ORDER SENSITIVITY")
    print("=" * 60)

    print("Case:", TARGET_CASE_ID)
    print("Claim:", claim)
    print("Expected verdict:", case["expected_verdict"])
    print("Original order:", [e.id for e in original_order])
    print("Reversed order:", [e.id for e in reversed_order])

    output = {
        "experiment": (
            "Experiment 1.8 - Evidence Order Sensitivity"
        ),
        "case_id": TARGET_CASE_ID,
        "claim": claim,
        "expected_verdict": case["expected_verdict"],
        "repetitions_per_order": REPETITIONS,
        "total_evaluations": 0,
        "configurations": [],
        "total_input_tokens": 0,
        "total_output_tokens": 0,
        "total_estimated_cost_usd": 0,
    }

    # --------------------------------------------------
    # Configuration A: Original order.
    # --------------------------------------------------

    result_a = await evaluate_order(
        claim=claim,
        evidence=original_order,
        order_name="A - Original order (E1, E2)",
    )

    output["configurations"].append(result_a)
    output["total_evaluations"] += REPETITIONS

    # Save progress.
    OUTPUT_PATH.write_text(
        json.dumps(output, indent=4),
        encoding="utf-8",
    )

    # --------------------------------------------------
    # Configuration B: Reversed order.
    # --------------------------------------------------

    result_b = await evaluate_order(
        claim=claim,
        evidence=reversed_order,
        order_name="B - Reversed order (E2, E1)",
    )

    output["configurations"].append(result_b)
    output["total_evaluations"] += REPETITIONS

    # --------------------------------------------------
    # Calculate token usage and cost.
    # --------------------------------------------------

    for configuration in output["configurations"]:

        for result in configuration["results"]:

            output["total_input_tokens"] += (
                result["input_tokens"]
            )

            output["total_output_tokens"] += (
                result["output_tokens"]
            )

            cost = result["estimated_cost_usd"]

            if cost is not None:
                output["total_estimated_cost_usd"] += cost

    # --------------------------------------------------
    # Compare configurations.
    # --------------------------------------------------

    verdicts_a = [
        result["verdict"]
        for result in result_a["results"]
    ]

    verdicts_b = [
        result["verdict"]
        for result in result_b["results"]
    ]

    output["comparison"] = {
        "original_order_verdicts": verdicts_a,
        "reversed_order_verdicts": verdicts_b,
        "same_verdict_sequence": verdicts_a == verdicts_b,
        "original_order_accuracy": (
            sum(
                verdict == case["expected_verdict"]
                for verdict in verdicts_a
            ) / REPETITIONS
        ) * 100,
        "reversed_order_accuracy": (
            sum(
                verdict == case["expected_verdict"]
                for verdict in verdicts_b
            ) / REPETITIONS
        ) * 100,
    }

    # --------------------------------------------------
    # Save final results.
    # --------------------------------------------------

    OUTPUT_PATH.write_text(
        json.dumps(output, indent=4),
        encoding="utf-8",
    )

    print("\n" + "=" * 60)
    print("EXPERIMENT 1.8 COMPLETED")
    print("=" * 60)

    print("Total evaluations:", output["total_evaluations"])

    print("\nOriginal order:", result_a["verdict_counts"])
    print("Reversed order:", result_b["verdict_counts"])

    print(
        "\nOriginal order accuracy:",
        f"{output['comparison']['original_order_accuracy']:.2f}%"
    )

    print(
        "Reversed order accuracy:",
        f"{output['comparison']['reversed_order_accuracy']:.2f}%"
    )

    print(
        "\nSame verdict sequence:",
        output["comparison"]["same_verdict_sequence"]
    )

    print("Input tokens:", output["total_input_tokens"])
    print("Output tokens:", output["total_output_tokens"])

    print(
        "Estimated cost:",
        f"${output['total_estimated_cost_usd']:.8f}"
    )

    print("\nResults saved to:", OUTPUT_PATH)


# ==================================================
# 4. ENTRY POINT
# ==================================================

if __name__ == "__main__":
    asyncio.run(main())
