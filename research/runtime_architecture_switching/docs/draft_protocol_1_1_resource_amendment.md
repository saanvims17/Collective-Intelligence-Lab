# Draft Protocol 1.1 Amendment — Resource Envelope

**Status:** DRAFT FOR REVIEW — NOT APPROVED — NOT EXECUTABLE  
**Branch:** `research/race-self-recovery`  
**Parent protocol:** Methodological Pilot Protocol 1.0  
**Model constraint:** local `qwen3.5:9b`, pinned digest unchanged  
**Purpose:** evaluate a resource-envelope amendment that retains the frozen 24-task sample and complete evidence payload.

> This document is a proposal only. It does not modify the Protocol 1.0 manifest,
> schedule, dataset, prompt templates, authorization artifacts, runtime config,
> or execution launcher. It does not authorize model generation.

## 1. Basis and observed constraints

The exact initial C1 tokenizer audit measured all 24 frozen task prompts using
Ollama 0.40.25's Qwen35Renderer, `think=false`, and BOS-inclusive
`/v1/tokenize` counts.

| Measure | Observed |
|---|---:|
| Initial C1 prompts audited | 24 |
| Minimum input tokens | 1,558 |
| Maximum input tokens | 4,514 |
| Prompts above 3,072 input tokens | 12 |
| Maximum serialized request size | 19,336 bytes |
| Prompts above 16,384 bytes | 5 |
| Generation calls made by audit | 0 |

The largest measured prompt is 4,514 tokens. With the existing 512-token
output allowance, this exceeds the configured 4,096-token context. The five
byte-over-limit prompts also cannot pass the current 16,384-byte hard ceiling.

The current runtime validates the relationship
`max_input_tokens_per_call + max_output_tokens <= num_ctx`. It reserves the
full per-call input and output allowances before dispatch and reconciles them
against Ollama's reported usage. D runs three agent requests concurrently,
then makes one aggregator request. The three agent reservations therefore
exist simultaneously.

## 2. Candidate resource envelope for evaluation

The following values are a conservative *candidate envelope*, not approved
settings and not a claim of hardware feasibility.

| Parameter | Protocol 1.0 | Draft 1.1 candidate | Rationale |
|---|---:|---:|---|
| Per-call input ceiling | 3,072 | 6,144 tokens | Above the observed 4,514-token maximum with margin |
| Per-call output ceiling | 512 | 512 tokens | Preserve existing output cap |
| Ollama context | 4,096 | 8,192 tokens | Fits 6,144 input + 512 output with 1,536 tokens of remaining context |
| Preflight request bytes | 16,384 | 24,576 bytes | Above observed 19,336-byte maximum with margin |
| Hard request bytes | 16,384 | 24,576 bytes | Must match the amended preflight threshold |
| C input pool per task | 12,288 | 73,728 tokens | 12 post-checkpoint C calls × 6,144 |
| C output pool per task | 2,048 | 6,144 tokens | 12 post-checkpoint C calls × 512 |
| D input pool per task | 12,288 | 73,728 tokens | 12 post-checkpoint D calls × 6,144 |
| D output pool per task | 2,048 | 6,144 tokens | 12 post-checkpoint D calls × 512 |

### Budget arithmetic

Each task has three C repetitions and three D repetitions. Each repetition
uses four model calls:

- C: four sequential calls per repetition.
- D: three concurrent agent calls followed by one aggregator call.

Therefore each condition has 3 × 4 = 12 post-checkpoint calls per task.
At the proposed per-call reservation ceilings:

- Input: 12 × 6,144 = 73,728 tokens per task-condition.
- Output: 12 × 512 = 6,144 tokens per task-condition.
- D's three concurrent agent reservations: 3 × 6,144 = 18,432 input tokens
  and 3 × 512 = 1,536 output tokens at peak, before aggregation.

The pools are worst-case reservation ceilings, not predicted consumption.
They are deliberately sized to permit all 12 calls at their per-call maximum;
actual usage is reconciled and recorded. If this envelope is too costly in
runtime or memory, the protocol must be redesigned rather than silently
under-reserving.

Initial C1 checkpoint generation is separate from the C/D condition pools:
there are 24 checkpoint calls, each subject to the same amended per-call
input/output and request-byte ceilings.

## 3. What remains invariant in this candidate

If this amendment is eventually approved, it is intended to retain:

- The same 24 task IDs and hop-stratum allocation.
- The exact source dataset and evidence passages for every task.
- The existing question and success criteria.
- The existing C1 and aggregator system prompts and output schemas.
- The one-initial-C1-step checkpoint rule.
- One immutable persisted checkpoint shared by all six scheduled C/D
  repetitions for each task.
- The existing randomized execution schedule and order.
- Three C repetitions and three D repetitions per task.
- Three D agents in parallel followed by the aggregator.
- Local Ollama only, the same Qwen model tag and pinned digest.
- Temperature 0, `think=false`, no retries, and fail-closed budget accounting.
- No LangGraph; retain the custom Python orchestrator.

The candidate amendment changes resource limits and reservation pools only.
Any change to prompts, evidence, task sample, model, renderer, call topology,
or checkpoint semantics is outside this proposal and requires a separate
protocol decision.

## 4. Required feasibility gates before approval

The proposed values must not be written into the active runtime config or
launcher until all gates below have passed.

### Gate A — Exact request audit and pre-dispatch token guard

