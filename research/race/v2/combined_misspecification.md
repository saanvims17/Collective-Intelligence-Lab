# RACE v2 M6.4: Combined recovery-model misspecification

## Research question

How do simultaneous errors in estimated recomputation success and shared execution-context probabilities interact to affect recovery-plan selection, reference-model reliability, feasibility, and direct recovery cost?

This experiment tests interaction under a controlled synthetic model. It does not assume that combined errors necessarily have a super-additive effect.

## Controlled model

- Artifacts: A, B, C.
- Semantic dependencies: A -> B -> C.
- Initial marginal validity: 0.90 for each artifact.
- Initial dependence: P(A=1, B=1) varies from 0.80 to 0.90 in increments of 0.01; C is independent of (A, B).
- Reference shared context: healthy 0.90, degraded 0.10.
- Reference conditional recomputation success: 0.99 in healthy context and 0.20 in degraded context, for every artifact.
- Direct recomputation costs: A=1.5, B=1.0, C=0.7; preserve costs are zero.
- Completeness target: 0.70 through 0.90 in increments of 0.01.

## Factorial perturbations

Two factors are varied independently:

1. Shared-context prior logit shift: -1.0, -0.5, 0.0, +0.5, +1.0.
2. Recompute-success logit shift: -1.0, -0.5, 0.0, +0.5, +1.0.

For a reference probability p and additive log-odds shift delta:

    p_est = sigmoid(logit(p) + delta)

The context perturbation is applied to the healthy-context probability; degraded probability is its complement. The recomputation perturbation applies the same shift to every artifact's conditional success probability in each context.

The full default grid contains 5 x 5 x 11 x 21 = 5,775 scenarios.

## Four planner conditions

Each scenario is evaluated with four planner conditions:

- **oracle_joint:** reference context and reference recomputation table.
- **context_only:** perturbed context prior and reference recomputation table.
- **recompute_only:** reference context and perturbed recomputation table.
- **joint_misspecified:** both perturbed context prior and perturbed recomputation table.

All four selected plans are evaluated against the same reference context, reference recomputation table, initial joint integrity belief, graph, costs, and completeness target.

Each planner exactly enumerates all eight preserve/recompute plans. The default study therefore performs 5,775 x 4 x 8 = 184,800 plan evaluations. No Monte Carlo sampling is used.

## Outcomes

For each planner condition, record:

- Selected action plan and planner status.
- Planner-predicted all-artifact reliability.
- Reference-model all-artifact reliability.
- Reference feasibility.
- Decision disagreement relative to the oracle.
- False-feasible decisions: a selected plan fails the reference target.
- False-infeasible decisions: the planner reports infeasible while the reference oracle has a feasible plan.
- Cost regret relative to the oracle, calculated only when both plans are reference-feasible.

The factorial cost interaction is defined as:

    joint cost interaction = joint-misspecified regret
                              - context-only regret
                              - recompute-only regret

It is calculated only when all four selected plans are reference-feasible. Positive values indicate that the joint condition's cost regret exceeds the sum of the two isolated cost regrets for that scenario; negative values indicate less-than-additive cost regret. This is a descriptive decomposition, not a causal estimate or statistical significance test.

## Interpretation limits

All probabilities and costs are synthetic controlled parameters. The oracle is optimal only within this specified finite model. The experiment assumes a single shared context sampled once per execution, fixed context-conditioned recomputation probabilities, and conditional independence of recomputation outcomes given the shared context and post-action semantic prerequisites.

Cost-interaction summaries exclude scenarios where any method is not reference-feasible. They must therefore be interpreted alongside false-feasible and false-infeasible counts, not as a complete safety metric. No deployment-level or empirical robustness claim follows from this simulator alone.
