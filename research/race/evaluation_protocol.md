# RACE Phase 7 — Calibration and Benchmark Evaluation Protocol

**Status:** Protocol specification and metric utilities implemented. No benchmark
has been executed by this commit. No empirical performance, calibration, or
novelty claim is made.

## 1. Evaluation objectives

The evaluation must separately test:

- **RQ1 — validity estimation:** do predicted artifact-validity probabilities
  agree with evaluator-only semantic-validity labels?
- **RQ2 — contamination identification:** can methods identify actually
  invalid descendants without treating every reachable descendant as invalid?
- **RQ3 — selective recovery:** does selective recovery preserve valid work
  while repairing invalid work, and how does it affect task completion?
- **RQ4 — reliability/cost trade-off:** at matched target reliability, does
  RACE reduce measured recovery cost relative to baselines?
- **RQ5 — generalization:** do results transfer to held-out tasks, fault
  combinations, repositories, and model/tool configurations?

These are evaluation questions, not claims that the current implementation
already answers them.

## 2. Experimental unit and data provenance

The primary independent unit is a **task execution**, not an individual
artifact. Artifacts from the same task share requirements, execution context,
and fault causes; treating them as independent samples would inflate the
effective sample size.

Every record must carry at least:
- task and execution IDs;
- repository/project group ID (when applicable);
- workflow and artifact IDs;
- fault scenario and injected-fault configuration;
- model, agent, tool, prompt/configuration, and code versions;
- random seed;
- artifact-level prediction and evaluator-only label;
- action plan and realized action outcomes;
- measured cost components and final task outcome.

The current synthetic workflow is a controlled unit-test scaffold with ten
artifact stages. It is not yet a representative software-engineering benchmark.
Before making external-validity claims, expand it with multiple workflow
topologies, task templates, fault severities, propagation regimes, and
repository-backed tasks.

## 3. Ground truth and leakage prevention

1. Generate the task and clean reference state.
2. Inject fault(s) with a recorded seed and fault specification.
3. Derive artifact labels from a separately maintained evaluator oracle.
4. Generate agent-visible observations without manifest/oracle fields.
5. Freeze the agent input before predictions or recovery decisions are made.
6. Store predictions, action choices, realized outcomes, and costs separately.
7. Join predictions to labels only in the evaluator.

Direct corruption, potential graph impact, and actual semantic invalidity are
distinct labels. A reachable descendant is not automatically invalid. The
current injector's propagation flags are synthetic oracle assumptions; they
must be varied and audited rather than treated as universal semantics.

Do not expose fault type, target IDs, actual-invalid labels, scenario IDs that
encode the answer, or oracle-derived propagation annotations to the agent.
Do not use test-set labels to select thresholds, verifier reliability values,
model features, or action costs.

## 4. Split protocol

Use group-level train/calibration/test partitions. All artifacts and repeated
runs belonging to one task group must remain in one partition. If repository
generalization is being tested, group by repository, not merely task ID.

The implemented `assign_group_split` and `split_groups` utilities provide
deterministic hash-based assignment. Defaults are 60% train, 20% calibration,
20% test. These are hash-space proportions, not guaranteed exact counts.
Inspect realized group counts, class balance, fault-type balance, and scenario
coverage before analysis. If any partition is empty or lacks a class needed
for a metric, expand the dataset or report that metric as undefined; do not
silently reassign individual artifacts across splits.

Recommended nested separation:
- **Train:** fit model parameters and learn verifier/action-cost models.
- **Calibration:** calibrate probability outputs and select operating
  thresholds / reliability targets.
- **Test:** one-time final evaluation after all choices are frozen.

For cross-repository generalization, reserve entire repositories for test.
For cross-model generalization, reserve model families or versions. Report
both in-domain held-out and out-of-domain results where feasible.

## 5. Baselines

Compare all methods on the same task/fault instances, with the same
agent-visible information and the same allowed action set.

