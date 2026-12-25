# Draft Protocol 1.2 Resource Amendment — Full-Split Prompt-Shape Audits

**Status:** DRAFT — NOT APPROVED — NOT EXECUTABLE  
**Branch:** `research/race-self-recovery`  
**Dataset:** `musique_ans_v1.0_dev.jsonl`  
**Eligible tasks:** 2,417 answerable 2–4 hop tasks  
**Model:** `qwen3.5:9b` (`d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911`)  
**Ollama server:** `0.40.25`  
**Inference calls:** 0 across all audits

This document consolidates three no-generation prompt-shape audits. It proposes candidate resource settings only; it does not approve Protocol 1.2 or authorize benchmark execution.

## 1. Audit evidence

### 1.1 Initial Condition C1 prompts

The exact initial C1 prompt shape was audited for all 2,417 eligible tasks.

**Input tokens**

| Metric | Measured value |
|---|---:|
| p50 | 2,977 |
| p90 | 3,783 |
| p95 | 4,115 |
| Maximum | 5,808 |
| Exceeding the current 3,072-token limit | 1,035 / 2,417 (42.8%) |

**Hop strata**

| Hops | Tasks | Exceeding 3,072 tokens | Maximum |
|---|---:|---:|---:|
| 2 | 1,252 | 450 | 5,181 |
| 3 | 760 | 388 | 5,808 |
| 4 | 405 | 197 | 5,455 |

**Serialized request bytes**

| Metric | Measured value |
|---|---:|
| Minimum | 7,427 |
| p50 | 13,896 |
| p90 | 17,505 |
| p95 | 18,620 |
| p99 | 20,983 |
| Maximum | 24,648 |
| Exceeding current 15,000-byte preflight | 812 / 2,417 (33.6%) |
| Exceeding current 16,384-byte hard limit | 422 / 2,417 (17.5%) |

The previously considered 24,576-byte hard limit is below the observed maximum (24,648 bytes).

### 1.2 Condition C continuation and Condition D aggregation

A corrected no-generation audit exercised the production `OllamaC1StepExecutor` for all four serial post-checkpoint C calls using a deterministic fake client, and the production D aggregation payload builder, for all 2,417 tasks. It made 12,085 debug-render calls and 12,085 runner-tokenizer calls, with zero generation calls. The C summary reports each task's maximum across its four captured calls; per-call measurements are retained in the full JSON report.

**Input-token distribution (per-task worst call)**

| Metric | C continuation | D aggregation |
|---|---:|---:|
| Minimum | 2,604 | 2,169 |
| p50 | 4,023 | 3,583 |
| p90 | 4,829 | 4,390 |
| p95 | 5,161 | 4,717 |
| Maximum | 6,854 | 6,411 |
| Tasks exceeding 6,144 | 8 | 1 |

**Serialized request-byte distribution (per-task worst call)**

| Metric | C continuation | D aggregation |
|---|---:|---:|
| Minimum | 13,439 | 10,480 |
| p50 | 19,908 | 16,954 |
| p90 | 23,517 | 20,571 |
| p95 | 24,632 | 21,680 |
| p99 | 26,995 | 24,035 |
| Maximum | 30,660 | 27,700 |
| Exceeding 28,672-byte candidate preflight | 5 | 0 |
| Exceeding 32,768-byte candidate hard limit | 0 | 0 |

C's maximum request is 30,660 bytes, below the 32,768-byte candidate hard limit. The corrected C maximum is larger than the withdrawn manual-mirror maximum, confirming why the production executor path was necessary.

### 1.3 Cross-audit maxima

| Prompt shape | Prompt shape | Maximum input tokens | Maximum request bytes |
|---|---:|---:|
| Initial C1 | 5,808 | 24,648 |
| C continuation (production executor; synthetic state) | 6,854 | 30,660 |
| D aggregation (synthetic state) | 6,411 | 27,700 |

The corrected C continuation has the largest observed token and byte footprints in the current no-generation audits.

