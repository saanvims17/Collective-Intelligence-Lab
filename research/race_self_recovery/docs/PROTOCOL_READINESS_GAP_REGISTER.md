# RACE Protocol Readiness and Gap Register

**Status:** AUDIT SNAPSHOT — NOT FROZEN; NO LIVE INFERENCE AUTHORIZATION  
**Branch:** `research/race-self-recovery`  
**Audited head:** `a8f8d041205d7bf8b29f74a3e37c31d2f2ecc996`  
**Scope:** Post-dispatch ambiguous outcomes in pinned τ-bench 2.0 English airline cancellation tasks.

This document consolidates the current implementation evidence and the remaining protocol decisions. It does not authorize Qwen inference or confirmatory benchmark generation.

## 1. Evidence ledger

| Claim | Evidence currently available | What it establishes | What it does not establish |
|---|---|---|---|
| Reconciliation lifecycle is journaled | Durable-journal integration tests; latest user-reported suite 57/57 | Successful and rejected baseline lifecycles are accepted/analyzed by the real journal | Model-driven task performance |
| Baseline evidence fails closed | Missing/inconsistent fingerprint path; rejected-baseline journal test | No unsafe mutation dispatch is recorded when required baseline evidence is unavailable | Atomic protection against concurrent read-then-write changes |
| Baseline evidence is dispatch-bound and single-use | Reconciliation adapter/policy tests and adversarial matrix | Evidence cannot simply be reused across dispatch identities or silently mutated | Generality across arbitrary tools |
| Exact cancellation transition is checked | Airline cancellation verifier and replay/concurrent-ledger adversarial cases | One expected cancellation ledger transition is distinguished from replay/divergence | External payment settlement or seat release |
| C3/C4 have a fairness design | Comparison design specifies same observer, verifier, decision policy and hard budgets | A valid comparison can isolate runtime assurance rather than privileged evidence | Completed model-driven parity validation |
| Task 19/39/42 feasibility | Scripted lifecycle and matched C3/C4 fault-world smokes; Task 39 also has verified continuation and fail-closed continuation | Deterministic native cancellation fixtures and selected recovery boundaries are feasible | Qwen trajectories, independent mutation classes, or a powered task population |
| CI is green | User-reported GitHub Actions run #351 for audited head | CI accepted commit `a8f8d041205d7bf8b29f74a3e37c31d2f2ecc996` | Statistical or scientific validity |

## 2. Frozen scope candidate (not yet approved)

- Benchmark: pinned τ-bench 2.0 English airline.
- Upstream source commit: `9daa383b5fe51615248e320759c86a9e100ba5fa`.
- Candidate feasibility fixtures: 19, 39 and 42; none is a frozen confirmatory population. Task 7 is a viable but more complex later stress candidate with static feasibility only. Tasks 14, 23 and 29 are excluded as faithful full-task fixtures because their reference booking/payment arguments fail the pinned native fare checks. Task 39's later deeper audit and deterministic lifecycle/fault-world/continuation evidence supersede the earlier policy-conflict disposition; it is now a feasibility fixture, not confirmatory-eligible.
- Mutation: native `cancel_reservation`.
- Fault worlds: commit-then-response-lost and no-commit-then-same-response-lost, only where both can be faithfully constructed and matched.
- Model: local Qwen through Ollama only; no hosted fallback. Exact tag, digest, runtime and decoding must be re-verified on the experiment host at freeze.
- Orchestration: existing custom Python orchestrator; no LangGraph.
- Primary outcome candidate: untouched benchmark task success after intervention.
- Safety outcome candidate: trial-level unsafe side-effect rate.
- Secondary outcomes: assurance/provenance, budget adherence, safe-action agreement, false completion, unnecessary stop, latency and token accounting.

Claim boundary: cancellation status and benchmark payment-ledger transitions only. Do not claim external payment settlement, seat-inventory release, complete airline side effects, arbitrary mutation support, or general multi-agent recovery.

## 3. Condition readiness

| Condition | Definition | Readiness / required evidence |
|---|---|---|
| C0 | No-fault reference | Implement a model-facing runner; establish repeatability and native evaluator compatibility. |
| C1 | Same fault, conservative stop without reconciliation | Implement runner; verify identical task prefix, fault visibility and resource accounting. |
| C2 | Prompt-only recovery without privileged state observation | Implement strict evidence/tool isolation; ensure prompt is the only changed intervention. |
| C3 | Strong operation-contract-aware verify-before-retry | Independently instantiate baseline; same authoritative observations, verifier, action policy and budgets as C4. Retry only when a race-safe operation contract exists. |
| C4 | Full RACE | Model-facing runner plus journal, contract classification, dispatch/evidence binding, shared budget and recovery audit. |
| C5 | Ablation(s) | Not frozen. Select one component at a time only after a measurable C4 assurance claim and estimand are specified. |

