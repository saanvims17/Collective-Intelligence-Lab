# Phase 79C — Replay Persistence Contract Amendments and Minimal Vertical-Slice Boundary Specification

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78U–78Z and 79A–79B  
**Status:** Documentation-only contract refinement; no source files, tests, databases, or runtime artifacts changed or created.

## 1. Executive decision

This phase resolves the principal contract ambiguities identified in Phase 79B and reduces the first implementation target to one verifiable, synthetic persistence vertical slice.

**Recommended first slice:** create an idempotent replay job; persist one deterministic partition; acquire and reclaim its lease with monotonically increasing fencing generations; write one immutable synthetic artifact; atomically bind the logical output and append its outbox event; then prove that duplicate retries and stale workers cannot create conflicting authoritative state.

The first slice does **not** require a replay scheduler, full replay engine, outbox dispatcher, dataset release registry, automatic reconciler, background service, live traces, or provider calls.

**Authorization remains NO-GO.** This document defines what a future implementation should do. It does not authorize source changes, test execution, database creation, filesystem probes, replay jobs, or experiments.

## 2. Scope, normative language, and protected boundaries

The first adapter remains a local, single-host reference implementation using:
- one replay-specific SQLite database;
- one replay-specific local artifact root;
- bounded synthetic test workers;
- typed records and stable operation identities;
- immutable artifact writes;
- transactional metadata commits and fencing.

The terms MUST, MUST NOT, SHOULD, SHOULD NOT, and MAY are normative.

The following remain protected and out of scope for modification:
- existing experiment database and `ExperimentLedger`;
- existing task-checkpoint manager and schema;
- C1 executor and provider-agnostic execution contracts;
- fixed `FourConditionRunner` and A/B/C/D treatment semantics;
- existing budget guard and token accounting;
- OpenAI-specific executor, aggregator, and frozen pilot configuration;
- unrelated research, source, tests, configuration, artifacts, and untracked files.

All proposed code remains under the additive replay namespace:
- `research/runtime_architecture_switching/src/ras_replay/`
- `research/runtime_architecture_switching/tests/ras_replay/`

No shared component should be changed to avoid adding a replay-specific implementation.

## 3. Minimal vertical-slice boundary

### 3.1 Included capability

The initial vertical slice has one narrow end-to-end path:

1. Validate and canonicalize a synthetic replay request.
2. Create or retrieve a job using caller-scoped idempotency.
3. Persist a deterministic one-partition plan.
4. Acquire a partition lease and issue a new fencing generation.
5. Record an append-only attempt.
6. Produce a synthetic payload outside the database transaction.
7. Publish the payload into the replay-only artifact root using the approved immutable-write protocol.
8. In one SQLite transaction, verify the current fencing generation, bind the logical output, transition the partition to committed, and append its outbox event.
9. Resolve a retry or uncertain acknowledgement through authoritative database reads.
10. Demonstrate that an older fencing generation cannot commit after a newer generation has been issued.

The slice should use one synthetic output type and one bounded payload-size limit. It should not introduce generic plugin registries or arbitrary user-defined stage execution.

### 3.2 Explicitly deferred

Defer the following until the core slice has passed its acceptance gates and a separate design review authorizes expansion:

- multi-partition scheduling and parallel orchestration;
- full replay-stage DAG execution and dependency scheduling;
- outbox delivery/dispatch and external consumers;
- dataset release registry and release publication;
- full dataset manifest construction and split/leakage validation;
- background workers, daemons, queues, and distributed coordination;
- automatic orphan deletion or garbage collection;
- broad autonomous reconciliation;
- backup/restore automation;
- cloud, network filesystem, and multi-host support;
- live trace ingestion, offline policy evaluation, shadow operation, pilots, or experiments.

A narrow diagnostic query for orphan artifacts MAY be added later, but the first slice must not delete or mutate orphan files.

### 3.3 Minimum schema for the slice

The first migration should create only these tables:

| Table | Included purpose |
|---|---|
| `schema_migrations` | Migration version, stable migration ID, checksum, and applied timestamp. |
| `replay_jobs` | Immutable request identity and minimal job lifecycle state. |
| `replay_partitions` | Deterministic partition identity, state version, lease owner/expiry, and fencing generation. |
| `replay_attempts` | Append-only attempt identity, worker, attempt number, and fencing generation. |
| `replay_outputs` | Authoritative logical output-to-artifact binding. |
| `replay_outbox` | Transactionally appended event record for committed output. |

Defer `replay_releases` and any other tables not required by the vertical slice. Do not create unused schema “for future-proofing.” Schema expansion must use a later additive, checksummed migration.

## 4. Canonical serialization contract — C1

### 4.1 Accepted value model

Canonical request, metadata, and event payloads MUST be composed only of:
- null;
- booleans;
- signed integers within the explicitly declared supported range;
- finite decimal-free JSON numbers only if the contract explicitly chooses a binary64 policy; otherwise floating-point values are rejected;
- Unicode strings;
- arrays with order preserved;
- objects with string keys only.

**Recommended initial rule:** reject all floating-point values in identity-bearing records. Represent decimal quantities as normalized decimal strings with a schema-defined grammar. This avoids ambiguity around negative zero, exponent formatting, and binary floating-point rendering.

Reject NaN, positive/negative infinity, non-string object keys, unsupported Python objects, duplicate object keys during parsing, and integers outside the declared range.

### 4.2 String and timestamp rules

- Encode canonical bytes as UTF-8 without a byte-order mark.
- Do not apply implicit Unicode normalization. Distinct code-point sequences remain distinct inputs.
- Preserve array order.
- Sort object keys by Unicode code-point ordering as defined by the implementation contract; test non-ASCII key fixtures.
- Persist timestamps as UTC RFC 3339 strings with a fixed precision and trailing `Z`.
- Timestamps are audit metadata and MUST NOT be included in deterministic request/artifact identity unless they are explicitly part of the semantic request.
- Distinguish absent optional fields from explicit null. Schema validation determines whether omission is allowed; canonicalization must not silently insert or remove fields.

### 4.3 Canonical bytes and digest domain

Define a replay-specific canonicalization version, initially `ras-replay-json-v1`. The digest input MUST be domain-separated:

`SHA256(UTF8("ras-replay-json-v1") || 0x00 || canonical_json_bytes)`

Store the canonicalization version beside each digest-bearing artifact/record. A future canonicalization change creates a new version; it must not reinterpret old digests.

Canonicalization is deterministic within the declared implementation contract. Do not claim cross-language canonical JSON compatibility unless a separate standard and conformance suite are adopted.

### 4.4 Required conformance fixtures

Before implementation acceptance, fixtures must cover:
- object-key ordering;
- nested arrays and objects;
- UTF-8 and non-ASCII strings;
- empty string, empty array, empty object, and null;
- absent optional field versus explicit null;
- integer boundaries;
- rejected floats, NaN, and infinities;
- duplicate keys at parse boundaries;
- timestamp format and precision;
- canonicalization-version domain separation.

## 5. Stable identities and idempotency — C2

### 5.1 Job request identity

The caller supplies:
- `idempotency_scope`: stable caller/workflow namespace;
- `idempotency_key`: stable request key;
- canonical request bytes and `request_digest`.

Uniqueness is `(idempotency_scope, idempotency_key)`.

On create:
- no existing key: create the job;
- existing key and identical request digest: return the existing job unchanged;
- existing key and different request digest: return `IDEMPOTENCY_CONFLICT`;
- never update the original request or silently allocate a second job for the same scoped key.

The job ID may be a generated opaque identifier; it must not be used as a substitute for request idempotency.

### 5.2 Partition identity

The partition key is derived from the immutable partition-plan version and canonical partition descriptor. The uniqueness constraint is `(job_id, partition_key)`. A retry cannot change partition membership under the same job.

### 5.3 Operation identity

