"""Offline stress tests for C1 and D structured output contracts.

These tests validate Pydantic/schema behavior only. They do not estimate model
tokens or establish that the configured 350-token output cap is sufficient.
"""

import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.aggregation_schema import AggregationOutput  # noqa: E402
from agent.output_schema import C1StepOutput  # noqa: E402
from checkpoint.schema import CheckpointStatus  # noqa: E402


OUTPUT_MODELS = (C1StepOutput, AggregationOutput)
EXPECTED_FIELDS = {
    "status",
    "completed_step",
    "provisional_answer",
    "supporting_evidence",
    "uncertainties",
    "remaining_tasks",
    "assumptions",
}


def make_payload(model_status=CheckpointStatus.INCOMPLETE):
    return {
        "status": model_status.value,
        "completed_step": "Compared the supplied passages.",
        "provisional_answer": "Mysuru",
        "supporting_evidence": ["S1", "S2"],
        "uncertainties": ["One date detail remains unclear."],
        "remaining_tasks": ["Verify the date."],
        "assumptions": ["The two passages refer to the same event."],
    }


@pytest.mark.parametrize("model", OUTPUT_MODELS)
def test_output_schema_requires_every_contract_field_and_forbids_extras(model):
    schema = model.model_json_schema()

    assert set(schema["properties"]) == EXPECTED_FIELDS
    assert set(schema["required"]) == EXPECTED_FIELDS
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize("model", OUTPUT_MODELS)
def test_output_schema_rejects_missing_required_field(model):
    payload = make_payload()
    payload.pop("uncertainties")

    with pytest.raises(ValidationError):
        model.model_validate(payload)


@pytest.mark.parametrize("model", OUTPUT_MODELS)
def test_output_schema_rejects_unexpected_field(model):
    payload = make_payload()
    payload["private_reasoning_trace"] = "This field must not be accepted."

    with pytest.raises(ValidationError):
        model.model_validate(payload)


@pytest.mark.parametrize("model", OUTPUT_MODELS)
def test_output_schema_round_trips_high_cardinality_and_unicode_content(model):
    payload = make_payload()
    payload["completed_step"] = "Reviewed multilingual evidence: ಕನ್ನಡ, हिंदी, 日本語, and café."
    payload["provisional_answer"] = "Mysuru — ಮೈಸೂರು"
    payload["supporting_evidence"] = [f"S{index:03d}" for index in range(1, 61)]
    payload["uncertainties"] = [
        f"Potential ambiguity {index}: " + ("uncertain context " * 12)
        for index in range(1, 31)
    ]
    payload["remaining_tasks"] = [
        f"Follow-up verification {index}: " + ("check source " * 10)
        for index in range(1, 26)
    ]
    payload["assumptions"] = [
        f"Assumption {index}: " + ("shared event context " * 8)
        for index in range(1, 21)
    ]

    original = model.model_validate(payload)
    serialized = original.model_dump_json()
    restored = model.model_validate_json(serialized)

    assert restored == original
    assert restored.supporting_evidence == payload["supporting_evidence"]
    assert restored.uncertainties == payload["uncertainties"]
    assert restored.remaining_tasks == payload["remaining_tasks"]
    assert restored.assumptions == payload["assumptions"]
    assert "ಮೈಸೂರು" in serialized
    # Record a deterministic payload-size proxy; this is bytes, not tokens.
    assert len(serialized.encode("utf-8")) > 10_000


@pytest.mark.parametrize("model", OUTPUT_MODELS)
def test_output_schema_does_not_silently_truncate_long_field_values(model):
    payload = make_payload()
    long_text = "Evidence detail " * 2_000
    payload["completed_step"] = long_text
    payload["uncertainties"] = [long_text]
    payload["remaining_tasks"] = [long_text]
    payload["assumptions"] = [long_text]

    parsed = model.model_validate(payload)

    assert parsed.completed_step == long_text
    assert parsed.uncertainties == [long_text]
    assert parsed.remaining_tasks == [long_text]
    assert parsed.assumptions == [long_text]
