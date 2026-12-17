# Phase 78W — RAS Replay Engine Contract Specifications, Job/Partition State Machines, and Artifact-Level Idempotency Protocol

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** Collective-Intelligence-Lab  
**Branch:** `research/race-v2-stochastic-simulator`  
**Status:** Design specification only; implementation and tests are not authorized by this document.

## 1. Purpose

Phase 78W converts the replay-engine component architecture in Phase 78V and the dataset/replay schemas in Phase 78U into enforceable contracts. It defines durable identities, legal state transitions, concurrency authority, idempotent side effects, crash recovery, and atomic publication.

The objective is to ensure that replaying the same immutable source evidence under the same declared configuration yields the same logical outputs, that retries do not create duplicate effects, and that incomplete or conflicting work cannot be mistaken for a published dataset.

This phase is infrastructure for offline RAS policy evaluation. It does not itself implement runtime architecture switching, establish policy effectiveness, or authorize shadow operation or experiments.

## 2. Scope and non-goals

### In scope
- Durable records for jobs, partitions, stages, attempts, checkpoints, outputs, and releases.
- Explicit job and partition state machines.
- Transition authority, concurrency control, leases, and fencing.
- Stable idempotency keys and content-addressed artifact identity.
- Stage commit, output ledger, checkpoint, retry, and reconciliation protocols.
- Atomic immutable dataset publication.
- API contracts, persistence boundaries, error taxonomy, versioning, acceptance criteria, and planned tests.

### Out of scope
- Implementing replay components or modifying repository source/tests.
- Running replay jobs, benchmarks, provider calls, shadow mode, pilots, or experiments.
- Changing the fixed C1/C2 experiment or its runner.
- Modifying existing OpenAI-specific executor, aggregator, or frozen pilot configuration.
- Treating replay determinism as proof that an adaptive policy is effective.

## 3. Design invariants

1. **Immutable source evidence:** a replay job references immutable source-event and configuration identities; it never silently follows a mutable alias.
2. **Deterministic logical identity:** equivalent canonical inputs and transformation versions produce the same logical stage and artifact identities.
3. **At-least-once execution, idempotent effects:** workers may execute more than once. The system does not claim exactly-once delivery.
4. **Fenced ownership:** only the current valid lease generation may commit a partition or stage result.
5. **Monotonic durable state:** terminal states cannot be reopened by stale workers. Recovery creates a new attempt or explicit administrative transition.
6. **Commit before advance:** downstream stages consume only committed, validated outputs.
7. **No partial publication:** consumers see either no release or one complete immutable release manifest.
8. **Content and provenance are distinct:** byte/content identity does not replace source lineage, configuration identity, or transformation provenance.
9. **Fail closed on ambiguity:** unresolved conflicts, missing lineage, invalid checksums, or uncertain state prevent publication.
10. **No silent semantic migration:** schema or transformation changes require explicit version identity and compatibility handling.

## 4. Canonical record model

All records carry a schema version, creation timestamp, and stable identifier. Timestamps are audit metadata and must not determine deterministic artifact identity.

### 4.1 ReplayJob
Required fields:
- `job_id`: stable identifier for one requested replay.
- `idempotency_key`: caller-scoped request identity.
- `source_manifest_id` and `source_manifest_digest`.
- `replay_spec_id` and canonical `replay_spec_digest`.
- `pipeline_version`, `schema_bundle_version`, and `feature_definition_version`.
- `status`, `status_version`, `created_at`, `updated_at`.
- `partition_plan_digest`, partition count, and immutable partition-plan reference.
- `cancel_requested`, terminal reason, and error summary where applicable.

The job identity is not merely a UUID: it is linked to the idempotent request and the exact immutable inputs. Reusing an idempotency key with a different canonical request digest must return a conflict, never mutate the existing job.

