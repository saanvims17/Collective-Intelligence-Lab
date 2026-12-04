"""Offline structural validation for the byte-based request allowance.

These tests validate byte accounting, not tokenizer accuracy. Provider-reported
usage remains the source of truth for actual token consumption.
"""

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from budget.guard import conservative_input_token_estimate  # noqa: E402


DEFAULT_OVERHEAD_BYTES = 512


@pytest.fixture
def structured_request():
    return {
        "task": {
            "question": "Which explanation is best supported?",
            "evidence": [
                {"source_id": "S1", "text": "The first study reports a positive result."},
                {"source_id": "S2", "text": "A later replication found a smaller effect."},
            ],
        },
        "checkpoint": {
            "completed_step": 2,
            "provisional_answer": "The effect is context-dependent.",
            "uncertainties": ["The sample size in S2 is not stated."],
            "remaining_tasks": ["Compare study populations", "Check limitations"],
        },
        "agent_outputs": [
            {
                "agent_id": "D1",
                "status": "complete",
                "provisional_answer": "Context-dependent",
                "supporting_evidence": ["S1", "S2"],
            },
            {
                "agent_id": "D2",
                "status": "uncertain",
                "provisional_answer": "Insufficient evidence",
                "supporting_evidence": ["S2"],
            },
            {
                "agent_id": "D3",
                "status": "complete",
                "provisional_answer": "Context-dependent",
                "supporting_evidence": ["S1"],
            },
        ],
    }


@pytest.fixture
def response_schema():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "status": {"type": "string", "enum": ["complete", "uncertain"]},
            "provisional_answer": {"type": "string"},
            "supporting_evidence": {
                "type": "array",
                "items": {"type": "string"},
            },
            "uncertainties": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "status",
            "provisional_answer",
            "supporting_evidence",
            "uncertainties",
        ],
    }


def expected_utf8_bytes(payload, schema=None, overhead=DEFAULT_OVERHEAD_BYTES):
    """Independent test-side calculation of the documented byte allowance."""
    payload_json = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":"), default=str
    )
    schema_json = (
        json.dumps(schema, ensure_ascii=False, separators=(",", ":"), default=str)
        if schema is not None
        else ""
    )
    return len(payload_json.encode("utf-8")) + len(schema_json.encode("utf-8")) + overhead


def test_realistic_aggregator_request_matches_exact_utf8_byte_count(
    structured_request, response_schema
):
    actual = conservative_input_token_estimate(
        structured_request, schema=response_schema
    )
    assert actual == expected_utf8_bytes(structured_request, response_schema)


def test_checkpoint_only_and_full_aggregator_request_are_deterministic(
    structured_request
):
    checkpoint = structured_request["checkpoint"]
    first = conservative_input_token_estimate(checkpoint)
    second = conservative_input_token_estimate(checkpoint)
    full = conservative_input_token_estimate(structured_request)

    assert first == second
    assert full > first


def test_schema_bytes_are_included_in_allowance(structured_request, response_schema):
    without_schema = conservative_input_token_estimate(structured_request)
    with_schema = conservative_input_token_estimate(
        structured_request, schema=response_schema
    )

    assert with_schema - without_schema == len(
        json.dumps(
            response_schema, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
    )


def test_multilingual_and_emoji_content_is_counted_as_utf8_bytes():
    payload = {"text": "ನಮಸ್ಕಾರ — café — 🤖"}
    actual = conservative_input_token_estimate(payload, overhead_bytes=0)
    serialized = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":"), default=str
    )

    assert actual == len(serialized.encode("utf-8"))
    assert actual > len(serialized)


def test_zero_overhead_is_supported_and_negative_overhead_is_rejected():
    payload = {"question": "Q"}
    assert conservative_input_token_estimate(payload, overhead_bytes=0) == len(
        b'{"question":"Q"}'
    )
    with pytest.raises(ValueError, match="overhead_bytes cannot be negative"):
        conservative_input_token_estimate(payload, overhead_bytes=-1)


def test_large_evidence_payload_increases_byte_allowance(structured_request):
    baseline = conservative_input_token_estimate(structured_request)
    expanded = {
        **structured_request,
        "additional_context": "Evidence detail " * 2_000,
    }

    assert conservative_input_token_estimate(expanded) > baseline
