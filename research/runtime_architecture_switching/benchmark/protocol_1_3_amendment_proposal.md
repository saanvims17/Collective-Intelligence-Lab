# Protocol 1.3 Amendment Proposal — Model-Aware Input Preflight

**Status:** Draft proposal only. Not an approved protocol, not an implementation specification, and not authorization for model execution.

**Supersedes:** Nothing. Protocol 1.2 and all of its run artifacts remain immutable historical records.

**Purpose:** Resolve the known mismatch between serialized-request byte size and actual Ollama input-token usage without changing the benchmark task, Condition A semantics, or the resource ceilings.

## 1. Background and verified evidence

Protocol 1.2 uses a 15,000-byte early-rejection threshold and an independent 16,384-byte hard request ceiling. The byte estimate is the UTF-8 serialization of messages plus the structured-output schema and a fixed 512-byte envelope allowance. It is explicitly not a tokenizer.

The historical v1.1 run provides the following verified observations:

| Request | Accounted bytes | Ollama input tokens | Input-token limit | Outcome |
|---|---:|---:|---:|---|
| Initial checkpoint | 14,581 | 2,935 | 3,072 | Dispatched; within limit |
| Condition A continuation | 15,852 | 3,229 | 3,072 | Dispatched; 157 tokens over limit |

The preserved active-executor attempt log and ledger failure record both contain the 15,852-byte / 3,229-input-token continuation measurements. They are two persisted records of the same execution, not independent observations.

For the checksum-verified Protocol 1.2 manifest, the offline initial-request audit found:

| Task | Hops | Initial accounted bytes | Headroom below 15,000 |
|---|---:|---:|---:|
| 3-hop task | 3 | 14,581 | 419 |
| 4-hop task | 4 | 13,443 | 1,557 |
| 2-hop task | 2 | 10,984 | 4,016 |

All three initial requests pass the current byte gate. The first 3-hop checkpoint generation returned 2,935 input tokens and 135 output tokens. Its subsequent Condition A continuation was rejected by the Protocol 1.2 15,000-byte preflight at 15,852 bytes, before dispatch. No Condition A generation occurred in that Protocol 1.2 run.

These observations establish a continuation-history growth problem for the first task. They do not establish a general byte-to-token conversion or a universally safe byte threshold.

## 2. Goals

Protocol 1.3 should:

1. Preserve the exact Condition A history invariant.
2. Enforce the existing 3,072-input-token and 512-output-token per-call limits before generation dispatch wherever a validated local preflight mechanism can do so.
3. Retain Ollama's returned `prompt_eval_count` and `eval_count` as authoritative post-generation measurements.
4. Keep the existing 4,096-token context, model identity, decoding settings, no-retry rule, and C/D aggregate budgets unchanged unless a separately justified amendment is proposed.
5. Make preflight errors, uncertainty, and conservative headroom explicit and auditable.
6. Avoid changing task selection, evidence content, prompts, schemas, checkpoint timing, architecture definitions, or the primary D-versus-C comparison.

## 3. Non-goals and prohibited shortcuts

The following are not acceptable solutions:

- Raising the 15,000-byte threshold to 16,384 bytes without a validated token-counting preflight. The known 15,852-byte request used 3,229 input tokens and exceeded the token cap.
- Removing candidate passages, shortening evidence, changing the manifest, or substituting tasks.
- Truncating, compacting, summarizing, resetting, or reconstructing Condition A's conversation history.
- Giving A a fresh executor or otherwise changing A into a different continuation treatment.
- Increasing the 3,072-input-token limit or reducing the 512-token output reservation merely to make the request fit.
- Retrying ambiguous post-dispatch failures.
- Treating bytes, characters, or a generic tokenizer estimate as exact Ollama input tokens.
- Pooling any tuned Protocol 1.3 run into confirmatory analysis without a separately prespecified justification.

## 4. Candidate preflight approaches

### Option A — Ollama-compatible tokenize-only path

