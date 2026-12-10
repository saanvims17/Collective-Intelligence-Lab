# RACE v2 — Stochastic Recovery Simulator

**Status:** Design and implementation scaffold. This module is isolated from RACE v1.

## Purpose

RACE v2 investigates recovery planning under uncertain artifact integrity and
stochastic, potentially correlated recovery outcomes. The first milestone is a
small exact-enumeration simulator that acts as a mathematical correctness
oracle before larger experiments are attempted.

## Isolation

- RACE v1 remains under the existing `research/race/src/race` tree.
- RACE v2 is implemented under `research/race/src/race/v2`.
- The initial simulator uses no LLM calls, network services, GPU, or external
  runtime dependencies.
- No RACE v1 source, tests, or experiment outputs are modified by this milestone.

## Initial six-artifact workflow

The semantic chain is:

```text
E (retrieved evidence)
          |
          v
P (analysis plan)
          |
          v
C (generated code)
          |
          v
T (test report)
          |
          v
F (final result)

L (execution log) is independent and noncritical to task success.
```

Edges point from prerequisite to dependent:

```text
E -> P -> C -> T -> F
L
```

The initial task-success event is `F' = valid`. The all-artifact event is
`E' AND P' AND C' AND T' AND F' AND L'`.

## Mathematical model

Each artifact has a binary integrity state (S_i in {0,1}). The simulator
represents initial integrity as a joint distribution (b(S)), not merely as
independent per-artifact marginal probabilities.

For a fixed recovery plan, each artifact receives one action:

- `PRESERVE`: retain its initial integrity state.
- `RECOMPUTE`: attempt regeneration in topological order.

A recomputation attempt requires all semantic prerequisites to be valid in
their **post-action** states. Conditional on valid prerequisites, its success
probability is determined by the execution-context model. The first shared
context model is a finite latent variable (U), sampled once per execution.
This allows recomputations in the same execution to have correlated outcomes.

For a recomputed artifact (i):

```text
P(S_i' = 1 | prerequisites valid, U = u) = r_i(u)
P(S_i' = 1 | any prerequisite invalid, U = u) = 0
```

This is an explicit AND-prerequisite baseline. More general Boolean dependency
functions and action-conditioned side effects are future extensions.

## Reliability constraints

The evaluator reports three distinct probabilities:

