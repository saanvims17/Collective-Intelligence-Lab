# Beyond Restarting: A Causal Evaluation of Runtime Architecture Switching in LLM Agents

**Manuscript status:** Working draft; no confirmatory results.  
**Version date:** 2026-12-31.

> **Evidence note.** This draft develops the research framing and protocol. The Protocol 1.3 technical feasibility attempt halted incomplete. The 24-task methodological pilot and confirmatory experiment have not been run. Results and efficacy claims are therefore intentionally absent.

## Abstract (provisional)

Large language model (LLM) agents are increasingly organized as multi-agent workflows, and recent systems can alter their collaboration structures during execution. Yet an observed improvement after changing an agent architecture does not by itself identify the effect of the architecture change: it may also reflect executor replacement, state handoff, a different context, additional calls, or resource variation. We formulate a checkpoint-controlled causal evaluation of switching an ongoing single-agent execution to a parallel multi-agent architecture. The design distinguishes four conditions: continuation of the original executor, restart from the original task, fresh single-agent resumption from an observable checkpoint, and switching to three parallel replicas followed by centralized aggregation. The primary estimand is the marginal difference in final correctness between the switched architecture and fresh single-agent checkpoint resumption. The proposed controls match the task, evidence, checkpoint, model configuration, aggregate token ceilings, and model-call opportunities while recording actual usage and latency. A preliminary local technical feasibility attempt was halted after four successful generations when a subsequent request exceeded a calibrated serialized-byte threshold; it produced no complete condition comparison or benchmark evaluation. Accordingly, this manuscript contributes a causal design and an auditable engineering protocol, not evidence that runtime switching improves task correctness. A methodological pilot and confirmatory study remain necessary.

**Keywords:** LLM agents; runtime architecture switching; multi-agent systems; checkpointing; causal evaluation; reliability; state transfer; aggregation.

## 1. Introduction

LLM-based agents are increasingly deployed as extended execution processes rather than single prompt-response functions. An agent may accumulate a partial answer, consult evidence, make intermediate decisions, and revise its observable state across multiple calls. When execution stalls or uncertainty emerges, a system designer has several possible responses: continue the same executor, restart from the original task, resume a fresh executor from saved state, or replace the single-agent execution with a multi-agent architecture.

The last option is attractive because parallel agents may produce complementary evidence interpretations or expose an error that one executor would retain. It is also risky. Replicas can share model biases, propagate unsupported claims, or produce outputs that an aggregator combines incorrectly. Parallel execution adds coordination and resource overhead. State transfer can omit information that was available to the original executor, while a fresh executor may behave differently simply because its context and execution history have changed.

These alternatives make a simple single-agent-versus-multi-agent comparison insufficient for a claim about runtime switching. A fresh multi-agent system started at task initialization does not estimate the effect of replacing an ongoing single-agent execution at a particular intervention point. Likewise, comparing a switched multi-agent execution with a continued single agent confounds the architecture change with executor replacement and state restoration.

This study therefore asks:

**Does switching an ongoing single-agent LLM execution to a parallel multi-agent architecture improve final task correctness beyond the effect of fresh single-agent checkpoint resumption?**

The central design choice is to create one immutable observable checkpoint and branch multiple execution procedures from it. The primary comparison is between (i) a fresh single-agent executor that receives the checkpoint and continues from its observable state, and (ii) a three-replica parallel architecture that receives equivalent checkpoint copies and uses centralized aggregation. Two additional baselines characterize operational alternatives: continuation of the original executor instance and restart from the original task and fixed evidence.

The design targets a narrow causal contrast. The multi-agent condition is a complete architecture package consisting of three identically configured parallel replicas and one aggregator. It does not separately identify the effects of parallelism, replica count, or aggregation. These components would require separate ablations. Nor does the design assume that parallel replicas are role-specialized or that their outputs are diverse; disagreement, evidence overlap, and correlated errors are measured outcomes.

The proposed contributions are:

1. **A checkpoint-controlled causal design** for evaluating a mid-execution transition, distinguishing original-executor continuation, fresh-task restart, single-agent checkpoint resumption, and a parallel-replica-plus-aggregator switch.
2. **A clearly scoped primary estimand** comparing the complete switching package with fresh single-agent checkpoint resumption from the same immutable observable state.
3. **A resource-accounted execution protocol** that matches aggregate post-checkpoint input/output ceilings and model-call opportunities across the primary arms while reporting actual usage and latency.
4. **A mechanism-oriented measurement plan** for error dependence, evidence overlap, disagreement, aggregation corrections, and aggregation-induced harm.
5. **An explicit feasibility and validity record** that separates implementation evidence from benchmark outcomes and does not infer efficacy from an incomplete pilot.

