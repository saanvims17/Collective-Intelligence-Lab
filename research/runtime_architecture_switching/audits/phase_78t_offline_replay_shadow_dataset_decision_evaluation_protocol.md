# Phase 78T — RAS Offline Replay, Shadow-Mode Dataset Construction, and Decision-Level Evaluation Protocol

**Status:** Research and evaluation design specification; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Depends on:** Phases 78D (event and trace semantics), 78I (runtime orchestrator), 78J (evaluation framework), 78P (observation pipeline), 78Q (decision input validation), 78R (action-value evaluation), and 78S (policy governance and shadow audit)  
**Scope:** Reconstruct immutable decision-time inputs from execution traces; define replay datasets, cohort construction, leakage controls, offline policy evaluation, and shadow-mode measurement  
**Protected systems:** Existing C1 executor; OpenAI-specific executor and aggregator; frozen OpenAI pilot configuration; fixed A/B/C/D FourConditionRunner; checkpoint and budget implementations; supporting recovery study; untracked files; and unrelated research

---

## 1. Purpose and research relationship

Phases 78D, 78P, and 78Q define how runtime events become observations, immutable state snapshots, and validated policy inputs. Phases 78R and 78S define how a policy evaluates candidate actions, produces a governed proposal, and records the decision. Phase 78T specifies the evaluation data plane that connects those contracts to reproducible empirical analysis.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

The purpose of this phase is not to claim that historical traces alone can establish the causal benefit of a runtime policy. Historical replay can assess reproducibility, policy behavior on observed states, prediction quality where outcomes are available, and the limits of action evaluation under logged-policy selection bias. Online shadow mode can measure operational feasibility and proposal behavior without allowing the candidate policy to change execution. Causal claims about a policy changing outcomes require a separately authorized controlled intervention.

This specification establishes:

1. A deterministic transformation from immutable event/trace records into decision-time snapshots.
2. A dataset and manifest contract that preserves provenance, versions, temporal boundaries, and label availability.
3. Leakage-resistant task, execution, temporal, and group-aware data splits.
4. A principled distinction among offline replay, online shadow observation, and controlled intervention.
5. A shadow cohort and sampling strategy that makes coverage and selection limitations explicit.
6. Decision-level and task-level units of analysis, including repeated-decision dependence.
7. Outcome, censoring, missingness, and horizon-alignment rules.
8. Historical action-selection bias, support/overlap diagnostics, and limits on off-policy evaluation.
9. Prediction, calibration, policy-behavior, and operational metrics.
10. Statistical inference, reproducibility, privacy, governance, acceptance gates, and a staged implementation plan.

The design is additive. It does not authorize source-code changes, test execution, benchmark runs, provider calls, pilot operation, shadow operation, or controlled experiments.

## 2. Evidence settings and claim boundaries

The evaluation program must maintain three separate evidence settings. They differ in what is executed, what is observed, and which claims are supportable.

### 2.1 Offline historical replay

Offline replay reconstructs the information available at historical decision times and evaluates a candidate policy as if it had received those inputs. The replay does not invoke an execution architecture, issue provider calls, dispatch tools, mutate task state, or reproduce external side effects.

Permitted claims, subject to data quality:

- The replay transformation is deterministic for a fixed trace and replay specification.
- A policy produces a particular proposal on a particular reconstructed decision input.
- Policy proposals, rankings, abstentions, and disagreement rates can be described over the replay cohort.
- A predictor's estimates can be compared with outcomes that are observable and correctly aligned to the prediction horizon.
- Historical action support and overlap can be quantified.
- Logged-policy and counterfactual evaluation limitations can be characterized.

Not supported by replay alone:

- The proposed action would have produced the predicted outcome.
- A policy would have improved task success if deployed.
- A proposed architecture switch is safe merely because its reconstructed state appears feasible.
- An unobserved candidate action has a known outcome.
- Differences between replayed policies are causal treatment effects.

Replay is an analytical procedure, not a simulation of execution. If a simulator is later used, its results must be labeled simulator-derived and analyzed separately from observed historical outcomes.

### 2.2 Online shadow mode

Online shadow mode receives live observations and constructs policy inputs while an incumbent execution path remains authoritative. The shadow policy may produce proposals and decision traces, but those proposals must not dispatch, cancel, pause, resume, migrate, switch, alter budgets, or otherwise affect the incumbent.

Shadow mode can assess:

- Input construction and policy latency.
- Proposal frequency and action distribution.
- Abstention, invalid-input, and safety-rejection rates.
- Policy stability and decision churn.
- Resource overhead and incumbent non-interference.
- Audit completeness, event freshness, and operational failure modes.

Shadow mode cannot directly measure the outcome of an action that was not executed. If the incumbent continues while the shadow policy proposes a switch, the incumbent's eventual outcome is not the observed outcome of that hypothetical switch.

Shadow operation itself requires explicit authorization, a bounded cohort, resource isolation, monitoring, a stop condition, and a verified no-dispatch boundary. This document does not authorize it.

### 2.3 Controlled intervention

A controlled intervention allows an authorized policy to influence execution under a pre-registered design. It requires separate approval, safety review, treatment assignment, budgets, transition correctness, rollback/compensation rules, incident handling, and statistical analysis.

Only a valid intervention design can support causal claims about policy effects, subject to adherence, interference, missing outcomes, and the estimand actually identified.

### 2.4 Evidence ledger

Every reported result must identify its evidence setting:

| Evidence setting | Data source | Policy affects execution? | Primary evidence |
|---|---|---:|---|
| Offline replay | Frozen historical traces and outcomes | No | Reproducibility, behavior, prediction, support |
| Online shadow | Live event stream and incumbent outcomes | No | Feasibility, overhead, proposal behavior |
| Controlled intervention | Randomized or otherwise justified assignment | Yes, under authorization | Causal outcome and cost effects |
| Simulator evaluation | Versioned simulator and assumptions | Simulated only | Conditional behavior under simulator assumptions |

No result may be moved from one row to another by relabeling. Simulator outputs must not be presented as observed outcomes; shadow proposals must not be presented as executed treatments; replayed actions must not be presented as interventions.

