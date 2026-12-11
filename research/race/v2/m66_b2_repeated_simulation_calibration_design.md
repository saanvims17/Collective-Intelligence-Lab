# M6.6-B.2 — Repeated simulation calibration design

## 1. Purpose and status

This document freezes the statistical design for evaluating the M6.6-B.1
known-propensity audit-validity estimators. It is a simulation protocol, not
an empirical result. The calibration runner and estimator implementations
remain pending until the design is implemented and tested.

The experiment asks whether the unweighted, Horvitz–Thompson, Hájek, and
cross-fitted model-assisted estimators recover known artifact-validity
targets under the supported independent-Bernoulli audit designs, and how
their error and uncertainty behave as audit selection becomes increasingly
unequal.

The experiment must not use simulator truth as estimator input. Truth is
joined only after estimation for evaluator-side scoring.

## 2. Target population and estimands

For one generated replication and one artifact (a), let the complete
episode–artifact sampling frame contain (N_a) units. Let (Y_{ja}\in\{0,1\})
be the realized latent validity, (S_{ja}\in\{0,1\}) the audit-selection
indicator, and \(\pi_{ja}\in(0,1]\) the recorded inclusion probability.

The **primary finite-frame estimand** is the realized validity proportion:

\[
P_a^{(N)} = \frac{1}{N_a}\sum_{j=1}^{N_a}Y_{ja}.
\]

This is the quantity the audit estimators are intended to recover for the
particular generated sampling frame. It is calculated from evaluator-only
truth after all estimates have been produced.

A **secondary generator-oracle estimand** is the mean generating validity
probability:

\[
P_a^{(p)} = \frac{1}{N_a}\sum_{j=1}^{N_a}
  \Pr(Y_{ja}=1\mid X_{ja},G_j).
\]

It distinguishes finite-frame sampling error from the Bernoulli outcome
generation and group-effect variation. It is reported separately and must
never be substituted for the primary target.

All estimators are computed artifact-wise. No pooled artifact estimate is
used as a substitute for artifact-specific validity.

## 3. Sampling and dependence assumptions

The initial experiment is restricted to the designs already supported by
the schema, simulator, and B.1 estimator:

- Complete episode–artifact sampling frame.
- Independent Bernoulli audit selection at the episode–artifact unit level.
- Known, recorded, strictly positive unit inclusion probabilities.
- Uniform-random or covariate-dependent selection.
- Covariates used by the selection mechanism are measured before audit
  selection and are available for every unit in the frame.
- Selection is conditionally independent of realized validity given the
  recorded pre-audit covariates.
- Groups are independent; episodes and artifacts within a group may share
  outcome dependence through the simulator's group random effect.

Fixed-size sampling without replacement, other dependent sampling designs,
outcome-dependent selection, unknown propensities, and post-audit covariates
are out of scope. The runner must reject unsupported regimes rather than
silently reinterpret them.

The simulator draws audit indicators independently for each unit, including
units in the same group. Therefore, conditional on the generated finite
population, the Bernoulli-design variance formulas below remain valid even
when the fixed outcomes are correlated within groups. Group-level dependence
is retained in the data-generating process and is reported in diagnostics;
it must not be mistaken for dependent audit assignment.

## 4. Estimators

All definitions below are artifact-specific; the artifact subscript is
suppressed for readability. Let (N) denote the number of frame units.

### 4.1 Unweighted audited mean

\[
\widehat P_{UW} =
\frac{\sum_j S_jY_j}{\sum_j S_j}.
\]

This is the deliberately naive baseline. It is design-unbiased under
self-weighting uniform Bernoulli selection in expectation, but is generally
biased under covariate-dependent selection when validity varies with the
selection covariates. It is undefined when no units are audited.

It is not assigned a design-based confidence interval. Its empirical
coverage is reported as not applicable rather than borrowing another
estimator's standard error.

### 4.2 Horvitz–Thompson finite-frame mean

\[
\widehat P_{HT} =
\frac{1}{N}\sum_j\frac{S_jY_j}{\pi_j}.
\]

Under independent Bernoulli selection with correct known inclusion
probabilities, this estimator is design-unbiased for (P^{(N)}), conditional
on the generated finite population. It is not clipped to [0, 1] for point
estimate bias or RMSE calculations.

The unbiased Bernoulli-design variance estimator is

\[
\widehat V_{HT} =
\frac{1}{N^2}\sum_j
  \frac{S_j(1-\pi_j)}{\pi_j^2}Y_j^2.
\]

The normal 95% interval is clipped to [0, 1] only at its endpoints. The raw
point estimate remains unchanged.

### 4.3 Hájek ratio estimator

\[
\widehat P_H =
\frac{\sum_j S_jY_j/\pi_j}
     {\sum_j S_j/\pi_j}.
\]

