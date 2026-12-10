# M6.5 Assumptions, Limitations and Claim Boundaries

## 1. Model assumptions

1. Three artifacts form a fixed dependency chain A -> B -> C.
2. Artifact integrity is binary.
3. Initial A/B integrity has fixed marginals 0.90 and a single dependence parameter q.
4. Initial C integrity is independent of (A,B), with marginal 0.90.
5. One shared latent execution context U affects all recomputations in a scenario.
6. Conditional on U and valid post-action parents, recomputation outcomes are independent.
7. Each artifact receives exactly one action in a one-shot plan.
8. Recompute success depends on artifact identity and shared context, not on additional hidden state.
9. Recomputing a child with an invalid required parent cannot produce a valid child.
10. Recovery cost is deterministic and additive.
11. The ambiguity set is rectangular in the eight scalar parameters.
12. The true parameter vector is not assumed to belong to the ambiguity set; membership is measured.

## 2. Aleatoric and epistemic uncertainty

Aleatoric uncertainty:
- initial artifact integrity state;
- shared execution context;
- stochastic recomputation outcomes.

Epistemic uncertainty:
- uncertainty about q;
- uncertainty about healthy-context probability mu;
- uncertainty about recomputation probabilities rho_i,u.

The robust planner protects against parameter values in a specified set. It does not learn those parameters in M6.5.

## 3. Claim boundaries

Permitted if verified:
- exact robust reliability for the specified finite-state model;
- conditional reliability guarantee when the true parameter vector belongs to the ambiguity set;
- exact vertex minimization under the stated multi-affine and rectangular assumptions;
- measured false-feasible, false-infeasible, cost and coverage results on the synthetic grid.

Not permitted from M6.5 alone:
- statistical 95% confidence guarantee;
- real-world reliability guarantee;
- claim that robust optimization or ambiguity sets are novel;
- claim of first uncertainty-aware multi-agent recovery system;
- claim of sequential robust control or robust MDP;
- claim of distributionally robust optimization over arbitrary distributions;
- claim of scalability to large agent graphs;
- deployment safety claim.

## 4. Known limitations

- Three artifacts only.
- One-shot centralized action selection.
- No sequential verification or replanning.
- No dynamic graph changes.
- No partial observability updates after recovery actions.
- No uncertain costs or action durations.
- No external side effects.
- No agent-specific policy negotiation.
- Rectangular parameter uncertainty may be conservative and may ignore parameter-estimation dependence.
- Fixed initial marginals do not cover uncertainty in marginal integrity probabilities.
- Synthetic parameters are selected for controlled sensitivity experiments.
- Exact vertex enumeration scales exponentially with the number of uncertain scalar parameters.

## 5. M6.6 requirements

A statistically grounded extension must:
- estimate the full initial integrity distribution from data;
- estimate context and action-conditioned transition probabilities;
- define independent sampling units or model clustered dependence;
- construct simultaneous uncertainty regions or a justified joint confidence region;
- report finite-sample coverage on held-out trials;
- examine distribution shift;
- distinguish confidence-set coverage from empirical task success.

## 6. Research integrity

M6.5 is not considered validated until the user runs the implementation and tests locally, the complete outputs are independently audited, and the literature comparison is expanded into a reproducible search-and-screening protocol. No local tests or experiments are claimed by this document.
