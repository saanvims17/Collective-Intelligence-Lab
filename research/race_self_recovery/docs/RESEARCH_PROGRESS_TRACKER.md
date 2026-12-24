# RACE Research Progress Tracker

**Last updated:** 2026-12-24  
**Branch:** `research/race-self-recovery`  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Current branch head at update:** `3a365d18afed4607cd1f2415fb72e65e05507d4d`  
**Overall stage:** PRE-EXPERIMENT — protocol not frozen; no Qwen pilot or confirmatory inference authorized.

This is the working source of truth for research progress. Update this file when a milestone changes, a blocker is resolved, or a new decision is made. A green test suite is engineering evidence, not scientific evidence.

## 1. Executive status

| Workstream | Status | Exit condition |
|---|---|---|
| Research question and contribution boundary | IN PROGRESS / substantially drafted | Final related-work positioning and explicit claim boundary approved |
| Benchmark census and task eligibility | IN PROGRESS | Complete eligible-task census, pre-registered inclusion/exclusion and frozen task population |
| C3/C4 fairness and runtime semantics | IN PROGRESS | Source audit + matched parity evidence for every retained condition |
| Native recovery implementation | FEASIBILITY EVIDENCE | Deterministic fault-world and lifecycle tests; no model-driven claims |
| Trace normalization and assurance metrics | REAL-TRACE STRUCTURAL VALIDATION PASSED | Four actual C3/C4 lifecycle artifacts normalize with complete structure, one dispatch each, no unresolved dispatches and zero errors; independent outcome adjudication remains open |
| Independent adjudication | RUBRIC DRAFTED; OPERATIONAL VALIDATION OPEN | Blinded scoring workflow, reviewer agreement/disagreement procedure and authoritative-state checks exercised |
| Statistical analysis plan | NOT COMPLETE | Estimands, practical effect, sample size/power, pairing, clustering, multiplicity and missing-data rules frozen |
| Local Qwen/Ollama runtime freeze | NOT STARTED | Exact model digest, runtime, host, decoding, prompt/schema hashes and budgets recorded on experiment host |
| Reproducibility package | IN PROGRESS | Lifecycle smoke now emits a per-trial native reservation/payment-history state sidecar with before/after snapshots and hashes; must execute and inspect actual outputs, then add broader DB-diff/manifest evidence |
| Paper manuscript | EARLY DESIGN STAGE | Methods/results-ready structure and prior-work comparison complete; results only after authorized experiments |

## 2. Milestones and gates

Status vocabulary: **DONE** = evidence reviewed and exit criteria met; **IN PROGRESS** = active work; **BLOCKED** = cannot proceed until dependency resolved; **NOT STARTED** = not yet attempted; **HOLD** = deliberately prohibited pending approval.

### Gate A — Scope and scientific design

| ID | Deliverable | Status | Notes / evidence |
|---|---|---|---|
| A1 | Define empirical-transfer research question | DONE | See `EMPIRICAL_TRANSFER_STUDY_DESIGN.md`. |
| A2 | Bound claims; avoid novelty claims for known recovery/journaling mechanisms | DONE | Contribution is empirical runtime-assurance evaluation, not a new recovery algorithm. |
| A3 | Define experimental unit and paired estimands | IN PROGRESS | Draft specifies task × frozen state × fault topology × seed; statistical inference plan still open. |
| A4 | Complete task population census and eligibility rules | IN PROGRESS | Airline cancellation census and cross-domain static screens exist; eligible confirmatory population remains too narrow/small. |
| A5 | Freeze confirmatory population and task manifest | BLOCKED | Do not infer that 19/39/42 feasibility fixtures are a powered or representative population. |
| A6 | Related-work positioning and closest-prior-work audit | NOT STARTED / OPEN | Must distinguish empirical transfer from known mechanisms. |

### Gate B — Implementation and condition parity

