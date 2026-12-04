"""Exact input-token counting through the OpenAI Responses API."""

from typing import Any, Type

from pydantic import BaseModel


def count_structured_input_tokens(
    *,
    client: Any,
    model: str,
    request_input: list[dict[str, Any]],
    output_model: Type[BaseModel],
    previous_response_id: str | None = None,
) -> int:
    """Count the same structured request before generation; never estimate bytes.

    This makes a separate Responses input-token-count API request. It does not
    generate a model response. The supplied schema mirrors the JSON-schema
    structured output passed to Responses.parse.
    """
    responses = getattr(client, "responses", None)
    input_tokens_resource = getattr(responses, "input_tokens", None)
    count_method = getattr(input_tokens_resource, "count", None)
    if not callable(count_method):
        raise RuntimeError(
            "Exact input-token counting is required for budget-controlled runs. "
            "The client must expose responses.input_tokens.count."
        )

    count_args: dict[str, Any] = {
        "model": model,
        "input": request_input,
        "text": {
            "format": {
                "type": "json_schema",
                "name": output_model.__name__,
                "schema": output_model.model_json_schema(),
                "strict": True,
            }
        },
    }
    if previous_response_id is not None:
        count_args["previous_response_id"] = previous_response_id

    result = count_method(**count_args)
    token_count = getattr(result, "input_tokens", None)
    if not isinstance(token_count, int) or token_count < 0:
        raise RuntimeError(
            "OpenAI input-token counting returned no valid input_tokens value."
        )
    return token_count
