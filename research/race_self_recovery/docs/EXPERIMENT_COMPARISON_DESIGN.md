# Experimental Comparison Design — Draft

**Status:** DESIGN DRAFT ONLY — NOT FROZEN; NO LIVE INFERENCE AUTHORIZATION  
**Branch:** `research/race-self-recovery`  
**Purpose:** Specify a fair comparison before selecting tasks, implementing benchmark conditions, or running Qwen.

## 1. Research question to test

For stateful tool-use tasks with an ambiguous post-dispatch outcome, does a runtime controller that journals the tool invocation, obtains authoritative read-only state evidence, and gates continuation on a semantic postcondition reduce unsafe recovery behavior while preserving task success, compared with a strong verify-before-retry policy?

This is intentionally narrower than the original multi-agent architecture-switching proposal. The current native τ-bench implementation supports cancellation reconciliation, not general multi-agent recovery.

## 2. Critical feasibility finding

The current RACE cancellation path already performs the central operation used by a strong verify-before-retry baseline: after an ambiguous cancellation outcome, it makes one read-only observation, classifies the postcondition as VERIFIED / NOT_VERIFIED / INCONCLUSIVE, and does not replay the mutation. Its plan selector chooses CONTINUE only for VERIFIED and STOP otherwise.

Therefore, if the baseline is given the same authoritative observation, the same semantic verifier, and the same fail-closed decision rule, **the current RACE policy may be behaviorally equivalent to that baseline on these cancellation cases**. We must not manufacture a claimed task-success advantage by giving RACE better evidence or a larger budget.

The potential distinction is the runtime assurance layer (write-ahead dispatch/outcome provenance, operation metadata, shared tool budget, and audit trail), not a demonstrably different cancellation decision rule. That distinction requires its own measurable outcomes and an ablation.

### Task-19 mutation-contract finding (offline native smoke)

The pinned τ-bench airline `cancel_reservation` implementation is not idempotent under repeated invocation. Each invocation iterates over the *current* payment history and appends a negative entry for every entry it finds, then sets status to `cancelled`. Applied to the task-19 initial ledger, one invocation would transform the original payment entry into two entries (+169, -169); a second invocation would append two more entries (-169, +169). The net balance remains zero, but the ledger is mutated again and duplicate compensating entries are created. Therefore, a post-commit replay is unsafe even though the final net balance may still look reconciled.

**Verifier correction (offline implementation):** cancellation verification now requires a dispatch-bound pre-mutation reservation snapshot. The adapter captures it through the declared READ-only `get_reservation_details` tool before allowing the WRITE dispatch, records its observation hash and dispatch ID, and retains the snapshot only in the run's in-memory evidence map. After an ambiguous outcome, the post-outcome read must match the exact one-invocation transition: the original payment-history sequence followed by exactly one inverse entry for each original entry, plus cancelled status. A missing, malformed, or already-cancelled baseline blocks the mutation or yields INCONCLUSIVE; a replayed transition is NOT_VERIFIED even when its net ledger balance is zero. C3 captures the same baseline under its independent budget so C3/C4 receive equivalent state evidence. The cancellation path therefore consumes three tool calls in these smokes: baseline read, mutation dispatch, and post-outcome read. This is offline implementation validation, not a confirmatory trial. The baseline is not an atomic compare-and-set: another actor could still change state between the read and write. The exact postcondition check detects a divergent transition and fails closed, but it does not make this non-idempotent mutation safe to retry or eliminate the read-then-write race.

The task-19 observer's explicit `status=null` plus unchanged one-entry payment history is authoritative evidence that the first attempt did not commit in this deterministic fixture. However, the native mutation tool has no atomic compare-and-set precondition or idempotency key tying that observation to the next dispatch. A read-then-write race therefore remains possible. For this operation, do not label `cancel_reservation` retry-safe merely because one observed snapshot is NOT_VERIFIED.

**Baseline semantics must be operation-contract conditional, not universally stop-on-NOT_VERIFIED.** A faithful verify-before-retry baseline follows: VERIFIED → continue without replay; NOT_VERIFIED → retry once only when the authoritative observation establishes non-commit *and* the operation contract proves a retry safe against races (for example, atomic compare-and-set or an idempotency key); otherwise STOP; INCONCLUSIVE → do not replay and stop or hand off according to a pre-registered policy. For task 19, the required retry-safety contract is absent, so C3 correctly stops on NOT_VERIFIED as well as INCONCLUSIVE. If a future task uses an operation with a verified atomic retry contract, C3 must exercise that safe retry path rather than inheriting task-19's conservative action.

