# Phase 78Q — RAS Policy Input Contract, Feature Eligibility, and Decision-Time State Validation

**Status:** Design specification complete; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Depends on:** Phases 78A–78P, especially 78G (decision policy), 78I (control loop), 78J (evaluation), 78O (A1/A2 interoperability), and 78P (observation/state pipeline)  
**Scope:** The policy-facing contract between a sealed runtime snapshot and one reproducible decision attempt  
**Protected systems:** Existing C1 implementation, OpenAI-specific executor and aggregator, frozen OpenAI pilot configuration, fixed A/B/C/D FourConditionRunner, checkpoint and budget implementations, supporting recovery study, untracked files, and unrelated research

## 1. Purpose and research alignment

Phase 78Q defines the boundary at which a runtime state snapshot becomes an input to an adaptive Runtime Architecture Switching (RAS) policy. Phase 78P defines how events become observations and immutable snapshots. Phase 78G defines candidate actions, feasibility, action-value estimation, and policy families. This phase specifies how the policy receives a snapshot, determines which features are eligible for a particular decision, handles unavailable or degraded evidence, validates decision-time invariants, and records the exact information used.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

The policy input contract is a core reliability boundary for that question. A policy cannot make a defensible comparison if it receives stale ownership information, silently substitutes missing values, mixes estimates with measurements, or observes post-decision outcomes. Equally, overly strict feature rejection can make adaptation unavailable. The contract therefore distinguishes (a) whether a snapshot is structurally valid, (b) whether a particular feature is eligible for a particular purpose, and (c) whether a candidate action satisfies its independent feasibility and safety requirements.

This phase supports the primary adaptive RAS study. It does not replace the central research question with a feature-engineering or monitoring-only study. The fixed C1-to-C2 four-condition causal study and the supporting partial-execution recovery investigation remain distinct.

### 1.1 Objectives

1. Define a versioned, typed policy input envelope referencing one sealed snapshot.
2. Define decision-time validation and snapshot freshness requirements.
3. Define feature descriptors and purpose-specific eligibility rules.
4. Distinguish required, optional, conditionally required, diagnostic, and prohibited features.
5. Specify how missing, stale, conflicted, invalid, estimated, and incomparable values affect policy evaluation.
6. Prevent future information, evaluator labels, and post-decision events from leaking into online decisions.
7. Define safe feature transformation, normalization, missingness representation, and uncertainty propagation.
8. Bind candidate generation and action-value estimation to the same decision input version.
9. Define policy output and decision trace provenance sufficient for exact replay.
10. Specify offline training/evaluation input parity and policy-version controls.
11. Keep policy proposal, independent safety authorization, and transition execution separate.
12. Provide an additive implementation plan and planned test strategy without authorizing source changes or execution.

### 1.2 Non-goals

This document does not implement a policy, select final feature thresholds, train a model, determine empirically optimal freshness windows, establish feature predictive validity, authorize live switching, or claim RAS superiority. It does not alter Phase 78G's candidate action semantics, Phase 78P's event/state pipeline, Phase 78H's transition protocol, or Phase 78I's orchestration responsibilities.

It does not authorize source-code changes, tests, pilots, experiments, live provider calls, or changes to the existing C1/OpenAI/frozen-pilot path.

## 2. Repository audit and inherited contracts

The current branch was inspected before this specification was written. The following research documents were fetched from the branch:
- Phase 78G — runtime action space, candidate generation, feasibility, policy families, decision timing, and trace/evaluation requirements.
- Phase 78I — orchestrator control-loop semantics, concurrency, ownership, cost coordination, degraded mode, and trace hierarchy.
- Phase 78J — RAS policy comparisons, estimands, baselines, leakage controls, and evaluation protocol.
- Phase 78O — A1/A2 shared execution envelope, architecture-native telemetry, comparability constraints, and ownership boundaries.
- Phase 78P — event intake, observation quality, freshness, snapshot composition, consistency classes, and monitor health.

### 2.1 Inherited policy/action principles

Phase 78G establishes:
- candidate generation is distinct from trigger detection;
- Continue should be included when valid and Abstain remains available;
- hard feasibility screening precedes utility ranking;
- UNKNOWN is not FEASIBLE;
- the policy proposes, the independent safety gate authorizes, and the transition manager executes;
- uncertainty, hysteresis, repeated decisions, and policy traces must be explicit.

Phase 78I establishes:
- state-changing actions are serialized per logical execution unless safe composition is formally proven;
- concurrent triggers must be arbitrated against the same state/ownership version;
- stale proposals must be rejected;
- cancellation and timeout are not proof of termination;
- policy inputs exclude future outcomes and evaluator-only labels;
- unknown critical state is never silently treated as safe or zero.

Phase 78J establishes:
- runtime adaptation must be compared with a strong task-start-only selector;
- policy and estimator versions must be frozen before held-out evaluation;
- task-level leakage and post-outcome information must be controlled;
- realized cost includes monitoring and transition overhead;
- exploratory tuning and confirmatory evaluation remain separate.

### 2.2 Inherited Phase 78P snapshot semantics

The policy consumes only a sealed snapshot or a durable reference whose content digest and version can be verified. A snapshot carries:
- task/execution/attempt identity;
- canonical task-state version;
- observation values and source lineage;
- architecture/segment state;
- ownership reference and epoch;
- external-effect state;
- resource state and accounting watermark;
- uncertainty and estimator provenance;
- monitor health and completeness;
- consistency class and version vector;
- projection/schema/estimator versions and integrity digest.

