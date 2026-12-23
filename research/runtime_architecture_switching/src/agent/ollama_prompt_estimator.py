"""Offline Qwen3.5 prompt rendering and token estimation for local Ollama.

This estimates the rendered chat-message prompt using the exact tokenizer and
chat template blobs pinned by the approved local model manifest. It does not
claim to reproduce Ollama/MLX internal prompt accounting. Ollama's
prompt_eval_count remains the authoritative observed usage after a request.

The JSON output schema passed through Ollama's `format` field is deliberately
not added to this count: it is not a chat message and its internal treatment
by the runner is not established here.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any


TOKENIZER_BLOB = (
    "sha256-5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42"
)
TOKENIZER_CONFIG_BLOB = (
    "sha256-316230d6a809701f4db5ea8f8fc862bc3a6f3229c937c174e674ff3ca0a64ac8"
)
TOKENIZER_SHA256 = TOKENIZER_BLOB.removeprefix("sha256-")
TOKENIZER_CONFIG_SHA256 = TOKENIZER_CONFIG_BLOB.removeprefix("sha256-")


class PromptEstimatorError(RuntimeError):
    """Raised when pinned tokenizer assets or prompt rendering are invalid."""


@dataclass(frozen=True)
class PromptEstimate:
    token_count: int
    rendered_characters: int


def _verified_blob(blob_dir: Path, filename: str, expected_sha256: str) -> Path:
    path = blob_dir / filename
    if not path.is_file():
        raise PromptEstimatorError(f"Required Ollama tokenizer blob is missing: {filename}")
    actual = sha256(path.read_bytes()).hexdigest()
    if actual != expected_sha256:
        raise PromptEstimatorError(f"SHA-256 mismatch for Ollama tokenizer blob: {filename}")
    return path


def _select_chat_template(value: Any) -> str:
    if isinstance(value, str) and value:
        return value
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and item.get("name") == "default":
                template = item.get("template")
                if isinstance(template, str) and template:
                    return template
        for item in value:
            if isinstance(item, dict) and isinstance(item.get("template"), str):
                return item["template"]
    raise PromptEstimatorError("Tokenizer config does not contain a usable chat_template.")


def _raise_template_exception(message: str) -> None:
    raise PromptEstimatorError(str(message))


def _json_filter(value: Any, **kwargs: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class OllamaPromptEstimator:
    """Render messages with the pinned Qwen template and count exact tokenizer IDs."""

    def __init__(
        self,
        *,
        tokenizer: Any,
        chat_template: str,
        enable_thinking: bool = False,
    ) -> None:
        try:
            from jinja2 import Environment
        except ImportError as exc:
            raise PromptEstimatorError(
                "Jinja2 is required for local Ollama chat-template rendering."
            ) from exc
        if not isinstance(chat_template, str) or not chat_template:
            raise ValueError("chat_template must be a non-empty string.")
        self._tokenizer = tokenizer
        environment = Environment()
        environment.filters["tojson"] = _json_filter
        self._template = environment.from_string(chat_template)
        self._enable_thinking = enable_thinking

    @classmethod
    def from_ollama_cache(
        cls,
        *,
        blob_dir: Path | None = None,
        enable_thinking: bool = False,
    ) -> "OllamaPromptEstimator":
        try:
            from tokenizers import Tokenizer
        except ImportError as exc:
            raise PromptEstimatorError(
                "The tokenizers package is required for local prompt estimation."
            ) from exc

        resolved_blob_dir = blob_dir or (Path.home() / ".ollama" / "models" / "blobs")
        tokenizer_path = _verified_blob(
            resolved_blob_dir, TOKENIZER_BLOB, TOKENIZER_SHA256
        )
        config_path = _verified_blob(
            resolved_blob_dir, TOKENIZER_CONFIG_BLOB, TOKENIZER_CONFIG_SHA256
        )
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
            template = _select_chat_template(config.get("chat_template"))
            tokenizer = Tokenizer.from_file(str(tokenizer_path))
        except PromptEstimatorError:
            raise
        except Exception as exc:
            raise PromptEstimatorError(
                f"Unable to load pinned Qwen tokenizer assets: {exc}"
            ) from exc
        return cls(
            tokenizer=tokenizer,
            chat_template=template,
            enable_thinking=enable_thinking,
        )

    def render(self, messages: list[dict[str, str]]) -> str:
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages must be a non-empty list.")
        for index, message in enumerate(messages):
            if (
                not isinstance(message, dict)
                or not isinstance(message.get("role"), str)
                or not isinstance(message.get("content"), str)
            ):
                raise ValueError(
                    f"messages[{index}] must contain string role and content fields."
                )
        try:
            return self._template.render(
                messages=messages,
                add_generation_prompt=True,
                enable_thinking=self._enable_thinking,
                tools=None,
                raise_exception=_raise_template_exception,
                strftime_now=lambda fmt: "",
            )
        except Exception as exc:
            raise PromptEstimatorError(f"Qwen chat-template rendering failed: {exc}") from exc

    def estimate(self, messages: list[dict[str, str]]) -> PromptEstimate:
        rendered = self.render(messages)
        try:
            encoded = self._tokenizer.encode(
                rendered,
                add_special_tokens=False,
            )
            token_ids = encoded.ids
        except Exception as exc:
            raise PromptEstimatorError(f"Qwen prompt tokenization failed: {exc}") from exc
        if not isinstance(token_ids, list):
            raise PromptEstimatorError("Tokenizer returned an invalid token ID sequence.")
        return PromptEstimate(
            token_count=len(token_ids),
            rendered_characters=len(rendered),
        )
