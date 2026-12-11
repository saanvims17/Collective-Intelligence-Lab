# M6.6-B.1 — Design-based audit-validity estimator

**Status:** Initial implementation committed; local focused and full-suite validation pending  
**Branch:** `research/race-v2-stochastic-simulator`  
**Scope:** Episode-artifact gold-audit sampling under independent Bernoulli selection

## 1. Estimand and supported data

For each artifact (a), estimate the finite-frame validity proportion

[
P_a = N_a^{-1}sum_{j=1}^{N_a}Y_{ja},
]

where the frame contains every eligible episode-artifact unit, (Y_{ja}) is the adjudicated gold validity label, and the audit label is observed only when the unit is selected.

The estimator accepts:
- a complete `AuditSelectionTrace` sampling frame and its `AUDIT_SELECTION` manifest;
- selected `IntegrityAuditTrace` records containing gold-standard labels;
- unit-level, predeclared inclusion probabilities recorded in each `AuditSelectionRecord`.

The initial support gate allows uniform-random or covariate-dependent selection with independent Bernoulli sampling. Outcome-dependent selection, fixed-size sampling without replacement, and other dependent designs are rejected. Every selected episode-artifact unit must have exactly one gold label; non-selected units must not have one.

## 2. Estimator

For a selected unit (j), let (pi_j) be its recorded inclusion probability. The artifact-level Hájek estimator is

[
widehat P_a^{H}
=
rac{sum_{j:S_j=1}Y_{ja}/pi_j}
     {sum_{j:S_j=1}1/pi_j}.
]

This is a ratio form of inverse-probability weighting. Under the declared sampling design, correct known inclusion probabilities, positivity, and appropriate sampling assumptions, it estimates the frame validity proportion. It is not a correction for an unknown or misspecified selection mechanism.

The result also reports:
- the unweighted selected-audit validity rate;
- observed selection rate and mean recorded inclusion probability;
- their difference as a design-calibration diagnostic;
- effective sample size of the audit weights;
- the number of independent groups contributing gold labels;
- a group-cluster sandwich standard error and clipped normal-Wald interval.

The cluster variance treats `group_id` as the independent sampling unit. The interval is an asymptotic diagnostic, not a finite-sample coverage guarantee. The effective sample size is a weight-concentration diagnostic, not a substitute for independent-group count.

## 3. Selection-probability interpretation

The estimator does **not** fit a logistic propensity model. It uses the known per-unit design probabilities recorded by the sampling process. The mean recorded probability and observed selection frequency are reported by artifact to reveal gross calibration discrepancies.

For covariate-dependent selection, the inclusion probability must be based only on pre-audit covariates and must be retained on every selected and non-selected frame unit. The schema's pre-audit timestamp/stage/attestation checks remain mandatory.

If the probabilities are estimated rather than known from a randomized design, their estimation uncertainty is not propagated by this first implementation. Such a use requires a separately validated propensity-estimation and cross-fitting procedure.

## 4. Information boundary

The estimator imports no simulator truth type and receives no hidden validity labels for non-selected units. Synthetic tests may use the separate simulator truth object to construct the gold labels that would be revealed by the adjudication process; that test-only construction is not part of the estimator API.

Ordinary verifier labels are not substituted for gold labels. A gold audit is treated as the adjudicated validity outcome under its declared protocol.

## 5. Limitations and next work

This milestone estimates artifact-level initial validity proportions under a known audit design. It does not yet estimate the full M6.5 compatibility vector ((q,mu,ho_{i,u})), verifier error rates, or a joint latent-context likelihood. It does not establish identifiability of those parameters.

Outstanding work:
1. add a propensity-model estimator for settings where inclusion probabilities are not known by design, with explicit model and uncertainty assumptions;
2. extend simulation to controlled outcome-dependent selection only after specifying and validating an informative-selection likelihood;
3. compare Hájek, Horvitz–Thompson, and model-assisted estimators under positivity stress and clustered sampling;
4. perform repeated independent-group simulation studies for bias, RMSE, interval coverage, and effective sample size;
5. integrate estimates into independent calibration-set ambiguity construction only after estimator diagnostics and identifiability gates are validated.

No statistical coverage, real-world representativeness, or full M6.6 completion claim follows from this implementation.