Snapshot consistency classes remain TRANSACTIONAL, BARRIERED, VERSIONED_BEST_EFFORT, and DEGRADED. A best-effort snapshot must never be relabeled atomic.

### 2.3 Current implementation status

The inspected RAS tree contains design specifications and a research scaffold. The Phase 78P document proposes an additive observation/state module structure; it does not prove that a policy-input validator, feature registry, eligibility engine, or decision-envelope implementation already exists. This document is a design artifact, not an implementation audit claiming those modules are present.

No changes to application backend services, existing C1 code, provider adapters, checkpoint logic, or budget controls are implied.

## 3. Policy input boundary and data flow

The intended decision path is:

```text
Sealed Phase 78P snapshot
          |
          v
Snapshot reference + digest verification
          |
          v
Decision-time freshness and version validation
          |
          v
Feature registry / schema compatibility
          |
          v
Purpose-specific feature eligibility
          |
          v
Policy feature view + explicit quality mask
          |
          v
Candidate generation (Phase 78G)
          |
          v
Action feasibility and value estimation
          |
          v
Policy proposal + rationale codes
          |
          v
Independent safety authorization
          |
          v
Transition/action manager
```

The policy input boundary creates a **decision input package**. It is not a new mutable runtime state store. It is a frozen, decision-specific view derived from one snapshot, one feature-registry version, one policy-input schema version, one eligibility profile, and one decision timestamp.

The following objects must remain distinct:

| Object | Meaning | Authority |
|---|---|---|
| Sealed runtime snapshot | Historical information set at a declared consistency boundary | Phase 78P snapshot/state store |
| Feature registry | Semantic definitions and eligibility metadata | Versioned RAS configuration |
| Decision input package | Feature view and quality mask derived for one decision | Policy-input builder |
| Candidate set | Actions considered for this decision | Candidate generator |
| Feasibility results | Action-specific admissibility assessment | Feasibility evaluator |
| Policy proposal | Selected or abstained action recommendation | Policy |
| Safety authorization | Independent allow/reject/defer decision | Safety gate |
| Action/transition result | Observed execution outcome | Action/transition manager |

No component may promote its own output into another component's authority domain.

## 4. Versioned policy input contract

### 4.1 DecisionInputEnvelope

Each policy invocation receives a typed, immutable envelope with at least:

| Field | Semantics |
|---|---|
| decision_input_id | Unique identity for this exact input package |
| decision_id | Stable identity for the policy decision attempt |
| task_id | Canonical task identity |
| logical_execution_id | Logical execution identity across architecture segments |
| attempt_id | Current execution attempt |
| snapshot_id | Exact Phase 78P snapshot identity |
| snapshot_digest | Digest of the sealed snapshot content |
| snapshot_schema_version | Snapshot contract version |
| snapshot_projection_version | State projection implementation/configuration version |
| snapshot_consistency | TRANSACTIONAL, BARRIERED, VERSIONED_BEST_EFFORT, or DEGRADED |
| snapshot_version_vector | Per-domain versions/watermarks |
| decision_time | Trusted decision timestamp |
| decision_monotonic_time | Local monotonic timestamp for elapsed-time checks |
| policy_id / policy_version | Frozen policy identity and artifact/version digest |
| input_schema_version | Decision input contract version |
| feature_registry_version | Exact feature definitions used |
| eligibility_profile_id / version | Exact feature eligibility rules |
| task_requirement_schema_version | Requirement semantics used for task state |
| estimator_versions | Progress, uncertainty, failure, and other estimator versions |
| candidate_generator_version | Candidate-generation rules |
| feasibility_profile_version | Hard feasibility rules used |
| value_estimator_version | Action-value estimator, if applicable |
| calibration_reference_ids | Calibration artifacts for estimates used |
| execution_environment_id | Relevant runtime/configuration identity, excluding secrets |
| feature_values | Typed values or explicit missing/quality states |
| feature_quality_mask | Per-feature eligibility, freshness, and quality metadata |
| excluded_features | Feature IDs and exclusion reason codes |
| decision_cutoff | Explicit information cutoff for this invocation |
| content_digest | Canonical digest over the complete immutable package |

The envelope should reference large evidence objects by immutable IDs/digests rather than duplicate raw payloads. Credentials, access tokens, secrets, and hidden reasoning must never be included.

### 4.2 Feature record

Each feature record must contain:
- stable feature_id and semantic version;
- typed value and unit, or an explicit non-value state;
- epistemic class: OBSERVED, DERIVED, ESTIMATED, DECLARED, UNKNOWN;
- observation quality: VALID, STALE, MISSING, CONFLICTED, INVALID;
- source observation IDs and source authority;
- source event/snapshot version references;
- event-time interval and ingestion-time boundary;
- freshness age and field-specific TTL/profile;
- estimator and calibration references where applicable;
- uncertainty interval/distribution or explicit NOT_AVAILABLE;
- architecture scope and comparability label;
- transformation/normalization version;
- eligibility result and reason codes.

A feature must not be represented as a bare floating-point value if its interpretation depends on provenance, quality, scope, or uncertainty.

### 4.3 Immutable decision package

Once created, the package is immutable. A changed snapshot, refreshed ownership read, late event, updated resource ledger, changed feature registry, or changed policy version creates a new decision input package and a new decision attempt (or an explicitly linked revalidation attempt).

Do not mutate an input package after a policy has consumed it. This makes historical replay and audit possible.

### 4.4 Contract validation levels