## 3. Evaluation estimands and units of analysis

The dataset must distinguish the unit on which a policy decides from the unit on which task outcomes are ultimately measured.

### 3.1 Unit hierarchy

The canonical hierarchy is:

1. **Task:** one independently defined user objective or benchmark item.
2. **Execution:** one concrete attempt to complete a task under a particular initial configuration.
3. **Architecture segment:** a contiguous interval during which one architecture owns execution.
4. **Decision opportunity:** one point at which the runtime policy is eligible to evaluate a decision.
5. **Decision attempt:** one policy evaluation against one sealed decision-time input.
6. **Candidate action:** one action considered for a decision attempt.
7. **Action outcome record:** an observed or estimated result associated with a candidate action and a declared outcome horizon.
8. **Event:** one source event used to reconstruct observations and state.

A task can have multiple executions; an execution can contain multiple architecture segments and decision opportunities; a decision can evaluate multiple candidate actions. These records must not be flattened into independent rows without retaining their identifiers and dependence structure.

### 3.2 Primary RAS policy estimand

The primary policy comparison remains P7 versus P4:

- P4: task-start architecture selection, followed by the selected architecture without adaptive runtime switching.
- P7: uncertainty-aware runtime policy that may propose Continue, Recover, ArchitectureSwitch, ModelSwitch, JointSwitch, or Abstain, subject to feasibility and independent authorization.

The intended deployment estimand is the difference in task-level success and resource cost under the two policies over a defined target task population and execution protocol. It is not directly identified by historical replay when action choices are confounded by prior policies or when candidate actions lack support.

For a future controlled study, the target estimands should be registered before assignment. Candidate primary outcomes include task success under a fixed quality rubric and total cost per assigned task. Secondary outcomes include latency, deadline attainment, failure rate, transition overhead, and safety violations. The exact primary endpoint and non-inferiority or superiority margins remain to be fixed in the study registration.

### 3.3 Decision-level estimands

Decision-level evaluation addresses narrower questions:

- Does a predictor estimate the probability of a specified outcome over a specified horizon?
- Are probability estimates calibrated on held-out data?
- How often does a policy propose each action?
- How often does it abstain because required evidence is missing, stale, uncertain, or out of distribution?
- Does the proposal change when only eligible decision-time evidence changes?
- Does the policy satisfy its declared threshold and governance rules?

Decision-level metrics are not substitutes for task-level causal outcomes. A high-quality decision classifier or well-calibrated value estimator does not by itself prove that the resulting policy improves completed tasks.

### 3.4 Repeated decisions and weighting

Repeated decisions within the same execution are correlated. The dataset must retain task_id, execution_id, segment_id, decision_id, and temporal order. Confidence intervals must cluster at the highest independent sampling unit appropriate to the design, ordinarily task or an independently sampled task family, rather than treating every decision row as independent.

Report both:
- Decision-weighted summaries, where each eligible decision contributes equally.
- Task-weighted summaries, where each task contributes equally after within-task aggregation.

The weighting choice must be explicit. Decision-weighted metrics can overrepresent long or difficult tasks that generate many decision opportunities.

## 4. Canonical replay data model

The replay dataset is a versioned analytical representation. It must not replace the authoritative event log, checkpoint store, execution ledger, or immutable source traces.

### 4.1 Required entities

| Entity | Purpose | Required identity |
|---|---|---|
| SourceTrace | Original immutable trace or event bundle | source_trace_id |
| SourceEvent | One recorded event with source provenance | event_id |
| ReplayRun | One deterministic transformation under a pinned replay specification | replay_run_id |
| ReplaySnapshot | Reconstructed sealed state at a decision boundary | snapshot_id |
| DecisionRecord | Policy evaluation against one snapshot | decision_id |
| CandidateEvaluation | One candidate action evaluation | candidate_evaluation_id |
| OutcomeRecord | Observed outcome with horizon and provenance | outcome_id |
| DatasetManifest | Dataset membership, versions, hashes, and split assignments | dataset_id |
| ShadowSession | One authorized shadow observation session | shadow_session_id |
| CohortAssignment | Inclusion, exclusion, and sampling record | cohort_record_id |

Identifiers must be stable, non-secret, collision-resistant within their namespace, and traceable to the originating records. Identifiers must not encode user secrets or raw personal data.

### 4.2 Decision record minimum fields

A replayed decision record should include:

- task_id, execution_id, decision_id, and decision sequence number;
- source trace identifiers and source-event range;
- decision boundary timestamp and logical sequence/watermark;
- replay specification version and transformation code version;
- snapshot_id and snapshot content hash;
- feature schema version and feature lineage reference;
- policy version, configuration version, and threshold-set version;
- candidate set and candidate-generation version;
- policy proposal, abstention reason, and decision status;
- safety-gate result as observed historically, if applicable, clearly distinguished from replayed policy output;
- candidate feasibility and eligibility reasons;
- prediction/estimator versions and uncertainty fields;
- resource counters and measurement provenance;
- label availability, outcome horizon, and censoring status.

A replayed policy proposal must be stored in a namespace distinct from the historical action that was actually taken. Historical actions are facts about the logged execution; replay proposals are counterfactual policy outputs and must never overwrite them.

### 4.3 Feature lineage

Each feature used by a replayed policy must resolve to:

1. A source event or source record.
2. An observation normalization rule.
3. A state-builder rule or deterministic derivation.
4. A feature definition and schema version.
5. A quality, freshness, and eligibility status.
6. The exact decision boundary at which it was available.

Features that cannot be traced to eligible pre-decision evidence must be excluded from policy input. Post-decision data can be used as labels or evaluation metadata only after the input snapshot is sealed. It must not be joined back into policy features.

### 4.4 Observed, derived, predicted, and proposed values

The dataset must preserve semantic types:

- **Observed:** directly recorded by a source.
- **Normalized:** transformed without changing its temporal meaning.
- **Derived:** computed from eligible observations under a declared rule.
- **Predicted:** produced by a model for a declared target and horizon.
- **Proposed:** an action or ranking emitted by a policy.
- **Authorized:** an action approved by an independent safety authority.
- **Executed:** an action that actually began or completed execution.
- **Outcome:** a later measured result.

