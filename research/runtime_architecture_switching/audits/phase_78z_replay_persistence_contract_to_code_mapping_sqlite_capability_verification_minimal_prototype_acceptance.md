# Phase 78Z — RAS Replay Persistence Contract-to-Code Mapping, SQLite Capability Verification Plan, and Minimal Prototype Acceptance Specification

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78U, 78V, 78W, 78X, and 78Y  
**Status:** Design-only implementation specification; no source files or tests were changed or executed.

## 1. Purpose

Phase 78Y recommended a bounded local reference architecture consisting of replay-specific SQLite metadata and a replay-specific immutable filesystem artifact store. Phase 78Z converts that recommendation into an implementable contract:

- exact initial metadata tables, keys, constraints, and indexes;
- adapter protocol signatures and error semantics;
- a canonical artifact and filesystem layout;
- transaction and fencing rules;
- deterministic operation identities;
- a focused synthetic fault-injection plan;
- a staged vertical-slice implementation order;
- acceptance criteria and explicit non-goals.

This phase does not claim that SQLite or the local filesystem has passed the required capability tests. It specifies how those properties must be verified before the adapter can be considered conformant.

The primary RAS research question remains adaptive selection and switching of execution architectures based on task requirements and runtime observations. Replay persistence is supporting evaluation infrastructure, not the research contribution itself.

## 2. Scope and constraints

### In scope
- A single-host, local-development reference implementation.
- One replay coordinator and a bounded number of worker processes.
- Replay metadata stored in a dedicated SQLite database file.
- Immutable replay payloads stored in a dedicated local filesystem root.
- Synthetic fixtures only for persistence verification.
- Explicit recovery from uncertain acknowledgements and process interruption.

### Out of scope
- Multi-host workers or shared network filesystems.
- Production/high-availability guarantees.
- Cloud object storage or PostgreSQL adapters.
- Queue brokers and distributed scheduling.
- Live trace collection, shadow mode, LLM/provider calls, pilots, or experiments.
- Connecting the replay persistence layer to the full replay pipeline before persistence conformance.

### Authorization boundary
This document authorizes design only. Source-code changes, test execution, database creation/migration, replay jobs, provider calls, and experiments remain unauthorized unless explicitly approved.

## 3. Normative terms and operating envelope

**MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT**, and **MAY** are normative.

The first adapter is intentionally limited to:
- one local host;
- a local filesystem with documented atomic-create behavior;
- SQLite on a supported local filesystem;
- a single metadata database file;
- one authoritative metadata writer transaction at a time, with multiple readers and competing writer processes handled through SQLite locking and bounded retry;
- no assumption that a SQLite database on NFS/SMB or a synchronized folder is safe.

The prototype must declare and enforce a maximum number of active workers and bounded database busy timeout/retry. It must not claim that SQLite provides unrestricted concurrent writes.

## 4. Repository contract mapping

### 4.1 Existing foundations to preserve

Observed in the branch:
- `src/persistence/database.py`: SQLite connection helper, foreign-key enabling, transaction-scoped context manager, experiment-result schema, additive column migration, and canonical JSON helper.
- `src/persistence/experiment_ledger.py`: transactional persistence for fixed A/B/C/D experiment records.
- `src/checkpoint/manager.py`: task-checkpoint exclusive-create writes and SHA-256 verification.
- `src/checkpoint/schema.py`: immutable Pydantic models with extra fields forbidden and explicit exclusion of hidden chain-of-thought/evaluator-only labels.

These are references for patterns, not dependencies to mutate.

### 4.2 New replay-only namespace

Proposed additive tree:

```text
research/runtime_architecture_switching/
  src/ras_replay/
    __init__.py
    contracts/
      records.py
      errors.py
    identity/
      canonical.py
      keys.py
    persistence/
      protocols.py
      sqlite_schema.py
      sqlite_metadata.py
      local_artifacts.py
      repositories.py
    recovery/
      reconciler.py
  tests/ras_replay/
    contracts/
    identity/
    persistence/
    recovery/
    fault_injection/
  data/                         # local runtime data; must remain untracked
    ras_replay.sqlite3
    ras_replay_artifacts/
```

This tree is proposed, not observed. It must be checked against current branch state before any approved implementation. Do not create these files in this phase.

### 4.3 Explicit non-reuse

