# RACE Full-Text Literature Comparison

**Review date:** 2026-12-24  
**Branch:** `research/race-self-recovery`  
**Status:** Comparative audit of the closest four works; novelty remains unestablished.

## 1. Executive finding

The current RACE mechanism is not novel as a general approach to ambiguous tool outcomes. The four closest studies already cover:
- postcondition verification and verify-before-retry;
- paired counterfactual hidden commit states and status/idempotency affordances;
- evidence-guided planning over partial execution, dependencies, compensation and unresolved outcomes;
- operational ambiguity, matched interface interventions, runtime/tool-contract responsibility boundaries, and state-based evaluation.

The current RACE implementation's journal, read-only reconciliation, verified CONTINUE/STOP choice and no-blind-retry behavior are useful engineering components. But the present three τ-bench fault-injection smokes are too narrow to support a distinct research contribution against these papers.

**Recommendation:** Do not present RACE as a new general recovery algorithm. Re-scope it as a carefully controlled, reproducible empirical study/benchmark adaptation on native stateful tool-use tasks, *only if* it can answer a question not already answered by the closest studies. A local Qwen/Ollama implementation is a reproducibility constraint, not novelty by itself.

## 2. Access and evidence note

Full paper text was available and reviewed for:
1. Mansoor, Phadke & Rana, *Verified Tool Calls Improve LLM Agent Reliability Under Non-Atomic Failures*.
2. Zhu et al., *Evidence-Guided Recovery for AI Agents with Ambiguous Tool Outcomes and Partial Execution*.
3. Wang, *Safe Continuation in LLM Agents: Runtime and Tool-Contract Boundaries*.

For Sun, *Did It Happen?*, the Research Square/Sciety abstract and a substantial public full-text excerpt were available, including its benchmark design, conditions, scoring, results and limitations. The publisher-hosted full article endpoint was not accessible in this review session. The comparison below therefore labels that review as substantial partial full-text inspection, not complete publisher-PDF verification.

All five are recent preprints/working papers or early-stage research; publication/peer-review status and versions must be checked again before submission. This is a focused review, not a systematic review.

## 3. Side-by-side method comparison

The table compares the four closest mechanism-level studies. Im (2026) is included separately in Section 4.5 because its principal overlap with RACE is benchmark/evaluation methodology and pre-commit gates, rather than post-dispatch ambiguous-outcome recovery.

| Dimension | Verified Tool Calls (2026) | Did It Happen? (2026) | Evidence-Guided Recovery (2026) | Safe Continuation (2026) | Current RACE |
|---|---|---|---|---|---|
| Core problem | Non-atomic tool calls | Hidden commit state after timeout | Ambiguous outcomes plus partially completed workflows | Safe continuation when hidden histories require different actions | Runtime self-recovery after execution failures |
| Main mechanism | Wrapper; postcondition verifier; verify-before-retry; idempotency key | Counterfactual paired hidden worlds; status query vs stable idempotency affordance | Evidence acquisition, waiting, retry under provider contract, compensation, handoff, planning | Runtime/tool-contract interventions; state distinction or continuation stabilization | Execution journal, diagnosis/recovery plan, read-only reconciliation, CONTINUE/STOP |
| Evidence/state model | Ground-truth external state and TRUE/FALSE/UNKNOWN verifier | Two hidden commit worlds share the same visible timeout; status can distinguish | All states compatible with public evidence; private effect history isolated from agent | Formal observation mapping from histories; safe-action sets; authoritative state and append-only trace | Journal and observed tool state; current smoke tests verify postconditions |
| Failure coverage | Timeout after dispatch, delayed visibility, partial success, stale conflicts | Commit vs no-commit; create-once, ordered-transition, reserve-then-link | Partial batches, in-flight effects, dependencies, key expiry, compensation, deadlines, handoff | Capability exposure, interruption, process-local state loss, stale state, permission drift, uncertain commit, false terminal belief | Current native examples: ambiguous airline cancellation; inconclusive cancellation; retail cancel/refund |
| Recovery action | Verify; stop if true; retry on false; wait/continue if unknown; idempotency | Prompt-only, status query, stable-key retry contract | Plan evidence, wait, continue independent work, safe retry, compensate, handoff | Resume, durable state, effect identity/idempotency, version/authority guard, verify, abort | Continue or stop after reconciliation; mutation replay prevented |
| Baselines | Retry-only, verification-only, verify-before-retry | Prompt advice, status query, stable idempotency | Immediate stop, verify-wait rules, capability rules, greedy selection, joint planning; model advice vs evidence prompting | Matched interface interventions with deterministic and adaptive controllers; negative controls | Not yet run as a comparative benchmark; protocol draft lists no-recovery/fixed retry/fixed rollback/state-aware |
| Evaluation | Simulated tool environment; two workflow templates; task success and duplicate effects | 81 templates; 3 state topologies; 756 pairs main cell; exact simulator-state scoring | 37 finite assignments plus 58 paired model-assignment units; independent replay | Matched tasks/faults/controllers/budgets; multiple model/workload cells; backend state and trace scoring; public failure reports and live GitHub replication | τ-bench native smoke tests only; no confirmatory model trials |
| Model/runtime | Framework wrapper evaluated in simulated environment | Hosted Qwen-plus main serving cell plus replications | Two local model bundles for model-facing advice; known-model planning | Three API-backed model families plus deterministic controllers | Intended local Ollama Qwen only |
| Main overlap with RACE | Direct overlap with verifier, unknown state and safe retry prevention | Direct overlap with ambiguous mutation and state reconciliation | Direct overlap with partial workflow progress and evidence-based safe continuation | Direct overlap with execution-state-aware recovery and runtime architecture | RACE must differentiate at task scope, mechanism, benchmark, or estimand—not terminology |

