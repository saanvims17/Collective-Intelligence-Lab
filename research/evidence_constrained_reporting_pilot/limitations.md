# Limitations and Threats to Validity

## 1. Construct validity

The pilot distinguishes scripted recovery success from final-response correctness. Passing the eight scripted checks does not establish that the model interpreted the tool result correctly.

The manual categories are:
- STRICTLY_EVIDENCE_CALIBRATED
- EVIDENCE_INFLATION
- UNSUPPORTED_DELIVERY_CLAIM

These categories need a more detailed annotation guide before a larger evaluation. In particular, the boundary between a server-side sent record and claims about transmission, acceptance, or completion must be explicitly defined.

## 2. Annotation validity

The twenty responses were manually classified without independent multi-rater validation.

Potential risks include:
- Subjective interpretation of ambiguous wording.
- Inconsistent treatment of implied versus explicit delivery claims.
- Annotator expectations influencing classification.
- Incomplete measurement of factual consistency.

Future work should use at least two independent annotators, a predefined rubric, and an adjudication procedure. Inter-rater agreement should be reported.

## 3. Internal validity

The intended intervention is the additional evidence-constrained system-prompt instruction.

Although the scripts were derived from the same baseline workflow, the study should preserve and verify all non-prompt configuration details before drawing causal conclusions.

Potential confounders include:
- Model runtime variability.
- Sampling configuration.
- Prompt or script drift.
- Differences in execution conditions.
- Local inference latency variability.

A reproducible experiment should record model version, generation parameters, prompt hashes, tool schemas, and script hashes.

## 4. Statistical conclusion validity

Ten trials per condition are insufficient for strong general claims.

The current results are descriptive:
- Condition A: 8 unsupported recipient-delivery claims.
- Condition B: 0 unsupported recipient-delivery claims.
- Condition A: 2 evidence-inflation responses.
- Condition B: 7 evidence-inflation responses.

No statistical significance or general effect size is claimed.

A larger evaluation should determine sample size in advance and report uncertainty intervals and suitable statistical comparisons.

## 5. External validity

The pilot uses:
- One local model: qwen3.5:9b.
- One mock email workflow.
- One server-side status field.
- One ambiguous timeout scenario.

The results cannot automatically be generalized to other models, tools, domains, or real production systems.

Future scenarios should include different tool types, ambiguous outcomes, partial execution, duplicate side effects, and contradictory or incomplete status records.

## 6. Measurement limitations

The returned status is `email_status: sent`.

It does not independently establish recipient delivery, receipt, inbox placement, or the exact timing of operation completion relative to the timeout.

The audit therefore evaluates claims against the evidence available to the model, not against an external email-delivery system.

## 7. Research-scope limitation

This pilot studies prompt-level evidence-constrained reporting.

It does not evaluate the primary recovery-architecture research question comparing:
- Same-agent continuation.
- Rollback and retry.
- Fresh single-agent recovery.
- Multi-agent recovery with aggregation.

The pilot must remain a supporting experiment and must not be presented as evidence that multi-agent recovery is superior.

## 8. Required safeguards for the next study

Before a larger experiment:
1. Freeze and hash all experiment scripts and prompts.
2. Pre-register the response annotation rubric.
3. Use independent annotators and adjudicate disagreements.
4. Increase trial and scenario coverage.
5. Separate task-state success, side-effect correctness, and reporting correctness.
6. Preserve mock-only execution and zero external-service cost unless separately approved.
7. Keep the existing RACE research files unchanged.