Validation is divided into:
1. **Structural validation:** schema, required fields, types, units, identifiers, digest.
2. **Referential validation:** snapshot and source IDs resolve; referenced versions exist.
3. **Temporal validation:** decision cutoff, freshness, and event ordering are coherent.
4. **Semantic validation:** feature definitions, source authority, scope, and estimator compatibility.
5. **Eligibility validation:** feature is permitted for this policy, action family, and decision context.
6. **Decision safety precheck:** critical snapshot domains are sufficiently current and consistent to permit policy evaluation for the intended action scope.

Structural validity does not imply that every feature is eligible. A package may be structurally valid while some features are missing, stale, or excluded.

## 5. Feature registry and semantic definitions

### 5.1 Feature descriptor

Every policy-visible feature must be registered with a versioned descriptor:

| Descriptor | Purpose |
|---|---|
| feature_id / semantic_version | Stable identity and evolution |
| name / description | Human-readable meaning |
| value_type | Boolean, integer, float, enum, vector, structured reference |
| unit | Explicit unit or dimensionless declaration |
| scope | Task, execution, attempt, segment, worker, call, effect, resource, monitor |
| source_domains | Permitted source domains |
| epistemic_classes | Permitted OBSERVED/DERIVED/ESTIMATED/DECLARED types |
| authority_rule | Which source is authoritative |
| freshness_profile | Field-specific age and expiry semantics |
| quality_policy | Behavior for missing/stale/conflicted/invalid values |
| uncertainty_contract | Required uncertainty representation |
| comparability | Cross-architecture/task comparability definition |
| transformation | Versioned preprocessing and normalization |
| eligibility_profiles | Permitted decision contexts |
| sensitivity_class | Data minimization and access policy |
| leakage_class | Online-safe, training-only, evaluator-only, prohibited |
| default_behavior | Explicit handling when unavailable; never implicit numeric default |

A feature registry entry is a semantic contract, not merely a column name.

### 5.2 Feature groups

Initial feature groups may include:

**Task and requirement state**
- unresolved requirement count;
- validated/accepted requirement evidence;
- task-family and difficulty metadata available at decision time;
- remaining-work estimate with uncertainty;
- task deadline and remaining time.

**Execution and progress**
- elapsed execution time;
- progress trend over a declared window;
- stall/deterioration indicators;
- current lifecycle state;
- attempt/retry history known by decision time.

**Architecture and coordination**
- current architecture family and adapter version;
- active worker/segment health;
- coordination wait and barrier status;
- architecture capability match for remaining requirements;
- transition readiness evidence.

**Reliability and uncertainty**
- failure observations;
- predicted task-success probability and calibration;
- uncertainty by target;
- monitor completeness and confidence;
- unresolved external-effect status.

**Resources and costs**
- measured usage to date;
- reservations and unresolved usage;
- projected remaining cost with uncertainty;
- remaining budget/deadline slack;
- transition overhead estimate.

**Decision history**
- prior decisions and action outcomes known before the current cutoff;
- switch count and cooldown state;
- repeated failed candidate identifiers;
- prior authorization rejection codes.

Decision history must not include the outcome of the current decision or future events.

### 5.3 Feature scope and aggregation

A feature must declare its scope and aggregation semantics. A worker-level latency cannot be used as task-level latency without a defined aggregation rule. A2 worker count is not a direct proxy for progress. A1 step count and A2 branch count are architecture-native diagnostics unless a validated task-specific transformation exists.

When scope aggregation is undefined, the feature is NOT_COMPARABLE for that decision purpose. Do not silently sum, average, or select a convenient worker.

### 5.4 Feature evolution

Changing a feature's meaning, unit, scope, source authority, freshness rule, transformation, or missing-value semantics requires a semantic version change. A new version must not be substituted into a frozen policy artifact without compatibility review and evaluation.

Deprecated features remain interpretable in historical decision packages. Registry changes must be append-only or versioned so historical decisions can be reconstructed.

## 6. Feature eligibility model

### 6.1 Eligibility is purpose-specific

Eligibility is not a single global Boolean. The same feature may be:
- eligible for display/diagnostics;
- eligible for offline analysis;
- eligible for policy ranking;
- eligible for candidate generation;
- eligible for a specific action's feasibility assessment;
- mandatory for safety authorization;
- prohibited from online use.

For example, a stale progress estimate might remain useful in a diagnostic display but be ineligible for action-value ranking. A cached owner identifier may help debugging but cannot satisfy a safety-sensitive ownership check.

### 6.2 Eligibility outcomes

Use explicit outcomes:
- **ELIGIBLE:** all requirements for the declared use pass.
- **ELIGIBLE_WITH_UNCERTAINTY:** usable only with explicit uncertainty propagation and permitted conservative handling.
- **DIAGNOSTIC_ONLY:** display/trace use, excluded from policy scoring.
- **INELIGIBLE:** quality, scope, authority, freshness, or policy restrictions prohibit use.
- **REQUIRES_REFRESH:** potentially usable after an authoritative refresh or reconciliation.
- **NOT_APPLICABLE:** feature does not apply to this task/architecture/action.
- **UNKNOWN:** insufficient evidence to classify safely.

UNKNOWN is not ELIGIBLE. Eligibility must include reason codes and the exact rule version.

### 6.3 Eligibility dimensions

Evaluate each feature against:
1. Schema and semantic version compatibility.
2. Source identity and authority.
3. Provenance completeness.
4. Snapshot and event watermark coverage.
5. Freshness at decision time.
6. Epistemic class and quality state.
7. Scope and aggregation validity.
8. Unit and transformation compatibility.
9. Uncertainty/calibration requirements.
10. Cross-architecture comparability, if the decision requires it.
11. Online/offline leakage class.
12. Data access and privacy constraints.
13. Policy/action-specific minimum requirements.

