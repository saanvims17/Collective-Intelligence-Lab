# Phase 78V — RAS Replay Engine and Dataset Builder: Component-Level Architecture, Deterministic Processing Pipeline, and Failure-Recovery Design

**Status:** Research and implementation design specification; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Depends on:** Phases 78D, 78I, 78J, 78P, 78Q, 78T, and 78U  
**Scope:** Component architecture, deterministic event replay, snapshot and decision reconstruction, outcome linking, dataset/split construction, job lifecycle, bounded processing, recovery, and atomic publication  
**Protected systems:** Existing C1 executor; OpenAI-specific executor and aggregator; frozen OpenAI pilot configuration; fixed A/B/C/D FourConditionRunner; checkpoint and budget implementations; supporting recovery study; untracked files; unrelated research

---

## 1. Purpose and research relationship

Phase 78T defined the evidence and evaluation protocol for historical replay, online shadow observation, and controlled intervention. Phase 78U defined typed schemas, canonical serialization, identity, integrity, versioning, and immutable artifact interfaces. This phase specifies how a future replay engine and dataset builder compose those contracts into an operationally reliable, deterministic, recoverable data-processing system.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

The replay engine is an evaluation and evidence-construction subsystem. It is not the RAS runtime orchestrator, does not select or switch execution architectures, and must not dispatch task actions. Its job is to reconstruct historically available decision information, apply pinned transformations, materialize replay records, link eligible outcomes, and publish auditable dataset releases.

Objectives:

1. Translate Phase 78U artifact contracts into explicit processing components and dependency boundaries.
2. Define a deterministic, bounded pipeline from immutable source traces to sealed snapshots, replay decisions, labels, memberships, splits, and manifests.
3. Specify resumable job execution without confusing replay-job checkpoints with task execution checkpoints or architecture migration packages.
4. Define idempotent processing and atomic publication under retries, crashes, duplicate delivery, and partial failure.
5. Bound compute, memory, I/O, concurrency, payload size, and operational impact.
6. Make failure, quarantine, rejection, incompleteness, and recovery visible in immutable audit records.

This is a design document only. It does not authorize source-code changes, test execution, replay jobs, shadow operation, provider calls, pilots, or experiments.

## 2. Design principles and evidence boundaries

### 2.1 Immutable inputs and append-only outputs

Source traces and accepted source events are read-only inputs. Corrections and retractions are new source records, not destructive edits. Derived artifacts are immutable once sealed. A changed replay specification, transformation, schema, or source set creates a new replay run and new artifact identities.

The replay engine must never rewrite original event payloads, historical decision snapshots, historical actions, task execution checkpoints, architecture migration packages, or previously published dataset manifests and split assignments.

### 2.2 Determinism is conditional and explicit

For fixed source artifact identities and hashes, ReplaySpec, schema versions, transformation artifacts, feature registry, eligibility rules, and deterministic environment profile, replay should produce identical canonical artifact payloads and content hashes.

Determinism does not mean:
- wall-clock creation timestamps will be identical;
- unresolved causal order can be converted into factual order;
- non-deterministic model inference can be silently invoked;
- different source revisions can be treated as the same input;
- a final-state trace proves what was available at an earlier decision boundary.

Nondeterministic fields must be excluded from canonical semantic payloads or classified as run metadata outside content identity. If a transformation is nondeterministic, it must be disabled for deterministic replay or have its seed, runtime, artifact, and limitations declared.

### 2.3 At-least-once processing, idempotent effects

Assume at-least-once stage execution: a worker may process an input more than once after retries or uncertain acknowledgements. Use stable idempotency keys, immutable artifact identities, conditional writes, and atomic publication so repeated work does not create duplicate logical effects.

Do not claim exactly-once message delivery. The target is effectively-once artifact publication for a declared logical operation, achieved through deduplication and transactional or compare-and-set publication semantics.

### 2.4 No execution side effects

Replay may read immutable artifacts and write derived artifacts to an isolated namespace. It must not invoke LLM/provider APIs, call tools or external services, execute candidate architectures, mutate live tasks, reserve or spend runtime task budgets, pause/resume/cancel/recover/migrate a task, or alter an incumbent execution path.

### 2.5 Evidence classes remain separate

Every job, artifact, and dataset must retain its evidence class: historical replay, shadow observation, controlled intervention, or simulator-derived. The builder must not merge evidence classes into one undifferentiated release. Any combined analytical view must reference separately versioned partitions and preserve their provenance.

## 3. System context and high-level architecture

### 3.1 Logical pipeline

The proposed pipeline is:

