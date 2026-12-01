
import json
from dataclasses import dataclass

from dotenv import load_dotenv
from litellm import acompletion, completion_cost

from app.config import settings, ENV_FILE


load_dotenv(dotenv_path=ENV_FILE, override=False)


@dataclass
class ExtractedStatement:
    text: str
    statement_type: str
    certainty: str


@dataclass
class RationaleExtractionResult:
    statements: list[ExtractedStatement]
    model: str
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float


def build_extraction_prompt(rationale: str) -> list[dict]:
    system_prompt = """
You are a research assistant performing rationale decomposition.

Your task is to break an AI agent's rationale into individual,
meaningful statements that can be evaluated independently.

Do not evaluate whether statements are true or supported.
Do not add information that is absent from the original rationale.
Do not rewrite statements in a way that changes their meaning.

Classify each statement using exactly one type:

1. direct_factual:
   A statement reporting an observation, measurement, or factual detail.

2. inference:
   A conclusion, interpretation, causal suggestion, or deduction
   drawn from one or more observations.

3. uncertainty:
   A statement expressing missing information, limitations,
   uncertainty, or inability to establish a conclusion.

Classify certainty using exactly one value:

1. asserted:
   The statement is presented as a definite observation or conclusion.

2. hedged:
   The statement uses language such as may, might, could,
   possibly, suggests, or appears.

3. explicitly_uncertain:
   The statement explicitly acknowledges that something is unknown,
   unavailable, or cannot be determined.

Important rules:
- Preserve the original meaning.
- Extract atomic statements.
- A sentence may contain multiple statements.
- Do not omit meaningful reasoning.
- Do not turn an uncertainty statement into a factual assertion.
- Do not classify an inference as direct_factual merely because
  it sounds plausible.
- Preserve uncertainty words and qualifications.
- Avoid duplicate statements.

Return valid JSON in this exact structure:

{
  "statements": [
    {
      "text": "Original or minimally separated statement",
      "type": "direct_factual",
      "certainty": "asserted"
    }
  ]
}
"""

    user_prompt = f"""
Decompose the following agent rationale into individual statements.

Rationale:
{rationale}
"""

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


async def extract_rationale_statements(
    rationale: str,
    model: str | None = None,
) -> RationaleExtractionResult:

    if not rationale or not rationale.strip():
        return RationaleExtractionResult(
            statements=[],
            model=model or settings.DEFAULT_MODEL,
            input_tokens=0,
            output_tokens=0,
            estimated_cost_usd=0.0,
        )

    selected_model = model or settings.DEFAULT_MODEL

    if selected_model.startswith("gemini/"):
        provider_api_key = settings.GEMINI_API_KEY
    else:
        provider_api_key = settings.OPENAI_API_KEY

    if not provider_api_key:
        raise ValueError(
            f"API key is not configured for model: {selected_model}"
        )

    messages = build_extraction_prompt(rationale)

    response = await acompletion(
        model=selected_model,
        api_key=provider_api_key,
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0,
        timeout=settings.REQUEST_TIMEOUT,
    )

    content = response.choices[0].message.content

    if not content:
        raise ValueError("The rationale extractor returned an empty response.")

    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "The rationale extractor returned invalid JSON."
        ) from exc

    raw_statements = parsed.get("statements")

    if not isinstance(raw_statements, list):
        raise ValueError("Response must contain a statements list.")

    valid_types = {
        "direct_factual",
        "inference",
        "uncertainty",
    }

    valid_certainties = {
        "asserted",
        "hedged",
        "explicitly_uncertain",
    }

    statements = []

    for item in raw_statements:
        if not isinstance(item, dict):
            raise ValueError("Each extracted statement must be an object.")

        text = item.get("text")
        statement_type = item.get("type")
        certainty = item.get("certainty")

        if not isinstance(text, str) or not text.strip():
            raise ValueError("Each statement must have non-empty text.")

        if statement_type not in valid_types:
            raise ValueError(
                f"Invalid statement type: {statement_type}"
            )

        if certainty not in valid_certainties:
            raise ValueError(
                f"Invalid certainty classification: {certainty}"
            )

        statements.append(
            ExtractedStatement(
                text=text.strip(),
                statement_type=statement_type,
                certainty=certainty,
            )
        )

    usage = getattr(response, "usage", None)

    input_tokens = getattr(usage, "prompt_tokens", 0) or 0
    output_tokens = getattr(usage, "completion_tokens", 0) or 0

    try:
        estimated_cost = completion_cost(
            completion_response=response
        ) or 0.0
    except Exception:
        estimated_cost = 0.0

    return RationaleExtractionResult(
        statements=statements,
        model=selected_model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_cost_usd=estimated_cost,
    )
