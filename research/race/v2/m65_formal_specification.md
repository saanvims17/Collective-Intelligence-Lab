# M6.5 Formal Specification v0.2

**Project:** RACE — Reliability-Aware Recovery and Coordination in Multi-Agent Systems  
**Milestone:** M6.5-A  
**Status:** Formal model frozen; M6.5-B/C and M6.5-D implementations committed; local test verification pending  
**Baseline:** RACE v2 stochastic simulator; M6.4 combined misspecification study

## 1. Research question

Can a recovery planner select artifact-recovery actions that satisfy an explicit all-artifact reliability target when the planner's estimates of initial artifact integrity and action-conditioned recovery probabilities are uncertain?

M6.5 isolates epistemic uncertainty about model parameters from aleatoric randomness in initial artifact states, shared execution context, and recovery outcomes.

## 2. Scope

The first study is a one-shot, centralized recovery-planning problem over three artifacts. It is not a sequential robust MDP, a distributed optimization algorithm, or a general distributionally robust optimization model.

Included:
- joint initial integrity of A and B;
- independent initial integrity of C;
- semantic dependency chain A -> B -> C;
- one shared latent execution context;
- artifact- and context-conditioned recomputation probabilities;
- PRESERVE and RECOMPUTE actions;
- deterministic direct action costs;
- all-artifact chance constraint;
- rectangular parameter uncertainty and exact vertex evaluation.

Excluded:
- sequential belief updates;
- VERIFY, ROLLBACK, ABSTAIN and external-action reconciliation;
- uncertain costs;
- learned parameter estimators;
- distributional ambiguity over arbitrary probability laws;
- parallel/distributed recovery execution.

## 3. Artifacts and dependencies

Let I = {A, B, C}. Their semantic dependency graph is A -> B -> C:
- A: retrieved evidence;
- B: analysis plan, requiring valid A;
- C: final result, requiring valid B.

Each initial integrity state S_i belongs to {0,1}, where 1 means valid.

The initial marginal probabilities are fixed in the controlled pilot:
P(S_A=1) = P(S_B=1) = P(S_C=1) = 0.9.

The initial dependence of A and B is parameterized by q = P(S_A=1,S_B=1), with q in [0.8,0.9]. The joint distribution is:
- P(1,1) = q;
- P(1,0) = 0.9 - q;
- P(0,1) = 0.9 - q;
- P(0,0) = q - 0.8.

C is initially independent of (A,B), with P(S_C=1)=0.9.

## 4. Recovery actions and transitions

For each i in I, choose a_i in {P,R}, where P = PRESERVE and R = RECOMPUTE. A plan a=(a_A,a_B,a_C) has 2^3=8 possible action assignments.

PRESERVE:
S_i' = S_i.

RECOMPUTE:
- A can be recomputed without an artifact parent.
- B recomputation can produce a valid B' only if A'=1.
- C recomputation can produce a valid C' only if B'=1.
- If the required post-action parent is invalid, the recomputed child is invalid.

Let U in {H,D} be a shared execution context, healthy or degraded:
P(U=H)=mu; P(U=D)=1-mu.

Conditional on valid semantic parents and context u, recomputation succeeds with probability rho_{i,u}. The same U is shared by all recomputation actions in a scenario, inducing dependence between their outcomes after marginalizing U. Conditional independence of recomputation outcomes given U and the post-action parent states is a modeling assumption.

**Initial-state/context independence assumption:** the complete initial integrity vector (A,B,C) is independent of U. Thus the joint mass for an initial state and context is the product of their probabilities. This is an explicit assumption inherited from the current exact transition engine; it is not inferred from the synthetic data. The initial dependence between A and B, and independence of C from (A,B), remain as specified above.

The uncertain parameter vector is:
theta = (q, mu, rho_A,H, rho_A,D, rho_B,H, rho_B,D, rho_C,H, rho_C,D).

The reference pilot values are q in {0.80,0.85,0.90}, mu=0.90, rho_i,H=0.99 and rho_i,D=0.20 for each artifact i. These are synthetic ground-truth parameters, not empirical measurements.

## 5. Reliability and cost

