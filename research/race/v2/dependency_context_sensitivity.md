# RACE v2 M6.2 — Joint Integrity, Semantic Dependencies, and Shared Recovery Context

## Research question

Does retaining the joint initial artifact-integrity belief improve recovery decisions when (a) artifacts have semantic prerequisite dependencies and (b) multiple recomputations share a latent execution context that creates correlated recovery outcomes?

This increment deliberately combines the three dependence mechanisms in one small exact model. It is a controlled model experiment, not a deployment benchmark.

## Three-artifact workflow

Artifacts:
- A: retrieved evidence (root artifact)
- B: analysis plan (requires A)
- C: final result (requires B)

Dependency DAG:

```text
A -> B -> C
```

The task artifact is C. The all-artifact reliability event requires A, B, and C to be valid after recovery.

## Initial integrity belief

All three marginal validity probabilities are 0.90. A and B have a variable joint-validity probability:

`q = P(A=1, B=1)`, with q in {0.80, 0.81, ..., 0.90}.

Their joint distribution is:
- P(A=1,B=1)=q
- P(A=1,B=0)=0.90-q
- P(A=0,B=1)=0.90-q
- P(A=0,B=0)=q-0.80

C is initially independent of the (A,B) pair with P(C=1)=0.90. Therefore the true initial all-artifact reliability is 0.90q.

The independent-integrity baseline factorizes the full three-artifact initial belief. It retains all three 0.90 marginals but replaces P(A=1,B=1)=q with 0.81 and removes all initial cross-artifact dependence.

Both methods retain the same shared execution-context distribution. This isolates the effect of initial-integrity factorization while allowing the recovery transition itself to remain context-correlated.

## Shared recovery context and semantic transition

One shared execution context is sampled per recovery:
- healthy: probability 0.90
- degraded: probability 0.10

For every recomputed artifact:
- success probability in healthy context: 0.99
- success probability in degraded context: 0.20

The shared context induces correlated recomputation outcomes. Conditional on the context and post-action prerequisites, per-artifact recomputation outcomes follow the transition engine's current conditional-independence assumption.

Semantic prerequisites are enforced in topological order:
- A has no prerequisites.
- B can be successfully recomputed only if post-action A is valid.
- C can be successfully recomputed only if post-action B is valid.

If a recomputed artifact has an invalid prerequisite, its final state is invalid regardless of the sampled execution context.

## Costs and constraints

Preservation cost is 0 for every artifact. Recompute costs:
- A: 1.5
- B: 1.0
- C: 0.7

The only active reliability constraint is:
`P(A'=1, B'=1, C'=1) >= gamma`.

The gamma grid is 0.70, 0.71, ..., 0.90. The optimizer enumerates all eight complete PRESERVE/RECOMPUTE plans exactly.

## Compared methods

1. Joint Stochastic RACE: plans with the original three-artifact joint integrity belief.
2. Independent Integrity: plans with the product-of-marginals initial belief.

Both selected plans are evaluated under the same original joint initial belief, the same dependency graph, and the same shared execution-context distribution. The independent planner's own predicted reliability is retained separately from reference-model reliability.

## Metrics

For each (q, gamma) pair:
- selected action map and planner status
- planner-predicted all-artifact reliability
- reference all-artifact reliability
- reference feasibility
- direct action cost
- decision disagreement
- independent false-feasible and false-infeasible counts
- paired cost difference, only when both selected plans are reference-feasible

All calculations use exact finite-state enumeration; there is no Monte Carlo sampling.

## Analytical sanity checks

For the default parameter grid, the implementation should check:
- The initial true all-artifact reliability is 0.90q.
- The independent approximation's initial all-artifact reliability is 0.729.
- The shared context is sampled once for the complete recovery plan, not independently per artifact.
- A recomputation of B is blocked when post-action A is invalid.
- A recomputation of C is blocked when post-action B is invalid.
- Both planners are evaluated under the original joint initial belief.
- The default grid includes a deliberately diagnostic point q=0.80, gamma=0.73. Under the current model and costs, the independent planner's selected plan should be checked against the reference evaluator rather than assumed feasible.

The exact aggregate counts are implementation outputs to be verified by tests and a local run; they must not be hard-coded as experimental observations.

## Limitations

- All probabilities and costs are synthetic and hand specified.
- Three artifacts and a single chain are not representative of all agent workflows.
- The shared context is a finite latent variable; real failures may have richer temporal and causal structure.
- Conditional independence of recovery outcomes given context and post-action prerequisites remains an explicit model assumption.
- The optimizer minimizes deterministic direct action cost only. Stochastic failure costs, interaction costs, external side effects, and sequential/contingent actions remain outside scope.
- The experiment tests model behavior and decision sensitivity, not calibration or real-world generalization.

## Implementation

- `src/race/v2/dependency_context_sensitivity.py`
- `tests/v2/test_dependency_context_sensitivity.py`
- `scripts/run_race_v2_dependency_context_sensitivity.py`
