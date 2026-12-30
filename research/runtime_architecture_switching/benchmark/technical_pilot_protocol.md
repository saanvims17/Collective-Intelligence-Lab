# Technical Feasibility Pilot Protocol

**Status (2026-12-30):** Explicitly approved for one bounded three-task, 33-generation-call local technical feasibility pilot. The existing sample and its SHA-256 are pinned in the approved configuration. The pilot is an engineering feasibility check, not an efficacy study or confirmatory experiment.
**Version:** 1.2 (failure-usage reconciliation, calibrated request preflight, and execution-history preservation).
**Purpose:** Verify end-to-end technical feasibility and resource accounting before a larger methodological pilot.
**Authorization:** The user explicitly authorized this exact Protocol 1.2 scope on 2026-12-30. No other pilot or confirmatory inference is authorized by this approval.

## 1. Scope

This is a small engineering/feasibility pilot, not an efficacy study and not a powered methodological pilot. It will not estimate the causal effect of D versus C, test a research hypothesis, or support claims that one architecture is more accurate.

The pilot uses MuSiQue-Ans dev only. The official test split remains untouched.

## 2. Task sample

Select exactly one task randomly from each observed decomposition-length stratum:

| Stratum | Dev population | Pilot tasks |
|---|---:|---:|
| 2 hops | 1,252 | 1 |
| 3 hops | 760 | 1 |
| 4 hops | 405 | 1 |
| **Total** | **2,417** | **3** |

Reuse only the existing deterministic ID-only manifest selected with seed **20261223** at `data/manifests/qwen_technical_pilot_seed_20261223.json`. Its dataset SHA-256 and existing manifest SHA-256 are pinned in the approved tracked configuration. The manifest remains local-only and is not committed to Git. Protocol 1.2 does not change the sample, seed, or manifest; do not regenerate, replace, or substitute any task. Revalidate the existing file, checksum, and all three record mappings before execution.

Hop count is used only for outcome-independent sampling. The question decomposition, gold answer, aliases, support labels, and any gold rationale must never be passed to agents or included in checkpoints.

The existing manifest predates this approval and is accepted for reuse only. The user has approved its sampling seed, destination, contents, runtime/model identity, resource limits, and cost treatment as part of this exact three-task pilot. No new manifest creation or task substitution is authorized.

## 3. Checkpoint and execution design

For each of the three tasks:

1. Run the fixed initial C1 procedure for exactly one step and capture one immutable checkpoint. Checkpoint timing is independent of the model's answer, confidence, or self-reported completion.
2. Verify checkpoint schema and hash before running any branch.
3. Run A, B, C, and D once from the same task/checkpoint under the current four-condition runner.
4. Preserve all branch isolation and evidence restrictions.

For this pilot, the configured post-checkpoint step count is s = 1:

- A: one continuation call using the original C1 response chain.
- B: one fresh restart call from the original task and evidence.
- C: four sequential calls from the checkpoint in one fresh executor.
- D: three isolated agents, one call each from identical checkpoint copies, followed by one centralized aggregation call.

Thus C and D each receive four post-checkpoint generation-call opportunities and the same aggregate input/output token ceilings. D's agents do not communicate before aggregation. A and B are diagnostic baselines, not part of the primary matched C/D comparison.

The pilot has one checkpoint per task and one execution per architecture. There are no repeated stochastic replicates in this technical feasibility phase.

**Condition A history invariant:** A must continue on the exact original `OllamaC1StepExecutor` instance that created the checkpoint. Its continuation request must retain the complete prior conversation message sequence (system instruction, original task/evidence request, and checkpointing assistant response), followed by the next continuation user message. Do not reset, truncate, compact, reconstruct, or otherwise rewrite this history in order to fit a request ceiling. A request that does not pass the amended preflight stops before dispatch; that is a recorded protocol stop, not permission to change A semantics.

## 4. Local Qwen call and resource accounting

The pilot uses the local Ollama runtime, not the OpenAI API. The approved configuration is stored separately in `configs/qwen_technical_pilot.json`; it does not replace or modify the existing OpenAI budget configuration. The Ollama CLI at `/usr/local/bin/ollama`, its Desktop-bundled target, and the loopback server were verified at version `0.40.26` on 2026-12-30. The full model digest remains pinned; no model substitution or pull is permitted.

Pinned application settings:

| Setting | Proposed value |
|---|---:|
| Model tag | `qwen3.5:9b` |
| Ollama CLI/server version | `0.40.26` |
| Context window | 4,096 tokens |
| Maximum input tokens per call | 3,072 |
| Calibrated preflight request threshold | 15,000 serialized UTF-8 bytes (early-rejection guard; not tokens) |
| Hard serialized request ceiling | 16,384 bytes |
| Maximum output tokens per call | 512 |
| Temperature | 0.0 |
| Thinking | disabled (`think=false`) |
| Request timeout | 120 seconds |
| Keep-alive | 5 minutes |