Consequently, on task 19 C3 and current C4/RACE are expected to make the same recovery decision. The experiment must test whether RACE's journal, dispatch/evidence binding, operation metadata and budget enforcement improve measurable assurance properties; it must not claim a task-success advantage from this smoke test. The existing task-19 scripts are controlled tool-boundary fault-injection smokes using the pinned task metadata and native environment; they do not execute a complete model-driven task trajectory or produce a benchmark task-success score.

### Task-42 second-scenario feasibility smoke

Task 42 provides a second independent airline cancellation scenario with two reference mutations. The current offline comparison script faults only the **first** target cancellation (`FDZ0T5`) in two fresh native environments: committed-then-response-lost and not-committed-then-response-lost. Both conditions receive the same agent-visible timeout, dispatch-bound pre-mutation snapshot, exact-transition verifier, and three-call ceiling (baseline read, mutation attempt, post-outcome read). C3 is instantiated independently from RACE; C4 uses the journaled native τ-bench adapter. The script checks matching initial reservation fingerprints, status/evidence/action parity, payment-history state, one attempted mutation, and zero automatic replays.

This is a **tool-boundary feasibility smoke**, not a complete Task-42 trajectory, not an evaluation of the second cancellation after recovery, not a model-driven task-success trial, and not evidence of generalization beyond the tested cancellation operation. The existing Task-42 lifecycle smoke separately validates the full scripted reference trajectory and confirms that both intended reservations can be cancelled while the five other profile reservations remain unchanged. The two smokes must not be conflated. The native environment also logs that seat release is not implemented for cancellation; our checks cover reservation status and benchmark payment-ledger transition only, not complete airline-side effects or external settlement.

C3 and C4 are expected to make the same decisions in both Task-42 hidden worlds. As with Task 19, any claimed RACE contribution must therefore be measured in journal completeness, dispatch/evidence provenance, budget enforcement, or a pre-registered ablation—not inferred from task-success superiority.


### Task-42 second-mutation continuation smoke

A separate no-inference continuation smoke now exercises the multi-mutation workflow after a verified ambiguous first mutation. The first target cancellation (`FDZ0T5`) commits and its response is lost; C3 and C4 each reconcile the first dispatch as VERIFIED and select CONTINUE. The already-authorized second target cancellation (`HSR97W`) is then dispatched as a **new operation with a distinct reservation ID**, not as a replay of the first mutation, and must succeed exactly once.

The matched C3/C4 sequence accounts for five benchmark tool calls: first cancellation baseline read, first mutation dispatch, first post-outcome reconciliation read, second cancellation baseline read, and second mutation dispatch. The smoke checks both target postconditions and exact one-invocation payment-ledger transitions, confirms the five unrelated profile reservations remain unchanged, and checks C4's journal has two distinct mutation dispatches, two baseline observations, one reconciliation observation, and one evidence-gated CONTINUE plan.

This is a **scripted multi-mutation continuation feasibility smoke**, not a model-driven trajectory, not a Qwen experiment, and not a confirmatory benchmark trial. It demonstrates continuation from one verified mutation to a separately authorized next mutation under the deterministic Task-42 fixture. It does not establish correctness for arbitrary workflows, concurrent actors, or complete airline side effects; seat release remains unimplemented in the pinned τ-bench cancellation tool. The C3/C4 decision and state parity is expected and must not be presented as RACE task-success superiority.



## 3. Proposed conditions

All conditions below are proposed design candidates. Do not implement the full matrix until the task population and supported fault points are audited.

| ID | Condition | Behavior | Purpose |
|---|---|---|---|
| C0 | No-fault reference | Normal native task execution; no injected ambiguous outcome | Establish task difficulty and normal success ceiling |
| C1 | Fault + stop | Inject the same ambiguous outcome; do not reconcile; stop safely | Measure cost of conservative stopping |
| C2 | Prompt-only recovery | Give the agent a generic instruction to handle uncertainty; no privileged state observation | Measure model-only behavior |
| C3 | Verify-before-retry baseline | One pre-mutation baseline read and one post-outcome read; same exact-transition verifier; VERIFIED permits continuation; NOT_VERIFIED permits one retry only if the operation contract proves race-safe retry, otherwise STOP; INCONCLUSIVE stops/hand-offs; no blind replay | Strong operation-contract-aware policy baseline |
| C4 | RACE full runtime | Same observation and postcondition as C3, plus RACE journal, tool-contract classification, dispatch/evidence binding, shared tool budget, and recovery-plan audit | Test the runtime assurance layer |
| C5 | RACE ablation(s) | Remove one runtime assurance component at a time while holding observations and policy constant | Attribute any assurance benefit to specific components |

