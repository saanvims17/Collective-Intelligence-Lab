# RACE — Recoverability-Aware Computation and Execution

**Status:** Research implementation and synthetic evaluation scaffold. Phase 7G-G is implemented but awaits a fresh local test run and held-out experiment. No empirical superiority, real-world reliability, or validated novelty claims are asserted.

RACE is a separate research track within CIL. It studies how an autonomous software-engineering system can preserve trustworthy intermediate work, selectively verify or recompute affected artifacts, and allocate execution/recovery resources subject to a target probability of task success.

## Research question

Can an autonomous system reduce the expected cost of execution and recovery by estimating artifact validity, reasoning over typed dependencies and provenance, and jointly selecting preserve, verify, recompute, rollback, or compensate actions while maintaining a specified final-success reliability target?

## Scope boundary

RACE is separate from `research/runtime_architecture_switching/`. That track's files, benchmark design, checkpoint implementation, and claims must remain unchanged. RACE may later compare or interoperate with its checkpoint mechanisms, but must not silently merge the two research questions.

## Initial implementation milestone

The first milestone provides:
- A typed artifact model with provenance, dependency references, verification evidence, and separate validity estimates.
- A persistent SQLite artifact registry.
- Typed dependency edges and cycle-safe graph operations.
- Unit tests for persistence, dependency integrity, graph traversal, and cycle rejection.

The registry stores artifact metadata and a content locator/digest. It does not store arbitrary large artifact payloads by default.

## Repository layout

```text
research/race/
├── README.md
├── research_problem.md
├── architecture.md
├── src/race/
│   ├── __init__.py
│   ├── artifacts/
│   │   ├── __init__.py
│   │   ├── models.py
│   │   └── registry.py
│   ├── graph/
│   │   └── __init__.py
│   ├── experiments/
│   │   ├── workflow.py
│   │   ├── runner.py
│   │   └── recovery_runner.py
│   ├── faults/
│   │   ├── models.py
│   │   └── injector.py
│   ├── validity/
│   │   ├── evidence.py
│   │   ├── estimator.py
│   │   └── dependency.py
│   ├── recovery/
│   │   ├── __init__.py
│   │   ├── methods.py
│   │   ├── planner.py
│   │   ├── optimizer.py
│   │   └── strategies.py
│   └── evaluation/
│       ├── __init__.py
│       ├── metrics.py
│       ├── calibration.py
│       ├── splits.py
│       └── recovery.py
└── tests/
    ├── test_artifact_registry.py
    ├── test_synthetic_workflow.py
    ├── test_fault_injection.py
    ├── test_validity_observations.py\n    ├── test_validity_estimator.py
    ├── test_dependency_validity.py
    ├── test_recovery_planner.py
    ├── test_recovery_optimizer.py
    ├── test_evaluation_metrics.py
    ├── test_evaluation_calibration.py
    ├── test_benchmark_dataset.py
    └── test_recovery_runner.py
```

## Local setup

Use the existing Python 3.12 environment with Pydantic v2 from the repository root:

```bash
python -m pytest research/race/tests -v
```

The tests import the RACE source tree directly; no dependency on the CIL API server or an LLM provider is required.

## Implementation sequence

1. Artifact registry foundation — locally verified.
2. Synthetic fault-injection scaffold — locally verified.
3. Bayesian semantic-validity baseline — locally verified.
4. Common-cause-aware dependency validity — locally verified.
5. Selective recovery planner — locally verified.
6. Reliability-constrained recovery optimizer — locally verified.
7A–7B. Evaluation metrics, group splits, Platt scaling, and isotonic calibration — locally verified.
7C. Reproducible clean/single/compound-fault dataset generator — locally verified.
7D. Benchmark integrity audits and paired group-bootstrap statistics — locally verified.
7E. Task-level recovery outcome and cost evaluator — locally verified.
7F. Baseline strategy adapters and controlled synthetic recovery runner — locally verified.
7G-A. Shared artifact observation/evidence interface — locally verified.
7G-B. Bayesian semantic-validity integration — locally verified.
7G-C. Bayesian and dependency-aware validity composition — 187 cumulative tests passed locally on 2026-12-09.
7G-A–7G-F. Artifact observation, Bayesian/dependency-conditioned validity, recovery integration, and controlled conditioned RACE — locally verified (219 cumulative tests passed before Phase 7G-G).
7G-G. Predicted-versus-realized reliability diagnostics and sensitivity grid — implemented; local verification pending.

## Research integrity

- Distinguish proposed mechanisms from implemented mechanisms and empirical findings.
- Do not claim novelty until the adjacent-literature audit is complete.
- Do not treat graph reachability as proof of semantic invalidity.
- Do not treat a verifier's confidence as a calibrated probability without calibration evidence.
- Keep gold labels and evaluator-only annotations out of agent-visible artifacts.
- Store observable execution state; do not require hidden chain-of-thought.
- Preserve raw experimental records and record configuration/version information.


## Phase 2 — Synthetic fault injection (implemented scaffold)

The current synthetic workflow contains ten artifact stages: requirements,
retrieval evidence, planning, schema, backend code, tool output, test suite,
verification report, execution state, and final result.

Supported single-fault types:
- Requirements corruption
- Retrieval contamination
- Planning error
- Schema error
- Code-generation defect
- Tool-output corruption
- Test-oracle defect
- Execution-state drift

Faults are selected and applied with a deterministic seed. Multiple distinct
fault types can be combined in one run. The generated payloads, selected fault
targets, and labels are reproducible for a fixed seed and fault list.

### Three separate impact sets

1. **Directly corrupted:** artifact(s) directly modified by the injector.
2. **Potentially affected:** all graph descendants, irrespective of semantic
   propagation.