A feature passes only the dimensions required by its registered use profile.

### 6.4 Eligibility profile

Each policy version references an immutable eligibility profile. The profile specifies:
- feature IDs and accepted semantic versions;
- required/optional/conditional roles;
- allowed epistemic and quality states;
- field-specific freshness constraints;
- accepted snapshot consistency classes;
- missingness behavior;
- uncertainty requirements;
- task-family/architecture scope;
- action families for which the feature is eligible;
- fallback or abstention behavior.

A policy cannot weaken a profile at runtime to make an otherwise ineligible feature appear usable.

## 7. Required, optional, conditional, and prohibited inputs

### 7.1 Feature roles

- **REQUIRED:** absence or ineligibility prevents the specified policy operation.
- **OPTIONAL:** absence is permitted and explicitly represented.
- **CONDITIONAL:** required only when a declared task, architecture, or action condition applies.
- **DIAGNOSTIC:** retained for trace/analysis but not used in policy scoring.
- **PROHIBITED:** must not be present in online policy feature values.

Required status is scoped to an operation. A feature can be required for ArchitectureSwitch feasibility but not required for a Continue-vs-Abstain ranking.

### 7.2 Illustrative eligibility matrix

This matrix is a design starting point; final profiles and thresholds require evidence and explicit review.

| Feature/domain | Policy ranking | Continue feasibility | Recovery feasibility | Architecture-switch feasibility | Safety authorization |
|---|---|---|---|---|---|
| Task requirements/version | Required | Required | Required | Required | Required |
| Current lifecycle state | Required | Required | Required | Required | Required |
| Progress estimate | Optional/conditional | Optional | Conditional | Conditional | Usually not sufficient |
| Progress uncertainty | Conditional | Optional | Conditional | Conditional | Not a substitute for hard checks |
| Architecture capability evidence | Conditional | Optional | Required for target | Required for target | Required |
| Current ownership epoch | Context only if fresh | Required if state-changing | Required | Required | Required, authoritative refresh |
| Checkpoint/migration integrity | Diagnostic unless used | Optional | Required where applicable | Required | Required where applicable |
| External-effect reconciliation | Conditional | Conditional | Required if effects may repeat | Required if effects cross boundary | Required for effectful actions |
| Resource/budget ledger | Required for value | Required | Required | Required | Authoritative budget check |
| Monitor completeness | Required quality context | Conditional | Conditional | Conditional | Required if policy/safety profile demands |
| Predicted action success | Value estimator only | Not a hard fact | Not a hard fact | Not a hard fact | Never sufficient alone |
| Evaluator success label | Prohibited | Prohibited | Prohibited | Prohibited | Prohibited |
| Post-decision events | Prohibited | Prohibited | Prohibited | Prohibited | Prohibited |

The table does not override action-specific hard constraints from Phase 78G or the safety authority. A safety-critical field is not made optional by a policy profile.

### 7.3 Critical domains

At minimum, action-specific validation must consider:
- task identity and requirement version;
- current execution lifecycle;
- current ownership/epoch;
- state/checkpoint integrity where required;
- external-effect uncertainty;
- target capability and transition compatibility;
- authoritative budget/resource availability;
- cancellation/concurrent-action status;
- trace durability and decision provenance.

Which domains are mandatory depends on action semantics. For example, a read-only diagnostic evaluation may proceed with a stale ownership cache; an architecture switch may not.

## 8. Decision-time validation and snapshot freshness

### 8.1 Decision-time boundary

Define a decision cutoff (t_d) from a trusted monotonic/UTC clock pair. The input package may include only information accepted and available before the cutoff, subject to declared event-time and ingestion-time semantics.

For every included feature, record:
- source event occurrence interval;
- source receipt/acceptance time;
- snapshot seal time;
- decision cutoff;
- freshness age calculation;
- clock uncertainty or skew bound;
- freshness profile/version.

Events received after the cutoff cannot be retroactively added to the package. A later decision may use a new snapshot.

### 8.2 Freshness calculation

For a feature with a valid time basis:

[
	ext{age}(f,t_d)=t_d-t_{	ext{reference}}(f)
]

The reference timestamp and clock basis must be feature-specific. For cumulative immutable facts, freshness may be based on version supersession rather than elapsed time. For live status (worker heartbeat, ownership, budget availability), freshness must use an authoritative current read or field-specific TTL.

No universal maximum age is defined here. Thresholds must be calibrated/justified for the field and action risk.

### 8.3 Snapshot age versus feature age

A recently sealed snapshot may contain old observations. Snapshot creation time does not refresh its constituent data. Conversely, an immutable historical fact may remain valid even in an old snapshot if no superseding event can invalidate it.

Evaluate:
- snapshot age;
- per-feature age;
- source watermark/stream lag;
- canonical domain version;
- action-specific freshness requirements.

### 8.4 Read-after-snapshot validation

For state-changing actions, the policy input validator may require a current authoritative read of volatile domains after snapshot sealing, such as ownership epoch, cancellation state, budget reservation availability, or external-effect status.

Such reads are attached as decision-time validation evidence with their own versions and timestamps. They do not mutate the historical snapshot. If a refresh changes a decision-relevant value, construct a new decision input package referencing the original snapshot plus the refresh evidence and mark its consistency model explicitly.

The independent safety gate must revalidate volatile safety-critical conditions immediately before authorization/commit. Policy-time validation is not a substitute for safety-time validation.

