# Literature Novelty Audit — 2026-12-24

**Status:** Preliminary, source-checked audit. This is not a systematic review and does not establish field-wide novelty. Full paper review remains necessary for several entries.

## Executive finding

The broad framing "runtime architecture switching is novel" is not defensible. Prior work already covers runtime topology mutation, inference-time topology adaptation, causal evaluation of trajectory interventions, counterfactual steering, agent handoff/state continuity, and multi-agent error propagation.

A narrower candidate contribution remains plausible:

> A controlled causal evaluation of replacing an ongoing single-agent execution with a fixed parallel multi-agent-plus-aggregator architecture at a prespecified checkpoint, compared against a fresh single-agent executor resumed from the exact same observable checkpoint, while separately retaining original-executor continuation and fresh-task restart as diagnostic baselines.

This distinction is a hypothesis about the literature, not a verified novelty claim. The closest papers below must be compared at full-method level before submission.

## Closest-work comparison

| Work | What it establishes | Relationship to this study | Preliminary distinction / remaining check |
|---|---|---|---|
| ATM — Autonomous Topology Mutation (arXiv:2607.20488) | Runtime factorisation of an overloaded agent into specialized children, state routing, parent-to-coordinator hot swap, shadow validation and rollback. | Very close to runtime single-agent-to-multi-agent restructuring. | ATM targets overload-driven restructuring within an agent framework, with capability/state/privacy invariants and shadow rollout. Our candidate intervention is a fixed mid-trajectory switch at a shared checkpoint, evaluated against fresh single-agent checkpoint resumption. Verify whether ATM's traces include comparable checkpoint branches or matched single-agent resume controls. |
| MANTA — Multi-Agent Network Topology Adaptation (arXiv:2607.28527) | Inference-time topology planning and bounded topology revision based on collaboration traces; modifies roles, links, order, visibility and validation. | Establishes inference-time adaptation of multi-agent collaboration structures. | MANTA begins with a task-conditioned multi-agent topology and revises it during deployment. The candidate study starts from one running generalist executor and evaluates an explicit transition to a parallel team. Verify complete topology initialization and mutation baselines in the full paper. |
| When Harnesses Lose the Signal (arXiv:2610.00372) | Same-state branching with/without refresh; separates rescue from harm and evaluates intervention value over trajectory states. | Direct methodological precedent for same-state counterfactual continuation and rescue/harm. | Intervention is observation refresh/recovery, not replacement of the executor with a different architecture. It makes clear that paired rescue/harm and trajectory-state branching cannot be claimed as novel by themselves. |
| VoS — From Uncertainty to Action (arXiv:2610.09115) | Stepwise counterfactual steering across trajectory prefixes and mechanisms; learns a value-of-steering monitor with a harm budget. | Strong precedent for evaluating interventions at many points in a trajectory and measuring downstream outcomes. | The intervention mechanisms are steering messages/critics/stronger-model assistance/memory guidance, not the proposed fixed single-to-parallel architecture transition. |
| Knowing When to Intervene (arXiv:2611.09792) | A causal framework for randomized interventions within agent trajectories and context-dependent intervention effects. | Establishes causal evaluation of dynamic interventions as a broader research area. | It studies classes of interventions such as verification and screening; check whether architecture replacement is among its treatment classes or related experiments. |
| What Survives Preregistered Testing in Multi-Agent Handoffs? (arXiv:2612.04274) | Seven preregistered layers, >8,000 workflows, multiple models and task sets; tests single-context versus parallel fan-out/merge, handoff visibility/form and merger rereading, with exact scoring and whole-workflow token cost. | The closest recent comparison of single-agent and parallel handoff architectures, with strong preregistration and replication practice. | Its model study starts from authored request roots and compares task-level workflow cells. The described protocol is a single-context full-request control versus parallel subagent handoff variants; it does not appear to branch an already-running C1 trajectory into original-executor continuation, fresh single-agent checkpoint resume, and architecture switch from the same immutable checkpoint. Confirm this against all appendices and any supplementary material before relying on the distinction. |
| HSC-Bench — Benchmarking Task Takeover Across Agent Handoffs (arXiv:2610.36523) | Evaluates evidence recovery and state-dependent continuation after task handoff, using fixed handoff points and shared source histories. | Close to checkpoint/state continuity and receiver performance. | Focus is receiver/model and handoff representation evaluation, not causal architecture switching from a running single-agent trajectory with C/D resource-matched branches. Confirm whether any multi-agent team receiver conditions exist. |
| IE-Prop (arXiv:2610.33282) | Models interaction-conditioned error risk and recursive risk propagation through multi-agent execution graphs. | Prior art for error dependence and propagation mechanisms. | Mechanism prediction/estimation, not the causal effect of switching architectures mid-execution. |
| REPA (arXiv:2611.31063) | Models local response and system-level error propagation across workflows, with targeted recovery applications. | Prior art for propagation and system susceptibility analysis. | Does not, from the abstract reviewed, isolate the proposed mid-trajectory architecture intervention. |
| LEMON (arXiv:2605.14483) | Learns executable multi-agent orchestration specifications using counterfactual reinforcement learning and localized credit assignment. | Prior art for counterfactual orchestration optimization. | Its counterfactual edits support orchestration learning; inference-time evaluation of switching an unfinished single-agent execution is not established by the abstract. Full-method check required. |