3. **Actually invalid:** directly corrupted artifacts plus descendants reached
   through edges whose benchmark semantics declare invalidity propagation.

The propagation flags are explicit synthetic-oracle assumptions, not learned
probabilities or claims about all real software workflows. They must be
validated and varied in later benchmark design. A dependency edge alone does
not imply semantic invalidity.

### Ground-truth isolation and output

The experiment record keeps three distinct views:
- agent_view: artifact IDs, stage, observed payload, and dependencies only.
- manifest: seed, fault types/targets, and potentially affected artifacts.
- oracle: evaluator-only direct-corruption and actual-invalidity labels.

Persist them separately with write_experiment_record(record, output_dir).
Only provide the generated agent_view.json to an agent; do not place
manifest.json or oracle_labels.json in the agent's context.

Example from the repository root (with the backend virtual environment active):

~~~bash
cd backend
python - <<'PY'
from race.experiments.runner import run_synthetic_experiment, write_experiment_record
from race.faults.models import FaultType

record = run_synthetic_experiment(
    seed=42,
    fault_types=[
        FaultType.RETRIEVAL_CONTAMINATION,
        FaultType.TOOL_OUTPUT_CORRUPTION,
    ],
)
paths = write_experiment_record(record, "../research/race/outputs")
print(paths)
PY
~~~

Run all RACE tests:

~~~bash
cd backend
python -m pytest ../research/race/tests -v
~~~

The scaffold is not yet a benchmark result. It does not contain a learned
validity estimator, agent-facing recovery policy, empirical fault rates,
calibrated probabilities, or measured recovery-cost improvements.


## Phase 3 — Semantic validity baseline (implemented and locally verified: 38 tests passed)

The first estimator is an explicit Bayesian evidence-updating baseline. It is not a trained model and its output is not claimed to be calibrated.

### Evidence record

Each EvidenceObservation records:
- evidence and verifier identifiers;
- verifier family and verification type;
- pass, fail, or inconclusive result;
- dependence group for likely shared error sources;
- assumed sensitivity and specificity;
- source artifact identifiers.

Sensitivity and specificity are explicit inputs. They must eventually be estimated on a separate labeled calibration split; they are not inferred from a verifier's natural-language confidence.

### Bayesian update

For a valid artifact state Z and observed evidence e:

~~~text
Posterior odds(valid | e) = Prior odds(valid) × LR(e)
LR(e) = P(e | valid) / P(e | invalid)
~~~

For a PASS observation, LR = sensitivity / (1 - specificity).
For a FAIL observation, LR = (1 - sensitivity) / specificity.
An INCONCLUSIVE observation has LR = 1 and does not change the prior.

### Correlated evidence handling

Evidence in the same dependence_group is not multiplied as if independent. The current conservative baseline retains only the observation with the largest absolute log-likelihood contribution in each group. Different groups are treated as conditionally independent. This is a transparent simplifying assumption, not a general solution to correlated evidence; it must be compared with alternative dependence models in later experiments.

The resulting ValidityAssessment can be converted into the artifact model's ValidityEstimate using to_artifact_estimate(). The stored assessment keeps calibrated=False.

### Current limitations

- No learned sensitivity/specificity profiles.
- No calibration or held-out predictive evaluation yet.
- No dependency-conditioned posterior propagation yet.
- No latent common-cause model yet.
- No recovery policy or optimizer yet.

Do not interpret the posterior as a task-success guarantee. The baseline is useful for testing evidence bookkeeping and transparent probability updates before introducing learned validity models.


## Phase 4 — Common-cause-aware dependency validity

Implemented in `src/race/validity/dependency.py`. The estimator separates
residual direct artifact risks, shared latent common-cause events, and
conditional failure transmission along prerequisite-to-dependent edges.
Seeded Monte Carlo simulation returns marginal invalidity, optional pairwise
joint invalidity/correlation, and simulation-error intervals.

The Phase 4 local test run collected 49 tests and passed all 49. The model is
still an assumption-driven simulator: it is not trained or calibrated from
the fault-injection corpus. Its Monte Carlo intervals quantify simulation
error only, not model or parameter uncertainty.

## Phase 5 — Selective recovery decision engine (implemented and locally verified; 60 cumulative tests passed)

Implemented in `src/race/recovery/planner.py`.

The planner chooses exactly one candidate action for each artifact from:
PRESERVE, VERIFY, RECOMPUTE, ROLLBACK, or COMPENSATE. Each candidate includes
an explicit direct action cost, residual failure probability, and failure
impact cost. Its per-option expected-loss term is:

```text
expected_loss(option) =
    direct_cost + residual_failure_probability * failure_impact_cost
```

The planner jointly enumerates action combinations and supports:
- required option dependencies;
- explicit conflicts/incompatible option pairs;
- pairwise interaction costs;
- deterministic tie-breaking;
- a configurable candidate-space limit to bound exact enumeration.

It returns the minimum-cost feasible assignment within the supplied finite
candidate set. This is an exact small-instance baseline, not a learned policy,
a calibrated end-to-end success probability, or a reliability guarantee.
Candidate generation must enforce domain-specific preconditions (for example,
whether a rollback is actually possible or an external effect requires
compensation). Residual risk and cost inputs must be measured or justified;
they are not inferred automatically by this phase.

The complete RACE suite was run locally after Phase 5: 60 tests passed. The
pytest-asyncio fixture-loop-scope warning was non-blocking.


## Phase 6 — Reliability-constrained recovery optimization (implemented and locally verified; 74 cumulative tests passed)

Implemented in `src/race/recovery/optimizer.py`.

The Phase 6 optimizer selects the minimum-cost feasible recovery assignment
subject to an explicit lower bound on task-success probability:

