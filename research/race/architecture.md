# RACE Initial Architecture

## Runtime view

```text
Task / Repository / Execution
          |
          v
  Artifact Registry <------ Provenance + Evidence
          |
          v
  Typed Dependency Graph
          |
          v
  Fault / Change Observation
          |
          v
  Validity Estimator
          |
          v
  Joint Recovery Planner
          |
          v
  Reliability-Constrained Optimizer
          |
          v
  Verification and Outcome Recorder
```

Only the Artifact Registry and the initial dependency-graph operations are in the current implementation milestone. The remaining modules are planned interfaces, not implemented capabilities.

## Artifact record

An artifact is a versioned, addressable output or state used or produced during an execution. Examples include requirements interpretations, plans, source files, patches, test reports, tool responses, retrieved evidence, configuration snapshots, and execution-state capsules.

The record contains:
- identity: artifact ID, task ID, execution ID, artifact type, version;
- content addressing: content locator and optional SHA-256 digest;
- provenance: producer, model/tool, prompt hash, repository revision, creation time;
- dependencies: upstream artifact IDs with typed relationships;
- evidence: verification records and their provenance;
- validity estimate: optional probability and assessment metadata;
- operational lifecycle: created, available, invalidated, or superseded;
- external effects: separately recorded effect and reversibility metadata.

The registry does not equate an operational lifecycle state with semantic truth. In particular, an artifact can be operationally available while its semantic validity is uncertain.

## Typed dependency relations

- DATA: output values are consumed by the dependent artifact.
- SEMANTIC: the dependent artifact relies on an interpretation, claim, or assumption.
- EXECUTION: the dependent artifact follows from a prior execution step or state.
- CONFIGURATION: the dependent artifact was produced under a configuration.
- EVIDENCE: the dependent artifact relies on evidence or a verification result.
- SIDE_EFFECT: an external effect is causally associated with an artifact.

An edge means "the child depends on the parent"; it is not itself a verdict that the child is invalid if the parent is invalid. Reachability defines a candidate impact set for subsequent analysis.

## Registry and graph invariants

1. Artifact IDs are unique within a registry.
2. Every dependency endpoint must exist.
3. Dependency edges are directed from dependent artifact to prerequisite artifact.
4. The dependency graph must be acyclic. Cycles are rejected at insertion.
5. Artifact identity/content metadata is distinct from validity assessments.
6. External effects are not represented as a mutually exclusive validity state.
7. Content payloads remain outside the metadata database unless a later storage policy explicitly requires otherwise.

## Planned recovery actions

- PRESERVE: retain an artifact without recomputation.
- VERIFY: obtain additional evidence before deciding whether to preserve or recompute.
- RECOMPUTE: regenerate an artifact from valid prerequisites.
- ROLLBACK: restore a recoverable execution/workspace state.
- COMPENSATE: perform a compensating action for an external effect that cannot be rolled back.

The planner must consider action prerequisites and interactions. It must not independently choose an action for each artifact if those decisions conflict.

## Planned optimization objective

```text
minimize    expected total execution + verification + recovery cost
subject to  P(final task success) >= target reliability
```

The probability estimate must be calibrated on held-out data and uncertainty must be accounted for. Until then, deterministic heuristics and exact small-instance solvers are baselines, not reliability guarantees.

## CIL integration boundary

RACE lives under `research/race/` and initially imports no CIL application internals. A later adapter may record observable outputs from the existing CIL runner. This keeps the research module testable without provider credentials and prevents accidental changes to other research tracks.


## Semantic validity baseline (Phase 3)

The current implementation adds EvidenceObservation and BayesianEvidenceEstimator.

An evidence observation includes a verifier identity/family, verification type, result, dependence group, and explicit sensitivity/specificity assumptions. The estimator updates prior validity odds using the corresponding likelihood ratio:

- PASS: sensitivity / (1 - specificity)
- FAIL: (1 - sensitivity) / specificity
- INCONCLUSIVE: 1

Observations in one dependence group are not multiplied. The baseline retains the strongest absolute log-likelihood contribution within each group, then combines group contributions under a conditional-independence assumption. This is deliberately transparent and conservative with respect to repeated same-group evidence, but it is not a general correlated-error model.

The assessment is stored as ValidityEstimate metadata with calibrated=False. Sensitivity/specificity assumptions must be estimated on a separate calibration split and evaluated on held-out tasks before any probability is described as calibrated. Dependency-conditioned propagation and latent common-cause modeling remain future work.


## Dependency-aware probabilistic validity (Phase 4)