For the first slice, define:

`operation_key = SHA256(domain || job_id || partition_id || stage_id || logical_output_key || operation_schema_version)`

Each component must be encoded unambiguously (for example, length-prefixed UTF-8 fields) rather than joined with an ambiguous delimiter. `stage_id` and `logical_output_key` are fixed by the synthetic slice contract.

A retry of the same logical operation MUST derive the same operation key. A semantic change MUST change an explicitly versioned input.

### 5.4 Artifact identity

Use content-addressed identity:

`artifact_key = "sha256/" + content_sha256`

The artifact key identifies bytes only. It does not encode provenance. Provenance remains in the authoritative output row.

Identical bytes MAY be referenced by more than one logical output. The logical output identity remains unique per job, partition, stage, and logical output key.

### 5.5 Conflict behavior

- Same operation key and same digest/length/provenance identity: idempotent success after authoritative read-back.
- Same operation key and different digest: `OPERATION_CONTENT_CONFLICT`; do not overwrite.
- Same logical output key and different operation key: `LOGICAL_OUTPUT_CONFLICT`; quarantine or fail the attempt according to the declared error policy.
- Same content digest but different provenance: bytes may be reused, but provenance records remain distinct.
- Artifact exists without output row: uncommitted orphan; never report it as a committed output.

## 6. SQLite connection and transaction contract — C3

### 6.1 Operating envelope

The first adapter supports one host and one local SQLite database file. It uses a conservative, explicitly configured worker bound and bounded writer contention. It does not claim unrestricted concurrent writes.

Before implementation, the specification must record candidate values for:
- SQLite journal mode;
- synchronous mode;
- busy timeout;
- retry count and backoff ceiling;
- maximum active worker processes;
- maximum transaction duration.

These values are configuration decisions, not universal constants. The actual effective PRAGMA values and runtime version must be captured in an approved capability record.

Foreign-key enforcement MUST be enabled and verified on every connection. Connection creation MUST apply the same declared policy consistently.

### 6.2 Transaction ownership

Repository methods own their transactions. Callers MUST NOT pass an already-active connection or compose nested transaction scopes implicitly.

Use a write transaction that acquires the writer reservation before reading mutable values used for compare-and-set. The exact Python SQLite API and migration primitive must be selected for the supported runtime and tested; do not assume implicit transaction behavior.

No filesystem I/O, hashing of large payloads, network call, provider call, or user callback may occur while a SQLite write transaction is open.

### 6.3 Atomic output commit

The authoritative output commit is one database transaction:

1. Read the partition row under the write transaction.
2. Verify the partition is in a committable state.
3. Verify the attempt ID and supplied fencing generation match the current durable generation.
4. Verify expected state version / transition preconditions.
5. Insert the immutable output row under its unique operation and logical-output constraints.
6. Transition the partition to `COMMITTED` and increment its state version.
7. Insert the outbox event in the same transaction.
8. Commit.

Any failure rolls back all metadata changes. A blob written before this transaction may remain orphaned; it is not authoritative until the transaction commits.

### 6.4 Busy and uncertain-commit behavior

Retry only classified transient lock/busy failures, with a finite attempt budget and bounded backoff. Do not retry integrity, schema, constraint, or deterministic-conflict errors as if they were transient.

If the client loses confirmation around commit:
- do not blindly repeat with a new operation identity;
- query by stable operation key and logical output key;
- verify digest, byte length, fencing generation, and provenance identity;
- return success only if the authoritative row matches exactly;
- return conflict or unresolved status otherwise.

### 6.5 Migration behavior

Each migration has an immutable ID, ordered version, and checksum over exact migration bytes. A checksum mismatch for an already applied migration is a hard stop.

The migration runner must:
- verify current schema version before applying;
- use a driver/API sequence whose transaction semantics are verified on the target runtime;
- record the migration row in the same atomic migration unit where supported;
- refuse unknown future schema versions;
- refuse destructive downgrade;
- leave the database unavailable to repository operations if migration outcome is uncertain until an authoritative schema check resolves it.

