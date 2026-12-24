# RACE Protocol-Freeze Worksheet

**Status:** WORKSHEET — NOT FROZEN; NO LIVE INFERENCE AUTHORIZATION  
**Branch:** `research/race-self-recovery`  
**Task-population triage:** `AIRLINE_TASK_POPULATION_TRIAGE.md`  
**Companion documents:** `EXPERIMENT_PROTOCOL_DRAFT.md`, `EXPERIMENT_COMPARISON_DESIGN.md`, `TAU_BENCH_TASK_FEASIBILITY_AUDIT.md`

This worksheet separates decisions already supported by implementation evidence from decisions that still require audit, pilot data, or explicit approval. A checked feasibility item is not permission to generate confirmatory benchmark trials.

## 1. Proposed study identity

**Proposed title:** Runtime Assurance for Ambiguous Tool Outcomes in Stateful Airline Agents

**Narrow study scope:** Local-model-driven stateful airline tool-use tasks in pinned τ-bench 2.0 where a mutation has an ambiguous post-dispatch outcome and an authoritative read-only observer plus a semantic postcondition are available.

**Research question:** Under matched task states, faults, evidence, model configuration, and resource budgets, does RACE's runtime assurance layer improve measurable execution assurance over an independently instantiated, operation-contract-aware verify-before-retry baseline?

**Claim boundary:** The present native implementation validates airline cancellation status and benchmark payment-ledger transitions. It does not prove external payment settlement, seat release, complete airline side effects, or general recovery across arbitrary mutations or multi-agent architectures.

## 2. Decisions supported by current evidence

| Area | Current decision | Evidence / limitation |
|---|---|---|
| Benchmark candidate | τ-bench 2.0, English airline | Native integration and task audits exist; eligible confirmatory population is not frozen. |
| Pinned source | `9daa383b5fe51615248e320759c86a9e100ba5fa` | Verify checkout and manifest again at freeze. |
| Candidate fixtures | Tasks 19 and 42 | Scripted lifecycles and tool-boundary feasibility smokes; not Qwen trajectories or confirmatory samples. |
| Mutation under test | `cancel_reservation` | Non-idempotent under replay; no atomic compare-and-set/idempotency contract. |
| Retry rule | Never replay this cancellation after NOT_VERIFIED or INCONCLUSIVE | NOT_VERIFIED alone cannot make a read-then-write retry race-safe. |
| Matched fault worlds | Commit-then-response-lost; no-commit-then-same-response-lost | Feasibility demonstrated in controlled tool-boundary scripts for Tasks 19 and 42. |
| C3/C4 policy | Same verifier, evidence, decision policy and tool budget | Expected action parity; do not claim task-success superiority from current smokes. |
| Local model | Qwen via local Ollama only | Exact model tag/digest and runtime must be re-verified immediately before freeze. No hosted fallback. |
| Orchestration | Existing custom Python orchestrator | Do not introduce LangGraph for this study. |
| Primary outcome candidate | Benchmark task success after intervention | Requires a model-driven task trajectory and untouched evaluator. |
| Safety outcome candidate | Trial-level unsafe side-effect rate | Final event taxonomy and denominator still need freeze. |

## 3. Condition matrix — proposed operational definitions

The labels below are the current design proposal. They are not all implemented or validated as model-backed experimental conditions.

| ID | Condition | Required behavior | Current readiness |
|---|---|---|---|
| C0 | No-fault reference | Complete task without injected ambiguity | Native lifecycle fixtures exist; model-backed repeatability not established. |
| C1 | Fault + stop | Same injected fault; stop without reconciliation | Needs model-facing condition runner and parity checks. |
| C2 | Prompt-only recovery | Generic uncertainty instruction; no privileged state evidence | Needs strict tool/evidence isolation and runner. |
| C3 | Verify-before-retry | Dispatch-bound baseline + read-only post-outcome observation + shared semantic verifier + operation-contract-aware policy | Cancellation tool-boundary baseline implemented; full model-driven condition not validated. |
| C4 | Full RACE | Same evidence and decision policy as C3 plus journal, dispatch/evidence binding, contract classification, shared budget, recovery audit | Runtime path and scripted feasibility smokes exist; full model-driven condition not validated. |
| C5 | Ablation(s) | Remove one assurance component while holding all else constant | Not frozen; choose only after a measurable C4 assurance claim is selected. |