### 8.5 Time-of-check/time-of-use protection

A decision input can become stale between policy evaluation and action dispatch. Each proposal therefore binds to:
- snapshot ID/digest;
- ownership epoch/version observed;
- task-state version;
- relevant resource reservation/version;
- candidate identity and transition-plan version;
- decision-input digest;
- expiry or revalidation condition.

Before dispatch, the safety gate checks that these versions remain valid. If any relevant authority has advanced, reject or defer the stale proposal and require a fresh decision. Do not silently execute a proposal against a different state.

## 9. Missing, stale, conflicted, invalid, and uncertain features

### 9.1 Missingness

Missingness is represented with a reason code, not a numeric default. Examples:
- NOT_EMITTED;
- NOT_YET_RECEIVED;
- SOURCE_UNAVAILABLE;
- UNSUPPORTED_BY_ADAPTER;
- REDACTED;
- VALIDATION_REJECTED;
- NOT_APPLICABLE;
- RECONCILIATION_PENDING.

Missing resource usage is not zero usage. Missing failure telemetry is not evidence of no failure. Missing progress is not zero progress.

### 9.2 Stale values

A stale value may be:
- retained for diagnostics;
- used as a conservative bound if the feature contract explicitly allows it;
- excluded from policy ranking;
- marked REQUIRES_REFRESH for an action-specific check.

A policy cannot choose the most favorable stale value. Any stale-value fallback must be predeclared, monotonic/conservative where possible, and traceable.

### 9.3 Conflicted values

Conflicted authoritative sources remain separate. Do not average or arbitrarily select one. If the feature is critical to a candidate's feasibility or safety, that candidate is INFEASIBLE/UNKNOWN under the applicable rule until authoritative reconciliation resolves the conflict.

For non-critical diagnostic features, policy ranking may proceed only if the profile explicitly permits exclusion and the missing/conflict mask is supplied.

### 9.4 Invalid values

Invalid data is never policy-eligible. The raw event and rejection reason may remain in quarantine/audit records, but invalid payload values must not enter feature tensors or scoring inputs.

### 9.5 Estimated values and calibration

Estimated features may be eligible for value ranking only if:
- estimator identity/version is known;
- target and calibration domain match the current task context;
- uncertainty is available or explicitly unavailable;
- distribution shift checks are passed or exposed;
- profile permits the estimate;
- policy behavior under miscalibration is specified.

An estimated probability is not an observed fact and cannot replace deterministic hard constraints. If calibration is unsupported for a task stratum, mark the estimate UNCALIBRATED/INELIGIBLE or apply a predeclared conservative method.

### 9.6 Uncertainty propagation

When a feature includes an interval/distribution, the action-value estimator must consume it or a versioned summary with documented semantics. Do not discard uncertainty during normalization.

If a policy requires point estimates, record the exact reduction rule and its calibration/coverage limitations. Sensitivity to plausible feature intervals should be evaluated offline.

## 10. Feature transformation, normalization, and comparability

### 10.1 Transformation contract

Every transformation must be deterministic or have recorded stochastic configuration and must specify:
- input feature IDs/versions;
- output feature ID/version;
- units and dimensional semantics;
- fitted parameters and training-data reference;
- missingness handling;
- clipping/winsorization rules if any;
- normalization population/scope;
- architecture/task-family applicability;
- code/artifact digest.

Transformations are not permitted to learn from held-out test outcomes or future events.

### 10.2 Training-only fit

Any learned scaler, imputer, encoder, dimensionality reducer, feature selector, or calibration transform must be fit on training data only and frozen before validation/test evaluation. Per-task online transformations may use only information available at the decision cutoff and must not leak future observations.

### 10.3 Missingness indicators

If a model consumes imputed values, it must also receive a missingness/quality indicator. Imputation is permitted only when:
- the feature profile allows it;
- the imputation method is versioned and trained appropriately;
- the imputed value is distinguished from observed/derived values;
- uncertainty or a conservative penalty is applied when appropriate;
- policy behavior is evaluated under realistic missingness.

No universal mean/zero imputation is permitted by default.

### 10.4 Cross-architecture comparability

Features can be:
- **COMPARABLE:** same semantics, scope, unit, and measurement procedure across architectures;
- **CONDITIONALLY_COMPARABLE:** comparison valid only under declared task/adapter conditions;
- **ARCHITECTURE_NATIVE:** meaningful only within a specific architecture;
- **NOT_COMPARABLE:** semantics or evidence insufficient for cross-architecture use.

A1 sequential step count and A2 worker count remain architecture-native. Common progress requires shared validated task requirement semantics. Cross-architecture action-value estimates must not treat architecture-native metrics as interchangeable.

### 10.5 Distribution shift

Record task-family, architecture, provider/model, and runtime context used to validate feature distribution. If a shift detector fires, the feature may remain observed but become ineligible for calibrated prediction. Observed facts and predicted values must not be conflated.

## 11. Candidate-specific feature requirements and action evaluation

### 11.1 Candidate-independent input validation

Before candidate generation, validate the package's global structure and minimum policy profile. Candidate-independent failures include invalid snapshot digest, incompatible policy input schema, unknown task identity, invalid policy artifact, or missing mandatory global fields.

If global validation fails, do not invoke policy scoring. Emit a typed input rejection or diagnostic abstention record.

### 11.2 Candidate-specific eligibility