1. **Preserve-all:** retain all existing artifacts; no proactive verification
   or recomputation. Report task failure and cost, not only cheap execution.
2. **Regenerate-all:** recompute all artifacts from the earliest relevant
   point (and report the exact restart boundary). This is the conservative
   high-cost reference.
3. **Reachability rollback:** invalidate/recompute all graph descendants of
   directly detected faults, irrespective of semantic propagation.
4. **Independent-validity heuristic:** score each artifact independently
   from local evidence; do not model dependency/common-cause correlations.
5. **Phase 5 expected-loss planner:** use supplied per-action expected-loss
   estimates without the Phase 6 reliability constraint.
6. **RACE constrained:** use the validity/dependency estimate and Phase 6
   optimizer, with all model inputs learned or calibrated only on train and
   calibration partitions.

Where a baseline cannot be implemented for a scenario, state why and exclude
that paired comparison rather than silently substituting another method.
Include an oracle upper-bound diagnostic only as a clearly labeled
non-deployable reference; it may use ground truth and must never be presented
as an executable baseline.

## 6. Required metrics

### Artifact validity
- Brier score and log loss (proper probability scoring rules; lower is better).
- ECE and MCE, with bin count and binning strategy stated.
- AUROC and average precision (ranking; undefined when required classes are
  absent).
- Precision, recall, specificity, F1, and balanced accuracy at a threshold
  selected on the calibration partition.
- Calibration/reliability diagrams with counts per bin.

The Phase 7 `evaluate_validity_predictions` function computes these metrics.
The evaluation package also provides Platt logistic scaling and isotonic
regression through `fit_probability_calibrator`. Fit these mappings using
calibration-partition predictions and labels only; apply the fitted mapping
to test probabilities without supplying test labels to the calibrator.

The fitter requires a minimum sample count and examples from both classes.
Isotonic regression additionally requires at least two distinct input scores.
These safeguards do not guarantee adequate calibration sample size, stable
calibration, or improved held-out performance. Compare raw and calibrated
Brier/log loss/ECE on a separate test partition, and retain the raw scores.
ECE depends on binning and sample size, so report bin configuration and
preferably add reliability diagrams and uncertainty intervals in the analysis.

### Contamination and recovery
- Direct-corruption detection precision/recall.
- Actual-invalid artifact precision/recall/F1.
- False-preservation rate: invalid artifacts preserved / all actually invalid
  artifacts (define denominator explicitly).
- False-invalidation rate: valid artifacts unnecessarily invalidated or
  recomputed / all actually valid artifacts.
- Artifact preservation ratio: valid artifacts retained / all actually valid
  artifacts.
- Recovery success and final task success, judged by task-specific acceptance
  criteria, not solely by internal test pass rates.

### Cost and efficiency
Measure rather than infer:
- LLM input/output tokens and model calls;
- tool/API calls and verification executions;
- CPU/GPU time and compute charges where available;
- wall-clock latency;
- recomputation and rollback/compensation costs;
- human intervention and failed compensation;
- total cost using a documented unit conversion/pricing snapshot.

Report component costs as well as total cost. Do not combine latency and
monetary/compute cost into one score without an explicit utility model.

### Reliability constraint
Report realized test-set task success and its confidence interval at each
predeclared target ρ. The optimizer's supplied scenario probability is a
model estimate, not a measured guarantee. Compare predicted reliability with
empirical success frequency and quantify calibration / constraint violations.
Do not tune ρ on the test set.

## 7. Statistical analysis

- Use paired comparisons on identical task/fault seeds.
- Aggregate uncertainty at the task (or repository) group level, not by
  treating artifacts as independent.
- Use a paired bootstrap over task groups for confidence intervals on
  differences in task success, cost, and artifact metrics.
- Report sample size, number of groups, number of faults, class prevalence,
  and confidence-interval method.
- Predeclare primary outcomes and comparisons before final test evaluation.
- Correct or clearly label exploratory multiple comparisons.
- Repeat stochastic agent runs with multiple seeds; retain all runs and report
  variance rather than selecting the best run.

