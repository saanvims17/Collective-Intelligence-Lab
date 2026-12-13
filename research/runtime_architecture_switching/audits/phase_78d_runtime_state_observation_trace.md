# Phase 78D — Runtime State Model, Observation Consistency, and Event/Trace Semantics

**Status:** Design specification complete; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Inputs:** Phases 78A–78C

## 1. Purpose and scope

This phase defines the information model on which an adaptive runtime architecture-switching policy can make decisions: what the orchestrator knows, how that knowledge is represented, how concurrent observations are reconciled, and how decisions and transitions can be reconstructed.

A runtime policy is only as reliable as the state presented to it. Stale progress, double-counted resources, uncalibrated confidence scores, or an unresolved external operation misclassified as pending can cause unsafe or economically irrational actions.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

This phase does not redefine the research question, implement the adaptive policy, or change the fixed C1/C2 experimental design. Partial-execution recovery remains a supporting reliability investigation. The four-condition runner remains a separate fixed experiment, not an adaptive runtime.

Objectives:
1. Define distinct linked representations for canonical task state, observations, architecture-instance state, ownership, external effects, resources, and traces.
2. Establish versioning and ordering semantics robust to concurrency and clock skew.
3. Define observation freshness, provenance, confidence, and source authority.
4. Separate facts, derived metrics, predictions, policy proposals, safety authorizations, and outcomes.
5. Specify append-only event and trace semantics for reproducibility and post-hoc evaluation.
6. Prevent future outcome leakage into online policy inputs.
7. Specify validation and failure-injection requirements before implementation.

## 2. State domains: do not collapse everything into one mutable object

The RAS runtime should maintain distinct state domains with different authorities, update rates, and retention requirements.

| Domain | Meaning | Primary authority | Update pattern |
|---|---|---|---|
| Canonical task state | Task definition, constraints, success criteria, accepted evidence and committed work | Task/execution state store | Versioned, controlled mutations |
| Runtime observations | Measurements and signals about current execution | Instrumented architecture and monitors | Frequent, append-only |
| Architecture-instance state | Lifecycle, topology, active branches, handles and local status | Architecture adapter/runtime | Event-driven |
| Ownership state | Authorized execution owner and fencing epoch | Ownership authority | Transactional, serialized |
| External-effect ledger | Requested, submitted, confirmed, failed or unknown side effects | Effect adapter and downstream reconciliation | Append-only status transitions |
| Resource accounting | Reservations, usage, segment deltas and cost | Metering and budget subsystem | Incremental, reconciled |
| Event and decision trace | What happened, was observed, proposed, authorized and executed | Trace/event store | Append-only |

Link these domains with stable identifiers and explicit references, not by copying them into one unversioned dictionary.

### 2.1 Canonical task state

Canonical task state contains durable task-relevant facts:
- task ID and logical execution ID;
- task specification, constraints and success criteria;
- accepted evidence and committed outputs;
- pending work items and dependencies;
- current logical execution status;
- architecture-segment and migration-artifact references;
- canonical state version and integrity metadata.

A runtime observation is not automatically a canonical task-state mutation. A monitor's estimate that progress is 60% is not proof that 60% of success criteria have been satisfied.

### 2.2 Runtime observations

Observations describe what an instrumented component measured or inferred at a point in time. They carry source identity, method, sequence, timestamp, freshness, and provenance. Examples include completed work items, task-specific progress, latency, failures, retries, branch status, uncertainty, usage, checkpoint integrity, and unresolved external effects.

An observation must not silently overwrite canonical state or another source's observation.

### 2.3 Architecture-instance state

This domain describes a concrete architecture instance:
- architecture family and instance ID;
- topology and agent/role/branch identifiers;
- lifecycle state from Phase 78C;
- active execution handles;
- pending operations and synchronization barriers;
- model/provider configuration references;
- adapter version and declared capabilities.

Architecture topology and model/provider choice are distinct dimensions. A model switch alone is not an architecture switch. A joint change must represent both dimensions explicitly.

### 2.4 Ownership state