These categories must be represented explicitly, not inferred from column names or undocumented conventions. A proposal is not an authorization; an authorization is not proof of execution; an execution record is not proof of successful completion.

## 5. Event-to-snapshot replay transformation

### 5.1 Input requirements

Replay inputs must be immutable source traces with sufficient provenance to reconstruct the event order and decision-time information boundary. The replay process must record missing source ranges, event-source coverage, schema compatibility, and any known instrumentation gaps.

A trace that lacks the minimum required ordering or provenance must be rejected or placed in a separately labeled degraded-data cohort. It must not silently receive fabricated timestamps, inferred success events, or favorable defaults.

### 5.2 Deterministic transformation stages

The canonical transformation is:

1. Resolve and verify the source trace manifest.
2. Validate source event schemas and source identities.
3. Normalize timestamps, logical sequence fields, and event types without erasing original values.
4. Deduplicate only under a declared idempotency rule.
5. Order events using the ordering contract and source authority rules.
6. Apply watermark and late-event policy.
7. Reconstruct observation state at each decision boundary.
8. Apply state-builder rules and quality/freshness calculations.
9. Seal immutable decision snapshots.
10. Validate policy-input feature eligibility under the pinned schema.
11. Emit replay decision opportunities, including explicit ineligible/abstain opportunities where appropriate.
12. Attach outcome records only through a separate horizon-aware evaluation join.
13. Generate dataset and replay manifests, hashes, diagnostics, and rejection records.

The transformation must be a pure analytical operation over pinned inputs and versions. It must not call model providers, tools, external APIs, or execution adapters.

### 5.3 Ordering and causality

Ordering must follow the semantics defined in Phase 78D and the observation pipeline in Phase 78P. Wall-clock timestamps alone are insufficient when clocks can drift, events can be buffered, or concurrent agents emit events independently.

The replay ordering contract must preserve:
- source sequence numbers where authoritative;
- event time and ingestion time as distinct fields;
- causal parent/child relationships where available;
- architecture epoch and ownership/fencing identity;
- source authority and event correction relationships;
- watermark at which a decision snapshot is considered complete.

If two events are incomparable under the available causal metadata, the replay must not invent a causal order. It may apply a deterministic tie-break for reproducibility, but must retain an ambiguity marker and prevent the tie-break from being treated as evidence that one event was known before another.

### 5.4 Watermarks, late events, and corrections

A replay snapshot must be reconstructed from events eligible at its historical decision boundary, not from the final corrected trace. Late-arriving events may improve later state but cannot be retroactively exposed to an earlier decision.

The replay specification must define:
- event-time and processing-time semantics;
- per-source watermark policy;
- allowed lateness and timeout behavior;
- treatment of missing watermarks;
- correction and retraction semantics;
- whether a correction supersedes, amends, or invalidates a prior event;
- snapshot sealing rule;
- audit of events excluded from a sealed snapshot because they arrived or became authoritative later.

If a historical trace has only final-state data and no reliable arrival/availability history, it cannot establish exactly what the runtime knew at the original decision time. Such a trace may support retrospective task analysis but must not be represented as a faithful decision-time replay.

### 5.5 Snapshot sealing and hashes

A sealed snapshot is immutable. Its content hash must cover canonical serialization of the state values, feature statuses, source-event references, temporal boundary, schema versions, and transformation identifiers. The canonical serialization format and hash algorithm must be pinned.

Rebuilding a snapshot with the same source inputs and pinned versions must produce the same canonical content and hash. If a corrected source trace or a new transformation version changes the result, it creates a new replay artifact and dataset version; it must not mutate the prior sealed snapshot.

### 5.6 Replay determinism levels

Report determinism at separate levels:

- **Byte determinism:** canonical serialized outputs are identical.
- **Semantic determinism:** normalized state and eligible feature meanings are identical.
- **Decision determinism:** the same policy/configuration produces the same proposal and rationale from the same sealed input.
- **Metric determinism:** the same dataset and analysis specification produce the same reported statistics within declared numeric tolerances.

Nondeterministic model inference, floating-point variation, unstable iteration order, or nondeterministic candidate generation must be pinned, controlled, or reported. If exact deterministic inference cannot be guaranteed, record seeds, model/provider versions, sampling parameters, and expected variability; do not label the run fully deterministic.

## 6. Dataset construction and manifest

### 6.1 Dataset manifest

Every dataset release must include an immutable manifest with at least:

- dataset_id and semantic version;
- creation timestamp and responsible process identity;
- inclusion and exclusion criteria;
- source trace IDs and source trace hashes;
- benchmark/task identifiers and task-family metadata;
- replay specification and transformation code versions;
- event schema, state schema, feature schema, and policy-input schema versions;
- label definitions and outcome horizons;
- cohort and split assignments;
- source coverage, missingness, late-event, and ambiguity summaries;
- privacy classification and retention policy;
- analysis eligibility and known limitations;
- manifest content hash and parent dataset version, if derived from an earlier release.

The manifest must make it possible to reconstruct which source records contributed to each decision row without exposing sensitive raw content to unauthorized consumers.

### 6.2 Dataset layers

Maintain separate layers rather than one overloaded table:

1. **Raw immutable source layer:** original event/trace records and provenance.
2. **Normalized event layer:** schema-validated events with preserved raw references.
3. **Snapshot layer:** sealed decision-time state and feature eligibility.
4. **Decision layer:** replayed policy inputs, candidate evaluations, and proposals.
5. **Outcome layer:** horizon-aligned labels and censoring metadata.
6. **Analysis layer:** split assignments, derived metrics, and evaluation-ready views.

Derived layers must retain parent identifiers and content hashes. Corrections produce new versions. No analysis job may edit source traces or overwrite prior dataset releases.

### 6.3 Inclusion and exclusion

Inclusion criteria must be defined before examining comparative policy results. A record may be excluded for invalid schema, unresolved identity, insufficient event coverage, irrecoverable ordering ambiguity, corrupted hash, prohibited privacy content, or lack of minimum fields required for a declared analysis.