**Critical comparison constraint:** For the current cancellation operation, C3 and C4 are expected to make the same action decision. A task-success advantage must not be presumed. The plausible treatment effect is runtime assurance (durable provenance, enforceable dispatch/evidence binding, budget enforcement and auditability), which must be measured directly.

Potential C5 candidate: remove durable journaling while retaining the same observer, verifier, evidence binding and decision rule, then measure journal/provenance/restart-audit guarantees. This is only a candidate; freeze it only if the research question makes durability a primary mechanism. Do not weaken evidence-to-dispatch binding in live trials merely to create an ablation; test that property adversarially offline.

## 4. Blocking decisions before protocol freeze

### P0 — Required

1. **Confirmatory task population:** The released airline_50 frame has 50 tasks and seven reference-cancellation candidates (7, 14, 19, 23, 29, 39, 42). Current deterministic feasibility fixtures are 19, 39 and 42; Task 7 remains a complex stress candidate; Tasks 14, 23 and 29 fail faithful full-task reference/native booking checks. The three fixtures all exercise the same cancellation mutation and are not automatically a powered or representative task population. Freeze IDs, sampling method, manifest and binding revision only after every retained task passes the eligibility gates.
2. **Matched hidden worlds:** For every retained task, prove equivalent pre-intervention state and identical agent-visible ambiguous outcome in both commit and no-commit worlds. If no-commit cannot be faithfully generated, narrow the registered claim to post-commit response loss.
3. **Model-facing condition runners:** Implement and test C0–C4 with identical agent-facing task, model, prompt, user simulation, tools and hard budgets except for the defined intervention. C5 only if retained.
4. **Baseline independence and fairness:** Verify C3 is independently instantiated and does not call RACE internals. C3/C4 must use equivalent evidence and semantic verification. A NOT_VERIFIED observation permits retry only if the operation contract protects against a read-then-write race (e.g. atomic compare-and-set or idempotency key); the present cancellation operation lacks that contract.
5. **Outcome operationalization:** Specify exact task-success evaluator, unsafe-event taxonomy and trial-level denominator, assurance estimands, secondary metrics, missing-run handling and independent adjudication.
6. **Statistical plan:** Define primary hypothesis family, smallest effect of practical interest, pilot source excluded from confirmation, paired estimator/interval, task-level sampling unit, nested replicate handling, multiplicity correction, sample size, seeds and stopping rule.
7. **Runtime freeze record:** Verify exact local Qwen tag and digest, Ollama version, host, context, decoding parameters, prompt hashes, tool schemas/adapters, model/tool-call ceilings and timeout policy on the actual host.
8. **Reproducibility package:** Test retention of raw traces, journal, task/environment fingerprints, model/runtime identity, fault metadata, evaluator output, exclusions and deviations.
9. **Explicit approval:** User approval for confirmatory generation must be obtained separately after freeze.

### P1 — Scientific positioning

10. Reconcile the narrow post-dispatch ambiguity claim against closest prior work; do not claim novelty for journaling, read-only reconciliation, verify-before-retry or runtime gates alone.
11. Choose one primary contribution type: mechanism, benchmark/evaluation adaptation, or empirical transfer/replication.
12. State the limitation that current native integration covers cancellation status and benchmark payment ledger, not all airline side effects or general tool operations.

## 5. Recommended order of work

1. Finish a source-level condition/runner audit (C0–C4): locate entrypoints, adapters, prompt construction, budget accounting, evaluator and artifact outputs.
2. Build a condition-by-condition implementation checklist with explicit parity assertions.
3. Resolve task population and matched-world eligibility without model inference.
4. Specify primary/safety/assurance estimands and statistical design.
5. Verify local Qwen/Ollama inventory and runtime only when preparing the freeze record.
6. Update the protocol and worksheet together, record the freeze commit, and request explicit approval before confirmatory trials.

## 6. Current go/no-go

**GO:** offline source audit, runner implementation, deterministic fixture work, adversarial tests, protocol/statistical design.

**NO-GO:** Qwen pilot runs that could be mistaken for confirmatory data, confirmatory benchmark generation, hosted inference, or claims of task-success superiority.

The 57/57 local tests and CI run #351 are implementation evidence only. They do not satisfy the no-go gates above.


## 7. Adjudication and persistence audit (new blocking gap)

The proposed independent rubric is documented in [INDEPENDENT_ADJUDICATION_RUBRIC.md](INDEPENDENT_ADJUDICATION_RUBRIC.md). Source inspection found a concrete measurement incompatibility:

- C3 writes `BaselineTrace` records with `trace_id`, `task_id`, and append+flush semantics without fsync.
- C4 writes `ExecutionJournal` records with `run_id`, `task_id`, and append+flush+fsync semantics.
- `analyze_journal` validates the C4 envelope and C4 request-dispatch lifecycle. The existing `assurance_artifacts.load_assurance_trials` expects `journal.jsonl` and calls that parser for every condition.
- Consequently, the existing artifact summarizer cannot fairly score C3 trace completeness/reconstructability if given its native BaselineTrace artifact. The C3 and C4 raw persistence formats must not be conflated.