Ownership is authoritative control-plane state, not a best-effort observation. It includes current owner, ownership epoch/fencing token, state version, and last committed transfer. A monitor may cache ownership for display, but the safety gate and transition manager must validate against the authority before task-affecting actions.

### 2.5 External-effect ledger

Every operation affecting a system outside local execution state must have a stable effect ID and explicit lifecycle. Candidate states:

- PLANNED
- SUBMITTED
- ACKNOWLEDGED
- CONFIRMED
- FAILED
- COMPENSATION_REQUESTED
- COMPENSATED
- UNKNOWN
- RECONCILIATION_REQUIRED

Record request identity, idempotency key where supported, owner epoch, target system, submission attempt, response reference, and reconciliation evidence. An acknowledgement is not necessarily proof that the intended business effect completed.

### 2.6 Resource accounting

Separate budget reservation, measured usage, estimated usage, cumulative logical-execution totals, per-segment deltas, migration/coordination overhead, failed or abandoned work, and actual provider billing where available. A token ceiling or reserved budget is not realized consumption.

## 3. Formal runtime state model

Let the policy-facing state at decision step t be a versioned composition:

\[
S_t = (T_t, O_t, A_t, W_t, X_t, R_t, V_t)
\]

where T is canonical task/execution state, O is accepted observations, A is architecture-instance/topology state, W is authoritative ownership, X is the external-effect ledger view, R is resource/budget state, and V is the version vector or consistency watermark describing included source versions.

This is a logical model, not a requirement to materialize one large object.

### 3.1 Multiple version dimensions

A single integer version is insufficient because independent streams advance independently.

| Version / sequence | Scope | Purpose |
|---|---|---|
| Task state version | Canonical task state | Orders committed task mutations |
| Logical execution version | One logical attempt | Identifies a coherent execution snapshot |
| Architecture segment ID/version | One architecture-owned segment | Attributes observations and usage |
| Observation sequence | One producer stream | Detects gaps, duplicates and reordering |
| Event sequence | One durable stream/partition | Reconstructs order within its domain |
| Ownership epoch | One logical execution owner record | Fences stale owners |
| Checkpoint version | One checkpoint lineage | Identifies immutable recovery/migration snapshots |
| Policy version | One deployed policy/configuration | Reproduces action selection |
| Schema version | Each serialized contract | Supports compatibility and migration |

Every version must have a documented scope. Sequence numbers from unrelated streams must not be compared as if they shared a global order.

### 3.2 Snapshot identity and watermark

A runtime snapshot should include snapshot ID; task and logical execution IDs; canonical task-state version; ownership epoch; architecture segment and instance IDs; per-stream observation watermarks; event-log watermark or durable event references; effect-ledger watermark; resource-accounting watermark; schema and policy versions; creation timestamp; and integrity digest.

The snapshot states which known updates it includes. It is not necessarily a globally simultaneous view unless a consistency barrier has been established.

### 3.3 Immutable snapshots

Snapshots used for decisions, migration, or evaluation should be immutable after sealing. If a correction is needed, append a correction/superseding event and create a new snapshot. Do not rewrite the historical snapshot consumed by a prior decision. This preserves the ability to answer: what information was available to the policy at that moment?

## 4. Observation schema and provenance

Each observation should be a typed record. This is a conceptual field specification, not production code.

| Field group | Candidate fields | Rationale |
|---|---|---|
| Identity | observation_id, task_id, logical_execution_id, segment_id, architecture_instance_id | Attribution |
| Source | producer_id, producer_type, adapter_version, source_component | Provenance and authority |
| Ordering | stream_id, sequence_number, event_id, causation_id, correlation_id | Deduplication and causality |
| Time | observed_at_utc, received_at_utc, monotonic_elapsed, clock_source | Freshness and duration |
| Measurement | metric_name, value, unit, aggregation_window, dimensions | Typed interpretation |
| Semantics | observed/derived/predicted, method, assumptions | Epistemic class |
| Quality | confidence metadata, quality flags, missingness, calibration reference | Limitations |
| Versioning | schema_version, source_config_version, model_version where relevant | Reproducibility |
| Integrity | payload_digest, referenced_artifact_ids | Mutation detection |

