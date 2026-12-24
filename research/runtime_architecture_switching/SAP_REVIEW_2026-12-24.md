# Statistical Analysis Plan Review — 2026-12-24

**Scope:** Offline methodological review of `statistical_analysis_plan.md`, `methodology.md`, `experiment_design.md`, and `benchmark/benchmark_plan.md`.

**Status:** Review memo; recommendations only. This memo does not amend the SAP, freeze numerical parameters, approve a protocol stage, or authorize model execution.

## Overall assessment

The SAP already has a sound high-level structure:

- one primary estimand and one primary D-versus-C contrast;
- benchmark task as the independent sampling unit;
- a shared immutable checkpoint for C and D;
- repeated stochastic executions treated as nested measurements, not new independent tasks;
- task-level weighting and task-clustered uncertainty;
- explicit failure, retry, missingness, rescue/harm, multiplicity, and sensitivity-analysis sections;
- pilot-based selection of the minimum effect of interest, confirmatory task count, and repetitions before confirmatory collection.

The primary analysis should remain the task-level marginal risk difference. Do not replace it with an unclustered execution-level test.

The SAP is a prespecified framework, not yet a numerically complete confirmatory plan. Confirmatory N, repetitions, minimum effect of interest, randomization seed, and stopping rules remain open.

## Issues to resolve before numerical freeze

### 1. Align the estimand with stratified sampling

The benchmark plan describes hop-stratified sampling, and the technical pilot intentionally samples one task from each hop stratum. The SAP currently specifies an unweighted mean of task-level differences.

An unweighted mean estimates the average effect under the realized sampling distribution. If the confirmatory sample deliberately oversamples some hop strata relative to their population prevalence, that estimand will not equal the average effect over the full MuSiQue-Ans dev population.

Before confirmatory sampling, choose and document one of:

1. proportional allocation, so the sample approximately preserves the target population's hop-stratum proportions; or
2. disproportionate stratified allocation with prespecified inverse-probability/population weights in the primary estimator and bootstrap.

Do not decide the weighting rule after observing outcomes. The three-task technical feasibility sample is not suitable for estimating population effects under either approach.

### 2. Make rescue and harm independent of arbitrary replicate pairing

The SAP pairs C and D executions by bookkeeping replicate index but correctly states that stochastic draws are not synchronized. The difference in mean accuracy is well-defined and unaffected by this bookkeeping pairing. However, the separate rescue and harm proportions can depend on the arbitrary pairing of independent stochastic draws.

Recommendation: retain the current D-minus-C risk difference as primary. For rescue/harm, define the stochastic coupling explicitly. A clean option is to estimate within each task:

- rescue probability: (1 - C_i) × D_i
- harm probability: C_i × (1 - D_i)

where C_i and D_i are the respective within-task mean correctness probabilities across repetitions. Average these task-level quantities using the same prespecified task weights as the primary estimand. This corresponds to independent draws from the two arm-specific execution distributions and preserves rescue minus harm = D_i - C_i. Report uncertainty by resampling whole tasks.

If the study instead retains replicate-index pairing, label rescue/harm as pairing-convention-dependent descriptive statistics and do not interpret them as uniquely identified paired counterfactual events.

### 3. Name the primary outcome precisely when technical failures count as incorrect

The SAP assigns terminal execution failures and budget halts an incorrect outcome under an intention-to-treat-by-assignment rule. This is defensible for operational reliability, but it combines answer correctness and the ability to complete under the frozen runtime/resource policy.

Recommendation: name the primary outcome **operational task success** (correct final answer produced under the frozen execution policy). Also report separately:

- answer EM among valid scored outputs;
- technical completion rate;
- malformed/incomplete/refusal rate;
- budget/timeout/provider failure rate.

Keep the intention-to-treat operational outcome primary if that is the intended research claim. Do not silently switch to complete-case answer accuracy.

### 4. Distinguish target-population eligibility from checkpoint-generation success

The current SAP defines the target population as eligible tasks for which the fixed checkpoint procedure successfully produces a valid checkpoint. This is a conditional target population and can exclude tasks on which the initial C1 checkpoint procedure fails.

Retain that definition only if it is the intended scope. In all cases, report the checkpoint-generation failure rate and reasons against all sampled tasks. Do not use initial answer correctness or downstream outcomes to determine eligibility. Consider a separate end-to-end pipeline success measure that includes checkpoint-generation failures, without conflating it with the conditional C-versus-D estimand.

### 5. Freeze the technical-pilot versus methodological-pilot retry distinction

The Protocol 1.2 technical pilot is explicitly no-retry. The SAP permits at most one retry for a narrowly defined transient error in a later confirmatory execution. Preserve this distinction in the final protocol: retry behavior must be versioned, tested, resource-accounted, and identical across arms where applicable. Ambiguous post-dispatch outcomes must never be retried automatically.

## Recommended order of work

1. Resolve the four analysis-definition issues above in the SAP and decision log.
2. Complete the separate methodological pilot under its own approved protocol.
3. Estimate task heterogeneity, within-task stochastic variability, technical failure rates, and cost.
4. Select the minimum effect of interest based on substantive relevance, not the observed pilot effect.
5. Simulate the exact weighted/unweighted task-level analysis and choose N and repetitions for at least 80% power (90% preferred if feasible), while reporting expected interval width.
6. Freeze analysis code, seeds, exclusions, retry policy, and stopping rules before confirmatory collection.

## Guardrails

- The failed three-task technical execution is engineering evidence only; it is not an efficacy dataset.
- Do not pool technical-pilot observations into confirmatory analysis after protocol tuning.
- Do not treat repeated runs as independent tasks.
- Do not report a non-significant underpowered result as evidence of no effect.
- No model calls, benchmark reruns, manifest regeneration, or approval-state changes were performed for this review.

## Conclusion

The existing SAP is substantially developed and its primary estimand/analysis hierarchy is appropriate. The highest-priority statistical refinement is the target-population weighting rule under hop-stratified sampling, followed by a well-defined rescue/harm estimand. The operational outcome terminology and checkpoint eligibility scope should also be made explicit before numerical sample-size calibration.