The paper does not claim that runtime topology adaptation, causal intervention evaluation, same-state branching, rescue/harm analysis, error propagation, or state handoff are new in isolation. Those themes have substantial related work. The candidate contribution lies in the particular checkpoint-based architecture-switch contrast and the operational controls used to study it.

## 2. Related Work

### 2.1 Runtime adaptation of multi-agent organization

Recent work demonstrates that agent collaboration structures can change during inference. ATM describes runtime restructuring of an overloaded agent into specialized subagents, with state routing and safety invariants [1]. MANTA adapts agent roles, communication links, execution order, information visibility, and validation pathways during execution [2]. These systems make it untenable to claim that converting or restructuring an agent team at runtime is itself a new idea.

The present study differs in its evaluation target. Rather than proposing a runtime topology optimizer, it asks for the causal effect of one prespecified mid-execution transition relative to a same-checkpoint single-agent control. The study evaluates the entire parallel-replica-and-aggregation package and does not claim to optimize the transition policy.

### 2.2 Causal evaluation of interventions in agent trajectories

Causal evaluation of agent interventions is also an established direction. *When Harnesses Lose the Signal* frames recovery as a causal decision problem by comparing continuation and recovery from the same execution state, and explicitly separates rescue from harm [3]. *Knowing When to Intervene* studies randomized interventions in agent trajectories and state-dependent intervention effects [4]. VoS constructs counterfactual continuations to estimate the value of steering and uses a harm budget to avoid disrupting successful trajectories [5].

These works establish that interventions must be assessed by their effect on downstream outcomes, not simply by whether a monitor predicts failure. Our focus is narrower: the treatment is a runtime architecture transition, and the control is a fresh single-agent executor receiving the same observable checkpoint. A full-paper comparison is still required before treating this as an established literature gap.

### 2.3 Controlled evaluation of single-agent and multi-agent workflows

BenchAgent evaluates single-agent, fixed multi-agent, and evolving multi-agent workflows under a normalized execution and logging protocol [6]. Its results caution against assuming that adding agents improves accuracy or cost. The present design shares the emphasis on protocol alignment but asks a different question: what is the incremental effect of replacing an ongoing single-agent execution at a predefined checkpoint, after controlling for fresh single-agent state restoration?

Preregistered work on multi-agent handoffs examines how information visibility, handoff format, and merger behavior affect workflow outcomes [7]. This reinforces the importance of specifying exactly what information each branch receives and what the aggregator can observe. Here, all primary branches receive the same immutable task/evidence checkpoint; D replicas remain isolated until the aggregation stage.

### 2.4 Runtime repair, orchestration optimization, and error propagation

ARIA studies learned inspection and amendment of ongoing multi-agent executions, including replacement continuations [8]. LEMON uses counterfactual edits to orchestration specifications to improve orchestration-level learning [9]. Work on correlated ensemble errors further motivates measuring dependence rather than treating the three D replicas as independent votes [10].

The proposed experiment does not introduce a new learned repair or orchestration algorithm. It uses a fixed, auditable intervention to evaluate whether the D architecture package changes task correctness relative to C, then measures selected post-treatment mechanisms. Mechanism correlations will not be interpreted as causal mediation.

### 2.5 Research gap and scope

The papers examined establish runtime topology adaptation, intervention-value estimation, state handoff, orchestration optimization, and multi-agent workflow comparison. The candidate gap is the controlled causal evaluation of a specific mid-execution architecture switch against fresh single-agent checkpoint resumption, with explicit continuation and restart baselines. This is a gap in the work reviewed so far, not a field-wide novelty claim. Full methods-section comparisons and broader search are required before submission.

## 3. Problem Formulation

Let T_i denote benchmark task i, including its fixed task objective and agent-visible evidence package. A prespecified initial C1 execution procedure produces an observable checkpoint K_i at a fixed intervention point. Checkpoint generation must not depend on gold-answer correctness or subsequent outcomes.

For an eligible task/checkpoint, let Y_Ci denote final correctness under fresh single-agent checkpoint resumption and Y_Di denote final correctness under the parallel-replica-plus-aggregator switch. The primary estimand is the marginal risk difference:

\[
\tau = \mathbb{E}[Y_D(K)-Y_C(K)].
\]

The expectation is over the prespecified task population, checkpoint-generation procedure, and execution conditions. The target population is initially limited to checkpoints successfully generated from the selected benchmark, model, checkpoint procedure, and fixed initial execution policy.

The estimand identifies the effect of the complete D architecture package relative to C. It does not separately identify parallelism, number of replicas, or aggregation.