### 4.1 Observation classes

Every signal must declare its epistemic class:

1. **Observed fact:** directly measured or explicitly acknowledged by a source, such as a provider response or tool result.
2. **Derived metric:** computed from observed facts using a declared formula, such as rolling throughput.
3. **Prediction:** estimate of a future or unobserved quantity, such as predicted task success.
4. **Policy proposal:** action suggested by a policy.
5. **Authorization:** independent safety-gate decision.
6. **Outcome:** independently evaluated result, potentially available only after execution.

These classes must not be conflated. A policy prediction is not an observed success probability; authorization is not evidence of success; an eventual evaluator label must not be inserted into the policy's historical input.

### 4.2 Progress measurement

Progress is difficult to compare across tasks and architectures. Potential signals include:
- fraction of explicit task requirements satisfied;
- accepted work items completed;
- dependency graph completion;
- verified evidence coverage;
- remaining estimated work;
- rate of validated progress over a time window.

A generic completed-steps/total-steps ratio is not universal: architectures decompose work differently and step value varies.

Requirements:
- define progress metrics per benchmark/task family;
- record measurement method and denominator;
- distinguish attempted, completed, validated and accepted work;
- retain provenance for completed items;
- calibrate comparability before aggregating across architectures;
- report missing or incomparable progress rather than inventing a normalized score.

Cross-architecture progress comparisons require a documented calibration study and uncertainty.

### 4.3 Uncertainty and confidence

A scalar confidence field is not automatically a calibrated probability. Every uncertainty estimate should specify:
- target quantity (task success, operation completion, progress classification, etc.);
- estimation method/model;
- calibration dataset or procedure;
- calibration version/date;
- sample size and relevant subgroup;
- interval or distribution where appropriate;
- operating domain and known limitations;
- status: calibrated, uncalibrated, heuristic, or unavailable.

Do not compare scores from different estimators as commensurate without calibration. Expose low sample size, distribution shift, and architecture-specific effects to the policy and evaluator.

### 4.4 Failure and health signals

Record distinct types rather than one generic error count:
- model/provider error;
- tool error;
- malformed output/schema failure;
- timeout or rate limit;
- branch/agent failure;
- coordination deadlock or stall;
- checkpoint integrity failure;
- state inconsistency;
- external-effect uncertainty;
- budget exhaustion;
- policy/safety rejection.

Capture attempt ID, retry count, recoverability assessment, elapsed time, source, and whether task state may have changed.

### 4.5 Resource observations

For every resource measurement record quantity/unit, scope (call, branch, segment, transition, logical execution), cumulative counter or delta, measured versus estimated status, source/method, interval, billing currency/rate version if monetary, and reservation ID where applicable.

Cumulative counters and deltas must not be added together without normalization. Sum parallel usage across distinct calls, but do not count a parent counter again if it already includes child usage.

## 5. Consistency and event ordering

RAS observes concurrent agents, tools, providers, coordinators, persistence services, and external systems. Arrival order is not necessarily causal order.

### 5.1 Ordering rules

1. Each producer stream has a monotonically increasing sequence number.
2. Each event has a unique event ID within its declared namespace.
3. Related events carry causation and correlation IDs.
4. Durable event sequence is authoritative within its partition/order domain.
5. UTC wall-clock timestamps aid interpretation but are not the sole ordering mechanism.
6. Monotonic elapsed time supports local duration measurement and records its process/clock scope.
7. Sequence gaps, duplicate IDs and out-of-order arrivals are detected explicitly.

A timestamp that appears earlier does not necessarily make an event causally earlier; clock skew and buffering can reorder timestamps.

### 5.2 Deduplication and idempotency

Consumers should:
- deduplicate by event ID;
- validate producer stream and sequence;
- reject or quarantine conflicting duplicate IDs;
- preserve original event identity on delivery retry;
- use a separate idempotency key for external operations;
- distinguish event-delivery retry from operation retry.

