
import asyncio
import json
from types import SimpleNamespace

import pytest

from app.schemas import EvidenceItem
from app.services import claim_evaluator


# ==================================================
# TEST 1: PROMPT USES ONLY ASSIGNED EVIDENCE
# ==================================================

def test_prompt_contains_only_assigned_evidence():

    evidence = [
        EvidenceItem(
            id="E1",
            content="Revenue increased by 20%."
        )
    ]

    system_prompt, user_prompt = (
        claim_evaluator.build_claim_evaluation_prompt(
            claims=["Revenue increased."],
            evidence=evidence,
        )
    )

    assert "Revenue increased by 20%" in user_prompt
    assert "E1" in user_prompt
    assert "Revenue increased." in user_prompt

    assert "ground-truth answer" in system_prompt
    assert "other agents" in system_prompt


# ==================================================
# TEST 2: EMPTY CLAIMS DO NOT CALL THE MODEL
# ==================================================

def test_empty_claims_do_not_call_model(monkeypatch):

    async def unexpected_call(**kwargs):
        raise AssertionError("LLM should not be called.")

    monkeypatch.setattr(
        claim_evaluator,
        "acompletion",
        unexpected_call,
    )

    async def run_test():

        result = await claim_evaluator.evaluate_claims(
            claims=[],
            evidence=[],
        )

        assert result.assessments == []
        assert result.input_tokens == 0
        assert result.output_tokens == 0

    asyncio.run(run_test())


# ==================================================
# TEST 3: VALID MOCKED EVALUATION
# ==================================================

@pytest.mark.asyncio
async def test_evaluate_claims_with_mocked_response(monkeypatch):

    evidence = [
        EvidenceItem(
            id="E1",
            content="Revenue increased by 20%."
        )
    ]

    mocked_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps({
                        "assessments": [
                            {
                                "claim": "Revenue increased.",
                                "verdict": "supported",
                                "supporting_evidence_ids": ["E1"],
                                "contradicting_evidence_ids": [],
                                "explanation": (
                                    "E1 directly supports revenue growth."
                                ),
                            }
                        ]
                    })
                )
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=50,
        ),
    )

    async def mock_acompletion(**kwargs):

        assert kwargs["api_key"] is not None
        assert kwargs["model"] == "gpt-4o-mini"

        return mocked_response

    monkeypatch.setattr(
        claim_evaluator,
        "acompletion",
        mock_acompletion,
    )

    monkeypatch.setattr(
        claim_evaluator,
        "completion_cost",
        lambda **kwargs: 0.0001,
    )

    result = await claim_evaluator.evaluate_claims(
        claims=["Revenue increased."],
        evidence=evidence,
    )

    assert len(result.assessments) == 1
    assert result.assessments[0].verdict == "supported"
    assert result.assessments[0].supporting_evidence_ids == ["E1"]

    assert result.input_tokens == 100
    assert result.output_tokens == 50
    assert result.estimated_cost_usd == 0.0001


# ==================================================
# TEST 4: REJECT UNASSIGNED EVIDENCE
# ==================================================

@pytest.mark.asyncio
async def test_rejects_unassigned_evidence(monkeypatch):

    evidence = [
        EvidenceItem(
            id="E1",
            content="Revenue increased by 20%."
        )
    ]

    mocked_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps({
                        "assessments": [
                            {
                                "claim": "Revenue increased.",
                                "verdict": "supported",
                                "supporting_evidence_ids": ["E99"],
                                "contradicting_evidence_ids": [],
                                "explanation": "Invalid reference."
                            }
                        ]
                    })
                )
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=50,
        ),
    )

    async def mock_acompletion(**kwargs):
        return mocked_response

    monkeypatch.setattr(
        claim_evaluator,
        "acompletion",
        mock_acompletion,
    )

    monkeypatch.setattr(
        claim_evaluator,
        "completion_cost",
        lambda **kwargs: 0.0001,
    )

    with pytest.raises(
        ValueError,
        match="unassigned evidence"
    ):

        await claim_evaluator.evaluate_claims(
            claims=["Revenue increased."],
            evidence=evidence,
        )


# ==================================================
# TEST 5: REJECT MISSING CLAIM ASSESSMENT
# ==================================================

@pytest.mark.asyncio
async def test_rejects_missing_claim_assessment(monkeypatch):

    evidence = [
        EvidenceItem(
            id="E1",
            content="Revenue increased by 20%."
        )
    ]

    mocked_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps({
                        "assessments": []
                    })
                )
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=50,
        ),
    )

    async def mock_acompletion(**kwargs):
        return mocked_response

    monkeypatch.setattr(
        claim_evaluator,
        "acompletion",
        mock_acompletion,
    )

    with pytest.raises(
        ValueError,
        match="exactly one assessment"
    ):

        await claim_evaluator.evaluate_claims(
            claims=["Revenue increased."],
            evidence=evidence,
        )