The exact migration execution primitive is a pre-implementation decision and acceptance test, not an assumed property.

## 7. Lease and fencing contract — C4

### 7.1 Authority model

Lease expiry is a liveness mechanism. Fencing generation is the safety mechanism.

Each successful lease acquisition or reclaim increments `fencing_generation` transactionally. The returned token is the new generation. The attempt row records the generation it received.

A worker may continue computing after lease expiry, but it MUST NOT commit authoritative output unless its generation still equals the current partition generation at commit time.

### 7.2 Time representation

- Persist lease expiry as UTC RFC 3339 with fixed precision.
- Use a monotonic process clock for local elapsed-duration and timeout measurement.
- Use UTC wall-clock time for persisted cross-process expiry comparison in the single-host prototype.
- Document that wall-clock adjustment can affect reclamation timing.
- Fencing prevents a clock anomaly from authorizing stale output, but a clock anomaly may delay or accelerate lease reclamation.

Do not claim robust distributed clock-skew handling. Multi-host operation is out of scope.

### 7.3 Lease operations

Acquire/reclaim MUST occur in a write transaction:
1. Read current partition status, owner, expiry, and generation.
2. Confirm the partition is eligible and lease is absent or expired according to the documented boundary.
3. Increment generation.
4. Set owner, expiry, and leased/running status.
5. Increment state version and create an append-only attempt record.
6. Commit and return the fencing token.

Renewal MUST compare owner and generation and MUST NOT change generation. A worker whose generation is stale cannot renew.

Release MUST compare owner and generation. Releasing an already superseded lease is a no-op or explicit stale-lease error; it cannot clear the newer owner's lease.

Expiry comparison uses a single documented rule. Recommended boundary: expired when `now_utc >= lease_expires_at`. Tests must cover equality and adjacent precision values.

### 7.4 Clock movement

If wall clock moves backward, reclamation may be delayed; if it moves forward, an active lease may be considered expired earlier. Neither event permits stale output commit because generation is checked transactionally. Record clock anomalies in diagnostics if detected. Do not introduce a second lease authority or infer worker death from expiry alone.

## 8. Immutable artifact publication — C5

### 8.1 Storage identity and path safety

The artifact root is dedicated to replay. Paths are derived only from validated digest keys and fixed path components; user-controlled strings are never interpolated directly into filesystem paths.

The first slice accepts a bounded payload size and a single declared media type. The content digest is computed over exact bytes.

### 8.2 Publication protocol

The proposed protocol is:
1. Create a uniquely named temporary file inside the target artifact filesystem.
2. Write all bytes and verify expected length/digest.
3. Flush userspace buffers and sync the file descriptor.
4. Publish to the content-addressed destination using a platform-supported no-overwrite atomic primitive.
5. Sync the containing directory where required by the declared platform durability contract.
6. Re-open/read and verify the final artifact before attempting metadata binding.
7. Never replace an existing destination.

The exact no-overwrite atomic primitive is platform-dependent and remains unselected until the target OS/filesystem is known and approved capability tests are performed. Do not silently substitute a check-then-rename sequence that can overwrite a competing writer.

### 8.3 Existing destination

If the destination exists:
- verify its byte length and digest;
- if identical, treat the artifact write as idempotently complete;
- if different, return an integrity/collision error and preserve the existing file;
- never overwrite or delete it.

### 8.4 Crash behavior

- Crash before publication: temporary file may remain; it is not an artifact.
- Crash after publication but before metadata commit: content-addressed orphan; retain and report, never assume committed.
- Crash after metadata commit but before acknowledgement: authoritative row read-back resolves success.
- Partial or unverifiable destination: fail closed and quarantine/diagnose; do not overwrite automatically.

No automatic garbage collection or destructive cleanup is part of the first slice.

## 9. Outbox identity and delivery semantics — C6

The first slice inserts an outbox row atomically with output binding, but does not dispatch it.

