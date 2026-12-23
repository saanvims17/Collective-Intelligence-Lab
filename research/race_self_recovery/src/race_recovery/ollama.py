"""Local-loopback-only Ollama client. Qwen is the only supported model."""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .budget import ResourceBudget, ResourceBudgetError
from .journal import ExecutionJournal


class OllamaError(RuntimeError):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class LocalQwenClient:
    def __init__(self, config: dict):
        self.config = config
        parsed = urlparse(config["base_url"])
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Only a local loopback Ollama endpoint is permitted.")
        if config.get("model") != "qwen3.5:9b":
            raise ValueError("This research branch is pinned to qwen3.5:9b only.")
        self.base_url = config["base_url"].rstrip("/")
        self.opener = build_opener(ProxyHandler({}), _NoRedirect())

    @classmethod
    def from_file(cls, path: str | Path) -> "LocalQwenClient":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def _get_json(self, endpoint: str) -> dict:
        request = Request(self.base_url + endpoint, headers={"Accept": "application/json"}, method="GET")
        try:
            with self.opener.open(request, timeout=self.config.get("timeout_seconds", 120)) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise OllamaError(f"Local Ollama GET {endpoint} failed: {exc}") from exc
        if not isinstance(payload, dict):
            raise OllamaError(f"Local Ollama GET {endpoint} returned a non-object.")
        return payload

    def verify_model(self) -> dict:
        version = self._get_json("/api/version")
        tags = self._get_json("/api/tags")
        models = tags.get("models")
        if not isinstance(models, list):
            raise OllamaError("Ollama /api/tags response has no models array.")
        matches = [m for m in models if isinstance(m, dict) and self.config["model"] in {m.get("name"), m.get("model")}]
        if len(matches) != 1:
            raise OllamaError(f"Expected exactly one {self.config['model']} model; found {len(matches)}.")
        digest = matches[0].get("digest")
        expected = self.config["expected_model_digest"]
        if digest != expected:
            raise OllamaError(f"Qwen model digest mismatch: expected {expected}, got {digest}.")
        return {"ollama_version": version.get("version"), "model": self.config["model"], "digest": digest}

    def chat(
        self,
        messages: list[dict[str, str]],
        schema: dict | None = None,
        *,
        budget: ResourceBudget | None = None,
        journal: ExecutionJournal | None = None,
        call_label: str = "qwen_call",
        tools: list[dict] | None = None,
    ) -> dict:
        self.verify_model()
        payload = {
            "model": self.config["model"], "messages": messages, "stream": False,
            "think": self.config.get("think", False),
            "options": {
                "temperature": self.config.get("temperature", 0.0),
                "num_ctx": self.config.get("num_ctx", 4096),
                "num_predict": self.config.get("max_output_tokens", 512),
            },
        }
        if schema is not None:
            payload["format"] = schema
        if tools:
            payload["tools"] = tools
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        byte_limit = self.config.get("max_request_bytes_per_call", 16384)
        if len(body) > byte_limit:
            raise OllamaError(
                f"Request blocked before dispatch: {len(body)} UTF-8 bytes exceeds {byte_limit}. "
                "This is a byte ceiling, not a token estimate."
            )
        request = Request(
            self.base_url + "/api/chat", data=body,
            headers={"Content-Type": "application/json"}, method="POST",
        )
        # Consume a call reservation immediately before attempting HTTP dispatch.
        # A transport failure after this point is ambiguous and the reservation
        # remains consumed; the caller must stop rather than retry.
        if budget is not None:
            try:
                budget.reserve_call()
            except ResourceBudgetError as exc:
                raise OllamaError(f"Model-call dispatch blocked by resource budget: {exc}") from exc
        call_id = uuid.uuid4().hex
        if journal is not None:
            journal.append("request_dispatching", {
                "call_id": call_id, "call_label": call_label,
                "model": self.config["model"], "request_bytes": len(body),
                "max_output_tokens": self.config.get("max_output_tokens", 512),
            })
        try:
            with self.opener.open(request, timeout=self.config.get("timeout_seconds", 120)) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            if journal is not None:
                journal.append("request_outcome_unknown", {
                    "call_id": call_id, "call_label": call_label,
                    "error_type": type(exc).__name__, "error": str(exc)[:500],
                })
            raise OllamaError(f"Local Qwen generation failed; outcome may be ambiguous: {exc}") from exc
        # The HTTP body arrived. Journal this fact before validating its shape,
        # so a malformed response is not later mistaken for an interrupted POST.
        if journal is not None:
            journal.append("request_response_received", {
                "call_id": call_id, "call_label": call_label,
                "prompt_eval_count": result.get("prompt_eval_count") if isinstance(result, dict) else None,
                "eval_count": result.get("eval_count") if isinstance(result, dict) else None,
                "response_shape_valid": isinstance(result, dict) and isinstance(result.get("message"), dict),
                "done_reason": result.get("done_reason") if isinstance(result, dict) else None,
            })
        if not isinstance(result, dict) or not isinstance(result.get("message"), dict):
            raise OllamaError("Ollama returned an invalid chat response.")
        for key in ("prompt_eval_count", "eval_count"):
            if type(result.get(key)) is not int or result[key] < 0:
                raise OllamaError(f"Ollama response missing valid {key}.")
        # Record the observed counts before enforcing caps so even an over-limit
        # response is represented accurately in the failed-run usage snapshot.
        if budget is not None:
            try:
                budget.record_response(result["prompt_eval_count"], result["eval_count"])
            except ResourceBudgetError as exc:
                raise OllamaError(f"Resource budget violation after dispatch: {exc}") from exc
        input_cap = self.config.get("max_input_tokens_per_call", 3072)
        output_cap = self.config.get("max_output_tokens", 512)
        if result["prompt_eval_count"] > input_cap or result["eval_count"] > output_cap:
            raise OllamaError(
                "Ollama-reported per-call token ceiling exceeded after dispatch; "
                "stop the run and do not retry."
            )
        return result


def load_qwen_client(config_path: str | Path) -> LocalQwenClient:
    return LocalQwenClient.from_file(config_path)
