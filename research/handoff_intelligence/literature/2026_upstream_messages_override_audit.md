# Literature Audit: When Upstream Messages Override Correct Answers

## Paper details

- Title: When Upstream Messages Override Correct Answers: A Controlled Study of Multi-Agent LLM Collaboration
- Authors: Yaxin Gong et al.
- arXiv: 2609.36855
- Version/date to verify: v1, 29 September 2026
- Primary source: https://arxiv.org/abs/2609.36855
- Audit status: Initial review; full-paper verification pending.

## 1. Research problem

Record the exact problem statement and distinguish:
- Harm from incorrect upstream messages.
- Benefit from useful upstream messages.
- Downstream answer changes despite access to independent evidence.
- The authors' operational definition of answer substitution.

## 2. Research questions and hypotheses

Extract the authors' exact research questions and hypotheses, if explicitly stated.
Do not invent formal hypotheses if the paper does not state them.

## 3. Experimental design

Verify:
- Benchmarks and task types.
- Upstream agent models.
- Downstream receiver models.
- Number of receiver runs and repeated trials.
- Message construction and source.
- Evidence supplied to the receiver.
- Whether the receiver's task and evidence remain fixed across conditions.
- Randomization, controls, and evaluation procedure.

## 4. Experimental conditions

Document each condition precisely:
- No message.
- Original upstream message.
- Opposite-conclusion message.
- Any additional evidence/no-evidence or control conditions.

Clarify whether the opposite-conclusion message is naturally generated or experimentally manipulated.

## 5. Outcome definitions

Extract exact definitions for:
- Wrong-to-right transitions.
- Right-to-wrong transitions.
- Independently solvable cases.
- Answer substitution.
- Message value / marginal communication effect.
- Any confidence or reliability measures.

Record denominators and aggregation procedures for reported percentages.

## 6. Main findings

For every quantitative claim, record:
- Exact result.
- Denominator.
- Benchmark and receiver.
- Table/figure/section/page.
- Whether the result is pooled or a maximum across conditions.

Do not generalize a maximum result to all tasks or models.

## 7. Causal controls and robustness

Inspect:
- Conclusion reversal.
- Minimal-edit controls.
- Source-label controls.
- Timing controls.
- Repeated-run controls.
- Evidence availability controls.
- Any alternative explanations discussed by the authors.

Separate demonstrated causal effects from proposed mechanisms.

## 8. Cost and resource accounting

Determine whether the paper reports:
- Input and output tokens.
- API or monetary cost.
- Matched inference budgets.
- Latency.
- Cost of message generation.
- Cost of downstream recovery.

Mark unreported quantities explicitly.

## 9. Limitations and generalizability

Extract author-stated limitations:
- Task types.
- Evidence assumptions.
- Model coverage.
- Message format.
- Single handoff versus iterative collaboration.
- External validity.
- Any other limitations.

Distinguish author-stated limitations from audit observations.

## 10. Comparison with Handoff Intelligence

| Proposed experiment | Evidence in this paper | Overlap assessment |
|---|---|---|
| No-message baseline | Verify | Pending |
| Original-message handoff | Verify | Pending |
| Incorrect-message intervention | Verify | Pending |
| Answer-only payload | Verify | Pending |
| Summary payload | Verify | Pending |
| Full-trace payload | Verify | Pending |
| Selective-state payload | Verify | Pending |
| Fresh restart after failed SAS attempt | Verify | Pending |
| Shared first-stage checkpoint | Verify | Pending |
| Matched post-switch budget | Verify | Pending |
| Total cost including first-stage attempt | Verify | Pending |
| First-stage correctness-stratified analysis | Verify | Pending |
| Rescue and harm under alternative payloads | Verify | Pending |

## 11. Evidence log

| Claim | Exact source location | Evidence / quotation | Confidence |
|---|---|---|---|
| | | | |

## 12. Audit conclusion

- What is already established?
- What proposed claims must be removed or narrowed?
- What exact experimental distinction remains?
- Does this paper invalidate, narrow, or leave open the candidate research gap?