A sample-size/power analysis should be conducted after pilot estimates of
between-task variance and the minimum practically important effect are
available. Do not invent a fixed sample size without those inputs.

## 8. Ablations

At minimum evaluate:
- no semantic-validity estimator (reachability only);
- no common-cause/dependency modeling;
- independent evidence aggregation instead of dependence grouping;
- no reliability constraint (Phase 5 planner);
- no action interaction costs;
- remove provenance/context features once those features are implemented.

Ablations should change one component at a time while keeping data splits,
candidate actions, and cost accounting fixed.

## 9. Required reporting table

For every method and test condition, report:
- task success rate (95% CI);
- target reliability and empirical constraint violation rate;
- Brier, ECE, AUROC, AUPRC/AP where applicable;
- false-preservation and false-invalidation rates;
- preservation ratio;
- mean/median total recovery cost and component breakdown;
- LLM tokens, tool calls, and latency;
- task/group count and fault prevalence.

Report per-fault and compound-fault slices, not only a single aggregate.

## 10. Current implementation boundary and next engineering tasks

Implemented in Phase 7:
- deterministic group-level split assignment;
- Platt logistic and isotonic calibration fitted from designated calibration data;
- validity prediction records;
- Brier score, log loss, ECE/MCE, AUROC, average precision, and threshold
  classification metrics;
- unit tests for edge cases, ties, missing classes, and split integrity.

Implemented in Phase 7C:
- deterministic dataset generation for clean, single-fault, and compound-fault cases;
- group-level split assignment shared across variants of the same workflow seed;
- separate agent-view, scenario-manifest, and oracle-label serialization.

Implemented in Phase 7D:
- in-memory and serialized benchmark integrity audits, including group split
  isolation, artifact dependency references, oracle-label consistency,
  serialized-file completeness, and evaluator-only key leakage checks;
- per-split artifact class prevalence and fault-scenario counts;
- paired percentile bootstrap confidence intervals over independent groups,
  with within-group averaging for repeated observations.

Still not implemented:
- adapters that turn current validity/dependency estimates into recovery predictions and candidate action sets;
- adapters that generate predictions from the current Bayesian/dependency
  estimators;
- real repository tasks or live agent integration.

The present synthetic injector supports one target per fault type and a
limited fixed ten-artifact workflow. The Phase 7C generator enumerates fault
combinations over workflow seeds, but it does not create diverse workflow
topologies or substantiate repository generalization or real-world agent
recovery.

## 11. Claim policy

A result may be described as:
- **unit-tested** when deterministic tests pass;
- **evaluated** when a documented benchmark run has been completed;
- **calibrated** only when a calibration procedure is fit on a separate
  calibration set and assessed on held-out data;
- **reliable at target ρ** only when held-out task-level outcomes support
  the claim with uncertainty bounds and predeclared criteria;
- **novel** only after a current, systematic comparison with the closest
  prior work and a clear statement of what existing systems do not provide.

Passing implementation tests is not evidence of benchmark superiority.


## 12. Phase 7C synthetic dataset generator

`race.experiments.benchmark.generate_benchmark_dataset` generates a
reproducible collection of clean controls, single-fault scenarios, and
compound-fault scenarios. The selected fault set is enumerated combinatorially
up to `max_faults_per_scenario`. Scenario and dataset identifiers are stable
for the same seeds and configuration.

### Grouping and split isolation

A workflow seed defines a base task group. Every clean, single-fault, and
compound-fault variant generated from that seed receives the same group ID and
the same hash-assigned train/calibration/test split. This prevents near
duplicate variants of one synthetic base workflow from leaking across splits.
It does not provide repository-level or model-level generalization because the
current generator has only one fixed workflow template.

The split proportions are target fractions of the hash space, not exact
stratified quotas. Always inspect group counts, scenario counts, and class
prevalence in each split. Increase the number of independent workflow seeds if
a split is empty or too small. Do not move individual scenarios across splits
to balance artifact labels.