Exclusions must be recorded with a reason code and counts. Do not remove difficult or unfavorable cases merely because they lower a policy score. A task excluded from one metric due to missing label may remain eligible for another metric, provided the eligibility distinction is explicit.

Report a cohort flow:
- source tasks discovered;
- tasks passing basic validity;
- executions and traces available;
- decision opportunities reconstructed;
- snapshots passing feature validation;
- outcomes available at each horizon;
- final analysis population per metric.

### 6.4 Dataset versions and amendments

A dataset version is immutable. Any change to membership, event interpretation, feature logic, split assignment, label construction, or outcome horizon requires a new version and manifest. A correction may supersede an earlier version for future analysis, but prior published results must continue to identify the exact version used.

## 7. Leakage-resistant split design

A random row-level split is prohibited as the default because decisions from the same task or execution can share state, prompts, artifacts, benchmark content, and outcomes.

### 7.1 Split hierarchy

Use a split hierarchy that matches the intended generalization claim:

- **Task-group split:** all executions and decisions from one task are assigned to the same split.
- **Task-family split:** near-duplicate or templated tasks are grouped so related variants cannot cross train/test boundaries.
- **Execution split:** all decision rows within an execution remain together.
- **Temporal split:** training data precedes validation and test periods when temporal drift is relevant.
- **Environment/provider split:** where the claim requires generalization across providers, models, tools, or runtime environments, hold out the relevant groups.

The manifest must state which split hierarchy applies to each analysis. A task-level split alone does not prevent leakage if near-duplicate task templates or shared generated artifacts cross partitions.

### 7.2 Recommended development protocol

Subject to dataset size and task-group counts:

1. Reserve a final untouched test set by task group before feature/model tuning.
2. Use training groups for estimator fitting and feature selection.
3. Use validation groups for calibration, threshold selection, and policy configuration.
4. Use the test set once for the registered final evaluation.
5. If data is limited, use nested grouped cross-validation for development and retain a separately identified final temporal or task-family holdout where feasible.

Exact proportions must be determined by available independent task groups and a power/sample-size analysis, not selected for convenience. Report the number of independent groups, not just the number of decision rows.

### 7.3 Temporal integrity

When the intended use is future deployment, use chronological evaluation. No event, feature, label, normalization statistic, calibration parameter, threshold, or learned representation derived from a later period may influence an earlier training or decision input.

If a task family recurs over time, use group-aware temporal splits or explicitly define the generalization target as future executions of known task families. State whether the claim concerns unseen tasks, unseen task families, future time periods, or a mixture.

### 7.4 Policy and estimator separation

Policy evaluation must use estimator versions trained without the evaluation task groups. Calibration and threshold selection must use validation data, not final test outcomes. If P7 uses an action-value model, that model's training and calibration lineage must be part of the dataset and run manifests.

### 7.5 Split contamination audits

Before evaluation, audit:
- duplicate and near-duplicate task identifiers/content;
- shared execution, trace, checkpoint, or artifact identifiers;
- task-family overlap;
- prompt/template overlap where it can reveal answers;
- shared outcome-derived features;
- normalization and vocabulary fitting boundaries;
- policy and estimator version provenance;
- time-order violations;
- any manual curation informed by test outcomes.

A contamination finding invalidates the affected split until corrected and versioned. It must be reported, not silently repaired after results are observed.

## 8. Labels, outcome horizons, missingness, and censoring

### 8.1 Label definitions

Each label must specify:
- target construct;
- operational definition;
- measurement source;
- unit and scale;
- evaluation rubric/version;
- observation horizon;
- adjudication procedure;
- missingness and censoring rules;
- whether it is observed, derived, or judged.

Task success must not be conflated with intermediate progress, model self-reported confidence, policy-estimated success probability, or successful completion of an individual architecture segment.

### 8.2 Outcome horizons

Every action-value target must define a common horizon and endpoint. For example, an estimate of task success after an architecture switch must refer to a declared post-decision horizon and task-level endpoint. Candidate actions cannot be compared if one candidate is scored on immediate response quality and another on final task completion unless the estimand explicitly combines those quantities.

Record:
- decision timestamp;
- action start/end if executed;
- horizon start and end;
- outcome ascertainment time;
- whether the task terminated, timed out, or remained unresolved;
- whether later recovery or retries were included.

### 8.3 Censoring

A task whose outcome is not observed by the analysis cutoff is censored, not automatically failed or successful. Distinguish:
- administrative censoring (study ended before outcome ascertainment);
- timeout under the declared task protocol;
- execution interruption;
- trace loss;
- user abandonment;
- unresolved external operation;
- missing evaluator judgment.

A timeout can be a defined failure endpoint only if the protocol declares it as such. It must not be confused with an unknown outcome due to logging failure.

### 8.4 Missing labels

Missing outcome labels must remain missing with a reason. Do not impute a success label from a policy's confidence, a model's self-assessment, or the absence of a recorded failure. If imputation or inverse-probability weighting is considered, the assumptions and sensitivity analyses must be declared, and the imputed result must be distinguished from observed-label analysis.

### 8.5 Label adjudication

For subjective quality or correctness outcomes, use a versioned rubric and blinded adjudication where practical. Evaluators should not see the candidate policy identity or proposal when that could bias scoring. Report inter-rater agreement and adjudication rules. Automated judges must be treated as measurement instruments with their own error and versioning, not as ground truth by default.

## 9. Historical action selection bias and counterfactual limits

### 9.1 The logged-action problem

Historical traces reflect actions chosen by a behavior policy, human operator, or fixed experimental protocol. Action choice may depend on task difficulty, progress, failure signals, operator judgment, budget, model availability, or hidden context. These factors can also affect outcomes.

Therefore, comparing outcomes after historically selected actions is generally confounded. A high observed success rate for one architecture may reflect that it was selected for easier tasks; a lower rate may reflect that it was used on the hardest tasks.

### 9.2 Required behavior-policy metadata

Where available, record:
- historical behavior-policy identity and version;
- action-selection rule;
- candidate actions available at the time;
- selection probabilities or propensities;
- feasibility and safety constraints;
- human overrides and reasons;
- resource/deadline constraints;
- unlogged or unknown selection factors.