### 4.2 ReplayPartition
Required fields:
- `partition_id`, `job_id`, deterministic partition ordinal and key.
- Immutable input range or source-membership reference.
- `status`, `status_version`, `attempt_number`.
- `lease_owner`, `lease_expires_at`, `fencing_token`.
- Input digest, committed output references, and error classification.

Partition membership must be derived from a deterministic partition plan. A retry must not redefine the input range.

### 4.3 ReplayStage and ReplayAttempt
A stage identifies a named transformation within a pipeline version. An attempt records one execution try:
- stage and partition identity;
- attempt number and attempt ID;
- worker identity and fencing token;
- start/end timestamps;
- input and configuration digests;
- execution outcome and error class;
- provisional output references;
- committed output-ledger reference, if committed.

Attempt records are append-only. A retry creates a new attempt; it does not overwrite the previous attempt's evidence.

### 4.4 ReplayCheckpoint
A replay checkpoint records durable progress through the replay job, not the underlying task's execution checkpoint and not an architecture migration package. It includes:
- job and partition identities;
- completed stage identifiers and committed output digests;
- next eligible stage or cursor;
- checkpoint schema/version;
- source and pipeline identity;
- integrity digest.

A checkpoint may reference only committed stage outputs. It cannot make provisional output durable by assertion.

### 4.5 ReplayOutput and OutputLedger
An output record includes logical artifact key, content digest, media/schema type, byte length, immutable storage reference, producer stage/attempt, input digest, transformation version, and lineage references.

The output ledger is the authoritative record that binds a logical output key to one committed content identity and provenance tuple. A second writer proposing a different digest for the same logical key is a deterministic conflict requiring quarantine or investigation.

### 4.6 Publication and DatasetRelease
A release record contains:
- immutable release ID and release key;
- dataset schema and feature-definition versions;
- source manifest and replay-spec digests;
- ordered committed partition/output membership;
- validation report references and digests;
- split manifest and leakage-audit references;
- release manifest digest and publication timestamp.

A release must be immutable once published. Corrections produce a new release identity; they do not rewrite a prior release.

## 5. Job state machine

Canonical states:

- `CREATED`: request accepted and immutable inputs resolved.
- `PLANNED`: deterministic partition plan persisted.
- `QUEUED`: eligible for worker acquisition.
- `RUNNING`: one or more partitions are active.
- `PAUSING`: cancellation/pause request is being reconciled at safe boundaries.
- `PAUSED`: no active valid workers; committed progress retained.
- `FINALIZING`: all required partitions committed; dataset-level validations and publication are underway.
- `SUCCEEDED`: immutable release published and verified.
- `FAILED`: terminal unrecoverable failure under the declared retry policy.
- `CANCELLED`: cancellation completed without publishing a success release.
- `QUARANTINED`: integrity, provenance, or deterministic-conflict issue requires investigation.

Legal transitions:
- CREATED → PLANNED or FAILED
- PLANNED → QUEUED or FAILED
- QUEUED → RUNNING, PAUSED, CANCELLED, or FAILED
- RUNNING → RUNNING, PAUSING, FINALIZING, FAILED, or QUARANTINED
- PAUSING → PAUSED, CANCELLED, FAILED, or QUARANTINED
- PAUSED → QUEUED, CANCELLED, or FAILED
- FINALIZING → SUCCEEDED, FAILED, or QUARANTINED

Terminal states are immutable. A rerun after failure or cancellation is a new job with explicit lineage to the prior job. An operator may not directly set SUCCEEDED; only the publication protocol can do so after manifest verification.

## 6. Partition state machine

Canonical states:
- `PENDING`
- `LEASED`
- `RUNNING`
- `RETRY_WAIT`
- `COMMITTING`
- `COMMITTED`
- `FAILED`
- `QUARANTINED`
- `CANCELLED`

Legal transitions:
- PENDING → LEASED or CANCELLED
- LEASED → RUNNING, PENDING (lease safely released), or RETRY_WAIT
- RUNNING → COMMITTING, RETRY_WAIT, FAILED, or QUARANTINED
- COMMITTING → COMMITTED, RETRY_WAIT, or QUARANTINED
- RETRY_WAIT → LEASED, FAILED, or CANCELLED