```text
minimize expected recovery cost
subject to estimated P(task success | selected plan) >= target reliability
```

### Joint scenario reliability model

`JointReliabilityModel` contains mutually exclusive outcome scenarios whose
probabilities must sum to one. Each scenario lists the recovery option IDs
that succeed in that joint state. A selected plan succeeds in a scenario only
when every selected option is listed as successful. The plan's reliability is
the sum of the probabilities of scenarios in which that condition holds.

This represents correlated action outcomes directly through joint scenarios;
it does not multiply marginal success probabilities under an independence
assumption. Scenario probabilities and outcomes are supplied by the caller.
They are not learned, calibrated, or inferred by this optimizer.

### Optimization behavior

The optimizer:
- enumerates one action option per artifact;
- enforces Phase 5 option prerequisites, conflicts, and pairwise compatibility;
- reuses Phase 5 direct expected-loss and interaction-cost terms;
- rejects plans below the requested reliability threshold;
- returns the least-cost reliability-feasible plan, with deterministic
  option-ID tie-breaking;
- enforces a maximum candidate-combination count.

### Interpretation and limitations

The returned task-success probability is conditional on the supplied finite
joint scenario model. The model must be estimated from held-out execution and
fault-injection outcomes before it can support calibrated reliability claims.
The scenario representation is an explicit finite joint-outcome baseline,
not a learned causal model. It currently assumes every selected artifact
action must succeed for the plan to count as successful. It does not model
partial task success, continuous uncertainty over scenario probabilities, or
robust worst-case reliability bounds.

Expected cost remains the Phase 5 additive proxy; it is not yet a complete
measurement of tokens, tool calls, latency, compute, or human intervention.
The optimizer is exact only over the supplied finite candidate set.

The complete RACE suite was run locally after Phase 6: 74 tests passed. The
pytest-asyncio fixture-loop-scope warning was non-blocking.


## Phase 7 — Calibration metrics and benchmark protocol (implemented; Phases 7A–7B locally verified)

See [evaluation_protocol.md](evaluation_protocol.md) for the predeclared
evaluation design, data isolation requirements, baselines, metrics, statistical
analysis, ablations, and claim policy.

Implemented:
- `src/race/evaluation/metrics.py`: Brier score, log loss, ECE/MCE,
  AUROC, average precision, and threshold classification metrics.
- `src/race/evaluation/splits.py`: deterministic group-level train,
  calibration, and test partition assignment.
- `tests/test_evaluation_metrics.py`: metric edge cases and split integrity.

These utilities evaluate supplied predictions and create leakage-resistant
group partitions. They do not train a validity model, fit a calibration map,
run a benchmark, calculate paired confidence intervals, or establish
performance improvement. The current synthetic workflow remains a limited
scaffold. Run the full test suite locally before treating Phase 7's code as
verified.


### Phase 7B — Probability calibration (implemented and locally verified; 105 cumulative tests passed)

Added:
- `src/race/evaluation/calibration.py`: Platt logistic scaling and isotonic
  regression fitted from explicitly supplied calibration-set predictions.
- `tests/test_evaluation_calibration.py`: fit, monotonicity, held-out scoring,
  boundary handling, insufficient-data and class-degeneracy checks.

The inference API accepts probabilities only, not labels. Keep calibration
groups separate from test groups and compare raw versus calibrated predictions
on untouched test labels. Fitting a calibrator does not itself demonstrate
improved calibration. Run the complete RACE test suite locally before treating
this phase as verified.


### Phase 7C — Reproducible benchmark dataset generation

Implemented in `src/race/experiments/benchmark.py`.

The generator creates:
- clean control scenarios (optional);
- all single-fault combinations from the selected fault types;
- compound-fault combinations up to a configurable maximum;
- deterministic scenario IDs and dataset IDs;
- group-level train/calibration/test assignments;
- per-split scenario, group, and artifact-label counts.

All variants derived from the same workflow seed share one `group_id` and
therefore remain in the same split. This prevents clean/single/compound
variants of the same base synthetic workflow from crossing data partitions.
Split fractions are hash-space targets, not exact quotas; inspect the generated
split summary and class balance. A small number of workflow seeds may leave a
partition empty.

Each scenario is serialized into three separate files:
- `agent_view.json`: only artifact IDs, stages, observed payloads, and dependencies;
- `manifest.json`: scenario, group, split, seed, and injected fault metadata;
- `oracle_labels.json`: evaluator-only direct corruption and actual invalidity.

The root `dataset_manifest.json` is also evaluator-side metadata. Give an
agent only the scenario's `agent_view.json`, never the dataset manifest,
scenario manifest, or oracle labels. The writer refuses to overwrite an
existing dataset directory.

Example:

~~~bash
cd backend
python - <<'PY'
from race.experiments import generate_benchmark_dataset, write_benchmark_dataset

dataset = generate_benchmark_dataset(
    seeds=range(1000, 1020),
    max_faults_per_scenario=2,
    include_clean_control=True,
    split_seed=2026,
)
print(dataset.dataset_id)
print(dataset.split_summary)
path = write_benchmark_dataset(dataset, "../research/race/outputs")
print(path)
PY
~~~

This is a controlled synthetic dataset generator, not a representative
software-engineering benchmark. It reuses the fixed ten-artifact workflow and
the current explicit semantic-propagation oracle. It does not yet vary workflow
topologies, artifact counts, fault severity, fault timing, recovery outcomes,
or real repository tasks. No benchmark performance claim follows from dataset
generation or passing its unit tests.


### Phase 7D — Benchmark integrity and statistical evaluation

