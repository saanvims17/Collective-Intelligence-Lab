# RACE v2 M6.3-A — Recompute Reliability Misspecification

## Research question

How does error in the orchestrator's estimated recomputation success probabilities affect recovery-plan selection, actual reliability, and cost relative to an oracle that knows the reference recomputation model?

This increment perturbs only the planner's recomputation-reliability table. Initial joint artifact integrity, semantic dependencies, shared execution-context probabilities, costs, and reliability targets remain fixed.

## Model carried forward from M6.2

Three artifacts form a semantic chain:

```text
A -> B -> C
```

- All initial artifact-validity marginals are 0.90.
- The initial joint validity P(A=1,B=1) varies from 0.80 to 0.90.
- C is initially independent of the (A,B) pair.
- One shared context is sampled per recovery: healthy (0.90), degraded (0.10).
- Recompute costs are A=1.5, B=1.0, C=0.7.
- Completeness target varies from 0.70 to 0.90.

Reference recomputation success probabilities are fixed:
- healthy: 0.99
- degraded: 0.20

## Misspecification mechanism

The planner's estimate is perturbed using an additive shift in log-odds:

`logit(p_est) = logit(p_reference) + delta`

Equivalently:

`p_est = sigmoid(logit(p_reference) + delta)`

The same shift is applied to both contexts and all three artifacts. This preserves valid probabilities in [0,1] without clipping and gives a controlled optimistic/pessimistic error axis.

Default shifts:
- -1.0
- -0.5
- 0.0
- +0.5
- +1.0

Negative shifts make the planner pessimistic about recomputation; positive shifts make it optimistic. A zero shift must reproduce the oracle planner's decision exactly.

## Compared methods

1. **Nominal Joint RACE:** optimizes with the perturbed planner recomputation table.
2. **Oracle Joint:** optimizes with the fixed reference recomputation table.

Both selected plans are evaluated under the reference recomputation table. The oracle is an analytical comparator, not an implementable planner under unknown true probabilities.

The independent-integrity baseline is intentionally excluded from this increment so that only recomputation-reliability estimation error is varied. It can be reintroduced in the combined misspecification study.

## Exact experiment grid

- 11 initial joint-validity values (0.80–0.90).
- 21 completeness targets (0.70–0.90).
- 5 logit shifts.

Total: 1,155 exact scenarios. Each planner enumerates all eight preserve/recompute plans. No Monte Carlo sampling is used.

## Metrics

- Planner-predicted all-artifact reliability.
- Reference all-artifact reliability.
- Decision disagreement with oracle.
- Nominal false-feasible and false-infeasible decisions.
- Reference-feasible paired scenarios.
- Cost regret relative to oracle when both plans are reference-feasible.
- Maximum and mean cost regret by logit shift.

A false-feasible nominal plan is one that the nominal planner selects as feasible but fails the target under the reference model. A false-infeasible decision occurs when nominal planning finds no feasible plan although the oracle does find one.

## Required invariants

- At zero shift, nominal and oracle plans and predicted reliability must agree.
- Positive shifts must increase each estimated context-specific recomputation probability.
- Negative shifts must decrease each estimated context-specific recomputation probability.
- The reference reliability table must remain unchanged for every scenario.
- The same initial belief, graph, context distribution, costs, and target must be used by both methods.
- Every selected plan must be evaluated under the reference recomputation table.
- Cost regret is reported only when both selected plans are reference-feasible.

## Limitations

All probabilities and costs are synthetic. The oracle assumes access to the true reference model. The experiment isolates one source of misspecification and does not establish statistical calibration or deployment robustness. The current optimizer minimizes deterministic direct action cost only; stochastic failure costs, interaction costs, external side effects, and sequential policies remain outside scope.

## Implementation

- `src/race/v2/recompute_reliability_misspecification.py`
- `tests/v2/test_recompute_reliability_misspecification.py`
- `scripts/run_race_v2_recompute_reliability_misspecification.py`
