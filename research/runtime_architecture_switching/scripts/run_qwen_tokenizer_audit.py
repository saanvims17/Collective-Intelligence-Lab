"""No-generation Qwen 3.5 tokenizer audit for the frozen initial C1 prompts.

Reproduces Ollama 0.40.25's Qwen 3.5 renderer with think=false, then calls
only the already-loaded runner's /v1/tokenize endpoint. No /api/chat calls.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent.methodological_runner import EXPECTED_MODEL_DIGEST, EXPECTED_MODEL_ID
from agent.ollama_config import OllamaConfig
from agent.ollama_client import OllamaChatClient, open_local_url
from agent.ollama_executor import OLLAMA_C1_INSTRUCTIONS
from agent.request_size_audit import audit_initial_checkpoint_requests
from benchmark.musique import parse_musique_record
from checkpoint.schema import CheckpointStatus, ExecutionState
from run_methodological_offline_rehearsal import (
    EXPECTED_DATASET_SHA256,
    EXPECTED_MANIFEST_SHA256,
    EXPECTED_SCHEDULE_SHA256,
    load_and_validate,
    sha256,
)
from run_methodological_pilot import (
    EXPECTED_DATASET_DEFAULT,
    _load_selected_agent_tasks,
)

EXPECTED_OLLAMA_VERSION = "0.40.25"
EXPECTED_LIMIT = 3072


def _read_json(url: str, *, timeout: float = 10.0) -> dict:
    request = Request(url, headers={"Accept": "application/json"}, method="GET")
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _discover_runner_port() -> int:
    result = subprocess.run(
        ["ps", "-axo", "pid,command"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    matches = re.findall(
        r"ollama runner --model " + re.escape(EXPECTED_MODEL_ID)
        + r" --port (\\d+)",
        result.stdout,
    )
    if len(matches) != 1:
        raise RuntimeError(
            "Expected exactly one loaded Ollama runner for "
            f"{EXPECTED_MODEL_ID}; found {len(matches)}. Load the pinned model "
            "and rerun this diagnostic."
        )
    return int(matches[0])


def _render_qwen35_no_think(messages: list[dict[str, str]]) -> str:
    """Mirror Ollama v0.40.25 Qwen35Renderer.Render for this fixed C1 shape."""
    if len(messages) != 2 or [m.get("role") for m in messages] != ["system", "user"]:
        raise ValueError("Tokenizer audit only supports the exact initial C1 system/user pair.")

    system = messages[0]["content"].strip()
    user = messages[1]["content"].strip()

    # The Qwen 3.5 renderer uses an empty think block when think=false.
    return (
        "<|im_start|>system\\n"
        + system
        + "<|im_end|>\\n"
        + "<|im_start|>user\\n"
        + user
        + "<|im_end|>\\n"
        + "<|im_start|>assistant\\n"
        + "<think>\\n\\n</think>\\n\\n"
    )


def _tokenize(port: int, prompt: str) -> int:
    request = Request(
        f"http://127.0.0.1:{port}/v1/tokenize",
        data=prompt.encode("utf-8"),
        headers={"Content-Type": "text/plain"},
        method="POST",
    )
    with urlopen(request, timeout=30) as response:
        tokens = json.loads(response.read().decode("utf-8"))
    if not isinstance(tokens, list) or not all(type(token) is int for token in tokens):
        raise RuntimeError("Runner tokenizer returned an invalid token-ID array.")
    return len(tokens)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=PROJECT_ROOT / "data/manifests/musique_methodological_pilot_24x3.json")
    parser.add_argument("--schedule", type=Path, default=PROJECT_ROOT / "data/schedules/musique_methodological_pilot_24x3_execution_schedule.json")
    parser.add_argument("--dataset", type=Path, default=EXPECTED_DATASET_DEFAULT)
    parser.add_argument("--runner-port", type=int, default=None)
    args = parser.parse_args()

    manifest_path = args.manifest.resolve()
    schedule_path = args.schedule.resolve()
    dataset_path = args.dataset.resolve()

    if sha256(dataset_path) != EXPECTED_DATASET_SHA256:
        raise PermissionError("Dataset SHA-256 differs from the frozen dataset.")
    manifest, _schedule = load_and_validate(manifest_path, schedule_path)
    if sha256(manifest_path) != EXPECTED_MANIFEST_SHA256:
        raise PermissionError("Frozen manifest SHA-256 mismatch.")
    if sha256(schedule_path) != EXPECTED_SCHEDULE_SHA256:
        raise PermissionError("Frozen schedule SHA-256 mismatch.")

    config = OllamaConfig()
    server_version = _read_json(config.base_url.rstrip("/") + "/api/version").get("version")
    if server_version != EXPECTED_OLLAMA_VERSION:
        raise PermissionError(f"Expected Ollama {EXPECTED_OLLAMA_VERSION}, got {server_version!r}.")
    digest = OllamaChatClient(config).verify_model_digest()
    if digest != EXPECTED_MODEL_DIGEST:
        raise PermissionError("Loaded Ollama model digest differs from the frozen model.")

    port = args.runner_port or _discover_runner_port()
    status = _read_json(f"http://127.0.0.1:{port}/v1/status")
    if status.get("Status") != 0 or status.get("Progress") != 100:
        raise RuntimeError(f"MLX runner is not ready: {status!r}")

    tasks = _load_selected_agent_tasks(dataset_path, manifest)
    initial_state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
    byte_audit = audit_initial_checkpoint_requests(tasks, max_request_bytes=16384)

    results = []
    for task_id, task in sorted(tasks.items()):
        messages = [
            {"role": "system", "content": OLLAMA_C1_INSTRUCTIONS},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "step_number": 1,
                        "task": task.model_dump(mode="json"),
                        "previous_observable_state": initial_state.model_dump(mode="json"),
                        "instruction": "Perform the next useful task step.",
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
            },
        ]

        # A literal special-token spelling inside user data would need
        # segment-aware tokenization. Fail closed rather than miscount it.
        if "<|" in messages[1]["content"] or "<think>" in messages[1]["content"]:
            raise RuntimeError(
                f"{task_id}: user data contains a tokenizer control-token spelling; "
                "segment-aware tokenization is required."
            )

        rendered_prompt = _render_qwen35_no_think(messages)
        token_count = _tokenize(port, rendered_prompt)
        byte_row = next(row for row in byte_audit["requests"] if row["task_id"] == task_id)
        results.append(
            {
                "task_id": task_id,
                "input_tokens_including_bos": token_count,
                "input_token_limit": EXPECTED_LIMIT,
                "within_token_limit": token_count <= EXPECTED_LIMIT,
                "request_bytes": byte_row["request_bytes"],
                "within_byte_limit": byte_row["within_limit"],
            }
        )

    oversized_tokens = [row for row in results if not row["within_token_limit"]]
    oversized_bytes = [row for row in results if not row["within_byte_limit"]]
    report = {
        "audit_scope": "exact_initial_c1_prompts_only",
        "generation_calls_made": 0,
        "tokenizer_calls_made": len(results),
        "ollama_server_version": server_version,
        "model": EXPECTED_MODEL_ID,
        "model_digest": digest,
        "runner_port": port,
        "runner_status": status,
        "rendering": "Ollama v0.40.25 Qwen35Renderer; think=false; empty think block; BOS included by tokenizer",
        "input_token_limit": EXPECTED_LIMIT,
        "request_byte_limit": 16384,
        "task_count": len(results),
        "max_input_tokens": max((row["input_tokens_including_bos"] for row in results), default=0),
        "min_input_tokens": min((row["input_tokens_including_bos"] for row in results), default=0),
        "oversized_token_count": len(oversized_tokens),
        "oversized_token_task_ids": [row["task_id"] for row in oversized_tokens],
        "oversized_byte_count": len(oversized_bytes),
        "oversized_byte_task_ids": [row["task_id"] for row in oversized_bytes],
        "results": results,
        "audited_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
