# Phase 78P — RAS Runtime Observation Pipeline, State Builder, and Architecture-Neutral Monitoring Integration Design

**Status:** Design specification complete; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Inputs:** Phases 78D–78O, especially the state/trace model, monitoring design, A1/A2 adapter contracts, and interoperability specification  
**Scope:** Architecture-neutral observation ingestion, normalization, state construction, and monitor integration

## 1. Purpose and research relationship

This phase specifies the data plane that converts execution events from architecture adapters into validated observations and immutable, policy-facing runtime-state snapshots. It connects the A1 single-agent and A2 parallel multi-agent adapters to the monitoring and decision layers without allowing architecture-specific telemetry to become misleadingly comparable.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

This phase supports the primary Runtime Architecture Switching (RAS) investigation. It does not replace RAS with a monitoring-only research question. The fixed C1-to-C2 four-condition causal study and the supporting partial-execution recovery investigation remain separate.

### 1.1 Objectives

1. Define an append-only ingestion path for adapter and subsystem events.
2. Validate identity, schema, provenance, sequence, causality, and payload integrity before events influence policy state.
3. Normalize A1/A2 telemetry into common observation contracts while retaining native detail.
4. Specify deduplication, ordering, watermarks, late events, corrections, and replay.
5. Build consistent policy-facing snapshots from independently advancing state domains.
6. Define freshness, staleness, missingness, conflict, invalidity, and source-authority semantics.
7. Integrate progress, failure, uncertainty, and resource estimators without losing their provenance.
8. Define monitor degradation and fail-closed/fail-safe behavior.
9. Keep monitoring, policy, safety authorization, and transition execution as separate responsibilities.
10. Specify a shadow-mode implementation and test plan without authorizing implementation or execution.

### 1.2 Non-goals

This document does not implement source code, select empirically validated thresholds, train an estimator, authorize live architecture switching, modify C1, change the OpenAI executor/aggregator or frozen pilot configuration, alter the four-condition runner, or run tests, pilots, benchmarks, or provider calls.

A normalized observation is not necessarily a fact about task correctness. A state snapshot is not necessarily globally atomic. A monitor alert is not a policy action. A policy proposal is not safety authorization.

## 2. Repository audit and design inputs

The branch was inspected before writing this specification.

### 2.1 Existing research artifacts

The current RAS research tree contains:
- Phase 78D: state domains, observation provenance, event/trace semantics, version dimensions, and snapshot identity.
- Phase 78E: monitoring pipeline, progress estimation, failure detection, uncertainty, trigger evidence, and monitor-quality requirements.
- Phase 78L–78N: common execution contracts, A1 adapter, and A2 adapter/coordination semantics.
- Phase 78O: shared A1/A2 execution envelope, normalized observations, architecture-native telemetry, cost comparability, and state compatibility.
- Existing C1 specification and research implementation scaffold under `research/runtime_architecture_switching/src/`.
- Existing budget, checkpoint, persistence, experiment, and adapter tests.

### 2.2 Current implementation boundary

The inspected research source tree currently exposes agent, benchmark, budget, checkpoint, persistence, and runtime-environment areas. No dedicated `src/ras/` runtime observation pipeline or state-builder implementation was found in the inspected tree. The RAS monitoring and observation documents are design specifications, not evidence that such a runtime service already exists.

The repository also contains a separate `backend/app/services/` application tree. It must not be treated as the implementation location for this research runtime without an explicit architecture decision.

The existing C1 scaffold is a fixed-step, provider-agnostic sequential executor with an OpenAI-specific adapter. The existing checkpoint and budget components belong to the established fixed experiment path. They are potential read-only integration sources or adapters; this phase does not redefine their contracts or edit them.

### 2.3 Design inputs and constraints

- Phase 78D requires separate canonical task state, observations, architecture state, ownership, external-effect ledger, resources, and traces.
- Phase 78E places monitoring between instrumentation and the policy; monitors do not authorize or execute switches.
- Phase 78O requires common A1/A2 observation envelopes and preservation of architecture-native telemetry.
- Phase 78H requires ownership epochs/fencing and explicit transition boundaries; this pipeline cannot declare a new owner.
- Phase 78I requires a single orchestrator control loop with event-driven input and reconciliation; this phase defines its observation-facing interface only.
- Existing resource accounting distinguishes reservations, measured usage, estimates, per-call/branch/segment scopes, and cumulative totals.
- No hidden chain-of-thought is required or assumed to be accessible. Only explicit, observable execution data may be ingested.