The ratio estimator is not exactly design-unbiased in finite samples, but
normalizes the estimated total by the estimated frame size and is bounded
between zero and one when at least one audit is selected.

For the independent-Bernoulli design, use the first-order ratio
linearization variance estimator

\[
\widehat V_H =
\frac{
  \sum_j S_j(1-\pi_j)(Y_j-\widehat P_H)^2/\pi_j^2
}{
  (\sum_j S_j/\pi_j)^2
}.
\]

This is a design-based approximation for the ratio estimator; it is not
claimed to be an exact finite-sample interval.

### 4.4 Cross-fitted model-assisted estimator

The model-assisted estimator is an augmented inverse-probability weighted
finite-frame mean:

\[
\widehat P_{MA} =
\frac{1}{N}\sum_j
\left[
  \widehat m_{-k(j)}(X_j)
  + \frac{S_j}{\pi_j}
    \{Y_j-\widehat m_{-k(j)}(X_j)\}
\right].
\]

Here (k(j)) is the held-out fold of unit (j), and
\(\widehat m_{-k(j)}\) is fitted without using any gold-audit labels from
the held-out groups. Folds are assigned by group, never by individual
episode–artifact rows, to prevent within-group leakage.

The initial predeclared outcome model is artifact-specific weighted least
squares:
- Uniform-random regime: intercept-only model.
- Covariate-dependent regime: intercept plus the recorded pre-audit
  `risk_score`.
- Training audit rows are weighted by (1/\pi_j).
- Predictions are clipped to [0, 1] before use in the augmentation term.
- The model is refitted independently for each artifact and training fold.

This is a model-assisted estimator with known design propensities. It is not
described as doubly robust: the experiment assumes the recorded design
probabilities are correct. The residual augmentation preserves design
consistency when the fitted outcome model is misspecified, provided the
cross-fitted predictions are independent of the held-out units' audit
indicators and the sampling assumptions hold.

A replicate/artifact is marked model-assisted-unavailable if a training fold
does not have enough selected rows to fit the declared model or the weighted
normal equations are singular. The runner must report this failure; it must
not silently switch to a different model.

For fixed cross-fitted predictions, the Bernoulli-design variance estimator
is

\[
\widehat V_{MA} =
\frac{1}{N^2}\sum_j
\frac{S_j(1-\pi_j)}{\pi_j^2}
\{Y_j-\widehat m_{-k(j)}(X_j)\}^2.
\]

The interval is conditional/design-based for the fitted cross-fold
predictions. Its empirical coverage is evaluated rather than assumed.

## 5. Scenario matrix

Use the same validity-generating parameters in every selection scenario:
- validity intercept: 1.5;
- validity risk-score coefficient: -2.0;
- group validity random-effect standard deviation: 0.35.

The predeclared selection scenarios are:

| Scenario | Regime | Parameters | Purpose |
|---|---|---|---|
| U10 | Uniform Bernoulli | \(\pi=0.10\) | Low audit-rate baseline |
| U25 | Uniform Bernoulli | \(\pi=0.25\) | Current default-rate baseline |
| U50 | Uniform Bernoulli | \(\pi=0.50\) | Moderate audit rate |
| COV1 | Covariate-dependent | intercept -0.3, slope 1.0 | Moderate unequal selection |
| COV2 | Covariate-dependent | intercept -1.5, slope 3.0 | Strong unequal selection |
| POS1 | Covariate-dependent | intercept -4.0, slope 8.0 | Positivity/weight instability stress |
| POS2 | Covariate-dependent | intercept -5.0, slope 10.0 | Severe positivity stress |

For covariate-dependent scenarios,
\(\pi_j=\operatorname{logit}^{-1}(\alpha+\beta X_j)\), where
(X_j) is the simulator's pre-audit risk score. All probabilities remain
strictly positive under the simulator's bounded logistic implementation.
POS1/POS2 are stress cases, not recommended audit policies.

The runner records the minimum, 1st percentile, median, mean, and maximum
inclusion probability, maximum inverse weight, fraction below 0.01, observed
audit rate, and effective sample size for every replicate and artifact.
The 0.01 threshold is a descriptive positivity warning, not a replacement
for the formal requirement \(\pi_j>0\).

## 6. Replication and group structure

Main calibration configuration:
- 500 independent Monte Carlo replications per scenario.
- 200 independent groups per replication.
- 2 episodes per group.
- 3 artifacts per episode (A, B, C).
- 400 episode–artifact units per artifact per replication.
- Distinct deterministic master seed per scenario and replication.

Each replication generates a fresh finite frame and fresh audit-selection
draws. The exact seed, scenario parameters, group count, episode count,
artifact set, and simulator version are written to the experiment manifest.

