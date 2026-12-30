"""Versioned resource limits for the local Ollama runtime-switching study.

These values are policy declarations, not evidence that a proposed policy is
runtime-safe. Protocol 1.3 remains an unapproved engineering proposal.
"""
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProtocolLimits:
    version: str
    num_ctx: int
    max_input_tokens_per_call: int
    max_output_tokens_per_call: int
    max_preflight_request_bytes_per_call: int
    max_request_bytes_per_call: int
    condition_input_token_limit: int
    condition_output_token_limit: int
    generation_call_opportunities: int

    @property
    def context_headroom_tokens(self) -> int:
        return self.num_ctx - self.max_input_tokens_per_call - self.max_output_tokens_per_call


_PROTOCOLS = {
    "1.2": {
        "num_ctx": 4096,
        "max_input_tokens_per_call": 3072,
        "max_output_tokens_per_call": 512,
        "max_preflight_request_bytes_per_call": 15000,
        "max_request_bytes_per_call": 16384,
        "condition_input_token_limit": 12288,
        "condition_output_token_limit": 2048,
        "generation_call_opportunities": 4,
    },
    "1.3": {
        "num_ctx": 4096,
        "max_input_tokens_per_call": 3456,
        "max_output_tokens_per_call": 512,
        "max_preflight_request_bytes_per_call": 16000,
        "max_request_bytes_per_call": 16384,
        "condition_input_token_limit": 13824,
        "condition_output_token_limit": 2048,
        "generation_call_opportunities": 4,
    },
}


def protocol_limits_from_config(config: dict[str, Any]) -> ProtocolLimits:
    """Resolve and strictly validate all resource limits against protocol version."""
    pilot = config.get("pilot")
    if not isinstance(pilot, dict):
        raise ValueError("Run configuration is missing pilot protocol metadata.")
    version = pilot.get("protocol_version")
    expected = _PROTOCOLS.get(version)
    if expected is None:
        raise ValueError(f"Unsupported or missing protocol version: {version!r}.")
    observed = {
        "num_ctx": config.get("num_ctx"),
        "max_input_tokens_per_call": config.get("max_input_tokens_per_call"),
        "max_output_tokens_per_call": config.get("max_output_tokens_per_call"),
        "max_preflight_request_bytes_per_call": config.get("max_preflight_request_bytes_per_call"),
        "max_request_bytes_per_call": config.get("max_request_bytes_per_call"),
    }
    for field, expected_value in expected.items():
        if field in observed:
            value = observed[field]
        elif field in {"condition_input_token_limit", "condition_output_token_limit", "generation_call_opportunities"}:
            value = None
        else:
            value = None
        if field in observed:
            if type(value) is not int or value != expected_value:
                raise ValueError(
                    f"Protocol {version} {field} must be exactly {expected_value}; got {value!r}."
                )
    for key in ("condition_c_budget", "condition_d_budget"):
        budget = pilot.get(key)
        expected_budget = {
            "input_token_limit": expected["condition_input_token_limit"],
            "output_token_limit": expected["condition_output_token_limit"],
            "generation_call_opportunities": expected["generation_call_opportunities"],
        }
        if budget != expected_budget:
            raise ValueError(f"Protocol {version} {key} differs from its versioned resource policy.")
    if expected["max_input_tokens_per_call"] + expected["max_output_tokens_per_call"] > expected["num_ctx"]:
        raise ValueError(f"Protocol {version} per-call token limits exceed num_ctx.")
    return ProtocolLimits(version=version, **expected)