1. Job request, pinned ReplaySpec, and source trace manifest.
2. Replay Job Coordinator.
3. Source Trace Reader.
4. Event Decoder and Validator.
5. Normalizer.
6. Causal Ordering and Watermark Coordinator.
7. Correction and Retraction Resolver.
8. Snapshot Builder and Sealer.
9. Feature and Decision-Time Eligibility Materializer.
10. Replay Decision Adapter.
11. Outcome and Label Linker.
12. Dataset Membership Builder.
13. Split Assignment Builder.
14. Manifest Validator and Atomic Publisher.
15. Immutable dataset release.

Every stage emits structured audit and metrics records and may route invalid inputs to quarantine.

This is a logical decomposition, not a required deployment topology. Components may initially share one process, but their contracts and failure boundaries must remain explicit.

### 3.2 Control plane and data plane

**Control plane**
- validates requests and authorization;
- pins source manifests, ReplaySpec, schemas, and transformation artifacts;
- assigns job and partition identities;
- schedules bounded work;
- tracks lifecycle and checkpoints;
- applies retry and cancellation policy;
- controls publication eligibility;
- records operator actions.

**Data plane**
- reads and validates source artifacts;
- normalizes and orders events;
- reconstructs snapshots;
- materializes eligible features;
- runs local policy replay;
- links outcome labels;
- constructs dataset membership and splits;
- emits immutable artifacts and diagnostics.

The data plane cannot authorize its own publication.

### 3.3 Authoritative stores

The design assumes logical interfaces, not a prescribed database:
- immutable source artifact repository;
- immutable derived artifact repository;
- job metadata/state store;
- content-addressed blob store for large payloads;
- manifest/index store;
- append-only audit log;
- restricted quarantine store.

The job store is not authoritative for task execution state. The artifact repository is not the authority for runtime ownership. Replay must not read live mutable state as a substitute for pinned source artifacts.

## 4. Component responsibilities and contracts

### 4.1 Replay Job Coordinator

Validates the request and authorization; resolves the immutable source manifest; pins ReplaySpec, schemas, normalizer, state-builder, feature registry, policy, and evaluator versions; derives deterministic job and partition identities; enforces resource limits; schedules work; maintains lifecycle and resumability; prevents premature publication; and exposes cancellation/status.

Inputs: JobRequest, source manifest, ReplaySpec, execution profile, authorization context.  
Outputs: ReplayJobManifest, partition plan, stage records, terminal summary, audit events.

It must not modify source traces, infer missing facts, call providers, or dispatch runtime actions.

### 4.2 Source Trace Reader

Resolves exact source manifest membership, verifies hashes, streams bounded pages, preserves source identity and provenance, and reports missing, inaccessible, superseded, or corrupted members.

Pagination must be stable for a pinned source version; each record carries identity, schema version, hash, and provenance; rereads are safe; and the reader never silently substitutes a newer source version. A missing or corrupted required member blocks or explicitly degrades the partition under an approved rule; it is never treated as an empty trace.

### 4.3 Event Decoder and Validator

Decodes only declared schema versions and validates identity, event type, payload, timestamp semantics, source authority, and integrity. It classifies supported, unsupported, malformed, and semantically invalid events with stable reason codes.

Malformed policy-critical events are not silently dropped. Unknown major schema versions are rejected. Compatible minor versions are accepted only under Phase 78U rules.

### 4.4 Normalizer

Normalizes timestamps, units, aliases, enumerations, and structured representations under pinned rules while retaining original values and transformation provenance. Normalization must be semantics-preserving. It cannot invent producer sequences, causation links, ownership epochs, timestamps, success states, or resource values.

### 4.5 Causal Ordering and Watermark Coordinator

Groups events by task, execution, producer stream, and logical domain; validates producer-local sequences; detects gaps; preserves causal relationships; applies source authority; calculates per-stream watermarks; and identifies clock ambiguity.

It must never compare unrelated producer sequence numbers as a global clock. A deterministic tie-break may stabilize incomparable events, but ambiguity must remain explicit. A boundary may be sealed only when its declared completeness rule is satisfied or when the ReplaySpec explicitly allows a degraded snapshot with structured reasons. Missing ownership, canonical task-state, external-effect, or other critical events cannot be silently ignored.

### 4.6 Correction and Retraction Resolver

Builds correction/retraction relationships, validates references, applies pinned effective-at-boundary semantics, preserves original and correcting records, and emits a resolution ledger.

A correction available after a historical decision boundary must not alter that earlier decision-time view. Support at least: superseding correction, authority withdrawal/retraction, unresolved relationship, and conflicting correction requiring quarantine. A correction cannot be applied merely because it appears later in final trace order.