### Serialization and trust boundary

Each scenario is written to three files:
- `agent_view.json`: agent-visible artifacts and observed dependencies;
- `manifest.json`: evaluator-side scenario and fault metadata;
- `oracle_labels.json`: evaluator-only directly corrupted and actually
  invalid artifact IDs.

The root `dataset_manifest.json` indexes scenarios and split assignments and
is also evaluator-side. Only `agent_view.json` may be passed to an agent.
The writer refuses to overwrite an existing dataset directory so a prior
dataset run is not silently replaced.

### Current benchmark scope

The generator enumerates scenarios; it does not execute an autonomous agent,
apply recovery actions, measure resource costs, or establish a benchmark
result. It uses the existing ten-artifact synthetic DAG and its explicit
propagation flags. Those flags define synthetic oracle labels and are not
learned from empirical software outcomes. The generated records are useful
for testing data pipelines and controlled estimator comparisons, not for
claiming generalization to real software engineering.


## 13. Phase 7D integrity and group-bootstrap implementation

Use `audit_benchmark_dataset(dataset, serialized_root=...)` before analysis.
The serialized root is the dataset directory returned by
`write_benchmark_dataset`, not its parent output directory. The audit checks
that artifact dependency references resolve, oracle labels refer to observed
artifacts, directly corrupted labels are included among invalid labels,
groups do not cross splits, expected serialized files exist, and reserved
evaluator metadata keys do not appear in agent-view JSON. It reports class
prevalence and fault-scenario counts by split. Empty or class-degenerate splits
are warnings; they are not automatically repaired.

For paired comparisons, use `paired_group_bootstrap` with one baseline and
candidate metric value per paired task execution. If multiple observations
belong to the same independent task/repository group, the implementation
averages their paired differences within that group before resampling groups.
The output is a percentile confidence interval for candidate-minus-baseline
mean difference. The bootstrap fraction in which the candidate is better is
descriptive only and is not a hypothesis-test p-value.

The bootstrap assumes the supplied groups are independent and exchangeable
sampling units. It does not address confounding, non-random method assignment,
multiple-comparison correction, cluster hierarchies beyond the supplied group
ID, or inadequate numbers of independent groups. A confidence interval that
excludes zero is not by itself proof of practical significance or causality.
The current generator still uses one fixed synthetic workflow template.


## 14. Phase 7E — Task-level recovery outcome evaluator

Implemented in `src/race/evaluation/recovery.py`.

### Evaluation input contract

The evaluator consumes one `RecoveryRun` per method/task/replicate. A run
contains a task and independent group ID, replicate ID, method label, fault
types, required artifact IDs, evaluator-side before/after artifact validity,
the selected action per artifact, and a measured `RecoveryCost` ledger.

The module does not execute recovery methods or infer ground truth. A runner
must separately execute each strategy and join evaluator-only validity labels
after the strategy has made its decisions. The agent must never receive the
oracle labels. `task_success` is true only when every declared required
artifact is finally valid.

Six method identifiers are standardized for reporting:
`preserve_all`, `regenerate_all`, `reachability_rollback`,
`independent_validity`, `expected_loss`, and `race`. These are method
labels, not implementations of the corresponding strategies.

### Outcome metrics

`evaluate_recovery_runs` reports per-method:
- task success rate;
- mean and median total cost;
- mean latency, token counts, model calls, tool calls, verification runs,
  and human interventions;
- false-preservation rate;
- false-invalidation rate;
- preservation ratio;
- mean artifacts per run and summed cost components.

Operational definitions used by this implementation:
- False preservation = initially invalid artifacts assigned PRESERVE and still
  invalid, divided by all initially invalid artifacts.
- False invalidation = initially valid artifacts that are finally invalid,
  divided by all initially valid artifacts.
