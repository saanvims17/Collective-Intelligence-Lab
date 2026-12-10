# M6.5 Experimental Protocol v0.2

**Status:** Frozen protocol; M6.5-D implementation committed; local verification and execution pending.  
**Study type:** Controlled synthetic exact-enumeration experiment.

## 1. Research question

How does uncertainty in the planner's estimates of initial joint artifact integrity, shared execution-context probability and artifact-specific recomputation reliability affect recovery decisions, reference reliability and direct recovery cost? Does robust parameter planning reduce false-feasible decisions, and what conservatism does it introduce?

## 2. Reference system

Graph: A -> B -> C.

Initial states:
- P(A=1)=P(B=1)=P(C=1)=0.90.
- q=P(A=1,B=1) in {0.80,0.85,0.90}.
- P(1,1)=q; P(1,0)=0.9-q; P(0,1)=0.9-q; P(0,0)=q-0.8.
- C is independent of (A,B).

Shared context:
- P(U=healthy)=0.90.
- P(U=degraded)=0.10.

Reference recomputation success:
- rho_i,healthy=0.99;
- rho_i,degraded=0.20;
for each i in {A,B,C}.

Direct costs:
- recompute A: 1.5;
- recompute B: 1.0;
- recompute C: 0.7;
- preserve: 0.

Targets:
gamma in {0.70,0.75,0.80,0.85,0.90}.

All values are synthetic controls, not empirical measurements.

## 3. Factorial design

| Factor | Values | Levels |
|---|---|---:|
| True q | 0.80, 0.85, 0.90 | 3 |
| gamma | 0.70, 0.75, 0.80, 0.85, 0.90 | 5 |
| q-estimation bias | -0.02, 0, +0.02 | 3 |
| context logit shift | -0.5, 0, +0.5 | 3 |
| recompute logit shift | -0.5, 0, +0.5 | 3 |
| ambiguity width multiplier | 0.5, 1.0, 1.5 | 3 |

Total scenarios: 3*5*3*3*3*3 = 1,215.

Scenario IDs must be constructed from factor indices, not rounded floating-point parameter strings, to avoid collisions.

## 4. Point-estimate perturbations

q_hat = clip(q + delta_q, 0.8, 0.9).

For p in (0,1), define logit(p)=ln(p/(1-p)) and sigmoid(x)=1/(1+exp(-x)).

mu_hat = sigmoid(logit(0.90)+delta_mu).

rho_hat_i,H = sigmoid(logit(0.99)+delta_rho).
rho_hat_i,D = sigmoid(logit(0.20)+delta_rho).

The same recomputation shift is applied to all artifact/context cells in this controlled pilot. The ambiguity set still has artifact/context-specific interval coordinates.

## 5. Ambiguity radii

Base radii:
- q: 0.02;
- mu: 0.03;
- each healthy recomputation probability: 0.01;
- each degraded recomputation probability: 0.05.

Multiply all base radii by w in {0.5,1.0,1.5}, then clip to:
- q in [0.8,0.9];
- other probabilities in [0,1].

The true parameter vector is tested for membership in the resulting set. These radii are sensitivity choices, not statistical confidence intervals.

Potential edge case: interval clipping and q support must be validated, and interval centers must be recorded after perturbation and clipping.

## 6. Methods

1. oracle_joint: true reference model, joint initial belief.
2. nominal_joint: perturbed point estimates, joint initial belief.
3. robust_joint: same perturbed estimates and rectangular set; select minimum-cost plan satisfying worst-case reliability.
4. nominal_independent: factorized initial A/B integrity belief using the estimated marginals; retain the same shared context and recomputation estimates.

All plans are evaluated under the same original correlated reference model. Report predicted and reference reliability separately.

## 7. Exact evaluation

For each scenario:
- enumerate all 8 action plans;
- evaluate nominal reliability for nominal methods;
- enumerate at most 256 ambiguity-set vertices for robust reliability;
- evaluate every selected plan under the true reference model;
- record infeasible status explicitly;
- apply identical cost and tie-breaking rules.

No Monte Carlo is used. The result is exact with respect to the specified finite-state transition model and floating-point arithmetic.

## 8. Metrics

Per method:
- selected status and plan;
- planner-predicted reliability;
- robust lower reliability bound, where applicable;
- reference-model reliability;
- reference feasibility;
- direct recovery cost;
- ambiguity-set coverage of the true parameter vector.

Paired method comparisons:
- decision disagreement against oracle;
- false feasible: selected plan but reference reliability < gamma;
- false infeasible: planner reports infeasible while oracle has a reference-feasible plan;
- cost regret on explicitly defined paired reference-feasible subsets;
- conservatism: additional cost or infeasibility compared with nominal planning;
- robust-feasible rate and reference-feasible rate.

Do not combine false-feasible, false-infeasible and cost-regret results into one average. Report denominators for every metric.

## 9. Statistical reporting

The simulator is deterministic and exact for each parameter configuration. Confidence intervals over these fixed grid points are not sampling confidence intervals and should not be presented as such.

If later stochastic agent tasks are added:
- define independent task groups;
- use multiple seeds;
- preserve paired scenario comparisons;
- use group-level bootstrap or another justified interval procedure;
- report the number of groups and scenarios separately.

## 10. Audit requirements

Independent audit must:
1. Parse the complete scenario JSON.
2. Reconstruct initial state probabilities.
3. Reconstruct perturbed estimates and ambiguity intervals.
4. Enumerate all 8 plans independently of project code.
5. Enumerate all ambiguity vertices independently.
6. Recalculate robust and nominal reliability.
7. Recalculate selected plans, feasibility, cost and tie-breaking.
8. Verify ambiguity-set coverage.
9. Recalculate aggregate and per-factor summaries.
10. Report zero mismatches or enumerate every discrepancy.

## 11. Acceptance criteria

- All probability inputs are finite and in valid ranges.
- q intervals respect [0.8,0.9].
- No ambiguity interval is empty.
- All 8 plans are considered for each scenario.
- At most 256 unique vertices are evaluated per plan.
- Exact results match an independent implementation within a declared numerical tolerance.
- Predicted reliability is never mislabeled as empirical observed reliability.
- Coverage and false-feasible/false-infeasible denominators are explicit.
- Output includes code commit, config, environment, seeds (if any), and scenario manifest.

## 12. Implementation record\n\nThe M6.5-D runner is implemented in `race.v2.robust_parameter_experiment` with CLI entry point `research/race/scripts/run_race_v2_m65_robust_parameter_experiment.py`. It writes raw scenario results, a scenario manifest, and aggregate summaries. The summary includes per-factor breakdowns, ambiguity-set coverage, and robust conditional diagnostics. The runner uses deterministic exact reliability calculations and no Monte Carlo. Local execution and independent scenario-level audit remain pending.\n\n## 13. Limitations

This experiment cannot establish statistical coverage, deployment reliability, generalization to large graphs, effectiveness on real agent traces, or superiority over all workflow recovery methods. It is a controlled study of robust parameter uncertainty in a small recovery model.