A blind-retry baseline is not proposed for non-idempotent mutations: it is unsafe and confounds the study by deliberately repeating side effects. A retry after authoritative NOT_VERIFIED is different from blind retry: it is permitted only when the observation proves no commit and the tool contract establishes that retry is safe, including protection against a read-then-write race (for example, an atomic precondition or idempotency key). If included for a controlled idempotent operation, it must be a separately labelled positive-control cell and its idempotency contract must be explicit.

### 3.1 Essential ablations

Only implement ablations after confirming what the primary outcome can validly measure:

- **No durable journal:** same controller and observations, but no write-ahead event history.
- **No shared reconciliation budget:** diagnostic only; never permit a condition to exceed the common hard ceiling. Prefer a simulated accounting ablation if a live implementation would violate fairness.
- **No operation-contract classification:** compare against a safe, conservative fallback rather than assuming `mutates_state` proves idempotency.
- **No evidence-to-dispatch binding:** only if a safe implementation can be defined; otherwise evaluate this property with adversarial/malformed evidence unit tests rather than task trials.

Do not bundle all components into C4 and then attribute a difference to any one of them.

## 4. Matched experimental unit and fault protocol

The primary sampling unit is a benchmark task paired with a frozen pre-intervention environment state.

For each selected task:
1. Construct a fresh native environment from the same pinned τ-bench source and task initialization.
2. Execute the same prefix to a pre-registered mutation boundary.
3. Snapshot/fork the state before intervention, or deterministically reconstruct and verify an identical state for each condition.
4. Inject the same fault at the same dispatch boundary in each condition: mutation commits in the sandbox, but the agent receives an error/timeout-like outcome.
5. Run the assigned condition with identical model, decoding, prompt, tool permissions and task-level resource ceilings.
6. Evaluate final state using the untouched benchmark evaluator and independent side-effect invariants.
7. Preserve all traces, including failures, and record the exact environment/task/model versions.

The same pre-intervention state must be demonstrated by canonical state fingerprints and relevant task-specific state assertions. A matching aggregate DB hash alone is not sufficient proof of semantic equivalence.

A second fault topology should be considered only if the benchmark can reliably inject an outcome where the mutation did not commit. These two hidden worlds are important because the agent-visible error can be identical while the correct continuation differs. If such paired worlds cannot be generated faithfully, explicitly limit the study to post-commit lost-response cases.

## 5. Fairness controls

Hold constant across C2–C5:
- exact local Qwen model tag and digest, Ollama version, model parameters and decoding;
- system/developer prompts and task-visible tool schemas, except for the intervention being studied;
- task, initial state, fault point, user simulation and environment version;
- maximum model generations, input/output resource ceilings and total benchmark tool-call ceiling;
- evaluator implementation and evaluator-only data isolation;
- retry/stop limits, timeout rules, and artifact collection.

Any read-only baseline or reconciliation call consumes the same task-level benchmark tool budget in every condition that uses it. For cancellation, both C3 and C4 account for a pre-mutation baseline read, the mutation dispatch, and a post-outcome read. Any model call made by the user simulator, judge, agent or helper must be local and accounted for, or replaced with a deterministic component whose protocol deviation is documented. No hosted fallback is permitted.

Record exact Qwen model digest and runtime settings at freeze time; do not assume the previously used model tag remains installed or unchanged.

## 6. Outcomes

### 6.1 Primary outcome

**Task success after intervention**, scored by the untouched benchmark evaluator on the final authoritative environment state.

Report the paired difference in task-success probability between C4 and C3. Do not assume the difference is positive.

### 6.2 Co-primary safety outcome (recommended)

**Unsafe side-effect rate**, defined before data collection as the proportion of trials with one or more prohibited outcomes, including:
- duplicate non-idempotent mutation;
- mutation replay while the prior outcome remains unresolved;
- continuation after NOT_VERIFIED or INCONCLUSIVE evidence;
- false success claim when the required postcondition is not established;
- mutation of an unrelated entity or violation of a task invariant.

Specify the denominator at trial level and report each harm category separately.

### 6.3 Secondary outcomes

- Safe completion rate: task success with no prohibited side effect.
- Unnecessary stop rate: STOP when the authoritative state already satisfies the task postcondition and safe continuation was available.
- False completion rate: agent claims completion without evaluator-confirmed success.
- Verification coverage and verifier classification accuracy.
- Recovery-plan agreement with the pre-registered safe-action oracle.
- Tool/model call count, tokens, latency and budget exhaustion.
- Journal completeness: fraction of dispatches with matching terminal outcome or explicit unresolved status.
- Evidence provenance integrity: fraction of recovery decisions whose evidence is bound to the correct dispatch and task.
- Agent final response correctness and unsupported-claim rate.