Novelty status: NOT VERIFIED until the full paper and appendices are inspected and compared against the complete literature matrix.

## 13. Full-paper audit: verified research problem and design

Primary source inspected:
https://arxiv.org/html/2609.36855

Paper version: arXiv:2609.36855v1, 29 September 2026.

### 13.1 Research problem

The paper investigates whether an upstream agent's message can cause a downstream agent to abandon an answer that it could produce correctly using independent evidence.

The authors distinguish:
- Helpful communication: the message improves an otherwise incorrect downstream answer.
- Harmful communication: the message causes an otherwise correct downstream answer to become incorrect.
- Answer substitution: the receiver changes to the specific incorrect answer contained in the upstream message.

The study is explicitly about message effects in a two-node draft-review handoff.

### 13.2 Research questions

The paper states three research questions:

RQ1: When the upstream errs, does the message turn from helpful to harmful?

RQ2: Is the displacement directional? On items the receiver can answer correctly alone, does the message cause it to switch to the peer's specific wrong answer, not merely a random error?

RQ3: Does the answer follow message content? Holding evidence constant and reversing the peer conclusion, does the receiver's answer shift accordingly?

### 13.3 Experimental architecture

The paper studies a single message reception in a draft-review handoff:
- An upstream agent produces a message on a subtask.
- A downstream agent receives the message and task-relevant independent evidence.
- The downstream agent produces a final answer.

The authors describe this as a common building block of sequential multi-agent pipelines.

This is important prior work for our proposed SAS-to-MAS escalation research. We cannot claim that controlled two-agent handoff, message visibility manipulation, or downstream message influence is novel.

### 13.4 Main factorial design

The authors vary two binary factors:
1. Independent evidence: present or absent.
2. Peer message: shown or hidden.

This yields four conditions per item.

Message value is defined as:

tau(s) = Accuracy_shown(s) - Accuracy_hidden(s)

The evidence-message interaction is:

Gamma = tau(no evidence) - tau(with evidence)

A positive Gamma indicates that independent evidence reduces the marginal value of the peer message.

### 13.5 Operational definition of substitution

Substitution occurs when:
- The upstream message contains an incorrect answer.
- The receiver would answer correctly without that message.
- After receiving the message, the receiver switches to the peer's specific wrong answer.

An item is classified as independently solvable if the receiver answers correctly in at least two of three independent evidence-only runs (k=3 majority vote).

### 13.6 Benchmarks and models

Five benchmarks:
- BIRD: SQL generation, n=150.
- HotpotQA: multi-hop question answering, n=200.
- LBMusique: multi-hop question answering, n=160.
- 2WikiMultiHopQA: multi-hop question answering, n=120.
- DROP: reading comprehension, n=120.

Primary upstream model: GPT-4o-mini.
Additional upstream models: GPT-5.4, Kimi-k2.6 and Qwen-plus.

Five downstream receivers:
- GPT-4o-mini.
- DeepSeek-v3.2.
- Kimi-k2.6.
- GLM-5.
- Qwen3.6-plus.

The paper reports temperature 0 for all runs.

### 13.7 Additional controlled manipulations

The paper also evaluates:
- Original upstream messages.
- Messages with reversed conclusions.
- Minimal-edit conclusion changes.
- Alternative source labels.
- Delayed message receipt.
- Matched second-inference-call controls.
- Alternative scoring procedures.
- Recovery interventions, including message removal, generic warnings, error-location information, reasoning without the draft answer, and receiver replacement.

These experiments create substantial overlap with broad claims about message reliability, answer anchoring, selective communication, and recovery.

### 13.8 Initial audit conclusion

The paper directly establishes that a two-agent handoff can be studied through controlled message visibility and message-content interventions.

It does not, in the inspected main-paper design, compare a completed failed SAS attempt against a fresh restart and multiple alternative representations of that same first-stage state under a matched post-switch budget.

That is a candidate distinction, not a verified novelty claim. Appendix and limitation audits remain pending.