Do not:
- add replay tables to the current experiment ledger database;
- alter `ExperimentLedger` semantics or schema;
- change the existing task checkpoint format or hash algorithm;
- reuse task checkpoint files as replay job checkpoints;
- change the C1 executor, fixed `FourConditionRunner`, budget guard, OpenAI executor/aggregator, or frozen OpenAI pilot configuration;
- change historical records or untracked files.

## 5. Initial metadata model

The first vertical slice requires six authoritative tables plus a schema-version table. It intentionally does not implement every optional logical store from Phase 78X.

### 5.1 `schema_migrations`

Purpose: track replay database schema version independently of the experiment ledger.

Fields:
- `version INTEGER PRIMARY KEY`
- `applied_at TEXT NOT NULL`
- `migration_id TEXT NOT NULL UNIQUE`
- `checksum_sha256 TEXT NOT NULL`

Rules:
- Migrations are applied in ascending order.
- A previously applied migration ID with a different checksum is a hard error.
- A migration must be transactionally applied where SQLite supports it.
- Destructive migrations are prohibited in the prototype.
- Schema version is checked before any repository operation.

### 5.2 `replay_jobs`

Fields:
- `job_id TEXT PRIMARY KEY`
- `idempotency_scope TEXT NOT NULL`
- `idempotency_key TEXT NOT NULL`
- `request_digest TEXT NOT NULL`
- `replay_spec_id TEXT NOT NULL`
- `replay_spec_version TEXT NOT NULL`
- `source_manifest_digest TEXT NOT NULL`
- `partition_plan_digest TEXT NOT NULL`
- `status TEXT NOT NULL CHECK (...)`
- `status_version INTEGER NOT NULL CHECK (status_version >= 0)`
- `created_at TEXT NOT NULL`
- `updated_at TEXT NOT NULL`
- `terminal_at TEXT`
- `error_code TEXT`
- `error_digest TEXT`

Constraints:
- `UNIQUE(idempotency_scope, idempotency_key)`
- status is one of `CREATED`, `VALIDATING`, `QUEUED`, `RUNNING`, `FINALIZING`, `SUCCEEDED`, `SUCCEEDED_WITH_EXCLUSIONS`, `FAILED`, `CANCELLED`.
- Terminal statuses cannot transition back to nonterminal statuses.
- `status_version` increments on every accepted state mutation.
- Request digest mismatch for an existing idempotency key returns an explicit conflict; it never overwrites the original job.

### 5.3 `replay_partitions`

Fields:
- `partition_id TEXT PRIMARY KEY`
- `job_id TEXT NOT NULL REFERENCES replay_jobs(job_id)`
- `partition_key TEXT NOT NULL`
- `partition_digest TEXT NOT NULL`
- `status TEXT NOT NULL`
- `status_version INTEGER NOT NULL CHECK (status_version >= 0)`
- `lease_owner TEXT`
- `lease_expires_at TEXT`
- `fencing_generation INTEGER NOT NULL DEFAULT 0 CHECK (fencing_generation >= 0)`
- `attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0)`
- `committed_cursor_json TEXT`
- `updated_at TEXT NOT NULL`

Constraints:
- `UNIQUE(job_id, partition_key)`
- Status values: `PENDING`, `LEASED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`, `QUARANTINED`.
- A non-null lease owner requires a non-null lease expiry.
- A partition in a non-leased terminal state must not retain an active lease.
- Foreign-key enforcement is enabled on every connection.
- Index `(job_id, status)` and `(status, lease_expires_at)` support bounded scans.

### 5.4 `replay_attempts`

Fields:
- `attempt_id TEXT PRIMARY KEY`
- `job_id TEXT NOT NULL REFERENCES replay_jobs(job_id)`
- `partition_id TEXT NOT NULL REFERENCES replay_partitions(partition_id)`
- `attempt_number INTEGER NOT NULL CHECK (attempt_number > 0)`
- `fencing_generation INTEGER NOT NULL CHECK (fencing_generation > 0)`
- `worker_id TEXT NOT NULL`
- `status TEXT NOT NULL`
- `started_at TEXT NOT NULL`
- `finished_at TEXT`
- `error_code TEXT`
- `error_digest TEXT`

Constraints:
- `UNIQUE(partition_id, attempt_number)`
- Attempt history is append-only; a retry inserts a new attempt.
- A stale attempt may finish computation but cannot commit authoritative output.

