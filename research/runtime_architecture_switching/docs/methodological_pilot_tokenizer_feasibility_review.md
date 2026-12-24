# Methodological Pilot: Tokenizer Feasibility Review

**Status:** analysis only; no protocol amendment proposed or applied  
**Branch:** `research/race-self-recovery`  
**Audit date:** 2026-12-24 UTC  
**Scope:** exact initial C1 prompts for the frozen 24-task MuSiQue sample

## 1. Evidence from the tokenizer audit

The no-generation audit used the pinned `qwen3.5:9b` model digest
`d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911`,
Ollama server `0.40.25`, the Qwen35Renderer with `think=false`, and the
runner's `/v1/tokenize` endpoint with BOS included.

| Measure | Observed |
|---|---:|
| Frozen tasks audited | 24 |
| Tokenizer calls | 24 |
| Generation calls | 0 |
| Frozen per-call input limit | 3,072 tokens |
| Smallest initial C1 prompt | 1,558 tokens |
| Largest initial C1 prompt | 4,514 tokens |
| Prompts over token limit | 12 |
| Frozen serialized-request byte ceiling | 16,384 bytes |
| Prompts over byte ceiling | 5 |
| Prompts within both limits | 12 |

The 5 byte-ceiling failures are a subset of the 12 token-ceiling failures.
Seven prompts fit the byte ceiling but exceed the token ceiling. Therefore,
byte-size compliance cannot be used as a proxy for token compliance.

The audit covers only the exact initial C1 prompt pair. It does not predict
later prompts, which include generated state and conversation history. Those
requests must continue to be checked by the runtime guards.

## 2. Frozen constraints implicated

The current methodological runner enforces:

- 3,072 input tokens per call and 512 output tokens per call.
- 4,096 configured context tokens.
- 16,384 serialized-request bytes per call.
- Independent per-task C and D pools of 12,288 input tokens and 2,048 output
  tokens, shared across the three repetitions in each condition.
- Three D agents execute in parallel before their aggregator.
- One immutable checkpoint is produced from one initial C1 step and shared
  across the six scheduled C/D repetitions.

The largest measured initial prompt (4,514 tokens) exceeds both the 3,072
per-call input ceiling and the configured 4,096 context length. Merely raising
the context length would not satisfy the separate 3,072 per-call guard.
Merely raising the per-call guard would not make the prompt fit in the current
4,096 context. The request-byte ceiling is a separate constraint and must not
be silently raised.

## 3. Feasibility options

### Option A — Preserve all 24 tasks and all supplied evidence; amend resource limits

This is the only candidate that can preserve the frozen task sample and the
full task/evidence payload while making larger initial prompts eligible.

It would require a formally reviewed amendment covering, at minimum:

1. A per-call input ceiling above the observed 4,514-token maximum, with a
   justified margin and explicit treatment of later generated-state prompts.
2. A context length large enough for the amended input ceiling plus the
   512-token output allowance and any implementation headroom. The current
   4,096 context is insufficient for the observed maximum plus output.
3. Re-evaluation of the 12,288-input condition pool and parallel D reservations.
   At a 4,514-token per-call reservation, three parallel D-agent reservations
   would total 13,542 input tokens, exceeding the current 12,288 pool before
   dispatch. The pool/concurrency reservation policy therefore needs explicit
   treatment; do not assume the old pool remains operationally equivalent.
4. Revalidation of hardware/runtime behavior, request guards, budget accounting,
   tests, offline rehearsal, preflight, and all approval artifacts.

This option changes resource limits and possibly the total token budget. The
audit alone does not establish that the chosen hardware can execute the amended
configuration reliably, nor that later prompts will fit.

### Option B — Truncate, summarize, compress, or retrieve only part of the evidence

This may reduce prompt size, but changes the information presented to the
agents. It can remove evidence, alter evidence ordering or visibility, or
introduce a summarization/retrieval stage. It therefore changes the task input
and potentially the treatment being measured. It is not a neutral
implementation fix for the frozen experiment.

If pursued, it requires a new protocol definition, deterministic transformation
specification, validation of evidence preservation, and explicit approval.

### Option C — Exclude oversized tasks or draw a replacement sample

This would create a different 24-task sample or a smaller sample. It changes
sample composition and may alter hop-stratum balance and reproducibility.
It requires a new manifest/schedule, sampling rationale and seed handling,
hashes, and explicit approval. The existing frozen sample must remain intact.

### Option D — Split evidence across multiple model calls or staged retrieval

This changes the initial one-step checkpoint procedure, the number and order of
calls, what each agent sees at each step, and potentially the shared-checkpoint
semantics. It is an architecture/protocol change, not a transparent workaround.

### Option E — Change model, tokenizer, or rendering

This changes model identity or prompt tokenization and invalidates the current
model-pinned protocol. It requires a new model/runtime approval and a fresh
full audit. It is not recommended if local Qwen 3.5 is a fixed study constraint.

## 4. Recommendation

Do not execute the current frozen pilot.

If preserving the 24 selected tasks, full evidence, prompt structure, and
checkpoint semantics is the primary scientific requirement, evaluate Option A
as a formal resource-limit amendment. It is not yet approved or proven feasible.
The amendment must account for the 4,514-token observed initial maximum,
context plus output, parallel D reservations, aggregate condition budgets, and
the possibility that later generated-state prompts are larger.

If the original resource limits are themselves essential to the research
question, do not relax them. Instead, design a new sample/protocol explicitly
around those limits and report it as a new experiment—not as completion of the
current frozen pilot.

## 5. Guardrails and current status

- No dataset, manifest, schedule, prompt, model, or budget was changed by this
  review.
- No generation endpoint was called by the tokenizer audit.
- No pilot generation or experimental result exists from this audit.
- Keep the current launcher fail-closed.
- Preserve the failed preflight/execute run directory and all audit outputs.
- Any amendment requires a versioned protocol, updated tests and hashes where
  applicable, and fresh explicit approval before live inference.

**Decision required:** whether to commission a formal Option A amendment
analysis, or preserve the original limits and redesign the study as a new
protocol. This document does not make that decision on the user's behalf.