- Preservation ratio = initially valid artifacts assigned PRESERVE and still
  valid, divided by all initially valid artifacts.
- Total cost = sum of declared non-overlapping cost components in one
  caller-declared unit. Tokens, call counts, and latency are separate counters
  and are not added to total cost.

These are explicit benchmark operationalizations. Report the denominators and
also provide per-fault slices in downstream analysis. A valid artifact
recomputed successfully is not counted as falsely invalidated by this
implementation; the metric measures final validity loss, not unnecessary
action selection.

### Paired method comparisons

`compare_recovery_methods` matches baseline and candidate runs by task ID and
replicate ID, checks that paired records share a group ID, and computes
candidate-minus-baseline differences for task success and total cost. It uses
the Phase 7D paired group bootstrap, which averages paired observations within
each independent group before resampling. At least two independent groups are
required by the bootstrap. The bootstrap probability-candidate-better value
remains descriptive, not a p-value.

### Limits

Phase 7E is an evaluator contract, not a live benchmark runner. It does not
implement the six strategies, generate candidate actions, call an LLM, execute
tools, measure cloud billing automatically, or derive before/after truth
labels. The current synthetic benchmark also does not yet contain post-action
outcomes. No recovery performance result follows from this implementation or
its unit tests. A subsequent phase must implement deterministic baseline
adapters and a controlled runner that emits these records without leaking
oracle state to the strategy under test.


## 15. Phase 7F — Strategy adapters and controlled recovery runner

### Strategy interface and information boundary

`recovery/strategies.py` defines a common strategy context containing:
- task identifier;
- agent-visible artifact IDs, stages, payloads, and dependency references;
- predeclared synthetic task-semantic dependency pairs;
- required artifact IDs.

The strategy context does not contain the scenario manifest, fault type,
directly corrupted artifact IDs, or evaluator-only validity labels. Every
strategy returns exactly one action per artifact. The controlled runner checks
that the returned action set covers the same observed artifact set.

The fixed synthetic task-semantic dependency map is supplied as task metadata
before fault injection. It mirrors the fixed workflow's semantic propagation
rules. This is an optimistic known-schema assumption, not a learned semantic
validity model and not a claim of generalization. The fault injector's
per-scenario oracle labels remain outside the strategy API.

### Implemented strategy adapters

1. `preserve_all`: PRESERVE every artifact.
2. `regenerate_all`: RECOMPUTE every artifact.
3. `reachability_rollback`: ROLLBACK directly suspicious artifacts and all
   ordinary dependency descendants.
4. `independent_validity`: RECOMPUTE artifacts whose local observed payload
   contains the synthetic fault marker; PRESERVE others.
5. `expected_loss`: construct independent per-artifact PRESERVE/RECOMPUTE
   candidates and invoke the Phase 5 exact expected-loss planner.
6. `race`: identify directly suspicious artifacts, extend the affected set
   over the declared semantic dependency map, and invoke the Phase 6
   reliability-constrained optimizer.

The current RACE adapter's joint reliability distribution is a fixed
illustrative two-state model (0.95 nominal, 0.05 degraded) with default target
0.90. These values are not learned from train/calibration data and must not be
reported as calibrated reliability.

### Controlled execution semantics

`experiments/recovery_runner.py` builds one strategy context per scenario and
uses it for all methods. It obtains evaluator-only initial validity only after
the strategy has returned its decisions. The synthetic executor then applies
actions in topological order:
- PRESERVE, VERIFY, and COMPENSATE leave artifact content validity unchanged;
- RECOMPUTE and ROLLBACK rebuild from declared semantic prerequisites;
- a rebuilt artifact is valid only if all its semantic prerequisites are
  finally valid.

This is a deterministic simulator. The current workflow has no versioned
checkpoints, so ROLLBACK is represented by a rebuild surrogate, not a real
checkpoint restore. No external side effects are modeled; COMPENSATE is a
no-op for artifact validity. Current policies do not select VERIFY or
COMPENSATE.