### 5.5 `replay_outputs`

Purpose: authoritative logical output binding and stage commit ledger.

Fields:
- `output_id TEXT PRIMARY KEY`
- `job_id TEXT NOT NULL REFERENCES replay_jobs(job_id)`
- `partition_id TEXT NOT NULL REFERENCES replay_partitions(partition_id)`
- `stage_id TEXT NOT NULL`
- `logical_output_key TEXT NOT NULL`
- `operation_key TEXT NOT NULL UNIQUE`
- `artifact_key TEXT NOT NULL`
- `content_sha256 TEXT NOT NULL`
- `byte_length INTEGER NOT NULL CHECK (byte_length >= 0)`
- `fencing_generation INTEGER NOT NULL CHECK (fencing_generation > 0)`
- `provenance_json TEXT NOT NULL`
- `committed_at TEXT NOT NULL`

Constraints:
- `UNIQUE(job_id, partition_id, stage_id, logical_output_key)`
- `operation_key` is stable across retries for the same logical stage operation.
- Output rows are immutable.
- The existence of a blob without a corresponding output row does not mean the output is committed.
- Index `(job_id, partition_id, stage_id)` supports committed-output enumeration.

### 5.6 `replay_outbox`

Fields:
- `event_id TEXT PRIMARY KEY`
- `aggregate_type TEXT NOT NULL`
- `aggregate_id TEXT NOT NULL`
- `aggregate_version INTEGER NOT NULL`
- `event_type TEXT NOT NULL`
- `event_schema_version TEXT NOT NULL`
- `operation_key TEXT NOT NULL`
- `payload_json TEXT NOT NULL`
- `created_at TEXT NOT NULL`
- `delivered_at TEXT`
- `delivery_attempts INTEGER NOT NULL DEFAULT 0 CHECK (delivery_attempts >= 0)`

Constraints:
- `UNIQUE(aggregate_type, aggregate_id, aggregate_version, event_type)`
- Pending delivery scan index on `(delivered_at, created_at)`.
- Events are append-only except delivery metadata.
- Delivery is at-least-once; consumers deduplicate by `event_id`.
- The outbox is not the authoritative job/output/release state.

### 5.7 `replay_releases`

Fields:
- `release_key TEXT PRIMARY KEY`
- `release_id TEXT NOT NULL UNIQUE`
- `job_id TEXT NOT NULL REFERENCES replay_jobs(job_id)`
- `manifest_artifact_key TEXT NOT NULL`
- `manifest_sha256 TEXT NOT NULL`
- `release_version INTEGER NOT NULL CHECK (release_version > 0)`
- `published_at TEXT NOT NULL`

Rules:
- A release key is bound once in the initial prototype.
- Conflicting manifest digest for an existing release key is a hard conflict.
- Consumer-facing resolution queries this table; consumers do not discover releases by listing filesystem paths.
- If mutable aliases are needed later, introduce a separately versioned pointer table with compare-and-set semantics. Do not overload immutable release identity.

### 5.8 Deliberately deferred tables

Do not add these to the first vertical slice without a demonstrated need:
- separate audit projection tables;
- generalized quarantine registry;
- distributed scheduler/queue tables;
- artifact reference-count tables;
- multi-tenant access-control tables;
- policy decision/outcome domain tables already defined in 78U;
- generalized dataset split/cohort tables.

The initial prototype can record quarantine and reconciliation outcomes through explicit job/attempt status and append-only audit/outbox events. A dedicated registry can follow when semantics are concrete.

## 6. SQL and transaction requirements

The exact DDL must be authored in implementation only after approval. The constraints above are normative; illustrative SQL is not a substitute for migration tests.

### 6.1 Connection configuration

Each connection must:
- enable `PRAGMA foreign_keys = ON`;
- set an explicit bounded busy timeout;
- set a declared synchronous/durability mode;
- use an explicitly selected journal mode;
- be created and closed within a repository operation or transaction scope;
- avoid sharing a connection object across worker threads/processes.

WAL may be evaluated for the local prototype, but must not be enabled by assumption. The chosen journal mode and `synchronous` setting must be recorded in the capability manifest and tested on the target filesystem. The implementation must not silently change journal mode at runtime.

### 6.2 Write transactions