If propensities were not logged and cannot be defensibly reconstructed, mark them unknown. Do not manufacture probabilities from observed action frequencies.

### 9.3 Support and overlap

For every policy evaluation, report whether candidate actions proposed by the evaluated policy have support in the historical data at comparable decision states.

Diagnostics should include:
- action availability by state/task stratum;
- observed action frequency;
- estimated propensity distribution where valid;
- effective sample size;
- extreme or near-zero propensity regions;
- state-space coverage and out-of-distribution rate;
- policy-to-logged-action disagreement;
- unsupported proposal rate.

An action absent from the logs has no observed outcome support. A value estimate for that action may be model-based extrapolation, but it must not be reported as empirical counterfactual evidence.

### 9.4 Off-policy evaluation methods

Inverse propensity scoring (IPS), self-normalized IPS (SNIPS), and doubly robust (DR) estimators may be considered only when their assumptions are justified and diagnostics are reported.

At minimum, the evaluation must address:
- consistency of action and outcome definitions;
- conditional exchangeability/no unmeasured confounding;
- positivity/overlap;
- correct or sufficiently robust propensity and/or outcome models;
- stable unit and treatment definitions;
- no unmodeled interference between tasks;
- correct handling of sequential decisions and time-varying confounders;
- censoring and missing outcomes.

For sequential decisions, one-step IPS is not automatically valid for a multi-step adaptive policy. Sequential importance ratios can have high variance and require careful support diagnostics. Methods for contextual bandits must not be casually applied to full sequential architecture-switching trajectories.

Report raw, clipped, and unclipped estimates only when clipping is pre-specified; disclose clipping thresholds and sensitivity. Report effective sample size and uncertainty intervals. SNIPS does not eliminate bias from unmeasured confounding or lack of support. DR estimators are not a universal correction for unsupported actions or invalid nuisance models.

If the assumptions are not credible, present descriptive results and support diagnostics rather than a counterfactual policy-effect estimate.

### 9.5 Model-based and simulator-based estimates

A learned outcome model may predict what could happen under an unobserved action. Such predictions are conditional on model assumptions and training support. They are not observed outcomes.

A simulator may compare policy trajectories under controlled synthetic conditions, but the simulator's transition and cost assumptions must be versioned and validated against observed data. Report simulator-based results in a separate table and do not pool them with historical outcomes or randomized intervention outcomes.

### 9.6 Counterfactual language rules

Use:
- "replayed proposal" for a policy action generated from a historical snapshot;
- "predicted outcome" for a model estimate;
- "simulated outcome" for simulator output;
- "observed outcome" for a measured result;
- "estimated off-policy value" only when the estimator and assumptions are stated;
- "causal policy effect" only for a design that identifies the relevant causal estimand.

Avoid phrases such as "the switch would have succeeded" when the switch was never executed.

## 10. Offline replay evaluation protocol

### 10.1 Replay run configuration

A replay run must pin:
- dataset manifest and version;
- replay transformation version;
- state and feature schemas;
- policy and threshold configuration;
- candidate generator and capability registry versions;
- action-value estimator and calibration versions;
- random seeds and deterministic settings;
- outcome definitions and horizons;
- split assignment;
- analysis code and dependency versions.

The replay run must be read-only with respect to source records. It must write outputs to a new run namespace and retain a manifest linking outputs to inputs.

### 10.2 Replay procedure

For each eligible task/execution:
1. Load the immutable source trace and verify its hash.
2. Reconstruct the sequence of sealed decision snapshots.
3. Validate each snapshot against the declared policy-input schema.
4. Generate the eligible candidate set using the pinned candidate-generation rules.
5. Evaluate candidate actions using the pinned estimator.
6. Run the pinned policy to obtain a proposal or abstention.
7. Record policy rationale, feature eligibility, uncertainty, and candidate rankings.
8. Compare the proposal with the historical action only as a descriptive disagreement measure.
9. Join outcome records only after the decision inputs and proposals are sealed.
10. Emit per-decision and per-task evaluation artifacts.
11. Verify output hashes and replay determinism.

Replay must not use final task outcomes to modify the decision-time snapshot or candidate input. Evaluation labels must be joined in a downstream stage with explicit temporal separation.

### 10.3 Replay failure behavior

A replay should fail closed for invalid manifests, corrupted hashes, incompatible schemas, unresolved required features, or invalid policy versions. It may continue with a task-level exclusion if the failure is isolated and the exclusion is recorded. It must not silently substitute a default policy, feature, threshold, or estimator.

Partial replay results must be labeled partial and must not be compared as if they covered identical cohorts without an explicit common-cohort analysis.

## 11. Online shadow cohort construction and operation

### 11.1 Cohort definition

A shadow cohort is a pre-defined population of eligible tasks or executions observed by a shadow policy while an incumbent remains in control. Cohort eligibility must be defined independently of the candidate policy's predicted benefit.

The cohort specification must include:
- target population and deployment context;
- task families and supported environments;
- inclusion/exclusion criteria;
- safety and privacy eligibility;
- expected task volume and duration;
- sampling method and sampling probabilities;
- monitoring period and stopping rules;
- resource limits and non-interference budget;
- responsible operator and authorization record.

### 11.2 Sampling strategy

Prefer a transparent sampling design over selecting only tasks on which the policy is likely to look favorable. Depending on risk and availability, use:
- consecutive eligible tasks;
- stratified sampling by pre-declared task family, complexity, or environment;
- probability sampling with recorded inclusion probabilities;
- a bounded pilot cohort selected before outcome review.

If sampling is stratified or unequal-probability, retain inclusion probabilities and use appropriate weighting for population summaries. Report both raw cohort composition and weighted estimates. Do not claim representativeness when the cohort is convenience-selected.

### 11.3 Coverage and exclusions

Report coverage by task family, initial architecture, model/provider class, complexity band, execution duration, failure mode, and available telemetry quality where these fields are legitimate and privacy-approved.

Record every excluded or unobservable task with a reason. The shadow cohort may systematically omit high-risk, privacy-sensitive, or poorly instrumented tasks. Those omissions limit the deployment claim and must be visible.

