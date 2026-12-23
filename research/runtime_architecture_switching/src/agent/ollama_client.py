"""Minimal HTTP client for the local Ollama chat API."""
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json

from .ollama_config import OllamaConfig


class OllamaAPIError(RuntimeError):
    """Raised when the local Ollama endpoint returns an invalid response."""


class OllamaChatClient:
    def __init__(self, config: OllamaConfig, opener: Any | None = None) -> None:
        self.config = config
        self._opener = opener or urlopen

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
