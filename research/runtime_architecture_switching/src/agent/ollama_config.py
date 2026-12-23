"""Pinned local Ollama configuration for the runtime-switching study.

This module is deliberately separate from all OpenAI configuration.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class OllamaConfig:
    base_url: str = "http://localhost:11434"
    model: str = "qwen3.5:9b"
    keep_alive: str = "5m"
    num_ctx: int = 4096
    # Actual model-token ceiling, reconciled with Ollama prompt_eval_count.
    max_input_tokens_per_call: int = 3072
    # Separate serialized-request safety ceiling; this is measured in bytes.
    max_request_bytes_per_call: int = 16384
    max_output_tokens: int = 512
    temperature: float = 0.0
    think: bool = False
    timeout_seconds: float = 120.0

    def __post_init__(self) -> None:
        if not self.base_url.startswith(("http://", "https://")):
            raise ValueError("Ollama base_url must be an HTTP(S) URL.")
        if not self.model.strip():
            raise ValueError("Ollama model must be non-empty.")
        if self.num_ctx < 1:
            raise ValueError("num_ctx must be positive.")
        if self.max_input_tokens_per_call < 1:
            raise ValueError("max_input_tokens_per_call must be positive.")
        if self.max_request_bytes_per_call < 1:
            raise ValueError("max_request_bytes_per_call must be positive.")
        if self.max_output_tokens < 1:
            raise ValueError("max_output_tokens must be positive.")
        if self.max_input_tokens_per_call + self.max_output_tokens > self.num_ctx:
            raise ValueError("Per-call input and output limits must fit within num_ctx.")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive.")
        if not 0 <= self.temperature <= 2:
            raise ValueError("temperature must be between 0 and 2.")
