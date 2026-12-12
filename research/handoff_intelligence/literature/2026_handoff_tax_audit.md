# Literature Audit 4: The Handoff Tax — Continuing Non-Native Trajectories in LLM Agents

## Bibliographic details

- Authors: Roy Ganz, Mor Shpigel Nacson, Adi Kalyanpur, Ron Litman
- Title: The Handoff Tax: Continuing Non-Native Trajectories in LLM Agents
- arXiv: 2608.24358v1
- Submitted: 25 August 2026
- Primary source: https://arxiv.org/abs/2608.24358
- HTML: https://arxiv.org/html/2608.24358

## 1. Research problem

The paper studies the quality and cost consequences of switching between lower-cost/lower-capability (LC) and higher-cost/higher-capability (HC) models during long-running agent tasks. Its central concern is the non-native trajectory inherited by the receiving model.

The paper investigates:
1. How model handoffs affect cost and quality.
2. How the information transferred at the handoff shapes those effects.

## 2. Experimental setting

- Primary benchmark: SWE-bench Verified.
- 500 benchmark instances.
- Agent scaffold: mini-swe-agent.
- Model pairs: Claude Haiku 4.5 / Opus 4.7 and GPT-5.6 Luna / Sol.
- Both LC-to-HC escalation and HC-to-LC downshift.
- Seven switch points: percentiles 5, 10, 15, 25, 35, 45, and 50.
- 58 configurations per model family.
- 58,000 total agent runs, approximately 2 million API calls, and 36 billion processed tokens.

The study evaluates the shared subset of tasks that switched under all four handoff strategies at a given switch point. Single-model baselines are evaluated on the same subset.

## 3. Handoff conditions

All four handoff strategies preserve the sender's working tree (edited files on disk). They differ in trajectory information:

1. Raw: full trajectory transferred verbatim.
2. Compact_pre: outgoing model summarizes its trajectory; receiver gets the summary.
3. Compact_suf: receiving model summarizes the inherited trajectory before continuing.
4. Traj-drop: trajectory discarded; receiver gets the preserved working tree.

For escalation, two restart controls are included:
- Abort + HC fresh: charge for LC work through the switch point, discard trajectory and working-tree edits, then restart HC from the original task.
- LC-full + HC-full: charge for a complete LC run, discard its trajectory and edits, then run HC from scratch.

## 4. Budget and cost accounting

The paper reports raw pass rate, mean monetary cost, and mean step count. Costs use provider pricing, including cache reads and writes.

The restart controls explicitly charge for the discarded LC work. This is important: the study does not compare a free restart against a paid continuation.

The study does not impose equal post-switch token budgets across all interfaces. It compares observed end-to-end cost and quality under the experimental agent's execution protocol.

## 5. Main results

For escalation:
- Raw handoff recovers 47% of the LC-to-HC quality gap for Claude and 36% for GPT.
- Compact_pre recovers 60% and 40%, respectively.
- Traj-drop recovers 64% and 84%, respectively.
- Compact_pre provides the strongest cost-savings retention among the tested escalation interfaces.
- Traj-drop provides the strongest quality recovery among the tested escalation interfaces.

For Claude, Abort + HC fresh and LC-full + HC-full achieve HC-only quality by construction and cost less than Raw escalation. The authors report that restarting is cheaper and solves more tasks than Raw continuation for this model pair.

For downshift, preserving HC trajectory information helps the LC receiver. Traj-drop reduces quality across both model families.

## 6. Cost mechanisms

The paper distinguishes two mechanisms:
- Raw escalation increases the cost per HC step because the receiver processes a large inherited trajectory.
- Traj-drop downshift increases the number of LC steps because the receiver must reconstruct missing context.

Thus, trajectory information has direction-dependent value.

## 7. Trigger policy

The paper uses fixed switch points calibrated by model and task-difficulty percentiles. The authors explicitly state that fixed switch points isolate handoff consequences from the policy that triggers a handoff.

They identify adaptive, progress-aware switching policies as future work. The primary study does not use a failure-triggered policy based on an explicit first-attempt correctness or uncertainty classification.

## 8. Beyond coding agents

The authors also study:
- Lost in Conversation, where requirements arrive incrementally.
- BrowseComp, where evidence accumulates through search.

These extensions evaluate Raw handoffs and focus on task information dynamics, not the full interface ablation.

## 9. Author-stated future directions

The authors propose:
- Adaptive, progress-aware policies that jointly decide when to switch and which model should continue.
- Structured handoffs that selectively preserve, summarize, or discard trajectory components.
- Evaluation across more model families, capability gaps, pricing regimes, repeated rollouts, and multiple handoffs.

## 10. Author-stated limitations

The paper identifies:
- Only two model pairs.
- One primary coding benchmark, SWE-bench Verified.
- Interface findings are primarily established in the coding setting; broader task settings use Raw transfer.
- Fixed switch points.
- Small hard-task matched subsets, making difficulty-conditioned findings exploratory.
- One episode per task/configuration, so repeated-run variability is not estimated.
- Cost conclusions depend on provider pricing and prompt-cache rates.

## 11. Overlap with Handoff Intelligence

The following proposed elements are already substantially studied:
- Comparing full trajectory transfer, compaction, and trajectory removal.
- Comparing continuation against a fresh HC restart.
- Accounting for sunk LC cost in restart controls.
- Measuring quality and monetary cost separately.
- Studying the effect of inherited trajectory information on escalation.
- Examining model-family and task-difficulty variation.

Therefore, these elements cannot independently support a novelty claim.

## 12. Potentially distinct questions requiring further verification

The paper's fixed switch-point design deliberately separates handoff effects from trigger policy. A failure-triggered escalation study may still differ if it explicitly conditions on first-attempt failure or uncertainty and studies recovery from that state.

However, this distinction alone is insufficient to establish novelty. Further literature review must determine whether other work already studies:
- Failure-conditioned escalation after a completed single-agent attempt.
- Handoff payload effects stratified by first-agent correctness.
- Same-checkpoint counterfactual comparisons under matched post-switch budgets.
- Multi-agent successor recovery rather than merely switching between two model capabilities.
- Selective preservation of verified versus unverified intermediate state.

## 13. Audit conclusion

This paper substantially narrows the proposed research gap. It directly studies trajectory disclosure, compaction, trajectory removal, restart baselines, and cost-quality trade-offs in model escalation.

The remaining candidate distinction is a failure-conditioned recovery protocol that explicitly classifies the first attempt, compares successor recovery strategies from a common checkpoint, and evaluates first-attempt correctness strata.

This is a candidate distinction only, not a verified novelty claim. The next audits must test it against Handoff Debt, interrupted-task takeover, adaptive escalation, and other handoff-specific work.

## 14. Source-grounded evidence locations

Primary source: https://arxiv.org/html/2608.24358

- Sections 1 and 3: motivation, research questions, handoff strategies, switch points, matched subsets, and metrics.
- Section 4.1: escalation results and restart controls.
- Sections 4.2–4.3: downshift and cost mechanisms.
- Section 5: Lost in Conversation and BrowseComp.
- Section 6: discussion and future directions.
- Limitations section: model, benchmark, switch-point, repeated-run, and cost limitations.