| ID | Deliverable | Status | Notes / evidence |
|---|---|---|---|
| B1 | Independent C3 baseline and C4 RACE path | FEASIBILITY EVIDENCE | Keep C3 independent of RACE internals; equivalent observer/verifier/action semantics and budgets. |
| B2 | Native cancellation two-world fault harness | FEASIBILITY EVIDENCE | Commit-then-response-loss and no-commit-then-response-loss scripted tests reported; scope is cancellation status/payment-ledger semantics only. |
| B3 | Native lifecycle smokes and decision parity | FEASIBILITY EVIDENCE | Scripted lifecycle evidence exists; not model-driven task performance. |
| B4 | C3 and C4 explicit final decision events | DONE (CODED) | C3 `c3_recovery_decision_applied`; C4 `c4_runtime_assurance_decision`. |
| B5 | Condition-neutral raw trace normalizer | DONE; REAL ARTIFACTS VALIDATED | Reads native C3/C4 envelopes; preserves raw files, distinguishes persistence semantics, validates ambiguous dispatch→verification→decision linkage. Legacy C3 event compatibility regression fixed in `cb9d9a2`; dedicated test in `928356b`. |
| B6 | Integrate normalizer into assigned-trial assurance metrics | INTEGRATED; FOCUSED TESTS PASS | `load_assurance_trials` selects condition-native file and derives structural completeness, unresolved dispatches and terminal status through the normalizer. Focused tests: 16 passed locally. |
| B7 | Validate normalized parser against real captured C3/C4 smoke artifacts | BLOCKED / NEXT | Synthetic fixtures are not enough; inspect actual artifacts and unknown/unmapped event types. GitHub repository contains smoke scripts but no captured smoke outputs; latest Actions artifact listing returned no artifacts. Lifecycle smoke now writes C3 as `trace.jsonl` (matching loader) and normalizes all four emitted C3/C4 world artifacts before declaring success. |
| B8 | Audit model-facing C0–C4 runners, prompts, evaluator and hard budgets | IN PROGRESS | Need explicit parity assertions for each retained condition. |
| B9 | Validate resource accounting and outcome artifacts across all assigned trials | IN PROGRESS | Keep missing/malformed trials in denominator; distinguish missingness from true task failure and assurance failure per frozen rule. |

### Gate C — Adjudication and measurement

| ID | Deliverable | Status | Notes / evidence |
|---|---|---|---|
| C1 | Independent adjudication rubric | DONE (DRAFT) | See `INDEPENDENT_ADJUDICATION_RUBRIC.md`. |
| C2 | Blinded two-reviewer workflow and disagreement resolution | NOT VALIDATED | Rubric defines approach; actual reviewer workflow not exercised. |
| C3 | Symmetric C3/C4 reconstructability assessment | IN PROGRESS | Structural parsing validated on four real traces. Next: compare which facts are reconstructable from each raw format and rehearse blinded review; do not equate parser completeness with equal evidence quality. |
| C4 | Provenance, dispatch/evidence identity and single-use checks | IN PROGRESS | Exercise on retained raw traces, not only synthetic fixtures. |
| C5 | Independent authoritative-state safety adjudication | IN PROGRESS | Existing smoke asserted native state in memory, but old artifact folders lacked snapshots. New lifecycle smoke writes `native_state_adjudication.json` per trial with complete target reservation/payment-history pre/post records, SHA-256 hashes, fault-world checks and explicit scope limits. Execute after pull; human/blinded review still required. |
| C6 | Freeze trial-level unsafe-side-effect taxonomy and missing-artifact rules | NOT COMPLETE | Must be registered before data collection. |

### Gate D — Statistics, runtime freeze and reproducibility

| ID | Deliverable | Status | Notes / evidence |
|---|---|---|---|
| D1 | Primary hypothesis family and smallest effect of practical interest | NOT STARTED | Do not choose after seeing outcomes. |
| D2 | Sample-size/power and task-cluster-aware inference plan | BLOCKED | Depends on eligible population and primary endpoint. |
| D3 | Pairing, seeds, multiplicity and stopping rules | NOT COMPLETE | Freeze before confirmatory generation. |
| D4 | Exact local Qwen/Ollama runtime freeze | HOLD | Local-only Qwen constraint; verify exact tag/digest and host configuration at freeze. |
| D5 | Prompt, schema, adapter and evaluator version hashes | NOT COMPLETE | Capture in immutable run manifest. |
| D6 | Reproducibility package and artifact retention test | IN PROGRESS | Must include raw traces, journal, state fingerprints, fault metadata, model/runtime, evaluator, exclusions and deviations. |
| D7 | Protocol freeze review | BLOCKED | All P0 gates closed and reviewed first. |
| D8 | Explicit user approval to start Qwen pilot/confirmatory generation | HOLD | No inference until separate explicit approval after freeze. |

## 3. Current blockers (ordered)

1. **Independent adjudication rehearsal:** score the four real artifacts using the rubric, with condition labels masked where practical; compare provenance, observation linkage, decision correctness, authoritative before/after state and budget evidence. Structural normalization is complete, but outcome adjudication is not.
2. **Condition runner parity:** complete C0–C4 source/entrypoint audit and verify same model-facing task, prefix, prompts, user simulation, tools, evaluator and hard budgets except the registered intervention.
3. **Population adequacy:** finish full task census and determine whether a defensible multi-task/multi-operation study is feasible. If not, narrow the claim explicitly; do not inflate N using nested cancellations or repeated seeds.
4. **Statistical plan:** pre-register primary assurance and safety outcomes, correctness/non-inferiority framing, practical effect, sample size, task clustering, paired inference and missing-data handling.
5. **Independent adjudication rehearsal:** use real anonymized artifacts, blind condition labels, measure reviewer agreement and resolve ambiguities before freeze.
6. **Runtime and reproducibility freeze:** only after the above, verify local Qwen/Ollama exact digest/config and create immutable protocol/run manifest.

