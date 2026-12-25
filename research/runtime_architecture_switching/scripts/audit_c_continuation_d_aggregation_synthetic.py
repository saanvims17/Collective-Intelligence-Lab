"""No-generation C-continuation and D-aggregation prompt-shape audit.

This is a controlled synthetic-state envelope audit, NOT a measurement of
real generated continuation states. It uses the production message/payload
builders and the pinned local Ollama debug-render + runner-tokenizer path.
No generation requests are made.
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

from agent.ollama_aggregator import (
    OLLAMA_AGGREGATION_SCHEMA,
    OLLAMA_AGGREGATOR_INSTRUCTIONS,
    _build_aggregation_payload,
)
from agent.ollama_client import OllamaChatClient, open_local_url
from agent.ollama_config import OllamaConfig
from agent.ollama_executor import OLLAMA_C1_JSON_SCHEMA, OllamaC1StepExecutor
from budget.guard import serialized_request_size_bytes
from benchmark.musique import parse_musique_record
from checkpoint.schema import (
    Checkpoint,
    CheckpointMetadata,
    CheckpointStatus,
    ExecutionState,
)

EXPECTED_DATASET_SHA256 = "15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b"
EXPECTED_MODEL = "qwen3.5:9b"
EXPECTED_MODEL_DIGEST = "d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911"
EXPECTED_OLLAMA_VERSION = "0.40.25"
EXPECTED_ELIGIBLE_RECORDS = 2417
DEFAULT_DATASET = Path(
    "/Users/matadasaanvi/Desktop/CIL/datasets/musique-official/data/musique_ans_v1.0_dev.jsonl"
)
INPUT_TOKEN_LIMIT = 7168
PREFLIGHT_BYTE_LIMIT = 32768
HARD_BYTE_LIMIT = 36864


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(url: str) -> dict:
    from urllib.request import Request
    request = Request(url, headers={"Accept": "application/json"}, method="GET")
    with open_local_url(request, timeout=20) as response:
        value = json.loads(response.read().decode("utf-8"))
    if not isinstance(value, dict):
        raise RuntimeError(f"Expected JSON object from {url}.")
    return value


def synthetic_state(*, task, label: str, history_events: int) -> ExecutionState:
    """Fixed observable-state envelope; content is synthetic, never generated."""
    evidence_ids = tuple(item.source_id for item in task.evidence[:2])
    return ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=(f"{label}: completed one evidence review step.",),
        provisional_answer=("Provisional synthesis based only on supplied evidence. " * 4).strip(),
        supporting_evidence=evidence_ids,
        uncertainties=("One relation requires further verification.",),
        remaining_tasks=("Verify the remaining relation.", "Cross-check the answer."),
        assumptions=("No unsupported external facts are assumed.",),
        observable_history=tuple(
            f"{label}: synthetic observable event {i + 1}; reviewed supplied evidence."
            for i in range(history_events)
        ),
    )


class SyntheticC1ResponseClient:
    """Capture production executor requests and return deterministic offline outputs."""

    def __init__(self, task):
        self.task = task
        self.calls: list[dict] = []
        self.call_index = 0

    def chat(self, *, messages, output_schema):
        self.calls.append({
            "messages": json.loads(json.dumps(messages, ensure_ascii=False)),
            "output_schema": json.loads(json.dumps(output_schema)),
        })
        self.call_index += 1
        evidence_ids = [item.source_id for item in self.task.evidence[:2]]
        content = json.dumps({
            "status": "incomplete",
            "completed_step": f"Synthetic offline C continuation step {self.call_index}.",
            "provisional_answer": (
                "Synthetic provisional synthesis based only on supplied evidence. "
                * (2 + self.call_index)
            ).strip(),
            "supporting_evidence": evidence_ids,
            "uncertainties": ["One relation requires further verification."],
            "remaining_tasks": [
                "Verify the remaining relation.",
                "Cross-check the provisional answer.",
            ],
            "assumptions": ["No unsupported external facts are assumed."],
        }, ensure_ascii=False, separators=(",", ":"))
        return {
            "done": True,
            "done_reason": "stop",
            "message": {"role": "assistant", "content": content},
            "prompt_eval_count": 1,
            "eval_count": 1,
            "total_duration": 1_000_000,
            "eval_duration": 1_000_000,
        }


def capture_c_production_requests(task, checkpoint_state: ExecutionState) -> list[dict]:
    """Exercise the real fresh C executor for all four post-checkpoint calls."""
    fake_client = SyntheticC1ResponseClient(task)
    config = OllamaConfig(
        max_input_tokens_per_call=INPUT_TOKEN_LIMIT,
        # The fake-client executor must capture even over-limit requests;
        # candidate thresholds are evaluated afterward by the real audit path.
        max_preflight_request_bytes_per_call=1_000_000,
        max_request_bytes_per_call=1_000_000,
        max_output_tokens=512,
        num_ctx=8192,
        require_tokenizer_preflight=False,
    )
    executor = OllamaC1StepExecutor(config=config, client=fake_client)
    state = checkpoint_state
    first_step_number = len(checkpoint_state.completed_steps) + 1
    for offset in range(4):
        result = executor(task, state, first_step_number + offset)
        state = result.state
    if len(fake_client.calls) != 4 or executor.conversation_length != 9:
        raise RuntimeError("Production C executor did not produce the expected four-call history.")
    return fake_client.calls

def build_d_messages(task, task_id: str) -> tuple[list[dict[str, str]], dict]:
    checkpoint_state = synthetic_state(
        task=task, label="CHECKPOINT", history_events=2
    )
    checkpoint = Checkpoint(
        checkpoint_id=f"audit_{task_id}",
        task_id=task_id,
        task=task,
        execution_state=checkpoint_state,
        metadata=CheckpointMetadata(
            model_id=EXPECTED_MODEL,
            model_digest=EXPECTED_MODEL_DIGEST,
            input_tokens=0,
            output_tokens=0,
        ),
    )
    agent_states = tuple(
        synthetic_state(
            task=task, label=f"D{index}", history_events=2 + (index - 1)
        )
        for index in range(1, 4)
    )
    payload = _build_aggregation_payload(checkpoint, agent_states)
    schema = json.loads(json.dumps(OLLAMA_AGGREGATION_SCHEMA))
    evidence_ids = sorted({item.source_id for item in task.evidence})
    schema["properties"]["supporting_evidence"]["items"] = {
        "type": "string",
        "enum": evidence_ids,
    }
    messages = [
        {"role": "system", "content": OLLAMA_AGGREGATOR_INSTRUCTIONS},
        {
            "role": "user",
            "content": json.dumps(
                payload, ensure_ascii=False, separators=(",", ":")
            ),
        },
    ]
    return messages, schema


def percentile(values: list[int], fraction: float) -> int:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int((len(ordered) - 1) * fraction))]


def summarize(rows: list[dict]) -> dict:
    tokens = [row["input_tokens"] for row in rows]
    sizes = [row["estimated_request_bytes"] for row in rows]
    return {
        "count": len(rows),
        "tokens": {
            "min": min(tokens),
            "p50": percentile(tokens, 0.50),
            "p90": percentile(tokens, 0.90),
            "p95": percentile(tokens, 0.95),
            "max": max(tokens),
            "over_candidate_input_token_limit": sum(x > INPUT_TOKEN_LIMIT for x in tokens),
        },
        "request_bytes": {
            "min": min(sizes),
            "p50": percentile(sizes, 0.50),
            "p90": percentile(sizes, 0.90),
            "p95": percentile(sizes, 0.95),
            "p99": percentile(sizes, 0.99),
            "max": max(sizes),
            "over_candidate_preflight_bytes": sum(x > PREFLIGHT_BYTE_LIMIT for x in sizes),
            "over_candidate_hard_bytes": sum(x > HARD_BYTE_LIMIT for x in sizes),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "data/audits/qwen35_full_split_c_production_executor_d_aggregation_synthetic_audit_v2.json",
    )
    args = parser.parse_args()
    dataset = args.dataset.expanduser().resolve()
    output = args.output.expanduser()
    output = output.resolve() if output.is_absolute() else (PROJECT_ROOT / output).resolve()

    if not dataset.is_file():
        raise FileNotFoundError(f"MuSiQue-Ans dev dataset not found: {dataset}")
    dataset_digest = sha256_file(dataset)
    if dataset_digest != EXPECTED_DATASET_SHA256:
        raise PermissionError("Dataset SHA-256 differs from the pinned dev split.")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing report: {output}")

    config = OllamaConfig(
        max_input_tokens_per_call=INPUT_TOKEN_LIMIT,
        max_preflight_request_bytes_per_call=PREFLIGHT_BYTE_LIMIT,
        max_request_bytes_per_call=HARD_BYTE_LIMIT,
        max_output_tokens=512,
        num_ctx=8192,
        require_tokenizer_preflight=True,
    )
    version = read_json(config.base_url.rstrip("/") + "/api/version").get("version")
    if version != EXPECTED_OLLAMA_VERSION:
        raise PermissionError(f"Expected Ollama {EXPECTED_OLLAMA_VERSION}; got {version!r}.")
    client = OllamaChatClient(config)
    digest = client.verify_model_digest()
    if config.model != EXPECTED_MODEL or digest != EXPECTED_MODEL_DIGEST:
        raise PermissionError("Served model identity differs from the pinned Qwen model.")
    port = client._discover_runner_port()
    runner_status = read_json(f"http://127.0.0.1:{port}/v1/status")
    if runner_status.get("Status") != 0 or runner_status.get("Progress") != 100:
        raise RuntimeError(f"Local Qwen runner is not ready: {runner_status!r}")

    c_rows: list[dict] = []
    d_rows: list[dict] = []
    seen: set[str] = set()
    eligible = 0
    with dataset.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            decomposition = record.get("question_decomposition")
            if record.get("answerable") is not True or not isinstance(decomposition, list) or len(decomposition) not in {2, 3, 4}:
                continue
            example = parse_musique_record(record, line_number=line_number)
            if example.task_id in seen:
                raise ValueError(f"Duplicate task ID: {example.task_id}")
            seen.add(example.task_id)
            eligible += 1
            task = example.agent_task

            checkpoint_state = synthetic_state(
                task=task, label="CHECKPOINT", history_events=2
            )
            c_calls = capture_c_production_requests(task, checkpoint_state)
            c_measurements = []
            for call_index, captured in enumerate(c_calls, start=1):
                c_messages = captured["messages"]
                c_schema = captured["output_schema"]
                c_measurements.append({
                    "call_index": call_index,
                    "input_tokens": client.preflight_input_token_count(
                        messages=c_messages, output_schema=c_schema
                    ),
                    "estimated_request_bytes": serialized_request_size_bytes(
                        c_messages, schema=c_schema, overhead_bytes=512
                    ),
                })
            c_worst = max(
                c_measurements,
                key=lambda item: (item["input_tokens"], item["estimated_request_bytes"]),
            )
            c_rows.append({
                "task_id": example.task_id,
                "source_line": line_number,
                "hop_count": len(decomposition),
                "input_tokens": max(item["input_tokens"] for item in c_measurements),
                "estimated_request_bytes": max(
                    item["estimated_request_bytes"] for item in c_measurements
                ),
                "worst_call_index_by_joint_order": c_worst["call_index"],
                "post_checkpoint_call_count": len(c_measurements),
                "per_call_measurements": c_measurements,
            })

            d_messages, d_schema = build_d_messages(task, example.task_id)
            d_bytes = serialized_request_size_bytes(
                d_messages, schema=d_schema, overhead_bytes=512
            )
            d_tokens = client.preflight_input_token_count(
                messages=d_messages, output_schema=d_schema
            )
            d_rows.append({
                "task_id": example.task_id,
                "source_line": line_number,
                "hop_count": len(decomposition),
                "input_tokens": d_tokens,
                "estimated_request_bytes": d_bytes,
            })
            if eligible % 100 == 0:
                print(f"Audited {eligible}/{EXPECTED_ELIGIBLE_RECORDS} tasks...", file=sys.stderr, flush=True)

    if eligible != EXPECTED_ELIGIBLE_RECORDS:
        raise ValueError(f"Expected {EXPECTED_ELIGIBLE_RECORDS} eligible tasks; found {eligible}.")

    report = {
        "status": "complete",
        "audit_type": "production_c_executor_synthetic_state_envelope_no_generation",
        "generation_calls_made": 0,
        "debug_render_calls_made": sum(row["post_checkpoint_call_count"] for row in c_rows) + len(d_rows),
        "runner_tokenizer_calls_made": sum(row["post_checkpoint_call_count"] for row in c_rows) + len(d_rows),
        "dataset_filename": dataset.name,
        "dataset_sha256": dataset_digest,
        "eligible_task_count": eligible,
        "model": config.model,
        "model_digest": digest,
        "ollama_server_version": version,
        "runner_port": port,
        "runner_status": runner_status,
        "candidate_limits": {
            "input_tokens_per_call": INPUT_TOKEN_LIMIT,
            "preflight_request_bytes": PREFLIGHT_BYTE_LIMIT,
            "hard_request_bytes": HARD_BYTE_LIMIT,
            "context_tokens": config.num_ctx,
            "output_tokens": config.max_output_tokens,
        },
        "condition_c_continuation": summarize(c_rows),
        "condition_c_post_checkpoint_calls_per_task": 4,
        "condition_d_aggregation": summarize(d_rows),
        "limitations": [
            "Condition C was exercised through the production OllamaC1StepExecutor for all four serial post-checkpoint calls, using a deterministic fake client; no model-generation requests were made.",
            "The C checkpoint state, synthetic assistant responses, and D agent states are controlled fixtures, not model-generated states; results characterize production message construction under this synthetic envelope, not live-state tails.",
            "The candidate 8192-token context setting is explicitly configured for this audit and must be independently verified on the local runner.",
            "No benchmark inference was performed and no approval flags or protocol configuration were changed.",
        ],
        "audited_at_utc": datetime.now(timezone.utc).isoformat(),
        "results": {"C": c_rows, "D": d_rows},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))
    print(f"Full per-task audit written to: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
