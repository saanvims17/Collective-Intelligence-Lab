# Literature Audit 7: What Gets Lost in a Handoff? Query Awareness and Information Reuse Across Questions

## Bibliographic details

- Authors: Fabio Zheng, Hang Li, Guido Zuccon, Bevan Koopman
- Title: What Gets Lost in a Handoff? Query Awareness and Information Reuse Across Questions
- arXiv: 2612.16320v1
- Submitted: 10 December 2026
- Venue note: Accepted as a short paper at ECIR 2027
- Primary source: https://arxiv.org/abs/2612.16320
- PDF: https://arxiv.org/pdf/2612.16320

## 1. Research problem

The paper studies the tension between immediate task utility and future information reuse in agent handoffs.

A query-aware summary is optimized for the current question. It may omit evidence that appears irrelevant to that question but is required by later, unanticipated questions.

The authors call the resulting loss in held-out question performance the held-out gap.

## 2. Research questions

The study investigates:
1. Whether query-aware summaries improve immediate question answering.
2. Whether query-aware summaries reduce performance on held-out questions.
3. Whether increasing summary word budgets closes the held-out gap.
4. Whether extractive sentence selection mitigates the gap.
5. Whether the pattern persists across answerer models and successive handoffs.

## 3. Experimental protocol

Two agent roles:
- Summarizer: receives a source paper and creates a handoff summary.
- Answerer: receives only the summary and one evaluation question; it cannot access the source paper.

Conditions:
- Generic summarizer sees only the source paper.
- Query-aware summarizer sees the source paper and current question.
- Neither summarizer sees held-out questions.

Both conditions receive the same instructions and maximum word limit, differing only in whether the current question is provided.

## 4. Dataset and models

- Dataset: 200 complete QASPER papers.
- Questions: 780 answerable questions.
- Each paper has 3–6 answerable questions.
- Each question serves as a current question; remaining questions are held out.
- Primary summarizer and answerer: Mistral-Small-3.2-24B.
- Secondary answerer: Qwen3-32B.
- A separate Phi-4 model is used for secondary answer-quality judgment.

The generic summary for a paper is reused across its current questions. A separate query-aware summary is generated for each current question.

## 5. Summary methods and budgets

Two methods:
1. Abstractive generated summaries.
2. Extractive sentence selection, copying source sentences verbatim.

Six maximum word budgets:
- 96
- 120
- 144
- 176
- 208
- 256

Budgets are calibrated on 40 QASPER papers. Both summary types may use less than the maximum.

## 6. Metrics and statistical analysis

Primary metric:
- Token F1 between generated answer and reference answer.

Secondary metric:
- Phi-4 judgment of whether the answer conveys the same fact as the reference.

The authors also report retention, defined as the share of the full-source improvement over no-summary performance preserved by a summary.

For each paper and current question, generic and query-aware summaries are evaluated on the same current and held-out questions.

Confidence intervals use 2,000 paired bootstrap resamples of papers. Holm correction is applied across the six budget tests.

## 7. Main results

Generated query-aware summaries:
- Improve performance on the immediate current question.
- Underperform generic summaries on held-out questions at every tested budget.

Mean held-out F1 difference (query-aware minus generic):
- −0.082
- 95% confidence interval: [−0.094, −0.069]
- Statistically significant at every tested budget after Holm correction.

As the word budget increases from 96 to 256:
- Held-out gap widens from −0.052 to −0.108.
- Generic summaries benefit more from additional capacity.
- Increasing the budget does not close the gap.

At 256 words:
- Generic summary retention: 61%.
- Query-aware summary retention: 25%.

The Phi-4 judgment metric corroborates the held-out deficit.

## 8. Evidence coverage analysis

The authors measure lexical recall of annotated evidence passages.

Query-aware summaries retain less evidence outside the current question's supporting passage.

The held-out deficit is observed for evidence that is disjoint but nearby as well as evidence located farther away. The result is not limited to distant passages.