## 2. Revised candidate resource envelope

The following is a **candidate for review and further validation**, not an approved configuration.

| Setting | Current Protocol 1.2 value | Earlier candidate | Revised candidate |
|---|---:|---:|---:|
| Maximum input tokens per call | 3,072 | 6,144 | **7,168** |
| Preflight serialized request bytes | 15,000 | 28,672 | **32,768** |
| Hard serialized request bytes | 16,384 | 32,768 | **36,864** |
| Context window | 4,096 | 8,192 | **8,192** |
| Maximum output tokens per call | 512 | 512 | **512** |

Rationale:

- **7,168 input tokens** covers the corrected C maximum (6,854) with 314 tokens of margin and the D maximum (6,411) with 757 tokens. With 512 output tokens, the configured input-plus-output ceiling is 7,680, leaving 512 tokens within an 8,192-token context. This is a narrow measured margin, not a live-state guarantee.
- **32,768 preflight bytes** exceeds the corrected C maximum (30,660) by 2,108 bytes.
- **36,864 hard bytes** exceeds the corrected C maximum by 6,204 bytes.
- **8,192 context** was used for the C/D tokenizer audit. The local `ollama ps` output showed the loaded model at context 8,192. The runner status endpoint separately advertised a model ContextLength of 262,144; that advertised capability must not be confused with the active loaded context.

The byte margins, especially the 972-byte preflight margin, are measured margins rather than a guarantee for live generated states.

## 3. Audit artifacts and reproducibility

The local audit outputs are:

- `data/audits/qwen35_full_split_initial_c1_prompt_audit.json`
- `data/audits/qwen35_full_split_c_continuation_d_aggregation_synthetic_audit.json` — historical report; its C measurements are withdrawn.
- `data/audits/qwen35_full_split_c_production_executor_d_aggregation_synthetic_audit_20261225.json` — first completed corrected audit report (local run, 2026-12-25).
- `data/audits/qwen35_full_split_c_production_executor_d_aggregation_synthetic_audit_20261225_v2.json` — repeat run against the revised 7,168 / 32,768 / 36,864 candidate thresholds (local run, 2026-12-25).

The corrected script recorded four production-executor C request shapes per task using a deterministic fake client, alongside the production D aggregation payload builder. It used the pinned local runner tokenizer for captured messages. The completed audit was zero-generation; the report includes per-call measurements and task-level worst-call summaries. A second full-split run against the revised candidate thresholds again found zero C or D tasks exceeding any candidate token or byte limit: C maxima were 6,854 tokens / 30,660 bytes and D maxima were 6,411 tokens / 27,700 bytes. This repeat run checks deterministic reproducibility of the synthetic fixture path, not live-state generalization. Dataset SHA-256 remains:

`15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b`.

## 4. Interpretation and limitations

1. The initial C1 audit measured the initial prompt shape. The earlier C/D audit used synthetic observable states and assistant output. Its C path manually mirrored messages and did not exercise the production C executor; its C token/byte distribution is withdrawn and must not be used as a validated C maximum. D used the production aggregation payload builder but still used synthetic agent states.
2. The D measurement characterizes the production aggregation payload builder under synthetic agent states. The corrected C audit characterizes the production executor's four-call message construction under synthetic checkpoint/output states. Neither establishes the empirical distribution or upper bound of live experiment prompts.
3. Passing the byte limits in these audits does not establish aggregate token-budget feasibility, parallel peak memory, latency, throughput, or cost.
4. The candidate 8,192-token context was explicitly used for the C/D audit and verified in the local loaded-process listing. The runner's advertised maximum context is not evidence that a particular runtime request used that context.
5. No benchmark generation calls were made. No approval flags, protocol configuration, manifest, or execution gates were changed.

## 5. Required work before protocol freeze or inference

