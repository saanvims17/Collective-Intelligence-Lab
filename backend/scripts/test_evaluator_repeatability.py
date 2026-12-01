
import asyncio
import json
from pathlib import Path
from collections import Counter

from app.schemas import EvidenceItem
from app.services.claim_evaluator import evaluate_claims


INPUT_PATH = Path("data/evaluator_reliability_cases.json")

OUTPUT_PATH = Path(
    "data/experiment_1_4_repeatability_results.json"
)

REPETITIONS = 3


async def evaluate_case(case):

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

    verdicts = [
        result["verdict"]
        for result in results
    ]

    verdict_counts = Counter(verdicts)

    most_common_count = verdict_counts.most_common(1)[0][1]

    agreement_rate = (
        most_common_count / REPETITIONS
    ) * 100

    return {
        "case_id": case["case_id"],
        "claim": claim,
        "expected_verdict": case["expected_verdict"],
        "repetitions": results,
        "verdict_counts": dict(verdict_counts),
        "agreement_rate": agreement_rate,
        "perfect_agreement": len(verdict_counts) == 1,
    }


async def main():

    with INPUT_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    output = {
        "experiment": "Experiment 1.4 - Evaluator Repeatability",
        "repetitions_per_case": REPETITIONS,
        "cases_evaluated": 0,
        "total_evaluations": 0,
        "results": [],
    }

    for case in dataset["test_cases"]:

        print("\n" + "=" * 60)
        print("Testing:", case["case_id"])
        print("Claim:", case["claim"])
        print("=" * 60)

        result = await evaluate_case(case)

        output["results"].append(result)
        output["cases_evaluated"] += 1
        output["total_evaluations"] += REPETITIONS

        print("Verdict counts:", result["verdict_counts"])
        print(
            "Agreement rate:",
            f"{result['agreement_rate']:.2f}%"
        )

        print(
            "Perfect agreement:",
            result["perfect_agreement"]
        )

        OUTPUT_PATH.write_text(
            json.dumps(output, indent=4),
            encoding="utf-8",
        )

    agreement_rates = [
        result["agreement_rate"]
        for result in output["results"]
    ]

    output["overall_agreement_rate"] = (
        sum(agreement_rates) / len(agreement_rates)
        if agreement_rates else 0
    )

    output["perfectly_consistent_cases"] = sum(
        result["perfect_agreement"]
        for result in output["results"]
    )

    OUTPUT_PATH.write_text(
        json.dumps(output, indent=4),
        encoding="utf-8",
    )

    print("\n" + "=" * 60)
    print("REPEATABILITY TEST COMPLETED")
    print("=" * 60)

    print("Cases evaluated:", output["cases_evaluated"])
    print("Total evaluations:", output["total_evaluations"])

    print(
        "Overall agreement rate:",
        f"{output['overall_agreement_rate']:.2f}%"
    )

    print(
        "Perfectly consistent cases:",
        output["perfectly_consistent_cases"]
    )

    print("Results saved to:", OUTPUT_PATH)


if __name__ == "__main__":
    asyncio.run(main())
