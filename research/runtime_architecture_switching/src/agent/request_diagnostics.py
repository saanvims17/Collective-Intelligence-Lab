"""Metadata-only diagnostics for serialized Ollama requests."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RequestDiagnostic:
    message_count: int
    role_content_bytes: tuple[tuple[str, int], ...]
    assistant_history_bytes: int
    current_user_message_bytes: int
    output_schema_bytes: int
    fixed_overhead_bytes: int
    total_serialized_request_bytes: int
    messages_sha256: str