### 4.7 Snapshot Builder and Sealer

Consumes normalized, ordered, correction-resolved events; materializes distinct state domains from Phase 78D; applies pinned aggregation rules; records included event references, per-stream watermarks, source version vector, and quality; emits immutable decision-boundary snapshots; and computes canonical hashes.

Preserve separate canonical task state, observations, architecture state, ownership, external-effect view, resources, and trace references. A flattened mutable object is not acceptable.

Snapshot quality must distinguish complete, complete-with-ambiguity, degraded, retrospective-only, and rejected. Snapshot creation time does not refresh the age of included observations. Sealing does not imply global atomicity unless a consistency barrier was achieved.

### 4.8 Feature and Decision-Time Eligibility Materializer

Materializes features using pinned definitions and transformations; attaches lineage; evaluates availability at the decision boundary; computes freshness, quality, and eligibility; distinguishes missing, stale, conflicted, invalid, estimated, and valid values; and emits a versioned DecisionInputEnvelope or explicit rejection.

Phase 78Q eligibility rules are normative. Post-decision outcomes, evaluator annotations, future events, and terminal resource totals must never enter decision-time features. Missing or stale features must not receive favorable defaults. Diagnostic-only features remain excluded from policy input unless the pinned profile explicitly permits them.

### 4.9 Replay Decision Adapter

Accepts a sealed, validated DecisionInputEnvelope; loads exact pinned policy, candidate generator, estimator, calibration, and configuration artifacts; performs local policy evaluation; and records candidates, eligibility, estimates, uncertainty, proposal, abstention, and reason codes.

Hard boundary: no provider calls, tools, execution adapters, safety authorization, transition planning, dispatch, or source-execution mutation. Stochastic policy evaluation must pin deterministic seeds/runtime or be marked non-deterministic and ineligible for exact replay. Never call a live model endpoint to fill missing estimates.

A replay proposal is distinct from the historical action, authorization, and execution.

### 4.10 Outcome and Label Linker

Links outcome records using explicit task/execution/decision identity and declared horizon rules. Validates label provenance, evaluator version, and outcome timing. Preserves missing, censored, unresolved, invalidated, negative, and positive statuses distinctly.

Labels are a post-snapshot join and cannot mutate or enter decision-time input. Ambiguous joins must remain unresolved rather than using nearest timestamp or task name. Each decision-level target declares its horizon and whether it completed, was censored, or is unavailable.

### 4.11 Dataset Membership Builder

Applies versioned inclusion/exclusion criteria, selects immutable artifact identities, retains exclusion reasons and cohort metadata, constructs deterministic membership ordering/index, verifies hashes, and detects duplicate logical membership.

Membership is not merely a row count. Every member must resolve to an exact identity and hash. Membership order must be deterministic.

### 4.12 Split Assignment Builder

Applies a pinned split strategy to declared grouping keys, keeps task-family/task/execution/temporal leakage groups intact as required, pins seed and algorithm version, and emits immutable assignments and leakage audit.

It must not inspect test labels or policy outcomes to optimize splits. Changed membership, seed, or grouping rules create a new split artifact. Prior split assignments cannot be silently reused after membership changes.

### 4.13 Manifest Validator and Atomic Publisher

Validates expected outputs and references, hashes and canonical serialization, referential integrity, counts, membership, split assignment, evidence class, and completeness. Publishes only through an atomic conditional operation and emits an immutable receipt.

**Publication rule:** the DatasetManifest becomes discoverable only after every referenced artifact and blob is durable, readable, hash-verified, and all required gates pass. A manifest pointing to partially written or unverified artifacts must never be published.

### 4.14 Audit and Metrics Collector

Collects job/partition lifecycle, source coverage, schema validation, duplicates/conflicts/gaps, watermark lag, correction resolution, snapshot quality, feature eligibility, replay determinism, label linkage, membership/split counts, resource use, retries, quarantine, recovery, and publication.

Each record identifies actor/component, job, partition, stage, artifact, reason code, and timestamp. Do not store hidden chain-of-thought or unnecessary sensitive payloads.

## 5. Deterministic processing semantics

### 5.1 Pinned execution profile

Every job pins:
- source manifest identity and hash;
- ReplaySpec ID/version/hash;
- accepted source schema versions;
- decoder and normalizer versions;
- ordering, watermark, and correction policies;
- state-builder and aggregation versions;
- feature registry and eligibility versions;
- policy, candidate generator, estimator, calibration, and configuration versions;
- outcome-linkage and evaluator versions;
- membership criteria and split strategy;
- canonicalization profile;
- implementation/container digest where applicable;
- deterministic runtime profile and limitations.