After candidate generation, evaluate feature eligibility per action:
- Continue may require current lifecycle, ownership, cancellation, resource, and monitor assurance.
- Recover may require valid recovery target state, retry budget, checkpoint/effect evidence, and operation idempotency.
- ArchitectureSwitch may require target capability, migration compatibility, current ownership, effect reconciliation, budget, and transition readiness.
- ModelSwitch may require model/role compatibility, context portability, credentials/permission availability, and target quota.
- JointSwitch requires the combined constraints and a validated sequencing/atomicity plan.
- Abstain must remain available as a policy output and map to a defined safe-hold/escalation behavior.

The exact requirements remain those defined by Phase 78G and the applicable transition/recovery contracts. Feature eligibility supplies evidence; it does not weaken the hard constraints.

### 11.3 Feasibility versus utility

Apply the following order:
1. Validate decision input package.
2. Generate bounded candidate set.
3. Determine candidate-specific feature eligibility.
4. Evaluate hard operational/security/resource/ownership feasibility.
5. Mark each candidate FEASIBLE, INFEASIBLE, UNKNOWN, EXPIRED, or NOT_EVALUATED with reasons.
6. Estimate value only for candidates admitted by the feasibility policy.
7. Apply policy ranking/abstention logic.
8. Emit proposal bound to the exact input and candidate set.
9. Obtain independent safety authorization.
10. Dispatch through the action/transition manager only after authorization.

A high expected value cannot offset an infeasible or unknown hard constraint. A missing feature cannot be converted into a favorable prior unless the predeclared estimator explicitly models missingness and its uncertainty.

### 11.4 Candidate-set completeness

Record:
- generated candidates;
- candidate IDs and target configurations;
- generation rule/version;
- omitted candidate families;
- omission reasons;
- feasibility status and reason codes;
- feature IDs used for each feasibility/value estimate.

A policy must not hide a candidate omission that could change the decision. The candidate set is part of the decision input's provenance.

## 12. Policy proposal and decision trace

### 12.1 PolicyProposal

A policy output should include:
- decision_id and decision_input_id;
- snapshot_id/digest and decision-input digest;
- policy ID/version and runtime artifact digest;
- selected action or ABSTAIN;
- selected candidate ID, if applicable;
- ranked feasible candidate IDs and value estimates, where supported;
- uncertainty/calibration references;
- feature IDs and transformations used;
- excluded feature IDs and reason codes;
- candidate generation and feasibility versions;
- abstention/defer reason;
- decision timestamp and deadline;
- required safety checks;
- proposal expiry/revalidation conditions;
- deterministic random seed or sampling provenance if policy is stochastic.

The proposal must not claim the action has been authorized or executed.

### 12.2 Decision trace

A reviewer must be able to reconstruct:
1. which sealed snapshot was available;
2. the exact snapshot content digest and version vector;
3. which features were included/excluded and why;
4. which freshness and eligibility rules were applied;
5. which feature transformations and estimators ran;
6. which candidates were generated or omitted;
7. which hard feasibility checks passed/failed/remained unknown;
8. which action values and uncertainty estimates were computed;
9. which policy artifact produced the proposal;
10. what the policy selected or why it abstained;
11. what the independent safety gate decided;
12. what action actually executed and its result.

The trace records structured evidence and concise reason codes, not private chain-of-thought or hidden model reasoning.

### 12.3 Replay modes

- **Exact decision replay:** reconstruct the original decision input package and invoke the exact frozen policy/estimator versions under a recorded deterministic environment where feasible.
- **Decision audit:** inspect stored feature values, masks, candidates, feasibility, proposal, and authorization without rerunning a policy.
- **Counterfactual policy replay:** apply a different policy version offline to the same eligible historical information set; label output counterfactual and never overwrite the original decision.
- **Projection rebuild:** if source events are reprojected, create a new snapshot and new decision input. Do not call this exact replay of the original information set.

If exact deterministic replay is impossible because of nondeterministic model/runtime behavior, preserve the original inputs and outputs and report replay limitations.

## 13. Online/offline parity, leakage, and policy learning

### 13.1 Online feature cutoff

Online policy inputs may include only evidence available and accepted before the decision cutoff. Prohibited examples:
- final evaluator success labels;
- benchmark ground-truth annotations unavailable to the executing system;
- post-decision tool/provider responses;
- future task-state changes;
- realized final cost or latency not yet incurred;
- human adjudication recorded after task completion;
- outcomes of the action currently being selected.

### 13.2 Training labels and outcome separation

Training targets may use final outcomes where methodologically appropriate, but they must be stored in a separate outcome/evaluation domain and joined only in offline training/evaluation pipelines under controlled splits.

Never place outcome labels in the live feature snapshot or expose them through a shared online feature API.

### 13.3 Logged-policy data limitations

Policy logs are selected by the behavior policy. Rarely chosen actions may have poor support, and action outcomes may be confounded by state and policy choices. Offline policy learning/evaluation must document:
- behavior policy and propensity information where available;
- action support/coverage;
- missing counterfactual outcomes;
- censoring/timeouts;
- task-level grouping;
- policy and estimator versions;
- assumptions behind off-policy estimators;
- sensitivity to unobserved confounding and distribution shift.

Do not claim causal policy improvement from observational logs without an appropriate identification strategy.

### 13.4 Frozen evaluation

Before held-out evaluation, freeze:
- policy artifact and hyperparameters;
- feature registry and eligibility profile;
- snapshot projection and input schema;
- estimator/calibration versions;
- candidate generator and feasibility rules;
- normalization/imputation transforms;
- thresholds, utility weights, and abstention rules.

Any change after inspection of held-out outcomes requires a new evaluation split or explicitly exploratory label.