The runner emits `ControlledRecoveryExecution` objects containing a Phase 7E
`RecoveryRun`, policy version, decisions, and strategy notes. The writer
serializes these as evaluator-side records. Do not provide the resulting
execution JSON to an agent as input. Because these adapters are deterministic,
the runner permits only one replicate ID; duplicating identical runs would
create pseudo-replication rather than independent stochastic observations.

### Current synthetic shortcuts

- The synthetic fault marker (`-observed-result-`) is visible in payloads,
  making direct fault detection trivial. Add stealthy corruptions, plausible
  but wrong outputs, noisy verifiers, and ambiguous evidence before drawing
  conclusions about semantic validity.
- The expected-loss baseline uses fixed hand-authored residual risks and costs.
- The RACE adapter does not yet consume the Phase 3 Bayesian estimator or
  Phase 4 dependency Monte Carlo estimator. Its semantic closure is a
  predeclared task-schema heuristic.
- The joint reliability probabilities are fixed assumptions.
- Cost and latency values are deterministic synthetic units; no actual model,
  API, compute, repository, billing, or human resources are measured.
- The benchmark remains one fixed ten-artifact DAG with synthetic actions;
  no real repository task or autonomous agent is run.

### Reproducible pilot

Use the same generated scenario tuple for all methods:

```python
from race.evaluation.recovery import evaluate_recovery_runs
from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.recovery_runner import run_controlled_recovery

dataset = generate_benchmark_dataset(
    seeds=range(100, 120),
    max_faults_per_scenario=2,
    include_clean_control=True,
    split_seed=2026,
)
executions = run_controlled_recovery(dataset.scenarios)
report = evaluate_recovery_runs(item.run for item in executions)
print(report.to_dict())
```

This pilot is for pipeline validation and descriptive synthetic comparison.
Freeze strategy parameters before test-split evaluation. Do not use the
evaluator's oracle labels for strategy selection or tune the fixed reliability
model on the test split. No superiority or calibrated reliability claim is
supported by the runner alone.


## 15. Phase 7G-D — Dependency-conditioned evidence inference

The implementation in `src/race/validity/conditioned.py` provides an exact
binary Bayesian-network baseline. Root priors are supplied through the
observation batch. Every non-root node requires a complete conditional failure
table covering every joint invalid/valid state of its declared parents.
Evidence is applied as a local likelihood factor using explicit verifier
sensitivity/specificity assumptions. The posterior is calculated by exact
enumeration for small DAGs.

The implementation returns marginal invalidity and optional pairwise joint
invalidity/correlation. It retains the Phase 3 within-dependence-group
strongest-evidence approximation. Shared latent causes can be represented as
explicit parent nodes in the network.

### Evaluation requirements

- Compare against the independent local Bayesian estimator (Phase 3/7G-B)
  and the Phase 7G-C Monte Carlo dependency composition.
- Include no-dependency controls, known conditional propagation cases,
  multi-parent interactions, shared latent causes, and evidence on upstream
  nodes that changes downstream beliefs.
- Evaluate marginal probabilities with Brier score, log loss, ECE/MCE, AUROC,
  and average precision on held-out task groups.
- Evaluate pairwise joint probabilities separately where ground truth can be
  generated or observed; marginal calibration does not establish joint
  calibration.
- Report exact-inference graph size and runtime. The state space grows as
  (2^N); do not extrapolate small-graph results to large repositories.
- Estimate CPTs and verifier parameters only on training/calibration groups.
  Keep task/repository groups disjoint across train, calibration, and test.
- Compare the dependence-group approximation with alternative evidence
  dependence models in an ablation.

### Scope and limitations

CPTs are caller-supplied; the current code does not learn their parameters,
derive them from Phase 7G-C edge probabilities, or propagate common-cause
Monte Carlo samples into this joint model. A shared cause must be explicitly
represented as a latent/root node with its own prior and child CPTs. Evidence
source artifact IDs are provenance only and do not create cross-artifact
likelihood factors. Exact inference is exponential and bounded by a configured
artifact limit. All outputs remain uncalibrated until held-out empirical
evaluation supports a calibration claim.