### 3.1 Four execution conditions

- **A — Continue:** the original C1 executor instance continues with its existing execution history. Its state must not be reset, truncated, compacted, or reconstructed.
- **B — Restart:** a fresh C1 executor starts from the original task and fixed evidence package, without the checkpoint.
- **C — Resume:** a fresh C1 executor receives the immutable observable checkpoint and continues using only the latest validated observable state.
- **D — Switch:** three independent, identically configured C1 replicas receive identical copies of the checkpoint. They run in parallel and do not exchange intermediate results. A centralized aggregator then evaluates their structured outputs against the permitted task/evidence context.

D agents are parallel replicas rather than role-specialized agents. Diversity, disagreement, and error dependence are not guaranteed by construction.

The primary contrast is D versus C. A and B are secondary operational baselines. A versus C characterizes original-executor continuity versus fresh state restoration; B versus C characterizes restarting from the task versus resuming from state. Neither replaces the primary estimand.

### 3.2 Observable checkpoint

The checkpoint is a validated, hash-verifiable state capsule containing the task and success criteria, fixed evidence and source identifiers, completed steps, provisional answer, supporting evidence references, uncertainties, assumptions, remaining work, relevant observable interaction history, and model/prompt/resource metadata. Hidden chain-of-thought is neither requested nor transferred. Ground truth and evaluator-only labels remain separate from all agent contexts.

For the proposed C/D execution mode, every request is reconstructed from the original task and the latest validated observable ExecutionState. Continuity is therefore defined by the observable checkpoint contract, not by an accumulated raw assistant transcript. A retains its original stateful history. This distinction must be stated explicitly in the protocol and paper.

## 4. Experimental Design

### 4.1 Checkpoint branching

For each eligible task:
1. Load the task and agent-visible evidence.
2. Run the fixed initial C1 checkpoint-generation procedure.
3. Persist and hash-verify the checkpoint.
4. Create isolated execution contexts for A, B, C, and D.
5. Execute condition blocks in the preregistered per-task order.
6. Persist condition outputs, request attempts, usage, latency, failures, and schedule provenance.

The same immutable checkpoint is supplied to C and each D replica. B receives the original task rather than checkpoint state. A continues the exact original executor instance.

### 4.2 Execution-order randomization

The preparation branch implements deterministic task-specific SHA-256 ranking of A, B, C, and D using a separate execution-order seed and task ID. The derivation version, seed, scheduled order, and actual order are persisted. D is one indivisible condition block: three parallel replicas followed immediately by aggregation.

The current integration test covers one execution per condition. A repeat-aware schedule and persistence layer remains a prerequisite for the proposed methodological-pilot design with multiple C/D executions per task.

### 4.3 Resource matching

Let s be the fixed number of post-checkpoint calls allocated to each D replica. C receives 3s+1 serial call opportunities; D receives 3s replica calls plus one aggregator call. The primary comparison matches aggregate input and output token ceilings and call opportunities. The initial checkpoint-generation call is pre-treatment and excluded from C/D condition pools, but remains in the experiment-wide usage record. A/B diagnostic calls remain subject to the global spend/compute ceiling.

The D replicas and aggregator share one atomic condition-level token budget; C has a separate budget with matching ceilings. Repeated checkpoint input to each D replica and all aggregator input are charged.

For local Ollama, request preflight measures serialized UTF-8 bytes, not tokens. Configured maximum input/output allowances are reserved before dispatch and reconciled against Ollama-reported prompt_eval_count and eval_count after successful generation. The byte check does not guarantee a token count, and post-generation accounting cannot prevent an overrun already incurred. Report actual usage, preflight bytes, generation HTTP time, model-evaluation time where available, and branch wall-clock latency separately. Equal ceilings and call opportunities do not imply equal FLOPs, wall-clock time, energy, or hidden model computation.

### 4.4 Benchmark and scoring

The current pilot candidate is MuSiQue-Ans development split. MuSiQue constructs connected multi-hop questions from composable single-hop questions [11]. The inspected dev split contains 2,417 valid answerable records. It is not a full answerability benchmark; conclusions must be scoped accordingly. The test split should remain untouched until the confirmatory protocol is frozen.

The primary outcome is benchmark Answer Exact Match (EM), normalized using the official scoring convention and accepted aliases. Answer F1 and supporting-evidence F1 are secondary. An offline synthetic-oracle round trip validated evaluator plumbing across the dev split; it is not a model result.

## 5. Statistical Analysis

The benchmark task is the independent sampling unit. A checkpoint is generated per task; repeated architecture executions are nested within task/checkpoint. For r independent executions per primary arm:

\[
C_i = \frac{1}{r}\sum_{j=1}^{r}Y_{Cij},\quad
D_i = \frac{1}{r}\sum_{j=1}^{r}Y_{Dij},\quad
\hat\tau = \frac{1}{N}\sum_{i=1}^{N}(D_i-C_i).
\]

Each task receives equal weight. The primary uncertainty interval should resample whole tasks, keeping all C/D repetitions for each sampled task together. The protocol should publish the bootstrap seed and resample count. Repeated execution records must not be treated as independent tasks.

For each task i, with r_C and r_D independent executions, define rescue and harm probabilities over the cross-product of C and D runs:

\[
R_i = \frac{1}{r_Cr_D}\sum_{j=1}^{r_C}\sum_{k=1}^{r_D}
\mathbb{1}(Y_{Cij}=0,Y_{Dik}=1),
\]

\[
H_i = \frac{1}{r_Cr_D}\sum_{j=1}^{r_C}\sum_{k=1}^{r_D}
\mathbb{1}(Y_{Cij}=1,Y_{Dik}=0).
\]

Report task-average rescue and harm and their difference, with task-clustered intervals. This avoids assigning meaning to an arbitrary replicate-index match when C and D stochastic draws are independent. These are probabilities over independent execution draws conditional on a task/checkpoint, not deterministic counterfactual outcomes under synchronized random seeds.

Failures remain visible. Assigned condition/resource failures count as incorrect for the operational primary outcome and are separately flagged as technical/resource failures. Do not remove incomplete tasks or replace failed replicates after observing outcomes. An independently verified infrastructure-wide outage may be treated under a prespecified condition-blind sensitivity rule.

## 6. Current Engineering Evidence

### 6.1 Protocol 1.3 feasibility attempt

The approved one-time three-task Protocol 1.3 attempt halted on its first task after four successful generation calls. The next Condition C request measured 16,241 serialized bytes and was rejected by the 16,000-byte preflight guard before the model call. The attempt produced no complete A/B/C/D comparison and no official evaluation. The complete closeout and evidence references are in results/protocol_1_3_closeout.md.

### 6.2 Offline stateless-request prototype

One same-checkpoint reconstruction measured 14,999 serialized bytes versus 16,241 bytes for the rejected stateful request. This motivated an explicit stateless observable-state mode for C and D while preserving A's full stateful history. This is a single offline comparison, not a live inference result and not proof that all requests will fit.

### 6.3 Current preparation-branch implementation

The preparation branch adds:
- stateless observable-state request construction as an explicit executor mode;
- C/D mode selection without changing A's original executor history;
- deterministic per-task four-condition order generation;
- persistence of scheduled and actual order on successful and failed runs;
- a one-time consumed-authorization receipt and fail-closed reuse guard for Protocol 1.3.

These changes are subject to the current GitHub Actions result. They do not make Protocol 1.4 executable or authorize inference by themselves.

## 7. Results Status

**No benchmark efficacy result is currently available.**

The Protocol 1.3 attempt is an incomplete technical feasibility result, not a completed pilot. No D agent or aggregator output was generated in that attempt. No official Answer EM, Answer F1, or supporting-evidence score was produced for the attempted task set. The study therefore has no D-versus-C accuracy estimate, confidence interval, hypothesis test, rescue/harm estimate, or confirmatory result.

The methodological pilot has not been run. Confirmatory task count, repetition count, and minimum effect of interest cannot yet be frozen. No numerical performance conclusion should be drawn from this evidence.

## 8. Discussion

The technical failure illustrates why request admission and execution-state semantics are part of experimental validity rather than merely implementation details. A stateful transcript can grow across sequential calls until a request fails a preflight constraint. Removing history may reduce request size, but it also changes the meaning of continuity. The proposed stateless C/D mode therefore makes the observable state capsule the explicit handoff object, while A preserves the original executor history. This is a principled treatment definition only if it is frozen and validated before new data collection.

The four-condition design is intended to disentangle operational alternatives. Without B and C, a D-versus-A comparison would mix architecture change with the effect of replacing the original executor. Without C, a D-versus-B comparison would mix architecture change with task restart versus state restoration. D versus C is therefore the most direct contrast for the incremental switching package.

Resource matching is necessary but not sufficient. Equal ceilings and call opportunities do not equalize wall-clock latency, energy, internal model computation, or parallel scheduling behavior. The paper should report these realized quantities rather than claim computational equivalence.

The study's mechanism measurements may help explain why the architecture package succeeds or fails. However, disagreement, evidence diversity, and aggregation changes are post-treatment outcomes. Their association with final correctness does not establish that they mediate the treatment effect. Such claims would require additional interventions or ablations.