`DependencyAwareValidityEstimator` models three separate mechanisms:

1. Residual exogenous failure probability per artifact.
2. Shared latent `CommonCauseEvent` objects, sampled once per simulation and
   capable of affecting multiple artifacts.
3. Conditional invalidity transmission over prerequisite -> dependent edges,
   each with an explicit propagation probability.

The estimator runs seeded Monte Carlo simulations over a validated DAG and
returns per-artifact marginal invalidity, pairwise joint invalidity, pairwise
failure correlation, and Monte Carlo standard errors/intervals. This explicitly
represents dependence induced by common causes and shared upstream paths.

The model assumptions are explicit: residual direct risks are independent;
common-cause events are independent of one another; artifact effects are
conditionally independent given a cause; and edge transmission trials are
conditionally independent given upstream failures and causes. These are
baseline assumptions to test, not claims about all software workflows.

Monte Carlo intervals quantify simulation error only. They do not establish
calibration or cover uncertainty in the supplied probabilities. Direct-risk
inputs must represent local/exogenous risks, not already-propagated marginal
risk, to avoid double counting. Joint calibration with evidence-derived
posteriors remains future work.


## Phase 6 — Reliability-constrained recovery optimizer

The Phase 6 optimizer consumes a Phase 5 `RecoveryProblem` and an explicit
`JointReliabilityModel`. The reliability model is a finite distribution over
mutually exclusive joint action-outcome scenarios. Each scenario specifies
which action options succeed in that state. The probability of a plan's
success is the total probability mass of scenarios in which every selected
option succeeds.

The optimizer enumerates the Phase 5 feasible action assignments, calculates
the Phase 5 additive expected-cost proxy including pairwise interaction
costs, filters assignments below the target reliability, and selects the
lowest-cost remaining plan. Ties are resolved deterministically by option IDs.

This construction represents correlated option outcomes through joint
scenarios rather than multiplying marginal success probabilities. It is still
an assumption-driven finite-scenario baseline: scenario probabilities must
be supplied, the model is not calibrated, and every selected artifact action
is currently required to succeed for the plan to count as successful.
Calibration, parameter uncertainty, partial task-success semantics, and
measured end-to-end cost remain future work.


## Phase 7 — Evaluation and calibration support

The evaluation package provides metrics for externally supplied artifact
validity predictions and deterministic group-level split assignment. The
metric implementation reports proper probability scores (Brier and log loss),
calibration errors (ECE/MCE), ranking metrics (AUROC and average precision),
and threshold-based confusion metrics. Ranking metrics are undefined where
the relevant class prevalence makes them undefined.

The split utility hashes a task/repository group identifier into train,
calibration, or test. All artifacts belonging to a group must use the same
group identifier. The utility does not guarantee exact partition sizes or
class balance; realized counts and prevalence must be audited before training.

The detailed protocol is in `evaluation_protocol.md`. No model calibration,
benchmark execution, bootstrap inference, or real-agent evaluation is claimed
by the metric/split utilities.


### Phase 7B — Probability calibration

The evaluation package now provides two fitted mappings:

- **Platt scaling:** logistic regression on the logit-transformed raw validity
  probability, with boundary clipping before the transform.
- **Isotonic regression:** a non-decreasing, piecewise-constant mapping with
  predictions clipped to the fitted input domain.

Both are fitted only from the explicitly supplied calibration predictions.
The returned calibrator accepts probability values only at inference time and
does not accept labels. The caller remains responsible for group-disjoint
calibration and test partitions. Minimum sample and class-count checks reduce
obvious degenerate fits but do not guarantee adequate sample size or improved
held-out calibration.

Compare raw and calibrated scores on untouched test groups using Brier score,
log loss, ECE, and ranking metrics. Calibration fitting itself is not evidence
of calibration quality or benchmark improvement.


### Phase 7C — Benchmark dataset generation

The benchmark generator enumerates clean controls, single faults, and
compound-fault combinations over reproducible workflow seeds. The workflow
seed is the grouping unit: every scenario variant from one seed is assigned
to the same deterministic train/calibration/test partition. This is stricter
than assigning each scenario independently and reduces leakage between
closely related fault variants.

The dataset writer creates an evaluator-side root manifest and three files per
scenario. Agent observations, scenario metadata, and oracle labels remain
separate. Only `agent_view.json` is an admissible agent input.

The generator currently reuses the fixed ten-artifact synthetic DAG and
explicit semantic-propagation rules. It does not generate diverse task
topologies, execute agents, model fault timing/severity, or measure recovery
outcomes. Split sizes are hash-based and may be uneven; the realized split
summary must be inspected before experiments.