An event may be delivered more than once without repeating the underlying operation. Repeating an operation with a new event ID may create a duplicate side effect. These are different failure modes.

### 5.3 Out-of-order delivery and gaps

For a stream whose last accepted sequence is n:
- n+1 may be accepted if causal prerequisites are satisfied;
- sequence <= n is duplicate/stale and must be checked against event ID/digest;
- sequence > n+1 indicates a gap and should be buffered, fetched, or marked incomplete under the stream contract.

Do not silently advance a watermark over missing events that may affect ownership, external effects, or canonical state.

### 5.4 Consistency barriers

Before sealing a migration checkpoint or committing ownership transfer, establish a barrier that:
- stops new task-affecting work at source;
- resolves or explicitly classifies in-flight operations;
- captures required producer watermarks;
- reconciles branch/child-agent statuses;
- records pending external effects;
- obtains stable canonical task-state version;
- binds migration artifact to current ownership epoch.

If a producer cannot participate, mark its state stale, incomplete, or unknown. The transition safety gate determines whether that uncertainty is acceptable.

### 5.5 Clock handling

Store UTC wall-clock time and monotonic duration, recording clock source and, where practical, synchronization uncertainty. Never compare monotonic values from unrelated processes as a global clock.

## 6. State aggregation and conflict resolution

The state builder converts raw streams into a policy-ready view. It must be deterministic, auditable, and explicit about uncertainty.

### 6.1 Missing, stale, unknown and zero are different

- **Zero:** measured value equal to zero.
- **Missing:** no value supplied.
- **Stale:** value exists but is outside freshness policy.
- **Unknown:** source cannot determine the value.
- **Not applicable:** metric does not apply to this architecture/task.
- **Conflicted:** authoritative sources disagree beyond tolerance.

Do not coerce these states to zero or silently impute them.

### 6.2 Freshness policy

Define freshness per metric class based on expected update frequency, decision sensitivity, source reliability, delivery latency, and safety impact of stale values. Expose age and freshness status rather than merely discarding stale data. Confidence decay is permissible only under a declared, validated model; arbitrary exponential decay is not evidence.

### 6.3 Source authority and conflicts

Define authority per field, not one universal source ranking:
- ownership authority is authoritative for ownership epoch;
- checkpoint verifier is authoritative for integrity verification;
- provider response proves provider acknowledgement, not necessarily downstream business completion;
- evaluator is authoritative for final benchmark outcome, but not online policy observations;
- resource meter is authoritative only for its actual measurement scope.

When sources conflict:
1. retain both source records;
2. apply the field-specific authority rule;
3. mark material unresolved disagreement as conflicted;
4. block or constrain actions requiring a resolved value;
5. append reconciliation evidence when resolved.

Do not silently average incompatible metrics or overwrite the losing source record.

### 6.4 Deterministic aggregation

The same immutable event set, schema versions, and aggregation configuration should produce the same policy-ready snapshot. Record aggregation code/configuration version and all included stream watermarks.

Include a quality summary: missing fields, stale signals, unresolved conflicts, uncalibrated estimates, and incomplete streams.

## 7. Event model and event-sourcing boundary

An append-only event history is recommended for reconstruction; materialized snapshots support efficient reads.

### 7.1 Event envelope

Candidate common envelope:
- event_id;
- event_type and event_schema_version;
- task_id and logical_execution_id;
- segment_id and architecture_instance_id where applicable;
- producer_id and producer_sequence;
- ownership_epoch;
- task_state_version where relevant;
- occurred_at_utc and recorded_at_utc;
- monotonic_elapsed and clock_scope where available;
- correlation_id and causation_id;
- idempotency_key where relevant;
- typed payload or payload reference;
- integrity digest.

Events are append-only. Corrections are new events that supersede or qualify prior events; original records remain available.

### 7.2 Event log and snapshots

Keep separate:
- **Event log:** durable history of accepted state changes, observations, policy decisions, authorizations, transitions and effect outcomes.
- **Materialized snapshot:** versioned projection for efficient policy reads.
- **Checkpoint/migration package:** immutable validated execution-state artifact for recovery or transfer.
- **Evaluation record:** independently computed outcome and metrics linked to the logical execution.