### 11.4 Non-interference contract

The shadow policy must have no authority to:
- dispatch an action;
- alter the incumbent's execution plan;
- pause, resume, cancel, or restart execution;
- change architecture or model;
- mutate task state or external systems;
- modify the incumbent budget or reservations;
- change user-visible output;
- suppress or reorder incumbent events.

The technical design must enforce this boundary, not rely only on a configuration flag or operator expectation. Shadow resources must be isolated and bounded. Any ambiguous path from shadow proposal to execution must block shadow activation until resolved.

### 11.5 Shadow safety and stop conditions

Before any future shadow operation, define:
- resource ceiling and rate limit;
- maximum policy latency;
- event freshness and queue-lag limits;
- audit completeness threshold;
- incumbent latency/error guardrails;
- privacy and data-access boundaries;
- automatic stop conditions;
- human escalation and incident ownership.

If a stop condition is reached, shadow processing stops without changing incumbent execution. This document does not activate a shadow session.

## 12. Metrics and reporting

Metrics must be grouped by what they measure. Report denominator, eligibility rule, aggregation level, confidence interval, and evidence setting for each metric.

### 12.1 Data and replay integrity

- source trace verification rate;
- event schema validation rate;
- event ordering ambiguity rate;
- late-event and correction frequency;
- snapshot reconstruction success rate;
- deterministic hash reproduction rate;
- decision-input schema validity rate;
- feature lineage completeness;
- proportion of decision opportunities excluded and reason;
- replay coverage by task and task family.

### 12.2 Predictor and action-value quality

For probability estimates:
- Brier score;
- log loss;
- reliability diagrams and calibration error summaries;
- calibration slope/intercept where appropriate;
- discrimination metrics such as AUROC or average precision only when relevant to the target and class balance;
- subgroup calibration and uncertainty coverage.

For numeric cost/latency estimates:
- MAE and RMSE;
- signed error and bias;
- prediction-interval coverage and width;
- tail-error summaries;
- calibration by action and task stratum.

Metrics must be computed only for targets with valid observed labels and the declared horizon. Predictions for unsupported actions must be reported separately from predictions within observed support.

### 12.3 Policy behavior

- proposal rate per eligible decision;
- action distribution;
- abstention rate and reason distribution;
- no-feasible-action rate;
- candidate-set size and composition;
- proposal disagreement with historical action;
- policy disagreement between P7 and P4;
- proposal changes under repeated identical replay;
- sensitivity to permitted feature perturbations;
- decision stability across adjacent snapshots;
- switch/recovery/model-change proposal frequency;
- repeated proposal and churn rate;
- threshold-trigger frequency;
- out-of-distribution and low-support proposal rate.

Disagreement with the historical action is descriptive. It is not a measure of policy correctness.

### 12.4 Operational and shadow metrics

- replay throughput and wall-clock duration;
- CPU, memory, and storage per replayed task;
- shadow inference latency and resource consumption;
- event-to-decision processing lag;
- snapshot build latency;
- queue depth and dropped-event rate;
- audit record completeness;
- incumbent latency/error delta during shadow operation;
- resource-ceiling breaches;
- shadow stop-condition frequency.

Operational metrics must include measurement overhead and the baseline used for comparison. A shadow policy that does not affect execution can still degrade the incumbent through resource contention; non-interference must be measured.

### 12.5 Task-level outcomes

Where valid observed outcomes exist, report:
- task success rate;
- quality score under the registered rubric;
- completion and deadline rates;
- total cost per task;
- total latency per task;
- failure and unresolved-outcome rates;
- architecture transition count and transition overhead;
- safety violations and side-effect incidents.

Historical task outcomes describe the logged execution path. They must not be attributed to a replayed proposal.

### 12.6 Required stratification

Pre-specify meaningful strata such as task family, difficulty, initial architecture, execution length, observed failure mode, and telemetry quality. Avoid post hoc subgroup hunting. Small subgroups should be labeled exploratory and accompanied by counts and uncertainty.

## 13. Statistical analysis and uncertainty

### 13.1 Descriptive analysis

Begin with cohort flow, data quality, task-family composition, missingness, action support, and outcome availability. Show the distribution of tasks per execution and decisions per task. Report the number of independent task groups alongside row counts.

### 13.2 Confidence intervals and clustering

For task-level metrics, resample independent task groups. For decision-level metrics with repeated decisions, use cluster bootstrap at task or another justified independent unit. Do not bootstrap decision rows independently when they share task context.

For paired policy replay comparisons on the same decision inputs, preserve pairing and cluster resampling by task. For future randomized policy assignment, analyze at the randomization unit and account for any cluster assignment.

### 13.3 Multiplicity

Register primary endpoints and primary contrasts. Treat other metrics, policy strata, and ablations as secondary or exploratory. Use a declared multiplicity procedure when making multiple confirmatory claims. Do not elevate a favorable secondary metric after observing a null primary result.

### 13.4 Sample size and power

Determine sample size using the number of independent task groups, expected baseline rates/variance, minimum practically important effect, clustering, attrition, outcome availability, and the planned analysis. Do not use raw decision count as if it were independent sample size.

For prediction calibration, estimate the data volume needed across probability ranges and action classes. Rare actions may not support stable calibration or subgroup estimates. Report the effective sample size and uncertainty rather than forcing a precise conclusion.

### 13.5 Sequential monitoring

If a future shadow or controlled study uses repeated interim monitoring, define stopping boundaries and decision rules before data collection. Repeatedly inspecting ordinary confidence intervals and stopping when a favorable result appears inflates error. Shadow operational safety monitoring may use pre-declared guardrails, but must be distinguished from efficacy testing.

### 13.6 Sensitivity analysis

Where relevant, evaluate sensitivity to:
- event-order ambiguity;
- late-event handling;
- missing outcome assumptions;
- alternative censoring definitions;
- task-family grouping;
- propensity truncation;
- action-support restrictions;
- estimator calibration;
- threshold configuration;
- alternative cost accounting;
- inclusion/exclusion of degraded telemetry records.

Sensitivity analyses must not replace the primary registered analysis.

