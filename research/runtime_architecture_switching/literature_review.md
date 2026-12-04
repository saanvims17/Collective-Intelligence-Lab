# Preliminary Literature Review and Novelty Audit

**Status:** Initial audit only. The references and claims below must be checked against the full papers and updated before submission.

## 1. Runtime architecture and topology adaptation

### ATM — Autonomous Topology Mutation: Safe Runtime Restructuring for Multi-Agent LLM Systems with Capability, State, and Shadow Invariants (2026), arXiv:2607.20488

Reportedly studies telemetry-driven runtime restructuring, including splitting an overloaded agent into specialized subagents, converting the parent to a coordinator, routing state, and shadow validation. This is close prior art for runtime single-agent factorization. Do not claim that runtime conversion from one agent to multiple agents is new.

### MANTA — Multi-Agent Network Topology Adaptation for Self-Evolving Multi-Agent Systems (2026), arXiv:2607.28527

Studies inference-time changes to roles, communication links, execution order, information visibility, and validation pathways. Runtime topology adaptation is established.

### Other related systems

- MetaGen (2026): query-conditioned role and topology evolution at inference time.
- ACTS (2026): role-aware dynamic communication topology scheduling.
- TodyComm (2026): dynamic communication graphs across rounds.
- DyTopo (2026): reconstructs sparse directed communication graphs each reasoning round.
- TacoMAS (2026): test-time co-evolution of agent capabilities and team topology.
- AgentConductor and Guided Topology Diffusion: related orchestration/topology approaches.

**Implication:** The research cannot be framed as inventing runtime architecture adaptation. The candidate distinction must be the causal isolation and mechanism-aware evaluation of a specific mid-execution transition, if full-paper review confirms this distinction.

## 2. Causal intervention and intervention value

### VoS — From Uncertainty to Action: Learning to Steer LLM Agents (2026), arXiv:2610.09115

Uses counterfactual continuations of trajectories and learns intervention value for steering actions. It demonstrates that failure prediction alone does not establish that an intervention is beneficial. Do not claim intervention-value learning or state-dependent intervention timing is new.

### When Harnesses Lose the Signal: Causal Evaluation of Recovery in LLM Agents (2026), arXiv:2610.00372

Studies same-state branching between recovery and continuation and estimates rescue and harm. This is close methodological prior art for checkpoint-based causal branching. Do not claim same-prefix branching or rescue/harm analysis is new.

### Knowing When to Intervene: Causal Evaluation of AI Agents (2026), arXiv:2611.09792

Studies randomized interventions in agent trajectories and dynamic/state-dependent treatment effects. Do not claim causal evaluation of dynamic agent interventions is new.

### Calibration Is Not Control: Intervention Value for LLM-Agent Oversight (2026), arXiv:2606.21399

Related to same-prefix branching and estimating the value of oversight actions.

### Additional related direction

Failure-mode-aware uncertainty intervention routing and the intervention paradox emphasize that accurate failure prediction does not guarantee successful prevention.

**Implication:** Causal intervention evaluation is established. The possible gap is a narrowly defined architecture transition and controls that separate continuation, fresh single-agent restart, and multi-agent switching.

## 3. Counterfactual architecture optimization

### LEMON — Learning Executable Multi-Agent Orchestration via Counterfactual Reinforcement Learning (2026), arXiv:2605.14483

Uses counterfactual edits to orchestration specifications to support localized reward/credit assignment. Do not claim counterfactual architecture optimization is new. Examine whether its scope includes online switching of an unfinished execution and how state continuity is handled.

## 4. Error propagation, dependence, and runtime repair

- **ARIA — Runtime Inspection and Amendment for Multi-Agent Systems (2026), arXiv:2610.20780:** runtime inspection and repair of multi-agent executions.
- **IE-Prop — Estimation of Propagated Risk in LLM-based Multi-Agent Systems (2026), arXiv:2610.33282:** interaction-conditioned propagated error risk.
- **REPA — From Local Errors to System Failures: Modeling and Benchmarking Error Propagation in Multi-Agent LLM Systems (2026), arXiv:2611.31063:** structural modeling and benchmarking of error propagation.
- **SymTrace — Repair or Resample? Rethinking Failure Debugging in LLM Multi-Agent Systems (2026):** related to replay and repair.
- **From Spark to Fire (2026):** error cascades, consensus inertia, and topology sensitivity.
- **Correlation Limits the Reliability of Ensemble Decision Making with LLMs (2026):** correlated errors constrain ensemble reliability.
- **When Agents Disagree: The Selection Bottleneck in Multi-Agent LLM Pipelines (2026):** aggregation/selection can be a bottleneck.

**Implication:** Do not claim that error dependence, propagation, aggregation failure, or runtime repair are novel in themselves. They are candidate mechanisms to measure in the specific switching setting.

## 5. Handoff and state preservation

Related work includes:
- HSC-Bench (arXiv:2610.36523): task takeover, state continuity, and evidence recovery.
- Semantic Context Handoff (arXiv:2611.24357): semantic state and evidence archive.
- Handoff Debt (arXiv:2606.02875): task takeover after interruptions.
- Beyond Token Savings (arXiv:2609.32961): context compression tradeoffs.
- OpenCheckpoint: portable working-state formats and provenance.
- HMA / Humanize MLE Agents (arXiv:2610.13494): alternating agent sessions with shared workspace/state.
- Testing Interchangeability in LLM Agent Teams (arXiv:2609.05279): replacing members in existing teams.

**Implication:** State handoff and executor replacement are established. The experimental protocol must control and document the exact state supplied to each arm.

## 6. Static architecture comparisons and benchmarks

- Do More Agents Help? / BenchAgent (arXiv:2606.05670): compares single-agent, fixed multi-agent, and evolving multi-agent approaches across benchmarks.
- MAFBench (2026): systematic comparisons of multi-agent architectures.
- What Survives Preregistered Testing in Multi-Agent Handoffs? (arXiv:2612.04274): handoff formats, parallel subagents, merging, quality and cost.

**Implication:** Static single-agent versus multi-agent comparison is established. The study must focus on a mid-execution intervention, not simply a fresh-run architecture leaderboard.

## 7. Candidate gap formulation

> Existing research has investigated runtime adaptation of multi-agent collaboration structures, counterfactual optimization of orchestration designs, causal evaluation of agent interventions, error propagation, and preservation of execution state during handoffs. In the studies examined so far, we have not identified a controlled causal evaluation that isolates the effect of switching an ongoing single-agent execution to a parallel multi-agent architecture from the effects of continuing the original executor or replacing it with a fresh executor receiving the same state. A mechanism-level investigation of why this transition improves or harms reliability is a candidate research direction.

This is a gap in the papers examined so far, not a verified field-wide novelty claim.

## 8. Required next literature work

Before claiming novelty:
1. Read the full methods and experimental sections of ATM, MANTA, VoS, When Harnesses Lose the Signal, Knowing When to Intervene, LEMON, ARIA, IE-Prop, and REPA.
2. Search for terms covering runtime agent conversion, mid-trajectory architecture intervention, same-state architecture branching, executor replacement controls, and stateful orchestration.
3. Compare treatment definitions, checkpoint construction, state transfer, resource matching, outcomes, and causal estimands.
4. Record exact overlaps and differences in a paper-by-paper matrix.
5. Update this document with verified bibliographic metadata and citations.

Do not infer that a paper lacks a feature merely because its abstract does not mention it.