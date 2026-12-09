# RACE Research Problem and Scope

## Working title

*RACE: Recoverability-Aware Computation and Execution for Autonomous Software Engineering Agents*

## Problem

Long-horizon autonomous agents generate intermediate outputs that later steps depend on: requirements interpretations, plans, retrieved evidence, source files, patches, tool outputs, configurations, test results, and execution state. When an intermediate output is wrong or becomes stale, blindly continuing can propagate errors; restarting the entire workflow can discard useful work and incur unnecessary cost.

Existing dependency systems can identify computational relationships, while agent-debugging and rollback systems can diagnose failures or restore earlier state. RACE investigates the decision problem between these extremes: which artifacts remain trustworthy, which require revalidation, which must be recomputed, and which external effects require compensation?

## Central research question

Can an autonomous system minimize expected execution and recovery cost by estimating artifact validity and planning selective recovery over typed dependencies, while maintaining a predefined target probability of final task success?

## Supporting research questions

- RQ1 — Validity: Can artifact validity be estimated from provenance, dependency state, context, and verification evidence with calibrated uncertainty?
- RQ2 — Contamination: How accurately can a system identify artifacts whose validity may have been affected by an upstream failure, without equating reachability with invalidity?
- RQ3 — Recovery: Can joint preserve/revalidate/recompute/rollback/compensate planning reduce recovery cost while controlling false preservation?
- RQ4 — Resource allocation: Can execution and verification resources be allocated under an explicit final-success reliability constraint?
- RQ5 — Generalization: Do the methods transfer across repositories, task types, models, tools, and compound failures?

## Candidate contributions (hypotheses, not established novelty)

1. **Semantic-validity-aware artifact state:** represent an artifact's operational lifecycle separately from its estimated semantic validity, evidence completeness, dependency freshness, provenance, and external-effect properties.
2. **Joint selective recovery planning:** choose recovery actions across a dependency graph while accounting for downstream impact, verification value, recomputation cost, action interactions, and external compensation.
3. **Reliability-constrained computation and recovery:** jointly allocate model, agent, tool, and verification effort under an explicit final-task success constraint.

Each contribution requires a targeted novelty audit and empirical comparison with the closest prior systems before it can be presented as novel.

## Initial scope

The first implementation is a software-engineering artifact registry and typed dependency graph. It will be evaluated first on controlled synthetic workflows with known ground-truth validity and injected faults. Integration with live coding agents comes later, after deterministic correctness and fault-injection tests pass.

The first prototype will not:
- make autonomous recovery decisions;
- claim semantic validity from dependency reachability alone;
- infer calibrated probabilities from heuristic scores;
- execute rollback or compensation against real external services;
- change existing CIL research tracks.

## Outcome measures to develop

- Artifact-validity Brier score, calibration error, AUROC/AUPRC.
- Invalid-artifact reuse and false invalidation rates.
- Fault-contamination precision/recall.
- Final task success and recovery success.
- Recomputed/preserved/revalidated artifact counts.
- LLM tokens, model calls, tool calls, verification cost, recovery cost, and wall-clock latency.
- External-effect consistency and compensation success.

## Scope and claims discipline

The first release is infrastructure, not a validated recovery algorithm. A working registry or graph does not establish that RACE improves reliability or cost. Such claims require controlled experiments, matched reliability targets, appropriate baselines, and uncertainty intervals.
