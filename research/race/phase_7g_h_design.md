# Phase 7G-H — Recovery Efficiency and Comparative Reliability

**Status:** Design frozen for implementation; no new policy results are claimed.

## 1. Motivation

The Phase 7G-G held-out pilot used 1,591 scenarios from 43 held-out workflow-seed groups. CONDITIONED_RACE achieved 100% required-task success and 100% realized all-artifact plan success, matching RACE task success while incurring a mean synthetic cost of 8.7297 versus 6.2973. Its preservation ratio was 34.31%, versus 100% for RACE.

The code audit identified a concrete source of over-recovery in `PosteriorConditionedRecoveryStrategy`: each RECOMPUTE option unconditionally requires every semantic prerequisite's RECOMPUTE option. This encodes an action dependency, not the actual semantic precondition. A dependent artifact may be recomputed successfully when its prerequisites are already valid; those prerequisites do not necessarily need to be recomputed.

This phase corrects the decision semantics. It must not lower recomputation by changing cost weights or by using evaluator/oracle labels.

## 2. Research question

Can posterior-conditioned recovery select a lower-cost joint action plan by reasoning about state-dependent recovery outcomes, while retaining the same explicit reliability target and the same agent/evaluator information boundary?

## 3. Formal decision model

Let:

- (V) be artifacts in a task;
- (Z=(Z_v)_{v\in V}\) be the latent initial validity state with posterior (P(Z\mid E));
- (A=(A_v)_{v\in V}\) be a selected action assignment;
- (Pa_s(v)) be the declared semantic prerequisites of artifact (v);
- (Y_v(Z,A)\in\{0,1\}) be final validity after executing the selected plan.

For the first controlled transition model:

```text
If A_v = PRESERVE:
    Y_v = Z_v

If A_v = RECOMPUTE:
    Y_v = 1, if every semantic prerequisite u in Pa_s(v) has Y_u = 1
    Y_v = 0, otherwise
```

Artifacts are evaluated in dependency topological order. A root artifact has no semantic prerequisites, so recomputation makes it valid under this deterministic synthetic action model.

The optimizer evaluates the full joint posterior, not independent marginal probabilities:

```text
Reliability_task(A) = sum_z P(z | E) * 1[all required artifacts are valid under Y(z,A)]
Reliability_all(A)  = sum_z P(z | E) * 1[all artifacts are valid under Y(z,A)]
ExpectedCost(A)     = sum_z P(z | E) * Cost(z,A)
```

The initial implementation may use state-independent action costs, in which case ExpectedCost reduces to the sum of selected action costs. It must retain a cost-ledger breakdown and allow later state-dependent verification/recomputation costs.

The optimization problem is:

```text
minimize_A ExpectedCost(A)
subject to Reliability_task(A) >= target_reliability
```

Also report Reliability_all(A), but do not silently substitute it for required-task reliability. The current Phase 7G-G all-artifact plan-success metric and task-success metric must remain separately named and comparable.

## 4. Critical semantic correction

Remove the unconditional constraint:

```text
RECOMPUTE(v) => RECOMPUTE(u) for every semantic prerequisite u
```

Replace it with state-dependent transition evaluation:

- If prerequisite (u) is initially valid and preserved, it remains valid.
- If prerequisite (u) is initially invalid and preserved, it remains invalid.
- If prerequisite (u) is recomputed, its final validity depends on its own semantic prerequisites.
- A dependent recomputation succeeds exactly when its semantic prerequisites are valid after their selected actions.

This permits recomputing a child while preserving an already-valid parent. It does not permit a child to succeed when a required parent remains invalid.

Do not make the policy oracle-aware. The policy sees only posterior probabilities, evidence, declared task semantics, action costs, and reliability target. The evaluator's sampled/known initial state is used only after the complete action assignment is fixed, to score the simulated outcome.

## 5. Exact small-instance algorithm

Implement a separate posterior-transition optimizer rather than silently changing the existing Phase 6 optimizer contract.

