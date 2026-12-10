# M6.5 Theoretical Properties and Proof Sketches v0.1

**Status:** Proof-ready draft; requires independent mathematical review before paper submission.

## 1. Definitions

Let I={A,B,C}, with one-shot recovery plan a in {P,R}^3. Let theta=(q,mu,rho_A,H,rho_A,D,rho_B,H,rho_B,D,rho_C,H,rho_C,D).

For fixed a and theta, R(a;theta) is the probability that all three post-action artifacts are valid, computed under:
- the specified initial joint distribution;
- one shared latent context U;
- conditional recomputation outcomes independent given U and valid post-action parents;
- topological recovery order A,B,C;
- semantic prerequisite gating.

The ambiguity set is a nonempty compact rectangle:
Theta = product_{j=1}^8 [l_j,u_j],
with all coordinates constrained to valid probability ranges and q constrained to [0.8,0.9].

## 2. Proposition: multi-affinity

For every fixed recovery plan a, R(a;theta) is multi-affine in theta.

### Proof sketch

Expand R as a finite sum over:
- initial state s in {0,1}^3;
- shared context u in {H,D};
- post-action recovery outcomes consistent with the semantic gates.

Each summand is a product of:
1. an initial-state probability;
2. a context probability;
3. conditional action-outcome probabilities.

The initial A/B state probabilities are affine in q. The context probabilities are mu and 1-mu. For each artifact, its recovery probability under a fixed context is either absent (if preserved or blocked) or occurs once as rho_{i,u}; the complementary failure probability is 1-rho_{i,u}. Each artifact is acted on at most once. Thus no scalar coordinate appears with exponent greater than one in any summand. Finite sums preserve multi-affinity.

This proof depends on the one-shot plan, shared-context model and conditional transition factorization. It must be revisited if repeated attempts, action-dependent contexts, state-dependent parameter updates or more complex policies are introduced.

## 3. Corollary: vertex minimization

For a multi-affine function f on a compact rectangle, a minimum is attained at a vertex.

Proof sketch: Fix all coordinates except coordinate 1. The function is affine in coordinate 1, so a minimum over its interval is attained at one of its endpoints. Replace coordinate 1 by a minimizing endpoint. Repeat for coordinates 2 through 8. The resulting point is a vertex whose function value is no greater than the original point. Applying this to a global minimizer establishes existence of a vertex minimizer.

Therefore:
min_{theta in Theta} R(a;theta) = min_{v in Vertices(Theta)} R(a;v).

If intervals have zero width, duplicate vertices may be deduplicated. There are at most 256 vertices.

## 4. Proposition: conditional robust reliability guarantee

If theta_star belongs to Theta and a is robust feasible:
min_{theta in Theta} R(a;theta) >= gamma,
then R(a;theta_star) >= gamma.

Proof: Since theta_star is an element of Theta, the minimum over Theta cannot exceed R(a;theta_star). Therefore R(a;theta_star) is at least the robust minimum, which is at least gamma.

Interpretation: this is a deterministic conditional guarantee given set membership and model correctness. It is not a probability statement about how often the ambiguity set contains the true parameters.

## 5. Proposition: robust feasibility implies nominal feasibility

If theta_hat belongs to Theta and a is robust feasible, then R(a;theta_hat)>=gamma.

Proof: theta_hat is among the models over which the minimum is taken.

This property does not hold if the nominal center is outside the ambiguity set. The implementation should either construct Theta so that its center belongs to it or validate this condition.

## 6. Proposition: monotonicity under ambiguity-set expansion

If Theta_1 is a subset of Theta_2, then for every plan a:
min_{theta in Theta_2} R(a;theta) <= min_{theta in Theta_1} R(a;theta).

Proof: minimizing over a superset cannot yield a larger minimum.

Therefore the robust-feasible plan set for Theta_2 is a subset of the robust-feasible plan set for Theta_1. Expanding an ambiguity set cannot create new robust-feasible plans.

This does not imply that the selected action cost must increase in every implementation if tie-breaking, infeasibility handling or cost models change; under the same fixed objective and feasible-set nesting, the optimal feasible cost cannot improve.

## 7. Complexity

There are 8 plans and at most 256 vertices. Direct robust evaluation requires at most 8*256=2,048 plan-vertex reliability evaluations per scenario, before accounting for the constant-size exact state enumeration.

For 1,215 scenarios, the upper bound is 2,488,320 plan-vertex evaluations.

This is a small-instance exact algorithm. It does not establish scalability to large artifact graphs. A future method may require branch-and-bound, dynamic programming, decomposition or certified approximation.

## 8. Important modeling distinctions

- Parameter uncertainty: theta is uncertain.
- Aleatoric uncertainty: initial states, shared context and recovery outcomes are random conditional on theta.
- Robust parameter optimization: minimize reliability over a parameter set.
- Distributionally robust optimization: optimize over a set of probability distributions. M6.5 is not yet this broader formulation.
- Robust MDP: optimize a sequential policy under uncertain transitions. M6.5 is one-shot and is not an MDP policy problem.

## 9. Open proof/review obligations

Before submission:
1. Independently derive the exact expression for R(a;theta) for all eight plans.
2. Verify the multi-affine claim for every plan, including downstream gating.
3. Check edge cases at q=0.8 and q=0.9 and probability interval boundaries.
4. Confirm interval clipping does not produce empty or invalid sets.
5. Prove or test that the nominal center belongs to the ambiguity set.
6. Check numerical vertex evaluation against independent dense-grid tests on reduced dimensions.
7. Revisit the proof if any model extension changes the conditional factorization.