These are not interchangeable. A checkpoint is not the entire event log; a materialized snapshot is not the immutable historical record; an evaluation result is not a runtime observation.

No claim is made that current SQLite persistence or the experiment ledger already implements full RAS event sourcing. The repository audit identified persistence foundations, not a complete event-sourced runtime state service.

### 7.3 Event categories

Separate task-state, architecture-lifecycle, observation, ownership, external-effect, resource-accounting, policy-decision, safety-authorization, transition, and terminal-outcome/evaluation events. Use explicit event types rather than free text for facts required by policy or evaluation.

## 8. Trace architecture and decision provenance

A logical-execution trace connects specialized traces while retaining their distinct semantics.

| Trace | Captures | Main question |
|---|---|---|
| Execution | Work units, tool/model calls, outputs, failures and segment boundaries | What executed? |
| Observation | Measurements, source, freshness, sequence and quality | What did runtime know and when? |
| Decision | Policy input snapshot, candidate actions, estimates, selected proposal and policy version | What did policy propose from its declared inputs? |
| Authorization | Safety checks, constraints, allow/reject/defer and reason codes | Was the action permitted? |
| Transition | Pause, export, validation, ownership commit, activation and reconciliation | How did control move? |
| Effect | External operation identity, status, idempotency and reconciliation | What external effects may have occurred? |
| Evaluation | Final outcome, quality/cost metrics and evaluator version | What was measured? |

### 8.1 Decision trace fields

Record decision ID and logical execution ID; exact input snapshot ID/watermark; policy name/version/configuration digest/runtime version; available actions and feasibility exclusions; feature/metric references; predicted success, cost, latency and uncertainty for each considered action where computed; estimator versions; selected proposal and structured reason codes; abstention/fallback status; safety-gate version and result; transition request ID and eventual outcome reference.

Record structured rationale and feature provenance, not hidden chain-of-thought or private model reasoning. Auditable reason codes such as progress-stalled, failure-rate-exceeded, or predicted-cost-saving are sufficient.

### 8.2 Proposal, authorization and execution are separate

Preserve three distinct decisions:
1. **Policy proposal:** action recommended by policy.
2. **Safety authorization:** whether independent constraints permit it.
3. **Execution result:** what happened when transition manager attempted it.

A rejected proposal remains in history. An authorized action that later fails remains authorized in history with a failed execution outcome. Do not rewrite either record to match the eventual result.

### 8.3 Outcome isolation and leakage prevention

Final evaluation labels may be attached after execution, but must not enter the historical online observation snapshot used for an earlier decision.

For every decision, preserve the exact input snapshot and event watermark. Evaluator-only fields must be excluded from online state building. Training data should be split by task/run and time or another defensible grouping to avoid leakage from repeated task instances.

## 9. Resource accounting and trace reconciliation

Each usage event declares whether it is a delta or cumulative counter and its scope.

For segment i, let normalized measured execution, coordination, migration, and recovery costs be C_exec,i, C_coord,i, C_mig,i, and C_rec,i. Then:

\[
C_{logical} = \sum_i (C_{exec,i} + C_{coord,i} + C_{mig,i} + C_{rec,i})
\]

This is valid only after removing overlapping scopes and double counting. If a provider's parent request total includes child-agent calls, do not add child costs again. Retain measured versus estimated classification.

Reconciliation checks:
- per-call deltas sum to segment totals within declared tolerance;
- segment totals reconcile to logical-execution totals;
- retries and abandoned work remain included in consumed cost;
- migration preparation/restoration is attributed to transition;
- reservations are not reported as realized usage;
- billing corrections append adjustment records rather than rewriting historical measurements.

## 10. Illustrative data structures (conceptual only)