Inputs:
- complete posterior joint states and their normalized probabilities;
- artifact IDs and topological order;
- semantic prerequisite edges;
- one or more action candidates per artifact;
- required artifact IDs;
- action costs and optional pairwise interaction costs;
- reliability target and maximum plan-evaluation limit.

For each feasible action assignment:
1. For each posterior state, initialize the artifact validity state.
2. Traverse artifacts in topological order.
3. Apply PRESERVE/RECOMPUTE transition semantics.
4. Calculate required-task and all-artifact success indicators.
5. Aggregate posterior-weighted task reliability, all-artifact reliability, and expected cost.
6. Retain only plans meeting the required-task reliability target.
7. Select minimum expected cost, with deterministic lexicographic tie-breaking.

The algorithm is exact only over the supplied finite action set, finite posterior, and deterministic synthetic transition model. Keep a hard enumeration limit. Do not claim scalability beyond tested small graphs.

## 6. Required diagnostics

For every execution, record:
- selected action per artifact;
- posterior marginal invalidity per artifact;
- predicted required-task reliability;
- predicted all-artifact reliability;
- target and reliability margin;
- expected plan cost and per-action cost;
- number of candidate plans evaluated and feasible;
- realized required-task success;
- realized all-artifact success;
- initial/final validity and recovery action per artifact;
- policy, posterior, transition-model, and optimizer versions.

For aggregate reports, include:
- task success and all-artifact plan success separately;
- paired cost and success differences;
- preservation ratio;
- false preservation and false invalidation;
- unnecessary recomputation proxy, explicitly qualified;
- recomputation count and cost;
- performance by fault type and clean controls;
- group-level paired bootstrap intervals.

## 7. Fair comparison protocol

Run original RACE and the new posterior-transition policy on exactly the same held-out scenarios, with the same declared semantic prerequisites, action cost ledger, required artifacts, and reliability target.

Original RACE must not be assigned an invented predicted probability. Report its realized task and all-artifact success. Compare predicted-versus-realized reliability only for methods that actually emit a prediction.

Preserve:
- dataset ID and split seed;
- original benchmark integrity report;
- all raw execution records;
- independent workflow-seed group as the bootstrap unit;
- existing Phase 7G-G output directory unchanged.

Create a new dataset/output identifier for every changed benchmark or policy version. Never overwrite prior results.

## 8. Tests and acceptance criteria

Unit tests must cover:
1. Recomputing a child while preserving a valid parent succeeds.
2. Recomputing a child while preserving an invalid parent fails.
3. Recomputing an invalid parent and then its child succeeds.
4. Recomputing an already-valid parent is not required for child recovery.
5. Posterior-weighted reliability matches hand-calculated small examples.
6. Joint posterior correlation is retained; marginal multiplication is not used.
7. Required-task and all-artifact reliability differ correctly when a non-required artifact remains invalid.
8. The optimizer rejects plans below target and selects the minimum-cost feasible plan.
9. Deterministic tie-breaking and candidate-space limits work.
10. Oracle labels are not present in policy inputs or decision-time objects.
11. Existing Phase 6 optimizer and existing RACE baseline behavior remain unchanged.
12. End-to-end matched comparison preserves group IDs and scenario pairing.

Acceptance requires:
- all existing RACE tests pass;
- all new tests pass;
- the original Phase 7G-G reports remain unchanged;
- a new held-out experiment reports both predicted and realized metrics;
- any cost improvement is reported with group-level uncertainty;
- no claim of real-world reliability or empirical novelty is made from this synthetic benchmark alone.

## 9. Explicit limitations

The first transition model is deterministic and synthetic. It does not yet model stochastic recomputation failures, verification action outcomes, external side effects, rollback checkpoints, compensation, uncertain semantic edges, parameter uncertainty, or real repository execution. Those belong to subsequent robustness and benchmark-expansion phases.

A lower synthetic cost is evidence only for this controlled model. It is not proof of real-world efficiency or generalization.
