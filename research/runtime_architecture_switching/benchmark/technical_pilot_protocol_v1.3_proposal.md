# Protocol 1.3 — Proposed Amendment (Not Approved)

**Status:** Proposed for engineering review only. This document is not an execution authorization. Protocol 1.2 remains the historical, immutable protocol for the halted 2026-12-30 attempt. Its configuration and run artifacts must not be edited or reused as a new approval.

## 1. Reason for considering an amendment

The Protocol 1.2 technical feasibility attempt halted before Condition A generation dispatch. The completed checkpoint request used 2,935 input and 135 output tokens. The Condition A continuation request measured 15,852 serialized UTF-8 bytes and was rejected by the 15,000-byte preflight threshold. No A/B/C/D comparison was produced; exactly one of 33 planned generations completed, and the Protocol 1.2 authorization is consumed.

A historical 2026-12-23 attempt recorded a request of the same byte length (15,852 bytes) with 3,229 reported input tokens, exceeding the former 3,072-token per-call cap by 157. The available evidence does not independently establish that the two requests had identical message content or prompt hashes. Byte length is not a token estimator.

## 2. Candidate resource limits

The following values are a **candidate for review**, not frozen settings:

| Setting | Protocol 1.2 | Protocol 1.3 candidate |
|---|---:|---:|
| Ollama context | 4,096 | 4,096 |
| Per-call input cap | 3,072 | 3,456 |
| Per-call output cap | 512 | 512 |
| Input + output allowance | 3,584 | 3,968 |
| Remaining context headroom | 512 | 128 |
| Early-rejection byte threshold | 15,000 | 16,000 |
| Hard serialized request ceiling | 16,384 | 16,384 |
| C input pool (4 opportunities) | 12,288 | 13,824 |
| D input pool (4 opportunities) | 12,288 | 13,824 |
| C/D output pool | 2,048 | 2,048 |

The 3,456-token input cap would place the historical 3,229-token observation below the proposed cap by 227 tokens. This is only a comparison with a historical observation, not proof that a future request will fit. The 128-token context headroom is materially smaller than Protocol 1.2's and has not been runtime-validated. The 16,000-byte preflight threshold would admit the observed 15,852-byte request, but it is still an empirical byte guard and does not predict token usage.

**Do not simply raise the byte threshold and dispatch.** Actual Ollama-reported usage remains authoritative after a generation. The per-call input/output caps, context accounting, and hard request ceiling must remain independent checks.

## 3. Treatment invariant

Condition A must continue on the original executor with its complete original conversation history. No reset, truncation, compaction, reconstruction, or rewriting is permitted to fit a request ceiling. If an amended preflight rejects the unmodified request, the attempt must halt before dispatch. A resource amendment must not silently change the meaning of Condition A.

## 4. Required implementation work before any new authorization

1. Keep the Protocol 1.2 configuration unchanged and create a separate Protocol 1.3 proposed configuration with `status: "proposed"`, `approval_protocol_version: null`, and all seven approval flags set to `false`.
2. Make protocol selection explicit in the launcher. The current launcher is pinned to Protocol 1.2; it must not silently fall back to another config or interpret a Protocol 1.3 file as Protocol 1.2.
3. Centralize version-specific limits so configuration validation, request admission, failed-run accounting, and successful-run validation use the same selected protocol policy.
4. Add offline tests for both versions: Protocol 1.2 remains byte-for-byte/behaviorally frozen; Protocol 1.3 candidate limits validate as proposed but cannot pass the live-inference approval gate.
5. Test that a Protocol 1.3 proposal cannot inherit Protocol 1.2 approval flags, manifest approval, or execution authorization.
6. Verify that Condition A's full-history serialization and byte/token diagnostics are observable without dispatching a model request.
7. Run the complete offline test suite and review the exact diff before requesting approval.
8. Separately assess the 128-token context headroom and local runtime memory/latency risk. Do not claim the candidate is runtime-safe without evidence.

## 5. Authorization boundary

- Protocol 1.2's 2026-12-30 authorization was consumed by the halted attempt.
- This proposal does not authorize a retry, a Protocol 1.3 pilot, the separate 24-task methodological pilot, or confirmatory inference.
- No model generation, manifest regeneration, or task substitution is authorized by this document.
- After the implementation and protocol are reviewed, a fresh explicit user authorization must be obtained and bound to Protocol 1.3 before any live inference.
- Until then, the only permitted work is offline code review, documentation, configuration validation, and mocked tests.

## 6. Research-paper progress note

The halted run contributes an engineering feasibility finding: the original full-history continuation exceeded the Protocol 1.2 preflight threshold before Condition A dispatch. It does **not** support a reliability comparison or a conclusion for/against runtime switching. This amendment proposal documents a candidate resource-policy response while preserving the continuation-history treatment invariant. Its limitations—unverified cross-run prompt identity, empirical byte threshold, and unvalidated 128-token headroom—must be reported rather than hidden.


## 7. Offline implementation status (2026-12-30)

The following engineering work has now been committed to the isolated
`research/protocol-1.3-proposal` branch:

- A separate `configs/qwen_technical_pilot_protocol_1_3_proposal.json` exists with
  `status: "proposed"`, `approval_protocol_version: null`, and all seven
  approval flags false. It retains the pinned manifest digest as a reference
  only; this does not authorize manifest access, regeneration, or execution.
- `src/agent/protocol_limits.py` centralizes immutable Protocol 1.2 and
  Protocol 1.3 candidate resource policies.
- The launcher accepts an explicit `--config`, applies the selected policy
  to request admission and successful-run budget reconciliation, and labels
  output directories by protocol version.
- The runner-level approval gate rejects reuse of the consumed Protocol 1.2
  authorization and requires a version-matched resource policy for any
  supported future local-Qwen execution.
- Failed-run usage accounting preserves historical Protocol 1.2 fallbacks but
  marks Protocol 1.3 limits as unverifiable when its explicit per-call limits
  are missing or invalid.
- Offline regression tests cover proposal status, candidate request limits,
  failure-accounting behavior, and consumed Protocol 1.2 authorization.

This is implementation progress, not protocol approval or runtime validation.
The latest successful CI run predates the final consumed-authorization guard
commits; the current branch head still requires a fresh complete offline test
run. No model generation or manifest operation was performed. The 128-token
headroom remains unvalidated.
