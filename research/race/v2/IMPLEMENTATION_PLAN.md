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
- [x] Run focused tests in the user's local Python environment and record results (19 passed).

### M2 — Exact transition engine
- [x] Enumerate initial joint states.
- [x] Enumerate shared latent contexts.
- [x] Enumerate recomputation outcomes in topological order.
- [x] Preserve post-action prerequisite states for descendants.
- [x] Aggregate equal final states without losing probability mass.
- [x] Tests authored for normalization and the CF-03 analytic probabilities.
- [x] Run focused transition-engine tests in the user's local Python environment and record results (28 passed).

Implementation: `src/race/v2/transition_engine.py` provides an exact finite-state transition distribution for a complete preserve/recompute plan. A shared context is sampled once; recomputation outcomes are conditionally independent given that context and post-action semantic prerequisites. This conditional-independence assumption is explicit and should be challenged in later model validation.

### M3 — Reliability and cost evaluation
- [x] Task, critical-set, and all-artifact reliability.
- [x] Direct action cost and deterministic action budget.
- [x] Tests authored for CF-05 and CF-06.
- [x] Run focused evaluation tests in the user's local Python environment and record results (36 total v2 tests passed).

Implementation: `src/race/v2/evaluation.py` evaluates exact reliability events from the final joint belief, computes deterministic direct action cost for a fixed plan, and reports whether optional reliability lower bounds and an action-cost budget are met. It does not yet model stochastic failure/interaction costs.

### M4 — Exact optimizer
- [x] Enumerate preserve/recompute action plans.
- [x] Filter by all active reliability targets and budget.
- [x] Deterministic tie-breaking.
- [x] Explicit infeasible result.
- [x] Add counterfactual tests for CF-01, CF-02, CF-05, CF-06, and CF-07.
- [x] Run optimizer and full v2 tests in the user's local Python environment and record results (45 passed in 0.12s; Python 3.12.16).

Implementation: `src/race/v2/optimizer.py` exhaustively evaluates all `2**N` complete action plans using the exact stochastic transition engine. It minimizes deterministic direct action cost, then breaks ties by fewer recomputations and PRESERVE-first graph order. It refuses runs exceeding `max_plans`; it does not approximate or silently truncate the search.

### M5 — Baselines and experiment runner
- [x] Preserve All and Recompute All reference plans.
- [x] Deterministic marginal-threshold baseline.
- [x] Independent-integrity approximation baseline (product of marginals; shared recovery context retained).
- [x] Exact joint RACE v2 optimizer available as the joint-belief method.
- [x] Reproducible scenario manifests and JSON-compatible result records.
- [x] Policy-visible and evaluator-only beliefs recorded separately.
- [x] Planner-predicted and reference-predicted reliability reported separately.
- [x] Sampled reference-model outcomes recorded with stable per-method seeds.
- [x] Paired method evaluation on identical scenarios.
- [x] Group-level cost summaries and uncertainty intervals (normal approximation).
- [x] Tests authored for reproducibility, reference-model evaluation, infeasibility, and serialization.
- [x] Run the full v2 test suite in the user's local environment and record results (55 passed in 0.12s; Python 3.12.16).

Initial M5 implementation: `src/race/v2/baselines.py` provides fixed Preserve All and Recompute All plans, a transparent deterministic marginal-threshold rule, and an independent-integrity approximation that preserves marginals but factorizes the initial joint belief. This baseline isolates initial artifact-correlation assumptions; it deliberately retains the shared execution-context model. Local verification is pending.

## Verification policy

Each milestone adds tests before the next milestone begins. A commit must
contain only a coherent, reviewable increment. Do not label an experiment as
empirical evidence until it has been executed, audited, and analyzed.


### M6 — Counterfactual scenario generator (first increment)
- [x] Implement deterministic CF-01 through CF-08 scenario generation.
- [x] Expand CF-05 into task-only and completeness variants.
- [x] Expand CF-08 into correlated and independent beliefs with identical marginals.
- [x] Preserve stable scenario IDs and eight conceptual group IDs.
- [x] Add analytical tests for CF-01, CF-02, CF-03, CF-04, CF-05, CF-06, CF-07, and CF-08.
- [x] Run the complete v2 test suite locally and record results (63 passed in 0.15s; Python 3.12.16).
- [x] Add the executable benchmark runner and persisted experiment artifacts.
- [x] Add benchmark-level integrity checks and paired aggregate analysis.

Implementation: `src/race/v2/counterfactuals.py` currently returns ten scenario instances across eight conceptual counterfactual groups. The initial analytical suite sets observed and reference beliefs equal; it tests the recovery decision logic but does not yet test belief-estimation error. The paired experiment runner keeps those fields separate for a later misspecification study.


### M6 — Counterfactual benchmark (runner implementation)
- [x] Correct CF-04 to separate policy-visible overconfident belief from evaluator-only hidden-corruption reference.
- [x] Implement paired runner across all five reference methods and ten scenario instances.
- [x] Persist raw results, scenario manifest, method/group summaries, paired comparisons, and integrity report.
- [x] Add CF-03 shared-context analytic diagnostic and CF-08 joint-belief diagnostic.
- [x] Add integrity checks for scenario registry, complete 10 x 5 matrix, action maps, probability ranges, CF-03, CF-04, CF-07, and CF-08.
- [x] Add CLI entry point and benchmark tests.
- [ ] Run the complete v2 test suite in the user's local environment.
- [ ] Execute the full benchmark locally and inspect all five generated artifacts.
- [ ] Audit benchmark outputs before interpreting comparative performance.

Implementation files:
- `src/race/v2/counterfactual_benchmark.py`
- `scripts/run_race_v2_counterfactual_benchmark.py`
- `tests/v2/test_counterfactual_benchmark.py`