## 14. Failure behavior and safe degradation

| Condition | Policy-input behavior | Decision consequence |
|---|---|---|
| Snapshot digest mismatch | Reject package | No scoring; diagnostic abstention/reconciliation |
| Unknown schema/feature version | Reject affected contract | No silent compatibility guess |
| Snapshot is DEGRADED | Apply profile-specific restrictions | Restrict or suppress affected actions |
| Required feature missing | Mark INELIGIBLE | Reject relevant policy operation or abstain |
| Optional feature missing | Include missingness mask | Proceed only if profile supports it |
| Critical feature stale | REQUIRES_REFRESH | Refresh or suppress action |
| Non-critical feature stale | DIAGNOSTIC_ONLY or profile-defined conservative use | Exclude from ranking unless explicitly allowed |
| Authoritative conflict | Mark CONFLICTED | No action depending on unresolved fact |
| Estimator unavailable | Mark estimate UNKNOWN | Do not replace with zero/default |
| Calibration out of domain | Mark prediction ineligible/uncalibrated | Use conservative policy or abstain |
| Ownership refresh unavailable | Ownership not validated | No ownership-changing action |
| Budget/resource authority unavailable | Feasibility UNKNOWN | No action that requires new unverified spend |
| External effect unresolved | Preserve UNKNOWN state | No duplicate effectful operation without reconciliation |
| Trace persistence unavailable | Input/decision auditability degraded | Suppress transition-eligible proposal under required durability profile |
| Policy artifact/version mismatch | Reject policy invocation | No scoring |
| Deadline expires during evaluation | Mark proposal EXPIRED | Do not dispatch stale proposal |
| New critical event arrives during scoring | Invalidate/revalidate package | New decision attempt required |

The exact behavior is governed by a versioned policy profile and the independent safety gate. No degraded-mode behavior may bypass the ownership authority, budget guard, permissions, or transition protocol.

## 15. Proposed additive module structure

The following is a proposed future structure; it is not a claim that these files currently exist:

```text
research/runtime_architecture_switching/src/ras/
  policy_input/
    __init__.py
    envelope.py
    validation.py
    snapshot_binding.py
    decision_cutoff.py
    freshness_validation.py
    feature_registry.py
    eligibility.py
    quality_mask.py
    transformations.py
    comparability.py
    candidate_requirements.py
    proposal.py
    decision_trace.py
    replay.py
  policy/
    input_adapter.py
    invocation.py
    output_validation.py
  schemas/
    policy_input_v1.py
    feature_descriptor_v1.py
    policy_proposal_v1.py

research/runtime_architecture_switching/tests/ras/
  test_policy_input_schema.py
  test_snapshot_binding_and_digest.py
  test_decision_cutoff.py
  test_feature_registry.py
  test_feature_eligibility.py
  test_quality_and_missingness_masks.py
  test_freshness_validation.py
  test_conflict_and_authority_rules.py
  test_transform_and_comparability.py
  test_candidate_specific_requirements.py
  test_policy_proposal_binding.py
  test_decision_trace_replay.py
  test_leakage_guards.py
  test_policy_input_degraded_modes.py
```

Boundary rules:
- `policy_input` validates and constructs immutable decision packages; it does not choose actions.
- `policy` consumes only validated packages and emits proposals.
- candidate generation/feasibility remain explicit services under Phase 78G contracts.
- safety authorization remains independent.
- action/transition execution remains in the Phase 78H/78I execution boundary.
- feature registry and profiles are versioned configuration artifacts.
- no provider-specific implementation is required for the policy-input contract.

## 16. Implementation sequence and acceptance gates

1. **Contract review:** resolve schema identifiers, decision-time clock model, feature role semantics, critical-domain profiles, and compatibility rules.
2. **Feature registry:** implement typed, versioned feature descriptors and profile loading without connecting to live policy.
3. **Snapshot binding:** verify snapshot IDs, digests, consistency classes, version vectors, and immutable references.
4. **Temporal validation:** implement cutoff, event availability, freshness, and authoritative refresh semantics.
5. **Eligibility engine:** evaluate purpose-specific feature rules and produce explicit quality masks/reason codes.
6. **Transformations:** add only predeclared deterministic transforms and training-fitted artifacts with lineage.
7. **Candidate requirements:** connect action-specific feature requirements to Phase 78G feasibility contracts.
8. **Policy invocation adapter:** construct validated packages and validate policy outputs without dispatching actions.
9. **Decision trace:** persist complete input/proposal lineage and deterministic replay metadata.
10. **Shadow integration:** compare generated decision packages and proposals offline; no action dispatch.
11. **Evidence review:** evaluate feature coverage, missingness, calibration, comparability, leakage resistance, and monitor overhead before considering any live policy.

Completion of a gate does not authorize the next gate automatically. Thresholds, feature inclusion, and policy behavior require review and evidence.

## 17. Planned verification and test strategy

Tests listed below are planned only. No source code was changed and no tests were run for this phase.

### 17.1 Contract tests

- every policy invocation references one immutable snapshot ID and digest;
- policy input schema and feature registry versions are explicit;
- feature values include units, scope, epistemic class, quality, and provenance;
- unsupported schema/semantic versions are rejected or handled by explicit adapters;
- decision input digest is stable for canonical identical content;
- changing any decision-relevant field changes the digest;
- historical decision packages remain readable after registry evolution.

### 17.2 Eligibility/property tests