The model tag is not sufficient immutable provenance. Before execution, record and verify the full Ollama model digest, Ollama server version, client version, hardware/runtime details, and the exact configuration. Verify the digest again after the pilot. Stop if the served model cannot be matched to the recorded model identity. Do not silently pull or substitute another model.

### Planned call and token ceilings

The base design is 11 generation calls per task and 33 across three tasks. **This technical pilot has no retry allowance:** any post-dispatch exception is treated as an ambiguous outcome, its reservation is retained, and the affected condition halts. This is intentionally stricter than the general SAP transient-error allowance. A retry would require a protocol amendment and explicit approval before execution:

- Initial C1 checkpoint: 1 call per task.
- A continuation: 1 call per task.
- B restart: 1 call per task.
- C resume: 4 sequential calls per task.
- D: 3 independent agent calls plus 1 aggregator call per task.

For each task, C and D each have a four-call opportunity and a shared condition pool of 12,288 input tokens and 2,048 output tokens. Each individual request remains subject to the 3,072 input-token, 512 output-token, and 16,384 serialized-byte ceilings. The D pool is shared by its three agents and aggregator; all actual prompt and output token counts must be reconciled from Ollama response usage fields. A and B are diagnostic arms and are not part of the matched C/D resource comparison.

The technical-pilot request path does not call an external token-count endpoint and does not use the exploratory tokenizer estimator. It serializes messages and the structured-output schema as UTF-8 JSON and includes a fixed 512-byte envelope allowance. Before every generation it rejects requests above the calibrated 15,000-byte early-rejection threshold and also retains the independent 16,384-byte hard ceiling. The 15,000-byte threshold is an empirical guard calibrated only against the observed v1.1 requests: the checkpoint request measured 14,581 bytes and returned 2,935 input tokens; Condition A measured 15,852 bytes and returned 3,229 input tokens, exceeding the 3,072-token cap. This does not establish a byte-to-token conversion, a tokenizer estimate, or a guarantee for unseen requests. It is a conservative admission rule; Ollama's `prompt_eval_count` and `eval_count` remain authoritative after generation. The full 3,072-input/512-output per-call allowance is still reserved from each matched C or D pool. Actual post-generation overruns are recorded as incurred usage and halt execution. The exploratory one-request smoke path has a separate policy (3,072 warning, 3,328 hard input, 512 output, 256 headroom) and its limits must not be substituted into this pilot.

Record actual prompt/evaluation token counts, accounted request bytes (UTF-8 messages + structured-output schema + fixed 512-byte envelope allowance), preflight latency, generation HTTP wall-clock latency, Ollama model-evaluation duration, call count, budget reservations, reconciliation, and every halted/failed request for each condition. Persist accounted request bytes on each preflight attempt and actual input/output token counts on each generation attempt. Persisted request metrics must cross-match those attempt records. Apply the 15,000-byte preflight threshold, 16,384-byte hard ceiling, and actual 3,072-input/512-output token caps to checkpoint, A, B, C, D-agent, and D-aggregator calls; the matched C/D pools additionally enforce the 12,288-input/2,048-output aggregate condition ceilings. Preserve complete budget snapshots, including context size and reserved headroom.

**Failure usage reconciliation:** Every generation-phase attempt record counts as a dispatched generation attempt, whether its generation status is succeeded or failed. When Ollama returns valid `prompt_eval_count`/`eval_count`, those actual counts must be included in observed usage even when the response violates a per-call ceiling or later output validation fails. Report observed input/output usage and number of attempts separately from per-call-compliant attempts and from experiment completion. Requests without valid response counts remain explicitly unaccounted and must not be guessed from byte size or reservations. A failed/incomplete experiment remains `usage_complete=false`; reconciling its observed usage does not turn it into a completed result. Ambiguous requests retain reservations and halt; this amendment does not add retries.

### Cost treatment

Local Ollama inference has no OpenAI API token charge. Therefore the previous OpenAI token-price calculation, USD conversion, ₹8.83 estimate, Responses API preflight description, and provider-side spend-control requirement do not apply to this pilot. Do not report local inference as literally cost-free: electricity, hardware depreciation, and operational costs are outside the provider-token-charge figure and are not currently monetized in this protocol.

The existing `configs/budget.json` is retained unchanged as a separate OpenAI-specific configuration. Do not load it for this local pilot or use its ₹1,200 experiment-spend ceiling as though it were an Ollama provider bill. If an operational rupee-cost estimate is required, define and approve a separate local-compute accounting method before execution.

The planned workload is exactly 33 generation calls with no retries. Any approved future amendment that adds retries must update the call ceiling, budget accounting, and protocol before execution. The pilot must stop on an unexpected model identity, token-budget mismatch, accounting inconsistency, or ambiguous request outcome as specified below.