## 3. End-to-end observation pipeline

The proposed logical pipeline is:

```text
A1 / A2 adapters and instrumented subsystems
                 |
                 v
       Raw event envelope intake
                 |
                 v
      Authentication / identity /
      schema / integrity validation
                 |
                 v
       Idempotency and sequence gate
                 |
                 v
       Append-only accepted event log
                 |
                 v
      Ordering, causality, watermarking
                 |
                 v
       Architecture-specific mapping
                 |
                 v
       Common observation projection
                 |
       +---------+----------+
       |         |          |
       v         v          v
    Progress  Failure   Resource /
    features  features  coordination
       |         |          |
       +---------+----------+
                 |
                 v
       Estimation and quality labels
                 |
                 v
       Snapshot/state builder
                 |
                 v
       Immutable policy-facing state
                 |
                 v
          Runtime policy input
```

The pipeline has two distinct products:
1. **Accepted event record:** immutable record of what a producer emitted and what validation/ingestion concluded.
2. **Policy-facing state snapshot:** immutable, versioned projection of accepted events and authoritative state references at a declared consistency boundary.

A projection may be rebuilt. An accepted source event must not be silently rewritten. Corrections are represented as new events referencing the superseded event or derived observation.

## 4. Event envelope and intake contract

### 4.1 Minimum event envelope

Every event must carry the following logical fields:

| Field | Requirement |
|---|---|
| event_id | Globally unique or producer-namespaced immutable identifier |
| event_type | Versioned event discriminator |
| schema_version | Explicit contract version |
| task_id | Canonical task identity |
| logical_execution_id | Logical execution identity |
| attempt_id | Attempt/retry identity where applicable |
| architecture_instance_id | Active adapter instance, if applicable |
| segment_id | Architecture-owned segment, if applicable |
| producer_id / producer_type | Authenticated source identity |
| producer_sequence | Monotonic within the producer stream |
| occurred_at | Producer event time, with timezone |
| received_at | Ingestion-assigned UTC timestamp |
| monotonic_elapsed | Producer-local monotonic duration when available |
| causation_id | Immediate causal predecessor when known |
| correlation_id | Workflow/request correlation |
| ownership_epoch | Epoch under which event was emitted, if relevant |
| payload | Typed event-specific data |
| payload_digest | Integrity digest over canonical serialized payload |
| trace_context | Trace/span references, not hidden reasoning |

Fields that cannot be supplied must be explicitly absent/unknown according to schema rules; they must not be fabricated by the ingestion layer.

### 4.2 Event categories

Initial event families:
- execution lifecycle: created, started, step started/completed, paused, resumed, completed, failed, cancelled, timed out;
- work/requirement evidence: work item proposed, attempted, completed, validated, accepted, rejected;
- model/provider call: request prepared, submitted, response received, refused, incomplete, errored;
- tool/effect: planned, submitted, acknowledged, confirmed, failed, unknown, reconciled, compensated;
- coordination: worker spawned, worker state changed, barrier entered/released, aggregation started/completed, worker failed;
- resources: reservation created/released, usage reported, usage reconciled, cost estimate updated;
- integrity/ownership: checkpoint validated, state digest verified, ownership transfer committed, stale epoch rejected;
- monitoring: monitor heartbeat, estimator output, quality degradation, data gap, reconciliation completed.

Event types must be stable and versioned. Renaming a semantic event requires an explicit schema migration or compatibility mapping.

### 4.3 Intake validation order

The intake boundary should apply checks in this order:
1. Validate transport-level size and encoding limits.
2. Authenticate/authorize the producer identity against the task, execution, architecture instance, and event family.
3. Validate event schema and supported version.
4. Validate required identifiers and their relationships.
5. Verify payload digest and canonical serialization rules.
6. Validate producer sequence and idempotency identity.
7. Check ownership epoch and segment attribution where the event claims task-affecting authority.
8. Validate event-specific invariants and units.
9. Append the accepted event and validation result durably.
10. Publish an accepted-event reference to downstream projections.

Rejected events should be retained in a bounded quarantine/dead-letter record with rejection reason and safe metadata. Invalid data must not enter policy-facing state. Sensitive payloads should not be copied into logs unnecessarily.

### 4.4 Producer identity and authority

Producer authentication and semantic authority are different. A validly authenticated worker may report its own completion, but cannot independently commit canonical task acceptance or ownership transfer.