Implemented:
- `evaluation/integrity.py`: checks in-memory dependency and oracle-label
  consistency, group-to-split isolation, serialized file completeness, and
  evaluator-only key leakage into agent views. It reports per-split artifact
  class prevalence and fault-scenario counts; small or class-degenerate splits
  are warnings, not silently repaired.
- `evaluation/statistics.py`: paired percentile bootstrap confidence
  intervals for candidate-minus-baseline metric differences. Multiple
  observations within a task/repository group are averaged before resampling,
  so artifacts and repeated runs are not treated as independent groups.

The bootstrap's probability-candidate-better field is a descriptive bootstrap
fraction, not a p-value. The interval is a percentile interval and does not
correct for multiple comparisons. These utilities do not yet run recovery
agents, calculate task success/cost outcomes, or establish RACE superiority.


## Phase 7E — Task-level recovery outcome evaluation

Implemented in `src/race/evaluation/recovery.py`.

The evaluator accepts method execution records containing evaluator-side
initial/final artifact validity, selected recovery actions, required artifact
IDs, and a measured cost ledger. It reports task success, false preservation,
false invalidation, preservation ratio, cost components, token/call counts,
latency, and human intervention. It also provides paired baseline/candidate
comparisons using the Phase 7D group bootstrap.

The six standardized reporting labels are preserve-all, regenerate-all,
reachability rollback, independent-validity heuristic, expected-loss planner,
and RACE constrained. These labels do not mean the six strategy adapters or a
benchmark runner have been implemented.

**Boundary:** the evaluator does not execute agents, infer oracle truth, or
measure costs automatically. A controlled runner must produce the records
and keep oracle labels outside the agent's view. No empirical recovery
improvement or reliability claim follows from this evaluator or its tests.


## Phase 7F — Baseline strategy adapters and controlled recovery runner

Implemented:
- `src/race/recovery/strategies.py`: deterministic adapters for preserve-all,
  regenerate-all, reachability rollback, independent-validity heuristic,
  expected-loss planning, and the provisional RACE constrained policy.
- `src/race/experiments/recovery_runner.py`: runs selected strategies on the
  same benchmark scenarios and replicates, simulates action outcomes in
  dependency order, and emits `RecoveryRun` records compatible with Phase 7E.
- `tests/test_recovery_runner.py`: adapter, outcome, paired-comparison, and
  serialization tests.

The strategy API receives the scenario's agent-visible artifact mapping and
predeclared synthetic task-semantic dependency pairs. It does not receive the
scenario manifest, fault type, directly corrupted IDs, or oracle validity
labels. The runner reads oracle labels only after a strategy has returned its
complete action set, to simulate evaluator-side initial and final validity.

### Explicit synthetic assumptions and limits

- The current injector's fault signature is directly detectable in observed
  payload text (`-observed-result-`). This makes direct fault identification
  intentionally easy and is not representative of stealthy or ambiguous
  failures.
- The RACE adapter uses a predeclared task-semantic dependency map that mirrors
  the fixed synthetic workflow's declared propagation semantics. It is task
  metadata supplied before fault injection, not a per-scenario oracle label;
  nevertheless, it is an optimistic known-schema assumption and is not a
  learned semantic dependency estimator.
- The RACE adapter currently uses a fixed two-state joint reliability model
  (0.95 nominal / 0.05 degraded) and a default 0.90 target. These probabilities
  are illustrative inputs, not empirically estimated or calibrated.
- The expected-loss baseline uses independent local fault-marker evidence and
  an additive cost proxy.
- The reachability rollback action is simulated as rebuilding the affected
  artifact from its semantic prerequisites because this synthetic workflow
  has no versioned checkpoints. It is not a real checkpoint rollback.
- VERIFY leaves artifact content unchanged; COMPENSATE has no modeled external
  side effect in this workflow. Neither action is selected by the current six
  policies.
- Costs and latency are deterministic synthetic units. No LLM, tool, external
  service, repository, billing, or human intervention is executed or measured.
- The runner is not yet a real autonomous agent benchmark. It does not yet
  connect the Bayesian validity estimator or dependency Monte Carlo estimator
  to RACE action selection.

Example:

~~~python
from race.evaluation.recovery import RecoveryMethod, evaluate_recovery_runs
from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.recovery_runner import run_controlled_recovery

dataset = generate_benchmark_dataset(seeds=range(100, 120))
executions = run_controlled_recovery(dataset.scenarios)
report = evaluate_recovery_runs(item.run for item in executions)
print(report.to_dict())
~~~

Only treat the resulting records as a controlled synthetic pilot. Passing tests
does not establish strategy superiority, calibration, or real-world
recoverability.


## Phase 7G-A — Shared artifact observation contract

Implemented in `src/race/validity/observations.py`.

The new `ArtifactValidityInput` and `ArtifactObservationBatch` types provide
a common task-scoped contract for artifact identity, observed dependency IDs,
explicit prior validity probabilities, and typed `EvidenceObservation`
records. `build_observation_batch()` adapts the agent-visible artifact view
into this contract while accepting evidence and priors only as explicit inputs.

Validation rejects duplicate artifact/evidence IDs, unknown dependency or
evidence-source references, self-dependencies, and evidence/priors supplied
for unknown artifacts. Missing evidence defaults to no observations and a
missing prior defaults to 0.5. The builder does not inspect payload text to
infer faults and does not accept manifest or oracle-label objects.

This phase creates the shared input boundary only. It does not yet invoke the
Bayesian estimator, construct dependency-risk probabilities, calibrate
evidence quality, or alter recovery decisions. The defaults are neutral
software defaults, not empirical priors.


## Phase 7G-B — Bayesian validity integration

Implemented in `src/race/validity/batch_estimator.py`.