## 9. Limitations and Threats to Validity

1. **No efficacy evidence:** the available live attempt was halted before a complete comparison.
2. **Technical feasibility:** the measured byte guard is not a tokenizer; the context headroom is unvalidated.
3. **State-transfer definition:** C/D stateless observable-state continuation differs from A's original transcript continuity.
4. **Architecture package:** D combines parallel replicas and aggregation; the design cannot isolate these components.
5. **Replica correlation:** identical model/prompt configurations may yield correlated errors.
6. **Aggregation bias:** a centralized aggregator may discard a correct minority output or propagate an unsupported majority claim.
7. **Benchmark scope:** MuSiQue-Ans is answerable-only and tests multi-hop evidence-grounded QA; generalization to other domains is unestablished.
8. **Checkpoint selection:** conclusions apply to checkpoints generated by the specified initial C1 procedure, not arbitrary agent states.
9. **Repeated execution and clustering:** runs nested within a task do not create independent tasks.
10. **Local compute accounting:** zero provider token charge does not mean zero electricity, hardware, or operational cost.

## 10. Conclusion

This work specifies a checkpoint-controlled design for evaluating the effect of replacing an ongoing single-agent LLM execution with a parallel-replica-plus-aggregator architecture. The central methodological contribution is the separation of that architecture switch from continuation, restart, and fresh single-agent checkpoint resumption. The design is not yet empirically validated. The Protocol 1.3 attempt identifies a concrete request-size failure in the tested stateful path, but it does not show that architecture switching helps or harms correctness. A repeat-aware, failure-auditable methodological pilot and a separately approved confirmatory experiment are required before efficacy conclusions can be drawn.

## References

[1] B. Sidik, C. Levi, and N. Kimhi. *Autonomous Topology Mutation: Safe Runtime Restructuring for Multi-Agent LLM Systems with Capability, State, and Shadow Invariants*. arXiv:2607.20488, 2026. https://arxiv.org/abs/2607.20488

[2] M.-X. Huang, J. Wang, Y.-C. Lai, Z. Zhang, C. Cardie, and H.-H. Huang. *MANTA: Multi-Agent Network Topology Adaptation for Self-Evolving Multi-Agent Systems*. arXiv:2607.28527, 2026. https://arxiv.org/abs/2607.28527

[3] S. Xiao et al. *When Harnesses Lose the Signal: Causal Evaluation of Recovery in LLM Agents*. arXiv:2610.00372, 2026. https://arxiv.org/abs/2610.00372

[4] A. Sawarni, W. Xing, T. Zrnic, R. Johari, and V. Syrgkanis. *Knowing When to Intervene: Causal Evaluation of AI Agents*. arXiv:2611.09792, 2026. https://arxiv.org/abs/2611.09792

[5] H. Li, J. Duan, G. Zhu, J. Lu, B. Shen, C. Yuan, and K. Xu. *From Uncertainty to Action: Learning to Steer LLM Agents*. arXiv:2610.09115, 2026. https://arxiv.org/abs/2610.09115

[6] Y. Fu, R. Fang, J. Shao, H. Zheng, Z. Zhu, B. Luo, and T. Lin. *Do More Agents Help? Controlled and Protocol-Aligned Evaluation of LLM Agent Workflows*. arXiv:2606.05670, 2026. https://arxiv.org/abs/2606.05670

[7] X. Chen, G. Zhu, Z. Wang, and C. Wang. *What Survives Preregistered Testing in Multi-Agent Handoffs?* arXiv:2612.04274, 2026. https://arxiv.org/abs/2612.04274

[8] B. Shen and Y. Dong. *ARIA: Runtime Inspection and Amendment for Multi-Agent Systems*. arXiv:2610.20780, 2026. https://arxiv.org/abs/2610.20780

[9] X. Chen, Y. Liu, H. Wei, and K. Ding. *LEMON: Learning Executable Multi-Agent Orchestration via Counterfactual Reinforcement Learning*. arXiv:2605.14483, 2026. https://arxiv.org/abs/2605.14483

[10] S. Morante and M. Romero García-Rubio. *Correlation Limits the Reliability of Ensemble Decision Making with Large Language Models*. Discover Informatics, 2026. Verify final bibliographic metadata before submission.

[11] H. Trivedi, N. Balasubramanian, T. Khot, and A. Sabharwal. *MuSiQue: Multihop Questions via Single-hop Question Composition*. Transactions of the Association for Computational Linguistics, 10:539–554, 2022. https://doi.org/10.1162/tacl_a_00475
