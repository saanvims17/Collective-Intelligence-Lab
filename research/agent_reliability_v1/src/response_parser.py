"""Strict JSON response parsing for multi-agent benchmark outputs."""
from __future__ import annotations

import json
import math
from typing import Any

VALID_ANSWERS = {"A", "B", "C", "D"}
ALLOWED_FIELDS = {"answer", "confidence", "justification"}


class ResponseParseError(ValueError):
    """Raised when a model response violates the required response schema."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    parsed = {}
    for key, value in pairs:
        if key in parsed:
            raise ResponseParseError(f"Duplicate JSON key: {key}")
        parsed[key] = value
    return parsed


def _reject_nonstandard_constant(value: str) -> None:
    raise ResponseParseError(f"Non-standard JSON numeric constant: {value}")


def parse_agent_response(raw_response: str) -> dict[str, Any]:
    """Parse one strict JSON response into a normalized record.

    The function does not extract JSON from surrounding prose, strip Markdown
    fences, infer answers from rationales, or repair malformed output.
    Provider/API execution failures should be recorded by the caller and must
    not be passed to this parser as if they were model responses.
    """
    result = {
        "predicted_answer": None,
        "confidence": None,
        "justification": None,
        "parse_status": "malformed",
        "parse_error": None,
        "raw_response": raw_response,
    }

    if not isinstance(raw_response, str) or not raw_response.strip():
        result["parse_error"] = "Response must be a non-empty string."
        return result

    try:
        payload = json.loads(
            raw_response,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_nonstandard_constant,
        )
    except (json.JSONDecodeError, ResponseParseError) as exc:
        result["parse_error"] = str(exc)
        return result

    if not isinstance(payload, dict):
        result["parse_error"] = "Top-level JSON value must be an object."
        return result

    missing = ALLOWED_FIELDS - payload.keys()
    unexpected = payload.keys() - ALLOWED_FIELDS

    if missing:
        result["parse_error"] = (
            "Missing required field(s): " + ", ".join(sorted(missing))
        )
        return result

    if unexpected:
        result["parse_error"] = (
            "Unexpected field(s): " + ", ".join(sorted(unexpected))
        )
        return result

    answer = payload["answer"]
    if not isinstance(answer, str):
        result["parse_error"] = "Field 'answer' must be a string."
        return result

    answer = answer.strip().upper()
    if answer not in VALID_ANSWERS | {"ABSTAIN"}:
        result["parse_error"] = (
            "Field 'answer' must be A, B, C, D, or ABSTAIN."
        )
        return result

    confidence = payload["confidence"]
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not math.isfinite(confidence)
        or not 0 <= confidence <= 1
    ):
        result["parse_error"] = (
            "Field 'confidence' must be a finite number between 0 and 1."
        )
        return result

    justification = payload["justification"]
    if not isinstance(justification, str) or not justification.strip():
        result["parse_error"] = (
            "Field 'justification' must be a non-empty string."
        )
        return result

    result.update({
        "predicted_answer": answer,
        "confidence": float(confidence),
        "justification": justification.strip(),
        "parse_status": "valid",
    })
    return result