COMMITTED, FAILED, QUARANTINED, and CANCELLED are terminal for that partition execution. A retry from RETRY_WAIT increments attempt number and obtains a new fencing token. Reprocessing a committed partition requires a new job or explicitly versioned replay specification.

## 7. Transition authority and concurrency

The durable job/partition store is the authority for state transitions. Workers may request transitions but cannot unilaterally assert them.

Every mutable record update uses optimistic concurrency:
- caller supplies the expected `status_version`;
- storage performs compare-and-set;
- successful transition increments the version;
- stale versions receive `VERSION_CONFLICT`.

Partition leases use monotonically increasing fencing tokens. Lease expiry alone does not prove that a worker stopped. Every commit checks the current fencing token against the durable partition record. A stale worker may finish computation but cannot commit after a newer lease generation has been issued.

Lease renewal must be bounded and observable. The system must distinguish lease expiry, worker loss, and uncertain worker status. Concurrent duplicate attempts may occur; only one attempt can win the commit compare-and-set for a logical output.

## 8. Idempotency and artifact identity

### 8.1 Request idempotency
The request key is scoped by caller/tenant and operation. Store the canonical request digest with the key. Same key + same digest returns the existing job. Same key + different digest returns `IDEMPOTENCY_CONFLICT`.

### 8.2 Stage idempotency key
A stage idempotency key is derived from canonical serialization of:
- source job/replay identity;
- partition identity and immutable input digest;
- stage name and stage implementation version;
- relevant configuration digest;
- schema and feature-definition versions;
- deterministic seed, if the stage is stochastic and seed-controlled.

Do not include worker ID, attempt number, wall-clock timestamps, or retry count in the logical stage key.

### 8.3 Artifact identity
Separate:
- **Logical key:** what output is expected in the pipeline.
- **Content digest:** hash of canonical output bytes.
- **Provenance identity:** source, stage, configuration, schema, and lineage tuple.
- **Storage locator:** where immutable bytes are stored.

Identical bytes may be deduplicated, but two provenance records must not be merged merely because their content digests match.

Canonicalization must specify encoding, key ordering, numeric representation, Unicode normalization, null handling, and newline policy. Hash the exact canonical byte sequence. Hash algorithm and canonicalization version are explicit metadata.

### 8.4 Conditional immutable writes
Write artifacts under content-addressed or otherwise immutable keys using conditional create semantics. If the object already exists, verify its digest and length before treating the write as successful. Never overwrite an existing object at the same immutable key.

A logical output ledger binding is committed with compare-and-set. If the logical key is already bound to the same content and provenance identity, treat the operation as idempotent success. If it is bound to a different digest or incompatible provenance, raise a conflict and quarantine the affected work.

## 9. Stage commit protocol

A stage attempt follows this protocol:

1. Read committed upstream outputs and verify their digests.
2. Acquire/validate the partition lease and fencing token.
3. Compute output in attempt-scoped temporary storage.
4. Canonicalize and validate output; calculate content digest and lineage.
5. Write immutable artifact bytes conditionally.
6. Verify persisted bytes against the expected digest.
7. Atomically compare-and-set the logical output ledger entry, including fencing token and expected prior state.
8. Mark the attempt committed and advance partition stage progress in a durable transaction or equivalent recoverable protocol.
9. Emit an append-only commit event through a transactional outbox or a reconciliation-safe equivalent.

If the storage system cannot atomically update the output ledger and partition progress together, define the ledger as the source of truth and make partition progress reconstructible from committed ledger entries. Never rely on a non-transactional sequence without a reconciliation algorithm.

## 10. Crash windows and retry semantics

