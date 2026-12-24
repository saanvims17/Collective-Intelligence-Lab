# Draft Protocol 1.2 Resource Amendment — Full-Split Initial Prompt Audit

**Status:** DRAFT — NOT APPROVED — NOT EXECUTABLE  
**Branch:** `research/race-self-recovery`  
**Scope:** Initial Condition C1 prompts only; no benchmark inference was performed.

## 1. Evidence

A no-generation audit measured the exact initial C1 prompt shape for all 2,417 eligible answerable MuSiQue-Ans dev tasks (2–4 hops).

### Input-token distribution

| Metric | Measured value |
|---|---:|
| p50 | 2,977 |
| p90 | 3,783 |
| p95 | 4,115 |
| Maximum | 5,808 |
| Tasks exceeding the current 3,072-token limit | 1,035 / 2,417 (42.8%) |

Hop-stratum results:

| Hops | Tasks | Exceeding 3,072 tokens | Maximum |
|---|---:|---:|---:|
| 2 | 1,252 | 450 | 5,181 |
| 3 | 760 | 388 | 5,808 |
| 4 | 405 | 197 | 5,455 |

### Serialized request-byte distribution

| Metric | Measured value |
|---|---:|
| Minimum | 7,427 |
| p50 | 13,896 |
| p90 | 17,505 |
| p95 | 18,620 |
| p99 | 20,983 |
| Maximum | 24,648 |
| Exceeding current 15,000-byte preflight limit | 812 / 2,417 (33.6%) |
| Exceeding current 16,384-byte hard limit | 422 / 2,417 (17.5%) |

The previously discussed 24,576-byte hard limit is insufficient: the observed maximum is 24,648 bytes.

## 2. Candidate resource envelope

The following values are proposed for evaluation, not approved settings:

| Setting | Current Protocol 1.2 value | Candidate |
|---|---:|---:|
| Maximum input tokens per call | 3,072 | 6,144 |
| Preflight serialized request bytes | 15,000 | 28,672 |
| Hard serialized request bytes | 16,384 | 32,768 |
| Context window | 4,096 | 8,192 |
| Maximum output tokens per call | 512 | 512 |

Rationale:
- 6,144 input tokens exceed the observed initial-prompt maximum of 5,808.
- 28,672 preflight bytes exceed the observed maximum of 24,648.
- 32,768 hard bytes provide additional enforcement headroom.
- An 8,192-token context is a candidate only. It must be verified against actual runtime request construction and model behavior; it is not inferred from the model's advertised context capability.

## 3. Scope limitations and required follow-up

This audit covers only the initial C1 prompt shape. It does **not** establish feasibility for:
- single-agent continuation/recovery prompts;
- Condition D multi-agent aggregation prompts;
- full per-task or aggregate token budgets;
- runtime memory usage, latency, or throughput under parallel execution.

Before enabling inference, run equivalent no-generation serialization/tokenizer audits for continuation and Condition D prompt shapes, confirm aggregate budgets, and update tests/configuration to match the approved envelope.

## 4. Approval boundary

This document is a resource proposal only. It does not approve Protocol 1.2, create or authorize a benchmark manifest, change approval flags, or authorize live inference. All existing approval gates remain unchanged.