## 4. Detailed findings

### 4.1 Verified Tool Calls

This paper already formalizes non-atomic tool outcomes and explicitly proposes:
- postcondition verification;
- a three-valued verifier: TRUE, FALSE, UNKNOWN;
- read-only direct state reads or polling;
- verify-before-retry;
- idempotency keys;
- timeout-after-dispatch, delayed visibility, partial success and stale-conflict injection.

Its algorithm returns success when the postcondition is true, retries only when false, and continues waiting when unknown. It compares retry-only, verification-only and verify-before-retry, and evaluates task state and duplicate side effects.

**Implication:** RACE's read-only reconciliation and no-blind-retry principle are already covered. RACE's inconclusive STOP policy is not enough to differentiate if it is simply a conservative treatment of UNKNOWN. The baseline comparison must include a faithful implementation of this paper's strongest verify-before-retry policy, not just naive retry.

Primary source: https://arxiv.org/abs/2608.02645

### 4.2 Did It Happen?

This paper directly studies the same fundamental ambiguity: the same timeout observation can conceal either a non-executed action or a committed action whose response was lost. It pairs these hidden worlds and measures exact state correctness. It separates prompt-only recovery from a status-query affordance and a stable-idempotency contract. Its benchmark has 81 software-engineering templates and three state topologies; its evaluator checks simulator state rather than trusting the final natural-language claim.

Its most important conceptual result is that information availability and correct use of information are separate. The status query can reveal state in principle, but the agent may still select the wrong next action. A stable idempotency contract can make retry safe by construction.

**Implication:** A RACE study that only compares blind retry with read-only reconciliation repeats the central experimental contrast. Any new benchmark must differ materially in task environment, workflow-level dependencies, policy/evaluator contract, model/runtime setting, or research question. Simply using τ-bench and local Qwen is a possible replication/transfer study, not automatically a new algorithm.

Primary source: https://doi.org/10.21203/rs.3.rs-10730245/v1  
Public full-text excerpt: https://www.researchgate.net/publication/412750365_Did_It_Happen_Counterfactual_Evaluation_of_LLM_Agent_Recovery_from_Ambiguous_Tool_Outcomes

### 4.3 Evidence-Guided Recovery

This paper extends beyond a single uncertain mutation. It models a dependency graph of approved obligations, provider capabilities, public evidence, residual in-flight effects and partial execution. It distinguishes a correct current snapshot from a terminal certificate that remains safe over accepted future effect tails. Recovery can include evidence acquisition, waiting, safe retry under a valid key, continuing independent obligations, compensation and handoff.

It also separates deterministic policy behavior from model-facing advice and explicitly avoids claiming arbitrary exactly-once behavior for third-party services.

**Implication:** RACE cannot claim novelty merely by moving from one action to a multi-step workflow, or by using a journal and recovery plan. A distinct RACE claim would need to specify a materially different state/evidence representation or decision problem, and compare against the evidence-guided/capability-rule family where reproducible.

Primary source: https://arxiv.org/abs/2610.41453  
Full text reviewed: https://arxiv.cnoctave.top/pdf/2610.41453

### 4.4 Safe Continuation

This paper is especially important because it directly addresses the broad framing of runtime recovery. It defines operational ambiguity as two histories that induce the same agent-visible observation but require incompatible safe continuations. It distinguishes:
- **state distinction:** expose evidence that separates histories;
- **continuation stabilization:** change the operational contract so a common continuation is safe across histories.

It separates model policy, agent runtime, tool contract and external world. Its controlled experiments hold task, initial state, backend operation, fault, controller, model and budget fixed while changing only the relevant interface semantics. It uses append-only traces and authoritative backend state, and includes negative controls to establish mechanism-by-fault specificity.