| Crash window | Durable evidence | Recovery behavior |
|---|---|---|
| Before temporary output | Attempt started only | Expire/retry attempt |
| During temporary write | Incomplete attempt-scoped object | Ignore or garbage-collect after retention window |
| After immutable artifact write, before ledger commit | Orphan immutable artifact | Verify and reuse only if identity/provenance match; otherwise retain as orphan |
| After ledger commit, before partition status update | Ledger proves stage commit | Reconcile partition progress from ledger |
| After commit, before acknowledgement | Commit may have succeeded | Read ledger by idempotency key; do not recompute blindly |
| After all partitions, before release publication | Complete partition evidence, no release | Resume validation/finalization |
| After manifest write, before job success update | Manifest may exist | Verify manifest and release-key CAS; finalize idempotently |

Retries must be bounded by a declared retry policy and error classification. Deterministic validation errors should not be retried indefinitely. Transient infrastructure errors may be retried with bounded backoff. Integrity mismatches, conflicting logical outputs, and lineage violations must be quarantined rather than retried as ordinary transient failures.

## 11. Atomic publication protocol

Publication is a separate authority boundary.

1. Confirm every required partition is COMMITTED.
2. Resolve the exact expected output membership from the immutable partition plan and output ledger.
3. Verify artifact existence, content digest, schema, lineage, and completeness.
4. Run dataset-level referential, temporal, split, and leakage validations.
5. Construct a canonical immutable release manifest.
6. Write the manifest using conditional create.
7. Compare-and-set the release key from absent to the new immutable release ID.
8. Read back and verify the release manifest and referenced artifacts.
9. Transition the job to SUCCEEDED.

If the release key already points to the same manifest digest, treat publication as idempotent success. If it points to a different digest, do not overwrite; quarantine or create a new explicitly versioned release key after review. A manifest object without a successful release-key binding is an unpublished candidate, not a dataset release.

Consumers resolve datasets only through committed release-key bindings, never by listing object storage or reading provisional paths.

## 12. Recovery and reconciliation algorithms

### 12.1 Job reconciler
- Load job and immutable partition plan.
- Compare durable partition states with committed output-ledger evidence.
- Repair only derivable progress fields using version-checked updates.
- Identify expired leases and issue new fencing generations before retry.
- Detect impossible combinations (e.g. job SUCCEEDED without a verified release) and quarantine.
- Resume finalization only when all required partitions are committed.

### 12.2 Partition reconciler
- Read current lease generation and stage ledger.
- Reconstruct last committed stage from ledger, not worker memory.
- Ignore stale attempt completion messages.
- Retry only uncommitted stages under a new attempt and fencing token.
- Never replace a committed logical output with a different digest.

### 12.3 Publication reconciler
- Search by deterministic release identity, not broad object listing alone.
- Verify candidate manifest and all referenced outputs.
- Complete a missing release-key binding only when all validation evidence and expected compare-and-set conditions hold.
- Treat conflicting bindings or missing artifacts as quarantine conditions.

All reconciliation actions are auditable, idempotent, and bounded. Manual repair requires an explicit reason, actor, before/after evidence, and immutable audit event.

## 13. API contract boundaries

The implementation should expose typed operations equivalent to:

- `create_or_get_job(request, idempotency_key)`
- `persist_partition_plan(job_id, expected_version, plan)`
- `acquire_partition_lease(partition_id, worker_id, ttl)`
- `renew_partition_lease(partition_id, fencing_token, ttl)`
- `record_attempt_start(partition_id, fencing_token, stage_id)`
- `write_immutable_artifact(logical_key, content, provenance)`
- `commit_stage_output(logical_key, expected_version, fencing_token, artifact_ref)`
- `checkpoint_partition(partition_id, expected_version)`
- `request_pause_or_cancel(job_id, expected_version)`
- `reconcile_job(job_id)`
- `validate_release(job_id)`
- `publish_release(job_id, expected_release_key_state)`
- `resolve_published_release(release_key)`

These are logical contracts, not claims that corresponding functions already exist. Storage adapters must document their transactional and conditional-write guarantees. API responses must distinguish accepted, committed, already-committed, conflict, retryable failure, permanent failure, and quarantined outcomes.

