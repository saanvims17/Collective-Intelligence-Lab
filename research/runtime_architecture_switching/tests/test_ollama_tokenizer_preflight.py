"""Offline tests for Ollama-native render + runner-tokenizer preflight."""

import json
from io import BytesIO

import pytest

from agent.ollama_client import OllamaAPIError, OllamaChatClient
from agent.ollama_config import OllamaConfig


class FakeHTTPResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self._body


def test_preflight_uses_ollama_debug_render_then_runner_tokenizer():
    calls = []
    schema = {"type": "object", "required": ["answer"]}

    def fake_opener(request, *, timeout):
        calls.append(request)
        if request.full_url.endswith("/api/chat"):
            payload = json.loads(request.data.decode("utf-8"))
            assert payload["_debug_render_only"] is True
            assert payload["messages"] == [
                {"role": "system", "content": "system prompt"},
                {"role": "user", "content": "user prompt"},
            ]
            assert payload["format"] == schema
            assert payload["think"] is False
            assert payload["options"]["num_ctx"] == 4096
            return FakeHTTPResponse(
                {"_debug_info": {"rendered_template": "<rendered qwen prompt>"}}
            )

        assert request.full_url == "http://127.0.0.1:5555/v1/tokenize"
        assert request.data == b"<rendered qwen prompt>"
        assert request.get_header("Content-type") == "text/plain"
        return FakeHTTPResponse([101, 202, 303, 404])

    client = OllamaChatClient(OllamaConfig(), opener=fake_opener)
    client._discover_runner_port = lambda: 5555

    count = client.preflight_input_token_count(
        messages=[
            {"role": "system", "content": "system prompt"},
            {"role": "user", "content": "user prompt"},
        ],
        output_schema=schema,
    )

    assert count == 4
    assert len(calls) == 2
    assert calls[0].full_url.endswith("/api/chat")
    assert calls[1].full_url.endswith("/v1/tokenize")


def test_preflight_rejects_missing_debug_rendered_prompt():
    def fake_opener(request, *, timeout):
        return FakeHTTPResponse({"message": {"role": "assistant"}})

    client = OllamaChatClient(OllamaConfig(), opener=fake_opener)
    with pytest.raises(OllamaAPIError, match="rendered_template"):
        client.preflight_input_token_count(
            messages=[{"role": "user", "content": "fixture"}],
            output_schema={"type": "object"},
        )


def test_preflight_rejects_invalid_tokenizer_response():
    def fake_opener(request, *, timeout):
        if request.full_url.endswith("/api/chat"):
            return FakeHTTPResponse(
                {"_debug_info": {"rendered_template": "rendered"}}
            )
        return FakeHTTPResponse({"tokens": [1, 2, 3]})

    client = OllamaChatClient(OllamaConfig(), opener=fake_opener)
    client._discover_runner_port = lambda: 5555

    with pytest.raises(OllamaAPIError, match="invalid token-ID array"):
        client.preflight_input_token_count(
            messages=[{"role": "user", "content": "fixture"}],
            output_schema={"type": "object"},
        )


def test_tokenizer_preflight_is_opt_in_and_protocol_1_0_default_is_unchanged():
    legacy_client = OllamaChatClient(OllamaConfig())
    amended_client = OllamaChatClient(
        OllamaConfig(require_tokenizer_preflight=True)
    )

    assert legacy_client.requires_tokenizer_preflight is False
    assert amended_client.requires_tokenizer_preflight is True