Investigate whether the pinned Ollama server/runtime exposes a supported tokenize-only operation that accepts the same model, messages, chat template, and relevant formatting configuration as the generation request.

Before adoption, demonstrate that it counts the same effective input that Ollama later reports as `prompt_eval_count`. Do not assume that an endpoint, API field, or CLI command exists; verify it against the pinned Ollama server/client version and model.

### Option B — Local tokenizer plus exact chat-template rendering

Investigate tokenization from the exact pinned model artifact and the exact Ollama chat template. The preflight must account for:

- the complete ordered system/user/assistant message history;
- the exact model-specific chat template and special tokens;
- the structured-output `format` schema and whether/how it contributes to prompt evaluation;
- any server-side prompt transformation or metadata that affects the actual input;
- the exact model digest and runtime version.

A generic Qwen tokenizer or tokenization of message content without the server's chat-template rendering is insufficient.

### Option C — Retain byte-only admission

If neither A nor B can be validated to a defensible standard, retain a conservative byte-only gate and accept that some otherwise valid continuations may stop before dispatch. This is safer than silently relaxing the guard, but it does not resolve the current feasibility blocker.

**Preferred direction:** Investigate A first, then B. Adopt neither until its measured behavior is validated. Option C is the fail-closed fallback, not a route to claim successful end-to-end feasibility.

## 5. Required validation before changing the execution gate

Validation must proceed in separate stages.

### Stage 0 — Offline/runtime feasibility inspection

No model generation calls.

- Confirm the exact pinned Ollama server/client versions and model digest.
- Inspect the installed model artifact and the exact Ollama chat template.
- Determine whether a supported tokenize-only interface exists.
- Determine how structured-output schema constraints affect the server's effective prompt token count.
- Build a deterministic local harness that receives the exact request inputs used by the executor.
- Preserve the two historical byte/token observations as regression fixtures, while clearly labeling them as only two observations from one task sequence.
- Verify that preflight failure occurs before generation dispatch and that no token reservation is consumed on a rejected request.

Deliverable: a feasibility report identifying the supported counting mechanism, exact inputs it counts, known gaps, and a go/no-go recommendation.

### Stage 1 — Token-count parity study

This stage requires its own explicit approval if it involves any live Ollama request or model execution. No approval is implied by this proposal.

For a representative calibration set, compare the preflight count with Ollama's returned `prompt_eval_count`. Include:

- initial requests with varying evidence lengths;
- multi-turn continuations with retained assistant history;
- structured-output requests using the frozen schema;
- requests near the 3,072-token input boundary;
- the exact Condition A continuation shape;
- Unicode and long-passage cases.

Separate calibration and held-out validation cases. Report exact-match rate, maximum undercount, maximum overcount, absolute error distribution, and boundary classification errors. A zero-undercount result on a small sample is not a universal guarantee; report the sample size and limits.

If the preflight is not exact, define a conservative upper-bound policy from held-out validation. The policy must demonstrate that its safety margin does not understate actual input tokens on the validation set and must explicitly state that it is an empirical bound, not a mathematical guarantee.

### Stage 2 — Offline implementation and regression tests

Only after the counting method is selected:

- implement the preflight behind a fail-closed interface;
- bind it to the exact model digest and runtime/template version;
- reject unknown or mismatched model/template identities;
- enforce `estimated_input_tokens + approved_headroom <= 3,072` if an empirically bounded estimator is used;
- preserve the independent 16,384-byte hard request ceiling as a transport/request-size safeguard;
- retain the existing byte measurement for diagnostics and reproducibility;
- test that A's full original message history is passed unchanged;
- test no dispatch on preflight rejection;
- test no retry on ambiguous generation failure;
- test that post-generation actual usage is reconciled and any overrun halts the condition;
- test all checkpoint, A, B, C, D-agent, and D-aggregator request paths;
- test the matched C/D aggregate pools and full budget snapshots.

The exact token-preflight algorithm, calibration dataset, validation results, safety margin, and implementation hash must be frozen in the protocol before any pilot execution.