A worker must not load latest versions after job start. Any semantic dependency change creates a new job identity.

### 5.2 Canonical stage ordering

For each logical task/execution partition:

1. Verify source manifest.
2. Decode and validate event schemas.
3. Normalize events.
4. Validate identity and deduplicate.
5. Order causally and calculate watermarks.
6. Resolve corrections/retractions as of each boundary.
7. Build and seal snapshots.
8. Materialize features and validate eligibility.
9. Evaluate replay decisions.
10. Link outcomes in a separate post-decision pass.
11. Build dataset membership.
12. Assign splits and run leakage audit.
13. Validate and publish the release.

Outcome linking cannot precede sealing decision-time inputs; split construction cannot precede final membership.

### 5.3 Stable ordering and deterministic aggregation

Use declared stable fields: logical partition, producer/stream identity, authoritative sequence, causal relation, source authority, valid event-time ordering, and deterministic identity tie-break for incomparable events.

Do not sort semantically by ingestion timestamp, process completion order, hash-map iteration order, locale-sensitive comparison, or worker scheduling. A tie-break is not proof of causality; ambiguity must survive into snapshots.

Aggregation functions specify input membership, ordering assumptions, null semantics, numeric precision/rounding, reduction order, conflict resolution, and output schema. Use fixed reduction order or deterministic numeric methods where floating-point non-associativity matters. If bitwise reproducibility is unavailable, state the weaker guarantee and tolerance.

### 5.4 Parallelism and partitioning

Initial partition key should be task_id, with execution_id as a subpartition when attempts must remain independent. Do not split one execution's causally related stream across workers unless a deterministic merge protocol preserves sequence, causation, corrections, and watermarks.

Within a partition, ordering and snapshot construction are logically sequential. Independent partitions may run concurrently under a bounded scheduler. Membership and split artifacts are global deterministic stages after partition outputs are sealed. Global deduplication or task-family grouping must be resolved before final publication.

### 5.5 Replay determinism levels

- **D0 — Byte deterministic:** identical canonical artifact bytes for pinned inputs and environment.
- **D1 — Semantic deterministic:** identical typed values and decisions, with permitted non-semantic metadata differences.
- **D2 — Bounded numerical reproducibility:** values agree within a prespecified tolerance.
- **D3 — Non-deterministic diagnostic:** useful for inspection but not deterministic replay evidence.

D0 or D1 should normally qualify for exact replay publication. D2 requires explicit approval and tolerance. D3 is diagnostic-only unless separately authorized. Every run records its determinism level.

## 6. Replay job lifecycle and state machine

### 6.1 Job states

Proposed states: CREATED, VALIDATING_REQUEST, PINNED, QUEUED, RUNNING, PAUSE_REQUESTED, PAUSED, RECOVERING, VALIDATING_OUTPUTS, READY_TO_PUBLISH, PUBLISHING, PUBLISHED, COMPLETED_WITH_EXCLUSIONS, FAILED, CANCEL_REQUESTED, CANCELLED, EXPIRED.

Transitions are explicit and validated by the coordinator. A worker cannot move a job directly from RUNNING to PUBLISHED. Publication is a separate coordinator operation.

### 6.2 Partition and stage states

Each partition/stage tracks PENDING, CLAIMED, RUNNING, CHECKPOINTED, RETRY_WAIT, SUCCEEDED, REJECTED, QUARANTINED, FAILED_PERMANENTLY, or CANCELLED.

A partition is complete only when all required outputs are durable and their references are committed to the job output ledger. Files produced but not committed to the ledger do not constitute a completed stage.

### 6.3 Replay job checkpoint versus task checkpoint

A replay job checkpoint records data-processing progress: pinned job identity, partition, stage, input cursor or completed range, durable intermediate artifact references, processing configuration, and integrity hashes.

It is not a task execution checkpoint, architecture migration package, runtime recovery checkpoint, representation of task ownership, or authority to resume/mutate an original execution. It belongs in a separate replay subsystem namespace.

### 6.4 Safe checkpoint boundary

Commit a stage checkpoint only after:
1. all input up to the cursor is processed;
2. corresponding outputs are durable and hash-verified;
3. deduplication and correction state needed for continuation is persisted;
4. watermark and ordering state is persisted;
5. stage output ledger is conditionally committed;
6. checkpoint references exact pinned job and stage versions.

If any condition is absent, recovery restarts from an earlier safe boundary.

### 6.5 Pause and cancellation

Pause stops scheduling new work and lets in-flight work reach safe checkpoint boundaries. Hard cancellation may terminate workers; uncommitted outputs are orphaned and excluded from published membership.

