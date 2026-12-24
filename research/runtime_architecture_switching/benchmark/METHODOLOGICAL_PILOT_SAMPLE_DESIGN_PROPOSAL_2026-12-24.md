# Methodological Pilot Sample-Design Proposal — 2026-12-24

**Status:** Proposed design for user review. Not approved for manifest generation or model execution.

## 1. Purpose and boundary

The methodological pilot estimates nuisance quantities needed to design the later confirmatory D-versus-C study: task-level heterogeneity, within-task execution variability, operational failure rates, independent-draw rescue/harm, and runtime/resource distributions.

It is not a confirmatory efficacy test. Its observed D-minus-C effect must not be used to select the minimum effect of interest, and pilot tasks/results must not be silently pooled into the confirmatory analysis.

This is separate from the three-task technical feasibility pilot. Do not reuse the technical-pilot manifest, seed, approval config, or evidence.

## 2. Frozen target population and strata

- Benchmark: MuSiQue-Ans development split only; keep the official test split untouched.
- Verified dev population recorded in the benchmark plan: 2,417 eligible answerable records.
- Hop strata: 2-hop = 1,252; 3-hop = 760; 4-hop = 405.
- Sampling: proportional stratified random sampling by decomposition length, using the same approved task weights as the SAP.
- One valid checkpoint per sampled task; checkpoint generation is performed without access to gold answers, aliases, support labels, or decomposition content.
- The C-versus-D estimand remains conditional on successful valid-checkpoint generation. Report checkpoint-generation failures separately and include them as failures in the end-to-end pipeline measure.

The stratum counts and dataset SHA-256 must be revalidated against the actual local dev file before any manifest is created. The aggregate counts above are not a substitute for local provenance verification.

## 3. Candidate design for calibration

**Recommended candidate:** 24 independent tasks, with 3 independent executions per arm (C and D) per task.

Proportional allocation under the currently recorded population is:
- 2-hop: 12 tasks
- 3-hop: 8 tasks
- 4-hop: 4 tasks

The candidate is intentionally a calibration design, not a powered test of the treatment effect. Twenty-four independent tasks provide representation across all three strata while keeping the local-Qwen workload bounded. Three repetitions per arm provide an initial within-task execution-variability estimate; the resulting estimates will be imprecise and must be accompanied by uncertainty intervals. If resource capacity permits, increasing repetitions is preferable to adding many executions to only a few tasks only when within-task stochastic variability is the dominant unknown; if task heterogeneity is dominant, additional independent tasks are more valuable. The pilot is intended to estimate both, so the final choice should be checked against a simulation/sensitivity grid before approval.

Do not treat 24 tasks or 3 repetitions as statistically optimal, confirmatory, or already approved. A 24-task sample is not a power calculation.

## 4. Execution and call-budget arithmetic

For the one-step post-checkpoint allocation described in the current experiment design, each C execution has 4 generation-call opportunities and each D execution has 3 agent calls plus 1 aggregator call (4 total). With N tasks and r independent executions per arm:

`post_checkpoint_calls = N * 2 * r * 4`

For the candidate N=24, r=3 design:
- C executions: 72
- D executions: 72 (216 individual agent/aggregator generation calls)
- Total post-checkpoint generation calls: 576
- Checkpoint-generation calls: additional, determined by the frozen checkpoint step procedure (do not assume one call unless the implementation confirms it).
- Any approved retry policy would change the upper bound; this proposal assumes **no retries** for the methodological pilot.

If the checkpoint procedure or post-checkpoint step count changes, recompute the call budget before approval. Equal C/D call opportunities and token ceilings do not imply equal wall-clock time or internal computation.

## 5. Repetition and retry policy

- Use 3 independent executions per arm per task as the candidate calibration setting.
- Randomize C/D execution order within each task using a recorded seed.
- Each execution starts from a fresh isolated branch from the same immutable checkpoint.
- Replicate indices are bookkeeping labels only.
- No automatic retries in this methodological pilot. A dispatched request with ambiguous completion/charge is recorded as a technical failure and its budget reservation is retained. Do not replace failed tasks or executions after observing outcomes.
- This is a pilot-specific stricter rule; it does not silently rewrite the general SAP retry rule or the technical-pilot policy.

## 6. Calibration outputs

Report, without efficacy claims:
- per-arm operational task-success rates and valid-output Answer EM;
- task-level C_i and D_i distributions;
- task-level D_i-C_i variance and between-task heterogeneity;
- within-task execution variability;
- independent-draw rescue and harm estimates using the approved formulas;
- checkpoint-generation success and end-to-end pipeline success;
- malformed output, refusal/abstention, timeout, runtime/provider failure, and budget-halt rates;
- actual input/output usage, call counts, generation/evaluation latency, and local-compute accounting;
- uncertainty intervals using whole-task resampling.

Do not tune the confirmatory minimum effect of interest from the observed pilot treatment effect.

## 7. Required pre-manifest decisions and checks

Before generating any manifest, explicitly approve or revise:
1. Sample size N=24.
2. Proportional allocation 12/8/4, after local revalidation of population counts.
3. Repetitions r=3 per arm per task.
4. No-retry pilot policy and ambiguous-failure accounting.
5. Branch-order randomization seed and sampling seed (must be distinct, recorded, and frozen).
6. Checkpoint step count and resulting total generation-call ceiling.
7. Per-condition aggregate token ceilings, per-call limits, timeout, concurrency, and maximum local-compute budget.
8. Manifest path and dataset SHA-256 verification procedure.

The existing `sample_musique_stratified.py` is deliberately hard-bound to the three-task technical pilot (protocol 1.1, fixed seed, model/runtime, and one-task-per-stratum allocation). **Do not reuse it for this methodological pilot.** A separate generic, approval-gated manifest path and tests must be implemented after the design is approved; changing the technical-pilot sampler would risk weakening its historical safety boundary.

## 8. Execution boundary

This proposal does not authorize:
- generating or modifying a sampling manifest;
- running checkpoint generation or any Qwen/Ollama inference;
- using the existing technical-pilot approval config;
- starting the confirmatory experiment.

A complete versioned methodological-pilot protocol and a fresh, explicit approval for this separate stage are required before execution.