- UNKNOWN never becomes ELIGIBLE by default;
- INVALID features never enter scoring tensors;
- missing values never silently become zero;
- stale values follow field- and purpose-specific profiles;
- conflicted authoritative facts remain conflicted;
- feature eligibility is purpose/action-specific;
- required feature absence blocks only the operations for which it is required;
- diagnostic-only features do not affect policy ranking;
- prohibited/evaluator-only features are rejected from online inputs;
- architecture-native features are not treated as cross-architecture comparable;
- estimated features preserve calibration and uncertainty metadata;
- feature transformation versions and training references are retained.

### 17.3 Temporal and leakage tests

- events received after the decision cutoff cannot enter the package;
- late events create a new snapshot/input rather than mutate a consumed package;
- stale ownership/budget/effect information triggers refresh or action suppression;
- decision-time refresh evidence has explicit provenance and consistency semantics;
- a proposal becomes expired when its declared validity condition fails;
- post-decision outcomes and evaluator labels are rejected from online feature APIs;
- train/validation/test transforms are fitted only on training data;
- exact replay reconstructs the same original feature information set.

### 17.4 Candidate/action tests

- candidate set and omission reasons are recorded;
- feasibility is evaluated before utility ranking;
- high utility cannot override UNKNOWN/INFEASIBLE hard constraints;
- Continue and Abstain remain available under their declared semantics;
- ArchitectureSwitch requires target compatibility and current ownership evidence;
- Recovery requires appropriate checkpoint/effect/retry evidence;
- proposals bind to snapshot, feature profile, candidate set, and policy versions;
- safety authorization is independently required before dispatch.

### 17.5 Failure-injection tests

Simulate:
- snapshot digest mismatch;
- missing source stream and unresolved watermark gap;
- conflicting task/ownership versions;
- clock skew and expired freshness windows;
- late event during policy scoring;
- policy artifact mismatch;
- feature registry upgrade during an in-flight decision;
- unavailable estimator/calibration artifact;
- resource ledger update between proposal and authorization;
- ownership epoch change between policy and safety gate;
- trace persistence failure;
- policy timeout and deadline expiry.

Expected properties: no silent feature substitution, no stale proposal dispatch, no policy bypass of safety checks, no mutation of historical input packages, and no future-outcome leakage.

## 18. Open decisions before implementation

1. Which feature registry serialization and compatibility mechanism should be used?
2. Which task families have validated requirement/progress features suitable for online policy use?
3. Which snapshot consistency classes are accepted for each policy and action family?
4. Which volatile domains require authoritative read-after-snapshot validation?
5. How should trusted wall-clock and monotonic time be represented across process restarts?
6. What field-specific freshness profiles are justified by measured event cadence and action risk?
7. Which estimates have sufficient calibration data for each task/architecture stratum?
8. What conservative treatment is permitted for out-of-domain estimates?
9. Which features are genuinely comparable between A1 and A2?
10. What data retention and redaction rules apply to decision traces and feature lineage?
11. What is the policy artifact packaging/signature mechanism?
12. Which deterministic replay guarantees are achievable for each policy implementation?
13. Which policy input fields are required for non-mutating diagnostics versus each state-changing action?
14. How will candidate-set omissions be reviewed for systematic bias?
15. Which shadow-mode coverage and missingness thresholds must be met before live-policy consideration?

These decisions must be resolved with evidence and versioned configuration. This specification does not invent threshold values or assert feature predictive validity.

## 19. Protected boundaries and explicit prohibitions

This phase authorizes documentation only.

- Do not modify the existing provider-agnostic C1 executor or its execution semantics.
- Do not edit or overwrite the OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- Do not repurpose the fixed `FourConditionRunner` as the adaptive RAS orchestrator.
- Do not alter checkpoint schema/manager, budget guard, or existing persistence behavior.
- Do not merge the separate recovery study into the RAS policy estimand.
- Do not modify unrelated files or pre-existing untracked work.
- If local Ollama or another provider is later approved, use separate provider-specific files and tests behind shared provider-agnostic interfaces.
- Do not run tests, pilots, experiments, live API calls, or provider usage queries without explicit authorization.
- Do not train or tune a policy on held-out evaluation outcomes.
- Do not include evaluator-only labels, future events, secrets, or hidden reasoning in online policy inputs.
- Do not let policy scoring override hard feasibility, independent safety authorization, ownership fencing, permissions, or the authoritative budget guard.
- Do not label estimated or architecture-native features as validated comparable measurements without evidence.

## 20. Phase conclusion and next phase

Phase 78Q defines the contract that turns an immutable runtime snapshot into a reproducible decision-time information set. It establishes feature semantics, provenance, eligibility, freshness, quality masks, uncertainty propagation, comparability, candidate-specific requirements, leakage boundaries, proposal binding, and decision trace replay.

The principal design rule is: **a policy may use a feature only for a declared purpose, under a versioned eligibility rule, with its quality and uncertainty intact.** A missing or stale value must not become a favorable default; a high predicted action value must not compensate for an unknown hard constraint; and a proposal must remain bound to the exact state from which it was computed.

The policy input layer is not the safety gate. It validates information and constructs the decision package. The policy proposes; the independent safety gate authorizes or rejects; the transition manager executes and verifies.

**Next phase: Phase 78R — RAS Decision Evaluation, Action-Value Calibration, and Uncertainty-Aware Ranking Design.** That phase should specify how candidate action outcomes are estimated and calibrated, how uncertainty and asymmetric failure costs affect ranking, how Continue/Recover/Switch/Abstain are compared under common horizons and resource constraints, and how decision quality is evaluated without leaking outcomes or weakening hard feasibility.
