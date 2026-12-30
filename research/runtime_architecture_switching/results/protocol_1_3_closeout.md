# Protocol 1.3 Technical Feasibility Attempt — Closeout

**Status:** Halted incomplete; one-time authorization consumed.  
**Execution date:** 2026-12-30 (UTC).  
**This is an engineering closeout, not a benchmark-results report.**

## Authorized scope

Approval covered exactly one three-task local technical feasibility attempt using the existing SHA-256-pinned MuSiQue-Ans dev manifest unchanged, local Ollama 0.40.26, the pinned qwen3.5:9b model digest, Protocol 1.3 resource limits, and no retries or task substitutions. It did not cover the 24-task methodological pilot or confirmatory inference.

The one-time authorization was consumed. Its consumption is recorded in configs/authorization_receipts/protocol_1_3_consumed.json. The approved configuration and run artifacts remain historical records; approval fields must not be rewritten to imply approval was never granted.

## Outcome

The run halted during the first selected task, 3hop1__358853_339990_15538. Four successful generation calls were recorded out of 33 planned calls:

| Stage | Input tokens | Output tokens | Outcome |
|---|---:|---:|---|
| Initial checkpoint generation | 2,935 | 135 | Completed |
| Condition A | 3,229 | 190 | One call completed; branch remained incomplete |
| Condition B | 2,935 | 135 | One call completed |
| Condition C | 3,018 | 101 | One call completed; four-call C execution remained incomplete |
| Condition C next request | — | — | Blocked during preflight; not dispatched |

The four successful calls used 12,117 input tokens and 561 output tokens in total. These are usage measurements, not benchmark performance scores.

The next Condition C request serialized to **16,241 UTF-8 bytes**. The calibrated preflight threshold was **16,000 bytes** and the hard serialized-request ceiling was **16,384 bytes**. It exceeded the calibrated threshold by 241 bytes and remained 143 bytes below the hard ceiling. The preflight guard rejected it before the Ollama chat call. No generation was dispatched for this rejected request and no retry occurred.

Only one of the three manifest tasks was attempted. Condition D's agents and aggregator did not run. No complete task-level A/B/C/D output set was produced. The run did not produce a complete pilot summary, official evaluator results, a C-versus-D comparison, rescue/harm estimates, or an accuracy estimate.

## Preserved evidence

The original run directory is:

data/technical_pilot_qwen_1_3_20261230T174717_118385Z_b7572d56/

It contains the SQLite experiment ledger, runtime provenance, and pilot_failure.json. The initial checkpoint and partial execution records remain part of the evidence.

The partial outputs included an uncertain A state and the text answer 1976 from B and C. These outputs were not scored by the official evaluator during a completed run. They must not be described as correct, incorrect, or as evidence of an architecture effect.

## Diagnosis: verified facts versus hypotheses

**Verified facts**
- The request that halted the run was rejected in the local preflight guard.
- Its measured serialized size was 16,241 bytes against a 16,000-byte threshold.
- The executor implementation retained prior message history within a stateful executor instance.
- C had not completed its four-call allowance.
- The attempt stopped without retries or later conditions.

**Supported engineering hypothesis**
- Accumulation of prior chat messages contributed to the size of the C continuation request. This is consistent with the stateful executor implementation and request diagnostics, but the byte threshold alone does not prove transcript accumulation was the only cause.

**Offline prototype observation, not live validation**
- A stateless request reconstructed from the same saved checkpoint and complete observable task/state payload measured 14,999 serialized bytes under the same request-size accounting function.
- This was 1,242 bytes (7.65%) smaller than the rejected request and below the 16,000-byte threshold.
- No Ollama request was made for this comparison. It is one request reconstruction, not proof that all later requests, tasks, or aggregator prompts will fit.

## Research implications

The attempt establishes a concrete feasibility limitation in the tested stateful continuation path. It does **not** establish whether parallel replicas improve or reduce correctness.

A new protocol may evaluate stateless observable-state restoration for C and D, while preserving A's original executor history. That is a protocol change: continuity for C and D is defined through the validated observable ExecutionState, not a retained raw conversation transcript. It cannot be back-applied to Protocol 1.3.

The 16,000-byte preflight guard is a byte-count safeguard, not a tokenizer. The 3,456-token input allowance is reserved before dispatch and reconciled against Ollama's reported prompt token count after a successful response; it is not an exact pre-dispatch token count. The 128-token context headroom is arithmetic only and was not validated by this run.

## Research-paper statement

> The Protocol 1.3 technical feasibility attempt was halted during the first task after four successful generation calls. A subsequent Condition C request was rejected before model dispatch because its serialized request exceeded the calibrated 16,000-byte preflight threshold. The run produced no complete condition comparison or benchmark evaluation. The failure identifies a request-size constraint in the tested continuation path; it does not provide evidence for or against the effectiveness of runtime architecture switching.

Do not use this attempt to calculate a D-versus-C effect, rescue/harm rates, confirmatory sample size, or a performance claim.