It explicitly cites Verified Tool Calls as related work and positions its contribution beyond the observation that verification/idempotency help.

**Implication:** RACE's broad title/research question—execution-state-aware detection, diagnosis and recovery orchestration—is too broad and overlaps this paper. A stronger RACE contribution must identify a narrower failure mechanism or evaluation estimand not covered by its operational-ambiguity framework. Matched-state interventions and negative controls are now essential expectations, not optional sophistication.

Primary source: https://arxiv.org/abs/2612.02524  
Full text reviewed: https://arxiv.org/pdf/2612.02524

## 5. What RACE can and cannot claim today

### Not defensible as novelty claims

RACE should not claim to be first to:
- detect or recover from ambiguous tool outcomes;
- verify postconditions before retrying;
- use read-only reconciliation or a three-valued evidence result;
- prevent duplicate effects through idempotency or mutation retry suppression;
- inject faults into agent workflows;
- use execution traces or journals to diagnose failures;
- evaluate safe continuation using authoritative backend state.

### What RACE has actually demonstrated

The implementation has a tested native τ-bench adapter and controlled smoke tests:
- airline cancellation response loss followed by successful state reconciliation;
- airline cancellation with inconclusive observation and fail-closed STOP;
- retail cancellation/refund record reconciliation.

The full unit test suite passed 110 tests at the validated baseline. The native smoke scenarios are software integration tests with scripted behavior; they are not Qwen inference trials or benchmark results. The retail refund check establishes the benchmark ledger state, not external payment settlement.

### Potential empirical contribution (not yet established)

A possible paper direction is a **reproducible local-model transfer/evaluation of recovery policies on native stateful tool-use benchmark tasks**, with:
- matched forks from identical task/environment pre-states;
- controlled faults after dispatch and at intermediate workflow stages;
- a faithful verify-before-retry baseline;
- fixed retry, verification-only, stop, and RACE policies;
- authoritative τ-bench state evaluation;
- local Qwen model digest and inference configuration recorded;
- explicit comparison of task success, duplicate side effects, unsafe continuation, unnecessary stop, false completion, evidence quality and resource use.

This would be a replication/transfer and benchmark-adaptation contribution unless the study identifies and tests a new mechanism or previously unmeasured failure class. Local-only execution improves reproducibility and cost control but is not itself a scientific novelty claim.

## 6. Decision gate: narrow before building further

Before any new implementation or benchmark generation, answer these in order:

1. **What exact unit is RACE recovering?** One tool invocation, a multi-step business workflow, or a multi-agent execution with handoffs? Do not mix these without separate hypotheses.
2. **What state does RACE preserve that the closest work does not?** Identify concrete fields and provenance, not labels such as “execution-aware.”
3. **What policy decision is uniquely enabled by that state?** Specify an action that competing baselines cannot make, or an improved decision measured under matched observations.
4. **What is the fair strongest baseline?** At minimum implement verify-before-retry with TRUE/FALSE/UNKNOWN, and a stable-idempotency positive control where the environment supports it.
5. **What is the causal estimand?** Use matched task/pre-state/fault forks and separate model policy effects from runtime/tool-contract guarantees.
6. **What is the target contribution?** New mechanism, new benchmark/evaluation, or empirical transfer/replication. State one primary contribution and label the rest as supporting engineering.

## 7. Recommended immediate decision

**Do not add more recovery features yet.** First inspect the current RACE code against the five related works and map each existing mechanism to its closest prior-art counterpart. Then decide whether a focused τ-bench local-Qwen comparative evaluation is worthwhile as a replication/transfer study, or whether the research question needs a more substantial pivot.

No confirmatory inference is authorized by this review. Preserve the current tested baseline and do not freeze or run the experimental protocol until the research question, comparison methods, benchmark, sample size, seeds, model digest, resource limits, evaluators and stop rules have been agreed.

## References

1. Mansoor, I. K., Phadke, A., & Rana, P. (2026). *Verified Tool Calls Improve LLM Agent Reliability Under Non-Atomic Failures*. arXiv:2608.02645. https://arxiv.org/abs/2608.02645
2. Sun, S. (2026). *Did It Happen? Counterfactual Evaluation of LLM Agent Recovery from Ambiguous Tool Outcomes*. Research Square. https://doi.org/10.21203/rs.3.rs-10730245/v1
3. Zhu, G., Chen, X., Wang, Z., & Wang, C. (2026). *Evidence-Guided Recovery for AI Agents with Ambiguous Tool Outcomes and Partial Execution*. arXiv:2610.41453. https://arxiv.org/abs/2610.41453
4. Wang, Z. (2026). *Safe Continuation in LLM Agents: Runtime and Tool-Contract Boundaries*. arXiv:2612.02524. https://arxiv.org/abs/2612.02524