- Task reliability: (P(F'=1)).
- Critical-artifact reliability: (P(all critical artifacts are valid)).
- All-artifact reliability: (P(all artifacts are valid)).

A recovery plan is feasible only if every configured reliability target and
the configured deterministic action-cost budget are met. If there is no
feasible plan, the optimizer must return an explicit infeasible result; it must
not silently relax a target.

## Optimization

The initial optimizer enumerates all (2^n) preserve/recompute plans for small
graphs. For every plan it computes the exact post-recovery joint distribution,
expected direct action cost, and reliability values. It selects the
minimum-cost feasible plan with deterministic tie-breaking.

Exact enumeration is intended only for small correctness benchmarks. It is
not presented as a scalable solver.

## Reliability and cost evaluator

The evaluator consumes a final joint integrity belief and a complete recovery
plan. It reports:

- Task reliability: probability that the designated task artifact is valid.
- Critical-set reliability: joint probability that every designated critical
  artifact is valid.
- All-artifact reliability: joint probability that every modeled artifact is
  valid.
- Direct action cost: the deterministic sum of per-artifact preserve/recompute
  costs for the selected plan.
- Budget and reliability-target checks, including an explicit feasibility flag.

Critical-set and all-artifact probabilities are computed from the joint
distribution. They are not approximated by multiplying marginal probabilities.
An empty critical set has reliability 1 by the mathematical convention for an
empty conjunction. Stochastic failure, interaction, and external side-effect
costs are not yet included.

## Exact recovery optimizer

The optimizer enumerates every complete PRESERVE/RECOMPUTE assignment
(\(2^N\) plans), evaluates each with the exact transition engine, rejects plans
that violate any configured reliability target or direct action budget, and
returns the minimum-direct-cost feasible plan. Ties prefer fewer recomputations
and then PRESERVE in declared graph order. If no plan is feasible, the result
status is \`INFEASIBLE\`. The exact search has a configurable \`max_plans\`
guard and never silently truncates the candidate set.

This first optimizer minimizes deterministic direct action cost only. It does
not yet optimize stochastic failure, interaction, or external side-effect
costs.

## Counterfactual benchmark

The initial counterfactual suite covers:

1. Preserve a valid artifact when recomputation is less reliable.
2. Recompute an invalid artifact with valid prerequisites.
3. Correlated recomputation failures caused by a shared execution context.
4. Hidden upstream corruption and semantic dependency propagation.
5. Independent noncritical artifact failure under task versus completeness objectives.
6. Recovery under a deterministic action-cost budget.
7. Explicit infeasibility when no plan can meet the reliability target.
8. Equal marginals but different joint initial integrity distributions.

All probabilities are synthetic design parameters. They are not observed
system performance or calibrated empirical rates.

## Evaluation and baselines

The planned comparisons are:

- Preserve All.
- Recompute All.
- Deterministic threshold Recovery.
- Independent-integrity approximation (factorized initial belief, shared execution context retained).
- Joint stochastic RACE v2.

The evaluator will separate model-predicted probabilities from empirical
frequencies in sampled executions. Repeated runs of one scenario will not be
treated as independent scenario groups for statistical inference.

## Current limitations

- Synthetic, assumption-driven distributions only.
- No learned or calibrated integrity estimator.
- No adaptive multi-stage policy: the initial plan is fixed before outcomes.
- No VERIFY action because verification is only decision-useful when later
  actions can adapt to its result.
- No rollback, external side-effect reconciliation, or compensation yet.
- No claim of novelty or empirical superiority is made.


## Reference baseline implementations

The initial reference policies are implemented in \`src/race/v2/baselines.py\`:

- \`preserve_all\`: preserve every artifact.
- \`recompute_all\`: recompute every artifact.
- \`deterministic_threshold_recovery\`: recompute artifacts whose initial marginal validity is below a fixed threshold.
- \`independent_integrity_belief\`: construct a product-of-marginals approximation while preserving each marginal.
- \`optimize_independent_integrity_approximation\`: run the exact optimizer on that factorized initial belief.

The independent-integrity baseline intentionally retains the shared execution
context. It tests sensitivity to initial cross-artifact dependence, not a
fully independent model of every uncertainty source.


## Paired experiment runner

`src/race/v2/experiment.py` provides `RecoveryScenario` and
`run_paired_experiment`. A scenario separates:

- `observed_belief`: the joint belief visible to the recovery policy;
- `reference_belief`: evaluator-only joint belief used to score the selected
  plan and compute the exact reference oracle. If omitted, it defaults to the
  observed belief.

The runner compares Preserve All, Recompute All, deterministic threshold,
independent-integrity optimization, and joint-belief RACE v2 on the same
scenario. It records the policy's predicted reliability separately from
reference-model predicted reliability and sampled reference-model outcomes.
The independent-integrity method is re-evaluated under the original reference
belief; its factorized planning score is never treated as its final score.

Each result includes a scenario manifest, selected action map (or explicit
infeasibility), exact reliability values, sampled state/event frequencies,
per-method summaries, and cost regret against an exact oracle optimized on the
reference belief. Stable per-scenario/per-method seeds make sampled outputs
reproducible.

Monte Carlo draws are diagnostic samples from the reference model, not
independent scenarios and not real-world empirical evidence. Confidence
intervals use independent group-level mean costs, with a normal approximation;
they should be treated cautiously when the number of groups is small. The
runner does not write files itself: callers can serialize its returned
JSON-compatible dictionary as an experiment artifact.


## Counterfactual scenario generator

`src/race/v2/counterfactuals.py` provides
`build_counterfactual_scenarios()` and the stable
`COUNTERFACTUAL_SCENARIO_IDS` registry. It materializes the eight documented
counterfactual families as ten scenario instances:

- CF-01: preserve a high-validity artifact rather than risk a weaker recompute.
- CF-02: repair an initially invalid artifact.
- CF-03: two recomputations share a healthy/degraded execution context.
- CF-04: an E -> P -> F chain has upstream-conditioned initial integrity.
- CF-05: task-only and all-artifact completeness variants.
- CF-06: recomputation exactly meets the direct action budget.
- CF-07: no plan meets the requested reliability target.
- CF-08: correlated and independent two-artifact beliefs have identical
  marginals but different joint completeness probabilities.

CF-05 and CF-08 each expand into two scenarios, so there are ten instances
across eight conceptual counterfactual groups. All parameters are synthetic.
The generator uses the same belief as the policy-visible observed belief and
the evaluator reference belief in this initial analytical suite; the
experiment API still keeps these fields separate so later benchmark variants
can introduce belief misspecification without changing the runner.


## Executable counterfactual benchmark

`src/race/v2/counterfactual_benchmark.py` runs all five methods on the ten
registered scenarios and creates paired per-scenario comparisons against
`joint_stochastic_race`. It also reports group-level differences, separating
the eight conceptual counterfactual groups from Monte Carlo draws.

Run from the repository root:

```bash
python research/race/scripts/run_race_v2_counterfactual_benchmark.py
```

Optional controls:

```bash
python research/race/scripts/run_race_v2_counterfactual_benchmark.py \
  --seed 20261210 --samples-per-plan 5000
```

The run writes five JSON artifacts under
`research/race/outputs/race_v2_counterfactual_...`:

- `raw_results.json`: manifest and per-scenario/per-method outputs.
- `scenario_manifest.json`: graph, observed belief, evaluator-only belief,
  execution context, costs and reliability targets.
- `summary.json`: method, group and correlation summaries.
- `paired_comparisons.json`: per-scenario cost differences against joint RACE
  and group-level summaries.
- `integrity_report.json`: registry, paired-matrix, probability-range and
  analytic counterfactual checks, plus a content hash.

The integrity audit checks CF-03's shared-context joint success (0.88309),
CF-08's initial all-valid probabilities (0.90 versus 0.81), CF-07 explicit
infeasibility, and CF-04's observed/reference belief mismatch. CF-04 gives
the policy an overconfident belief (P(E valid)=0.95) while the evaluator
reference has P(E valid)=0.80. The evaluator-only distribution must never be
used by the policy planner.

The benchmark remains synthetic. Monte Carlo samples are draws from the
declared evaluator model, not real-world observations. There are only eight
conceptual groups, so group-level intervals are descriptive and cannot support
strong population-level claims. The optimizer still minimizes direct action
cost only.


## M6.1 initial-integrity correlation sensitivity

`src/race/v2/correlation_sensitivity.py` and
`scripts/run_race_v2_correlation_sensitivity.py` compare the joint-belief
planner with a product-of-marginals planner over 176 exact scenarios. Both
selected plans are evaluated under the original joint belief. The controlled
two-artifact model isolates initial-state dependence; it has no semantic
dependency edges and uses one normal execution context.

Run from the repository root:

```bash
python research/race/scripts/run_race_v2_correlation_sensitivity.py
```

The user-local run on 2026-12-10 completed all 176 scenarios and reported 46
decision disagreements, one independent false-feasible plan, and zero
independent false-infeasible plans. The generated JSON has not yet been
independently inspected at the scenario-row level, so these counts are
execution output, not a completed scientific audit.

## M6.2 combined dependency and shared-context sensitivity

`src/race/v2/dependency_context_sensitivity.py` combines a three-artifact
semantic chain (A -> B -> C), correlated initial A/B integrity, and a shared
healthy/degraded recovery context. It compares the joint-belief planner with
the same factorized initial-belief baseline, while retaining the same
dependency graph and shared context for both methods.

Run from the repository root:

```bash
python research/race/scripts/run_race_v2_dependency_context_sensitivity.py
```

The runner writes one exact JSON result under
`research/race/outputs/race_v2_dependency_context_sensitivity_...`.
This is a synthetic model experiment; it does not establish calibrated
reliability or real-world multi-agent performance. See
`dependency_context_sensitivity.md` for the full assumptions, equations,
diagnostic cases, and limitations.


## M6.3-A recomputation reliability misspecification

`src/race/v2/recompute_reliability_misspecification.py` tests how errors in
the planner's recomputation success estimates affect selected recovery plans.
Only the planner's recomputation table changes; initial joint integrity,
semantic dependencies, shared context probabilities, direct costs, and
reliability targets remain fixed.

The planner table is perturbed by a common additive log-odds shift
`logit(p_est) = logit(p_reference) + delta`, with delta in
{-1.0, -0.5, 0.0, +0.5, +1.0}. Nominal Joint RACE is compared with an oracle
using the fixed reference table. Both selected plans are evaluated under the
reference table. The default exact grid contains 1,155 scenarios and uses no
Monte Carlo sampling.

Run from the repository root:

```bash
python research/race/scripts/run_race_v2_recompute_reliability_misspecification.py
```

See `recompute_reliability_misspecification.md` for the design and limits.
The oracle is a diagnostic comparator, not an implementable method when true
reliability is unknown. The experiment uses synthetic probabilities and does
not establish calibration or deployment robustness.

## M6.6 — Data-calibrated ambiguity sets (design)

The formal research specification is in
[`m66_data_calibrated_ambiguity_specification.md`](m66_data_calibrated_ambiguity_specification.md).
The observed-data likelihood derivation is documented separately in
[`m66_observed_data_likelihood.md`](m66_observed_data_likelihood.md). It defines
the latent-state marginalization, episode-shared context mixture, verification
and telemetry factors, sequential dependency gating, missing-outcome process,
action-assignment conditions, S0-S7 estimability boundaries, and ten hand-checkable
likelihood fixtures (F1-F10).

The first-pass mathematical/schema review is recorded in
[`m66_a3_independent_review.md`](m66_a3_independent_review.md), and the conservative
implementation support is frozen in
[`m66_a3_schema_alignment_contract.md`](m66_a3_schema_alignment_contract.md).
The hand-derived numerical oracle for fixtures F1-F10 is specified in
[`m66_a3_hand_computable_fixtures.md`](m66_a3_hand_computable_fixtures.md).
These expected values are independently derived arithmetic, not likelihood
implementation outputs.

**Status:** A.1/A.2 design and A.3 derivation are documented; the first-pass
mathematical/schema review and conservative schema-alignment contract are
recorded. The derivation is not externally peer-reviewed or empirically
validated. The M6.6-A.4 likelihood implementation is integrated; the current
RACE v2 test suite passed locally (326 tests, 2026-12-11). Primary-fit
eligibility excludes assigned recomputes whose eligibility evaluation was
not recorded, using `RECOMPUTE_ELIGIBILITY_NOT_EVALUATED`, and rejects
assigned PRESERVE actions incorrectly marked eligible, using
`PRESERVE_ACTION_MARKED_ELIGIBLE`. The assessor and observed/missingness-aware
transition paths are regression-tested against these support boundaries. The synthetic
trace generator, estimator, calibration procedure, and empirical experiments
remain pending. M6.5 remains unchanged. Do not interpret the M6.5
fixed ambiguity radii as statistically calibrated confidence sets.

### M6.6-A.4 staged and unified likelihood implementation

The independently testable factors are implemented in:

- `observed_likelihood.py`: initial-state prior, verifier/audit factor, and
  observed sequential transition factor.
- `missingness_likelihood.py`: MCAR/MNAR completed-but-unobserved outcome
  marginalization. MAR remains a specified future extension and is not supported
  by the current unified likelihood.
- `context_likelihood.py`: direct/partial context labels and binary telemetry.
  Telemetry configuration maps each observed sensor field directly to
  `P(sensor=1 | context)` for every configured context. Under the standard
  H/D interpretation, these are the sensitivity under H and false-positive
  rate under D. Each configured value is used directly; no unused duplicate
  rates are accepted.
- `episode_likelihood.py`: unified finite-sum episode likelihood.

The unified API is `LikelihoodConfiguration` and
`evaluate_episode_likelihood`. It enumerates initial states (or restricts to
an explicit evaluator-only exact-state fixture), retains one shared context
branch, multiplies initial verifier/audit and context-observation factors, and
then evaluates the sequential transition likelihood inside each same
state/context branch. For the declared A -> B -> C chain, recomputation gating
uses immediate-parent post-action validity: B requires A, and C requires B;
C does not additionally require A. It reports the conditional-on-actions
likelihood separately from the optional action-assignment factor. It is not an
estimator, optimizer, or calibration procedure.

The integrated tests assert the frozen F1, F2, F4, F5, F6, F7, F8, F9 and
F10 targets. F5 exercises a perfect-audit contradiction; F6/F7 exercise
MCAR/MNAR missing-outcome marginalization; F9 checks that the optional
randomized action-assignment factor remains separate from the conditional-on-
actions likelihood. The product of per-artifact assignment propensities is
included only when the caller explicitly attests that randomized assignments
factorize jointly; randomization alone is insufficient. A general dependent
joint/sequential action propensity model remains future work. Direct-label-plus-
telemetry joint-model coverage and additional support/diagnostic tests remain
to be expanded. The latest local
validation also includes direct-parent regression tests for both the ordinary
and missingness-aware transition evaluators.


- Initial-state prior enumeration and initial verifier/perfect-audit factors.
- Conditional sequential recomputation transitions.
- Explicit MCAR/MNAR missing-outcome marginalization.
- Context-observation and binary telemetry measurement factors.

The standalone initial-integrity verifier/audit evaluator also accumulates latent-state branches in log space and exposes `log_probability`; its ordinary `probability` is a floating-point projection and may be zero when the underlying likelihood is positive but below the representable range. Exact contradictions (including a perfect-audit mismatch) remain negative-infinite log likelihood.

The missingness transition evaluator propagates each latent outcome branch in log space. Its `log_probability` and `final_state_log_weights` preserve information when ordinary probabilities or final-state weights underflow; the ordinary `probability` and `final_state_weights` remain available as floating-point projections.

The context component preserves the prior-weighted H/D branch contributions.
The unified episode evaluator multiplies each context branch by the matching
context-specific transition likelihood before summing. It does not multiply
separately marginalized context and transition likelihoods, which would erase
the shared episode context dependence.

Telemetry fields are explicitly binary and require per-field sensitivity and
false-positive rates for both contexts. DIRECT plus telemetry, and labelled
PARTIAL_LABELS plus telemetry, are rejected unless conditional independence
given context is explicitly declared. LATENT has no measurement factor;
NOISY_TELEMETRY uses only its sensor likelihood; PARTIAL_LABELS applies an
exact indicator only when a direct label is present.

The context component and F8-focused tests are integrated into the unified
episode evaluator. The evaluator is an exact finite-sum likelihood for the
implemented observation regimes, not a fitted estimator or calibration method.