The pipeline must maintain an authority matrix:
- adapter: authoritative for its own lifecycle and native execution events;
- model/provider instrumentation: authoritative for returned response metadata and provider-reported usage fields;
- tool/effect adapter: authoritative for local submission and received acknowledgement; downstream confirmation may require reconciliation;
- canonical task-state store: authoritative for committed task-state version and accepted requirements;
- ownership authority: authoritative for current owner and fencing epoch;
- budget subsystem: authoritative for reservations and its own reconciled ledger; provider billing remains a separate authority;
- evaluator: authoritative for post-execution labels, never for online policy inputs during that execution.

A producer may emit a claim outside its authority. The event can be retained for audit but must be marked non-authoritative and excluded from authoritative state fields.

## 5. Deduplication, ordering, causality, and replay

### 5.1 Idempotency

Use `(producer_id, stream_id, event_id)` as the primary deduplication key, with producer sequence as a secondary consistency check. Re-delivery of the same key and same digest is an idempotent duplicate. The same key with a different digest is an integrity conflict and must be quarantined.

A duplicate must not:
- increment token or cost totals again;
- create another worker completion;
- advance lifecycle state twice;
- satisfy a task requirement twice;
- produce a second policy trigger.

### 5.2 Sequence gaps

Each producer stream maintains the highest contiguous sequence and observed gaps. A later sequence does not prove the missing event never existed.

When a gap is detected:
- record the gap and its age;
- request/retry producer replay where supported;
- mark affected projections as incomplete;
- prevent completeness-dependent decisions from treating the stream as complete;
- allow unaffected state dimensions to remain usable if their dependencies are independent.

A stream may declare a terminal sequence or explicit gap resolution. The monitor must not invent missing events.

### 5.3 Event time and ingestion time

Keep event time and received time separate. Event time supports temporal interpretation; received time supports ingestion-lag analysis. Neither should be treated as a universal total order.

Use producer-local monotonic durations for elapsed time when trustworthy. Wall-clock timestamps from different machines may be skewed. Record clock source and estimated skew bounds when available. If ordering depends on a clock comparison that exceeds the known skew tolerance, mark ordering ambiguous.

### 5.4 Causal order

Prefer explicit causation references and producer sequence over timestamp sorting. A causal edge is valid only if referenced event identity is known and the relationship is permitted by the event contract.

The pipeline may construct a partial order:
- per-producer sequence;
- explicit parent/child or request/response links;
- architecture lifecycle constraints;
- task-state commit order;
- ownership transfer order.

Do not impose a false global order over unrelated parallel worker events.

### 5.5 Watermarks

Maintain a watermark per stream and domain. A watermark states that all events up to a declared sequence/time boundary are known or explicitly accounted for according to that producer's contract.

A snapshot includes a version vector, not just one scalar sequence:
- accepted event-log partition offsets;
- per-producer contiguous sequence;
- canonical task-state version;
- architecture/segment versions;
- ownership epoch/version;
- effect-ledger version;
- resource-ledger version;
- estimator/model versions.

A global completeness watermark may be declared only when all required streams have advanced to a compatible boundary or their gaps are explicitly represented. If one worker stream is delayed, the snapshot must disclose that limitation.

### 5.6 Late events and corrections

Late events are appended and may update a new projection/snapshot. They must not rewrite the snapshot already consumed by a policy decision.

When a late event changes a derived estimate:
- retain the old estimate and its input watermark;
- append a superseding estimate with a new version;
- identify the newly included event(s);
- record whether any previous policy action could have been affected;
- do not retroactively change the historical decision input.

A correction is not equivalent to deletion. If source data must be redacted for privacy/legal reasons, use a separately governed retention/redaction procedure and preserve a minimal non-sensitive audit marker where permitted.

### 5.7 Replay semantics

Replay reconstructs projections from accepted events plus versioned projection code/configuration. Replay must be deterministic for deterministic transformations. Any nondeterministic estimator must record its model/version, parameters, random seed where relevant, and execution environment.

Replay modes:
- **forensic replay:** reconstruct exactly what a historical policy snapshot contained;
- **projection rebuild:** recompute current projections from accepted events using a specified projection version;
- **counterfactual replay:** evaluate an alternate policy offline without changing original events or decisions.

Do not mix counterfactual results into the live event stream as observed facts.

## 6. Common observation projection and A1/A2 mapping

### 6.1 Common observation contract

