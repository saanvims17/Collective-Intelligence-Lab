"""Exact input-token counting through the OpenAI Responses API."""

from typing import Any

from openai.lib._parsing._responses import type_to_text_format_param
from pydantic import BaseModel


def count_structured_input_tokens(
    *,
    client: Any,
    model: str,
    request_input: list[dict[str, Any]],
    output_model: type[BaseModel],
    previous_response_id: str | None = None,
    reasoning_effort: str | None = None,
) -> int:
    """Count the input using the same strict schema as responses.parse.

    This makes a separate Responses input-token-count API request.
    It does not generate a model response.

    The schema is produced by the same OpenAI SDK helper used internally
    by responses.parse(text_format=output_model).
    """
    responses = getattr(client, "responses", None)
    input_tokens_resource = getattr(responses, "input_tokens", None)
    count_method = getattr(input_tokens_resource, "count", None)

    if not callable(count_method):
        raise RuntimeError(
            "Exact input-token counting is required for budget-controlled runs. "
            "The client must expose responses.input_tokens.count."
        )

    try:
        text_format = type_to_text_format_param(output_model)
    except (TypeError, ValueError, AssertionError) as exc:
        raise RuntimeError(
            "Could not construct the strict structured-output schema "
            "using the OpenAI SDK."
        ) from exc

    count_args: dict[str, Any] = {
        "model": model,
        "input": request_input,
        "text": {
            "format": text_format,
        },
    }

    if previous_response_id is not None:
        count_args["previous_response_id"] = previous_response_id
    if reasoning_effort is not None:
        count_args["reasoning"] = {"effort": reasoning_effort}

    result = count_method(**count_args)
    token_count = getattr(result, "input_tokens", None)

    # bool is a subclass of int in Python, so isinstance() is insufficient.
    if type(token_count) is not int or token_count < 0:
        raise RuntimeError(
            "OpenAI input-token counting returned no valid input_tokens value."
        )

    return token_count