Use a stable event ID derived from:
- aggregate type;
- aggregate ID;
- aggregate version;
- event type;
- event schema version;
- stable event ordinal.

For the first vertical slice, define exactly one `OUTPUT_COMMITTED` event per output aggregate version, with ordinal zero. The unique key is:

`UNIQUE(aggregate_type, aggregate_id, aggregate_version, event_type, event_ordinal)`

The event payload includes the output ID, operation key, artifact key, content digest, byte length, and schema version. It must not contain credentials, hidden chain-of-thought, or unnecessary sensitive data.

Delivery is at-least-once if a dispatcher is added later. No exactly-once external delivery claim is permitted. Consumer idempotency is a separate future contract.

## 10. Error taxonomy and fail-closed behavior

The first slice must distinguish at least:

| Error | Meaning | Retry policy |
|---|---|---|
| `VALIDATION_ERROR` | Invalid request/record. | No retry without changed input. |
| `IDEMPOTENCY_CONFLICT` | Existing scoped key has a different request digest. | No automatic retry. |
| `VERSION_CONFLICT` | State version changed since caller read. | Re-read and make a new explicit decision. |
| `LEASE_CONFLICT` | Lease not available or ownership precondition failed. | Bounded caller retry only. |
| `STALE_FENCE` | Attempt generation is no longer current. | Never retry same attempt as owner. |
| `OPERATION_CONTENT_CONFLICT` | Same operation identity proposed different content. | No retry; investigate/quarantine. |
| `LOGICAL_OUTPUT_CONFLICT` | Logical output key already bound incompatibly. | No retry; investigate/quarantine. |
| `ARTIFACT_INTEGRITY_ERROR` | Existing/written bytes fail digest or length check. | Fail closed; preserve evidence. |
| `SCHEMA_MISMATCH` | Unknown version or migration checksum mismatch. | Stop repository operations. |
| `TRANSIENT_DATABASE_BUSY` | Bounded SQLite lock contention. | Finite classified retry. |
| `COMMIT_OUTCOME_UNKNOWN` | Acknowledgement lost around commit. | Authoritative read-back by stable identity. |
| `FILESYSTEM_CAPABILITY_UNSUPPORTED` | Required atomic/durability primitive unavailable. | Stop; do not weaken guarantees silently. |

Error messages and logs must avoid embedding sensitive payloads. Preserve structured error codes and non-sensitive digests/identifiers for diagnosis.

## 11. Minimal module and test boundary

### 11.1 Proposed first-slice modules

| Module | First-slice responsibility |
|---|---|
| `contracts/records.py` | Minimal job, partition, attempt, output, and outbox records. |
| `contracts/errors.py` | Error codes and typed failures. |
| `identity/canonical.py` | Versioned canonical bytes and digest. |
| `identity/keys.py` | Job idempotency and stable operation/event identities. |
| `persistence/protocols.py` | Narrow repository and artifact-store interfaces. |
| `persistence/sqlite_schema.py` | Initial six-table schema and checksummed migration runner. |
| `persistence/sqlite_metadata.py` | Job/partition/attempt/output/outbox transaction operations. |
| `persistence/local_artifacts.py` | Immutable content-addressed write/read/verify. |

Do not add `repositories.py`, a generic service container, a scheduler, a dispatcher, or a broad reconciler unless implementation evidence demonstrates a concrete need and a later design review approves it.

### 11.2 Proposed first-slice tests

1. Canonical serialization and digest fixtures.
2. Job idempotency: same key/same digest and same key/different digest.
3. Partition-plan identity and immutable membership.
4. Migration order/checksum/future-schema refusal in a temporary database.
5. Foreign-key and effective PRAGMA verification on every opened connection.
6. Lease acquisition, renewal, reclaim, equality-boundary expiry, and stale-fence rejection.
7. Artifact exclusive publication, identical-content retry, conflicting destination, digest/length verification, and crash-window simulation.
8. Atomic output + partition transition + outbox transaction rollback/commit.
9. Uncertain commit read-back using stable operation identity.
10. Concurrent duplicate operation and stale-worker commit attempts under bounded synthetic contention.
11. Isolation check that replay database/artifact roots are not the existing experiment/checkpoint stores.

