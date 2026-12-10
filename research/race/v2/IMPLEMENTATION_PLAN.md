# RACE v2 Incremental Implementation Plan

## Branch

`research/race-v2-stochastic-simulator`

## Isolation

All v2 work lives under `research/race/v2/` and
`research/race/src/race/v2/`. Do not modify v1 files, v1 tests, or existing
experiment outputs in this milestone.

## Milestones

### M0 — Specification
- [x] Six-artifact workflow defined.
- [x] Joint initial integrity requirement documented.
- [x] Shared latent execution context documented.
- [x] Eight counterfactuals documented.
- [x] Initial state encoding and probability validation contract implemented.

### M1 — Core probability types
- [x] Immutable binary `ArtifactState` model.
- [x] Joint integrity belief with exact joint-state probabilities.
- [x] Marginal and joint event probability queries derived from the joint belief.
- [x] Shared execution-context distribution model.
- [x] Validation for malformed states, probabilities, and normalization.
- [x] Unit tests authored for valid and invalid model inputs.
- [ ] Run focused tests in the user's local Python environment and record results.

### M2 — Exact transition engine
- [ ] Enumerate initial joint states.
- [ ] Enumerate shared latent contexts.
- [ ] Enumerate recomputation outcomes in topological order.
- [ ] Preserve post-action prerequisite states for descendants.
- [ ] Aggregate equal final states without losing probability mass.
- [ ] Tests for normalization and CF-03 analytic probabilities.

### M3 — Reliability and cost evaluation
- [ ] Task, critical-set, and all-artifact reliability.
- [ ] Direct action cost and deterministic action budget.
- [ ] Tests for CF-05 and CF-06.

### M4 — Exact optimizer
- [ ] Enumerate preserve/recompute action plans.
- [ ] Filter by all active reliability targets and budget.
- [ ] Deterministic tie-breaking.
- [ ] Explicit infeasible result.
- [ ] Compare selected plans with hand-calculated counterfactual oracles.

### M5 — Baselines and experiment runner
- [ ] Preserve All and Recompute All.
- [ ] Deterministic and independent-probability baselines.
- [ ] Exact joint RACE v2 optimizer.
- [ ] Reproducible scenario manifests and result records.
- [ ] Predicted reliability separated from empirical sampled reliability.

## Verification policy

Each milestone adds tests before the next milestone begins. A commit must
contain only a coherent, reviewable increment. Do not label an experiment as
empirical evidence until it has been executed, audited, and analyzed.
