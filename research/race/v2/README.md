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