### Phase 7D — Benchmark integrity and statistical evaluation

The evaluation package now includes an integrity auditor and a paired
group-bootstrap utility. The auditor checks split isolation, dependency
references, oracle-label consistency, serialized dataset completeness, and
the separation of evaluator-only metadata from agent-visible observations.
It also summarizes artifact class prevalence and fault-scenario counts by
split. Warnings for empty or class-degenerate splits do not trigger automatic
reassignment.

The paired bootstrap computes candidate-minus-baseline differences after
averaging repeated observations within each independent task/repository group,
then resamples those groups. Its percentile interval quantifies sampling
uncertainty under the supplied grouping assumptions. The bootstrap fraction
where the candidate is better is descriptive, not a p-value. The utility does
not establish causality, correct multiple comparisons, or evaluate live agent
outcomes.


## Phase 7G-A — Shared observation boundary

`ArtifactObservationBatch` is the common task-scoped input passed between
observation, validity estimation, and recovery components. Each
`ArtifactValidityInput` contains an artifact ID, observed dependency IDs, an
explicit prior validity probability, and zero or more typed evidence records.
The builder adapts only the agent-visible artifact view; evidence quality and
prior probabilities must be supplied explicitly.

The batch validates artifact/dependency/evidence references and globally
unique evidence IDs. It does not contain fault manifests, directly corrupted
IDs, or oracle validity labels. Empty evidence and a 0.5 prior are neutral
initialization defaults, not learned estimates or calibrated beliefs.

Phase 7G-A establishes data contracts only. Bayesian inference and
dependency-risk integration into recovery selection are subsequent steps.


## Phase 7G-B — Task-level Bayesian assessment adapter

`assess_observation_batch()` applies the Phase 3
`BayesianEvidenceEstimator` to each artifact's explicit prior and typed
evidence observations. It returns an immutable task-scoped collection of
`ValidityAssessment` records and can convert them to registry
`ValidityEstimate` metadata. Correlated evidence within a dependence group
continues to use the strongest absolute log-likelihood contribution.

This is a local evidence update, not dependency propagation. Dependency
relationships are retained but not yet used in the posterior. Assessments
remain `calibrated=False`; supplied verifier sensitivity/specificity and
priors remain assumptions. No evaluator-side labels or manifests enter the
adapter.


## Phase 7G-C — Explicit local-risk and dependency composition

The integration layer keeps two meanings separate:

- **Local evidence posterior:** Phase 3 estimates artifact validity from that
  artifact's prior and typed evidence.
- **Dependency-aware marginal:** Phase 4 simulates local residual failures,
  shared common causes, and conditional propagation along explicitly supplied
  edges.

A caller may convert a local Bayesian posterior into a local failure input
only through an explicit `local_residual_evidence_only` interpretation. This asserts
that the posterior excludes upstream dependency effects and common-cause mechanisms modeled separately. Treating an already
propagated marginal as local input would double-count dependency risk and is
outside the contract.

The dependency graph is supplied independently from the observation batch.
An observed dependency is not presumed to be a semantic invalidity
transmission relation; the caller must specify the edge and its conditional
propagation probability. The composite result retains both local assessments
and dependency-aware marginals/pairwise statistics. This remains an
assumption-driven composition, not a jointly learned probabilistic model.


## Phase 7G-D — Dependency-conditioned evidence reasoning

