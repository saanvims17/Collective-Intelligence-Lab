# Protocol 1.4 — Technical Feasibility Proposal

**Status:** Proposed for offline implementation and review only. No model generation, task selection, manifest creation, retry, or live pilot is authorized by this document. The historical Protocol 1.2 and Protocol 1.3 approvals are consumed and must not be reused.

## 1. Purpose and scope

Protocol 1.4 is intended to repair the request-construction and execution-control problems exposed by the incomplete Protocol 1.3 attempt, then permit a new, separately approved technical-feasibility attempt.

The next technical-feasibility attempt is limited to the same three tasks and the same ID-only manifest already used in Protocol 1.3. The manifest must be reused byte-for-byte and its SHA-256 verified before any run. No task selection, resampling, substitution, or manifest regeneration is part of this protocol.

This is not the 24-task methodological pilot and not the confirmatory experiment.

## 2. Historical evidence motivating the amendment

Protocol 1.3 completed 4 of 33 planned generation calls. The next Condition C request was blocked before model dispatch at 16,241 serialized UTF-8 bytes, exceeding the 16,000-byte preflight threshold by 241 bytes while remaining below the 16,384-byte hard ceiling by 143 bytes. No retry was attempted. The run produced no complete task-level outcomes, no official evaluator scores, and no C-versus-D comparison.

The byte count is a request-size guard, not a token estimate. It does not establish that the request would have exceeded the 3,456-token input cap. The pinned local Qwen tokenizer/template estimator can be used as an additional offline diagnostic, but its current implementation excludes the JSON output schema and explicitly does not claim to reproduce Ollama's internal prompt accounting. Ollama's `prompt_eval_count` and `eval_count` remain the authoritative observed usage after generation.

Do not raise the byte threshold or token ceilings solely to make the failed request dispatch.

## 3. Frozen candidate execution scope

The proposed technical feasibility run retains the previous bounded scope:

| Item | Protocol 1.4 candidate |
|---|---|
| Provider/runtime | Local Ollama 0.40.26 |
| Model | Pinned `qwen3.5:9b` digest |
| Dataset | MuSiQue-Ans dev |
| Tasks | Existing three-task manifest, unchanged |
| Checkpoint | One fixed C1 step per task |
| Conditions | A, B, C, D |
| C calls | Four sequential calls |
| D calls | Three one-call parallel replicas plus one aggregator |
| A/B calls | One call each |
| Calls per task | 11 including initial checkpoint generation |
| Planned total | 33 generations |
| Temperature | 0; retain prior technical-feasibility setting |
| Retries | None |
| Preflight byte threshold | 16,000 bytes |
| Hard request byte ceiling | 16,384 bytes |
| Per-call input/output ceilings | 3,456 / 512 tokens |
| Context | 4,096 tokens; 128-token arithmetic headroom |

These are candidate settings carried forward for offline validation, not a finding that the resource policy is runtime-safe. The 128-token context headroom remains unvalidated. A new configuration must be separately versioned, internally consistent, and explicitly approved before any live use.

The planned 33 calls decompose per task as: one pre-treatment checkpoint call; one A call; one B call; four serial C calls; three parallel D-agent calls; and one D-aggregator call. The C and D post-checkpoint conditions each receive four generation-call opportunities and matched aggregate input/output token ceilings. Repeated checkpoint input and aggregator input are charged to D's shared pool.

## 4. Treatment invariants and request construction

### A — Continue

A must continue on the original executor instance with its complete original conversation history. Do not reset, truncate, compact, reconstruct, or rewrite A's history to fit a request ceiling. If A's unchanged request fails preflight, halt and preserve the failure.

### B — Restart

B uses a fresh executor, the original task, fixed evidence, and an empty initial execution state.

### C — Checkpoint resume

C uses one logical single-agent executor and four sequential generation calls. Each call receives the original task/evidence and the latest validated observable execution state. The proposed request-construction repair is to reconstruct each request from this state capsule rather than append the entire prior assistant/user message transcript to the next request. The state capsule includes completed steps, provisional answer, supporting evidence IDs, uncertainties, remaining work, assumptions, and observable history.