Use an explicit write-transaction strategy that acquires SQLite's writer reservation before reading values used for a compare-and-set. `BEGIN IMMEDIATE` is the proposed default for lease acquisition, state transitions, output binding, and release binding.

A transaction must:
1. read authoritative current state;
2. validate expected status/version/fencing generation;
3. perform conditional mutation;
4. append the outbox event in the same transaction when required;
5. commit;
6. return success only after commit is acknowledged or an authoritative lookup resolves uncertainty.

No network or filesystem I/O occurs while holding a SQLite write transaction.

### 6.3 Compare-and-set pattern

Every versioned transition includes a predicate on the expected version and expected state. A zero-row update is not automatically retried: the caller re-reads and classifies the result as stale, already applied, conflicting, or absent.

The fencing generation is checked in the same transaction as the output ledger insert and partition progress mutation. Application-memory checks alone are prohibited.

### 6.4 Retry policy

- Retry only transient lock/busy errors and explicitly classified transient I/O failures.
- Use bounded exponential backoff with jitter in implementation.
- Preserve the same job, operation, and idempotency keys across retries.
- Do not retry validation failures, schema mismatches, digest conflicts, or stale fencing tokens as if they were transient.
- When acknowledgement is uncertain, read authoritative state before retrying.
- After retry exhaustion, return a typed retryable/unknown result and leave reconciliation evidence; never report success speculatively.

### 6.5 SQLite capability limits

SQLite is a single-writer database. The prototype is local/single-host and bounded-concurrency only. It must not claim distributed locking, multi-host fencing, or unlimited parallel write throughput.

A future measured workload that requires sustained concurrent writers, multi-host coordination, or shared remote storage triggers a new backend review. It does not justify silently changing the current adapter.

## 7. Adapter contracts

The following signatures are language-neutral Python-oriented contracts. Exact types can be refined during implementation, but method semantics must remain stable.

### 7.1 MetadataRepository

```python
class MetadataRepository(Protocol):
    def create_job_if_absent(
        self, request: CreateReplayJob, *, now: datetime
    ) -> CreateJobResult: ...

    def get_job(self, job_id: str) -> ReplayJob | None: ...

    def transition_job(
        self, job_id: str, *, expected_version: int,
        expected_status: JobStatus, new_status: JobStatus,
        event: OutboxEvent, now: datetime
    ) -> ReplayJob: ...

    def create_partitions(
        self, job_id: str, plan: PartitionPlan, *, now: datetime
    ) -> tuple[ReplayPartition, ...]: ...

    def acquire_lease(
        self, partition_id: str, *, worker_id: str,
        lease_duration: timedelta, now: datetime
    ) -> LeaseGrant: ...

    def renew_lease(
        self, partition_id: str, *, worker_id: str,
        fencing_generation: int, lease_duration: timedelta,
        now: datetime
    ) -> LeaseGrant: ...

    def commit_output(
        self, command: CommitOutput, *, now: datetime
    ) -> CommitOutputResult: ...

    def list_expired_leases(
        self, *, cursor: str | None, limit: int, now: datetime
    ) -> Page[ExpiredLease]: ...

    def resolve_operation(self, operation_key: str) -> OutputBinding | None: ...

    def bind_release_if_absent(
        self, command: PublishRelease, *, now: datetime
    ) -> ReleaseBinding: ...
```

### 7.2 ArtifactStore

```python
class ImmutableArtifactStore(Protocol):
    def put_if_absent(
        self, *, artifact_key: str, canonical_bytes: bytes,
        expected_sha256: str
    ) -> ArtifactRef: ...

    def read(self, artifact_key: str) -> bytes: ...

    def verify(
        self, artifact_key: str, *, expected_sha256: str,
        expected_length: int
    ) -> VerificationResult: ...

    def exists(self, artifact_key: str) -> bool: ...

    def delete_unreferenced(
        self, artifact_key: str, *, gc_authorization: GcAuthorization
    ) -> DeleteResult: ...
```

Deletion is not required for the first vertical slice. If present later, it must be reference-aware and use a separate garbage-collection authorization protocol. The initial adapter may deliberately omit deletion.

### 7.3 OutboxRepository