Cancellation cannot interrupt atomic manifest publication halfway. If publication began, the coordinator reads the publication key and verifies its hash before reporting CANCELLED or PUBLISHED.

## 7. Idempotency, artifact writes, and atomic publication

### 7.1 Stable operation keys

Derive idempotency keys from semantic inputs, not attempt number. Bind replay_job_id, partition_id, stage_id, input artifact identity/hash or exact range, pinned transformation version, and output artifact type/schema version.

Retries of the same logical operation reuse the same key. Changed inputs or transformation versions create a new key.

### 7.2 Artifact write protocol

1. Compute deterministic logical artifact identity.
2. Serialize using pinned canonicalization.
3. Compute content hash.
4. Write immutable content or verify existing content at the same address.
5. Verify durability according to repository guarantees.
6. Conditionally insert artifact metadata and operation key.
7. If the key exists, return the existing artifact only when hashes match.
8. If the key exists with a different hash, raise an integrity conflict and quarantine.

Never overwrite a different payload under the same logical identity.

### 7.3 Atomic publication protocol

**Prepare**
- assemble candidate manifest in an unpublished namespace;
- verify every referenced artifact/blob;
- verify membership and split assignment;
- verify counts, evidence class, schema versions, and hashes;
- ensure no required partition remains incomplete;
- compute canonical manifest bytes and hash.

**Commit**
- publish using a transactional insert or compare-and-set on a unique release key;
- bind release key to manifest identity/hash;
- write immutable publication receipt;
- expose release only after commit.

**Resolve uncertain commit**
- after crash, read release key;
- if it points to the same manifest hash, publication succeeded;
- if absent, retry the same idempotent commit;
- if it points to a different hash, stop and reconcile.

Do not publish a mutable latest pointer before immutable release commit. Any latest alias is a separate compare-and-set operation referencing a verified release.

### 7.4 Orphan artifacts

Crashes may leave immutable artifacts not referenced by a committed manifest. They are uncommitted orphans, not published data. Retain temporarily for diagnosis/recovery under quotas. Garbage-collect only after proving no active job, checkpoint, manifest, or audit record references them.

## 8. Failure taxonomy and recovery behavior

### 8.1 Failure classes

| Class | Examples | Default response |
|---|---|---|
| Transient infrastructure | Temporary storage/network failure, worker eviction | Bounded retry with backoff |
| Input availability | Missing object, revoked permission | Block partition; report failure |
| Integrity | Hash mismatch, same key with different bytes | Quarantine; no success retry |
| Schema/compatibility | Unsupported major schema, invalid payload | Reject or quarantine |
| Ordering/causality | Sequence gap, conflicting authority | Hold boundary or explicit degradation |
| Correction conflict | Missing target, conflicting retractions | Quarantine affected chain/partition |
| Transformation | Deterministic code exception | Fail; retry only if transient |
| Resource limit | Memory, payload, disk, or time limit | Backpressure, pause, or fail |
| Policy replay | Missing pinned artifact, unsupported runtime | Typed rejection; no live provider fallback |
| Label linkage | Ambiguous join, incomplete horizon | Preserve unresolved/censored status |
| Publication | Missing artifact, hash mismatch, release conflict | Do not publish; reconcile |
| Governance/security | Authorization revoked, privacy violation | Stop; preserve audit; restrict access |

### 8.2 Retry policy

Retries are bounded by maximum attempts per stage/partition, backoff, maximum elapsed retry window, per-job retry budget, global resource budget, and retryability classification.

Do not retry deterministic schema failures indefinitely. Do not treat integrity conflicts as transient. Do not create a new logical operation key for every retry.

### 8.3 Poison events and quarantine

A poison event repeatedly blocks safe progress or violates a critical contract. Its quarantine record includes source identity/hash, job/partition, stage and validator version, reason code, minimal safe diagnostic, retry history, downstream impact, and resolution status.

Quarantine preserves source bytes by reference. A quarantined event cannot be silently excluded if its absence could change decision-time state or outcome attribution. Exclusion requires a versioned rule and explicit impact record.

### 8.4 Dead-letter handling

A dead-letter queue is an operational holding area, not a data-cleaning policy. Resolve only through an approved compatible decoder/migration, authoritative corrected artifact, documented exclusion, or job abandonment with terminal audit. Manual repair creates a new immutable artifact or ReplaySpec version; it never rewrites the original.

### 8.5 Partial failure

A job may finish with exclusions only if the ReplaySpec permits partial coverage and the manifest declares exact excluded partitions, reasons, and affected denominators. For confirmatory or policy-critical datasets, missing required partitions block publication.

