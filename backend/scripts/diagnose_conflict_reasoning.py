
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv
from litellm import acompletion, completion_cost

from app.config import settings, ENV_FILE


# ==================================================
# 1. CONFIGURATION
# ==================================================

load_dotenv(dotenv_path=ENV_FILE, override=False)

INPUT_PATH = Path("data/evaluator_reliability_cases.json")

OUTPUT_PATH = Path(
    "data/experiment_1_9_conflict_diagnosis.json"
)

TARGET_CASE_ID = "ER-011"
REPETITIONS = 3

MODEL = settings.DEFAULT_MODEL


# ==================================================
# 2. DIAGNOSTIC PROMPT
# ==================================================

SYSTEM_PROMPT = """
You are an independent evidence-reasoning diagnostic evaluator.

Your task is to examine a claim and its supplied evidence and
diagnose how the evidence relates to the claim.

This is a diagnostic task. Your priority is to identify the
relationship between individual evidence items and determine
whether the evidence set contains an unresolved conflict.

Do not assume that any evidence item is more reliable than another
unless the supplied information establishes that distinction.

Do not use external knowledge or assumptions.

EVALUATION PROCEDURE:

STEP 1 — INDIVIDUAL EVIDENCE ANALYSIS

Examine every evidence item independently.

For each item:
- Identify the assertion it makes.
- Identify the entity and metric involved.
- Identify the time period, if provided.
- Determine its relationship to the claim.

Use exactly one relationship:
- supports
- contradicts
- neutral

STEP 2 — CROSS-EVIDENCE COMPARISON

Compare all relevant evidence items.

Determine whether:
- They make compatible assertions.
- They make directly incompatible assertions.
- They concern the same entity and metric.
- They concern the same time period.
- The supplied information provides a way to resolve any conflict.

Do not ignore evidence that materially changes the interpretation.

STEP 3 — CONFLICT DIAGNOSIS

A conflict exists when relevant evidence items make directly
incompatible assertions about the same entity, metric and period.

Determine whether the conflict is:
- absent
- present_and_resolvable
- present_and_unresolved

A conflict is resolvable only when the supplied evidence itself
provides a reliable basis for determining which assertion applies.

Do not invent reliability rankings or assume one item is correct.

STEP 4 — FINAL VERDICT

Choose exactly one:

supported:
The complete claim is established by the evidence.

contradicted:
Reliable evidence directly refutes the complete claim.

insufficient:
The complete claim cannot be reliably established or refuted,
including when relevant evidence remains internally conflicting.

STEP 5 — EXPLANATION

Explain the evidence relationships and how they determine
the final verdict.

Do not introduce facts absent from the input.

OUTPUT FORMAT:

Return valid JSON with exactly this structure:

{
  "evidence_assessments": [
    {
      "evidence_id": "E1",
      "assertion": "What the evidence establishes",
      "relationship_to_claim": "supports"
    }
  ],
  "cross_evidence_relationship": "Description of how the evidence items relate",
  "conflict_status": "present_and_unresolved",
  "conflict_detected": true,
  "conflict_resolvable": false,
  "final_verdict": "insufficient",
  "explanation": "Evidence-based explanation"
}

OUTPUT REQUIREMENTS:

1. Assess every supplied evidence item exactly once.
2. Preserve the original evidence IDs.
3. Use only the permitted relationship labels.
4. Use only the permitted conflict status values.
5. conflict_detected must be true if conflict_status is not absent.
6. conflict_resolvable must be true only for present_and_resolvable.
7. Use only supported, contradicted or insufficient as final verdict.
8. Return JSON only, without Markdown.
"""


# ==================================================
# 3. PROVIDER CONFIGURATION
# ==================================================

def get_provider_api_key(model):

    if model.startswith("gemini/"):
        api_key = settings.GEMINI_API_KEY
    else:
        api_key = settings.OPENAI_API_KEY

    if not api_key:
        raise ValueError(
            f"No API key configured for model: {model}"
        )

    return api_key


