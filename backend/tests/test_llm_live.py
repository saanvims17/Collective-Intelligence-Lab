
import pytest

from app.config import settings
from app.services.llm_service import generate_agent_response


@pytest.mark.asyncio
async def test_openai_connection():

    if not settings.OPENAI_API_KEY:
        pytest.skip("OpenAI API key is not configured.")

    result = await generate_agent_response(
        model=settings.DEFAULT_MODEL,

        question=(
            "What does the company's financial "
            "performance indicate?"
        ),

        options={
            "A": "Strong financial health",
            "B": "Declining business performance",
            "C": "Growth accompanied by rising financial risk",
            "D": "Stable financial performance",
        },

        evidence=[
            {
                "id": "E1",
                "content": "Revenue increased by 20%.",
            },
            {
                "id": "E2",
                "content": "Net profit increased by 5%.",
            },
            {
                "id": "E3",
                "content": "Operating cash flow decreased by 30%.",
            },
            {
                "id": "E4",
                "content": "Total debt increased by 35%.",
            },
        ],
    )

    assert result.response.answer in ["A", "B", "C", "D"]

    assert 0 <= result.response.confidence <= 1

    assert set(result.response.evidence_used).issubset(
        {"E1", "E2", "E3", "E4"}
    )

    assert result.input_tokens is None or result.input_tokens > 0

    assert result.output_tokens is None or result.output_tokens > 0

    print("\nOPENAI CONNECTION SUCCESSFUL")
    print("Model:", settings.DEFAULT_MODEL)
    print("Answer:", result.response.answer)
    print("Confidence:", result.response.confidence)
    print("Rationale:", result.response.rationale)
    print("Evidence used:", result.response.evidence_used)
    print("Input tokens:", result.input_tokens)
    print("Output tokens:", result.output_tokens)
    print("Estimated cost USD:", result.estimated_cost_usd)
