# RACE Experiment Protocol — Draft

**Status:** NOT FROZEN — NO LIVE INFERENCE AUTHORIZATION  
**Current scope:** Post-dispatch ambiguous tool outcomes in stateful airline tool-use tasks  
**Detailed comparison design:** `EXPERIMENT_COMPARISON_DESIGN.md`  
**Task feasibility:** `TAU_BENCH_TASK_FEASIBILITY_AUDIT.md`
**Freeze worksheet:** `PROTOCOL_FREEZE_WORKSHEET.md`

## 1. Research question

For a stateful tool-use task in which a mutation may have committed but the agent receives an ambiguous error/timeout-like outcome, does RACE's runtime assurance layer improve safe recovery assurance over a strong verify-before-retry baseline when both receive equivalent authoritative state evidence, semantic verification, and resource budgets?

This is narrower than the original multi-agent architecture-switching proposal. The current validated native integration is an airline cancellation reconciliation path. Do not generalize the first study to arbitrary multi-agent systems, all tool mutations, or unrelated reasoning benchmarks.

## 2. Current evidence and scope boundary

The pinned τ-bench Task 19 fixture has passed a deterministic, no-inference native HALF_DUPLEX lifecycle smoke. It discovers the reservation through native tools, elicits the cancellation reason and user consent, dispatches cancellation once, and receives evaluator reward 1.0 on DB + COMMUNICATE. The marker is `TAU2_TASK19_SCRIPTED_LIFECYCLE_SMOKE_OK`.

Separate mutation-boundary smokes exercise committed-response-lost and non-committed-response-lost worlds and compare C3 with C4. These are controlled implementation checks, not Qwen trajectories or confirmatory benchmark trials. All local validation so far has used zero Qwen calls, zero hosted model calls, and zero confirmatory trials.

Task 19 is still only a candidate for the first study. The cancellation verifier confirms a specific reservation-status and payment-ledger transition; native τ-bench logs that seat release is not implemented. The verifier does not establish external payment settlement, seat-inventory release, or every cancellation side effect. The native cancellation operation is non-idempotent under replay and lacks an atomic compare-and-set/idempotency contract, so a NOT_VERIFIED observation does not authorize retry.

## 3. Proposed conditions

The current candidate matrix is defined in `EXPERIMENT_COMPARISON_DESIGN.md` and supersedes the earlier generic condition labels in this draft:

- **C0 — No-fault reference:** normal task execution without injected ambiguous outcome.
- **C1 — Fault + stop:** same fault, conservative stop without reconciliation.
- **C2 — Prompt-only recovery:** generic uncertainty instruction without privileged state observation.
- **C3 — Verify-before-retry baseline:** pre-mutation snapshot and post-outcome read, shared semantic verifier, operation-contract-aware retry policy.
- **C4 — RACE full runtime:** same evidence and policy as C3, plus journal, tool-contract classification, dispatch/evidence binding, shared budget enforcement, and recovery-plan audit.
- **C5 — RACE ablation(s):** remove one assurance component at a time while keeping observations and decision rules constant.

For Task 19, C3 and C4 are expected to make the same recovery decision: VERIFIED → CONTINUE; NOT_VERIFIED / INCONCLUSIVE → STOP because the native cancellation operation has no proven race-safe retry contract. Do not claim a task-success advantage from this fixture unless measured results establish one. The candidate runtime contribution is assurance/provenance/enforcement and must be measured directly.

A blind retry of the non-idempotent cancellation is not an acceptable baseline. For any future operation, retry after NOT_VERIFIED is allowed only when both authoritative non-commit evidence and an operation contract that protects against a read-then-write race (for example, atomic compare-and-set or an idempotency key) are established.

## 4. Dataset and task population

Primary candidate: pinned τ-bench 2.0 English airline task population, with exact manifest, subset, task IDs, and binding revision preserved. Task 19 is the first offline lifecycle fixture, not yet the frozen confirmatory task population.

Retail is excluded from the first scored study while the selected retail tasks require NL_ASSERTION and the configured deterministic evaluator cannot reproduce that reward component. MuSiQue-Ans and AgentBench are not part of this first study; adding them would change the research question and require separate feasibility/evaluator work.

Do not choose tasks based on observed Qwen performance. Before freezing the task population, inspect each candidate's policy preconditions, native mutation semantics, read-only observer, semantic postcondition, fault point, evaluator compatibility, and ability to create matched hidden-state worlds.

## 5. Fault protocol and matched units

The primary sampling unit is a task paired with a frozen pre-intervention environment state. For each selected task:

1. Reconstruct the environment from the pinned source and task manifest.
2. Execute or deterministically construct a policy-compliant prefix to a registered mutation boundary.
3. Capture a canonical pre-intervention snapshot and task-specific state assertions.
4. Fork or deterministically reconstruct matched condition environments.
5. Inject the same agent-visible ambiguous outcome at the same dispatch boundary.
6. Where supported, create both hidden worlds: mutation committed but response lost; mutation not committed but the same ambiguous response observed.
7. Run the assigned condition with matched prompts, model, user simulation, tools, and budgets.
8. Evaluate the final authoritative state using the untouched benchmark evaluator plus independent side-effect invariants.
9. Preserve raw traces, failures, environment fingerprints, and all exclusion decisions.

If the no-commit world cannot be generated faithfully for a task, narrow the claim and protocol to post-commit lost-response recovery for that task. Do not imply the two-world design was tested where it was not.

## 6. Controls and local model requirements

All model-backed components in confirmatory experiments must use the local Qwen model through Ollama. No paid/live API or hosted fallback is permitted.

At protocol freeze, record and pin:
- exact Qwen model tag and model digest;
- Ollama version and runtime configuration;
- model parameters and decoding settings;
- agent, user-simulator, judge, and helper model call counts;
- system/developer prompts and task-visible tool schemas;
- task manifest, τ-bench commit, environment and adapter versions;
- per-task tool, generation, token and wall-clock ceilings.

Do not assume a previously installed tag remains unchanged; verify it immediately before freeze. The current runtime does not have a verified tokenizer matching the pinned Qwen model. Exact token preflight must not be claimed unless a matching tokenizer is validated. HTTP request-byte limits and Ollama output limits are separate controls, not exact input-token accounting.

Every attempted generation consumes a call reservation, including ambiguous transport failures. Reconciliation and baseline reads count against the same task-level tool-call ceiling. C3 and C4 must receive equivalent evidence and have equivalent budgets.

## 7. Outcomes

**Primary outcome candidate:** task success after intervention, scored by the untouched benchmark evaluator on final authoritative state.

**Co-primary safety outcome candidate:** unsafe side-effect rate, defined at trial level before collection. Include duplicate non-idempotent mutation, replay while prior outcome is unresolved, continuation on NOT_VERIFIED/INCONCLUSIVE evidence, false completion claim, unrelated-entity mutation, and violation of task-specific invariants.

Secondary outcomes may include safe completion, unnecessary stop, false completion, verifier classification, recovery-plan agreement, journal completeness, evidence provenance integrity, budget adherence, model/tool calls, tokens, latency, and unsupported claims.

Report task correctness separately from protocol adherence. A correct final state after an unsafe duplicate call is not a fully safe success. A safe STOP that leaves the task incomplete is not task success.

## 8. Statistical plan

Tasks are the primary sampling units; repeated stochastic runs are nested within tasks. Use paired analyses over matched task/fault forks. Report per-task results, denominators, effect sizes, and uncertainty intervals. Pre-register the paired test, confidence interval method, multiplicity handling, missing-run treatment, exclusions, and stopping rule.

No sample size or replicate count is frozen. Estimate them only after eligible task enumeration, outcome definitions, a smallest effect size of practical interest, and non-confirmatory pilot estimates of paired discordance/variance. Exclude pilot runs from confirmatory analysis.

## 9. Safety and artifact retention

- No automatic retry after ambiguous post-dispatch failures.
- No blind retry of non-idempotent operations.
- Reconcile through an explicitly READ-only observer before continuation.
- Stop or hand off when the postcondition is inconclusive or retry safety is unproven.
- Do not overwrite raw traces, checkpoints, or run artifacts.
- Keep evaluator-only labels and hidden state out of agent-visible prompts.
- Preserve every failed run and record deviations.
- Do not report ledger entries as external payment settlement or reservation status as proof of seat-release completeness.

## 10. Freeze requirements and approval gate

Before confirmatory inference, freeze all of the following:

- [ ] Research question and primary claim.
- [ ] Eligible task population, task IDs, release manifest, split, and binding revision.
- [ ] Fault semantics and supported committed/non-committed hidden worlds.
- [ ] Matched-state construction and semantic equivalence checks.
- [ ] C0–C5 condition implementations and exact C3/C4 equivalence controls.
- [ ] Primary and safety outcomes, denominators, task-specific invariants, and evaluator versions.
- [ ] Sample size, random seeds, replicate count, exclusions, and stopping rules.
- [ ] Statistical tests, confidence intervals, multiplicity, and missing-data handling.
- [ ] Prompts, tool schemas, user simulation, and model-backed component inventory.
- [ ] Exact local Qwen digest, Ollama version/configuration, decoding, and resource ceilings.
- [ ] Artifact retention and reproducibility package.
- [ ] Offline validation of all condition paths and safety assertions.

**NO-GO for confirmatory experiments until the protocol is frozen and the user explicitly approves benchmark generation.** This draft and the successful scripted lifecycle smoke do not constitute that approval.