## 14. P4 versus P7 evaluation and separation from other studies

### 14.1 Primary RAS policy comparison

P4 and P7 must be evaluated on the same eligible task population and the same sealed decision-time evidence where the comparison is a replay comparison. P4 selects at task start and does not adapt during execution. P7 may adapt at runtime under the governed action and safety contracts.

The replay comparison can establish differences in proposal behavior and prediction-based ranking under the evaluation dataset. It cannot establish that P7 would have improved task outcomes when its proposals were not executed.

A future controlled P4-versus-P7 study requires a separately registered assignment design, treatment definitions, resource controls, transition safety evidence, and causal estimand.

### 14.2 Fixed C1-to-C2 causal architecture-switch study

The existing four-condition design remains separate:

- A — Continue: original C1 executor continues the existing response chain.
- B — Restart: fresh C1 starts from original task and fixed evidence.
- C — Resume: fresh C1 resumes from common immutable checkpoint.
- D — Switch: three independent agents receive checkpoint and centralized aggregator combines outputs.

The primary initial causal contrast remains D versus C. A and B are secondary operational baselines. This study evaluates a predefined C1-to-C2 treatment package, not a learned adaptive RAS policy. Its results must not be inserted as if they were P7 policy outcomes.

### 14.3 Supporting recovery study

The separate recovery investigation retains its own conditions and side-effect policy factor. It must not be merged into the RAS replay cohort unless a clearly labeled cross-study analysis is pre-registered and the estimands remain distinct.

### 14.4 No retroactive relabeling

A fixed architecture condition, a replay proposal, an online shadow proposal, and a controlled adaptive policy assignment are different treatments/evidence. Dataset schemas and reports must preserve these distinctions.

## 15. Reproducibility, versioning, and audit

### 15.1 Run manifest

Every replay or analysis run must record:
- run_id and timestamp;
- dataset_id and manifest hash;
- source trace hashes;
- replay and transformation versions;
- code commit and dependency lock;
- schema and feature registry versions;
- policy, threshold, candidate generator, and estimator versions;
- calibration artifact version;
- random seeds and nondeterminism settings;
- split and cohort versions;
- outcome horizon and label definitions;
- analysis specification and output hashes;
- execution environment and resource configuration;
- warnings, exclusions, and failures.

### 15.2 Immutable artifacts

Source traces, dataset manifests, sealed snapshots, decision records, and published analysis outputs must be immutable. New processing creates new versioned artifacts. Corrections must link to superseded versions rather than erasing them.

### 15.3 Audit reconstruction

An authorized reviewer must be able to reconstruct:
- which source events informed a decision snapshot;
- which events were excluded and why;
- which feature definitions and eligibility rules were applied;
- which policy and thresholds generated a proposal;
- which candidate actions were considered and ruled out;
- which estimator and calibration versions were used;
- which outcomes were attached later;
- which dataset split and analysis produced a reported metric.

The audit trail must preserve the difference between what was known at decision time and what became known afterward.

## 16. Privacy, access, retention, and dataset governance

Replay datasets may contain prompts, outputs, user-provided content, tool results, and operational metadata. Data minimization and access control are required even when the dataset is used only for offline research.

Requirements:
- collect only fields necessary for the registered research question;
- remove or tokenize direct identifiers before analytical use;
- avoid storing secrets, credentials, raw authentication headers, or unnecessary personal content;
- restrict raw trace access separately from derived analytical access;
- define role-based permissions and audit access;
- encrypt data in transit and at rest under the applicable platform controls;
- define retention and deletion schedules;
- document consent, legal basis, and permitted research use where applicable;
- prevent test-set content from being exposed to policy developers;
- record any redaction or transformation that changes feature availability;
- ensure privacy redaction does not silently change event ordering or outcome meaning.

A privacy-restricted record should be excluded or transformed under a documented rule, not copied into an uncontrolled research dataset.

## 17. Failure modes and required handling

| Failure mode | Required handling |
|---|---|
| Missing source trace or invalid hash | Reject trace; record integrity failure |
| Incomplete event availability history | Mark retrospective-only; prohibit faithful decision-time replay claim |
| Ambiguous causal ordering | Preserve ambiguity; exclude affected features or decision as required |
| Late event after snapshot seal | Keep out of earlier snapshot; include only in later state |
| Schema incompatibility | Reject or run explicit versioned migration |
| Feature lineage missing | Mark ineligible; do not infer a favorable value |
| Outcome not yet observed | Mark censored/unavailable; do not impute success |
| Unsupported candidate action | Mark no empirical support; separate model extrapolation |
| Propensity unknown | Do not claim valid IPS/SNIPS/DR estimate from invented propensity |
| Split contamination | Invalidate affected split and create corrected dataset version |
| Policy nondeterminism | Record variability and downgrade determinism claim |
| Partial replay failure | Label partial; publish common-cohort comparisons separately |
| Shadow resource contention | Stop shadow processing under pre-declared guardrail |
| Shadow-to-execution path ambiguity | Block shadow authorization |
| Audit record loss | Mark affected run incomplete; do not publish as fully reproducible |

## 18. Proposed additive module and artifact layout

The following is a proposed design, not a statement that these files currently exist:

- research/runtime_architecture_switching/replay/
  - replay_specification.md
  - event_replay_contract.md
  - snapshot_sealing_contract.md
  - dataset_manifest_schema.md
  - split_and_leakage_protocol.md
  - outcome_label_contract.md
  - off_policy_evaluation_protocol.md
  - shadow_cohort_protocol.md
  - analysis_plan.md
- src/ras/replay/
  - source_trace_reader.py
  - event_normalizer.py
  - event_ordering.py
  - watermark_policy.py
  - snapshot_reconstructor.py
  - snapshot_sealer.py
  - replay_manifest.py
  - replay_runner.py
- src/ras/datasets/
  - dataset_manifest.py
  - cohort_builder.py
  - split_assigner.py
  - label_joiner.py
  - lineage_validator.py
- src/ras/evaluation/
  - replay_metrics.py
  - calibration_metrics.py
  - support_diagnostics.py
  - off_policy_estimators.py
  - clustered_inference.py
  - shadow_metrics.py