`assess_observation_batch()` runs the existing Bayesian evidence estimator
once per artifact in an `ArtifactObservationBatch`. The returned immutable
`ArtifactValidityAssessmentBatch` is task-scoped and provides artifact-ID
lookup plus conversion to registry `ValidityEstimate` metadata.

The adapter preserves each artifact's explicit prior, evidence dependence
groups, selected evidence IDs, estimator version, and uncalibrated status.
Artifacts with no evidence retain their supplied prior. Results are emitted
in the deterministic order of the observation batch.

**Boundary:** this phase performs local evidence updates only. Dependency IDs
remain available in the observation contract but are not used to propagate
invalidity or condition the posterior. It does not learn verifier
sensitivity/specificity, calibrate probabilities, or consume evaluator
manifests/oracle labels. The Phase 3 assumption of conditional independence
between distinct evidence groups remains in force.


## Phase 7G-C — Bayesian and dependency-aware validity integration

Implemented in `src/race/validity/integration.py`.

The integration preserves the Phase 7G-B local Bayesian assessments and
combines them with the Phase 4 common-cause/dependency Monte Carlo model.
`LocalFailureRisk` carries an explicit `local_residual_evidence_only` scope and the
source estimator version. Conversion from a `ValidityAssessment` requires
the caller to explicitly declare that its prior and evidence describe local
artifact validity and exclude upstream dependency effects and common-cause mechanisms modeled separately.

The caller supplies a separate `DependencyRiskGraph`. Observed dependency
IDs are not automatically converted into propagation edges: each edge must
be explicitly assigned a conditional propagation probability. Shared
`CommonCauseEvent` inputs remain shared latent events sampled once by the
dependency estimator.

The integration rejects graph/assessment identity mismatches, incomplete or
duplicate local-risk coverage, and out-of-range risk probabilities. It returns
both the original local assessments and dependency-aware marginal/pairwise
estimates. All results remain uncalibrated.

**Model boundary:** this is an explicit composition of local evidence-derived
risk with an assumption-driven dependency model, not a jointly learned
Bayesian network. The caller's local-only interpretation is a substantive
modeling assumption. Monte Carlo intervals quantify simulation error only;
they do not cover parameter uncertainty, model misspecification, or
calibration. No recovery policy consumes these integrated estimates yet.


## Phase 7G-D — Dependency-conditioned evidence reasoning

Implemented in `src/race/validity/conditioned.py`.

`DependencyConditionedEvidenceEstimator` provides an exact binary Bayesian-network baseline over artifact invalidity. Root-node priors come from `ArtifactValidityInput.prior_probability_valid`. Every non-root artifact requires a complete `ConditionalFailureTable` specifying its invalidity probability for every joint state of its declared parent artifacts. Local verification observations enter as likelihood factors using their supplied sensitivity/specificity assumptions.

The estimator enumerates the joint state space, normalizes the posterior, and returns exact (up to floating-point arithmetic) artifact marginals and optional pairwise joint invalidity/correlation. Evidence within one artifact's dependence group uses the existing strongest-absolute-log-LR rule. A shared cause should be represented as an explicit common parent node with conditional tables for its children.

Example:

~~~python
from race.validity import (
    ArtifactObservationBatch,
    ArtifactValidityInput,
    ConditionalFailureRow,
    ConditionalFailureTable,
    DependencyConditionedEvidenceEstimator,
)

batch = ArtifactObservationBatch(
    task_id="example",
    artifacts=(
        ArtifactValidityInput(artifact_id="requirements", prior_probability_valid=0.9),
        ArtifactValidityInput(
            artifact_id="implementation",
            dependency_artifact_ids=("requirements",),
        ),
    ),
)
table = ConditionalFailureTable(
    artifact_id="implementation",
    parent_artifact_ids=("requirements",),
    rows=(
        ConditionalFailureRow(parent_invalid_ids=(), probability_invalid=0.05),
        ConditionalFailureRow(parent_invalid_ids=("requirements",), probability_invalid=0.95),
    ),
)
result = DependencyConditionedEvidenceEstimator().assess(
    batch=batch, conditional_tables=(table,),
)
print(result.by_artifact_id())
~~~

**Important boundary:** this is a new joint-inference baseline, not an automatic conversion of Phase 7G-C edge probabilities or common-cause Monte Carlo outputs. CPTs must be supplied and justified. Shared causes are modeled as explicit latent/root artifacts. Evidence is local to the artifact carrying the observation; `source_artifact_ids` are provenance metadata, not cross-artifact likelihood factors. The current dependence-group approximation remains a simplifying assumption. Exact enumeration is exponential and defaults to a maximum of 18 artifacts. Outputs remain uncalibrated; no learned CPTs, parameter uncertainty, or empirical performance claim is provided.


## Phase 7G-E — Dependency-conditioned recovery integration

Implemented:
- `validity/conditioned.py` now retains the normalized posterior over complete
  artifact-invalidity assignments, in addition to marginal and pairwise
  summaries. The joint distribution is needed to preserve common-cause and
  dependency correlations during downstream decisions.
- `recovery/conditioned.py` adapts that posterior into the Phase 6
  `JointReliabilityModel` and invokes the reliability-constrained optimizer.
- `ConditionedOptionSuccessRule` requires the caller to enumerate the exact
  posterior validity states in which each candidate recovery option is
  assumed to succeed. An omitted state means that option fails in that state.
- The adapter validates complete option-rule coverage, unique/canonical
  states, posterior state membership, and probability normalization.

Example flow:

~~~python
from race.recovery import (
    ConditionedOptionSuccessRule,
    RecoveryProblem,
    optimize_conditioned_recovery,
)

