"""No-generation full-split audit of exact initial Qwen C1 prompts.

Uses the official MuSiQue-Ans dev split, the pinned local Ollama model, the
actual Ollama debug-render path, and the loaded runner tokenizer. It never
calls the generation endpoint without _debug_render_only and never writes
questions, passages, gold answers, or supporting-fact labels to the report.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent.ollama_client import OllamaChatClient, open_local_url
from agent.ollama_config import OllamaConfig
from agent.ollama_executor import OLLAMA_C1_INSTRUCTIONS, OLLAMA_C1_JSON_SCHEMA
from budget.guard import serialized_request_size_bytes
from checkpoint.schema import CheckpointStatus, ExecutionState
from benchmark.musique import parse_musique_record

EXPECTED_DATASET_SHA256 = "15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b"
EXPECTED_MODEL = "qwen3.5:9b"
EXPECTED_MODEL_DIGEST = "d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911"
EXPECTED_OLLAMA_VERSION = "0.40.25"
EXPECTED_ELIGIBLE_RECORDS = 2417
INPUT_TOKEN_LIMIT = 3072
PREFLIGHT_BYTE_LIMIT = 15000
HARD_BYTE_LIMIT = 16384
DEFAULT_DATASET = Path(
    "/Users/matadasaanvi/Desktop/CIL/datasets/musique-official/data/musique_ans_v1.0_dev.jsonl"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(url: str, timeout: float = 20.0) -> dict:
    from urllib.request import Request

    request = Request(url, headers={"Accept": "application/json"}, method="GET")
    with open_local_url(request, timeout=timeout) as response:
        value = json.loads(response.read().decode("utf-8"))
    if not isinstance(value, dict):
        raise RuntimeError(f"Expected a JSON object from {url}.")
    return value


def build_initial_messages(task) -> list[dict[str, str]]:
    initial_state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
    user_content = json.dumps(
        {
            "step_number": 1,
            "task": task.model_dump(mode="json"),
            "previous_observable_state": initial_state.model_dump(mode="json"),
            "instruction": "Perform the next useful task step.",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return [
        {"role": "system", "content": OLLAMA_C1_INSTRUCTIONS},
        {"role": "user", "content": user_content},
    ]


def percentile(values: list[int], fraction: float) -> int:
    ordered = sorted(values)
    if not ordered:
        return 0
    index = min(len(ordered) - 1, max(0, int((len(ordered) - 1) * fraction)))
    return ordered[index]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "data/audits/qwen35_full_split_initial_c1_prompt_audit.json",
    )
    args = parser.parse_args()

    dataset = args.dataset.expanduser().resolve()
    output = args.output.expanduser()
    if not output.is_absolute():
        output = (PROJECT_ROOT / output).resolve()
    else:
        output = output.resolve()

    if not dataset.is_file():
        raise FileNotFoundError(f"MuSiQue-Ans dev dataset not found: {dataset}")
    dataset_digest = sha256_file(dataset)
    if dataset_digest != EXPECTED_DATASET_SHA256:
        raise PermissionError(
            "Dataset SHA-256 differs from the pinned MuSiQue-Ans dev split."
        )
    if output.exists():
        raise FileExistsError(
            f"Refusing to overwrite an existing audit artifact: {output}"
        )

    config = OllamaConfig(
        max_input_tokens_per_call=INPUT_TOKEN_LIMIT,
        max_preflight_request_bytes_per_call=PREFLIGHT_BYTE_LIMIT,
        max_request_bytes_per_call=HARD_BYTE_LIMIT,
        max_output_tokens=512,
        require_tokenizer_preflight=True,
    )
    version = read_json(config.base_url.rstrip("/") + "/api/version").get("version")
    if version != EXPECTED_OLLAMA_VERSION:
        raise PermissionError(
            f"Expected Ollama {EXPECTED_OLLAMA_VERSION}; observed {version!r}."
        )
    client = OllamaChatClient(config)
    digest = client.verify_model_digest()
    if config.model != EXPECTED_MODEL or digest != EXPECTED_MODEL_DIGEST:
        raise PermissionError("Served Qwen model identity differs from the pinned model.")

    runner_port = client._discover_runner_port()
    runner_status = read_json(f"http://127.0.0.1:{runner_port}/v1/status")
    if runner_status.get("Status") != 0 or runner_status.get("Progress") != 100:
        raise RuntimeError(f"Local Qwen runner is not ready: {runner_status!r}")

    rows: list[dict] = []
    seen_ids: set[str] = set()
    eligible_count = 0
    with dataset.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("answerable") is not True:
                continue
            decomposition = record.get("question_decomposition")
            if not isinstance(decomposition, list) or len(decomposition) not in {2, 3, 4}:
                continue

            example = parse_musique_record(record, line_number=line_number)
            task_id = example.task_id
            if task_id in seen_ids:
                raise ValueError(f"Duplicate benchmark task ID: {task_id}")
            seen_ids.add(task_id)
            eligible_count += 1

            messages = build_initial_messages(example.agent_task)
            request_bytes = serialized_request_size_bytes(
                messages,
                schema=OLLAMA_C1_JSON_SCHEMA,
                overhead_bytes=512,
            )
            # This method uses Ollama's debug-render-only path plus the actual
            # loaded runner's /v1/tokenize endpoint. It does not generate text.
            token_count = client.preflight_input_token_count(
                messages=messages,
                output_schema=OLLAMA_C1_JSON_SCHEMA,
            )
            rows.append(
                {
                    "task_id": task_id,
                    "source_line": line_number,
                    "hop_count": len(decomposition),
                    "input_tokens_including_bos": token_count,
                    "within_input_token_limit": token_count <= INPUT_TOKEN_LIMIT,
                    "estimated_request_bytes": request_bytes,
                    "within_preflight_byte_limit": request_bytes <= PREFLIGHT_BYTE_LIMIT,
                    "within_hard_byte_limit": request_bytes <= HARD_BYTE_LIMIT,
                }
            )
            if eligible_count % 100 == 0:
                print(
                    f"Audited {eligible_count}/{EXPECTED_ELIGIBLE_RECORDS} prompts...",
                    file=sys.stderr,
                    flush=True,
                )

    if eligible_count != EXPECTED_ELIGIBLE_RECORDS:
        raise ValueError(
            f"Expected {EXPECTED_ELIGIBLE_RECORDS} eligible records; found {eligible_count}."
        )

    token_values = [row["input_tokens_including_bos"] for row in rows]
    byte_values = [row["estimated_request_bytes"] for row in rows]
    token_failures = [row for row in rows if not row["within_input_token_limit"]]
    preflight_byte_failures = [
        row for row in rows if not row["within_preflight_byte_limit"]
    ]
    hard_byte_failures = [row for row in rows if not row["within_hard_byte_limit"]]
    hop_summary = {}
    for hop in (2, 3, 4):
        subset = [row for row in rows if row["hop_count"] == hop]
        hop_summary[str(hop)] = {
            "count": len(subset),
            "token_limit_failures": sum(not row["within_input_token_limit"] for row in subset),
            "max_input_tokens": max(
                (row["input_tokens_including_bos"] for row in subset), default=0
            ),
        }

    report = {
        "status": "complete",
        "audit_scope": "all_answerable_2_to_4_hop_initial_C1_prompts_in_pinned_MuSiQue_Ans_dev_split",
        "generation_calls_made": 0,
        "debug_render_calls_made": len(rows),
        "runner_tokenizer_calls_made": len(rows),
        "ollama_server_version": version,
        "model": config.model,
        "model_digest": digest,
        "runner_port": runner_port,
        "runner_status": runner_status,
        "dataset_filename": dataset.name,
        "dataset_sha256": dataset_digest,
        "eligible_prompt_count": len(rows),
        "input_token_limit": INPUT_TOKEN_LIMIT,
        "preflight_byte_limit": PREFLIGHT_BYTE_LIMIT,
        "hard_byte_limit": HARD_BYTE_LIMIT,
        "token_summary": {
            "min": min(token_values, default=0),
            "p50": percentile(token_values, 0.50),
            "p90": percentile(token_values, 0.90),
            "p95": percentile(token_values, 0.95),
            "mean": round(statistics.mean(token_values), 2) if token_values else 0,
            "max": max(token_values, default=0),
            "over_limit_count": len(token_failures),
            "over_limit_task_ids": [row["task_id"] for row in token_failures],
        },
        "request_byte_summary": {
            "min": min(byte_values, default=0),
            "p50": percentile(byte_values, 0.50),
            "p90": percentile(byte_values, 0.90),
            "p95": percentile(byte_values, 0.95),
            "mean": round(statistics.mean(byte_values), 2) if byte_values else 0,
            "max": max(byte_values, default=0),
            "over_preflight_limit_count": len(preflight_byte_failures),
            "over_preflight_limit_task_ids": [row["task_id"] for row in preflight_byte_failures],
            "over_hard_limit_count": len(hard_byte_failures),
            "over_hard_limit_task_ids": [row["task_id"] for row in hard_byte_failures],
        },
        "hop_stratum_summary": hop_summary,
        "results": rows,
        "audited_at_utc": datetime.now(timezone.utc).isoformat(),
        "interpretation": (
            "No benchmark inference was run. This is a full-split resource-feasibility "
            "audit of the exact initial C1 prompt shape; later continuation and "
            "Condition-D aggregation prompts remain protected by runtime guards."
        ),
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")

    print(json.dumps({key: value for key, value in report.items() if key != "results"}, indent=2))
    print(f"Full per-task audit written to: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