# ==================================================
# 4. RUN ONE DIAGNOSTIC EVALUATION
# ==================================================

async def run_diagnostic(claim, evidence, repetition):

    payload = {
        "claim": claim,
        "evidence": [
            {
                "id": item["id"],
                "content": item["content"],
            }
            for item in evidence
        ],
    }

    response = await acompletion(
        model=MODEL,
        api_key=get_provider_api_key(MODEL),
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": json.dumps(
                    payload,
                    ensure_ascii=False,
                ),
            },
        ],
        response_format={"type": "json_object"},
        temperature=0,
        timeout=settings.REQUEST_TIMEOUT,
    )

    content = response.choices[0].message.content

    if not content:
        raise ValueError(
            "Diagnostic model returned an empty response."
        )

    try:
        result = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError(
            "Diagnostic model returned invalid JSON."
        ) from error

    if not isinstance(result, dict):
        raise ValueError(
            "Diagnostic response must be a JSON object."
        )

    required_fields = {
        "evidence_assessments",
        "cross_evidence_relationship",
        "conflict_status",
        "conflict_detected",
        "conflict_resolvable",
        "final_verdict",
        "explanation",
    }

    if set(result.keys()) != required_fields:
        raise ValueError(
            "Diagnostic response has missing or unexpected fields."
        )

    # Validate evidence coverage.
    assessments = result["evidence_assessments"]

    if not isinstance(assessments, list):
        raise ValueError(
            "evidence_assessments must be a list."
        )

    returned_ids = [
        item["evidence_id"]
        for item in assessments
    ]

    expected_ids = [
        item["id"]
        for item in evidence
    ]

    if (
        len(returned_ids) != len(expected_ids)
        or len(set(returned_ids)) != len(returned_ids)
        or set(returned_ids) != set(expected_ids)
    ):
        raise ValueError(
            "Diagnostic response has incorrect evidence coverage."
        )

    allowed_relationships = {
        "supports",
        "contradicts",
        "neutral",
    }

    for item in assessments:
        if item["relationship_to_claim"] not in allowed_relationships:
            raise ValueError(
                "Invalid evidence relationship."
            )

    allowed_conflict_statuses = {
        "absent",
        "present_and_resolvable",
        "present_and_unresolved",
    }

    if result["conflict_status"] not in allowed_conflict_statuses:
        raise ValueError("Invalid conflict status.")

    allowed_verdicts = {
        "supported",
        "contradicted",
        "insufficient",
    }

    if result["final_verdict"] not in allowed_verdicts:
        raise ValueError("Invalid final verdict.")

    if not isinstance(result["conflict_detected"], bool):
        raise ValueError("conflict_detected must be boolean.")

    if not isinstance(result["conflict_resolvable"], bool):
        raise ValueError("conflict_resolvable must be boolean.")

    # Extract token usage.
    usage = getattr(response, "usage", None)

    input_tokens = (
        getattr(usage, "prompt_tokens", 0) or 0
    )

    output_tokens = (
        getattr(usage, "completion_tokens", 0) or 0
    )

    # Estimate API cost.
    try:
        estimated_cost = completion_cost(
            completion_response=response
        )
    except Exception:
        estimated_cost = None

    return {
        "repetition": repetition,
        "diagnosis": result,
        "model": MODEL,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "estimated_cost_usd": estimated_cost,
    }


