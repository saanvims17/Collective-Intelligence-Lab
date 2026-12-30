"""Zero-generation comparison of four C prompt-history strategies."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import audit_c_continuation_d_aggregation_synthetic as baseline

from agent.ollama_client import OllamaChatClient
from agent.ollama_config import OllamaConfig
from agent.ollama_executor import OLLAMA_C1_JSON_SCHEMA
from agent.ollama_exploratory_adapters import (
    ExploratoryOllamaC1StepExecutor,
    build_exploratory_budgets,
)
from benchmark.musique import parse_musique_record
from budget.guard import serialized_request_size_bytes


# Protocol 1.2 reference limits. These are comparison thresholds only.
TOKEN_LIMIT = 3072
PREFLIGHT_BYTE_LIMIT = 15000
HARD_BYTE_LIMIT = 16384
CONTEXT_TOKENS = 4096
OUTPUT_TOKENS = 512
CONTINUATION_CALLS = 4


class FakePromptEstimate:
    """The capture executor never invokes budget estimation."""

    def estimate(self, messages):
        return type(
            "Estimate",
            (),
            {"token_count": 0, "rendered_characters": 0},
        )()


class CaptureOnlyExecutor(ExploratoryOllamaC1StepExecutor):
    """Capture executor requests and return synthetic outputs only."""

    def _request(self, messages):
        return self.client.chat(
            messages=messages,
            output_schema=OLLAMA_C1_JSON_SCHEMA,
        )


def percentile(values: list[int], fraction: float) -> int:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int((len(ordered) - 1) * fraction))]


def summarize(rows: list[dict]) -> dict:
    tokens = [row["input_tokens"] for row in rows]
    sizes = [row["request_bytes"] for row in rows]
    return {
        "count": len(rows),
        "input_tokens": {
            "min": min(tokens),
            "p50": percentile(tokens, 0.50),
            "p90": percentile(tokens, 0.90),
            "p95": percentile(tokens, 0.95),
            "max": max(tokens),
            "over_3072": sum(value > TOKEN_LIMIT for value in tokens),
            "over_4096": sum(value > CONTEXT_TOKENS for value in tokens),
        },
        "request_bytes": {
            "min": min(sizes),
            "p50": percentile(sizes, 0.50),
            "p90": percentile(sizes, 0.90),
            "p95": percentile(sizes, 0.95),
            "p99": percentile(sizes, 0.99),
            "max": max(sizes),
            "over_15000": sum(value > PREFLIGHT_BYTE_LIMIT for value in sizes),
            "over_16384": sum(value > HARD_BYTE_LIMIT for value in sizes),
        },
    }


def capture_strategy(task, checkpoint_state, config, budgets, strategy):
    fake_client = baseline.SyntheticC1ResponseClient(task)
    executor = CaptureOnlyExecutor(
        exploratory_budgets=budgets,
        prompt_estimator=FakePromptEstimate(),
        config=config,
        client=fake_client,
        history_strategy=strategy,
    )
    executor.budget_stage = "C"

    state = checkpoint_state
    first_step = len(checkpoint_state.completed_steps) + 1

    for offset in range(CONTINUATION_CALLS):
        result = executor(task, state, first_step + offset)
        state = result.state

    if len(fake_client.calls) != CONTINUATION_CALLS:
        raise RuntimeError(
            f"{strategy}: expected {CONTINUATION_CALLS} captured calls; "
            f"got {len(fake_client.calls)}."
        )

    expected_lengths = (
        [2, 4, 6, 8] if strategy == "cumulative" else [2, 2, 2, 2]
    )
    actual_lengths = [len(call["messages"]) for call in fake_client.calls]
    if actual_lengths != expected_lengths:
        raise RuntimeError(
            f"{strategy}: unexpected message lengths {actual_lengths}; "
            f"expected {expected_lengths}."
        )

    expected_conversation_length = 9 if strategy == "cumulative" else 0
    if executor.conversation_length != expected_conversation_length:
        raise RuntimeError(
            f"{strategy}: unexpected final conversation length "
            f"{executor.conversation_length}."
        )

    return fake_client.calls


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dataset",
        type=Path,
        default=baseline.DEFAULT_DATASET,
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=(
            PROJECT_ROOT
            / "data"
            / "audits"
            / "c_history_strategies_synthetic_no_generation.json"
        ),
    )
    args = parser.parse_args()

    dataset = args.dataset.expanduser().resolve()
    if not dataset.is_file():
        raise FileNotFoundError(dataset)

    dataset_digest = baseline.sha256_file(dataset)
    if dataset_digest != baseline.EXPECTED_DATASET_SHA256:
        raise ValueError(
            f"Dataset SHA-256 mismatch: {dataset_digest}"
        )

    # Explicitly use the Protocol 1.2 measurement envelope.
    config = OllamaConfig(
        max_input_tokens_per_call=TOKEN_LIMIT,
        max_preflight_request_bytes_per_call=PREFLIGHT_BYTE_LIMIT,
        max_request_bytes_per_call=HARD_BYTE_LIMIT,
        max_output_tokens=OUTPUT_TOKENS,
        num_ctx=CONTEXT_TOKENS,
    )

    if config.model != baseline.EXPECTED_MODEL:
        raise RuntimeError(f"Unexpected model: {config.model}")

    budgets = build_exploratory_budgets()
    policy = budgets["C"].policy
    if (
        policy.context_tokens != CONTEXT_TOKENS
        or policy.output_tokens_per_call != OUTPUT_TOKENS
    ):
        raise RuntimeError(
            "Default exploratory budget policy does not match "
            "the Protocol 1.2 measurement envelope."
        )

    # This client is used only for debug rendering and runner tokenization.
    # No chat()/generation method is called on it.
    tokenizer_client = OllamaChatClient(config)
    model_digest = tokenizer_client.verify_model_digest()
    if model_digest != baseline.EXPECTED_MODEL_DIGEST:
        raise RuntimeError(f"Unexpected model digest: {model_digest}")

    version_payload = baseline.read_json(
        config.base_url.rstrip("/") + "/api/version"
    )
    ollama_version = version_payload.get("version")
    # This audit run is explicitly pinned to the locally verified Ollama version.
    # The historical baseline helper remains unchanged at 0.40.25.
    EXPECTED_AUDIT_OLLAMA_VERSION = "0.40.26"
    if ollama_version != EXPECTED_AUDIT_OLLAMA_VERSION:
        raise RuntimeError(
            f"Expected audit Ollama {EXPECTED_AUDIT_OLLAMA_VERSION}; got {ollama_version!r}."
        )

    strategy_rows = {
        "cumulative": [],
        "stateless_c": [],
        "compacted_stateless_c": [],
        "bounded_stateless_c": [],
    }
    per_call_rows = {
        strategy: {index: [] for index in range(1, CONTINUATION_CALLS + 1)}
        for strategy in strategy_rows
    }

    eligible = 0
    seen_task_ids = set()
    debug_render_calls = 0
    tokenizer_calls = 0

    with dataset.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            record = json.loads(line)
            decomposition = record.get("question_decomposition")
            if (
                record.get("answerable") is not True
                or not isinstance(decomposition, list)
                or len(decomposition) not in {2, 3, 4}
            ):
                continue

            example = parse_musique_record(
                record, line_number=line_number
            )
            if example.task_id in seen_task_ids:
                raise ValueError(f"Duplicate task ID: {example.task_id}")
            seen_task_ids.add(example.task_id)

            task = example.agent_task
            checkpoint_state = baseline.synthetic_state(
                task=task,
                label="CHECKPOINT",
                history_events=2,
            )

            for strategy in strategy_rows:
                captured_calls = capture_strategy(
                    task,
                    checkpoint_state,
                    config,
                    budgets,
                    strategy,
                )

                task_measurements = []
                for call_index, captured in enumerate(
                    captured_calls, start=1
                ):
                    messages = captured["messages"]
                    schema = captured["output_schema"]

                    input_tokens = tokenizer_client.preflight_input_token_count(
                        messages=messages,
                        output_schema=schema,
                    )
                    request_bytes = serialized_request_size_bytes(
                        messages,
                        schema=schema,
                        overhead_bytes=512,
                    )

                    measurement = {
                        "task_id": example.task_id,
                        "call_index": call_index,
                        "input_tokens": input_tokens,
                        "request_bytes": request_bytes,
                        "message_count": len(messages),
                    }
                    task_measurements.append(measurement)
                    per_call_rows[strategy][call_index].append(
                        measurement
                    )
                    debug_render_calls += 1
                    tokenizer_calls += 1

                strategy_rows[strategy].append({
                    "task_id": example.task_id,
                    "source_line": line_number,
                    "hop_count": len(decomposition),
                    "calls": task_measurements,
                    "max_input_tokens": max(
                        row["input_tokens"] for row in task_measurements
                    ),
                    "max_request_bytes": max(
                        row["request_bytes"] for row in task_measurements
                    ),
                })

            eligible += 1
            if eligible % 100 == 0:
                print(
                    f"Audited {eligible}/"
                    f"{baseline.EXPECTED_ELIGIBLE_RECORDS} tasks...",
                    file=sys.stderr,
                    flush=True,
                )

    if eligible != baseline.EXPECTED_ELIGIBLE_RECORDS:
        raise ValueError(
            f"Expected {baseline.EXPECTED_ELIGIBLE_RECORDS} eligible tasks; "
            f"found {eligible}."
        )

    summaries = {}
    for strategy, task_rows in strategy_rows.items():
        flat = [
            call
            for task_row in task_rows
            for call in task_row["calls"]
        ]
        summaries[strategy] = {
            "all_calls": summarize(flat),
            "by_call_index": {
                str(index): summarize(per_call_rows[strategy][index])
                for index in range(1, CONTINUATION_CALLS + 1)
            },
            "mean_task_max_input_tokens": round(
                statistics.mean(
                    row["max_input_tokens"] for row in task_rows
                ),
                2,
            ),
            "mean_task_max_request_bytes": round(
                statistics.mean(
                    row["max_request_bytes"] for row in task_rows
                ),
                2,
            ),
        }

    cumulative_tokens = summaries["cumulative"]["all_calls"]["input_tokens"]
    stateless_tokens = summaries["stateless_c"]["all_calls"]["input_tokens"]
    compacted_tokens = summaries["compacted_stateless_c"]["all_calls"]["input_tokens"]
    bounded_tokens = summaries["bounded_stateless_c"]["all_calls"]["input_tokens"]
    cumulative_bytes = summaries["cumulative"]["all_calls"]["request_bytes"]
    stateless_bytes = summaries["stateless_c"]["all_calls"]["request_bytes"]
    compacted_bytes = summaries["compacted_stateless_c"]["all_calls"]["request_bytes"]
    bounded_bytes = summaries["bounded_stateless_c"]["all_calls"]["request_bytes"]

    stateless_compacted_identical = (
        summaries["stateless_c"]["all_calls"]
        == summaries["compacted_stateless_c"]["all_calls"]
    )

    report = {
        "status": "complete",
        "audit_type": "synthetic_c_history_strategy_comparison_no_generation",
        "generation_calls_made": 0,
        "debug_render_calls_made": debug_render_calls,
        "runner_tokenizer_calls_made": tokenizer_calls,
        "dataset_filename": dataset.name,
        "dataset_sha256": dataset_digest,
        "eligible_task_count": eligible,
        "model": config.model,
        "model_digest": model_digest,
        "ollama_server_version": ollama_version,
        "measurement_limits": {
            "input_tokens_per_call": TOKEN_LIMIT,
            "preflight_request_bytes": PREFLIGHT_BYTE_LIMIT,
            "hard_request_bytes": HARD_BYTE_LIMIT,
            "context_tokens": CONTEXT_TOKENS,
            "output_tokens": OUTPUT_TOKENS,
        },
        "calls_per_task_per_strategy": CONTINUATION_CALLS,
        "strategy_summaries": summaries,
        "implementation_observations": {
            "stateless_c_and_compacted_stateless_c_measurements_identical": (
                stateless_compacted_identical
            ),
            "note": (
                "The current adapter builds the same full-state, two-message C prompt "
                "for stateless_c and compacted_stateless_c. Verify the adapter implementation "
                "before interpreting compacted_stateless_c as an actual compaction method."
            ),
        },
        "aggregate_comparison": {
            "input_token_p50_delta_cumulative_minus_stateless": (
                cumulative_tokens["p50"] - stateless_tokens["p50"]
            ),
            "input_token_p95_delta_cumulative_minus_stateless": (
                cumulative_tokens["p95"] - stateless_tokens["p95"]
            ),
            "input_token_max_delta_cumulative_minus_stateless": (
                cumulative_tokens["max"] - stateless_tokens["max"]
            ),
            "request_byte_p95_delta_cumulative_minus_stateless": (
                cumulative_bytes["p95"] - stateless_bytes["p95"]
            ),
            "request_byte_max_delta_cumulative_minus_stateless": (
                cumulative_bytes["max"] - stateless_bytes["max"]
            ),
            "input_token_p50_delta_stateless_minus_compacted": (
                stateless_tokens["p50"] - compacted_tokens["p50"]
            ),
            "input_token_p95_delta_stateless_minus_compacted": (
                stateless_tokens["p95"] - compacted_tokens["p95"]
            ),
            "input_token_max_delta_stateless_minus_compacted": (
                stateless_tokens["max"] - compacted_tokens["max"]
            ),
            "request_byte_p95_delta_stateless_minus_compacted": (
                stateless_bytes["p95"] - compacted_bytes["p95"]
            ),
            "request_byte_max_delta_stateless_minus_compacted": (
                stateless_bytes["max"] - compacted_bytes["max"]
            ),
            "input_token_p50_delta_stateless_minus_bounded": (
                stateless_tokens["p50"] - bounded_tokens["p50"]
            ),
            "input_token_p95_delta_stateless_minus_bounded": (
                stateless_tokens["p95"] - bounded_tokens["p95"]
            ),
            "input_token_max_delta_stateless_minus_bounded": (
                stateless_tokens["max"] - bounded_tokens["max"]
            ),
            "request_byte_p95_delta_stateless_minus_bounded": (
                stateless_bytes["p95"] - bounded_bytes["p95"]
            ),
            "request_byte_max_delta_stateless_minus_bounded": (
                stateless_bytes["max"] - bounded_bytes["max"]
            ),
        },
        "limitations": [
            "All continuation responses and checkpoint states are synthetic fixtures.",
            "This audit measures prompt size and token counts, not answer quality.",
            "All four C strategies receive the same task and synthetic state progression.",
            "In the current adapter implementation, compacted_stateless_c uses the same full-state prompt projection as stateless_c; it is included as a separately named strategy for explicit comparison, not assumed to compact state.",
            "bounded_stateless_c limits selected state fields while preserving the full provisional answer, evidence, uncertainties, and remaining tasks.",
            "Ollama debug rendering and runner tokenization are used; no generation endpoint is called.",
            "Protocol 1.2 limits are comparison thresholds only; this audit does not authorize live inference.",
            "No protocol configuration or approval flags are modified.",
        ],
        "audited_at_utc": datetime.now(timezone.utc).isoformat(),
        "results": strategy_rows,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")

    print(json.dumps(
        {key: value for key, value in report.items() if key != "results"},
        indent=2,
    ))
    print(f"\nFull audit written to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
