# Protocol 1.3 — Historical Approved Technical Pilot (Halted Incomplete)

**Status:** The one-time Protocol 1.3 technical pilot was explicitly approved on 2026-12-30, started, and halted incomplete. Its authorization is consumed. This file is a historical record, not an execution proposal or permission to retry.

## 1. Approved scope and outcome

The approval covered exactly one three-task technical feasibility pilot using:

- Local Ollama 0.40.26 and the pinned `qwen3.5:9b` model digest.
- The existing MuSiQue-Ans dev manifest unchanged (SHA-256 `470a6bc7298ecbc63c4e2d8402cbe0735ddbac252c5da1134de2d75b749389b0`).
- Three tasks and 33 planned generation calls across the four conditions.
- The frozen Protocol 1.3 limits: 3,456 input tokens and 512 output tokens per call; 16,000-byte preflight threshold; 16,384-byte hard serialized-request ceiling; 4,096 context; 128-token arithmetic headroom.
- No retries, task substitutions, or manifest regeneration.

The run directory is:

`data/technical_pilot_qwen_1_3_20261230T174717_118385Z_b7572d56/`

The run completed **4 of 33 planned generation calls**. The next Condition C request serialized to **16,241 bytes**, exceeding the 16,000-byte preflight threshold by 241 bytes. It remained 143 bytes below the 16,384-byte hard ceiling, but the preflight threshold was binding. The request was blocked before model dispatch. No retry was attempted.

The failure artifacts were preserved, including `experiments.sqlite3`, `runtime_provenance.json`, and `pilot_failure.json`. No `pilot_summary.json` or completion artifact was produced. The official benchmark evaluator was not run. No complete task-level outcome or C-versus-D comparison exists.

## 2. Interpretation

This is an **incomplete technical feasibility attempt**, not a completed pilot and not an efficacy experiment. Four successful generation calls provide limited evidence that parts of the local execution path functioned. They do not establish task correctness, architecture-switching benefit, resource feasibility across a complete condition, or confirmatory reliability.

The observed request-size failure motivates further work on request construction and state handling. It does not establish that retained conversation history is the sole cause of request growth. Serialized byte count is not a tokenizer and cannot substitute for actual model-reported token usage.

The 128-token context headroom was not validated as safe. No resource threshold should be increased solely to make the failed request dispatch.

## 3. Treatment invariants

Condition A must continue on its original executor with its complete original conversation history. Resetting, truncating, compacting, reconstructing, or rewriting that history to fit a request ceiling changes the treatment and is not an acceptable repair.

Any future checkpoint-based Conditions C and D must receive identical immutable observable checkpoint content. A stateless reconstruction may be considered for C and D only after equivalence tests establish that it preserves the intended checkpoint information and execution semantics. It must not be applied to A.

## 4. Required work before a new pilot

1. Preserve this configuration, run directory, failure database, provenance, and failure artifact as historical evidence.
2. Repair the request construction and accounting paths without changing Condition A's continuation semantics.
3. Make authorization consumption fail closed for Protocol 1.3 as well as the earlier protocol.
4. Reconcile protocol version, config status, resource limits, runner validation, and SAP references.
5. Define a new protocol version with explicit per-call and per-condition limits, randomization, request admission, output validation, and halt rules.
6. Validate all four conditions offline, including full-history Condition A serialization, checkpoint identity across C/D, failure recovery, and complete budget accounting.
7. Run the complete offline test suite and review the resulting CI evidence.
8. Obtain fresh explicit approval for the exact new protocol before any live inference.

## 5. Authorization boundary

The 2026-12-30 Protocol 1.3 approval authorized one technical pilot only. That authorization was consumed by the halted incomplete attempt. It does not authorize a retry, another technical pilot, the methodological pilot, sample-size selection, or confirmatory inference. Any future inference requires a separately specified protocol and fresh explicit approval.

## 6. Research-paper progress

The run contributes a documented engineering feasibility failure: a Condition C request exceeded the binding serialized-byte preflight threshold before dispatch. It contributes no completed benchmark outcomes and no evidence for or against the primary architecture-switching estimand. The failure and its limits should be reported transparently; it must not be converted into an empirical performance claim.
