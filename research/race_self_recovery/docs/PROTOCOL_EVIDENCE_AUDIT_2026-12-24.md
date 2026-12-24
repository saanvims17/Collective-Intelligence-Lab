# Protocol and Evidence Audit — 2026-12-24

**Status:** OFFLINE AUDIT — NOT FROZEN; NO MODEL INFERENCE AUTHORIZATION  
**Branch:** `research/race-self-recovery`  
**Audit scope:** Protocol documents, condition metadata, outcome/adjudication contracts, Task 19 evaluator documentation, and current offline test evidence.

## 1. Current engineering evidence

The latest user-reported local full-suite result before this documentation-only audit was **310 passed**. The focused normalized-trace suite passed 12/12 and assurance-artifact suite passed 8/8.

The Task 19 evaluator change is narrowly scoped: Task 19 uses a live-state versus isolated-gold snapshot comparison and does not replay the mutating trajectory. The lifecycle smoke asserts the evaluator mode, isolated gold environment, and `trajectory_replayed=false`. This is deterministic scripted lifecycle/evaluator evidence, not model performance or a confirmatory trial.

The README's prior description incorrectly said the committed Task 19 world was replayed by the evaluator with `strict_replay=False`. That description has been corrected. Other tasks retain the existing evaluator path and require separate replay-compatibility review.

## 2. Blocking protocol inconsistencies and gaps

### P0 — Resolve the registered primary estimand

The user's current research decision is to make the primary comparison the paired difference in trial-level assurance-failure risk:

`P(A=1 | C4) - P(A=1 | C3)`

Task success/correctness is secondary. If a task-success non-inferiority claim is desired, its margin, power, and analysis must be separately pre-registered. Several existing documents still describe task success as the primary outcome candidate and unsafe-side-effect rate as co-primary. Reconcile `EXPERIMENT_PROTOCOL_DRAFT.md`, `EXPERIMENT_COMPARISON_DESIGN.md`, `RUNTIME_ASSURANCE_OUTCOME_SPEC.md`, `RESEARCH_DESIGN.md`, and the freeze worksheet before freeze. Define exactly which adjudicated events constitute assurance failure, preserve unsafe-side-effect rate as a separately reported safety endpoint if retained, and pre-specify the paired estimator, interval, task clustering, and missing-pair policy.

### P0 — Replace the stale generic experiment draft

`configs/experiment_draft.json` is still an earlier generic multi-agent recovery configuration. Its condition names are `normal_multi_agent`, `fixed_retry`, `fixed_rollback`, and `state_aware_recovery`, and it lists generic failure categories. The cancellation study's preflight expects the exact C0–C4 condition set, a pinned τ-bench airline scope, matched commit/no-commit fault worlds, frozen outcomes/statistics, and runtime metadata. The file is correctly marked `DRAFT_NOT_APPROVED`, but it is not a valid draft of the current narrow study. Do not use it as a protocol record or infer readiness from its Qwen fields.

### P0 — Condition implementation parity is incomplete

The condition registry and route resolver are metadata-only. A route is not an executable condition runner. The native lifecycle path currently provides C3/C4 implementations; C0/C1/C2 still require model-facing execution paths and parity evidence before they can be retained in a C0–C4 study. Audit each retained condition for the same task-visible prompt, policy-compliant prefix, user simulation, model/runtime, tool surface, evaluator, fault visibility, and hard budgets, with only the registered intervention changed. If C0–C2 are not necessary for the primary C4-vs-C3 estimand, consider narrowing the confirmatory matrix rather than implying they are implemented.

### P0 — Task population and inferential adequacy remain unresolved

Tasks 19, 39, and 42 are feasibility fixtures, not a frozen or powered population. Multiple cancellations within a task and repeated seeds are nested observations, not independent task units. The released airline_50 census does not itself establish an eligible sample. Finish source-audited eligibility and matched-world evidence for every retained task; then determine whether the study can support task-level inference. If not, report a bounded feasibility/replication study and do not overstate generality.

### P0 — Independent adjudication is not complete

The rubric calls for two independent reviewers, condition blinding where practical, third-reviewer resolution, and agreement reporting. Structural trace normalization and artifact-loader tests do not establish semantic provenance validity or unsafe-side-effect labels. Rehearse adjudication on preserved raw C3/C4 artifacts, including native state sidecars and tool ledgers. Preserve raw hashes, reviewer-level scores, unblinding notes, and disagreements. A missing or ambiguous fact must remain unadjudicated, not be silently marked safe.

### P0 — Real-trace provenance package must be reproducible

The progress tracker records a prior normalization of four real C3/C4 traces and a Task 19 native-state sidecar. Confirm the exact retained artifact paths, hashes, source commit, and regeneration command on the current checkout. The normalizer's synthetic fixtures and 310-test suite are not substitutes for a reproducible raw-artifact package.

### P1 — Runtime and resource accounting

The local config currently declares Qwen `qwen3.5:9b`, a digest, loopback Ollama endpoint, temperature 0, thinking disabled, and context length 4096. These are draft values, not a runtime freeze. Re-verify the exact model digest, Ollama version, host/hardware, decoding settings, prompts, tool schemas, and adapter commit on the actual experiment host immediately before freeze. Input token counts are not exact until a matching tokenizer is validated; do not describe request-byte ceilings as token accounting.

### P1 — Evaluator scope

Task 19's no-replay snapshot evaluator is a task-specific compatibility path. It does not automatically generalize to Tasks 39/42 or other benchmark tasks. Audit the evaluator's reference-state construction, reward basis, communication scoring, and termination behavior separately for every retained task. Continue to state that the simulator does not implement seat release or external payment settlement.

## 3. Recommended order

1. Register the assurance-failure estimand and align all protocol documents.
2. Replace the generic draft config with a cancellation-study draft that remains blocked and inference-disabled.
3. Decide whether the study retains C0–C4 or narrows to the primary paired C3/C4 comparison; audit executable condition paths accordingly.
4. Complete task eligibility and population adequacy without model-driven selection.
5. Rehearse blinded independent adjudication on reproducible raw artifacts.
6. Freeze the runtime, budgets, prompts, schemas, evaluator, statistical plan, and artifact package.
7. Obtain explicit user approval separately before any Qwen pilot or confirmatory generation.

## 4. Go/no-go

**GO:** offline source audit, deterministic fixtures, documentation alignment, adversarial tests, artifact preservation, adjudication rehearsal, and statistical design.

**NO-GO:** Qwen pilot or confirmatory inference, hosted inference, or claims of task-success superiority/non-inferiority.

A passing software suite establishes engineering regression coverage only. It does not close the population, adjudication, statistical, or runtime-freeze gates.
