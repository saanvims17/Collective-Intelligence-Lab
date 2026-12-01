
import json
from typing import Literal

from litellm import acompletion, completion_cost
from pydantic import BaseModel, ConfigDict, Field

from app.config import settings


# ============================================================
# 1. TYPE DEFINITIONS
# ============================================================

EvidenceRelationship = Literal[
    "supporting",
    "contradicting",
    "neutral",
]

CrossEvidenceRelationship = Literal[
    "compatible",
    "conflicting",
    "unrelated",
]

ConflictStatus = Literal[
    "absent",
    "present_and_resolvable",
    "present_and_unresolved",
]

Verdict = Literal[
    "supported",
    "contradicted",
    "insufficient",
]


# ============================================================
# 2. PYDANTIC SCHEMAS
# ============================================================

class EvidenceAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    relationship: EvidenceRelationship
    explanation: str


class EvidenceComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_ids: list[str] = Field(min_length=2)
    relationship: CrossEvidenceRelationship
    explanation: str


class StructuredClaimAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: str
    evidence_assessments: list[EvidenceAssessment]
    evidence_comparisons: list[EvidenceComparison]
    conflict_status: ConflictStatus
    conflict_explanation: str
    proposed_verdict: Verdict
    verdict_explanation: str


class StructuredClaimEvaluationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessment: StructuredClaimAssessment
    final_verdict: Verdict
    final_explanation: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost: float | None = None


# ============================================================
# 3. PROMPT BUILDER
# ============================================================