```python
class OutboxRepository(Protocol):
    def list_pending(
        self, *, cursor: str | None, limit: int
    ) -> Page[OutboxEvent]: ...

    def mark_delivered(
        self, event_id: str, *, expected_delivery_attempts: int,
        delivered_at: datetime
    ) -> bool: ...
```

### 7.4 Error taxonomy

Use typed domain errors, not raw SQLite exception strings as the public contract:
- `IdempotencyConflict`
- `AlreadyExists`
- `NotFound`
- `StaleVersion`
- `StaleFencingToken`
- `LeaseUnavailable`
- `LogicalOutputConflict`
- `ArtifactDigestMismatch`
- `ArtifactMissing`
- `SchemaVersionMismatch`
- `IntegrityViolation`
- `RetryableStorageBusy`
- `StorageUnavailable`
- `CommitOutcomeUnknown`
- `PublicationConflict`

Map low-level errors to these classes while retaining a safe diagnostic cause. Do not expose raw filesystem paths, secrets, or full source payloads in error messages.

## 8. Stable identity and canonical payload rules

### 8.1 Operation identity

A stage operation key must be derived from a versioned tuple, for example:
`job_id + partition_id + stage_id + logical_output_key + stage_input_digest + stage_implementation_version`.

The exact encoding must be unambiguous and domain-separated before hashing. Do not concatenate raw values without length-prefixing or canonical structured encoding.

The operation key is stable across retries of the same intended stage operation. A changed input digest or implementation version creates a different operation identity.

### 8.2 Artifact key

Use a content-addressed key such as:
`sha256/<first-two-hex>/<full-lowercase-sha256>`.

The key is a storage locator, not an authorization token. Verify digest and byte length on read when required by the caller.

### 8.3 Canonicalization

Replay canonicalization must be a new versioned module and must not change the existing checkpoint hash behavior.

Initial canonical JSON profile requirements:
- UTF-8 bytes;
- sorted object keys;
- compact separators;
- no NaN or infinity;
- explicit treatment of negative zero;
- deterministic decimal/float policy;
- normalized Unicode policy;
- no implicit conversion of datetimes or enums;
- schema validation before serialization;
- canonicalization profile ID stored with artifact metadata.

If exact cross-language canonical JSON is required, select and pin a formal canonicalization standard during implementation rather than assuming Python's `json.dumps` output is universally canonical.

## 9. Local filesystem artifact protocol

### 9.1 Directory layout

```text
data/ras_replay_artifacts/
  tmp/
    <attempt_id>/
  blobs/
    sha256/
      <first-two-hex>/
        <digest>
  manifests/
    candidates/
    releases/
  quarantine/
```

All paths are constructed from validated opaque IDs or lowercase digests. Reject path traversal, absolute paths, separators in identifiers, symlink escapes, and unexpected file types. Resolve the configured root once and ensure all writes remain beneath it.

### 9.2 Conditional immutable write

The implementation must not write directly to a final content-addressed path using a normal overwrite-capable open.

Proposed protocol on a supported local filesystem:
1. Validate canonical bytes and recompute SHA-256.
2. Create a unique temporary file under the same filesystem.
3. Write all bytes, flush, and fsync the file.
4. Close the temporary file.
5. Atomically create the final name without replacement using a platform-verified primitive (for example, an exclusive hard-link/create operation on the same filesystem).
6. If the destination already exists, verify its length and digest; return idempotent success only if identical.
7. Fsync the containing directory where supported and required by the declared durability profile.
8. Remove the temporary name.
9. Fsync the temporary directory after cleanup where supported.

The exact atomic-create primitive and directory-fsync behavior are platform-dependent and must be capability-tested on the actual target OS/filesystem. If no safe conditional-create primitive is available, the adapter must fail closed rather than fall back to overwrite.

### 9.3 Crash recovery

- Crash before final binding: temporary file is uncommitted and may be quarantined/cleaned after a conservative age and ownership check.
- Crash after final blob creation but before metadata output binding: blob is an orphan candidate, not a committed output.
- Crash after metadata binding but before acknowledgement: resolve by operation key; if binding and digest match, return already committed.
- Digest mismatch at an existing content key: integrity incident; never overwrite or silently repair.
- Missing blob for a committed output row: integrity incident; quarantine affected release/job and prevent publication/consumption.

### 9.4 Garbage collection