\`DependencyConditionedEvidenceEstimator\` adds an exact binary Bayesian-network baseline that jointly reasons about artifact invalidity and local verification evidence.

For each root artifact \(v\), the root prior is:

\[
P(Z_v=0)=1-p_v^{valid}, \qquad P(Z_v=1)=p_v^{valid}
\]

where \(Z_v=0\) denotes invalidity and \(Z_v=1\) denotes validity. For each non-root artifact, a complete conditional failure table supplies:

\[
P(Z_v=0\mid \mathbf Z_{Pa(v)})
\]

for every joint invalid/valid state of its declared parents. The joint prior factorizes over the declared DAG. Local evidence contributes likelihood factors \(P(E_v\mid Z_v)\) using the observation's explicit sensitivity and specificity. The posterior is computed by enumerating all binary assignments and normalizing their joint weights.

The implementation returns artifact invalidity/validity marginals and optional pairwise joint invalidity/correlation. Within each artifact, evidence sharing a dependence group is reduced to the strongest absolute log-likelihood contribution, matching the Phase 3 baseline. A shared latent cause can be represented as an explicit parent artifact/node whose state conditions multiple children.

This module is deliberately distinct from Phase 7G-C. It does not multiply a Phase 7G-C propagated marginal by evidence likelihoods, nor does it automatically convert Monte Carlo edge probabilities or \`CommonCauseEvent\` objects into CPTs. A model author must provide a coherent complete CPT for each non-root artifact. Evidence-source artifact IDs remain provenance only; cross-artifact evidence likelihood factors are not implemented.

Exact inference is exponential in the number of artifacts, bounded by a configurable maximum (18 by default), and is intended as a transparent small-graph baseline. CPTs, priors, sensitivity, and specificity remain supplied assumptions. Results are not calibrated and no parameter-learning or empirical generalization claim is made.


## Phase 7G-E — Posterior-conditioned recovery selection

The exact Bayesian-network estimator now retains the normalized posterior
mass for each complete artifact-invalidity assignment. Marginal probabilities
alone are insufficient for recovery optimization when failures share latent
causes or dependency paths.

`ConditionedRecoveryReliabilityAdapter` converts the joint posterior into
the finite joint scenario format consumed by the Phase 6 optimizer. The caller
must supply exactly one `ConditionedOptionSuccessRule` for each candidate
action option. Each rule enumerates the complete posterior invalid-artifact
states in which that action is assumed to succeed. This keeps action semantics
explicit and prevents the adapter from inventing recomputation or rollback
success rates.

The optimizer then evaluates a selected plan by summing posterior probability
mass for states in which every selected option succeeds. Correlated artifact
states are preserved; marginal probabilities are not multiplied.

This is a deterministic conditional action-outcome bridge. It does not yet
represent stochastic action execution failures, learn action rules, estimate
costs, or calibrate the resulting task-success probability. Those assumptions
must be validated on held-out task groups before a reliability claim. The
existing synthetic strategy adapter and runner remain unchanged; this is an
explicit integration API, not an automatic benchmark result.

## Phase 7G-F — Posterior-conditioned controlled recovery

A separate conditioned_race method connects the dependency-conditioned
Bayesian network and Phase 7G-E reliability adapter to the controlled runner.
The original Phase 7F race method remains a baseline. The new policy receives
only StrategyContext, constructs synthetic marker evidence and explicit
CPTs, estimates the joint posterior, and optimizes preserve/recompute choices.

The action-success model is intentionally conservative: preserve succeeds
only when the artifact is valid in the posterior state; recompute succeeds
under all initial states but requires recomputation of every semantic
prerequisite. This is aligned with the deterministic topological executor but
can over-recompute. Its reliability target concerns all selected artifact
actions, not only the final_result task-success metric.

The marker detector, priors, CPT values, recomputation residual risk, and costs
are illustrative synthetic assumptions. They are not learned, calibrated, or
evidence of superiority. The original six methods remain available for paired
comparison, and oracle labels remain evaluator-only.

## Phase 7G-G — Reliability validation and sensitivity architecture

The conditioned recovery validation path is split into three layers:
1. the policy emits a predicted probability for joint success of all selected
   artifact actions and the requested reliability target;
2. the synthetic executor applies the deterministic action semantics;
3. the evaluator compares the prediction with the realized all-artifact
   outcome, while separately retaining required-artifact task success.

The evaluator reports Brier/log loss, fixed-bin ECE/MCE, aggregate calibration
gap, target-eligible observed failure rate and a descriptive Wilson interval,
fault-type slices, cost, false preservation, unnecessary recomputation, and
false invalidation. It does not feed realized labels back to the strategy.

The sensitivity runner repeats identical scenario IDs across explicitly
named parameter sets and reliability targets. Parameters include root prior,
base and propagated conditional failure, verifier sensitivity/specificity,
recomputation residual-risk cost input, and failure impact cost. These grid
cells are sensitivity conditions, not stochastic replicates. The deterministic
executor means empirical outcomes may remain unchanged while posterior
predictions, chosen actions, and costs vary.

The Wilson interval assumes independent Bernoulli observations and is not
cluster-adjusted. Because multiple scenarios share a workflow seed/group,
formal uncertainty must use independent groups, not scenario count. ECE/MCE
with ten fixed bins are descriptive and can be unstable in small samples.

No model is considered calibrated merely because predicted and realized
averages are close on one synthetic test set. Calibration claims require
adequate held-out independent groups, uncertainty intervals, preregistered
thresholds, and tests on varied/stealthy fault mechanisms. The current model
remains explicitly uncalibrated.