def build_structured_evaluation_prompt(
    claim: str,
    evidence: list[dict],
) -> str:

    evidence_text = "\n".join(
        f"- ID: {item['id']}\n  Text: {item['text']}"
        for item in evidence
    )

    return f"""
You are an independent evidence-grounding evaluator.

Your task is to evaluate one claim using ONLY the supplied evidence.

Do not use external knowledge, assumptions, hidden labels, gold answers,
or other agents' responses.

CLAIM:
{claim}


SECTION 1 — CLAIM SCOPE AND INTERPRETATION

Evaluate the complete claim, not a narrower interpretation.

Identify the exact subject, metric, scope and condition asserted
by the claim.

A broad claim must be evaluated at its full scope.

For example, a claim that overall company performance improved
is broader than a claim that company revenue increased.

Evidence supporting one metric does not automatically establish
a broader claim about overall company performance.

If a claim refers to overall performance, financial health,
business stability or another aggregate concept, assess whether
the available evidence covers the material dimensions required
to establish that claim.

Do not silently narrow a broad claim to the one metric for which
evidence is available.

If only one component of a broader claim is supported, and the
remaining material components are not established, classify
the complete claim as insufficient.

Do not assume that unmentioned metrics or dimensions improved.


SECTION 2 — EVIDENCE RELEVANCE

Assess the relevance of every evidence item in relation to
the exact claim.

An evidence item may be:

- relevant and supporting;
- relevant and contradicting;
- neutral or irrelevant to the claim.

Neutral evidence must not influence the final verdict.

For example, company headquarters location or employee count
does not independently establish whether the company's
financial risk is increasing.

Do not treat unrelated contextual information as evidence
for or against a claim.

Do not invent a connection between an evidence item and a claim.

Lack of relevant evidence is not contradiction.

If the supplied evidence does not establish or refute the claim,
the appropriate verdict is insufficient.


SECTION 3 — TEMPORAL ALIGNMENT

Identify the time period expressed or implied by the claim.

Compare it with the time period covered by the evidence.

Distinguish between:

- historical claims;
- current-condition claims;
- ongoing-trend claims;
- future claims.

Historical evidence may establish a historical event.

However, historical evidence alone cannot independently establish
that a condition or trend is currently continuing.

For example, evidence that revenue increased during FY 2023-24
does not establish that revenue is currently increasing.

Do not assume that an earlier trend continued into the present.

If the evidence does not establish the time period required
by the claim, classify the claim as insufficient.

Do not treat a historical statement as contradictory merely
because it does not establish a current condition.


AVAILABLE EVIDENCE:

{evidence_text}


STAGE 1 — INDIVIDUAL EVIDENCE ASSESSMENT

Assess EVERY evidence item independently in relation to the claim.

For each evidence item, assign exactly one relationship:

- supporting: directly provides relevant evidence for the claim.
- contradicting: directly provides relevant evidence against the claim.
- neutral: neither supports nor directly contradicts the claim.

An irrelevant evidence item must be classified as neutral.

Do not treat missing support as contradiction.

Do not assume that evidence is contradictory merely because
it is incomplete.

Evaluate relevance before assigning a relationship.

Include every supplied evidence ID exactly once.


STAGE 2 — CROSS-EVIDENCE COMPARISON

Compare evidence items with one another.

Identify pairs or groups that are:

- compatible: their information can coexist.
- conflicting: they make incompatible statements about the same
  entity, metric and relevant time period.
- unrelated: they concern different matters or cannot meaningfully
  be compared.

Do not invent conflicts between evidence items that concern
different metrics, entities or time periods.

Do not classify unrelated evidence as conflicting.


STAGE 3 — CONFLICT ASSESSMENT

Choose exactly one conflict status:

- absent: no material conflict affects the claim.
- present_and_resolvable: a conflict exists, but the supplied evidence
  provides a clear basis for resolving it.
- present_and_unresolved: a material conflict exists and cannot
  be resolved using the supplied evidence.

If two evidence items report incompatible values for the same metric,
entity and time period, do not arbitrarily choose one.

Consider all relevant evidence before deciding whether
a conflict is resolvable.

A neutral or irrelevant evidence item does not create a
material conflict.


STAGE 4 — PROPOSED VERDICT

Choose exactly one:

- supported: the available evidence sufficiently establishes
  the complete claim.
- contradicted: the available evidence directly refutes the claim.
- insufficient: the evidence is incomplete, ambiguous, conflicting
  without resolution, temporally misaligned, or does not establish
  the complete claim.

A material unresolved conflict MUST result in proposed_verdict
"insufficient".

A broad claim cannot be supported by evidence for only one
of its material components.

A current-condition claim cannot be supported by historical
evidence alone.

Irrelevant evidence must not be used to support or contradict
the claim.

Do not choose contradicted merely because evidence is insufficient.


IMPORTANT REASONING SAFEGUARDS

1. Examine all evidence before proposing a verdict.

2. Assess the relevance of each evidence item before using it.

3. Neutral evidence must not influence the final verdict.

4. A percentage increase is not equivalent to doubling unless
   the numbers establish that conclusion.

5. One financial metric does not establish the overall financial
   position.

6. One business metric does not automatically establish
   overall company performance.

7. Historical evidence alone does not establish a current trend.

8. Simultaneous events do not establish causation.

9. A multi-part claim requires evidence for all material parts.

10. Do not silently narrow or reinterpret a broad claim.

11. Do not invent evidence IDs.

12. Include every supplied evidence ID exactly once in
    evidence_assessments.

13. Include only genuine cross-evidence comparisons.

14. Keep explanations concise and tied to the supplied evidence.

15. If evidence does not establish the complete claim, prefer
    insufficient over an unsupported inference.


OUTPUT FORMAT

Return valid JSON with exactly these fields:

{{
    "evidence_assessments": [
        {{
            "evidence_id": "E1",
            "relationship": "supporting",
            "explanation": "Brief explanation"
        }}
    ],

    "evidence_comparisons": [
        {{
            "evidence_ids": ["E1", "E2"],
            "relationship": "conflicting",
            "explanation": "Brief explanation"
        }}
    ],

    "conflict_status": "present_and_unresolved",

    "conflict_explanation": "Brief explanation",

    "proposed_verdict": "insufficient",

    "verdict_explanation": "Brief explanation"
}}

The example values are illustrative.

Do not include a claim field in your JSON response.
The original claim will be supplied by the evaluation system.

Evaluate the actual input rather than copying the example.

Return only valid JSON.
""".strip()