This changes the implementation of checkpoint continuation and must be treated as an explicit protocol definition, not a transparent optimization. It is acceptable only if offline equivalence tests show that all fields of the observable state are preserved, the next call receives the latest state, and no hidden reasoning or evaluator-only data is introduced. Do not apply this reconstruction policy to A.

### D — Architecture switch

D consists of three independent, identically configured one-call replicas. Each receives an identical copy of the immutable checkpoint and fixed task/evidence package. No replica can see another replica's output before aggregation. A centralized aggregator receives the original task/evidence, checkpoint, and all three validated observable outputs, then produces the final state.

D's three replicas and aggregator are one indivisible condition block for execution-order randomization.

### Request-size admission

Keep the 16,000-byte preflight and 16,384-byte hard ceiling unchanged for this candidate. Before live execution, offline validation must serialize every request shape for all three manifest tasks, including:
- checkpoint creation;
- A's complete-history continuation;
- B's fresh-task request;
- all four sequential C request states using synthetic bounded outputs;
- each D replica request;
- the full D aggregation payload with three synthetic maximum-schema outputs.

The test must report request bytes by task, condition, and step; fail if any request exceeds the selected threshold; and preserve the exact request hash and diagnostics. It must test the worst-case permitted output shape, not only a typical short fixture. No automatic shortening, evidence dropping, history truncation, or adaptive threshold increase is permitted to pass preflight.

The tokenizer/template estimate is an additional diagnostic. It must use verified tokenizer and template hashes, report that the output schema is excluded, and must not be presented as exact Ollama accounting. Offline checks must also verify the 3,456 input / 512 output ceilings fit the configured 4,096 context. A local no-generation preflight must be performed against the actual pinned runtime assets before requesting live approval.

## 5. Execution order and isolation

1. Generate the checkpoint using the fixed initial C1 procedure.
2. Persist and hash-verify the checkpoint before assigning condition order.
3. For each task, independently order A, B, C, and D using an execution-order seed distinct from the manifest sampling seed.
4. Candidate deterministic ordering rule: sort the four condition labels by SHA-256 of the UTF-8 string `seed|task_id|condition_label`, using the condition label as a deterministic tie-breaker. Freeze the seed and derivation version in the config before the pilot.
5. Execute each condition as a block. D's three parallel calls and aggregator are a single block and cannot be interleaved with another condition.
6. Record the seed, derivation version, scheduled order, actual order, block start/end times, and any deviation or failure.
7. Keep each executor isolated. Do not allow cross-condition or cross-agent communication; do not expose gold answers, aliases, support labels, or evaluator rationale to agents.

The candidate execution-order seed is `20261231`; it is not frozen or approved until included in the reviewed Protocol 1.4 config.

## 6. Failure policy and authorization

- No retries in the three-task technical-feasibility run.
- A preflight rejection occurs before dispatch, is recorded as a failed attempt, and halts the pilot.
- Any post-dispatch exception with uncertain execution/usage is ambiguous; retain the reservation, record the failure, and halt.
- Malformed structured output, model identity mismatch, missing usage metrics, token-budget overrun, persistence failure, or hash mismatch halts the pilot.
- Preserve the SQLite ledger, request diagnostics, checkpoint, runtime provenance, and failure artifact. Never overwrite or delete previous run directories.
- Do not run the official evaluator until all 33 planned generations and all four conditions for all three tasks have completed and passed run-integrity validation.
- Consume the new one-time authorization before the first model dispatch. A failed or halted attempt consumes it; no retry under the same authorization.
- Any future live pilot requires fresh explicit user approval bound to the exact Protocol 1.4 config digest, model digest, manifest digest, execution-order seed, and resource limits.

## 7. Offline implementation checklist

Protocol 1.4 is not ready for live approval until all items below pass:

