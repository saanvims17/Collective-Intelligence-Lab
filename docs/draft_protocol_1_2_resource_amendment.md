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

A second no-generation audit measured a manually mirrored C continuation shape and the production D aggregation payload builder for all 2,417 tasks. It made 4,834 debug-render calls and 4,834 runner-tokenizer calls, with zero generation calls. **The C measurements are now withdrawn as non-production-fidelity evidence**: the script did not exercise the actual fresh C executor initialized from checkpoint state or its four serial post-checkpoint calls.

**Input-token distribution**

| Metric | C continuation | D aggregation |
|---|---:|---:|
| Minimum | 1,822 | 2,169 |
| p50 | 3,241 | 3,583 |
| p90 | 4,047 | 4,390 |
| p95 | 4,379 | 4,717 |
| Maximum | 6,072 | 6,411 |
| Tasks exceeding 6,144 | 0 | 1 |

**Serialized request-byte distribution**

| Metric | C continuation | D aggregation |
|---|---:|---:|
| Minimum | 8,890 | 10,480 |
| p50 | 15,359 | 16,954 |
| p90 | 18,968 | 20,571 |
| p95 | 20,083 | 21,680 |
| p99 | 22,446 | 24,035 |
| Maximum | 26,111 | 27,700 |
| Exceeding 28,672-byte candidate preflight | 0 | 0 |
| Exceeding 32,768-byte candidate hard limit | 0 | 0 |

**D outlier**

The sole D task exceeding the 6,144-token candidate input ceiling is:

- Task ID: `3hop1__617062_127905_67954`
- Dataset source line: 1,341
- Hop count: 3
- Input tokens: 6,411
- Estimated serialized request bytes: 23,718

The next-largest D prompt is 6,058 tokens. The observed D maximum exceeds 6,144 by 267 tokens.

### 1.3 Cross-audit maxima

| Prompt shape | Maximum input tokens | Maximum request bytes |
|---|---:|---:|
| Initial C1 | 5,808 | 24,648 |
| C continuation (manual mirror; withdrawn) | 6,072 | 26,111 |
| D aggregation (synthetic state) | 6,411 | 27,700 |

Among the currently retained measurements, D aggregation has the largest observed token and byte footprints; the earlier C row is withdrawn pending the corrected production-executor audit.

## 2. Revised candidate resource envelope

The following is a **candidate for review and further validation**, not an approved configuration.

| Setting | Current Protocol 1.2 value | Earlier candidate | Revised candidate |
|---|---:|---:|---:|
| Maximum input tokens per call | 3,072 | 6,144 | **6,656** |
| Preflight serialized request bytes | 15,000 | 28,672 | **28,672** |
| Hard serialized request bytes | 16,384 | 32,768 | **32,768** |
| Context window | 4,096 | 8,192 | **8,192** |
| Maximum output tokens per call | 512 | 512 | **512** |

Rationale:

- **6,656 input tokens** covers the largest currently retained production-builder observation (D aggregation: 6,411) with 245 tokens of margin. The C continuation maximum is not yet established because the earlier C measurement was manually mirrored and has been withdrawn. With 512 output tokens, the configured input-plus-output ceiling is 7,168, leaving 1,024 tokens within an 8,192-token context.
- **28,672 preflight bytes** exceeds the largest observed request (27,700) by 972 bytes.
- **32,768 hard bytes** exceeds the largest observed request by 5,068 bytes.
- **8,192 context** was used for the C/D tokenizer audit. The local `ollama ps` output showed the loaded model at context 8,192. The runner status endpoint separately advertised a model ContextLength of 262,144; that advertised capability must not be confused with the active loaded context.

The byte margins, especially the 972-byte preflight margin, are measured margins rather than a guarantee for live generated states.

## 3. Audit artifacts and reproducibility

The local audit outputs are:

- `data/audits/qwen35_full_split_initial_c1_prompt_audit.json`
- `data/audits/qwen35_full_split_c_continuation_d_aggregation_synthetic_audit.json` — historical report; its C measurements are withdrawn.
- `data/audits/qwen35_full_split_c_production_executor_d_aggregation_synthetic_audit_v2.json` — output path for the corrected audit; it has not yet been run.

The corrected script is designed to record four actual production-executor C request shapes per task using a deterministic fake client, alongside the production D aggregation payload builder. It then uses the pinned local runner tokenizer for captured messages. The expected audit remains zero-generation; the script reports the observed call counts and per-call measurements. Dataset SHA-256 remains:

`15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b`.

## 4. Interpretation and limitations

1. The initial C1 audit measured the initial prompt shape. The earlier C/D audit used synthetic observable states and assistant output. Its C path manually mirrored messages and did not exercise the production C executor; its C token/byte distribution is withdrawn and must not be used as a validated C maximum. D used the production aggregation payload builder but still used synthetic agent states.
2. The D measurement characterizes the production aggregation payload builder under synthetic agent states. The corrected C audit will characterize the production executor's four-call message construction under synthetic checkpoint/output states. Neither establishes the empirical distribution or upper bound of live experiment prompts.
3. Passing the byte limits in these audits does not establish aggregate token-budget feasibility, parallel peak memory, latency, throughput, or cost.
4. The candidate 8,192-token context was explicitly used for the C/D audit and verified in the local loaded-process listing. The runner's advertised maximum context is not evidence that a particular runtime request used that context.
5. No benchmark generation calls were made. No approval flags, protocol configuration, manifest, or execution gates were changed.

## 5. Required work before protocol freeze or inference

- Review the revised 6,656 / 28,672 / 32,768 / 8,192 candidate envelope.
- Run the corrected no-generation audit script `research/runtime_architecture_switching/scripts/audit_c_continuation_d_aggregation_synthetic.py` (new default output: `data/audits/qwen35_full_split_c_production_executor_d_aggregation_synthetic_audit_v2.json`). It drives the actual C executor for all four serial post-checkpoint calls with a deterministic fake client, then tokenizes each captured request; no generation calls should occur.
- Reassess the candidate per-call input ceiling after the corrected C results are available.
- Reconcile per-condition aggregate input budgets: the production runner gives C four serial call opportunities and D three agent calls plus one aggregation call. At a 6,656-token per-call ceiling, each matched C/D condition requires an aggregate input ceiling of 26,624 tokens (4 × 6,656), not the current 12,288 (4 × 3,072). The output ceiling remains 2,048 (4 × 512).
- Establish a defensible bound or measurement plan for generated continuation and agent-state sizes; synthetic fixtures alone cannot validate live-state tails.
- Review parallel peak memory, latency, throughput, and operational resource limits.
- Update configuration, tests, and manifest only after the protocol amendment is explicitly approved.
- Obtain explicit Protocol 1.2 approvals before any benchmark inference.

## 6. Approval boundary

**This amendment remains a draft.** It does not approve Protocol 1.2, authorize manifest creation, change any approval flags, or authorize live inference. Existing approval gates remain unchanged.