## Evidence checked

1. ATM arXiv abstract and methods describe telemetry-triggered factorisation, state distillation, shadow pass, commit/rollback, and hot-swap. The shadow pass compares incumbent and candidate topologies on subsequent tasks; this is not the same experimental unit as branching C and D from a shared unfinished-task checkpoint.
2. MANTA's abstract describes task-conditioned topology initialization followed by bounded inference-time structural updates. This rules out a broad novelty claim around runtime topology adaptation.
3. When Harnesses Lose the Signal explicitly branches from the same execution state and names rescue and harm. Its treatment is refresh/recovery rather than architecture switching.
4. VoS measures counterfactual continuation outcomes at every non-terminal step and studies intervention timing/mechanisms. Its scope makes generic "mid-trajectory intervention evaluation" an untenable novelty claim.
5. Knowing When to Intervene explicitly develops causal evaluation of randomized within-trajectory interventions with context-dependent effects.
6. What Survives Preregistered Testing uses single-context and parallel fan-out/merge cells, factorial handoff factors, ITT denominators, task-root matched comparisons, cluster bootstrap and whole-workflow token cost. It is highly relevant for both novelty positioning and experimental rigor.
7. HSC-Bench uses fixed handoff points and shared histories to evaluate recovery of evidence and continuation of inherited state.
8. IE-Prop and REPA make generic error-propagation novelty claims untenable.

## Candidate contribution — cautious wording

If the full-paper audit confirms the distinctions above, the manuscript may position its contribution as:

1. **Intervention-specific causal estimate:** the incremental effect of switching an ongoing single-agent execution to a fixed parallel-agent-plus-aggregator package, relative to a fresh single-agent executor receiving the same immutable observable checkpoint.
2. **Four-way operational decomposition:** original-executor continuation (A), fresh-task restart (B), fresh single-agent checkpoint resumption (C), and multi-agent architecture switch (D). D versus C is primary; A and B diagnose alternative explanations.
3. **Resource-controlled execution:** equal aggregate post-checkpoint token ceilings and call opportunities for C and D, with actual usage, failures and latency reported separately. Do not claim equal FLOPs, wall time, or hidden computation.
4. **Mechanism characterization:** agent error dependence, evidence overlap, minority-correctness preservation, aggregation changes and state fidelity as secondary outcomes, not as established novel mechanisms.
5. **Task-clustered repeated-run inference:** task-level estimand with repeated stochastic executions treated as nested measurements.

Avoid claims that this is the first runtime architecture adaptation, first causal agent intervention evaluation, first rescue/harm analysis, first state handoff study, or first analysis of multi-agent error propagation.

## Implications for the research design

- Preserve D versus C as the single primary contrast.
- Explicitly state that D is a complete architecture package; the study does not separately identify parallelism, agent count or aggregation.
- Do not claim the A/B/C/D design itself is novel until a systematic search confirms no equivalent design.
- Compare against the strongest single-context and parallel-handoff designs from the preregistered handoff paper in the related-work section. Consider whether a static single-context baseline can be represented by C without conflating a fresh task root with checkpoint resume.
- Explain why the shared checkpoint is a different experimental object from a fresh-root task prompt and why original-executor continuation is retained as a diagnostic arm.
- Do not overstate resource equivalence: matched ceilings and call opportunities are not equal actual compute.
- Mechanism outcomes remain exploratory/secondary unless operational definitions, measurement reliability and multiplicity plans are frozen.

## Required next checks

1. Read the complete methods, appendix, and limitations of ATM and MANTA.
2. Read all experimental design and supplementary sections of When Harnesses Lose the Signal, VoS, Knowing When to Intervene, HSC-Bench and LEMON.
3. For What Survives Preregistered Testing, finish checking all seven preregistration layers, the root/task construction, single-context versus parallel cells, cost accounting, and whether any condition branches from a shared in-progress trajectory.
4. Search arXiv, ACL Anthology, OpenReview and proceedings for exact terms: "mid-trajectory architecture switch", "single-agent to multi-agent handoff", "same-checkpoint architecture comparison", "runtime agent factorization", "executor replacement", and "shared-prefix multi-agent branching".
5. Update the novelty statement only after this audit; record any newly found exact overlap as a design/claim limitation.

## Sources

- ATM: https://arxiv.org/abs/2607.20488
- MANTA: https://arxiv.org/abs/2607.28527
- When Harnesses Lose the Signal: https://arxiv.org/abs/2610.00372
- VoS: https://arxiv.org/abs/2610.09115
- Knowing When to Intervene: https://arxiv.org/abs/2611.09792
- What Survives Preregistered Testing in Multi-Agent Handoffs?: https://arxiv.org/abs/2612.04274
- HSC-Bench: https://arxiv.org/abs/2610.36523
- IE-Prop: https://arxiv.org/abs/2610.33282
- REPA: https://arxiv.org/abs/2611.31063
- LEMON: https://arxiv.org/abs/2605.14483