# Construct one rule for every option in the RecoveryProblem. Each rule lists
# complete invalid-artifact states in which that option is assumed to succeed.
plan = optimize_conditioned_recovery(
    assessment=conditioned_assessment,
    problem=recovery_problem,
    rules=option_success_rules,
    target_reliability=0.95,
)
print(plan.selected_options, plan.estimated_task_success_probability)
~~~

### Modeling boundary

The adapter does not infer whether recomputation, rollback, verification, or
compensation succeeds. Those semantics must be supplied explicitly as
state-conditional rules. The current rule format is deterministic conditional
on the posterior artifact state; stochastic action execution failures must be
represented by additional latent variables in a coherent joint model or by a
future richer conditional action-outcome model.

The returned reliability is conditional on both the Bayesian-network
posterior and the caller's action-success rules. The posterior CPTs, verifier
parameters, and action rules are not learned or calibrated by this adapter.
The optimizer's expected-cost objective remains the existing additive
Phase 5 proxy. The result is exact only for the supplied finite action set and
joint-state model; it is not a real-world reliability guarantee.

The exact posterior state list can contain up to the inference state-space
limit (currently 2^18 assignments). This integration is a small-graph
reference implementation, not yet a scalable repository-wide inference
solution. No RACE strategy adapter or controlled runner is silently switched
to this new model; integration is exposed as an explicit API so assumptions
can be inspected and frozen before benchmark use.

### Phase 7G-F: posterior-conditioned controlled recovery

The controlled runner now exposes conditioned_race as a separate method
beside the existing fixed-assumption race adapter. The conditioned method
uses agent-visible marker observations, explicit synthetic Bayesian-network
CPTs, the joint artifact-validity posterior, and the Phase 7G-E reliability
adapter. It records predicted joint action-plan success, reliability target,
posterior state count, and model version. Its synthetic verifier and CPT/action
parameters are hand-authored assumptions, not learned or calibrated. See
evaluation_protocol.md for the action semantics, conservative prerequisite
recomputation constraint, information boundary, and interpretation limits.


## Phase 7G-G — Predicted-versus-realized reliability validation

Implemented:
- `evaluation/reliability.py`: scores the conditioned policy's predicted joint
  all-artifact action-plan success probability against the evaluator's realized
  all-artifact outcome. It reports Brier score, log loss, calibration gap,
  10-bin ECE/MCE, target-eligible failure rate with a descriptive Wilson
  interval, required-artifact task success, mean cost, false preservation,
  unnecessary recomputation, false invalidation, and fault-type slices.
- `experiments/recovery_sensitivity.py`: reruns the same scenarios over
  predeclared priors, conditional-failure CPT values, verifier sensitivity /
  specificity, recomputation residual-risk inputs, cost assumptions, and
  reliability targets.
- `tests/test_reliability_validation.py`: validates the diagnostics,
  fault slices, sensitivity grid, and model-parameter checks.

Run a held-out synthetic evaluation from the repository root:

```python
from race.evaluation.reliability import evaluate_conditioned_reliability
from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.recovery_runner import run_controlled_recovery
from race.recovery.methods import RecoveryMethod

dataset = generate_benchmark_dataset(
    seeds=range(100, 300),
    max_faults_per_scenario=2,
    include_clean_control=True,
    split_seed=2026,
)
test_scenarios = tuple(s for s in dataset.scenarios if s.split == "test")
executions = run_controlled_recovery(
    test_scenarios,
    methods=(RecoveryMethod.CONDITIONED_RACE,),
)
report = evaluate_conditioned_reliability(executions)
print(report.to_dict())
```

For a predeclared sensitivity sweep on the same held-out scenario groups:

```python
from race.experiments.recovery_sensitivity import (
    run_conditioned_sensitivity_grid,
    sensitivity_grid_summary,
)

grid = run_conditioned_sensitivity_grid(
    test_scenarios,
    parameter_sets={
        "default": {},
        "lower_prior": {"prior_probability_valid": 0.95},
        "weaker_verifier": {
            "verifier_sensitivity": 0.90,
            "verifier_specificity": 0.90,
        },
        "stronger_propagation": {"propagated_failure": 0.999},
    },
    reliability_targets=(0.80, 0.90, 0.95),
)
for cell in grid:
    print(cell.configuration_id, cell.reliability_target)
    print(evaluate_conditioned_reliability(cell.executions).to_dict())
print(sensitivity_grid_summary(grid))
```

Important interpretation rules:
- A run is target-eligible when its predicted plan-success probability is
  greater than or equal to its target. Report its realized failure fraction;
  a target of 0.90 corresponds to a nominal failure budget of at most 0.10
  only if the probability model is valid. The Wilson interval here is
  descriptive and ignores clustering; use independent task/repository groups
  for inferential uncertainty.
- The predicted joint plan outcome requires every selected artifact action to
  succeed. It is not the same event as the task-level `final_result` metric.
- ECE/MCE use ten fixed-width bins and are unstable for small test sets.
- Unnecessary recomputation is an action-efficiency proxy: it counts initially
  valid artifacts assigned RECOMPUTE. It is not automatically wasted work.
- Sensitivity-grid cells are deterministic parameter conditions, not
  independent replicates. Never pool them as if they increased sample size.
- The generator still uses a single ten-artifact synthetic workflow. The
  marker detector and model parameters are hand-authored. No calibration,
  real-world reliability, or superiority claim follows from these diagnostics.


### Phase 7G-G — Reproducible held-out validation pilot

A fixed experiment script runs the in-memory benchmark integrity audit, evaluates `RACE` and `CONDITIONED_RACE` on the same held-out test scenarios, computes predicted-versus-realized conditioned plan reliability, and compares task success and synthetic cost with a paired group bootstrap.

Run from the repository root with the CIL Python environment active:

```bash
python -m pytest research/race/tests -v
python research/race/scripts/run_phase_7g_g_validation.py
```

The pilot uses 200 workflow-seed groups, all eight fault types, clean controls, and up to two simultaneous fault types. Group splits are fixed by split seed 2026. The script requires at least 30 independent held-out groups and writes four JSON reports plus an experiment manifest under `research/race/outputs/`. It refuses to overwrite an existing result folder.

The pilot intentionally compares the original RACE adapter with posterior-conditioned RACE on identical scenarios. Interpret all outcomes as synthetic only: one fixed workflow topology, marker-visible fault evidence, hand-authored probability assumptions, deterministic recovery semantics and synthetic costs. The script does not itself fit a calibrator or establish generalization to real repositories.


## Phase 7G-H — Recovery efficiency and comparative reliability (design frozen)

The Phase 7G-G pilot found that CONDITIONED_RACE matched RACE task success while using higher synthetic cost. Code inspection identified an unconditional prerequisite-recomputation constraint in the conditioned policy: recomputing a dependent artifact requires recomputing every semantic prerequisite, even when a prerequisite may already be valid.

The next design replaces unconditional action-ID prerequisite constraints with state-dependent transition evaluation over the complete posterior joint validity distribution. It separately evaluates required-task reliability and all-artifact reliability, and optimizes expected recovery cost subject to the required-task reliability target.

The formal decision model, exact small-instance algorithm, oracle-isolation requirements, diagnostic fields, fair comparison protocol, tests, acceptance criteria, and limitations are specified in [phase_7g_h_design.md](phase_7g_h_design.md).

**Status:** Design frozen; implementation and new held-out validation are pending. The existing Phase 7G-G results and Phase 6 optimizer contract must remain unchanged.


### Phase 7G-H — State-dependent recovery implementation

The first implementation milestone introduces `PosteriorTransitionRecoveryOptimizer` in `src/race/recovery/posterior_transition.py`. It evaluates each candidate action assignment across the complete posterior joint validity states and applies transitions in semantic topological order:

- `PRESERVE` retains the artifact's initial validity in each posterior state.
- `RECOMPUTE` succeeds only when every declared semantic prerequisite is valid after its selected action.
- A valid prerequisite can therefore be preserved while a dependent artifact is recomputed.
- An invalid preserved prerequisite remains invalid; recomputing its dependent does not magically repair the prerequisite.

The conditioned strategy now uses this optimizer and emits separate predicted required-task and all-artifact reliability. The controlled execution record preserves both predictions. The previous generic joint-scenario optimizer and the original RACE policy are not modified.

Focused unit tests are in `tests/test_posterior_transition_optimizer.py`. Run:

```bash
python -m pytest research/race/tests/test_posterior_transition_optimizer.py -v
python -m pytest research/race/tests -v
```

**Implementation status:** Code committed; execution and regression validation are pending. This is still a deterministic synthetic transition model, not evidence of real-world recovery reliability or measured cost improvement.

The execution record exposes `predicted_task_success_probability` and `predicted_all_artifact_success_probability` explicitly. For backward compatibility, `predicted_plan_success_probability` remains an alias for all-artifact success, matching its earlier meaning; it must not be interpreted as required-task reliability.

The held-out Phase 7G-H runner is `scripts/run_phase_7g_h_validation.py`. It regenerates the same fixed benchmark/split as Phase 7G-G, runs original RACE and the new conditioned policy on identical test scenarios, reports task-success prediction diagnostics separately from all-artifact plan-success diagnostics, and writes a new `phase_7g_h_<dataset_id>` folder without overwriting Phase 7G-G results.

Run after the focused and full test suites pass:

```bash
python research/race/scripts/run_phase_7g_h_validation.py
```


## M6.6 — Stochastic observed-data likelihood foundation

The M6.6 foundation freezes an observed-trace schema, a conservative primary-likelihood eligibility contract, an observed-data likelihood derivation, and ten independently hand-computed arithmetic fixtures (F1–F10). The fixtures are an implementation oracle, not an empirical result or identifiability proof.

- [Observed-data likelihood derivation](v2/m66_observed_data_likelihood.md)
- [Independent review](v2/m66_a3_independent_review.md)
- [Trace/schema alignment contract](v2/m66_a3_schema_alignment_contract.md)
- [F1–F10 hand-computable fixtures](v2/m66_a3_hand_computable_fixtures.md)
- [Exact-enumeration evaluator design](v2/m66_a4_likelihood_evaluator_design.md)

**Current status:** the observed-trace schema, primary-likelihood eligibility gate, telemetry, action-assignment, missingness, unified episode-likelihood components, and F1–F10 regression coverage are implemented. The A.5 audit of the audit-selection contract is complete. M6.6-B has started with a reproducible audit-selection simulator and the initial design-based audit-validity estimator described below. The latest user-reported full RACE v2 regression after B.2.1 passed 426 tests in 26.49 seconds. B.2.2 model-assisted implementation is now committed; its focused validation is pending. Full compatibility-parameter fitting, calibrated ambiguity-set construction, identifiability analysis, and held-out empirical evaluation remain outstanding.


### M6.6-A.4.1 — Likelihood parameter primitives

Implemented in `src/race/v2/observed_likelihood.py`:
- Validated compatibility initial-state parameters and deterministic enumeration of all eight A/B/C states.
- A single episode-level two-state context prior.
- Immutable artifact-by-context recomputation reliability parameters with explicit missing-key errors.
- Public exports and focused unit tests in `tests/v2/test_observed_likelihood.py`.

These primitives are consumed by the unified episode-likelihood evaluator. They define the compatibility model and its finite latent-state support; they do not themselves perform parameter fitting or establish empirical validity.