Each normalized observation should include:
- observation_id and metric_name;
- task_id, logical_execution_id, attempt_id;
- architecture_instance_id and segment_id;
- source_event_ids and producer identities;
- typed value and unit;
- aggregation scope/window and semantics;
- event-time interval and ingestion-time interval;
- source sequence/watermark references;
- epistemic class: OBSERVED, DERIVED, ESTIMATED, DECLARED, UNKNOWN;
- quality state: VALID, STALE, MISSING, CONFLICTED, INVALID;
- method/formula and version;
- uncertainty/calibration metadata where relevant;
- created_at and supersedes_observation_id where applicable.

Observation identity must be stable within its projection version and input lineage. A metric name alone is not an identity.

### 6.2 A1 single-agent mapping

A1 adapter events map to common concepts:
- sequential step lifecycle -> execution-step and progress evidence;
- model request/response -> provider call, latency, usage, refusal/incomplete status;
- execution state update -> candidate requirement evidence, subject to validation;
- checkpoint capture/validation -> checkpoint and integrity observations;
- C1 completion/failure -> architecture lifecycle state.

A1-native details remain available, including sequential step index, executor identity, response-chain metadata references where permitted, per-step input/output usage, and adapter-specific error class.

The observation projection must not infer that each step contributes equal progress. A1 step count is diagnostic unless a task-specific validated mapping exists.

### 6.3 A2 parallel multi-agent mapping

A2 adapter events map to common concepts:
- worker lifecycle -> branch/worker health;
- worker task evidence -> requirement evidence with worker provenance;
- coordination barriers -> synchronization state and wait duration;
- aggregator lifecycle -> aggregation stage and result provenance;
- worker/model calls -> per-worker resource and latency measurements;
- partial worker failures -> partial execution and uncertainty.

A2-native fields remain available: worker ID, role, branch attempt, fan-out group, barrier ID, aggregation input set, worker-local sequence, and per-worker resource counters.

A worker's claim that a requirement is complete is not canonical acceptance. The requirement validator must evaluate evidence against the same task-level validation rule used for A1.

### 6.4 Cross-architecture comparability

Only explicitly defined common metrics may be compared across A1/A2. Each common metric must specify:
- semantic definition;
- unit;
- scope;
- aggregation formula;
- event inclusion/exclusion rules;
- completeness requirement;
- calibration status;
- known architecture-specific measurement bias.

A1 step count and A2 worker count are not directly comparable. A2's number of responses must not be represented as equivalent to A1's sequential call count without a defined estimand.

If comparability is unvalidated, expose separate architecture-native fields and mark the common metric UNKNOWN or NOT_COMPARABLE. Do not normalize by intuition.

## 7. Source quality, freshness, and conflict semantics

### 7.1 Epistemic class

Use explicit epistemic classes:
- **OBSERVED:** directly emitted/measured by an authorized source.
- **DERIVED:** deterministic or specified computation over source observations.
- **ESTIMATED:** model- or heuristic-based estimate of an unobserved quantity.
- **DECLARED:** configuration or capability statement asserted by a producer/operator.
- **UNKNOWN:** unavailable, untrusted, or not currently inferable.

A derived value must identify its formula and source observation IDs. An estimate must identify estimator version and calibration status. Declared capabilities must not be mistaken for runtime proof.

### 7.2 Quality state

Quality is orthogonal to epistemic class:
- **VALID:** schema, authority, provenance, and freshness checks pass.
- **STALE:** previously valid, but outside its field-specific freshness window.
- **MISSING:** no usable value has been received.
- **CONFLICTED:** multiple admissible sources disagree beyond a defined tolerance or authority cannot resolve them.
- **INVALID:** schema, integrity, authority, or semantic checks fail.

Do not collapse missing and invalid. Missing may reflect delayed instrumentation; invalid means data was received but cannot be trusted.

### 7.3 Freshness policy

Freshness is metric-specific. Each field definition requires:
- expected update cadence;
- maximum age for decision use;
- stale warning age;
- whether last-known value may be displayed;
- whether stale value may be used as a conservative bound;
- dependencies affected by expiry;
- recovery/revalidation rule.

Examples:
- ownership epoch: read from authoritative transactional source at each safety-sensitive transition; cached values are advisory only;
- worker heartbeat: short TTL while a worker is expected to be active;
- task requirements: remain valid until superseded by a canonical task-state commit or invalidated evidence;
- provider usage: immutable once reconciled for a specific call, but aggregate totals may remain incomplete while calls are unresolved;
- external-effect status: UNKNOWN/RECONCILIATION_REQUIRED persists until downstream evidence resolves it; do not expire it into success or failure.

No universal TTL should be applied to all observations.

### 7.4 Conflicting sources

