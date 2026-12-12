# Prior Work Audit: Single-agent or Multi-agent Systems? Why Not Both?

## Paper
Title: Single-agent or Multi-agent Systems? Why Not Both?
Authors: Mingyan Gao, Yanzi Li, Banruo Liu, Yifan Yu, Phillip Wang, Ching-Yu Lin, Fan Lai
Version: arXiv:2505.18286v1
Date: 23 May 2025
URL: https://arxiv.org/abs/2505.18286

## Audit Status
Full 56-page PDF inspected, including the main cascade section and appendix B.4.
Status: Primary-paper audit completed. Cross-paper novelty verification remains pending.

## 1. Cascade Architecture

Evidence: Section 4.2, printed page 9.

- The request is first processed by a single-agent system (SAS).
- The SAS output is evaluated for quality, such as correctness.
- A satisfactory output is returned.
- An unsatisfactory output is escalated to a multi-agent system (MAS).
- The paper calls this Agent Cascade.
- The paper explicitly targets tasks where outputs can be efficiently verified.

Escalation trigger:
Output quality/correctness verification.

Important distinction:
This is not merely difficulty-based routing. The request receives an SAS attempt before the cascade decision.

## 2. Handoff Representation

Evidence: Section 4.2, printed page 9; Appendix B.4, printed page 16.

The paper states that the request is escalated to MAS after an unsatisfactory SAS result.

The inspected paper does not explicitly specify:
- Whether the SAS answer is passed to MAS.
- Whether the complete reasoning trace is passed.
- Whether intermediate steps are transferred.
- Whether a summary is generated.
- Whether tool outputs and observations are transferred.
- Whether conversation history is preserved.
- Whether the handoff representation is configurable.

Conclusion:
The handoff payload is not sufficiently specified in the paper to classify it as answer-only, summary, full-trace, or selective-state transfer.

Do not interpret missing specification as proof that the implementation transfers no state. The implementation-level behavior remains unresolved.

## 3. Multi-Agent Initialization

The paper identifies MAS as the escalation destination.

The inspected cascade description does not establish:
- Whether downstream agents receive identical information.
- Whether agents independently solve the task.
- Whether downstream agents can inspect the original SAS trace.
- Whether a shared workspace or memory is used for the cascade handoff.
- Whether the initial SAS output is included in every agent's context.

These are unresolved implementation details.

## 4. Experimental Conditions

Evidence: Table 4, printed page 9; Appendix B.4, printed page 16.

The paper compares:
- SAS
- MAS
- Agent Cascade

The reported cascade experiments cover:
- Debate / GSM8K
- SelfCol / HumanEval
- SelfCol / MBPP
- SelfCol / DS1000
- SelfCol / BigCodeBench
- Debate / AIME
- SelfCol / BigCodeBench-Hard

The paper does not report a controlled ablation comparing:
- Fresh restart
- Answer-only handoff
- Summary handoff
- Full-trace handoff
- Selective handoff

It also does not report these conditions from an identical SAS checkpoint under matched post-switch budgets.

## 5. Budget Accounting

Evidence: Section 3.1, printed page 3; Section 4.2, printed page 9; Appendix B.4, printed page 16.

The paper defines cumulative execution cost using message input and output costs.

Its cascade cost model is:

C_cascade(r) = (1-p) * C_MAS(r) + C_SAS(r)

The model includes the initial SAS cost, including requests that are subsequently escalated.

Appendix B.4 states that token cost is calculated as:

2 * Decode_Token + Prefill_Token

The authors also explain that advanced verification, such as human evaluation or LLM-as-a-Judge, would introduce an additional cost term.

Unresolved:
- Matched post-switch budgets across alternative handoff conditions.
- Separate input/output token accounting for each handoff representation.
- Communication cost attributable to different handoff payloads.
- Handoff-specific latency comparisons.

## 6. Evaluation

Evidence: Table 4, printed page 9; Appendix B.4, printed page 16.

The paper reports accuracy and normalized token costs for the cascade.

