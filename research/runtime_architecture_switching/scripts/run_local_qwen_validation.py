"""Run exactly one bounded local-Qwen C-stage validation request.

This is NOT the three-task technical pilot and does NOT run the four-condition
experiment. It performs one local Ollama generation, records its measured
preflight/generation token counts and budget snapshot, and exits. No OpenAI
client, remote inference endpoint, checkpoint, or experiment ledger is used.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
import socket
import sys
from pathlib import Path
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.ollama_client import OllamaChatClient  # noqa: E402
from agent.ollama_config import OllamaConfig  # noqa: E402
from agent.ollama_exploratory_adapters import (  # noqa: E402
    ExploratoryOllamaC1StepExecutor,
    build_exploratory_budgets,
)
from agent.ollama_prompt_estimator import OllamaPromptEstimator  # noqa: E402
from checkpoint.schema import (  # noqa: E402
    CheckpointStatus,
    Evidence,
    ExecutionState,
    TaskData,
)


OUTPUT_DIR = PROJECT_ROOT / "data" / "technical_validation_qwen"


def _require_loopback_endpoint(base_url: str) -> None:
    """Reject non-loopback hosts: this validation must remain local."""
    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Ollama endpoint must be a valid HTTP(S) URL.")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(parsed.hostname, parsed.port or 80)}
    except OSError as exc:
        raise ValueError(f"Cannot resolve local Ollama host {parsed.hostname!r}.") from exc
    if not addresses or any(not address.startswith(("127.", "::1")) for address in addresses):
        raise ValueError(
            "Refusing non-loopback Ollama endpoint. Use http://localhost:11434."
        )


def _write_record(record: dict) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    path = OUTPUT_DIR / f"qwen_single_request_{stamp}.json"
    # Exclusive creation prevents accidental overwrite of an earlier record.
    with path.open("x", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run exactly one local Qwen generation for technical validation."
    )
    parser.add_argument(
        "--confirm-one-request",
        action="store_true",
        help="Explicitly authorize the single local Ollama generation request.",
    )
    args = parser.parse_args()
    if not args.confirm_one_request:
        parser.error("Pass --confirm-one-request to authorize one local generation.")

    config = OllamaConfig()
    _require_loopback_endpoint(config.base_url)

    record: dict = {
        "validation_type": "single_request_local_qwen_smoke",
        "not_a_pilot": True,
        "timestamp_started_utc": datetime.now(timezone.utc).isoformat(),
        "model": config.model,
        "expected_model_digest": config.expected_model_digest,
        "endpoint": config.base_url,
        "context_tokens": config.num_ctx,
        "max_output_tokens": config.max_output_tokens,
        "exploratory_condition": "C",
        "generation_request_limit": 1,
        "status": "initializing",
    }

    budgets = build_exploratory_budgets()
    executor = None
    try:
        # Load the exact tokenizer/template blobs pinned in the source module;
        # the factory verifies each cached blob's SHA-256 before use.
        estimator = OllamaPromptEstimator.from_ollama_cache()
        client = OllamaChatClient(config)
        verified_digest = client.verify_model_digest()
        record["verified_model_digest"] = verified_digest
        record["tokenizer_assets"] = "loaded_and_sha256_verified"

        executor = ExploratoryOllamaC1StepExecutor(
            exploratory_budgets=budgets,
            prompt_estimator=estimator,
            config=config,
            client=client,
        )
        executor.budget_stage = "C"

        task = TaskData(
            question="Which planet is commonly known as the Red Planet?",
            evidence=(
                Evidence(
                    source_id="S1",
                    content=(
                        "Mars is commonly called the Red Planet because iron "
                        "minerals on its surface give it a reddish appearance."
                    ),
                ),
            ),
            success_criteria=(
                "Identify Mars as the Red Planet.",
                "Support the answer using source S1.",
            ),
        )
        initial_state = ExecutionState(status=CheckpointStatus.INCOMPLETE)

        # This is the only executor invocation in this script.
        result = executor(task, initial_state, step_number=1)
        record["status"] = "success"
        record["actual_input_tokens"] = result.input_tokens
        record["actual_output_tokens"] = result.output_tokens
        record["request_metrics"] = asdict(result.request_metrics)
        record["result_status"] = result.state.status.value
        record["provisional_answer"] = result.state.provisional_answer
        record["supporting_evidence"] = list(result.state.supporting_evidence)
    except Exception as exc:
        record["status"] = "failed"
        record["error_type"] = type(exc).__name__
        record["error"] = str(exc)
        raise
    finally:
        record["timestamp_finished_utc"] = datetime.now(timezone.utc).isoformat()
        record["request_attempts"] = (
            [asdict(attempt) for attempt in executor.request_attempts]
            if executor is not None
            else []
        )
        record["exploratory_budget_snapshot"] = budgets["C"].snapshot()
        attempts = record["request_attempts"]
        preflight = next(
            (
                item.get("counted_input_tokens")
                for item in attempts
                if item.get("phase") == "preflight"
                and item.get("status") == "succeeded"
            ),
            None,
        )
        record["preflight_estimate_tokens"] = preflight
        if preflight is not None and record.get("actual_input_tokens") is not None:
            actual = record["actual_input_tokens"]
            record["estimate_minus_actual_tokens"] = preflight - actual
            record["estimate_error_percent"] = (
                0.0 if actual == 0 else (preflight - actual) / actual * 100.0
            )
        output_path = _write_record(record)
        record["measurement_record"] = str(output_path)
        print(json.dumps(record, indent=2, ensure_ascii=False))
        print(f"\nMeasurement record: {output_path}")

    return 0 if record["status"] == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