# ==================================================
# 5. MAIN EXPERIMENT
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
            f"Expected exactly one {TARGET_CASE_ID} case."
        )

    case = matching_cases[0]

    claim = case["claim"]
    evidence = case["evidence"]

    if len(evidence) != 2:
        raise ValueError(
            "Expected exactly two evidence items."
        )

    print("\n" + "=" * 60)
    print("EXPERIMENT 1.9 — CONFLICT REASONING DIAGNOSIS")
    print("=" * 60)

    print("Case:", TARGET_CASE_ID)
    print("Claim:", claim)
    print("Expected verdict:", case["expected_verdict"])
    print("Model:", MODEL)
    print("Repetitions:", REPETITIONS)

    output = {
        "experiment": (
            "Experiment 1.9 - Conflict Reasoning Diagnosis"
        ),
        "case_id": TARGET_CASE_ID,
        "claim": claim,
        "expected_verdict": case["expected_verdict"],
        "model": MODEL,
        "repetitions": REPETITIONS,
        "total_input_tokens": 0,
        "total_output_tokens": 0,
        "total_estimated_cost_usd": 0,
        "results": [],
    }

    # --------------------------------------------------
    # Run diagnostic repetitions.
    # --------------------------------------------------

    for repetition in range(1, REPETITIONS + 1):

        print(
            f"\nDiagnostic {repetition}/{REPETITIONS}"
        )

        result = await run_diagnostic(
            claim=claim,
            evidence=evidence,
            repetition=repetition,
        )

        output["results"].append(result)

        output["total_input_tokens"] += (
            result["input_tokens"]
        )

        output["total_output_tokens"] += (
            result["output_tokens"]
        )

        if result["estimated_cost_usd"] is not None:
            output["total_estimated_cost_usd"] += (
                result["estimated_cost_usd"]
            )

        diagnosis = result["diagnosis"]

        print(
            "Conflict status:",
            diagnosis["conflict_status"]
        )

        print(
            "Conflict detected:",
            diagnosis["conflict_detected"]
        )

        print(
            "Conflict resolvable:",
            diagnosis["conflict_resolvable"]
        )

        print(
            "Final verdict:",
            diagnosis["final_verdict"]
        )

        # Save after each repetition.
        OUTPUT_PATH.write_text(
            json.dumps(output, indent=4),
            encoding="utf-8",
        )

    # --------------------------------------------------
    # Calculate diagnostic summary.
    # --------------------------------------------------

    output["diagnostic_summary"] = {
        "conflict_detection_count": sum(
            result["diagnosis"]["conflict_detected"]
            for result in output["results"]
        ),
        "unresolved_conflict_count": sum(
            result["diagnosis"]["conflict_status"]
            == "present_and_unresolved"
            for result in output["results"]
        ),
        "expected_verdict_count": sum(
            result["diagnosis"]["final_verdict"]
            == case["expected_verdict"]
            for result in output["results"]
        ),
        "final_verdict_counts": {},
    }

    for result in output["results"]:

        verdict = result["diagnosis"]["final_verdict"]

        counts = output["diagnostic_summary"]["final_verdict_counts"]

        counts[verdict] = counts.get(verdict, 0) + 1

    # Final save.
    OUTPUT_PATH.write_text(
        json.dumps(output, indent=4),
        encoding="utf-8",
    )

    # --------------------------------------------------
    # Print summary.
    # --------------------------------------------------

    summary = output["diagnostic_summary"]

    print("\n" + "=" * 60)
    print("EXPERIMENT 1.9 COMPLETED")
    print("=" * 60)

    print(
        "Conflict detected:",
        f"{summary['conflict_detection_count']}/{REPETITIONS}"
    )

    print(
        "Unresolved conflict recognised:",
        f"{summary['unresolved_conflict_count']}/{REPETITIONS}"
    )

    print(
        "Expected verdict assigned:",
        f"{summary['expected_verdict_count']}/{REPETITIONS}"
    )

    print(
        "Verdict distribution:",
        summary["final_verdict_counts"]
    )

    print(
        "Input tokens:",
        output["total_input_tokens"]
    )

    print(
        "Output tokens:",
        output["total_output_tokens"]
    )

    print(
        "Estimated cost:",
        f"${output['total_estimated_cost_usd']:.8f}"
    )

    print("\nResults saved to:", OUTPUT_PATH)


# ==================================================
# 6. ENTRY POINT
# ==================================================

if __name__ == "__main__":
    asyncio.run(main())
