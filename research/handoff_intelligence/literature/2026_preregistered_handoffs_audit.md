# Literature Audit 6: What Survives Preregistered Testing in Multi-Agent Handoffs?

## Bibliographic details

- Authors: Xiaobo Chen, Genliang Zhu, Ziyuan Wang, Chu Wang
- Title: What Survives Preregistered Testing in Multi-Agent Handoffs?
- arXiv: 2612.04274v1
- Submitted: 2 December 2026
- Primary source: https://arxiv.org/html/2612.04274
- Scope: Seven preregistered experimental layers, more than 8,000 workflows, nine models.

## 1. Research problem

The paper studies whether information is lost when an orchestrator decomposes a request across parallel subagents and later merges their outputs.

Its motivating failure is that individually valid subagent proposals can jointly violate a conditional requirement in the original request.

## 2. Research questions and factors

The study varies three interface factors:

1. Visibility: subagents receive the full original request or an orchestrator-written brief.
2. Handoff form: subagents return free-text summaries or structured records.
3. Merger rereading: the merger rereads the original request or relies on the handoff.

Requests include conditional requirements and declared distractors, with nominal lengths from 1k to 16k tokens.

## 3. Experimental protocol

- Exact scoring against a finite specification.
- No LLM judge for the primary conformance outcome.
- Whole-workflow token costs count every model call.
- Confirmatory banks use six structural lineages and three domains absent from development.
- Initial confirmatory models: Qwen3-8B and Llama-3.1-8B.
- Later layers include Qwen3.6-35B-A3B, GPT-5.6-luna, TravelPlanner-derived requests, fresh-root replications, and five new models.
- Seven layers v3–v9.
- More than 8,000 workflows and nine models across the complete study.

The authors define preregistration as hash-freezing the plan, collection code, and scoring code before the first test-model call in each layer. The plans are not on a public registry.

## 4. Main confirmatory findings

The initial confirmatory layer reported:
- Structured handoffs outperforming summaries by 17 percentage points.
- Full visibility performing worse than brief visibility in the pooled contrast.
- Merger rereading was inconclusive in the pooled primary contrast.

However, later investigation found that some Qwen summary workers had returned bare assignments rather than genuine summaries. Instrument effects therefore materially affected early findings.

With genuine summaries, the direction of the handoff-form effect reversed in the extension layer.

## 5. Replication and heterogeneity

The authors performed two independent fresh-root replications and a preregistered random-effects meta-analysis.

Findings:
- No pooled interface effect was statistically significant.
- Visibility and handoff-form effects were heterogeneous across root sets.
- Merger rereading was the only directionally consistent pooled effect, but it was not statistically significant after correction.
- The final five-model replication used equivalence tests with a ±10 percentage-point margin.
- Most tested interface contrasts were equivalent for the stronger tested models.

The results caution against universal claims about the superiority of one handoff representation.

## 6. Single-context baseline

The study includes a single agent that reads the entire request.

This baseline:
- Remained on the quality–cost frontier in every layer that included it.
- Was the cheapest arm in every model family.
- Was never dominated on quality and cost in the reported comparisons.
- Cost less than one-fifth of parallel designs for GPT-6.1 in the final replication.

The authors recommend starting from a single context and empirically demonstrating when orchestration complexity is worthwhile.

## 7. Cost and budget methodology

The authors count whole-workflow tokens and compare quality against total token cost.

This is not a matched post-switch compute-budget experiment. The study compares different decomposition and handoff interfaces for parallel workflows, not alternative recovery strategies after a completed single-agent failure.

The paper also does not measure latency benefits of parallelism or causally attribute losses to delegation versus merging.

## 8. Related-work boundaries

The paper explicitly discusses prior work on:
- Constraint loss at agent boundaries.
- Context compaction and structured channels.
- Handoff histories describing earlier errors.
- Coding-agent takeover with summaries and structured notes.
- Single-agent versus multi-agent architecture comparisons.

Therefore, generic claims about requirement loss, structured handoffs, or single-agent baselines are not novel.

## 9. Relationship to Handoff Intelligence

Already studied:
- Full request versus brief visibility.
- Summary versus structured handoff records.
- Merger rereading of the original request.
- Whole-workflow token accounting.
- Single-context versus parallel-agent quality–cost comparisons.
- Preregistered replications and exact outcome scoring.
- Heterogeneity of handoff effects across task sets and model families.

These cannot independently support a novelty claim.

## 10. Potentially distinct questions requiring verification

The paper does not directly evaluate:
- A completed single-agent first attempt followed by failure-triggered escalation.
- A common first-attempt checkpoint used to compare restart and multi-agent recovery.
- Equal post-switch compute budgets across restart and handoff conditions.
- Recovery outcomes stratified by first-attempt correctness.
- Wrong-to-right and right-to-wrong transitions after escalation.

These are candidate distinctions only. Their novelty must be tested against the other audited takeover, cascade, and trajectory-handoff papers.

## 11. Methodological lessons for our study

1. Preregister hypotheses, primary outcomes, exclusions, and analysis code before confirmatory runs.
2. Validate that the handoff manipulation actually occurred.
3. Freeze task roots and distinguish independent task structures from paraphrases or repeated seeds.
4. Use exact scoring wherever possible.
5. Count all model calls in end-to-end cost.
6. Include a strong single-context baseline.
7. Report task-set heterogeneity rather than assuming a universal handoff effect.
8. Preserve null results and use equivalence tests where a meaningful bound can be justified.
9. Track instrumentation failures and output truncation as outcomes, not silent exclusions.

## 12. Audit conclusion

This paper establishes that handoff-interface effects can be fragile, task-dependent, and instrument-sensitive. It also provides a strong methodological precedent for preregistration, fresh-root replication, exact scoring, whole-workflow cost accounting, and single-context baselines.

It does not directly test failure-triggered single-agent-to-multi-agent recovery against a fresh restart under matched post-switch budgets.

That distinction remains a candidate research gap, not a verified novelty claim.

## 13. Source-grounded evidence locations

Primary source: https://arxiv.org/html/2612.04274

- Abstract and Section 1: research problem, seven layers, and overall findings.
- Section 6: protocol and preregistered design.
- Section 7: initial confirmatory model results.
- Sections 8–13: sensitivity, extensions, fresh-root replications, meta-analysis, single-context baseline, and new-model replication.
- Section 14: interpretation, evidence boundaries, and validity.
- Appendices A–F: formal conditions, finite reference, reproduction details, and cell results.