## 5. Technical success criteria

The pilot is technically successful only if all are satisfied or explicitly documented as blockers:

- All three tasks are sampled reproducibly from the three hop strata.
- Checkpoint creation is independent of intermediate correctness and produces a valid, hash-verifiable checkpoint.
- No gold-side field or decomposition content leaks into task prompts, checkpoints, or agent-visible logs.
- A, B, C, and D complete or fail under the frozen retry/failure policy, with every attempt recorded.
- C and D each receive four post-checkpoint generation calls, with equal aggregate input and output token ceilings.
- D agents receive identical checkpoint/task content and remain isolated until aggregation.
- Structured outputs parse and validate; evidence IDs are valid.
- Official MuSiQue prediction writing and evaluation work on the resulting predictions.
- Ollama model digest and server/client versions are recorded; response token usage, request bytes, reservations, token-pool snapshots, latency, failures, and local-runtime metadata are recorded and reconcile without unexplained discrepancies.
- Any truncation, incomplete response, refusal, timeout, budget halt, or technical failure is retained and reported.
- Failed-run observed usage reconciles to the union of checkpoint and branch generation attempt records; every attempt with available Ollama counts is included, and attempts without valid counts are marked unaccounted.
- Per-call protocol compliance is reported separately from actual usage and from whether the whole task/experiment completed.

A technical failure is useful pilot evidence; do not silently replace a task or discard a failed execution.

## 6. Stop conditions

Stop the pilot without further calls if any of the following occurs:

- Model identity/digest or the Ollama runtime version cannot be verified.
- The shared C/D token guard, token-pool accounting, or Ollama usage reconciliation fails.
- Any gold-side leakage is detected.
- C/D resource ceilings differ or call counts do not match the protocol.
- Checkpoint integrity fails.
- An Ollama response cannot be reconciled with the configured token accounting.
- A serialized request exceeds the calibrated 15,000-byte preflight threshold or hard 16,384-byte ceiling.
- The configured call/token ceilings are reached or an ambiguous request outcome causes a safety halt.

Do not retry any failed post-dispatch request in this technical pilot. The current local Ollama request path conservatively treats post-dispatch exceptions as ambiguous, retains the reservation, and halts the condition. Any future transient-error retry must be added, tested, and approved as a protocol amendment before it is used.

## 7. Outputs

For each task, retain:
- ID-only sampling manifest entry and dataset checksum;
- checkpoint hash and observable checkpoint metadata;
- final predictions and official evaluator output;
- per-condition generation call counts, actual input/output tokens, request bytes, latency, failures, and local-runtime metadata;
- C/D condition-token-budget snapshots;
- protocol deviations and stop decisions.

Do not put raw gold answers, aliases, support labels, or decomposition contents into agent-facing artifacts.

## 8. Interpretation and next stage

Report this phase as a technical feasibility pilot only. Three tasks and one execution per arm cannot estimate task-level heterogeneity, rescue/harm rates, or the D-versus-C treatment effect with useful precision.

After technical validation, design a separate methodological pilot with repeated independent C and D executions over a larger task sample. Use that pilot to estimate nuisance quantities and plan confirmatory N and r under the Statistical Analysis Plan. Do not pool this technical pilot into a later confirmatory analysis after protocol tuning.


## 8A. Frozen prompt and output-schema definitions

**Prompt/schema freeze status:** The prompt/schema definitions were separately approved on 2026-12-24 and remain frozen. The complete Protocol 1.2 technical-pilot scope, including live inference, was explicitly approved on 2026-12-30 as recorded in the authorization section below.

The exact UTF-8 prompt strings and static schema objects in the implementation are frozen as follows:

| Definition | SHA-256 | Hashing representation |
|---|---|---|
| C1 / D-agent instruction prompt (`OLLAMA_C1_INSTRUCTIONS`) | `30afa97e062176db3a62cacaaa42594f8869624c0e9ce6d969582873bdb156a1` | Exact decoded Python string, UTF-8 encoded |
| C1 / D-agent base JSON schema (`OLLAMA_C1_JSON_SCHEMA`) | `b25ff0682eae9175bf0eb19a807a1211a0f8428d25bf83cd9135068f840ba797` | Canonical JSON: sorted keys, compact separators, UTF-8, non-ASCII preserved |
| D aggregator instruction prompt (`OLLAMA_AGGREGATOR_INSTRUCTIONS`) | `86ec929763607747ac5a015645cd1965a77b82798eca506db0879d96399942bf` | Exact decoded Python string, UTF-8 encoded |
| D aggregator base JSON schema (`OLLAMA_AGGREGATION_SCHEMA`) | `b25ff0682eae9175bf0eb19a807a1211a0f8428d25bf83cd9135068f840ba797` | Canonical JSON: sorted keys, compact separators, UTF-8, non-ASCII preserved |