### M6.6-A.4.2 — Observed transition likelihood

Implemented a conditional transition evaluator for the fixed A -> B -> C chain:
- Takes the exact initial state only as an explicit evaluator argument and conditions on one fixed episode context.
- Scores completed, observed recomputation outcomes with artifact/context-specific Bernoulli probabilities.
- PRESERVE leaves the current artifact state unchanged.
- A recomputation blocked by an invalid prerequisite contributes no Bernoulli or missingness factor and leaves the artifact invalid.
- An attempted child recomputation after a failed prerequisite returns exact zero with a stable event-support diagnostic.
- The evaluator remains intentionally transition-only. Its output is composed with the separately implemented verifier/audit, context, missingness, and action-assignment components by the unified episode-likelihood layer.

Focused transition tests cover F1, F2's conditional fixed-context transition, F3, F10, and malformed exact-state inputs. The integrated episode evaluator has separate F1–F10 regression coverage. No parameter-fitting or empirical-validity claim is made by this component.

### M6.6-A.4.3 — Initial integrity verifier and gold-audit factors

Implemented the initial-integrity observation component:
- Artifact-specific false-acceptance and false-rejection parameters for ordinary STANDARD_VERIFIER observations.
- Exact enumeration under the correlated A/B and independent C initial-state prior.
- Perfect selected gold-audit labels as hard state indicators, never as noisy verifier observations.
- Optional evaluator-side partial known-state conditioning for controlled fixture cases; oracle values are not stored in estimator-visible traces.
- Gold-audit observations are rejected unless the caller explicitly attests that the selection design has been validated. The evaluator conditions on selection and does not model selection probabilities.

F4 and F5 tests use the frozen hand-derived targets (0.152935 and zero). This observation component is composed with the transition, context, missingness, and action-assignment factors by the unified episode-likelihood evaluator.



### M6.6-A.4.4 — MCAR/MNAR missing-outcome transition component

Implemented in `src/race/v2/missingness_likelihood.py`:
- Explicit MCAR `P(M=0)` and artifact-specific MNAR `P(M=0 | R=r)` parameter records.
- Completed-but-unobserved recomputation outcomes are marginalized over both Boolean outcomes; they are never coerced to failure.
- Observed outcomes receive the Bernoulli factor and, when a configured MCAR/MNAR mechanism is recorded, the corresponding observation-probability factor.
- Sequential A -> B -> C branching carries latent post-action states forward, so child eligibility is checked against each branch's prerequisite state.
- Blocked/unattempted actions receive no recomputation-outcome or missingness factor. Impossible attempted child actions have zero branch support.
- MAR and UNKNOWN remain unsupported and are not mapped to MCAR/MNAR.

F6 and F7 conditional transition targets are 0.25 (MCAR) and 0.32 (MNAR), respectively. Multiplying by the frozen known initial-state/context mass 0.459 gives the full-fixture arithmetic targets 0.11475 and 0.14688. These tests validate the staged transition/missingness component; the unified episode evaluator composes it with the initial-state prior, verifier/audit, shared-context, and other supported factors.


### M6.6-B.1 — Design-based audit-validity estimator

Implemented in `src/race/v2/audit_selection_estimator.py`:
- Validates a complete episode-artifact sampling frame and exact linkage to selected gold-audit labels.
- Supports independent Bernoulli sampling under uniform-random or covariate-dependent selection only.
- Uses recorded unit-level inclusion probabilities in an artifact-wise Hájek inverse-probability-weighted validity estimator.
- Reports the unweighted audit rate, observed versus expected selection-rate diagnostics, effective sample size, and group-clustered standard errors.
- Keeps simulator truth outside the estimator interface and rejects missing selected labels, out-of-frame labels, and unsupported dependent designs.

This first estimator uses known, recorded design propensities; it does not fit an unknown propensity model. Its cluster-robust interval is an asymptotic diagnostic, not a finite-sample coverage guarantee. It estimates artifact-level initial validity proportions only; it does not yet fit the M6.5 compatibility vector `(q, mu, rho_i,u)` or construct statistical ambiguity sets.

See [M6.6-B.1 estimator specification](v2/m66_b1_audit_validity_estimator.md). The focused estimator/simulator/public-API tests passed (21 tests), and the user-reported complete RACE v2 regression passed (422 tests in 26.98 seconds). These are implementation/regression checks, not evidence of statistical calibration or confidence-interval coverage.

### M6.6-B.2 — Repeated simulation calibration design

The statistical protocol is frozen in [M6.6-B.2 calibration design](v2/m66_b2_repeated_simulation_calibration_design.md). It predeclares the finite-frame validity estimand, unweighted / Horvitz–Thompson / Hájek / cross-fitted model-assisted estimators, independent-Bernoulli variance estimators, seven audit-selection scenarios (including positivity stress), 500 replications per scenario, group-level cross-fitting, metrics, acceptance checks, and interpretation limits.

**Status:** The statistical design is frozen. B.2.1 implements the unweighted, Horvitz–Thompson, and Hájek point estimators plus independent-Bernoulli design variance estimates and clipped 95% intervals for the weighted estimators. B.2.2 adds group-fold cross-fitted model-assisted estimation using artifact-specific inverse-probability-weighted least squares (intercept-only for uniform selection; intercept plus pre-audit `risk_score` for covariate-dependent selection), clipped predictions, the predeclared augmentation and variance formulas, and explicit unavailable-fit diagnostics. All four methods reuse B.1's sampling-frame and gold-audit linkage validation. The user-reported full RACE v2 regression passed 426 tests before B.2.2; focused B.2.2 validation is pending. The repeated-replication runner, aggregate calibration metrics, and empirical calibration results are not yet implemented.
