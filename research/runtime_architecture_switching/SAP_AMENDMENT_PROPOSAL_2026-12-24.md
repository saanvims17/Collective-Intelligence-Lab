# SAP Amendment Proposal — 2026-12-24

**Status:** Proposed for review. This memo does not amend the Statistical Analysis Plan, freeze confirmatory parameters, approve a pilot, or authorize model execution.

## Purpose

Translate the offline SAP review into concrete choices that can be approved before the methodological pilot and numerical sample-size calibration.

## Proposed decisions

### P1. Target-population estimand and hop-stratified sampling

**Proposal:** Use proportional allocation across the observed MuSiQue-Ans dev hop-count strata for the confirmatory sample, unless a later feasibility constraint makes this impractical. If disproportionate allocation is needed, prespecify population weights and use them in both the point estimator and task-cluster bootstrap.

**Rationale:** The primary estimand is intended to describe the average effect over the benchmark task population, not an artificially balanced distribution of hop counts. Proportional allocation makes the unweighted task-level mean align approximately with that target. The benchmark plan's 24-task illustration (12 two-hop, 8 three-hop, 4 four-hop) is descriptive only; it is not an approved N or sample-size recommendation.

**Guardrail:** Confirm the actual population stratum proportions from the pinned dataset before generating any future manifest. Never use gold decomposition metadata in model prompts or checkpoint contents.

### P2. Primary outcome terminology

**Proposal:** Name the primary outcome **operational task success**: a correct final answer produced under the frozen execution and resource policy. Keep the assignment-based rule that terminal technical/resource failures count as unsuccessful outcomes.

Report these components separately:
- valid-output Answer EM;
- technical completion rate;
- malformed, incomplete, refusal, and abstention rates;
- budget, timeout, and provider/runtime failure rates.

**Rationale:** The current SAP's failure rule measures operational reliability, not answer correctness conditional on a valid response. The terminology should match the actual composite outcome and prevent complete-case accuracy from silently replacing the primary result.

**Guardrail:** Retain answer EM as a separately reported outcome. Do not switch the primary outcome after seeing results.

### P3. Rescue and harm under independent stochastic execution

For task i, let C_i and D_i be the within-task mean correctness across the prespecified independent repetitions in C and D.

**Proposal:**
- Rescue_i = (1 - C_i) × D_i
- Harm_i = C_i × (1 - D_i)

Average these using the same task weights as the primary estimand and obtain uncertainty by resampling whole tasks.

**Rationale:** C and D executions share a checkpoint but their stochastic draws are not synchronized. Pairing replicate index does not identify a unique paired counterfactual. The proposed independent-draw definition avoids arbitrary replicate pairing and preserves Rescue_i - Harm_i = D_i - C_i.

### P4. Checkpoint-generation failures and eligibility

**Proposal:** Keep the C-versus-D estimand conditional on successful generation of a valid checkpoint, as the current methodology specifies, but report checkpoint-generation failures and reasons against all sampled tasks. Add a separate end-to-end pipeline success measure that counts checkpoint-generation failures as unsuccessful.

**Rationale:** Checkpoint generation occurs before C/D assignment. Its failures should not disappear from the operational picture, but they should not be mixed into the conditional C-versus-D estimand without changing the target population.

### P5. Retry-policy separation

**Proposal:** Preserve the strict no-retry rule for the Protocol 1.2 technical feasibility pilot. Treat the later methodological pilot and confirmatory retry rules as separately versioned protocol decisions. Never automatically retry ambiguous post-dispatch outcomes.

## Decisions requested before editing the governing SAP

1. Approve or reject proportional hop-stratum allocation as the default target-population design.
2. Approve or reject operational task success as the primary outcome, with valid-output Answer EM reported separately.
3. Approve or reject the independent-draw rescue/harm definitions above.
4. Approve or reject the conditional checkpoint-eligible estimand plus an all-sampled-task checkpoint-pipeline measure.

## Work that remains blocked

- No dataset resampling or manifest regeneration.
- No prompt, model, resource, or analysis-rule changes to the frozen Protocol 1.2 technical pilot.
- No live model inference.
- No methodological-pilot execution until its own protocol and approval are complete.
- No confirmatory N, repetition count, minimum effect of interest, or stopping rule is selected here.

## Next step

Once these analysis-definition choices are approved, update the governing SAP and decision log in a single traceable amendment. Then design the separate methodological pilot to estimate nuisance quantities and simulate the exact task-level analysis before freezing confirmatory N and repetitions.