For plan a and parameter vector theta, define all-artifact reliability:
R(a;theta) = P_theta(S_A'=1,S_B'=1,S_C'=1 | a).

Direct recovery cost is:
C(a) = 1.5 * 1[a_A=R] + 1.0 * 1[a_B=R] + 0.7 * 1[a_C=R].

This is deliberately a deterministic action-cost model. It excludes latency, verification cost, interaction cost, failure penalties and external side-effect cost.

## 6. Nominal and robust planning

Let theta_hat be the planner's point estimate and Theta be its ambiguity set.

Nominal planner:
minimize C(a), subject to R(a;theta_hat) >= gamma.

Robust parameter planner:
minimize C(a), subject to min_{theta in Theta} R(a;theta) >= gamma.

If no plan satisfies the constraint, return INFEASIBLE. Do not silently relax gamma or the ambiguity set.

Use deterministic tie-breaking: minimum direct cost, then fewer recomputations, then preserve-first order A,B,C. The oracle uses the true reference parameter vector and the same tie-breaking rule.

## 7. Ambiguity set

The initial ambiguity set is rectangular in the eight scalar parameters:
Theta = Q x M x product_{i,u} R_{i,u}.

For estimated centers and radii:
Q = [q_hat-epsilon_q, q_hat+epsilon_q] intersect [0.8,0.9];
M = [mu_hat-epsilon_mu, mu_hat+epsilon_mu] intersect [0,1];
R_{i,u} = [rho_hat_{i,u}-epsilon_{i,u}, rho_hat_{i,u}+epsilon_{i,u}] intersect [0,1].

The base radii in the pilot are:
- epsilon_q = 0.02;
- epsilon_mu = 0.03;
- epsilon_i,H = 0.01;
- epsilon_i,D = 0.05.

A width multiplier w in {0.5,1.0,1.5} scales all radii before clipping. These radii are sensitivity parameters, not confidence intervals. M6.5 reports whether the true parameter vector lies in Theta. Statistical calibration is deferred to M6.6.

The rectangular set does not encode statistical dependence between parameter-estimation errors. It is an explicit modeling choice and may be conservative or may fail to contain the true joint parameter vector.

## 8. Exact evaluation

For a fixed action plan, enumerate:
1. the four possible initial (A,B) states and two possible C states;
2. the two shared execution contexts;
3. all conditional recovery outcomes in topological order A,B,C.

The resulting probability is evaluated exactly by finite summation; no Monte Carlo is used in M6.5.

For the specified chain, define y_AB(u) as the probability that A' and B' are both valid conditional on context u:

- PRESERVE A, PRESERVE B: y_AB(u) = q;
- PRESERVE A, RECOMPUTE B: y_AB(u) = 0.9 * rho_B,u;
- RECOMPUTE A, PRESERVE B: y_AB(u) = 0.9 * rho_A,u;
- RECOMPUTE A, RECOMPUTE B: y_AB(u) = rho_A,u * rho_B,u.

Define z_C(u) = 0.9 when C is preserved and z_C(u) = rho_C,u when C is recomputed. Then:

R(a;theta) = mu * y_AB(H) * z_C(H) + (1-mu) * y_AB(D) * z_C(D).

This closed form follows from the stated initial-state/context independence and conditional recovery-outcome independence assumptions. It must be checked against the exact transition engine for every one of the eight action plans and parameter-boundary cases.

For this three-artifact model, R(a;theta) is multi-affine in the eight scalar parameters. Therefore its minimum over a rectangular compact ambiguity set is attained at a vertex. At most 2^8=256 vertices are evaluated for each plan (2,048 plan-vertex evaluations per scenario across all eight plans). Degenerate intervals reduce the number of unique vertices.

## 9. Experimental comparison

Methods:
- oracle_joint: point estimate equals true reference parameters;
- nominal_joint: biased point estimates, joint initial belief;
- robust_joint: same estimates and ambiguity set, worst-case reliability;
- nominal_independent: factorized initial A/B belief, otherwise same point estimates.

All selected plans are evaluated under the same true reference model. Report planner-predicted reliability separately from reference-model reliability. The independent planner is evaluated against the original correlated reference belief.

The robust optimizer in M6.5-B/C is deliberately limited to this exact A -> B -> C graph and the all-artifact target. It enumerates all eight action plans and all ambiguity-set vertices, minimizes deterministic direct action cost, then breaks ties by fewer recomputations and PRESERVE-first order A,B,C. It does not silently approximate the robust minimum or extend the claim to other graph structures.

## 10. M6.5-D implementation\n\nThe controlled factorial runner is implemented in `race.v2.robust_parameter_experiment`. It constructs the four planners, records point estimates and ambiguity intervals, evaluates selected plans under the common true reference model, and reports per-factor summaries and coverage-conditional robust diagnostics. The independent baseline factorizes the estimated initial A/B marginals, setting q=0.81 while retaining the estimated context and recomputation parameters. The experiment remains synthetic; execution and independent audit are pending.\n\n## 11. Interpretation boundary

A robust-feasibility guarantee is conditional on the true parameter vector belonging to Theta and on the transition model being correctly specified. The synthetic pilot does not establish statistical coverage, real-world reliability, or deployment effectiveness. M6.6 must construct and evaluate statistically grounded uncertainty sets from finite observations.