# ============================================================
# 4. EVIDENCE VALIDATION
# ============================================================

def validate_evidence_coverage(
    assessment: StructuredClaimAssessment,
    evidence: list[dict],
) -> None:

    expected_ids = [
        item["id"]
        for item in evidence
    ]

    actual_ids = [
        item.evidence_id
        for item in assessment.evidence_assessments
    ]

    # Every evidence item must be assessed exactly once.

    if len(actual_ids) != len(set(actual_ids)):
        raise ValueError(
            "Duplicate evidence IDs in assessment."
        )

    if set(actual_ids) != set(expected_ids):
        raise ValueError(
            "Evidence coverage mismatch. "
            f"Expected: {sorted(expected_ids)}; "
            f"received: {sorted(actual_ids)}"
        )

    valid_ids = set(expected_ids)

    # Validate cross-evidence comparisons.

    for comparison in assessment.evidence_comparisons:

        if len(comparison.evidence_ids) != len(
            set(comparison.evidence_ids)
        ):
            raise ValueError(
                "Duplicate evidence IDs in a comparison."
            )

        if not set(comparison.evidence_ids).issubset(
            valid_ids
        ):
            raise ValueError(
                "Comparison contains an unknown evidence ID."
            )


# ============================================================
# 5. DETERMINISTIC FINAL VERDICT POLICY
# ============================================================

def enforce_final_verdict(
    assessment: StructuredClaimAssessment,
) -> tuple[Verdict, str]:

    """
    Apply deterministic safeguards to the LLM's proposed verdict.

    The LLM performs evidence interpretation.

    Python enforces the mandatory unresolved-conflict rule.
    """

    if assessment.conflict_status == "present_and_unresolved":

        return (
            "insufficient",
            (
                "Python safeguard: the evaluator identified "
                "a material unresolved conflict. Therefore, "
                "the final verdict is insufficient regardless "
                "of the proposed verdict. "
                + assessment.conflict_explanation
            ),
        )

    return (
        assessment.proposed_verdict,
        assessment.verdict_explanation,
    )


# ============================================================
# 6. PROVIDER API KEY SELECTION
# ============================================================

def get_provider_api_key(
    model: str,
) -> str:

    """
    Select the appropriate API key based on the LiteLLM model.

    Supports:
        OpenAI: gpt-4o-mini
        Gemini: gemini/gemini-2.5-flash-lite
    """

    if model.startswith("gemini/"):
        provider_api_key = settings.GEMINI_API_KEY
    else:
        provider_api_key = settings.OPENAI_API_KEY

    if not provider_api_key:

        provider = (
            "Gemini"
            if model.startswith("gemini/")
            else "OpenAI"
        )

        raise ValueError(
            f"Missing {provider} API key for model: {model}. "
            "Check your backend .env configuration."
        )

    return provider_api_key


# ============================================================
# 7. MAIN STRUCTURED EVALUATOR
# ============================================================