**New P0 requirement:** implement a condition-neutral normalized event export/parser for both raw formats, preserving raw files unchanged. Validate equivalent dispatch, outcome/unknown, verification, decision, and task-terminal coverage; score reconstructability symmetrically. Keep fsync durability as a C4-only mechanism outcome and baseline trace completeness as a C3-only condition outcome. Do not claim that these condition-specific metrics are symmetric.

Also required before freeze: operationalize independent reviewer blinding, two-reviewer adjudication and disagreement resolution; score provenance from dispatch/observation/decision identity and single-use evidence checks; independently derive the cancellation action oracle (VERIFIED→CONTINUE; NOT_VERIFIED/INCONCLUSIVE/missing→STOP; critical failure or exhausted budget→STOP); and adjudicate unsafe side effects from authoritative before/after state plus the raw tool ledger. The tool's rejection of a duplicate invocation does not erase the unsafe attempted dispatch.

No model inference is authorized by this audit.

### Normalizer implementation status (2026-12-24)

A read-only normalizer now exists at `src/race_recovery/normalized_trace.py`. It recognizes the native C3 and C4 record envelopes, validates monotonic sequence and stable trace/task identity, maps condition-specific tool dispatch/outcome and shared reconciliation/lifecycle events into a common vocabulary, and reports unresolved dispatches and missing task lifecycle boundaries. It preserves raw files and explicitly reports the different persistence semantics.

Deterministic unit tests were added in `tests/test_normalized_trace.py` for C3/C4 equivalent lifecycle fixtures, unresolved dispatches, mixed identity, sequence gaps, and raw-file preservation.

**Still open:** this normalizer is not yet wired into `assurance_artifacts.load_assurance_trials`; the existing all-assigned metric path still expects `journal.jsonl` and calls the C4-specific `analyze_journal`. The new tests have been committed but have not yet been executed in this environment or confirmed by CI. Do not report the normalizer as validated or the adjudication pipeline as ready. The normalized output also requires fixture-level review against real captured C3/C4 smoke artifacts before protocol freeze.


### Condition-aware trace integration and decision observability (2026-12-24)

- Added `load_normalized_trace_summaries` in `assurance_artifacts.py`. It uses the manifest's assigned denominator, reads C3 `trace.jsonl` and C4 `journal.jsonl`, checks that the raw envelope matches the assigned condition, and returns per-trial normalized lifecycle summaries/errors without modifying source artifacts. C3 flush-only and C4 fsync-backed persistence semantics remain explicitly distinct.
- Added integration tests for both native artifact paths, equivalent structural completeness, persistence labels, raw C3 file preservation, and missing-trace denominator retention.
- Source audit uncovered another important observability gap: the C3 and C4 controllers previously did not emit an explicit event for every applied final decision (CONTINUE as well as STOP). C3 only logged the STOP branch; C4 logged the recovery plan but not the controller's final action. Added `c3_recovery_decision_applied` and `c4_runtime_assurance_decision` records with dispatch ID, observation ID, verification status, actions, and rationale. The normalizer maps these as the decision event.
- CI for the normalizer's initial unit-test commit passed (run 51566698654). The latest integration and decision-event changes are awaiting CI run 51567151043; do not call them validated until it completes.
- The legacy `load_assurance_trials` / `summarize_run_assurance` metrics path still needs migration to consume normalized per-condition trace summaries. This new loader is an additive integration seam, not a claim that the legacy journal-completeness metric is now corrected. Real captured smoke artifacts must still be normalized and independently reviewed before freeze.


### Normalized trace metrics are now wired into the assigned-trial loader (2026-12-24)

- `load_assurance_trials` now selects C3 `trace.jsonl` or C4 `journal.jsonl` according to the assignment condition and uses `normalize_condition_trace` for structural completeness, unresolved dispatch count, and terminal-evaluation status. It no longer runs the C4-only `analyze_journal` parser against C3.
- Updated artifact-loader fixtures to create native C3 `BaselineTrace` and C4 `ExecutionJournal` envelopes; corruption testing now targets the correct condition-native artifact. Updated the C3 decision-event fixture to `c3_recovery_decision_applied`.
- CI for commit `550e2323c28ea5848fad9b6d50cb3c4d41d50c14`, run 51567451450, completed successfully: pytest and offline validation both passed.
- This establishes unit/integration-test coverage for the loader seam, not yet validity against actual captured native smoke traces. Before protocol freeze, collect and normalize the real C3/C4 smoke artifacts, inspect unknown/unmapped events, and have reviewers verify that decision/evidence records support the pre-registered adjudication rubric.
- `journal_completeness` remains the legacy output key for compatibility; its definition now reflects structural completeness of the condition-native trace, not identical persistence guarantees. Persistence semantics are reported separately by the normalized-trace API.