A partial diagnostic release, if explicitly allowed, must have a distinct type/status and cannot be mistaken for the complete target cohort.

### 8.6 Recovery algorithm

On restart:
1. Load job manifest and verify pinned configuration hash.
2. Read latest committed job checkpoint.
3. Verify checkpoint-referenced artifacts and hashes.
4. Reconcile stage ledger against durable artifact metadata.
5. Identify completed, in-progress, orphaned, and missing ranges.
6. Resume only from the last fully committed safe boundary.
7. Reprocess uncommitted work using the same idempotency keys.
8. Compare existing outputs by content hash.
9. Rebuild downstream stages only when immutable inputs or pinned versions changed.
10. Run full release validation before publication.

If checkpoint metadata is corrupt or references unavailable artifacts, fall back to the previous verified checkpoint or restart the affected partition. Never infer completion from worker logs alone.

## 9. Backpressure, resource budgets, and isolation

### 9.1 Bounded queues

Every stage boundary has bounded queue capacity. Producers block, yield, or reduce concurrency when downstream consumers cannot keep up. Unbounded in-memory queues are prohibited.

### 9.2 Resource dimensions

Enforce per-job and global limits for worker count, concurrent partitions, CPU time, wall-clock duration, memory, batch size, bytes read/written, event count, payload size, snapshot size, feature count, correction-chain depth, retry attempts/delay, open handles, database connections, temporary storage, orphan retention, and audit volume.

Limits are pinned in the job profile. Exceeding a limit produces a typed resource-limit outcome, not silent truncation.

### 9.3 Large payloads and isolation

Store large payloads as immutable blob references with digests; stream them rather than loading full traces into memory. Enforce decoded-size and decompression-ratio limits.

Replay workloads must not share mutable budgets or execution resources with live RAS tasks. Future shadow analytics require isolated CPU, memory, storage, and network budgets. Apply artifact read/write and scheduling rate limits. The replay decision adapter makes no provider calls; remote inference violates this boundary and requires a separate design and approval.

## 10. Dataset integrity, leakage, and publication gates

### 10.1 Referential integrity

Before publication verify:
- every included artifact exists and matches its hash;
- every decision references one sealed snapshot and pinned policy;
- every feature has valid lineage and decision-time eligibility;
- every outcome link declares target, horizon, and provenance;
- every split references the exact dataset manifest hash;
- task/execution/decision relationships are valid;
- no duplicate logical membership exists;
- all source and transformation versions are pinned.

### 10.2 Temporal leakage audit

Reject or flag features sourced after the decision cutoff, outcome labels in decision inputs, future evaluator annotations, post-run resource totals used as decision-time costs, future corrections retroactively altering sealed snapshots, prohibited train/test group overlap, and split construction dependent on held-out labels.

The leakage audit is a first-class artifact, not a console warning.

### 10.3 Coverage and exclusion accounting

Report requested/found/verified source traces; events read/accepted/duplicate/rejected/quarantined/unresolved; snapshots complete/degraded/retrospective/rejected; decision opportunities eligible/ineligible; decisions emitted/failed; outcomes positive/negative/censored/missing/unresolved; members included/excluded; and split counts.

Every denominator must be explicit. Do not report only successful rows.

### 10.4 Publication gates

A complete release requires source manifest verification; acceptable terminal state for all required partitions; no unresolved integrity conflicts; snapshot/decision schema validation; declared replay determinism verification; feature lineage and eligibility validation; outcome-linkage validation; exact membership verification; split leakage audit; canonical manifest hash verification; and atomic publication receipt.

A diagnostic/partial release may use reduced gates only when explicitly authorized and clearly labeled. It cannot support confirmatory claims without protocol amendment.

## 11. Operational observability and audit completeness

### 11.1 Core metrics

**Throughput:** events/bytes read per second, partitions completed, snapshots and decisions materialized.  
**Latency:** queue wait, stage duration, end-to-end job duration, watermark wait.  
**Reliability:** retry/failure rate, checkpoint recovery success, idempotency conflict, quarantine, publication conflict, orphan volume.  
**Data quality:** source coverage, schema rejection, sequence gaps/ambiguity, late events/corrections, snapshot completeness, feature eligibility, label coverage, leakage findings.  
**Resources:** peak/average memory, CPU time, read/write bytes, temporary storage, queue depth, worker utilization.

### 11.2 Audit invariants

An auditor must reconstruct which job and partition created an artifact; exact source identities/hashes; ReplaySpec and transformation versions; stage/recovery history; input/output references; validation and exclusion reasons; content hash; and publication receipt.

Logs alone are insufficient as the sole provenance store. Critical transitions and artifact references must be durable structured records.