- [ ] Version-specific resource limits are used consistently by config validation, Ollama client, runner, request audit, and result validation; remove stale Protocol 1.2 hard-coded defaults from the Protocol 1.4 execution path.
- [ ] Condition A retains its original full message history byte-for-byte; an over-limit request halts without rewriting.
- [ ] C stateless observable-state reconstruction preserves every checkpoint/state field and passes sequential four-call tests.
- [ ] B starts from the original task and empty state.
- [ ] D agents receive byte-identical checkpoint/task payloads and have isolated executors.
- [ ] D aggregator payload is size-tested with all three bounded agent outputs and the full original evidence.
- [ ] All request shapes for all three tasks pass both byte preflight and local tokenizer/template diagnostic checks.
- [ ] C and D condition pools are identical and atomically reserve/reconcile input and output usage.
- [ ] All 24 permutations of A/B/C/D are tested; D remains indivisible and scheduled order is persisted.
- [ ] Attempt records, request metrics, partial outputs, condition budgets, and failure artifacts reconcile exactly.
- [ ] Both launcher and direct runner reject consumed Protocol 1.2 and Protocol 1.3 approvals.
- [ ] A new one-time Protocol 1.4 authorization receipt is consumed before dispatch and cannot be reused.
- [ ] Complete offline regression suite and Python compilation pass on the exact commit intended for review.
- [ ] Local no-generation runtime/model/tokenizer provenance checks pass.
- [ ] Exact diff, configuration digest, manifest digest, prompt hashes, and resource settings are reviewed.

Passing these checks establishes engineering readiness only. It does not authorize inference.

## 8. Subsequent methodological pilot (separate approval)

Only after the three-task technical feasibility attempt completes successfully should a separate methodological pilot be considered.

Candidate calibration design:
- 24 MuSiQue-Ans dev tasks sampled proportionally by hop count: 12 two-hop, 8 three-hop, and 4 four-hop tasks.
- One fixed checkpoint per task.
- One A and one B operational-baseline execution per task.
- Two independent C executions and two independent D executions per task.
- Each C execution receives four sequential calls; each D execution uses three parallel replicas and one aggregator call.
- Maximum planned generation calls: (24 	imes (1 + 1 + 1 + 2(4+4)) = 456), before any explicitly authorized retry policy.
- Pilot outputs are used to estimate feasibility, task heterogeneity, C/D discordance, within-checkpoint execution variability, technical-failure rates, token use, and latency. They are not confirmatory evidence and are not pooled into the confirmatory sample by default.

The 24-task sample size, allocation, seed, replicate count, decoding temperature, and retry policy remain proposals requiring a separate frozen configuration and fresh explicit approval. The temperature-0 technical-feasibility setting may produce low within-task stochastic variability and near-identical replicas; the methodological protocol must explicitly decide whether to retain deterministic decoding or use a fixed nonzero temperature with independent reproducible seeds. Do not change temperature mid-pilot.

## 9. Confirmatory sample size

Do not choose confirmatory N or r yet. After the methodological pilot:
1. Define the minimum effect of interest independently of the observed pilot treatment effect.
2. Estimate task-level variance, C/D discordance, rescue/harm, within-checkpoint repeatability, failure rates, and execution-cost distributions.
3. Simulate the exact task-clustered analysis under the null and the chosen minimum effect.
4. Select N and r for at least 80% power (90% preferred if compute permits) at two-sided alpha 0.05, and report expected confidence-interval width.
5. Freeze the held-out benchmark split, task IDs, randomization seeds, prompts, model settings, resource ceilings, retry/stopping rules, analysis code, and compute ceiling before confirmatory collection.

The confirmatory study requires a new explicit authorization. No results or effect estimates can be claimed before its execution.

## 10. Research-paper progress

Protocol 1.3 provides an engineering failure record, not an efficacy result. Protocol 1.4 proposes a testable repair while preserving the original-executor treatment invariant. The key empirical question remains unanswered until the technical and methodological pilots and the confirmatory experiment are completed.