It states that cascade accuracy is higher than SAS and MAS individually because a correct answer from either SAS or MAS is sufficient.

This is an important methodological distinction: the cascade's accuracy gain is not evidence that a particular handoff representation improves downstream recovery.

The inspected cascade evaluation does not report:
- Results stratified by initial SAS correctness.
- Wrong-to-right transitions attributable to handoff type.
- Right-to-wrong transitions attributable to handoff type.
- A causal comparison of handoff representations.

## 7. Relevant Failure Mechanisms

Evidence: Section 3.3, printed pages 6-7.

The paper identifies:

1. Node-level defects: a critical agent can bottleneck the system.
2. Edge-level defects: downstream agents can become overwhelmed by upstream information.
3. Path-level defects: information can be lost or diluted during summarization, causing errors to propagate.

The path-level discussion gives an example where a correct earlier solution is lost during summarization before being passed to a downstream agent.

These observations motivate controlled study of how much state should be transferred during escalation.

## 8. Limitations

Evidence: Section 5, printed page 9; Appendix B.4, printed page 16.

The authors state that:
- Their experiments focus primarily on general-purpose models rather than fine-tuned models.
- Their study focuses on task-solving agentic systems.
- Cascade requires outputs that can be easily and accurately evaluated.
- More advanced verification methods add cost.

The paper does not explicitly identify handoff representation as a limitation. The missing handoff ablations are an observation from this audit, not an author-stated limitation.

## 9. Evidence Log

| Claim | Evidence location | Evidence status |
|---|---|---|
| SAS-first escalation to MAS | Section 4.2, printed page 9 | Direct |
| Correctness/quality verification trigger | Section 4.2, printed page 9 | Direct |
| Initial SAS cost included | Section 4.2, printed page 9 | Direct |
| Edge-level information overload | Section 3.3, printed page 6 | Direct |
| Path-level information loss during summarization | Section 3.3, printed page 6 | Direct |
| Cascade token-cost calculation | Appendix B.4, printed page 16 | Direct |
| Exact handoff payload | Not specified in inspected cascade description | Unresolved |
| Matched post-switch budgets | Not reported | Audit observation |
| Handoff representation ablation | Not reported | Audit observation |
| First-stage correctness-stratified handoff analysis | Not reported | Audit observation |

## 10. Audit Conclusion

### Existing contributions
- SAS-to-MAS cascade.
- Output-quality/correctness-based escalation.
- Explicit inclusion of initial SAS cost in the cascade cost model.
- Empirical evaluation across multiple task families.
- Analysis of information overload and information loss in multi-agent workflows.

### Overlapping claims we must not make
- Introducing SAS-to-MAS escalation.
- Introducing failure-triggered escalation.
- Introducing a cascade that accounts for initial SAS cost.
- Claiming that information loss and upstream information overload are previously unknown problems.

### Unexamined in this paper
- Controlled comparison of answer-only, summary, full-trace, and selective handoff.
- Fresh restart versus state transfer from the same SAS checkpoint.
- Matched post-switch budget comparisons.
- First-stage correctness-conditioned recovery analysis.
- Wrong-to-right and right-to-wrong transitions by handoff representation.

### Potential research contribution
A controlled, paired investigation of how alternative handoff representations affect downstream multi-agent recovery, accuracy, cost, and error propagation under matched post-switch budgets.

### Required design safeguards
- Same initial SAS checkpoint for all counterfactual conditions.
- Matched post-switch budgets.
- Include first-stage cost in total cost.
- Separate initially correct and initially incorrect SAS outputs.
- Measure wrong-to-right and right-to-wrong transitions.
- Evaluate accuracy and cost separately.
- Report handoff payload size and downstream consumption.
- Keep the trigger fixed in the primary experiment; study trigger quality separately.

## 11. Novelty Status

Promising but NOT VERIFIED.

This paper does not report the proposed controlled handoff-content ablation. However, this is only one prior-work audit. We must inspect related work on agent memory, context compression, state transfer, agent handoffs, and escalation before making a novelty claim.

No claim of publication-level novelty is authorized by this audit alone.
