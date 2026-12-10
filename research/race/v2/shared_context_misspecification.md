# RACE v2 M6.3-B: Shared-context probability misspecification

## Research question

How does an incorrect estimate of the probability of a healthy shared execution context affect recovery-plan selection, predicted reliability, reference-model feasibility, and direct recovery cost?

## Controlled model

- Artifacts: A, B, C.
- Semantic dependencies: A -> B -> C.
- Initial marginal validity: 0.90 for each artifact.
- Initial dependence: P(A=1, B=1) varies from 0.80 to 0.90; C is independent of (A, B).
- Reference shared context: healthy 0.90, degraded 0.10.
- Conditional recomputation success: 0.99 in healthy context and 0.20 in degraded context, for every artifact.
- Direct recomputation costs: A=1.5, B=1.0, C=0.7; preserve costs are zero.
- Completeness target: 0.70 through 0.90 in increments of 0.01.

## Perturbation

Only the planner's healthy-context probability is changed. For reference probability p=0.90 and logit shift delta:

    p_est = sigmoid(logit(p) + delta)

The degraded-context probability is set to 1 - p_est, preserving a normalized two-state distribution. Shifts are -1.0, -0.5, 0.0, +0.5, and +1.0.

The recomputation-success table remains correct and unchanged. The initial integrity belief, graph, costs, and target are also unchanged.

## Comparison protocol

1. The nominal RACE planner optimizes using the shifted context distribution.
2. The oracle planner optimizes using the reference 0.90/0.10 context distribution.
3. Both selected plans are evaluated under the reference context distribution and the same conditional recomputation-success table.
4. False-feasible means the nominal planner returns a plan that fails the reference reliability target.
5. False-infeasible means the nominal planner reports infeasibility while the reference-model oracle has a feasible plan.
6. Cost regret is calculated only when both selected plans are feasible under the reference model: nominal direct cost minus oracle direct cost.

The experiment enumerates exact finite-state distributions and all recovery plans; it uses no Monte Carlo sampling.

## Interpretation limits

All probabilities and costs are synthetic controlled parameters, not measurements from deployed agents. The oracle is an in-model comparator, not a real-world optimality guarantee. Results isolate context-prior misspecification and do not establish robustness to misspecified context-conditioned recomputation rates, context drift during execution, or more than two context states.