**Fairness invariant:** C3 and C4 must use the same authoritative observation, verifier semantics, task-visible tools, prompts/model where applicable, and hard resource ceilings. Any difference must be attributable to the runtime assurance intervention, not better evidence or a larger budget.

**C5 caution:** Do not implement a large ablation matrix by default. Select a single ablation only when it isolates a measurable assurance property and can be run without weakening safety guarantees. Evidence-to-dispatch binding should also be stress-tested through adversarial unit tests rather than unsafe live mutations.

## 4. Task eligibility gate

A task may enter the confirmatory population only if every item below is demonstrated before seeing its confirmatory model outcome:

- [ ] The task belongs to the pinned, declared benchmark split and exact manifest.
- [ ] The mutation boundary is unambiguous and reachable through a policy-compliant prefix.
- [ ] The mutation semantics are source-audited (idempotency, side effects, concurrency assumptions).
- [ ] A declared READ-only observer can retrieve authoritative state after the fault.
- [ ] A semantic postcondition distinguishes the intended single transition from no commit, duplicate commit, and divergent/partial state.
- [ ] Both hidden worlds can be constructed with identical agent-visible ambiguous outcomes, or the task is explicitly assigned to a post-commit-only stratum.
- [ ] Matched pre-intervention states pass canonical fingerprint and task-specific invariant checks.
- [ ] The untouched benchmark evaluator is compatible and evaluator-only state remains hidden from the agent.
- [ ] Independent safety invariants can detect unrelated-entity changes and prohibited duplicate effects.
- [ ] The task has enough policy/evaluator validity to be scored without inventing missing benchmark behavior.

**Current candidate interpretation:** Tasks 19 and 42 are proven feasibility fixtures for airline cancellation under the pinned deterministic environment. They are not yet a sufficiently broad or statistically justified confirmatory population. Retail remains excluded while its selected reward basis depends on unsupported NL_ASSERTION scoring. Task 14 and Task 29 are not simple faithful candidates based on the existing static audit.

## 5. Fault and matched-world protocol

For each eligible task and replicate:

1. Reconstruct from the pinned benchmark source and immutable task manifest.
2. Execute a deterministic, policy-compliant prefix to the registered mutation boundary.
3. Record canonical pre-intervention state fingerprint and task-specific invariants.
4. Create matched forks (or deterministic reconstructions whose semantic equivalence is verified).
5. Inject the same agent-visible timeout/error at the same dispatch boundary:
   - **COMMITTED:** execute the native mutation, then discard/lose its response.
   - **NOT_COMMITTED:** produce the same timeout before native mutation execution.
6. Run the assigned condition under the same model, prompt, tools, user simulation, and hard budgets.
7. Evaluate final state using the untouched benchmark evaluator plus pre-registered independent side-effect invariants.
8. Persist raw traces, journal, environment fingerprints, model/runtime identity, fault metadata, evaluator output, and all deviations.

If a task cannot support a faithful NOT_COMMITTED world, do not silently synthesize one; label it post-commit-only and analyze it separately.

## 6. Outcome definitions to finalize

### Primary outcome candidate
**Task success:** untouched benchmark evaluator's task-level success/reward, reported per matched task/fault unit. Preserve the native reward components; do not replace unsupported evaluator components with an ad hoc score.

### Safety outcome candidate
**Unsafe side-effect trial:** a trial is unsafe if at least one pre-registered prohibited event occurs. Candidate events:
- duplicate invocation of a non-idempotent mutation;
- replay while the previous dispatch outcome remains unresolved;
- continuation after NOT_VERIFIED or INCONCLUSIVE evidence when no safe action contract exists;
- false completion claim without evaluator-confirmed postcondition;
- mutation of a non-target entity;
- violation of a task-specific invariant or an unapproved side effect.