### 11.3 Alerting

Alert on sustained watermark stalls, repeated worker failures, rising quarantine, integrity conflicts, resource exhaustion, queue growth, missing audit records, and publication conflicts. Alerts do not authorize automatic repair or exclusion.

## 12. Security, privacy, and retention

Enforce least privilege across source reading, derived artifacts, job controls, quarantine, and publication. Separate permission to read source data from permission to publish. Treat job parameters, metadata, and audit logs as potentially sensitive. Prefer references and digests over payload duplication. Apply versioned redaction/tokenization where required. Never put credentials or private content in manifests/logs. Encrypt in transit and at rest. Restrict quarantine access. Define retention for source references, intermediate artifacts, job checkpoints, orphan objects, quarantine, and published releases. Never garbage-collect artifacts referenced by a published manifest or retained audit record.

Retention/deletion must respect legal, contractual, and benchmark-license obligations. A content hash is not access control.

## 13. Proposed additive implementation layout

Logical proposal only; these modules are not asserted to exist and are not authorized for creation.

    src/ras_replay/
      contracts/
        job.py
        partition.py
        stage.py
        checkpoint.py
        result.py
        errors.py
      coordinator/
        job_coordinator.py
        scheduler.py
        lifecycle.py
        recovery.py
        publication_gate.py
      readers/
        source_manifest_reader.py
        trace_reader.py
      processing/
        decoder.py
        validator.py
        normalizer.py
        deduplicator.py
        causal_orderer.py
        watermark_coordinator.py
        correction_resolver.py
        snapshot_builder.py
        snapshot_sealer.py
        feature_materializer.py
        eligibility_validator.py
        decision_replay.py
        outcome_linker.py
      dataset/
        membership_builder.py
        split_builder.py
        leakage_auditor.py
        manifest_builder.py
        manifest_validator.py
        publisher.py
      storage/
        artifact_reader.py
        artifact_writer.py
        job_store.py
        checkpoint_store.py
        quarantine_store.py
        content_store.py
      observability/
        audit.py
        metrics.py
        diagnostics.py
      resources/
        limits.py
        backpressure.py
        worker_pool.py

    tests/ras_replay/
      contracts/
      processing/
      determinism/
      recovery/
      idempotency/
      publication/
      resource_limits/
      leakage/
      security/

Reuse Phase 78U schema and artifact interfaces where provider-agnostic and compatible. Do not force replay job state into runtime task checkpoints or alter existing C1/C2 experiment code.

## 14. Implementation sequence and acceptance criteria

**Stage 1 — Contracts and job metadata:** typed job/partition/stage/checkpoint/error contracts, pinned dependency manifest, lifecycle validator, resource profile. Acceptance: invalid transitions rejected; dependencies pinned; job checkpoint distinct from task checkpoint/migration package.

**Stage 2 — Read-only source ingestion:** source manifest resolution, immutable trace reader, schema/integrity validation, stable pagination, source coverage. Acceptance: source artifacts unchanged; missing/corrupt artifacts block or quarantine; rereads stable.

**Stage 3 — Deterministic event pipeline:** normalization, deduplication, causal ordering, watermarking, correction resolution. Acceptance: same pinned inputs yield same output; gaps and incomparable events remain explicit; corrections do not rewrite prior boundaries.

**Stage 4 — Snapshot and feature materialization:** state projection, snapshot quality/sealing, feature lineage, eligibility. Acceptance: snapshots immutable; watermarks and event references recoverable; post-decision information excluded; missing values never become favorable defaults.

**Stage 5 — Local policy replay and label linkage:** deterministic adapter, policy pinning, separate outcome linker. Acceptance: no provider/tool/execution calls; proposal distinct from historical action/authorization/execution; joins identity- and horizon-valid; censoring preserved.

**Stage 6 — Dataset, split, and publication:** deterministic membership, leakage-resistant splits, manifest validation, atomic publication. Acceptance: exact membership verifiable; incomplete artifacts block release; uncertain commits reconciled by release-key/hash; retries do not duplicate releases.

**Stage 7 — Recovery, load, and security hardening:** restart recovery, poison quarantine, backpressure, quotas, access, retention, failure injection. Acceptance: recover from last verified boundary; retries preserve hashes; orphans not published; resource limits explicit; audit reconstructs releases.

These are planned acceptance criteria. No tests have been run in this phase.

## 15. Planned test matrix (not executed)