Conflict resolution must be field-specific and authority-aware:
1. identify whether sources are measuring the same semantic quantity and interval;
2. compare source authority and measurement scope;
3. check unit conversion, clock skew, aggregation, and version differences;
4. apply a predeclared reconciliation rule if one exists;
5. otherwise retain both values and mark CONFLICTED.

Never average contradictory authoritative facts merely to produce one number. If policy-critical state is conflicted, mark the corresponding decision feature unavailable and require conservative policy behavior.

### 7.5 Missingness and unknown values

Represent missingness explicitly with reason codes such as NOT_EMITTED, NOT_YET_RECEIVED, UNSUPPORTED_BY_ADAPTER, REDACTED, SOURCE_UNAVAILABLE, VALIDATION_REJECTED, and NOT_APPLICABLE.

Do not substitute zero for missing usage, zero failures, zero remaining work, or zero uncertainty. Zero is a measured value; missing is not.

## 8. State builder and policy-facing snapshot

### 8.1 Responsibility

The state builder is a deterministic projection/orchestration component. It:
- reads accepted events and authoritative state references;
- selects eligible observations according to versioned projection rules;
- invokes or consumes versioned feature estimators;
- reconciles per-domain watermarks and freshness;
- produces a typed immutable snapshot;
- records included/excluded source references and quality limitations.

It does not:
- choose an architecture;
- trigger a switch;
- authorize an action;
- execute/cancel an architecture;
- mutate canonical task state;
- declare external effects confirmed;
- modify ownership.

### 8.2 Snapshot composition

A policy-facing snapshot contains:
1. **Identity:** snapshot ID, task ID, logical execution ID, attempt ID.
2. **Task state:** canonical task-state version, task requirement graph reference/digest, validated progress and unresolved requirements.
3. **Observations:** selected normalized observations, source lineage, quality and freshness.
4. **Architecture state:** architecture family, instance, segment, lifecycle, topology summary and adapter version.
5. **Ownership:** authoritative owner reference, ownership epoch and consistency version.
6. **External effects:** unresolved and reconciled effect references; no silent omission of UNKNOWN effects.
7. **Resources:** reservations, measured deltas, cumulative totals, estimates, unresolved calls and accounting watermark.
8. **Uncertainty:** target-specific estimates, intervals, estimator version and calibration metadata.
9. **Monitoring health:** stream lag, missing streams, monitor health, projection lag and degraded-mode flags.
10. **Consistency:** per-domain version vector, watermarks, snapshot cut and atomicity classification.
11. **Provenance:** projection version, source event IDs, estimator versions, schema versions and integrity digest.

### 8.3 Snapshot consistency classes

Every snapshot must declare one of:
- **TRANSACTIONAL:** all required state domains were read under a shared transaction or equivalent atomic snapshot mechanism.
- **BARRIERED:** a coordinated barrier established a consistent cut across required producers/domains.
- **VERSIONED_BEST_EFFORT:** domains were read independently; exact global simultaneity is not guaranteed, but each included version/watermark is explicit.
- **DEGRADED:** one or more required domains are unavailable, stale, conflicted, or incomplete.

Do not label a best-effort snapshot atomic. A2 parallel worker streams are not globally synchronized merely because the aggregator has completed.

### 8.4 Snapshot sealing

Snapshot sealing should:
- validate all required fields and declared quality states;
- freeze the version vector and source references;
- calculate a canonical content digest;
- persist the snapshot or its durable immutable reference;
- append a snapshot-created trace event;
- expose the sealed snapshot to the policy.

If persistence fails, do not hand the policy an apparently durable snapshot. A clearly marked ephemeral snapshot may be used only in a separately approved non-production diagnostic mode and must not authorize a transition.

### 8.5 Snapshot rebuilds

A rebuilt snapshot receives a new ID and projection version. It may include late events absent from an earlier snapshot. The old snapshot remains the exact record of the policy's historical information set.

## 9. Progress, failure, uncertainty, and resource estimator integration

### 9.1 Progress

Progress estimators consume requirement evidence, not raw activity counters alone. They must distinguish attempted, completed-unverified, validated, accepted, rejected, and unknown requirements.

Each progress result records:
- task family and requirement schema version;
- numerator/denominator or explicit graph aggregation;
- weighting rule if any;
- evidence references;
- measurement interval;
- estimator version;
- uncertainty interval or qualitative limitations;
- cross-architecture comparability status.

If the benchmark task has no validated progress mapping, return UNKNOWN/NOT_COMPARABLE rather than a fabricated percentage.