## 14. Error taxonomy

Minimum stable error classes:
- `VERSION_CONFLICT`
- `IDEMPOTENCY_CONFLICT`
- `LEASE_EXPIRED`
- `FENCING_TOKEN_STALE`
- `INPUT_DIGEST_MISMATCH`
- `ARTIFACT_DIGEST_MISMATCH`
- `OUTPUT_LEDGER_CONFLICT`
- `SCHEMA_INCOMPATIBLE`
- `LINEAGE_INVALID`
- `PARTITION_INCOMPLETE`
- `PUBLICATION_CONFLICT`
- `RETRY_EXHAUSTED`
- `SOURCE_UNAVAILABLE`
- `QUARANTINE_REQUIRED`

Errors include retryability, affected identity, safe recovery hint, and correlation/trace identity. Do not expose secrets or sensitive source payloads in error messages.

## 15. Persistence and transaction boundaries

Minimum durable boundaries:
- Job request and idempotency-key binding.
- Immutable partition plan.
- Versioned job/partition state.
- Lease generation and fencing token.
- Append-only attempt history.
- Immutable artifact bytes and metadata.
- Output ledger logical-key binding.
- Checkpoint references to committed outputs.
- Validation reports.
- Immutable release manifest.
- Release-key compare-and-set binding.
- Append-only audit/outbox events.

Use transactional storage for compare-and-set state changes where available. Where object storage and metadata storage cannot share a transaction, use immutable writes, authoritative metadata bindings, outbox/reconciliation patterns, and explicit orphan handling.

## 16. Versioning and migration

Version independently:
- record schemas;
- canonical serialization;
- pipeline stages;
- feature definitions;
- partition-plan format;
- release manifest;
- validation rules.

A replay is reproducible only when all behavior-affecting versions and configuration digests are captured. A schema migration must be explicit and must not silently reinterpret historical artifacts. Old releases remain readable under their declared schema or through a separately versioned migration artifact.

## 17. Security, privacy, and retention

- Apply least-privilege access to source traces, artifacts, and release manifests.
- Keep credentials and provider secrets out of records and logs.
- Use scoped storage permissions for temporary and immutable artifacts.
- Record access and administrative repair events.
- Define retention and deletion policy for temporary objects, orphan artifacts, and sensitive source data.
- Preserve only the minimum source evidence needed for reproducibility and approved research.
- Do not publish datasets containing unreviewed sensitive data.

## 18. Planned acceptance criteria

The implementation will be considered contract-conformant only when it demonstrates:

1. Same idempotency key and same request returns the same job.
2. Same idempotency key with a different request digest is rejected.
3. Illegal state transitions are rejected.
4. Stale status versions cannot overwrite newer states.
5. Stale fencing tokens cannot commit outputs.
6. Duplicate stage execution cannot create duplicate logical effects.
7. Same logical output with conflicting content is quarantined.
8. A crash after artifact write but before ledger commit is recoverable.
9. A crash after ledger commit but before acknowledgement is resolved without duplicate commit.
10. Partition progress is reconstructible from committed ledger evidence.
11. Incomplete partitions cannot be published.
12. Publication is atomic from a consumer's perspective.
13. A conflicting release-key binding is never overwritten.
14. Reconciliation is deterministic, bounded, and auditable.
15. Replaying identical immutable inputs and versions produces identical logical artifact digests wherever deterministic processing is declared.

## 19. Planned test matrix — not executed

- State-machine transition table and property-based transition tests.
- Optimistic concurrency races for job and partition updates.
- Lease expiry, renewal, worker pause, and stale-worker fencing.
- Duplicate delivery and duplicate attempt tests.
- Idempotency-key reuse with matching and conflicting payloads.
- Canonical serialization golden tests.
- Content-addressed write collision and digest verification.
- Every crash window in Section 10 through fault injection.
- Output-ledger compare-and-set races.
- Checkpoint reconstruction from committed outputs.
- Partial partition and incomplete dataset publication rejection.
- Manifest write/release-key binding crash recovery.
- Reconciliation idempotency and boundedness.
- Schema-version compatibility and migration tests.
- Security tests for secret redaction and access boundaries.