No automatic garbage collection in the first vertical slice. Orphan cleanup is initially a dry-run report. Deletion requires:
- authoritative scan of all output and release references;
- retention grace period;
- no active writer/lease;
- a GC authorization record;
- recheck immediately before deletion;
- append-only deletion evidence.

## 10. Transaction recipes

### T1 — Idempotent job creation

One SQLite write transaction:
1. Look up `(idempotency_scope, idempotency_key)`.
2. If present and request digest matches, return the existing job.
3. If present and digest differs, raise `IdempotencyConflict`.
4. Otherwise insert job and job-created outbox event.
5. Commit and return job.

A lost acknowledgement is resolved by the same idempotency lookup.

### T2 — Partition plan persistence

One transaction inserts the immutable partition plan and all partition rows. The plan digest is pinned on the job. Repeating the same plan is idempotent; a different plan for the same job is a conflict.

### T3 — Lease acquisition

Use a write transaction:
1. Read partition state.
2. Confirm status is eligible and prior lease is absent/expired under the declared clock rule.
3. Increment fencing generation.
4. Assign worker and expiry.
5. Increment status version and attempt count.
6. Insert append-only attempt row.
7. Insert outbox event.
8. Commit.

The returned fencing generation is included in every subsequent commit command. A stale worker cannot win by writing later.

### T4 — Output commit

Outside the metadata transaction:
1. Canonicalize payload.
2. Compute digest and stable operation key.
3. Put immutable blob conditionally.
4. Verify blob digest/length.

Inside one metadata write transaction:
1. Resolve existing operation key.
2. If existing binding matches all immutable fields, return already committed.
3. If conflicting, raise `LogicalOutputConflict`.
4. Read current partition lease/fencing generation.
5. Require matching current fencing generation and eligible partition state.
6. Insert output ledger row.
7. Update committed cursor/progress and partition version.
8. Append stage-committed outbox event.
9. Commit.

If commit acknowledgement is uncertain, resolve by operation key. Do not create a new operation key.

### T5 — Release binding

Outside the transaction, write and verify the immutable candidate manifest. Inside one metadata transaction:
1. Verify job is eligible for finalization.
2. Verify required partition/output completion from authoritative metadata.
3. Verify candidate manifest digest is the expected immutable digest.
4. Insert release binding if absent.
5. Append release-published outbox event.
6. Set job terminal success and append job-state event.
7. Commit.

If the release key already exists with the same release identity/digest, return idempotent success. If it differs, fail with publication conflict.

## 11. Capability verification plan

The following properties are unverified and must be tested before claiming conformance.

| Capability | Verification method | Required evidence |
|---|---|---|
| Foreign-key enforcement | Open fresh connections and attempt invalid child insert | Rejected on every connection |
| Unique idempotency key | Competing create requests | Exactly one logical job; same digest resolves same job |
| Transaction rollback | Inject exception before commit | No partial job/outbox or output/progress state |
| CAS under contention | Two processes update same expected version | One succeeds; other observes stale version |
| Fencing enforcement | Old and new lease generations race to commit | Only current generation binds output |
| Busy/locked handling | Hold writer lock and issue bounded operation | Typed retryable result within deadline |
| WAL/journal behavior | Exercise chosen mode on target filesystem | Mode and limitations documented; no unsupported claims |
| Durability profile | Process termination at defined write boundaries | Recovery matches declared durability guarantee |
| Immutable artifact creation | Concurrent writers target same digest | One final object; all successful callers verify identical bytes |
| Partial artifact write | Inject failure before final create | No final path appears valid |
| Existing digest conflict | Seed corrupt bytes at expected content key | Hard integrity failure; no overwrite |
| Directory durability | Crash/restart test on target platform | Behavior documented; unsupported platform marked |
| Uncertain metadata acknowledgement | Commit then simulate lost response | Lookup resolves committed/absent/conflict correctly |
| Outbox atomicity | Fail transaction around state/outbox insertion | Both present or both absent |
| Release atomicity | Crash before/after release binding | Consumer resolves only bound, verified release |
| Migration checksum | Reapply same and altered migration | Same is idempotent; altered checksum fails |

Do not interpret process-kill tests as proof of power-loss safety. Power-loss claims require a suitable environment and explicit methodology.

## 12. Minimal synthetic fault-injection matrix

The first acceptance suite should use synthetic records and temporary directories only.