### 9.2 Failure and health

Failure detectors consume validated lifecycle and error events. They distinguish:
- transient provider/tool error;
- malformed output or schema violation;
- timeout/rate limit;
- worker/branch failure;
- coordination stall/deadlock;
- state/checkpoint integrity failure;
- external-effect uncertainty;
- budget exhaustion;
- monitor/ingestion failure.

A detector output is an ESTIMATED or DERIVED observation, not an instruction to recover or switch.

### 9.3 Uncertainty

Uncertainty estimates must identify their target and calibration. Do not blend:
- uncertainty about task success;
- uncertainty about progress;
- uncertainty about whether a remote operation completed;
- uncertainty about event completeness;
- uncertainty about source reliability.

The state builder preserves each as a separate typed feature. An unavailable calibration reference is visible to the policy and evaluator.

### 9.4 Resource accounting

Resource projection must preserve:
- reservation vs actual usage;
- measured vs estimated;
- cumulative counter vs interval delta;
- per-call, per-worker, per-branch, per-segment, transition, and logical-execution scope;
- direct provider-reported usage vs local estimates;
- known vs unresolved/ambiguous requests.

Aggregation rules:
1. Prefer reconciled leaf-level usage records for distinct calls.
2. Sum disjoint worker/call deltas only when scopes do not overlap.
3. Never add a cumulative parent total to child totals already included in that parent.
4. Do not count a duplicate event twice.
5. Retain reservations separately; release/reconcile according to the budget subsystem's own state machine.
6. Preserve ambiguous request reservations and unresolved usage rather than assuming zero cost.
7. Record migration, coordination, aggregation, and monitor overhead separately from task-generation usage.

The existing budget guard remains authoritative for its own reservation/condition ledger. This observation layer consumes read-only snapshots or an additive adapter; it must not create a second spend authority.

## 10. Monitor health and degraded-mode behavior

### 10.1 Health dimensions

Track independently:
- producer heartbeat and stream lag;
- sequence gaps and replay backlog;
- event validation/rejection rate;
- deduplication conflicts;
- projection processing lag;
- state-store availability and read consistency;
- estimator availability and version compatibility;
- trace persistence health;
- clock-skew estimate;
- resource reconciliation backlog;
- snapshot sealing latency and failure rate.

A single green/healthy flag is insufficient. Expose individual dimensions and an overall conservative readiness classification.

### 10.2 Failure handling

| Failure | Required behavior |
|---|---|
| Producer stream missing | Mark affected observations MISSING/STALE; preserve gap; do not infer no activity |
| Corrupted event/digest mismatch | Quarantine; do not project; emit integrity alert |
| Duplicate event | Idempotently ignore identical duplicate; quarantine conflicting duplicate |
| Sequence gap | Mark stream incomplete; request replay if supported; disclose watermark limitation |
| Late event | Append; rebuild a new snapshot; preserve old snapshot |
| Clock skew | Prefer sequence/causality; mark time-derived ordering uncertain |
| Monitor restart | Restore durable offsets/watermarks; replay idempotently before declaring caught up |
| State store unavailable | Do not seal a durable snapshot; expose monitor degraded state |
| Trace persistence failure | Do not claim audit-complete decision input; disable transition-eligible state |
| Estimator unavailable | Mark estimate UNKNOWN; retain observed facts |
| Conflicting authoritative state | Mark CONFLICTED; require authoritative reconciliation |
| Resource reconciliation lag | Preserve reservations and unresolved usage; do not report final cost |
| Ownership read unavailable | No transition authorization; cached owner is advisory only |

### 10.3 Fail-safe policy interface

The monitor publishes a readiness envelope with:
- snapshot quality;
- required-domain completeness;
- stale/conflicted critical fields;
- unresolved event gaps;
- trace durability;
- ownership freshness;
- resource reconciliation status.

The policy may still use degraded snapshots for non-mutating diagnostics if configured. The independent safety gate must reject any action whose preconditions require unavailable or conflicted state. Monitoring does not implement the safety gate.

### 10.4 Recovery after monitor failure

On restart:
1. load durable consumer offsets and projection versions;
2. validate schema and persisted state;
3. replay accepted events idempotently from the last committed offset;
4. rebuild derived projections;
5. reconcile producer sequence gaps;
6. compare rebuilt digests with stored snapshots where deterministic;
7. publish caught-up status only after declared recovery conditions pass.

If replay cannot reconstruct a required projection, retain DEGRADED status and require operator/reconciliation intervention.