- Review the revised 7,168 / 32,768 / 36,864 / 8,192 candidate envelope against the completed corrected synthetic-state audit.
- Reconcile per-condition aggregate input budgets: the production runner gives C four serial call opportunities and D three agent calls plus one aggregation call. At a 7,168-token per-call ceiling, each matched C/D condition requires an aggregate input ceiling of 28,672 tokens (4 × 7,168), not the current 12,288 (4 × 3,072). The output ceiling remains 2,048 (4 × 512).

### 5.1 Aggregate-budget and parallel-execution analysis

The current runner implementation derives the matched C/D pool as:

`d_call_ceiling = 3 * post_checkpoint_steps + 1`

`condition_input_limit = max_input_tokens_per_call * d_call_ceiling`

`condition_output_limit = max_output_tokens_per_call * d_call_ceiling`

For the technical pilot (`post_checkpoint_steps=1`), this is four calls per condition. With the candidate limits, both C and D therefore require an aggregate input pool of **28,672** and aggregate output pool of **2,048** tokens. This is a reservation ceiling, not a prediction that all four calls will consume their maximum.

The implementation supports this allocation without changing the execution design:

- C makes four serial calls through one continuing executor. At most one C request reservation is outstanding at a time.
- D submits exactly three agents to `ThreadPoolExecutor(max_workers=3)`. Each agent shares the same thread-safe D `ConditionTokenBudget`; the lock makes reservation checks atomic. At the start of three concurrent calls, the worst-case outstanding reservation is 21,504 input / 1,536 output tokens. After those calls reconcile, the aggregator runs and reserves the fourth call's 7,168 / 512 allowance.
- D aggregation starts only after all three agent futures return. The fourth reservation therefore does not overlap the three agent reservations.
- The current reservation logic reserves each call's full configured input and output ceilings before dispatch, then reconciles against Ollama-reported usage. Ambiguous post-dispatch failures retain the reservation and halt the condition.

**Operational capacity is not yet demonstrated.** The code requests three concurrent agent calls, but that alone does not prove that the local Ollama server will sustain three parallel sequences at an 8,192-token context on the Apple M3 / 16 GiB unified-memory machine. A previous local environment observation recorded `OLLAMA_NUM_PARALLEL=3` and `OLLAMA_MAX_LOADED_MODELS=1`; these values must be re-verified in the actual server process used for the pilot. The runner's advertised 262,144 context is not evidence of active parallel capacity. The successful prompt-shape audits verified a loaded context of 8,192 but did not issue concurrent generation requests.

Before approval, record a no-generation runtime-capacity snapshot (server process environment, active model/context, available unified memory / memory pressure, and Ollama parallel setting). Then decide whether three simultaneous 8,192-context requests are acceptable. Do not silently reduce D concurrency: that would change the intended parallel condition and its latency treatment. If three-way concurrency cannot be supported, the protocol must explicitly amend the hardware/runtime target or experimental design before inference.

**Code/config synchronization required after approval:** the runner derives its pool from per-call limits and call count, but the technical-pilot validator and successful-run ledger validator still pin the old 3,072 input, 15,000 preflight bytes, 16,384 hard bytes, 4,096 context, and 12,288 aggregate input values. A protocol amendment must update these validator expectations, the JSON config, the persisted budget assertions, and tests together. None of those executable settings are changed by this draft amendment.
- Completed: re-ran the no-generation audit after updating its candidate thresholds. All C and D task-level maxima fit the revised per-call and byte thresholds; this confirms the synthetic fixture audit is internally consistent, not that live generated states cannot exceed them.
- Establish a defensible bound or measurement plan for generated continuation and agent-state sizes; synthetic fixtures alone cannot validate live-state tails.
- Review parallel peak memory, latency, throughput, and operational resource limits.
- Update configuration, tests, and manifest only after the protocol amendment is explicitly approved.
- Obtain explicit Protocol 1.2 approvals before any benchmark inference.

## 6. Approval boundary

**This amendment remains a draft.** It does not approve Protocol 1.2, authorize manifest creation, change any approval flags, or authorize live inference. Existing approval gates remain unchanged.