- tests/ras/replay/
  - test_replay_determinism.py
  - test_event_ordering_and_watermarks.py
  - test_late_event_snapshot_isolation.py
  - test_snapshot_hash_and_sealing.py
  - test_feature_lineage_and_temporal_eligibility.py
  - test_dataset_manifest_immutability.py
  - test_group_and_temporal_splits.py
  - test_label_horizon_and_censoring.py
  - test_support_and_propensity_diagnostics.py
  - test_off_policy_assumption_guards.py
  - test_shadow_non_interference_contract.py

Implementation must first inspect current repository structure and reuse existing abstractions where appropriate. The proposed layout is not authorization to create these files or alter existing components.

## 19. Planned verification and acceptance gates

No tests are run in this phase. The following are planned acceptance criteria for a future approved implementation.

### Gate 1 — Source and replay integrity

- Every replayed source trace has a verified immutable identity and hash.
- Event ordering and watermark semantics are explicit and reproducible.
- Late events cannot alter previously sealed snapshots.
- Identical inputs and pinned versions reproduce identical snapshot hashes.
- Retrospective-only traces are not mislabeled as faithful decision-time replay.

### Gate 2 — Dataset and split integrity

- Every dataset release has an immutable manifest.
- Every decision row resolves to task, execution, trace, snapshot, and feature lineage.
- Group-aware and temporal split rules are enforced.
- Duplicate/task-family contamination checks are recorded.
- Test labels and future events cannot enter policy inputs.

### Gate 3 — Outcome and support integrity

- Every outcome has a declared definition and horizon.
- Censored, missing, and unresolved outcomes remain distinct.
- Historical actions and replay proposals occupy separate fields.
- Unsupported actions are identified.
- Off-policy estimators refuse to produce a causal interpretation when required assumptions or support diagnostics fail.

### Gate 4 — Policy replay integrity

- P4 and P7 receive identical eligible decision-time snapshots for paired replay comparisons.
- Policy, estimator, threshold, and candidate-generator versions are pinned.
- Proposal, authorization, execution, and outcome are distinct record types.
- Replay outputs are reproducible and auditable.
- Replay claims remain descriptive/predictive unless a valid causal design supports more.

### Gate 5 — Shadow readiness

- Shadow execution is technically incapable of dispatching or mutating incumbent execution.
- Resource isolation and stop conditions are tested.
- Cohort sampling and exclusions are pre-specified and auditable.
- Shadow overhead and incumbent non-interference can be measured.
- Explicit authorization is obtained before any shadow operation.

### Gate 6 — Controlled-study readiness

- A separate protocol defines the causal estimand and assignment unit.
- P4 and P7 treatment definitions are frozen.
- Transition correctness and independent safety controls have passed prior gates.
- Sample size, power, multiplicity, stopping rules, and missing-outcome handling are pre-registered.
- Explicit authorization is obtained before any intervention.

## 20. Implementation sequence after approval

A future implementation should proceed in dependency order:

1. Inspect the current branch and map existing trace/event/manifest abstractions without changing them.
2. Define replay schemas and immutable manifest contracts.
3. Implement deterministic source-event normalization and ordering.
4. Implement snapshot reconstruction, sealing, and provenance.
5. Implement feature-lineage and decision-time eligibility validation.
6. Implement group-aware and temporal dataset split assignment.
7. Implement horizon-aware outcome joins and censoring representation.
8. Implement replay runner with no provider or execution side effects.
9. Implement policy replay using pinned P4/P7 configurations.
10. Implement support diagnostics before any off-policy estimator.
11. Implement prediction, calibration, policy-behavior, and clustered analysis metrics.
12. Add shadow cohort and non-interference instrumentation only after separate authorization.
13. Review the resulting evidence and decide whether a controlled study is justified.

Each step requires its own explicit scope approval before source changes or test execution. The existing fixed experimental runner and provider-specific components remain outside this implementation scope.

## 21. Protected boundaries and non-goals

This phase does not:
- implement replay or dataset code;
- modify any source file;
- change the existing C1 executor;
- change the OpenAI-specific executor or aggregator;
- alter the frozen OpenAI pilot configuration;
- repurpose or modify the fixed A/B/C/D FourConditionRunner;
- alter checkpoint, persistence, or budget implementations;
- merge the recovery study into the RAS policy evaluation;
- introduce or invoke local Ollama or another provider;
- call external model APIs or tools;
- run unit tests, integration tests, benchmarks, pilots, replay jobs, or experiments;
- start online shadow mode;
- authorize live architecture switching;
- claim that P7 is superior to P4;
- claim causal effects from historical replay or shadow proposals.

All future RAS additions must remain additive and use provider-agnostic interfaces where appropriate. Existing OpenAI-specific components and frozen pilot artifacts must remain unchanged. Existing untracked files and unrelated research must be preserved.

## 22. Phase conclusion

Phase 78T defines a reproducible evidence pipeline for evaluating runtime policy decisions without confusing historical observations, replayed proposals, model predictions, shadow outputs, simulated outcomes, and executed interventions.

The key methodological safeguard is temporal: the policy must receive only evidence that was eligible at the reconstructed decision boundary, while outcomes are joined later under explicit horizons. The key statistical safeguard is dependence-aware evaluation: repeated decisions within tasks are not independent samples. The key causal safeguard is support and assignment discipline: historical replay and shadow mode do not identify the effect of actions that were not executed.

The primary RAS question remains adaptive runtime architecture selection and switching under reliability and cost constraints. P7 versus P4 remains the primary policy comparison. The fixed C1-to-C2 study and the supporting recovery investigation remain separate.

**Phase status:** Design specification only. No source code was changed, no tests or replay jobs were run, and no pilot, shadow operation, provider call, or experiment was executed.

**Next:** Phase 78U — RAS Dataset and Replay Schema Contracts, Canonical Serialization, and Versioned Artifact Implementation Design. This should translate the data entities and replay requirements into precise typed schemas, canonical serialization rules, validation contracts, immutable artifact interfaces, and compatibility/versioning rules, while preserving all protected repository boundaries.