## 4. No-go rules

- No Qwen pilot, confirmatory generation, or hosted-model fallback before protocol freeze and explicit user approval.
- No claim of task-success superiority or non-inferiority without a pre-specified, adequately powered design.
- No claim of broad tool-operation or multi-domain generalization from airline cancellation alone.
- Do not count multiple mutations within one task or repeated seeds as independent task diversity.
- Do not treat existence of a C4 journal as proof of assurance or lack of a C4-style journal as C3 failure.
- Do not conflate C3 flush-only persistence with C4 fsync-backed durability.
- Do not claim external payment settlement or seat release; current native scope is cancellation status and benchmark payment-ledger semantics.
- Do not weaken C3 into blind retry. For the current non-idempotent cancellation operation, C3 and C4 stop on NOT_VERIFIED/INCONCLUSIVE and continue only on VERIFIED.

## 5. Immediate next actions

| Priority | Action | Completion evidence |
|---|---|---|
| P0 | Find/capture real C3/C4 native smoke artifact directories | Exact paths, run/task IDs, hashes and source commit recorded |
| P0 | Run normalizer over those artifacts | Per-trial summaries, errors, unknown event inventory, raw-file preservation check |
| P0 | Fix any missing event mappings or instrumentation defects | Tests using actual event shapes; CI green |
| P0 | Rehearse blinded adjudication on normalized + raw artifacts | Two independent scores, agreement and resolved disagreements |
| P1 | Complete C0–C4 model-facing runner parity matrix | Source references and deterministic parity tests |
| P1 | Finish task eligibility and statistical design | Reviewed protocol sections and frozen analysis plan |

## 6. CI and code evidence

- Commit `928356b612fa2d2b05db428e82206ae61490d789`: CI push run `51570277805` completed successfully. Local focused tests after pull: `16 passed`.
- Branch head when this tracker was created: `315534c6d3052361f63759e213b04df08d7d3f89`. The documentation-only update to this tracker will trigger a new CI run; verify its result before reporting the new head as CI-green.
- The first CI run for strict ambiguous-dispatch invariants (`51568199840`) found one stale integration-test fixture; the fixture was corrected in `7dbf7f681c0eb41d80d7655fa00e811ad2a7e18a`. CI rerun `51568354603` was queued at the last check. Actual native smoke artifact validation remains open because no captured outputs are retained in the repository or Actions artifacts.

## 7. Update log

| Date | Update |
|---|---|
| 2026-12-24 | Created living tracker. Recorded condition-native normalized trace integration, explicit C3/C4 decision events, CI evidence, remaining real-trace/adjudication/statistics/runtime-freeze gates. |
| 2026-12-24 | Tightened normalizer: ambiguous dispatches now require exactly one verification and decision, matching observation identity, and status-consistent safe action. Added adversarial tests. Initial CI run `51568199840` exposed one stale artifact-loader fixture; corrected the fixture schema in commit `7dbf7f681c0eb41d80d7655fa00e811ad2a7e18a`. CI rerun `51568354603` passed. |
| 2026-12-24 | Fixed smoke artifact contract: lifecycle smoke writes C3 `trace.jsonl` and normalizes all four generated artifacts. Commit: `afa4d16`. |\n| 2026-12-24 | Real-trace validation found legacy C3 event mismatch: postcondition evidence was double-counted as verification and `c3_independent_verification_decision` was unmapped. Corrected C3 normalization semantics and added a regression test (`cb9d9a2`, `928356b`). Focused tests passed 16/16; all four existing real C3/C4 traces now normalize as structurally complete with no errors or unresolved dispatches. CI run `51570277805` passed. This closes structural validation only; independent adjudication remains open. |\n| 2026-12-24 | Extended the native Task-19 lifecycle smoke to persist `native_state_adjudication.json` per trial: complete target reservation snapshots before/after, payment-history evidence, state hashes, expected fault-world checks and mutation invocation counts. The sidecar explicitly disclaims full-database diff, external settlement proof and blinded human adjudication. Commit `676f8be` followed by ledger-check/newline corrections `314e704` and `3a365d1`. CI run `51571409613` queued at update time. Existing artifacts remain unchanged; regenerate into a new output directory to produce sidecars. |

## 8. Session handoff format

At the end of each research session, update:
1. **Completed:** only work with committed/tested evidence.
2. **In progress:** current active task and exact file/commit.
3. **Blocked:** blocker, why it matters, and the evidence needed to clear it.
4. **Next action:** one highest-priority concrete action.
5. **CI:** exact run and status.
6. **Research stage:** design / engineering validation / protocol freeze / approved pilot / confirmatory / analysis / manuscript.

Keep this tracker synchronized with `PROTOCOL_READINESS_GAP_REGISTER.md` and `EMPIRICAL_TRANSFER_STUDY_DESIGN.md`; if they disagree, resolve the discrepancy rather than silently choosing one.
