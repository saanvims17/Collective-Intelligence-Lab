# RACE v2 Counterfactual Benchmark v0.1

This document defines the first exact-enumeration correctness benchmark.
Every probability is synthetic and chosen for analytical testability.

## Workflow

Artifacts: E (retrieved evidence), P (analysis plan), C (generated code),
T (test report), F (final result), and L (execution log).

Prerequisite edges:

```text
E -> P -> C -> T -> F
L
```

Task success is (F'=1). The all-artifact event requires all six post-action
integrity states to be valid. The critical set is explicitly scenario-defined.

## Scenario definitions

### CF-01 — Preserve valid artifact
Initial validity is 0.99, recomputation success is 0.70, action cost is 1,
and the reliability target is 0.95. Expected decision: PRESERVE.

### CF-02 — Repair invalid artifact
Initial validity is 0, prerequisites are valid, recomputation success is
0.99, and the reliability target is 0.95. Expected decision: RECOMPUTE.

### CF-03 — Correlated recovery failures
Two recomputations share latent context U:
P(U=healthy)=0.9 and P(U=degraded)=0.1.
Each recomputation succeeds with probability 0.99 when healthy and 0.10 when
degraded. Thus:

```text
P(both succeed) = 0.9 * 0.99^2 + 0.1 * 0.10^2 = 0.88309
P(both fail)    = 0.9 * 0.01^2 + 0.1 * 0.90^2 = 0.08109
```

Marginal success is 0.901 for each artifact. An independence approximation
would estimate both-success as 0.811801 and both-failure as 0.009801.
This case verifies that matching marginals do not determine joint risk.

### CF-04 — Hidden upstream corruption
Evaluator reference:
P(E=1)=0.8,
P(P=1 | E=1)=0.99, and P(P=1 | E=0)=0.05.
The policy-visible observed belief is deliberately overconfident:
P(E=1)=0.95 and P(F=1)=0.9425. The evaluator-only reference has P(F=1)=0.802.
Downstream semantic validity is dependent on the post-action prerequisite
state. This now tests both hidden upstream corruption (belief mismatch) and
semantic dependency propagation. The reference belief is not available to the
policy planner.

### CF-05 — Independent noncritical artifact
L is invalid while F is valid. Under a task-only requirement, L need not be
recomputed. Under an all-artifact completeness requirement, it may need to be
recomputed. This tests the difference between task and artifact completeness.

### CF-06 — Recovery budget
An artifact is invalid, recomputation success is 0.99, recomputation cost is 1,
budget is 1, and reliability target is 0.95. Expected decision: RECOMPUTE.

### CF-07 — Infeasible target
An artifact is invalid, recomputation success is 0.80, and reliability target
is 0.95. Expected outcome: explicit INFEASIBLE; no silent relaxation.

### CF-08 — Same marginals, different joint beliefs
Both A and B have marginal validity 0.9.

Correlated distribution:
- P(A=1,B=1)=0.90
- P(A=0,B=0)=0.10
- P(exactly one valid)=0

Independent distribution:
- P(A=1,B=1)=0.81
- P(A=0,B=0)=0.01
- P(exactly one valid)=0.18

For an all-artifact target of 0.85, the correlated case meets the target by
preservation; the independent case does not.

## Baselines

1. Preserve All.
2. Recompute All.
3. Deterministic Recovery.
4. Independent Probabilistic Recovery.
5. Joint Stochastic RACE v2.

All baselines receive the same observed belief, scenario costs, reliability
targets, and action budget. The hidden ground-truth distribution is available
only to the evaluator/oracle, never to a policy.

## Metrics

- Task, critical-set, and all-artifact reliability.
- Expected direct action cost.
- Recompute count.
- Feasibility and infeasibility-detection accuracy.
- Joint probability estimation error.
- Decision regret against the exact oracle.

Use independent scenario groups as the statistical unit. Repeated stochastic
executions within one scenario estimate its outcome distribution; they are
not independent scenarios.


## Executable scenario registry

The first generator implementation is
`src/race/v2/counterfactuals.py`. It returns ten scenario instances across
the eight conceptual CF groups: CF-05 is split into task-only and completeness
variants, and CF-08 is split into correlated and independent joint-belief
variants. The stable scenario IDs are declared in
`COUNTERFACTUAL_SCENARIO_IDS`.

For this analytical correctness suite, the policy-visible belief and
evaluator reference belief are equal. This means the scenarios test decision
logic against known synthetic distributions; it does not test robustness to
belief-estimation error. The runner retains separate fields, and a later
benchmark increment should add misspecified observed beliefs while keeping
the reference belief evaluator-only.


## Executed benchmark artifacts

The runner in `scripts/run_race_v2_counterfactual_benchmark.py` persists raw
scenario-method results, the scenario manifest, method/group summaries,
paired comparisons against joint stochastic RACE, and an integrity report.
The integrity report includes analytic checks for CF-03, CF-04, CF-07 and
CF-08. Monte Carlo sampling is from the evaluator model and does not create
additional independent scenario groups.