**Implementation note:** The opt-in pre-dispatch guard uses Ollama v0.40.25
`/api/chat` with `_debug_render_only: true`, then tokenizes the returned
rendered prompt through the active runner. The upstream chat handler returns
before generation. Source inspection also establishes that the pinned
`qwen3.5` model renderer is `Qwen35Renderer`, which does not implement
`SegmentRenderer`; therefore the chat prompt has no segments and Ollama's
`promptTokenizer` uses the flat `r.Tokenize` path. The current plain-text
`/v1/tokenize` request matches that path for this pinned renderer. This
conclusion is specific to the pinned Qwen 3.5 renderer and Ollama 0.40.25; it
must be re-audited if either changes. See
`docs/tokenizer_preflight_implementation_note.md`.

1. Re-run the 24 initial C1 tokenizer audit against the candidate 6,144-token
   and 24,576-byte limits.
2. Confirm every initial C1 request fits both limits and preserve task-level
   results and audit provenance.
3. Add deterministic tokenization and byte audits for every statically
   constructible request type, including C1 continuation and D aggregation.
4. Keep the debug-render request on `/api/chat`; verify that
   `_debug_render_only` is true and that the pinned Ollama handler returns
   before the runner's generation method.
5. Verify the pre-dispatch token count uses the same model, messages, think
   setting, structured-output schema, BOS behavior, and options as the
   generation path. The schema remains a generation constraint; do not
   incorrectly append it to the rendered prompt.
6. Record tokenizer endpoint, runner PID/port identity, model digest, rendered
   prompt fingerprint, token count, and request configuration fingerprint
   with each preflight attempt. Demonstrate that runner identity does not
   change between tokenization and the immediately following generation call;
   otherwise fail closed.
7. For later generated-state prompts, tokenize each exact request immediately
   before dispatch. The initial 24-task audit is not a bound on later prompts.
8. If rendering, tokenization, runner identity, or count reconciliation is
   unavailable or mismatched, fail closed and do not treat the request as a
   successful execution. Keep the opt-in flag disabled until focused and full
   test suites, pinned-runtime diagnostics, and the remaining gates pass.

### Gate B — Context and model-runtime verification

1. Verify that the exact pinned model and Ollama runner accept the candidate
   8,192 context configuration.
2. Verify that input, output, and renderer overhead are handled as expected;
   do not infer feasibility solely from the runner's advertised context.
3. Measure peak unified-memory pressure, model load behavior, latency, and
   stability on the actual Apple M3 / 16 GiB machine.
4. Check for swapping, out-of-memory termination, runner restarts, and
   context truncation.
5. Use synthetic/non-benchmark inputs for any live runtime smoke test. Such
   tests require their own explicit authorization and must not be represented
   as pilot observations.

### Gate C — Budget and concurrency tests

1. Parameterize tests for 6,144 input / 512 output per-call reservations.
2. Prove three simultaneous D-agent reservations fit the task-level pool.
3. Prove the fourth aggregator reservation is made only after agent calls
   have reconciled.
4. Prove the 12-call worst-case reservation fits exactly within each
   73,728 / 6,144 condition pool.
5. Prove one additional reservation is blocked.
6. Prove actual usage over a per-call or aggregate cap halts the affected arm.
7. Prove ambiguous post-dispatch failures retain reservations and halt the
   affected arm without retry.
8. Prove the independent condition arm remains isolated.

### Gate D — Offline rehearsal and provenance

1. Update the offline rehearsal to exercise the amended reservation envelope.
2. Keep all 24 frozen task IDs and all six execution labels per task.
3. Verify 24 checkpoints, 144 post-checkpoint execution records, and the
   expected 600-call live plan (24 checkpoint + 576 post-checkpoint calls).
4. Confirm the rehearsal makes zero provider calls.
5. Verify no overwrite/reuse of prior run directories.
6. Record the amended protocol version, config hash, prompt/schema fingerprint,
   model digest, dataset/manifest/schedule hashes, and runtime observations.

### Gate E — Approval and preflight

1. Prepare a versioned Protocol 1.1 manifest/config only after the prior gates
   are complete.
2. Preserve Protocol 1.0 artifacts and failed-run evidence unchanged.
3. Obtain explicit approval for the protocol, resource limits, budget pools,
   runtime model configuration, and live inference as separate approval items.
4. Ensure the launcher rejects Protocol 1.0 authorization for Protocol 1.1.
5. Run amended preflight-only mode and independently review its output.
6. Do not execute the pilot until fresh explicit approval of the exact
   Protocol 1.1 hashes and resource envelope has been recorded.

## 5. Risks and unresolved decisions

- **Hardware feasibility is unknown.** The 16 GiB Apple M3 system must be
  measured at 8,192 context under the actual MLX runner. The candidate numbers
  are not a guarantee of successful or stable inference.
- **Later prompt growth is unknown.** Initial C1 counts do not bound later
  prompts containing generated state and conversation history.
- **The 24,576-byte ceiling is provisional.** It provides margin over the
  observed 19,336-byte maximum but must be justified against all known static
  request types and enforced at runtime.
- **Worst-case pool reservations are materially larger.** This is intentional
  to avoid false budget capacity. The user must accept the resulting upper
  bound before the amendment is approved.
- **Output cap remains 512.** If output truncation or schema completion becomes
  a problem, do not raise it implicitly; submit a separate amendment.
- **Local inference is not cost-free.** Provider API token charges may be zero,
  but compute time, power, memory pressure, and operational costs remain.

## 6. Decision record

No decision has been made to adopt these candidate values.

Required user decisions after technical feasibility evidence is available:

1. Whether the 24-task sample, full evidence, and current prompt/checkpoint
   semantics remain the primary invariants.
2. Whether the proposed resource envelope is acceptable.
3. Whether any further amendment is needed for later-prompt growth or output
   behavior.
4. Whether to approve Protocol 1.1 and its exact hashes for live inference.

Until those decisions and approvals are recorded, the current methodological
pilot remains blocked. No active configuration, manifest, schedule, or
authorization artifact is changed by this draft.