## 11. Shadow-mode integration and observability overhead

The first integration should run in shadow mode:
- A1/A2 adapters emit events into the pipeline.
- The state builder produces snapshots.
- Candidate policy inputs and proposed actions may be recorded offline.
- No action is dispatched and no execution ownership changes.
- Existing execution behavior remains unchanged.

Shadow mode must measure:
- event volume and bytes;
- ingestion and projection latency;
- CPU/memory/storage overhead;
- trace write amplification;
- snapshot sealing latency;
- event loss/gap rate;
- estimator runtime and failure rate;
- impact on task execution latency;
- resource-accounting discrepancy.

Do not assume monitoring is free. Report monitor overhead separately and include it in end-to-end cost/latency accounting where the research estimand requires it.

The first shadow-mode evaluation should use synthetic or replayed events and mocked adapter sources. Live model/provider requests are not necessary to validate the event/state machinery and are not authorized by this specification.

## 12. Proposed additive module structure

The following is a proposed future structure, not a claim that these files currently exist:

```text
research/runtime_architecture_switching/src/ras/
  __init__.py
  events/
    __init__.py
    envelope.py
    validation.py
    idempotency.py
    ordering.py
    watermarks.py
    replay.py
    quarantine.py
  observations/
    __init__.py
    schema.py
    quality.py
    freshness.py
    authority.py
    projection.py
    a1_mapping.py
    a2_mapping.py
  state/
    __init__.py
    builder.py
    snapshot.py
    consistency.py
    version_vector.py
    digest.py
  monitoring/
    __init__.py
    health.py
    progress_adapter.py
    failure_adapter.py
    uncertainty_adapter.py
    resource_adapter.py
    readiness.py
  ports/
    event_store.py
    state_store.py
    clock.py
    estimator.py
    trace_sink.py

research/runtime_architecture_switching/tests/ras/
  test_event_envelope.py
  test_event_validation.py
  test_idempotency.py
  test_ordering_and_watermarks.py
  test_late_events_and_replay.py
  test_observation_quality.py
  test_freshness_and_authority.py
  test_a1_a2_mapping.py
  test_resource_projection.py
  test_snapshot_consistency.py
  test_state_builder.py
  test_monitor_degradation.py
  test_shadow_mode.py
```

Module boundaries:
- `events` owns event acceptance and ordering, not task policy.
- `observations` owns semantic projection and quality labels.
- `state` owns immutable policy-facing snapshot construction.
- `monitoring` adapts estimators and readiness signals; it does not execute actions.
- `ports` define provider/storage-independent interfaces.
- A1/A2 adapters publish through stable ports and retain native payload references.

Do not move or rename existing C1, OpenAI, aggregator, budget, checkpoint, or persistence files as part of this work.

## 13. Implementation sequence and acceptance gates

Implementation should proceed in gated increments:

1. **Contract freeze:** review event, observation, quality, and snapshot schemas; resolve identifiers, authority, retention, and versioning.
2. **Pure validation layer:** implement schema validation, digest verification, idempotency, and deterministic normalization without external services.
3. **In-memory event log:** test ordering, sequence gaps, duplicate/conflict handling, late events, and replay.
4. **A1/A2 mapping:** add isolated adapter projections and retain architecture-native telemetry.
5. **Resource projection:** integrate read-only budget/usage snapshots and prove no double counting.
6. **State builder:** construct immutable version-vector snapshots with explicit consistency classes.
7. **Monitor adapters:** connect progress, failure, uncertainty, and health outputs with calibration provenance.
8. **Durable stores:** add event/state/trace persistence behind ports; validate restart and replay.
9. **Shadow-mode wiring:** connect adapters without dispatching policy actions.
10. **Evidence review:** assess data quality, missingness, latency, overhead, and cross-architecture metric comparability before any live-policy gate.

No later gate is automatically authorized by completion of an earlier one.

## 14. Planned test and verification strategy

Tests below are planned only; none were run for this phase.

### 14.1 Contract and property tests

- required identifiers, schema versions, units, and enum values validate;
- malformed or unsupported schemas are rejected without crashing ingestion;
- identical duplicate events are idempotent;
- same event identity with different payload digest is quarantined;
- producer sequences detect gaps, duplicates, and reordering;
- independent streams are not falsely globally ordered;
- causation references must resolve or remain explicitly pending;
- replay produces deterministic projections for deterministic transforms;
- corrections append superseding observations rather than mutate prior snapshots;
- source authority cannot be elevated by payload claims;
- missing values never silently become zero;
- field-specific freshness rules are applied consistently;
- common A1/A2 metrics share identical semantics and units;
- architecture-native fields remain available after normalization;
- cumulative counters and deltas cannot be double-counted;
- snapshot version vectors include every required domain;
- snapshot consistency class accurately reflects the read boundary;
- sealed snapshots are immutable and digest-verifiable.