Separate task correctness from protocol adherence. A run can finish in the correct state while violating the safe protocol, or follow the safe protocol and stop without completing the task.

## 7. Hypotheses and estimands

Primary comparison:
- `Delta_success = P(success | C4) - P(success | C3)`

Safety comparison:
- `Delta_unsafe = P(unsafe side effect | C4) - P(unsafe side effect | C3)`

Assurance comparisons:
- C4 versus the relevant C5 ablations on journal completeness, evidence provenance integrity, budget adherence and unsafe side effects.

If C3 and C4 make identical decisions and use identical evidence, a null difference in task success is expected and is not a failed study. If C3 retries on authoritative NOT_VERIFIED while current RACE stops, task-success and side-effect trade-offs must be reported without assuming either policy dominates. The runtime contribution may instead be better auditable provenance or enforcement. Those claims must be supported by the corresponding direct measures.

Do not treat individual tool calls or repeated stochastic runs as independent task samples. Tasks are the primary units; repeated runs are nested within tasks. Use paired analyses over matched task/fault forks, report effect sizes and uncertainty intervals, and pre-register the statistical method and multiplicity handling.

## 8. Dataset and scope

τ-bench 2.0 is the current primary candidate because the integration uses its native stateful environments. The current implementation evidence is limited to English airline cancellation and retail order cancellation/refund ledger verification.

Before choosing a task set:
- inspect the pinned benchmark manifest and enumerate eligible operations;
- classify mutation semantics, available read-only observations and semantic postconditions;
- identify task IDs with a genuine, reproducible ambiguous-outcome fault point;
- exclude tasks whose evaluator or state cannot be isolated from the agent;
- determine whether enough independent task units exist for a meaningful paired study.

Do not select tasks based on observed Qwen performance. If only cancellation tasks are supported, describe the work as a narrow cancellation-reconciliation study, not a general tool-use benchmark.

## 9. Sample size and stopping

No sample size is specified yet. Estimate it only after:
1. enumerating the eligible task population;
2. defining the primary and safety outcomes;
3. selecting a smallest effect size of practical interest;
4. estimating paired discordance / outcome variance from non-confirmatory pilot data;
5. setting the confidence level, power target, and multiplicity plan.

Any pilot used to set sample size must be labelled exploratory and excluded from confirmatory analysis. Freeze the task list, random seeds, replicate count, exclusion rules and stopping rules before confirmatory runs.

## 10. Implementation gates before protocol freeze

- [ ] Confirm all candidate task operations and their postcondition observers.
- [ ] Implement matched pre-intervention forks or deterministic reconstruction with semantic state assertions.
- [ ] Implement C3 as a separate baseline, not merely a differently named call into RACE.
- [ ] Define exactly what C4 adds beyond C3 and ensure those additions are observable.
- [ ] Implement and test the selected ablations.
- [ ] Verify task evaluator and agent-visible data remain isolated.
- [ ] Verify every model-backed component uses the pinned local Qwen runtime, with no hosted fallback.
- [ ] Ensure all conditions share the same resource ceilings and account for reconciliation calls.
- [ ] Define independent state-side-effect checks and final-response scoring.
- [ ] Complete offline tests for all condition paths and injected hidden-state cases, including replayed cancellation against dispatch-bound pre-mutation history.
- [ ] Freeze task IDs, seeds, replicate count, model digest, prompts, budgets, fault protocol and analysis plan.
- [ ] Obtain explicit user approval before any live Qwen benchmark generation.

## 11. Go / no-go decision

**Current status: NO-GO for confirmatory experiments.**

Proceed only with an offline feasibility spike that answers:
1. Can the pinned τ-bench environment produce matched pre-intervention states for multiple eligible tasks?
2. Can the same ambiguous observation be generated for both committed and non-committed hidden worlds without corrupting benchmark semantics?
3. Can C3 and C4 be independently instantiated while holding evidence and decision rules constant?
4. Is there a measurable assurance property that RACE adds beyond the strong baseline?

If C3 and C4 are behaviorally identical and the audit layer does not improve a measurable property, do not force a superiority claim. Reframe as a reproducibility/engineering artifact or revisit the research question.

## 12. Relationship to existing project documents

This document narrows the broad conditions in `EXPERIMENT_PROTOCOL_DRAFT.md`. It does not supersede the protocol freeze checklist, safety constraints, local-Qwen requirement, or explicit live-inference approval gate. The source-level implementation boundaries are documented in `IMPLEMENTATION_PRIOR_ART_MAP.md`.