The following language-neutral sketch expresses separation, not a committed API.

    RuntimeObservation:
        observation_id, task_id, logical_execution_id
        segment_id, architecture_instance_id
        producer_id, stream_id, sequence_number
        observed_at_utc, received_at_utc, monotonic_elapsed
        metric_name, value, unit, epistemic_class
        method, confidence_metadata, freshness_status
        schema_version, source_config_version, artifact_references

    RuntimeSnapshot:
        snapshot_id, task_state_version, ownership_epoch
        architecture_segment_id, stream_watermarks
        event_watermark, effect_ledger_watermark
        resource_watermark, canonical_state_reference
        observation_references, quality_summary
        aggregation_version, integrity_digest

    PolicyDecision:
        decision_id, snapshot_id, policy_version
        candidate_action_estimates, feasibility_results
        selected_proposal, reason_codes
        safety_decision_reference, execution_outcome_reference

    ExternalEffect:
        effect_id, task_id, logical_execution_id, owner_epoch
        target_system, operation_type, idempotency_key, status
        request_reference, response_reference, reconciliation_reference

Serialization format, database schema, and event transport remain implementation decisions.

## 11. Security, privacy, retention and reproducibility

Traceability must not become indiscriminate logging.

Requirements:
- never record credentials, API keys, access tokens, or secret tool parameters;
- avoid unnecessary personal or sensitive data;
- reference protected artifacts rather than duplicating sensitive payloads;
- apply role-based access to execution, decision and evaluation traces;
- define retention/deletion rules consistent with applicable requirements;
- encrypt data in transit and at rest where supported;
- integrity-protect event and snapshot records;
- version redaction and serialization rules;
- retain enough non-sensitive metadata to reproduce policy behavior.

For reproducibility retain task/benchmark version and seed where applicable; policy and estimator versions; architecture and model/provider configuration identifiers; prompt/template and tool-schema version references; state-builder/aggregation version; event and snapshot watermarks; cost-metering version and currency/rate assumptions; evaluator version/configuration.

Reproducibility does not require storing hidden chain-of-thought or secrets.

## 12. Metrics and evaluation linkage

The state and trace model must support evaluation at logical-execution and transition levels.

### 12.1 Outcome metrics

- task success rate and task-specific quality;
- partial completion and validated requirement coverage;
- failure and recovery rates;
- wrong-to-right and right-to-wrong recovery rates where applicable;
- calibration and uncertainty quality;
- abstention and safety rejection rates.

### 12.2 Efficiency metrics

- total measured and estimated cost, separately;
- tokens and model/provider calls;
- tool calls and retries;
- wall-clock latency and active execution time;
- coordination and migration overhead;
- abandoned/duplicated work;
- cost per successful task.

### 12.3 Runtime-policy metrics

- trigger precision/recall against independently defined opportunity labels;
- action-selection regret against feasible comparator actions;
- switch frequency and timing;
- unnecessary-switch and missed-opportunity rates;
- unsafe-proposal and safety-rejection rates;
- prediction calibration by action and architecture;
- performance under stale, missing, delayed and conflicting observations.

Report denominators, confidence intervals where appropriate, task-family breakdowns, and missing-data rates. Do not infer superiority from one aggregate score when task mix or measurement quality differs.

## 13. Contract tests and failure-injection requirements

| Test area | Scenario | Expected behavior |
|---|---|---|
| Schema | Missing identity or provenance | Reject malformed observation |
| Sequence | Duplicate event ID | Idempotent ingestion; no duplicate mutation |
| Sequence | Producer sequence gap | Mark incomplete and reconcile |
| Reordering | Out-of-order arrival | Resolve using sequence and causality |
| Clock skew | Timestamp conflicts with causal order | Preserve causal ordering |
| Snapshot | Event arrives after seal | Historical snapshot unchanged |
| Freshness | Stale progress signal | Mark stale, not current fact |
| Missingness | Missing metric versus measured zero | Preserve distinct statuses |
| Confidence | Uncalibrated score presented as probability | Reject or label uncalibrated |
| Progress | Incomparable task/architecture metrics | Do not aggregate without mapping |
| Conflict | Sources disagree | Apply field authority and record conflict |
| External effect | Timeout after submission | Unknown/reconcile; no blind replay |
| Ownership | Stale epoch attempts mutation | Reject task-affecting write |
| Resources | Parent cumulative total plus child deltas | Prevent double count |
| Resources | Retry and abandoned call | Include consumed usage once |
| Leakage | Evaluator label predates decision watermark | Exclude from online input and flag |
| Provenance | Policy version/snapshot missing | Mark decision non-reproducible |
| Correction | Measurement corrected | Append correction; preserve original |
| Determinism | Same events and aggregation version | Equivalent snapshot |
| Privacy | Secret in trace payload | Redact or reject before persistence |

