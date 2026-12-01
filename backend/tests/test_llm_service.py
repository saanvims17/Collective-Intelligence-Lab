
import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.schemas import AgentResponse, EvidenceItem
from app.services import llm_service
from app.services.llm_service import build_agent_prompt


# ---------------------------------------------------------
# Shared test data
# ---------------------------------------------------------

OPTIONS = {
    "A": "Strong financial health",
    "B": "Declining business performance",
    "C": "Growth accompanied by rising financial risk",
    "D": "Stable financial performance",
}

EVIDENCE = [
    {
        "id": "E1",
        "content": "Revenue increased by 20%.",
        "source": "Financial report",
    },
    {
        "id": "E2",
        "content": "Net profit increased by 5%.",
        "source": "Financial report",
    },
]

RESPONSE_DATA = {
    "answer": "A",
    "confidence": 0.85,
    "rationale": "Revenue and net profit both increased.",
    "claims": [
        "Revenue increased by 20%.",
        "Net profit increased by 5%.",
    ],
    "evidence_used": ["E1", "E2"],
    "uncertainties": [],
}


# ---------------------------------------------------------
# Test 1: Prompt contains only assigned evidence
# ---------------------------------------------------------

def test_prompt_contains_only_assigned_evidence():

    evidence = [
        EVIDENCE[0],
        EVIDENCE[1],
    ]

    system_prompt, user_prompt = build_agent_prompt(
        question="What does the financial performance indicate?",
        options=OPTIONS,
        evidence=evidence,
    )

    combined_prompt = system_prompt + user_prompt

    assert "E1" in combined_prompt
    assert "E2" in combined_prompt

    assert "E3" not in combined_prompt
    assert "E4" not in combined_prompt
    assert "E5" not in combined_prompt

    assert "ground_truth" not in combined_prompt.lower()
    assert "gold_answer" not in combined_prompt.lower()


# ---------------------------------------------------------
# Test 2: Structured agent response validation
# ---------------------------------------------------------

def test_structured_agent_response():

    response = AgentResponse.model_validate(
        RESPONSE_DATA
    )

    assert response.answer == "A"
    assert response.confidence == 0.85

    assert response.evidence_used == ["E1", "E2"]

    assert len(response.claims) == 2


# ---------------------------------------------------------
# Test 3: Confidence must be between zero and one
# ---------------------------------------------------------

def test_confidence_must_be_between_zero_and_one():

    invalid_response = {
        **RESPONSE_DATA,
        "confidence": 1.5,
    }

    with pytest.raises(ValidationError):
        AgentResponse.model_validate(invalid_response)


# ---------------------------------------------------------
# Test 4: Evidence references must belong to the agent
# ---------------------------------------------------------

def test_response_references_assigned_evidence_only():

    assigned_ids = {"E1", "E2"}

    response_ids = {"E1", "E3"}

    invalid_ids = response_ids - assigned_ids

    assert invalid_ids == {"E3"}

    assert not response_ids.issubset(assigned_ids)


# ---------------------------------------------------------
# Test 5: Pydantic evidence normalization
# ---------------------------------------------------------

def test_pydantic_evidence_normalization():

    evidence = EvidenceItem(
        id="E1",
        content="Revenue increased by 20%.",
        source="Financial report",
    )

    normalized = llm_service.normalize_evidence_item(
        evidence
    )

    assert normalized["id"] == "E1"

    assert normalized["content"] == (
        "Revenue increased by 20%."
    )

    assert normalized["source"] == "Financial report"


# ---------------------------------------------------------
# Test 6: Dictionary evidence normalization
# ---------------------------------------------------------

def test_dictionary_evidence_normalization():

    evidence = {
        "id": "E1",
        "content": "Revenue increased by 20%.",
        "source": "Financial report",
    }

    normalized = llm_service.normalize_evidence_item(
        evidence
    )

    assert normalized == evidence


# ---------------------------------------------------------
# Test 7: Complete LLM service integration
# Uses mocked LLM response; no API call or API cost.
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_generate_response_with_pydantic_evidence():

    evidence = [
        EvidenceItem(
            id="E1",
            content="Revenue increased by 20%.",
            source="Financial report",
        ),
        EvidenceItem(
            id="E2",
            content="Net profit increased by 5%.",
            source="Financial report",
        ),
    ]

    mock_response = {
        **RESPONSE_DATA,
    }

    mock_completion = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps(mock_response)
                )
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=50,
        ),
    )

    captured_messages = {}

    async def mock_acompletion(**kwargs):

        captured_messages["messages"] = kwargs["messages"]

        return mock_completion

    def mock_completion_cost(completion):

        return 0.001

    # Replace actual provider calls with mocked functions.
    monkeypatch = pytest.MonkeyPatch()

    monkeypatch.setattr(
        llm_service,
        "acompletion",
        mock_acompletion,
    )

    monkeypatch.setattr(
        llm_service,
        "completion_cost",
        mock_completion_cost,
    )

    try:

        result = await llm_service.generate_agent_response(
            model="gpt-4o-mini",
            question=(
                "What does the financial performance indicate?"
            ),
            options=OPTIONS,
            evidence=evidence,
        )

    finally:
        monkeypatch.undo()

    # Validate structured response.
    assert result.response.answer == "A"

    assert result.response.confidence == 0.85

    assert result.response.evidence_used == [
        "E1",
        "E2",
    ]

    # Validate token usage.
    assert result.input_tokens == 100

    assert result.output_tokens == 50

    # Validate cost tracking.
    assert result.estimated_cost_usd == 0.001

    # Validate that assigned evidence reached the prompt.
    prompt = str(captured_messages["messages"])

    assert "E1" in prompt

    assert "E2" in prompt

    assert "Revenue increased by 20%" in prompt

    assert "Net profit increased by 5%" in prompt


# ---------------------------------------------------------
# Test 8: Invalid evidence references are rejected
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_generate_response_rejects_unassigned_evidence(
    monkeypatch,
):

    evidence = [
        EvidenceItem(
            id="E1",
            content="Revenue increased by 20%.",
            source="Financial report",
        )
    ]

    invalid_response = {
        **RESPONSE_DATA,
        "evidence_used": ["E1", "E3"],
    }

    mock_completion = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps(invalid_response)
                )
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=50,
        ),
    )

    async def mock_acompletion(**kwargs):
        return mock_completion

    monkeypatch.setattr(
        llm_service,
        "acompletion",
        mock_acompletion,
    )

    with pytest.raises(
        ValueError,
        match="Agent cited unassigned evidence",
    ):

        await llm_service.generate_agent_response(
            model="gpt-4o-mini",
            question="Analyze the financial performance.",
            options=OPTIONS,
            evidence=evidence,
        )
