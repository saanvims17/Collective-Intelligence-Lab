"""Minimal HTTP client for the local Ollama chat API."""
import json
import re
import subprocess
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import (
    HTTPRedirectHandler,
    ProxyHandler,
    Request,
    build_opener,
)

from .ollama_config import OllamaConfig


class OllamaAPIError(RuntimeError):
    """Raised when the local Ollama endpoint returns an invalid response."""


class _NoRedirectHandler(HTTPRedirectHandler):
    """Refuse redirects so a loopback Ollama client cannot leave localhost."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def open_local_url(request: Request, *, timeout: float):
    """Open a local Ollama request without environment proxies or redirects."""
    opener = build_opener(ProxyHandler({}), _NoRedirectHandler())
    return opener.open(request, timeout=timeout)


class OllamaChatClient:
    def __init__(self, config: OllamaConfig, opener: Any | None = None) -> None:
        self.config = config
        self._opener = opener or open_local_url

    def verify_model_digest(self) -> str:
        """Verify the served model tag resolves to the pinned immutable digest."""
        request = Request(
            self.config.base_url.rstrip("/") + "/api/tags",
            headers={"Accept": "application/json"},
            method="GET",
        )
        try:
            with self._opener(request, timeout=self.config.timeout_seconds) as response:
                raw = response.read()
        except (HTTPError, URLError, TimeoutError) as exc:
            raise OllamaAPIError(f"Ollama model identity check failed: {exc}") from exc
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OllamaAPIError("Ollama /api/tags returned a non-JSON response.") from exc
        models = payload.get("models") if isinstance(payload, dict) else None
        if not isinstance(models, list):
            raise OllamaAPIError("Ollama /api/tags response is missing its models list.")
        matches = [
            item for item in models
            if isinstance(item, dict)
            and self.config.model in {item.get("name"), item.get("model")}
        ]
        if len(matches) != 1:
            raise OllamaAPIError(
                f"Expected exactly one installed model matching {self.config.model!r}; "
                f"found {len(matches)}."
            )
        actual_digest = matches[0].get("digest")
        if not isinstance(actual_digest, str) or actual_digest != self.config.expected_model_digest:
            raise OllamaAPIError(
                "Ollama model digest mismatch: served model does not match the pinned digest."
            )
        return actual_digest

    @property
    def requires_tokenizer_preflight(self) -> bool:
        """Whether this config requires an exact pre-dispatch token count."""
        return self.config.require_tokenizer_preflight

    def _discover_runner_port(self) -> int:
        """Find the one loaded local runner for the pinned model."""
        result = subprocess.run(
            ["ps", "-axo", "pid,command"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        matches = re.findall(
            r"ollama runner --model " + re.escape(self.config.model)
            + r" --port (\d+)",
            result.stdout,
        )
        if len(matches) != 1:
            raise OllamaAPIError(
                "Expected exactly one loaded Ollama runner for "
                f"{self.config.model}; found {len(matches)}."
            )
        return int(matches[0])

    def preflight_input_token_count(
        self,
        *,
        messages: list[dict[str, str]],
        output_schema: dict,
    ) -> int:
        """Render through Ollama itself, then tokenize before any generation.

        Ollama's chat debug-render path returns the exact rendered prompt
        without invoking model generation. Structured-output format is passed
        unchanged; Ollama applies it as generation constraints rather than
        appending it to the rendered prompt. The runner tokenizer counts the
        rendered prompt using the active model tokenizer.
        """
        payload = {
            "model": self.config.model,
            "messages": messages,
            "stream": False,
            "think": self.config.think,
            "format": output_schema,
            "keep_alive": self.config.keep_alive,
            "options": {
                "temperature": self.config.temperature,
                "num_ctx": self.config.num_ctx,
                "num_predict": self.config.max_output_tokens,
            },
            "_debug_render_only": True,
        }
        request = Request(
            self.config.base_url.rstrip("/") + "/api/chat",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self._opener(request, timeout=self.config.timeout_seconds) as response:
                rendered_response = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OllamaAPIError(f"Ollama prompt-render preflight failed: {exc}") from exc

        debug_info = (
            rendered_response.get("_debug_info")
            if isinstance(rendered_response, dict) else None
        )
        prompt = (
            debug_info.get("rendered_template")
            if isinstance(debug_info, dict) else None
        )
        if not isinstance(prompt, str) or not prompt:
            raise OllamaAPIError(
                "Ollama debug-render response did not include rendered_template."
            )

        port = self._discover_runner_port()
        tokenize_request = Request(
            f"http://127.0.0.1:{port}/v1/tokenize",
            data=prompt.encode("utf-8"),
            headers={"Content-Type": "text/plain"},
            method="POST",
        )
        try:
            with self._opener(tokenize_request, timeout=self.config.timeout_seconds) as response:
                tokens = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OllamaAPIError(f"Ollama tokenizer preflight failed: {exc}") from exc
        if not isinstance(tokens, list) or not all(type(token) is int for token in tokens):
            raise OllamaAPIError("Ollama runner tokenizer returned an invalid token-ID array.")
        return len(tokens)

    def chat(self, *, messages: list[dict[str, str]], output_schema: dict) -> dict:
        payload = {
            "model": self.config.model,
            "messages": messages,
            "stream": False,
            "think": self.config.think,
            "format": output_schema,
            "keep_alive": self.config.keep_alive,
            "options": {
                "temperature": self.config.temperature,
                "num_ctx": self.config.num_ctx,
                "num_predict": self.config.max_output_tokens,
            },
        }
        request = Request(
            self.config.base_url.rstrip("/") + "/api/chat",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self._opener(request, timeout=self.config.timeout_seconds) as response:
                raw = response.read()
        except (HTTPError, URLError, TimeoutError) as exc:
            raise OllamaAPIError(f"Ollama chat request failed: {exc}") from exc
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OllamaAPIError("Ollama returned a non-JSON response.") from exc
        if not isinstance(result, dict):
            raise OllamaAPIError("Ollama response must be a JSON object.")
        return result