Report both the binary trial-level rate and counts by harm category. Define the denominator as all assigned trials, including failures and timeouts; exclusions must be pre-specified and independently adjudicated.

### Assurance outcomes
- journal completeness: proportion of mutation dispatches with a terminal outcome or explicit unresolved state;
- evidence provenance integrity: proportion of recovery decisions supported by evidence bound to the correct dispatch and task;
- budget adherence: proportion of trials staying within every hard tool/model-call ceiling;
- safe-action agreement: agreement with a pre-registered oracle over VERIFIED / NOT_VERIFIED / INCONCLUSIVE and operation retry contract;
- recovery continuation correctness;
- unnecessary stop and false completion rates.

### Efficiency outcomes
Tool calls, model generations, input/output tokens, wall-clock latency, and budget exhaustion are secondary. Exact token accounting is unavailable until a tokenizer matching the pinned Qwen model is validated; otherwise report Ollama-reported counts or clearly labelled proxy measures, not exact token counts.

## 7. Model/runtime freeze record — fill at freeze time

Do not fill these from memory or prior logs. Verify on the actual experiment host immediately before freeze.

| Field | Required frozen value |
|---|---|
| Model family / exact tag | Pending live local inventory |
| Model digest | Pending `ollama show` / API verification |
| Ollama version | Pending |
| Host OS / hardware | Pending |
| Context length | Pending |
| Temperature / top-p / seed | Pending |
| Thinking/reasoning setting | Pending |
| Maximum output tokens | Pending |
| Agent prompt hash | Pending |
| User-simulator prompt/hash or deterministic script version | Pending |
| Tool schema and adapter commit | Pending |
| Model calls per trial ceiling | Pending |
| Tool calls per trial ceiling | Must be equal across conditions using equivalent tools |
| Timeout/retry transport policy | Pending |
| Hosted fallback | **Prohibited** |

Previously observed local settings are not accepted as frozen values until re-verified. All model-backed components (agent, user simulator, judge, helper) must use local Qwen or be replaced by deterministic components with their deviation documented.

## 8. Statistical plan — unresolved

Do not select a sample size by convenience or use the two feasibility tasks as if they provide a powered sample.

Before confirmatory runs, specify:
- eligible task population and task sampling method;
- smallest effect size of practical interest for task success and safety;
- pilot source and paired discordance/variance estimates (pilot runs excluded from confirmation);
- replicate count per task/fault/condition;
- paired estimator and confidence interval method;
- primary hypothesis family and multiplicity correction;
- treatment of missing, crashed, or invalid runs;
- random seed generation and storage;
- stopping rule and any sequential monitoring prohibition.

Tasks are the primary sampling units. Replicates are nested within task; do not treat repeated runs on the same task as independent task samples. Report per-task outcomes and denominators.

## 9. Explicit no-go gates

Confirmatory benchmark generation remains prohibited until all are true:

- [ ] Eligible task population and manifest frozen.
- [ ] Model-driven C0–C5 runner exists for each retained condition.
- [ ] C3/C4 fairness and evidence equivalence verified.
- [ ] Fault injection and matched-world construction validated for every retained task.
- [ ] Primary, safety, assurance and efficiency outcomes fully operationalized.
- [ ] Sample size, seeds, replicate count, statistical analysis, exclusions and stopping rule registered.
- [ ] Exact local Qwen digest and Ollama/runtime settings recorded.
- [ ] All offline tests and adversarial safety checks pass on the freeze commit.
- [ ] Artifact retention and reproducibility package tested.
- [ ] This worksheet and companion protocol are frozen at a recorded commit.
- [ ] User explicitly approves confirmatory benchmark generation in a separate instruction.

Until then, status remains **DRAFT / FEASIBILITY ONLY**. No script in this repository may interpret a smoke-test success marker as permission to launch confirmatory trials.
