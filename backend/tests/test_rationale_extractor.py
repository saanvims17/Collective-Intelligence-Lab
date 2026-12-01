
import asyncio
import json
from types import SimpleNamespace

import pytest

from app.services import rationale_extractor


def test_empty_rationale_does_not_call_model(monkeypatch):
    async def fake_completion(**kwargs):
        raise AssertionError("Model should not be called.")

    monkeypatch.setattr(
        rationale_extractor,
        "acompletion",
        fake_completion,
    )

    result = asyncio.run(
        rationale_extractor.extract_rationale_statements(" ")
    )

    assert result.statements == []
    assert result.input_tokens == 0
    assert result.output_tokens == 0


def test_extraction_prompt_contains_rationale():
    rationale = (
        "Revenue increased, but rising debt suggests financial risk."
    )

    messages = rationale_extractor.build_extraction_prompt(rationale)

    assert rationale in messages[1]["content"]
    assert "direct_factual" in messages[0]["content"]
    assert "inference" in messages[0]["content"]
    assert "uncertainty" in messages[0]["content"]


@pytest.mark.asyncio
async def test_successful_statement_extraction(monkeypatch):
    mock_content = {
        "statements": [
            {
                "text": "Revenue increased by 20%.",
                "type": "direct_factual",
                "certainty": "asserted",
            },
            {
                "text": "Increasing debt suggests financial risk.",
                "type": "inference",
                "certainty": "hedged",
            },
        ]
    }

    async def fake_completion(**kwargs):
        assert kwargs["model"] == "gpt-4o-mini"
        assert kwargs["api_key"] is not None
        assert kwargs["temperature"] == 0

        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(mock_content)
                    )
                )
            ],
            usage=SimpleNamespace(
                prompt_tokens=100,
                completion_tokens=50,
            ),
        )

    monkeypatch.setattr(
        rationale_extractor,
        "acompletion",
        fake_completion,
    )

    monkeypatch.setattr(
        rationale_extractor.settings,
        "OPENAI_API_KEY",
        "test-key",
    )

    monkeypatch.setattr(
        rationale_extractor.settings,
        "DEFAULT_MODEL",
        "gpt-4o-mini",
    )

    monkeypatch.setattr(
        rationale_extractor,
        "completion_cost",
        lambda **kwargs: 0.001,
        raising=False,
    )

    result = await rationale_extractor.extract_rationale_statements(
        "Revenue increased by 20%, and increasing debt suggests risk."
    )

    assert len(result.statements) == 2

    assert result.statements[0].statement_type == "direct_factual"
    assert result.statements[0].certainty == "asserted"

    assert result.statements[1].statement_type == "inference"
    assert result.statements[1].certainty == "hedged"

    assert result.input_tokens == 100
    assert result.output_tokens == 50
    assert result.estimated_cost_usd == 0.001


@pytest.mark.asyncio
async def test_invalid_statement_type_is_rejected(monkeypatch):
    mock_content = {
        "statements": [
            {
                "text": "Revenue increased.",
                "type": "unknown_type",
                "certainty": "asserted",
            }
        ]
    }

    async def fake_completion(**kwargs):
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(mock_content)
                    )
                )
            ],
            usage=None,
        )

    monkeypatch.setattr(
        rationale_extractor,
        "acompletion",
        fake_completion,
    )

    monkeypatch.setattr(
        rationale_extractor.settings,
        "OPENAI_API_KEY",
        "test-key",
    )

    with pytest.raises(ValueError, match="Invalid statement type"):
        await rationale_extractor.extract_rationale_statements(
            "Revenue increased."
        )


@pytest.mark.asyncio
async def test_invalid_certainty_is_rejected(monkeypatch):
    mock_content = {
        "statements": [
            {
                "text": "Revenue increased.",
                "type": "direct_factual",
                "certainty": "maybe",
            }
        ]
    }

    async def fake_completion(**kwargs):
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(mock_content)
                    )
                )
            ],
            usage=None,
        )

    monkeypatch.setattr(
        rationale_extractor,
        "acompletion",
        fake_completion,
    )

    monkeypatch.setattr(
        rationale_extractor.settings,
        "OPENAI_API_KEY",
        "test-key",
    )

    with pytest.raises(ValueError, match="Invalid certainty"):
        await rationale_extractor.extract_rationale_statements(
            "Revenue increased."
        )