## Phase 7G-E — Evaluating posterior-conditioned recovery

Compare the new adapter + optimizer against:
- Phase 7F's existing fixed-assumption RACE strategy adapter;
- preserve-all, regenerate-all, reachability rollback, independent validity,
  and expected-loss baselines;
- an oracle-action upper bound used only as a non-deployable diagnostic.

For each task group, freeze the Bayesian-network CPTs, verifier parameters,
candidate actions, and state-conditional action-success rules before test
evaluation. Build each recovery reliability model only from agent-visible
observations and declared task semantics; evaluator oracle labels are used
after decisions solely to score final outcomes.

Required checks:
- posterior joint-state probabilities sum to one and retain known common-cause
  dependence;
- success rules cover every candidate option and only reference posterior
  states;
- preserve actions succeed exactly in states where their artifact is valid;
- recompute/rollback rules reflect explicit prerequisite and execution
  semantics, rather than assuming automatic success;
- compare predicted task success with realized task-level outcomes on held-out
  task/repository groups;
- report Brier score, log loss, ECE/MCE, false preservation, false
  invalidation, task success, cost, latency, and resource counters;
- run ablations with marginal-only independence, no latent common cause,
  alternative action-success assumptions, and no reliability constraint.

The current Phase 7G-E adapter uses deterministic action-success rules
conditioned on artifact state. Stochastic action execution failures and
uncertainty in CPT/action-rule parameters are not represented yet. Reliability
estimates therefore remain assumption-conditional and uncalibrated.



## Phase 7G-F — Posterior-conditioned RACE in the controlled runner

RecoveryMethod.CONDITIONED_RACE adds a distinct method alongside the Phase 7F
fixed-assumption race adapter. The existing six baseline methods and their
behavior remain unchanged.

PosteriorConditionedRecoveryStrategy consumes only StrategyContext. It:
1. creates a synthetic marker-verifier observation from the visible payload;
   a visible marker produces FAIL, while an unmarked payload produces
   INCONCLUSIVE (absence of a marker is not treated as a PASS);
2. builds an explicit binary Bayesian network using the declared synthetic
   semantic dependency map and the observed dependency references;
3. computes the exact joint artifact-invalidity posterior;
4. creates PRESERVE and RECOMPUTE options and passes state-conditional
   success rules to the Phase 7G-E adapter and Phase 6 optimizer;
5. records the predicted joint success probability for the selected set of
   artifact actions, the target, posterior state count, and validity model
   version in evaluator-side execution metadata.

### Action semantics and conservatism

A PRESERVE option succeeds only in posterior states where its artifact is
valid. A RECOMPUTE option is modeled as successful in every initial state,
but it requires every semantic prerequisite to also select RECOMPUTE. This
conservative option dependency makes the optimizer's static joint scenario
semantics consistent with the topological synthetic executor: it avoids
assuming that a preserved prerequisite will happen to be valid in every
posterior state. It can over-recompute because it does not yet exploit a
prerequisite that is likely or known to be valid.

The reliability target applies to joint success of all selected artifact
actions (equivalently, all artifacts in this controlled synthetic execution),
not a formal task-level or real-world reliability guarantee. The recomputation
residual-risk input contributes to the expected-loss cost proxy only; it is
not sampled as stochastic action failure in the reliability scenarios. The
evaluator's task_success metric continues to use the required final_result artifact.
Keep these two quantities distinct when interpreting results.

### Synthetic evidence and model assumptions

The marker detector is a deliberately easy synthetic verifier with assumed
sensitivity and specificity of 0.9999. Unmarked payloads produce
INCONCLUSIVE evidence. Root validity priors, conditional failure probabilities
(0.001 without an invalid semantic parent and 0.99 when at least one semantic
parent is invalid), recomputation residual risk, and action costs are explicit
benchmark assumptions. None are learned from the benchmark training split or
calibrated on held-out data. The Bayesian network uses all observed dependency
parents in its CPT schema but only declared semantic parents affect the
synthetic propagation probability.