### Stage 3 — Protocol approval and execution

A completed implementation and passing offline tests do not authorize inference.

Before execution:

1. Publish the final Protocol 1.3 text and decision-log entry.
2. Freeze the exact token-preflight algorithm, code, model digest, server/client versions, chat template, prompts, schemas, task manifest, resource limits, and cost treatment.
3. Revalidate the existing ID-only manifest and dataset checksums. Do not regenerate or substitute tasks.
4. Obtain fresh explicit approval for Protocol 1.3 and continued use of the existing manifest.
5. Obtain separate fresh explicit approval for live local inference.
6. Use a new unique run directory. Never overwrite or modify Protocol 1.1 or Protocol 1.2 run artifacts.
7. Preserve the no-retry policy and halt on any ambiguous post-dispatch outcome.

## 6. Frozen elements proposed to carry forward

Unless an explicit, documented reason requires a further amendment, retain:

- MuSiQue-Ans dev split and the existing three-task ID-only manifest;
- the existing task IDs, source lines, and hop strata;
- Qwen `qwen3.5:9b` and the exact pinned model digest;
- temperature 0 and thinking disabled;
- 4,096-token context;
- 3,072 input tokens and 512 output tokens per call;
- four post-checkpoint call opportunities for each of C and D;
- 12,288 input and 2,048 output token pools for each of C and D;
- 33 planned generation calls for the complete three-task pilot;
- no retries;
- exact Condition A executor-history preservation;
- C as the primary single-agent checkpoint-resumption comparator and D as three independent agents plus one aggregator;
- D-versus-C as the primary technical comparison, with A/B diagnostic only;
- local Ollama execution and the existing observability approach.

The 15,000-byte threshold should be retained only as a separately labeled diagnostic early-rejection guard if the validated token preflight supersedes it. It must not be described as a token estimator. The 16,384-byte hard ceiling remains a separate serialized-request safeguard unless transport testing supports a reasoned change.

## 7. Decision gates

| Gate | Pass condition | If not passed |
|---|---|---|
| Runtime/tokenizer feasibility | A supported, reproducible method counts the exact effective request or its limitations are fully characterized | Keep byte-only fail-closed policy; do not relax threshold |
| Token parity | Held-out validation supports the declared exact or conservative-bound policy | Reject the method or redesign and revalidate |
| Condition A semantics | Full original conversation history is preserved byte-for-byte at the message-content level | Reject the implementation |
| Resource safety | Per-call and aggregate token limits, output reservations, and failure accounting are enforced | Stop; no execution approval |
| Reproducibility | Model/template/version/code/manifest hashes and all settings are pinned | Stop; no execution approval |
| Human approval | Fresh Protocol 1.3 approval and separate live-inference approval are recorded | No live inference |

## 8. Reporting requirements

Report the Protocol 1.2 event accurately:

- the initial checkpoint generation succeeded;
- Condition A's 15,852-byte continuation was rejected by the 15,000-byte preflight before dispatch;
- no Condition A generation occurred in that Protocol 1.2 run;
- B, C, D agents, and aggregation did not execute;
- no task-level benchmark result or D-versus-C comparison was produced.

Keep the v1.1 historical overrun separate: its 15,852-byte continuation was dispatched and returned 3,229 input tokens and 190 output tokens, exceeding the 3,072 input-token cap by 157 tokens.

Any future report must distinguish preflight estimates, actual Ollama usage, dispatched generation attempts, observed failures, protocol compliance, and experiment completion.

## 9. Approval status

This document is a proposal for review only.

- It does not amend the active Protocol 1.2 document.
- It does not change any configuration, threshold, prompt, schema, manifest, or source code.
- It does not authorize tokenizer calibration requests, model generation, or benchmark inference.
- It does not carry forward any prior live-inference approval.
- All existing failed-run artifacts remain immutable.

**Required next decision:** approve the Stage 0 offline/runtime feasibility inspection as the next engineering task, or request changes to this proposal. Any later live calibration or benchmark execution requires separate explicit approval.