The matching schema hashes mean the two static base schema objects are identical under the stated canonicalization. At runtime, the aggregator schema is specialized with the exact permitted evidence IDs for the current task. That task-specific effective schema is not represented by the static base-schema hash; it must be reproducibly derived from the task evidence-ID set and retained with the run artifacts. The C1 prompt is used for the sequential C1 executor and each of the three isolated D agents. The D aggregator uses its separately frozen instruction prompt.

No prompt or schema wording was changed as part of this freeze. Any subsequent change requires a new hash and explicit protocol amendment before execution.

## 9. Approval and execution gate

**Explicit authorization recorded (2026-12-30):** The user approved exactly this Protocol 1.2 technical feasibility pilot: the three tasks in the existing seed-20261223 manifest, exactly 33 local generation calls, the pinned Qwen model digest, Ollama CLI/server 0.40.26, all frozen request/token/call limits, matched C/D pools, no retries, and local provider-token-charge accounting. The existing manifest is approved for reuse only; no regeneration or task substitution is allowed. This approval does not extend to the separate 24-task methodological pilot or any confirmatory experiment.

The colocated `configs/qwen_technical_pilot.json` records `status: "approved"`, `approval_protocol_version: "1.2"`, the exact existing manifest SHA-256, and all seven approval flags as literal `true`. The runner rejects an unpinned manifest hash or a runtime version other than the explicitly frozen Ollama 0.40.26. Historical v1.1 and 2026-12-24 Stage 1 approvals are retained as history; the 2026-12-30 authorization is the current approval for this bounded pilot.

### Implementation-level execution gates

The reconciliation-branch launcher reads only its colocated configuration; it does not accept an alternate config path. The local manifest and raw benchmark dataset remain outside Git. The launcher never creates or modifies a sampling manifest.

Before any generation, the launcher validates the protocol/configuration, explicit authorization, local-only provider and model digest, three-task/33-call design, no-retry policy, resource limits, dataset checksum, manifest checksum and ID-only schema, official evaluator availability, and local Ollama CLI/server/model identity. When `--validate-only` is given the official dataset repository, it also resolves all three manifest source lines and verifies task IDs, hop counts, answerability, and canonical adapter parsing before execution is permitted. The Ollama endpoint must be loopback-only. The installed model digest and server/client versions are checked again after the run.

Every completed task must persist exactly one checkpoint call, one A call, one B call, four C calls, three isolated D-agent calls, and one D-aggregator call. The launcher audits request-attempt pairs, rejects failed or extra/retry attempts, checks calibrated and hard request-byte ceilings plus actual token caps, cross-checks request metrics against attempt records, and reconciles C/D pool totals to summed per-call usage. Failed-run ledger summaries reconcile actual usage from the attempt log, including over-limit returned responses, without marking those calls compliant. Each checkpoint is reloaded and hash-verified before branching. Every run receives a new unique output directory; previous failure directories and SQLite evidence are immutable and must not be overwritten. Any post-dispatch exception is ambiguous: no retry, no task substitution, retain unresolved reservation, and halt the affected condition.

Run the local no-generation preflight first:

```bash
python scripts/run_technical_pilot.py --validate-only --check-runtime --official-repo /path/to/musique-official
```

**Historical execution instruction — superseded by the 2026-12-30 halt:** The following command documents the Protocol 1.2 launch procedure that was authorized and attempted. The authorization has been consumed by the halted attempt. Do not execute this command again under the original approval. Any further inference requires a documented protocol amendment and fresh explicit authorization.

**Do not execute the command below under the consumed 2026-12-30 authorization.** It is retained only as a historical record of the attempted launch procedure. Any further inference requires a documented protocol amendment and fresh explicit authorization:

```bash
python scripts/run_technical_pilot.py --confirm-live-run --official-repo /path/to/musique-official
```

**Historical v1.1 execution record:** The three-task ID-only manifest was generated after the v1.1 Stage 1 approval and its SHA-256 was pinned in the local working configuration. The user then explicitly approved v1.1 Stage 2 live local inference. The first task stopped after two generation requests: the checkpoint returned 2,935 input / 135 output tokens; Condition A returned 3,229 input / 190 output tokens and exceeded the 3,072 input-token per-call ceiling. No B, C, or D calls were dispatched; no retry occurred. This was a failed technical execution, not a benchmark result. Its failure JSON, SQLite ledger, checkpoint, and raw attempt evidence must remain unchanged. Protocol 1.2 changes the admission and accounting behavior only; the v1.1 approvals do not extend to it.

**Authorization boundary:** The 2026-12-30 approval covers only the three-task/33-call technical pilot described here. A separate approval is required for any additional methodological or confirmatory inference.