The test suite uses a smaller deterministic configuration (at least 20
replications and 30 groups) for fast correctness checks. Production
calibration settings are not reduced merely to make tests pass.

## 7. Evaluation metrics

For every estimator, scenario, artifact, and estimand, report:

- Mean signed bias across estimable replications.
- Monte Carlo standard error of mean bias.
- Root mean squared error (RMSE).
- Mean absolute error.
- Empirical 95% interval coverage, where a valid interval is defined.
- Monte Carlo uncertainty interval for empirical coverage (Wilson interval).
- Mean interval width.
- Mean number of selected audits and effective sample size.
- Estimator-unavailable / zero-audit replication rate.
- Mean, median, and tail diagnostics for recorded inclusion probabilities
  and inverse weights.

For HT, Hájek, and model-assisted estimators, score the primary finite-frame
target using the corresponding design-based interval. Also score the
secondary generator-oracle target, but label it separately because the
interval formulas condition on realized finite-frame outcomes.

Do not calculate interval coverage for the unweighted baseline because no
design-valid interval is specified for unequal-probability selection.
Report this as N/A, not zero.

No replication may disappear silently from a summary. Every metric must
include its estimable replication count and failure count. RMSE/bias computed
on estimable replications must be labeled conditional on estimability; the
failure rate is reported alongside them.

## 8. Calibration acceptance checks

The runner and tests must establish the following before interpreting
comparative results:

1. **Probability-one identity:** when every \(\pi_j=1\), all four point
   estimators equal the exact finite-frame validity proportion and all
   design-based standard errors are zero (model-assisted predictions do not
   alter the exact residual correction).
2. **HT design-unbiasedness:** across repeated uniform and covariate-dependent
   replications, the Monte Carlo mean HT error for the finite-frame target
   is compatible with zero within its Monte Carlo uncertainty.
3. **Uniform-selection baseline:** unweighted and weighted estimators have
   similar bias under uniform Bernoulli selection; finite-sample differences
   are allowed.
4. **Selection-bias stress:** under covariate-dependent selection with
   validity associated with risk score, the unweighted baseline should
   exhibit the expected direction of selection bias in aggregate. This is a
   diagnostic, not a hard-coded expected numerical value.
5. **Positivity stress:** POS1/POS2 must expose increased weight dispersion
   and/or reduced effective sample size. No estimator may silently trim or
   cap weights.
6. **Model-assisted robustness:** model-assisted performance is compared
   empirically with HT and Hájek; no superiority claim is pre-assumed.
7. **Coverage calibration:** empirical coverage and its Monte Carlo
   uncertainty are reported. Nominal 95% coverage is not asserted unless
   the observed coverage is compatible with 0.95 under the predeclared
   Monte Carlo uncertainty.
8. **Reproducibility:** identical scenario and seed configurations produce
   byte-stable numerical summaries (excluding timestamps, if any).
9. **Information separation:** estimator code accepts only observed
   selection traces, manifest, and selected gold-audit traces. Simulator
   truth is consumed only by evaluator-side scoring.

## 9. Implementation sequence

B.2 will be implemented in the following order:

- **B.2.1:** Add explicit unweighted, Horvitz–Thompson, and Hájek calculations
  and their Bernoulli-design variance estimators, reusing B.1's validated
  sampling-frame and gold-audit linkage checks.
- **B.2.2:** Add group-fold cross-fitted model-assisted estimation with
  explicit fit-failure diagnostics.
- **B.2.3:** Add the repeated-replication runner, fixed scenario matrix,
  deterministic seed derivation, and evaluator-only truth scoring.
- **B.2.4:** Add aggregate metrics, Monte Carlo uncertainty for bias and
  coverage, machine-readable outputs, and a complete experiment manifest.
- **B.2.5:** Add deterministic tests for estimator identities, known
  hand-computable examples, failure accounting, reproducibility, and
  end-to-end small calibration runs.
- **B.2.6:** Run focused tests, then the complete RACE v2 regression, then
  the predeclared 500-replication calibration. Preserve raw results and
  report results without changing scenario parameters after observing them.

## 10. Interpretation limits

This experiment evaluates a synthetic, correctly specified audit-selection
mechanism with known inclusion probabilities. It does not establish that
real operational audit propensities are known, that all confounders are
measured, or that outcome-dependent selection is ignorable. It does not fit
unknown propensities, support dependent sampling designs, estimate the full
M6.5 compatibility vector \((q,\mu,\rho_{i,u})\), or construct calibrated
ambiguity sets.

No estimator is declared superior before the repeated simulation results
are available. No confidence interval is called calibrated solely because
its formula is implemented or because unit tests pass.
