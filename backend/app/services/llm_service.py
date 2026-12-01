
import json
import os

from dataclasses import dataclass
from typing import Any

from dotenv import load_dotenv
from litellm import acompletion, completion_cost

from app.config import settings, ENV_FILE
from app.schemas import AgentResponse

from dotenv import load_dotenv
from app.config import settings, ENV_FILE

load_dotenv(ENV_FILE)

if settings.OPENAI_API_KEY:
    os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY

if settings.GEMINI_API_KEY:
    os.environ["GEMINI_API_KEY"] = settings.GEMINI_API_KEY


# Load provider credentials from backend/.env
load_dotenv(ENV_FILE)

if settings.OPENAI_API_KEY:
    os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY

if settings.GEMINI_API_KEY:
    os.environ["GEMINI_API_KEY"] = settings.GEMINI_API_KEY


@dataclass
class LLMCallResult:
    """Response and usage information from an LLM call."""

    response: AgentResponse
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_cost_usd: float | None = None


def normalize_evidence_item(item: Any) -> dict:
    """
    Convert either a Pydantic EvidenceItem or a dictionary
    into one consistent evidence representation.
    """

    if hasattr(item, "model_dump"):
        item = item.model_dump()

    elif not isinstance(item, dict):
        item = {
            "id": item.id,
            "content": item.content,
            "source": getattr(item, "source", "Unknown source"),
        }

    if "id" not in item or "content" not in item:
        raise ValueError("Evidence must contain id and content.")

    return {
        "id": item["id"],
        "content": item["content"],
        "source": item.get("source", "Unknown source"),
    }


def build_agent_prompt(question, options, evidence):
    """
    Build an independent agent prompt using only assigned evidence.
    """

    normalized_evidence = [
        normalize_evidence_item(item)
        for item in evidence
    ]

    evidence_text = "\n".join(
        f"{item['id']}: {item['content']} "
        f"(Source: {item['source']})"
        for item in normalized_evidence
    )

    system_prompt = """
You are an independent analytical agent participating in a
multi-agent research experiment.

Analyze only the evidence provided to you.

Do not assume access to information that has not been provided.
Do not communicate with other agents.
Do not invent evidence.

Return a valid JSON object containing:
- answer: one of the available option labels
- confidence: a number between 0 and 1
- rationale: a concise explanation
- claims: a list of factual claims supported by the evidence
- evidence_used: IDs of the evidence items actually used
- uncertainties: a list of relevant uncertainties

Do not reveal private chain-of-thought reasoning.
Provide only a concise rationale.
"""

    user_prompt = f"""
Question:
{question}

Available options:
{json.dumps(options, indent=2)}

Evidence assigned to you:
{evidence_text}

Analyze the evidence independently and return your answer as JSON.
"""

    return system_prompt, user_prompt


async def generate_agent_response(
    model: str,
    question: str,
    options: dict[str, str],
    evidence: list[Any],
) -> LLMCallResult:
    """
    Generate and validate an independent agent response.
    Supports Pydantic EvidenceItem objects and dictionaries.
    """

    if not model:
        raise ValueError("An LLM model must be specified.")

    if not options:
        raise ValueError("At least one answer option is required.")

    # Normalize evidence BEFORE accessing its fields.
    normalized_evidence = [
        normalize_evidence_item(item)
        for item in evidence
    ]

    evidence_ids = [
        item["id"]
        for item in normalized_evidence
    ]

    if len(evidence_ids) != len(set(evidence_ids)):
        raise ValueError("Duplicate evidence IDs supplied.")

    system_prompt, user_prompt = build_agent_prompt(
        question=question,
        options=options,
        evidence=normalized_evidence,
    )

    try:
        completion = await acompletion(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            timeout=settings.REQUEST_TIMEOUT,
        )

    except Exception as exc:
        raise RuntimeError(
            f"LLM request failed ({type(exc).__name__}). "
            "Check provider configuration, model access and API quota."
        ) from exc

    content = completion.choices[0].message.content

    if not content:
        raise ValueError("The LLM returned an empty response.")

    try:
        response_data = json.loads(content)

    except json.JSONDecodeError as exc:
        raise ValueError(
            "The LLM returned invalid JSON."
        ) from exc

    agent_response = AgentResponse.model_validate(
        response_data
    )

    if agent_response.answer not in options:
        raise ValueError(
            f"Invalid answer label: {agent_response.answer}"
        )

    assigned_ids = set(evidence_ids)

    invalid_ids = (
        set(agent_response.evidence_used) - assigned_ids
    )

    if invalid_ids:
        raise ValueError(
            f"Agent cited unassigned evidence: {invalid_ids}"
        )

    usage = completion.usage

    input_tokens = (
        usage.prompt_tokens if usage else None
    )

    output_tokens = (
        usage.completion_tokens if usage else None
    )

    estimated_cost = None

    try:
        estimated_cost = float(completion_cost(completion))
    except Exception:
        estimated_cost = None

    return LLMCallResult(
        response=agent_response,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_cost_usd=estimated_cost,
    )