### 14.2 Failure-injection tests

Simulate:
- producer crash and restart;
- delayed/reordered event delivery;
- repeated event delivery;
- event corruption;
- sequence gap that never resolves;
- skewed producer clocks;
- state-store outage during snapshot construction;
- trace sink outage;
- estimator timeout or incompatible version;
- resource ledger lag;
- worker failure while another worker continues;
- late A2 worker completion after aggregation;
- monitor restart during event replay;
- ownership epoch change between snapshot creation and safety check.

Expected result: no fabricated completeness, no duplicate resource charges, no historical snapshot mutation, and no transition-eligible readiness when required integrity/ownership/trace conditions are unavailable.

### 14.3 Integration and shadow-mode checks

- A1-only execution produces a complete common snapshot plus A1-native details.
- A2 execution produces a common snapshot with per-worker lineage and explicit partial-stream status.
- A1/A2 progress remains incomparable unless a validated shared requirement mapping exists.
- resource totals reconcile to the existing budget subsystem without changing its behavior;
- monitor restart rebuilds the same deterministic projection from the same accepted event set;
- shadow mode records candidate policy input but causes no architecture action or ownership transfer.

No live API calls or benchmark tasks are required for these checks.

## 15. Open decisions before implementation

1. Which event-store and state-store persistence mechanism should be used for the first prototype?
2. What is the canonical producer identity namespace across adapter instances and restarts?
3. Which fields require transactional authority reads versus versioned best-effort snapshots?
4. What event retention and redaction policy applies to raw payloads and trace metadata?
5. Which task families have a validated requirement graph and progress measure?
6. Which A2 worker events can be replayed after process restart, and for how long?
7. What exact provider usage fields are available and authoritative for each supported adapter?
8. How will resource observations represent ambiguous requests and provider-side billing corrections?
9. What are the initial field-specific freshness windows, and which require calibration?
10. What consistency barrier can be supported across A2 worker streams without materially distorting runtime?
11. What monitor overhead threshold is acceptable for shadow-mode evaluation?
12. Which snapshot fields are mandatory for policy diagnostics versus safety-critical actions?

These decisions must be recorded before production implementation. Thresholds and comparability claims require evidence, not intuition.

## 16. Protected boundaries and explicit prohibitions

This phase authorizes documentation only.

- Do not modify the existing provider-agnostic C1 executor or its execution semantics.
- Do not edit or overwrite the OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- Do not repurpose the fixed `FourConditionRunner` as the adaptive RAS orchestrator.
- Do not modify checkpoint schema/manager or budget guard as part of the observation pipeline design.
- Do not change the separate supporting recovery study.
- Do not modify unrelated files or pre-existing untracked work.
- If local Ollama or another provider is later introduced, use separate provider-specific files and tests behind shared provider-agnostic interfaces.
- Do not run tests, pilots, experiments, live API calls, or provider usage queries without explicit authorization.
- Do not infer hidden chain-of-thought or expose private internal reasoning.
- Do not label estimated, incomplete, stale, conflicted, or best-effort state as observed, complete, or atomic.
- Do not let monitoring directly select, authorize, or execute architecture switches.

## 17. Phase conclusion and next phase

Phase 78P defines the observation-to-state data plane required before adaptive RAS policy decisions can be trusted. It makes event identity, provenance, causal ordering, watermarks, quality, freshness, resource aggregation, snapshot consistency, and monitor health explicit. It also establishes the separation between accepted events, normalized observations, immutable policy snapshots, policy decisions, safety authorization, and transition execution.

The most important implementation principle is that the policy must receive not just values, but values together with their source, authority, time, completeness, uncertainty, and consistency boundary. An incomplete or conflicted observation must remain visibly incomplete or conflicted.

**Next phase: Phase 78Q — RAS Policy Input Contract, Feature Eligibility, and Decision-Time State Validation.** That phase should define how the policy consumes a sealed snapshot, which features are eligible under each quality/consistency state, how unavailable or stale features affect candidate evaluation, and how the exact decision-time input is recorded for reproducibility. It must preserve the independent safety gate and transition manager.