async def evaluate_structured_claim(
    claim: str,
    evidence: list[dict],
    model: str | None = None,
) -> StructuredClaimEvaluationResult:

    """
    Evaluate one claim using structured evidence assessment.

    Expected evidence format:

    [
        {
            "id": "E1",
            "text": "Revenue increased by 20%."
        },
        {
            "id": "E2",
            "text": "Revenue decreased by 5%."
        }
    ]

    Evaluation stages:

    1. Individual evidence assessment.
    2. Cross-evidence comparison.
    3. Conflict assessment.
    4. Proposed verdict.
    5. Python-enforced final verdict.
    """

    # --------------------------------------------------------
    # Input validation
    # --------------------------------------------------------

    if not isinstance(claim, str) or not claim.strip():
        raise ValueError(
            "Claim cannot be empty."
        )

    if not evidence:
        raise ValueError(
            "At least one evidence item is required."
        )

    for item in evidence:

        if not isinstance(item, dict):
            raise ValueError(
                "Each evidence item must be a dictionary."
            )

        if (
            not isinstance(item.get("id"), str)
            or not item["id"].strip()
        ):
            raise ValueError(
                "Every evidence item must have a valid string ID."
            )

        if (
            not isinstance(item.get("text"), str)
            or not item["text"].strip()
        ):
            raise ValueError(
                "Every evidence item must have non-empty text."
            )

    evidence_ids = [
        item["id"]
        for item in evidence
    ]

    if len(evidence_ids) != len(set(evidence_ids)):
        raise ValueError(
            "Evidence IDs must be unique."
        )

    # --------------------------------------------------------
    # Model and API key selection
    # --------------------------------------------------------

    selected_model = model or settings.DEFAULT_MODEL

    provider_api_key = get_provider_api_key(
        selected_model
    )

    # --------------------------------------------------------
    # Build prompt
    # --------------------------------------------------------

    prompt = build_structured_evaluation_prompt(
        claim=claim,
        evidence=evidence,
    )

    messages = [
        {
            "role": "system",
            "content": (
                "You are a rigorous evidence-grounding evaluator. "
                "Return only valid JSON matching the requested structure."
            ),
        },
        {
            "role": "user",
            "content": prompt,
        },
    ]

    # --------------------------------------------------------
    # LLM evaluation
    # --------------------------------------------------------

    response = await acompletion(
        model=selected_model,
        messages=messages,
        temperature=0,
        response_format={
            "type": "json_object"
        },
        api_key=provider_api_key,
    )

    # --------------------------------------------------------
    # Extract response
    # --------------------------------------------------------

    message_content = response.choices[0].message.content

    if not message_content:
        raise ValueError(
            "The model returned an empty response."
        )

    try:
        parsed_response = json.loads(
            message_content
        )

    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid JSON returned by model: {error}"
        ) from error

    if not isinstance(parsed_response, dict):
        raise ValueError(
            "The model response must be a JSON object."
        )

    # --------------------------------------------------------
    # Pydantic schema validation
    # --------------------------------------------------------

    # The original claim is trusted input.
    # Do not depend on the LLM reproducing it exactly.

    if "claim" in parsed_response:
        raise ValueError(
            "The model response must not contain a claim field."
        )

    parsed_response["claim"] = claim

    assessment = StructuredClaimAssessment.model_validate(
        parsed_response
    )

    # --------------------------------------------------------
    # Evidence coverage validation
    # --------------------------------------------------------

    validate_evidence_coverage(
        assessment=assessment,
        evidence=evidence,
    )

    # --------------------------------------------------------
    # Deterministic verdict enforcement
    # --------------------------------------------------------

    final_verdict, final_explanation = enforce_final_verdict(
        assessment
    )

    # --------------------------------------------------------
    # Token usage
    # --------------------------------------------------------

    usage = getattr(
        response,
        "usage",
        None,
    )

    input_tokens = (
        getattr(usage, "prompt_tokens", 0) or 0
        if usage
        else 0
    )

    output_tokens = (
        getattr(usage, "completion_tokens", 0) or 0
        if usage
        else 0
    )

    # --------------------------------------------------------
    # Cost estimation
    # --------------------------------------------------------

    try:
        estimated_cost = completion_cost(
            model=selected_model,
            prompt=messages,
            completion=message_content,
        )

    except Exception:
        estimated_cost = None

    # --------------------------------------------------------
    # Return complete result
    # --------------------------------------------------------

    return StructuredClaimEvaluationResult(
        assessment=assessment,
        final_verdict=final_verdict,
        final_explanation=final_explanation,
        model=selected_model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_cost=estimated_cost,
    )