These are proposed tests only. No tests have been created or run.

## 12. Acceptance gates

| Gate | Evidence required |
|---|---|
| V0 — Contract | Sections 4–10 approved and frozen for the implementation slice. |
| V1 — Identity | Canonical fixtures and idempotency identities deterministic. |
| V2 — Schema | Migration/checksum/future-version behavior verified on declared runtime. |
| V3 — Lease/fencing | Stale generation cannot renew, release, or commit after reclaim. |
| V4 — Artifact | No-overwrite publication and target-filesystem durability capability verified. |
| V5 — Atomic commit | Output binding, partition commit, and outbox insert succeed or roll back together. |
| V6 — Retry | Duplicate and uncertain acknowledgements resolve by stable identity without duplicate logical output. |
| V7 — Isolation | Existing experiment/checkpoint/protected components and unrelated work remain unchanged. |
| V8 — Scope | No dispatcher, release service, scheduler, GC, live trace, provider call, or replay pipeline integration. |

A design statement does not satisfy a gate. Each gate needs an approved test result or an explicit capability record. The artifact gate cannot pass without the target filesystem being identified.

## 13. Environment inputs and unresolved capability evidence

The following are still unknown and must remain visibly unknown until established:
- target operating system and filesystem type/mount behavior;
- Python and SQLite runtime versions used by the target project;
- supported SQLite journal/synchronous settings;
- busy timeout, retry budget, and worker limit;
- filesystem no-overwrite atomic publication primitive;
- directory synchronization requirements;
- actual crash-durability behavior;
- local worktree state, ignored/untracked files, and destination-path collisions.

Do not use the model/container runtime as a proxy for the user's development machine. Do not run probes to fill these gaps without explicit authorization.

## 14. Authorization and stop conditions

This phase authorizes documentation only. It does not authorize:
- creating or editing source/test files;
- modifying any existing file;
- creating a database, migration, or artifact directory;
- running tests, scripts, filesystem probes, or fault injection;
- running replay, collecting traces, or constructing datasets;
- provider/model calls, shadow mode, pilots, or experiments.

If a future explicit approval authorizes source implementation, first perform the read-only branch/worktree/path preflight from Phase 79A. If any proposed path exists, if untracked or ignored work could be affected, or if a protected component appears necessary, stop and request a separate decision. Approval to edit code does not imply approval to execute tests or create runtime data.

## 15. Relationship to the primary RAS research

This persistence slice is an enabling evaluation capability, not the primary research contribution. Once its design and implementation path are settled, the research must return to the central adaptive RAS question:
- detect deterioration of the current execution architecture;
- estimate whether a feasible alternative is likely to improve outcome;
- quantify uncertainty in counterfactual success, cost, latency, and risk;
- decide when to continue, recover, switch, or abstain;
- compare uncertainty-aware runtime adaptation (P7) against task-start selection (P4) and fixed baselines;
- prevent task-group and temporal leakage in offline replay.

No adaptive RAS implementation, policy validation, novelty proof, or empirical effectiveness claim follows from this phase.

## 16. Next phase

**Phase 79D — Replay Persistence Vertical-Slice Implementation Readiness Checklist and Change Manifest.**

Phase 79D should translate this frozen minimal-slice design into a path-by-path change manifest, dependency/import plan, and acceptance-evidence matrix. It remains documentation-only unless the user separately authorizes source changes and the relevant tests/probes.

---

**Phase 79C conclusion:** The first replay-persistence implementation should be a small synthetic job-to-output commit path with explicit identity, fencing, immutable bytes, and atomic metadata/outbox binding. Dataset releases, dispatch, scheduling, broad reconciliation, and integration are deferred. Implementation and runtime verification remain unauthorized.