No tests are run as part of this design phase.

## 20. Additive implementation layout

Proposed additive layout, subject to repository audit before coding:

```text
src/ras_replay/
  contracts/
    jobs.py
    partitions.py
    stages.py
    attempts.py
    checkpoints.py
    artifacts.py
    publications.py
    errors.py
  state/
    job_state_machine.py
    partition_state_machine.py
    transitions.py
    leases.py
    fencing.py
  identity/
    canonicalization.py
    idempotency.py
    artifact_identity.py
  persistence/
    job_store.py
    partition_store.py
    output_ledger.py
    artifact_store.py
    release_store.py
  execution/
    stage_commit.py
    retry_policy.py
    reconciliation.py
    publication.py
  tests/
    # Test layout belongs under the repository's established tests/ras_replay/ tree.
```

This is a proposed layout, not an assertion that these files exist. Reuse provider-agnostic interfaces where appropriate. Do not modify protected OpenAI-specific components, the fixed C1 executor/runner, checkpoint or budget implementations, untracked files, or unrelated research.

## 21. Dependencies and implementation order

1. Confirm Phase 78U schema contracts and Phase 78V component boundaries.
2. Implement canonical serialization and stable identity primitives.
3. Implement job/partition stores and compare-and-set transitions.
4. Implement leases and fencing.
5. Implement immutable artifact writes and output ledger.
6. Implement stage commit and checkpoint reconstruction.
7. Implement job/partition reconciliation.
8. Implement release validation and atomic publication.
9. Execute the approved contract and fault-injection test matrix.
10. Only then integrate the replay builder and evaluate it on approved fixtures.

## 22. Risks and unresolved decisions

- The exact transactional guarantees of the selected metadata and object stores must be verified before choosing a commit implementation.
- Lease duration and renewal cadence require workload-informed configuration; no universal value is assumed.
- Garbage collection of orphan artifacts must not race with delayed commits or reconciliation.
- Stochastic stages require explicit seed and nondeterminism policy; deterministic replay cannot be claimed where upstream model/provider behavior is uncontrolled.
- Release-key semantics must support immutable historical releases and explicit supersession.
- Partitioning strategy must preserve deterministic membership and avoid leakage across task groups or temporal splits.
- Retention policy must balance reproducibility, privacy, and storage cost.

## 23. Protected boundaries and authorization

This phase authorizes documentation only. It does not authorize source changes, tests, replay execution, provider calls, shadow mode, pilots, or experiments.

The primary research remains adaptive Runtime Architecture Switching. Replay infrastructure is supporting evaluation infrastructure, not a replacement research objective. The fixed C1-to-C2 causal study and partial-execution recovery investigation remain distinct.

Preserve all existing OpenAI-specific executor, aggregator, frozen pilot configuration, C1 executor, provider-agnostic interfaces, fixed `FourConditionRunner`, checkpoint/budget implementations, untracked files, and unrelated research. Any future implementation must be additive and must first be explicitly approved.

## 24. Completion definition and next phase

Phase 78W is complete as a design specification when its record contracts, legal state transitions, idempotency protocol, commit and publication semantics, crash recovery, reconciliation, error model, acceptance criteria, and protected boundaries have been reviewed and committed.

**Recommended next phase:** Phase 78X — Replay Engine Persistence Adapters, Transaction Boundaries, and Fault-Injection Implementation Plan. This should resolve concrete storage guarantees and implementation sequencing before code is written.

The next major research milestone after replay infrastructure is operational is to formalize runtime deterioration and switching-opportunity signals: distinguish observable execution stagnation from evidence that an alternative architecture is likely to improve the outcome. That work must feed the RAS decision policy rather than become an unrelated heuristic layer.
