# SAP and Methodological-Pilot Consistency Review — 2026-12-24

**Status:** Historical consistency review. CR-01 through CR-03 were resolved by explicit user decisions on 2026-12-24 and incorporated into the governing documents. CR-04 through CR-07 are reconciled in the updated documents. This review does not authorize execution.

## Executive finding

The SAP amendment proposal and methodological-pilot draft are directionally aligned, but the governing `statistical_analysis_plan.md` still contains several definitions that conflict with the newer proposals. These must be reconciled before the methodological-pilot protocol can be called final.

## Conflict register

| ID | Governing SAP currently says | New proposal/draft says | Required resolution |
|---|---|---|---|
| CR-01 Primary outcome | MuSiQue Answer Exact Match (EM) is the primary outcome; terminal failures are scored incorrect under an intention-to-treat assignment rule. | Operational task success is proposed as primary, with valid-output Answer EM and technical completion reported separately. | Decide whether the primary estimand is answer correctness under assigned execution (where technical failures count 0) and name it operational task success. Preserve valid-output EM as a component outcome. Define treatment of malformed output, abstention, timeout, budget halt, and verified infrastructure outage consistently. |
| CR-02 Task weighting | Primary estimate is unweighted mean over tasks. | Proportional hop-stratum sampling is proposed to approximate the benchmark population; if disproportionate, use population weights. | Either approve proportional allocation and retain equal task weights, or approve disproportionate allocation and specify inverse/design weights. The estimator and bootstrap must use the same task weights. |
| CR-03 Rescue/harm | Defines rescue/harm by pairing C and D executions using replicate index, then estimates proportions across paired execution records. It acknowledges draws are not synchronized. | Defines rescue/harm as independent-draw probabilities using task-level means: R_i=(1-C_i)D_i and H_i=C_i(1-D_i). | Choose one estimand. The independent-draw definition avoids arbitrary pairing of unsynchronized stochastic draws and satisfies R_i-H_i=D_i-C_i. Remove replicate-index pairing as a rescue/harm interpretation if this is approved. |
| CR-04 Pairing language | Calls replicate-index pairing “checkpoint pairing,” but says it is not common-random-number pairing. | Methodological-pilot draft explicitly says not to pair replicate indices as synchronized stochastic counterfactuals. | Retain task/checkpoint blocking and randomized execution order. Replicate indices may be bookkeeping labels only; do not interpret them as paired counterfactual draws. |
| CR-05 Checkpoint eligibility | Target population is eligible tasks for which the fixed procedure successfully produces a valid checkpoint; checkpoint-generation failure rate is reported. | Amendment proposal retains conditional C/D estimand and adds an end-to-end pipeline success measure over all sampled tasks. | This is largely compatible. Explicitly add the end-to-end pipeline measure while preserving conditional C/D estimand. Ensure checkpoint failures are not silently excluded from the operational pipeline denominator. |
| CR-06 Retry policy | General SAP permits at most one retry for an explicit transient provider error, under frozen policy; ambiguous failures are not retried. | Methodological-pilot draft proposes no automatic retries and requires explicit approval for any retry. | State clearly that the methodological-pilot protocol may impose a stricter no-retry policy than the general SAP. The technical pilot's no-retry rule remains separate. Do not let general SAP retry language implicitly authorize retries in a pilot protocol. |
| CR-07 Primary uncertainty | Task-cluster bootstrap of task-level D_i-C_i; paired randomization/permutation sensitivity if exchangeability is defensible. | Same task-level resampling principle. | Compatible, provided all resampling and point estimates use the same task weights and the bootstrap resamples whole tasks with all repetitions intact. |

## Recommended governing definitions (subject to approval)

### Primary outcome

For each assigned execution, define operational task success as 1 only when a valid final answer is produced and scores correct under the frozen Answer EM rule. Define it as 0 for incorrect answers and prespecified terminal execution failures (including malformed/incomplete outputs, refusals/abstentions on answerable tasks, timeouts, and budget halts). Report valid-output Answer EM and each technical failure category separately.

This definition is an assignment-level operational reliability outcome. Do not describe it merely as answer correctness conditional on a valid output.

### Task-level estimator

For each task i, calculate C_i and D_i as the mean operational task-success outcome over the fixed r executions in each arm. Define Delta_i=D_i-C_i. Estimate the target-population effect as a weighted mean:

`tau_hat = sum_i w_i Delta_i / sum_i w_i`

For proportional allocation, w_i may be equal. For disproportionate allocation, weights must be derived from the frozen target-population stratum proportions and sampling design. Do not choose weights after viewing outcomes.

### Rescue and harm

Use independent draws from the arm-specific stochastic execution distributions at the same task/checkpoint:

`R_i = (1-C_i)D_i`

`H_i = C_i(1-D_i)`

Then `R_i-H_i = D_i-C_i`. Average R_i and H_i with the same task weights as the primary estimator. Obtain uncertainty by resampling whole tasks, retaining all within-task C/D executions.

Do not report the fraction of arbitrary replicate-index pairs as though they were synchronized counterfactuals. If paired-index rescue/harm is retained as an auxiliary descriptive statistic, label it explicitly as bookkeeping-pair dependent and non-primary; the preferred approach is to omit it.

### Checkpoint generation

Retain the conditional C-versus-D estimand among tasks with valid checkpoints, and separately report:
- valid-checkpoint generation rate among all sampled tasks;
- reasons for checkpoint-generation failure;
- end-to-end pipeline success with checkpoint-generation failures counted unsuccessful.

## Recommended next document operation

After the user approves/rejects CR-01 through CR-03 (the substantive estimand decisions), update `statistical_analysis_plan.md`, `methodology.md`, and the methodological-pilot draft in one traceable commit. Update the decision log with each decision and its scope. CR-04 through CR-07 should then be reconciled as implementation details and pilot-specific constraints.

## Execution boundary

No sampling manifest is created or modified. No model inference is run. This review does not authorize Protocol 1.2 Stage 2 or the separate methodological pilot.


## Decision disposition — 2026-12-24

The user approved: CR-01 operational task success as the primary outcome, with valid-output Answer EM separate; CR-02 proportional hop-stratum allocation with equal task weights; and CR-03 independent-draw rescue/harm probabilities. The governing SAP, causal methodology, methodological-pilot draft, and decision log were updated accordingly. Exact task count, stratum counts, seed, repetitions, and resource budget remain open. No manifest was generated and no model inference was run.