Default run: master seed 20261210 and 5,000 evaluator-model samples per selected
plan. The CLI accepts `--seed`, `--samples-per-plan`, and `--output-root`.
It writes five JSON artifacts to a timestamped directory under
`research/race/outputs`.

The integrity report treats the eight conceptual CF groups—not Monte Carlo
draws—as the independent grouping unit. It explicitly records the synthetic
nature of the model and the small-group limitation. No empirical superiority
or generalization claim is made by the runner itself.


### M6.1 — Initial-integrity correlation sensitivity
- [x] Parameterize a two-artifact joint belief from fixed marginals and a varied joint-validity probability.
- [x] Enforce Fréchet bounds and retain exact joint-state probabilities.
- [x] Compare joint-belief and product-of-marginals planners over a q × completeness-target grid.
- [x] Evaluate both selected plans against the same original joint belief.
- [x] Record decision disagreements, false-feasible baseline plans, and paired costs.
- [x] Add exact analytical decision-boundary documentation.
- [x] Add reproducible CLI output and focused tests.
- [x] Run focused correlation-sensitivity tests locally (6 passed).
- [x] Run the complete v2 test suite locally (75 passed; Python 3.12.16).
- [x] Execute the full 176-scenario grid locally (176 scenarios; 46 decision disagreements; 1 independent false-feasible; 0 false-infeasible).
- [ ] Inspect the generated JSON scenario rows and audit all analytical boundary cases.

Implementation:
- `src/race/v2/correlation_sensitivity.py`
- `scripts/run_race_v2_correlation_sensitivity.py`
- `tests/v2/test_correlation_sensitivity.py`
- `v2/correlation_sensitivity.md`

The experiment uses synthetic fixed marginals (0.90), q values from 0.80 to
0.90, completeness targets from 0.80 to 0.95, 0.99 recomputation reliability,
and direct recomputation cost 1. It uses exact enumeration and no Monte Carlo.


### M6.2 — Joint integrity with semantic dependencies and shared recovery context

- [x] Specify a three-artifact semantic chain A -> B -> C.
- [x] Construct a joint initial belief with fixed A/B/C marginals and varied P(A=1,B=1).
- [x] Retain the shared healthy/degraded recovery context for both joint and factorized planners.
- [x] Enforce post-action prerequisite validity for recomputation of B and C.
- [x] Compare selected plans under a common original joint reference belief.
- [x] Record planner-predicted versus reference reliability, feasibility, action cost, and decision disagreement.
- [x] Add exact analytical diagnostic tests for shared context, dependency blocking, false feasibility, and unnecessary recomputation.
- [x] Add a 231-scenario exact CLI runner and experiment design document.
- [x] Run focused M6.2 tests in the user's local environment (6 passed).
- [x] Run the complete v2 test suite in the user's local environment (81 passed; Python 3.12.16).
- [x] Execute the 231-scenario experiment locally (54 disagreements; 1 independent false-feasible; 53 RACE cost-saving cases).
- [ ] Inspect all 231 scenario rows and audit the generated JSON output.

Implementation files:
- `src/race/v2/dependency_context_sensitivity.py`
- `tests/v2/test_dependency_context_sensitivity.py`
- `scripts/run_race_v2_dependency_context_sensitivity.py`
- `v2/dependency_context_sensitivity.md`

The model combines initial A/B integrity dependence, the semantic chain
A -> B -> C, and one shared healthy/degraded context sampled once per recovery.
All parameters are synthetic. The independent baseline factorizes only the
initial integrity belief; it retains the same context and dependency model.
Both selected plans are evaluated under the original joint initial belief.
The optimizer remains an exact small-graph direct-cost optimizer; no stochastic
failure-cost, external side-effect, or sequential-policy objective is added.


### M6.3-A — Recompute reliability misspecification

- [x] Freeze the M6.2 initial integrity model, semantic dependency graph, shared context, costs, and target grid.
- [x] Keep the reference recomputation table fixed at healthy=0.99 and degraded=0.20.
- [x] Perturb only the planner's recomputation estimates using a common additive log-odds shift.
- [x] Compare nominal joint RACE with an oracle joint planner using the reference table.
- [x] Evaluate both selected plans under the fixed reference recomputation model.
- [x] Record predicted/reference reliability, decision disagreement, false-feasible/infeasible outcomes, and cost regret.
- [x] Add zero-shift, optimistic-error, pessimistic-error, and input-validation tests.
- [x] Add a 1,155-scenario exact runner and experiment design documentation.
- [ ] Run focused M6.3-A tests in the user's local environment.
- [ ] Run the complete v2 test suite in the user's local environment.
- [ ] Execute the 1,155-scenario experiment and audit scenario-level results.

Implementation files:
- `src/race/v2/recompute_reliability_misspecification.py`
- `tests/v2/test_recompute_reliability_misspecification.py`
- `scripts/run_race_v2_recompute_reliability_misspecification.py`
- `v2/recompute_reliability_misspecification.md`

The planner estimate uses
`logit(p_est) = logit(p_reference) + delta` with delta in
{-1.0, -0.5, 0.0, +0.5, +1.0}. The same shift is applied to all artifact
and context recomputation probabilities. The reference model remains fixed.
The oracle is a diagnostic comparator, not an implementable method when true
reliability is unknown. This increment isolates recomputation-model error;
initial-integrity, context-probability, and dependence misspecification are
reserved for later experiments.

M6.2 local verification recorded: 6 focused tests and 81 complete v2 tests
passed; the 231-scenario run completed with 54 decision disagreements, one
independent false-feasible decision, and 53 RACE cost-saving cases. The
scenario-level JSON audit remains open.