Failure injection should additionally cover process restart, delayed delivery, persistence outage, partial event-store failure, producer restart/sequence reset, duplicate external callbacks, ownership-authority unavailability, and lost acknowledgement after committed write.

## 14. Implementation sequence and dependency gates

Implementation requires explicit approval and remains isolated in the RAS package.

1. **Schema and identity contracts:** stable IDs, schema versions, typed observation/event envelopes, version scopes.
2. **Append-only ingestion:** event identity, producer sequence validation, deduplication and gap handling.
3. **Canonical state and snapshot builder:** immutable snapshots, stream watermarks and quality summaries.
4. **Ownership/effect/resource projections:** authoritative ownership, external-effect status and non-overlapping accounting.
5. **Trace linkage:** execution, observation, decision, authorization, transition, effect and evaluation records.
6. **Policy input boundary:** only causally available permitted observations online; evaluator outcomes isolated.
7. **Failure-injection and contract tests:** ordering, immutability, conflict handling, privacy and reconciliation.
8. **Observability audit:** reconstruct a logical execution without secrets or hidden chain-of-thought.

Resolve deployment assumptions before selecting storage, transport and consistency mechanisms. Global ordering, transactional ownership, downstream fencing and event durability depend on runtime topology.

## 15. Open decisions

1. Which event-store and transactional persistence guarantees are available?
2. Is one event partition per logical execution sufficient, or are cross-partition causal links required?
3. Which observations are synchronously persisted versus asynchronously buffered?
4. What freshness thresholds are justified for each metric and trigger?
5. Which task families have progress measures validated across architectures?
6. Which uncertainty estimators have adequate calibration data and subgroup coverage?
7. How will ownership and effect-ledger projections reconcile with external systems?
8. Which resource measurements are authoritative, and how are billing adjustments represented?
9. What retention, redaction and access-control policy applies?
10. What minimum event history is needed for migration, policy audit and reproducibility?

These remain open. Existing SQLite persistence, checkpoint hashing and experiment ledger are useful foundations, but do not establish that all RAS consistency guarantees already exist.

## 16. Boundaries and protected components

- Design specification only; no source-code changes, tests, pilots, or experiments are authorized.
- Keep adaptive RAS separate from the fixed FourConditionRunner and C1/C2 study.
- Do not reinterpret the four-condition intervention as an adaptive runtime policy.
- Represent model switching and architecture switching as separate control dimensions.
- Do not modify or overwrite the existing OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- If local Ollama support is later approved, add isolated provider-specific files/tests using provider-agnostic interfaces.
- Preserve untracked files and unrelated research work.
- Do not log hidden chain-of-thought, credentials, or unnecessary sensitive data.
- Do not claim a design requirement is implemented until implementation and tests establish it.

## 17. Phase conclusion

Phase 78D defines a versioned runtime-state composition, typed observation provenance, per-stream ordering, immutable snapshots, event-log/materialized-view boundaries, freshness and conflict handling, trace separation, outcome-leakage prevention, and resource-accounting reconciliation.

The central design principle is that the orchestrator must act on a causally valid, provenance-aware view of execution—not an unqualified mutable summary. The system must preserve what was known at each decision point and distinguish measured facts from derived metrics, predictions, proposals, authorizations, and eventual outcomes.

**Phase status:** Design specification complete. No source code, tests, or experiments are claimed.

**Next:** Phase 78E — Runtime Monitoring, Progress Estimation, Failure Detection, and Uncertainty Measurement.