The authors interpret this as evidence that query-aware summarization omits material outside the immediate query's scope.

## 9. Extractive selection

Extractive sentence selection narrows the held-out gap:
- Mean selection-based gap: −0.007 [−0.019, +0.006].
- Mean generated-summary gap: −0.082 [−0.094, −0.069].

However, selection-based summaries have lower absolute performance and lower retention than generated summaries.

A smaller gap therefore does not mean that extractive selection is the best overall handoff method.

## 10. Robustness checks

### Matched summary length

The authors match generic summaries to query-aware summaries within 15% of query-aware summary length. This succeeds for 85% of query-aware summaries.

The held-out gap remains:
- −0.070 [−0.083, −0.057].

### Different answerer

With Qwen3-32B:
- Generated-summary held-out gap: −0.078 [−0.088, −0.068].
- Selection-based gap: −0.022 [−0.031, −0.011].

The authors caution that these estimates do not alone establish a significant difference between answerer models.

### Successive handoffs

On 50 papers, summaries are passed through five successive handoffs at budgets of 96 and 256 words.

Each later summarizer receives only the preceding summary. Query-awareness condition, current question, and budget remain fixed.

The held-out gap persists at every evaluated depth. Whether the same result holds when the question changes along the chain remains open.

## 11. Author-stated limitations and open questions

The authors identify:
- A single corpus, QASPER.
- Specific summarizer-answerer model pairings.
- Answerers cannot reopen source documents.
- Future work should study changing questions across handoffs.
- Future work should explore instructions that preserve information for later use.

These limitations are distinct from the audit's observations about possible applications to agent recovery.

## 12. Relationship to Handoff Intelligence

Already studied:
- Generic versus query-aware summaries.
- Immediate-task performance versus held-out information reuse.
- Word-budget effects.
- Matched-length summary comparisons.
- Extractive versus abstractive handoffs.
- Repeated compression across successive handoffs.
- Evidence coverage and omission outside the current task's scope.

These cannot independently support a novelty claim.

## 13. Potentially distinct questions requiring verification

The paper does not directly study:
- Handoffs from a failed single-agent attempt.
- Preserving failure evidence, attempted actions, and verified intermediate state for a recovery agent.
- Multi-agent recovery compared with fresh restart.
- Equal post-switch compute budgets.
- End-to-end accounting including sunk first-stage cost.
- Recovery success stratified by first-attempt correctness.

A recovery-oriented handoff may need to preserve information for the successor's evolving decisions rather than a fixed current question. This is a possible research direction, not a verified novelty claim.

## 14. Methodological lessons

1. Evaluate immediate task performance and held-out reuse separately.
2. Use matched budgets and matched-length controls where possible.
3. Measure evidence coverage, not only answer quality.
4. Evaluate repeated handoffs to detect cumulative information loss.
5. Test more than one answerer model.
6. Report absolute performance alongside relative gaps.
7. Avoid interpreting a smaller gap as better performance when absolute quality is lower.

## 15. Audit conclusion

This paper establishes that query-aware handoff summaries can improve immediate task performance while damaging future information reuse. Increasing word budgets does not eliminate this trade-off.

It substantially overlaps any proposed generic-versus-query-aware summary comparison or evaluation of handoff information reuse.

It does not directly evaluate failure-conditioned agent recovery, fresh restart baselines, multi-agent successors, or matched post-switch budgets.

Those distinctions remain candidate research gaps only. Further literature review and experimental-design verification are required.

## 16. Source-grounded evidence locations

Primary source: https://arxiv.org/pdf/2612.16320

- Pages 1–2: motivation, related work, and contributions.
- Pages 3–4: handoff protocol, QASPER dataset, models, budgets, and evaluation.
- Pages 4–5: main held-out gap and evidence-coverage results.
- Pages 5–6: extractive selection, matched-length control, answerer robustness, and successive handoffs.
- Page 7: conclusion and limitations.