The policy API receives no scenario manifest, injected fault types, direct
corruption labels, or oracle invalidity labels. Oracle labels are read only
after decisions are fixed by the controlled executor to score outcomes.
Predictions and model metadata are written to evaluator-side JSON only.

### Interpretation boundary

This phase demonstrates a complete software integration path from
agent-visible observations through joint posterior inference to constrained
recovery decisions and controlled synthetic execution. It does not establish
that posterior-conditioned RACE outperforms the existing RACE strategy.
The synthetic marker is obvious, model parameters are hand-authored, action
success is deterministic, the action candidate set is small, and the
benchmark remains one fixed ten-artifact workflow. Compare methods on
held-out task groups and report both predicted plan reliability and realized
artifact/task outcomes separately. All predictions remain uncalibrated.


## Phase 7G-G — Validation of conditioned reliability predictions

The reliability validation target is the joint event that every selected
artifact action succeeds, because that is the event used by the Phase 6/7G-E
optimizer. This is distinct from the evaluator's required-artifact task-success
event (currently the `final_result` artifact). Report both; do not substitute
one for the other.

### Primary validation diagnostics

For each conditioned execution, retain:
- posterior-predicted joint plan-success probability;
- declared reliability target;
- realized all-artifact plan success;
- realized required-artifact task success;
- selected actions, initial/final artifact validity, and synthetic cost.

`evaluate_conditioned_reliability` computes:
- Brier score and log loss for predicted joint plan success;
- mean prediction, realized success rate, and absolute aggregate calibration
  gap;
- ten fixed-width calibration bins, ECE, and MCE;
- the number of runs whose predicted probability meets the target and their
  realized failure rate, with a descriptive Wilson 95% interval;
- required-artifact task success, mean cost, false preservation,
  unnecessary recomputation, and false invalidation;
- separate slices for clean controls and each fault type (compound scenarios
  appear in each applicable fault slice).

The Wilson interval is an ordinary binomial interval and does not account for
multiple scenarios sharing a workflow-seed group. Treat it as descriptive.
For inferential comparisons, resample independent task/repository groups with
the existing paired group-bootstrap utility. Ten-bin ECE/MCE are sensitive to
sample size and binning; always report bin counts.

### Sensitivity analysis

`run_conditioned_sensitivity_grid` runs identical scenarios across
predeclared combinations of:
- prior probability of artifact validity;
- base conditional failure probability;
- propagated conditional failure probability;
- verifier sensitivity and specificity;
- recomputation residual-risk input;
- failure-impact cost;
- requested reliability target.

Use the same held-out scenario IDs and groups in every cell. Record all
parameter values with the result. Sensitivity cells are not independent
replicates and must not be pooled to inflate sample size. A useful initial
ablation compares the default assumptions with lower prior validity, weaker
verifier quality, and stronger dependency propagation. Separately vary the
target (for example 0.80, 0.90, 0.95) to expose cost/reliability trade-offs.

### Decision criteria and limitations

A target violation is an execution whose predicted probability meets/exceeds
the target but whose realized all-artifact plan fails. Report the count,
denominator, observed failure rate, and uncertainty. Do not claim that a
nominal target is empirically met merely because the optimizer returned a
feasible plan. With the present deterministic synthetic action model, the
sensitivity of realized outcomes is limited; changes to priors/CPTs may change
predictions and decisions without introducing stochastic execution failures.

The current benchmark still has one fixed ten-artifact workflow, obvious
marker-based fault evidence, hand-authored model parameters, deterministic
recovery semantics, and synthetic costs. These diagnostics are a validation
harness, not proof of calibration, reliability guarantees, external validity,
or superiority over the original RACE baseline.