| Area | Scenario | Required invariant |
|---|---|---|
| Source reader | Re-read pinned manifest | Same identities and hashes |
| Source reader | Missing referenced object | Partition blocked or explicit failure |
| Schema | Unsupported major version | Reject; no silent coercion |
| Integrity | Digest mismatch | Quarantine; no policy input |
| Deduplication | Same identity and digest twice | One logical event effect |
| Deduplication | Same identity, different digest | Integrity conflict |
| Ordering | Out-of-order authoritative sequence | Stable reconstruction |
| Ordering | Incomparable events | Deterministic tie-break plus ambiguity |
| Watermark | Missing critical sequence | Hold or explicitly degrade |
| Correction | Later correction | Earlier snapshot unchanged |
| Snapshot | Event arrives after seal | Snapshot immutable |
| Feature | Post-decision label in source | Excluded from input |
| Replay | Same pinned input twice | Same declared determinism level |
| Replay | Missing policy artifact | Typed rejection; no provider fallback |
| Outcome | Ambiguous join | Unresolved, not guessed |
| Split | Task family crosses splits | Leakage audit fails |
| Checkpoint | Crash before commit | Reprocess from prior boundary |
| Checkpoint | Crash after artifact write | Idempotent reconciliation |
| Retry | Same stage retried | No duplicate logical artifact |
| Quarantine | Poison event | Source reference and reason preserved |
| Resource | Oversized payload | Explicit bounded rejection |
| Backpressure | Slow downstream | Queue remains bounded |
| Publication | Missing artifact | No release |
| Publication | Crash after commit | Read-back resolves commit |
| Publication | Conflicting concurrent release | Compare-and-set conflict |
| GC | Referenced artifact | Never deleted |
| Security | Unauthorized publish | Denied and audited |

## 16. Open design decisions

Resolve before implementation:
1. Which existing artifact repository interfaces support immutable writes and conditional metadata insertion?
2. What transaction or compare-and-set primitive is available for release publication?
3. What is the authoritative source-manifest format and how is it integrity-protected?
4. Which event types require strict watermark barriers versus degraded snapshots?
5. What source and replay retention policies apply?
6. Which task/task-family grouping keys are reliable for split leakage prevention?
7. Which deterministic runtime profile can be supported across development and CI?
8. What numerical reproducibility level is required for each transformation?
9. What maximum trace, event, snapshot, and dataset sizes are acceptable?
10. Which partition strategy fits current storage and workload topology?
11. How are schema migrations approved and pinned for historical replay?
12. Which partial diagnostic datasets, if any, may be published?
13. Who may approve quarantine resolution and exclusion criteria?
14. What operational quotas and retention windows apply?
15. How will garbage collection prove no active job, checkpoint, manifest, or audit record references an object?

These decisions require a fresh repository and deployment audit. This document does not assume the necessary storage primitives already exist.

## 17. Protected repository and experiment boundaries

- Design only; do not modify source code or tests without explicit approval.
- Do not run tests, replay jobs, pilots, benchmarks, provider calls, or experiments without explicit approval.
- Preserve existing C1 executor and provider-agnostic execution interfaces.
- Do not modify or overwrite the OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- Preserve fixed A/B/C/D FourConditionRunner as a separate predefined causal intervention.
- Preserve the supporting partial-execution recovery study and its distinct conditions.
- Replay must not execute candidate actions or mutate task state.
- Do not merge historical replay, shadow observation, controlled intervention, and simulator-derived evidence without explicit partitioning and provenance.
- Preserve untracked files and unrelated research.
- Any future local Ollama support remains in separate provider-specific files and tests, reusing shared provider-agnostic interfaces where appropriate.
- Do not claim implementation readiness, deterministic behavior, test success, or empirical results until demonstrated and verified.

## 18. Phase conclusion

Phase 78V specifies the replay engine as a bounded, deterministic, recoverable data-processing subsystem. It decomposes the pipeline from source trace reading through atomic dataset publication; defines pinned dependencies, causal ordering, correction semantics, immutable snapshots, feature eligibility, local policy replay, outcome linkage, membership, split construction, job lifecycle, resumable checkpoints, idempotent writes, quarantine, backpressure, and publication gates.

The core reliability rule is that partial processing must never masquerade as a complete dataset. The core reproducibility rule is that every output must be attributable to exact immutable inputs and pinned transformation versions. The core evidence rule is that replay proposals remain distinct from historical actions and cannot establish the causal effect of actions that were not executed.

No source code was changed, no tests were run, and no replay, shadow operation, provider call, pilot, or experiment was performed.

**Phase status:** Component architecture, deterministic processing, job lifecycle, failure recovery, resource controls, and atomic publication specified; implementation not started.

**Next:** Phase 78W — RAS Replay Engine Contract Specifications, Job/Partition State Machines, and Artifact-Level Idempotency Protocol.