| ID | Injection point | Expected invariant |
|---|---|---|
| F01 | Crash before job transaction commit | No job or outbox event |
| F02 | Lose create-job acknowledgement after commit | Idempotency lookup returns original job |
| F03 | Reuse idempotency key with different digest | Conflict; original job unchanged |
| F04 | Crash during partition-plan transaction | No partial partition plan |
| F05 | Two workers acquire same available lease | At most one current fencing generation |
| F06 | Old worker commits after lease takeover | Stale fencing token rejected |
| F07 | Crash while writing temporary artifact | No final immutable artifact |
| F08 | Crash after final blob creation, before ledger binding | Orphan blob; no committed output |
| F09 | Lose output-commit acknowledgement after commit | Operation-key lookup returns matching binding |
| F10 | Retry output commit with same operation key and payload | Idempotent success; one logical output |
| F11 | Retry same logical output with different digest | Hard conflict; original binding unchanged |
| F12 | Fail before outbox transaction commit | State change and outbox both absent |
| F13 | Crash after outbox delivery before marking delivered | Duplicate delivery tolerated by event ID |
| F14 | Crash after candidate manifest write before release binding | Candidate remains unpublished |
| F15 | Crash after release binding before response | Release resolution returns committed immutable release |
| F16 | Corrupt a referenced blob | Verification fails; release is not consumable |
| F17 | Attempt path traversal through artifact key | Rejected before filesystem access |
| F18 | Migration checksum mismatch | Startup fails closed |
| F19 | Database busy beyond retry deadline | Bounded typed failure; no false success |
| F20 | Crash during orphan-cleanup dry run | No artifact deletion occurs |

Each test must assert durable state by reopening the database and artifact store through fresh repository instances. In-memory state, log messages, and mocked method return values are not sufficient evidence.

## 13. Minimal vertical-slice implementation sequence

Implementation must be approved separately. Once approved, the smallest defensible sequence is:

### Slice 1 — Contracts and canonical identity
- Define frozen typed records and domain errors.
- Define canonicalization profile and deterministic operation keys.
- Add schema/version contract tests.
- Do not integrate replay processing.

### Slice 2 — SQLite schema and metadata adapter
- Add replay-only database path and migration system.
- Implement job creation, partition creation, CAS transition, lease acquisition/renewal.
- Add isolated transaction, uniqueness, and contention tests.
- Confirm no existing experiment database is opened or modified.

### Slice 3 — Immutable artifact adapter
- Add safe path mapping and conditional immutable writes.
- Add digest verification and temporary-file recovery behavior.
- Add platform-specific capability tests.

### Slice 4 — Fenced output ledger
- Implement stable operation key, immutable blob binding, current-fence validation, output ledger, and outbox transaction.
- Add stale-worker and uncertain-acknowledgement tests.

### Slice 5 — Release registry and reconciliation
- Implement candidate validation binding, release-key insert-if-absent, reconciliation, and consumer-facing release resolution.
- Add publication crash-window tests.

### Slice 6 — Persistence conformance report
- Run the approved isolated suite.
- Record OS, filesystem, SQLite/Python versions, journal mode, synchronous mode, worker count, exact tests, results, and limitations.
- Do not connect to the replay engine until all mandatory gates pass.

## 14. Acceptance gates

### Gate A — Contract fidelity
- All metadata records and keys match the 78W/78X state and identity contracts.
- No ambiguous identity or implicit overwrite.
- All mutable transitions have explicit expected version/state.

### Gate B — Metadata correctness
- Idempotency, unique constraints, transactions, CAS, and fencing pass isolated tests.
- Busy behavior is bounded and observable.
- SQLite capability envelope is explicitly documented.

### Gate C — Artifact correctness
- Conditional immutable create is proven on the target filesystem.
- Digest and length verification work on fresh reads.
- Partial writes cannot be mistaken for final blobs.
- Path traversal and symlink escape tests pass.

### Gate D — Cross-store recovery
- Blob-before-ledger crash is recoverable as an orphan.
- Uncertain ledger acknowledgement is resolved by operation key.
- Fencing is checked inside the authoritative commit transaction.

### Gate E — Publication correctness
- Candidate manifest without registry binding is invisible to consumers.
- Release binding is immutable and idempotent.
- Missing/corrupt referenced artifact prevents release resolution/consumption.

### Gate F — Repository safety
- Existing experiment ledger and task checkpoint files remain unchanged.
- OpenAI executor/aggregator and frozen pilot configuration remain unchanged.
- Untracked files and unrelated research remain untouched.
- Runtime data remains outside Git.

### Gate G — Evidence quality
- All fault-injection outcomes are recorded from actual test runs.
- Environment and limitations are recorded.
- No claim of multi-host, power-loss, or production readiness exceeds tested evidence.

## 15. Explicit decisions and unresolved questions

1. **Target platform:** The implementation must declare the exact supported OS/filesystem. The repository has previously been used on macOS, but this phase does not assume that is the only deployment target.
2. **Journal mode:** WAL is a candidate, not a settled decision. Select after testing checkpointing, backups, locking, and target filesystem behavior.
3. **Synchronous mode:** Choose based on the explicitly declared durability target and measured cost. Do not weaken it silently.
4. **Worker count:** Define a conservative maximum for the first prototype and measure writer contention.
5. **Lease clock:** Define UTC serialization and local clock-skew assumptions. Fencing protects correctness; expiry controls liveness.
6. **Filesystem primitive:** Verify conditional final-name creation and directory fsync on the target platform.
7. **Artifact GC:** Disabled in the initial vertical slice; dry-run only.
8. **Outbox consumer:** Initial tests may use an in-process synthetic sink. A production audit service is not part of this prototype.
9. **Backup/restore:** Must be designed before any persistent dataset release is treated as durable research evidence.
10. **Scale threshold:** Define what measured throughput, storage size, or multi-host need would trigger a PostgreSQL/object-store reassessment.

## 16. Prohibited shortcuts

- Do not treat SQLite uniqueness as a substitute for fencing.
- Do not perform filesystem writes while holding a metadata write transaction.
- Do not use a process-local mutex as the only concurrency guard.
- Do not write directly to a final artifact path with overwrite semantics.
- Do not infer publication from the presence of a manifest file.
- Do not treat outbox delivery as exactly-once.
- Do not create a new operation key after an uncertain commit.
- Do not delete orphan blobs automatically in the initial prototype.
- Do not store raw prompts, hidden chain-of-thought, secrets, or evaluator-only labels in replay metadata.
- Do not add a broker, cloud service, or distributed backend without a measured requirement and separate approval.

## 17. Work not performed

- No source code was added or modified.
- No SQLite database was created, migrated, or inspected at runtime.
- No concurrency, crash, durability, or fault-injection tests were run.
- No pytest suite was executed.
- No replay job, dataset, shadow session, pilot, or experiment was run.
- No provider/API calls were made.
- No cloud or distributed storage backend was selected.

## 18. Protected boundaries and authorization

This is a design specification only. It does not authorize implementation, test execution, database migration, replay processing, shadow operation, provider calls, pilots, or experiments.

The central research remains adaptive Runtime Architecture Switching. Replay persistence is infrastructure for offline evaluation. The fixed C1-to-C2 causal study and supporting recovery investigation remain separate.

Preserve the existing OpenAI-specific executor and aggregator, frozen OpenAI pilot configuration, C1 executor, fixed `FourConditionRunner`, provider-agnostic interfaces, checkpoint and budget implementations, experiment ledger behavior, untracked files, and unrelated research. Any future source changes must be additive and explicitly approved after a fresh branch/status inspection.

## 19. Completion definition and next phase

Phase 78Z is complete as a specification when:
- exact replay-only metadata records and constraints are defined;
- adapter signatures and error semantics are explicit;
- local artifact write and recovery protocol is specified;
- transaction and fencing rules are unambiguous;
- capability verification and fault-injection matrices are testable;
- implementation slices and acceptance gates are ordered;
- protected boundaries and non-authorization are explicit.

**Recommended next phase: Phase 79A — Replay Persistence Implementation Authorization Review and Repository Change Plan.**

Phase 79A should be a decision checkpoint, not an automatic implementation. It should summarize the exact source files to be added, the protected files to remain untouched, the isolated tests proposed, and the approval required. If implementation is not explicitly authorized, continue with design review rather than changing source code.

After replay persistence is implemented and validated, return to the primary RAS research problem: detect when the current execution architecture is deteriorating, estimate the counterfactual value of feasible alternatives, and determine when the expected reliability improvement justifies transition cost and risk.
