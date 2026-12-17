# Phase 79E — Replay Persistence Field-Level Schema and SQLite Transaction Specification

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78U–78Z and 79A–79D  
**Status:** Documentation-only schema specification; no source files, tests, databases, or runtime artifacts changed or created.

## 1. Executive decision

Phase 79E defines a concrete six-table SQLite schema proposal and the transaction semantics required by the Phase 79C synthetic persistence vertical slice.

**Schema status: SPECIFIED FOR REVIEW, NOT APPROVED FOR IMPLEMENTATION.** The definitions below are the proposed first-slice contract. They resolve previously open field-level choices, but target-platform SQLite/filesystem behavior and the outstanding authorization gates remain unverified.

The first slice remains limited to:
1. one idempotent synthetic job;
2. one deterministic partition;
3. lease acquisition/reclaim with monotonically increasing fencing generation;
4. one append-only attempt record per lease generation;
5. one immutable content-addressed synthetic artifact;
6. one atomic output binding + partition commit + outbox event.

Exactly six tables are permitted:
`schema_migrations`, `replay_jobs`, `replay_partitions`, `replay_attempts`, `replay_outputs`, and `replay_outbox`.

No release registry, dispatcher, scheduler, generic reconciler, automatic GC, live trace integration, provider calls, shadow sessions, pilots, or experiments are included.

## 2. Source precedence and contract reconciliation

The controlling scope is Phase 79C, refined by the Phase 79D file manifest. Phase 78Z remains useful for field and transaction patterns, but its broader seven-table proposal and methods for lease scans, release binding, outbox delivery, and GC are not part of this first slice.

Key reconciliations:

- **Six tables only:** Phase 78Z's `replay_releases` is deferred.
- **Outbox is write-only in this slice:** no dispatcher, delivery state, delivery attempts, or consumer API. Events are durable records, not delivered messages.
- **Single partition:** no multi-partition planner or scheduler. The request carries one deterministic partition descriptor and its digest.
- **One output commit event:** the event is inserted in the same transaction as the output binding and partition transition.
- **Attempt history:** each lease acquisition creates a new attempt row. Attempt identity and generation never change; an attempt may receive one terminal outcome update.
- **No existing schema reuse:** all DDL belongs to a dedicated replay database and the additive `ras_replay` package.

If a future implementation needs broader semantics, update the design and migration plan before adding fields or tables.

## 3. Global SQLite and data conventions

### 3.1 SQLite compatibility and connection ownership

The target SQLite runtime version is not yet established. Before implementation, identify and pin the supported Python and SQLite versions and verify that all chosen SQL features are supported. Avoid relying on newer syntax until that gate is passed.

Every repository operation owns a short-lived connection or transaction-scoped connection. Connections are not shared across threads or processes. Every connection MUST:
- execute `PRAGMA foreign_keys = ON` and verify it is enabled;
- apply an explicitly configured bounded busy timeout;
- use the journal and synchronous modes selected by the target-platform capability review;
- verify the database schema version before domain operations;
- close deterministically.

Do not silently switch journal mode. WAL is not assumed. SQLite remains a single-writer, single-host reference backend.

### 3.2 Types and serialization

- Identifiers, digests, enum states, timestamps, and canonical JSON are stored as `TEXT`.
- Counters, versions, byte lengths, and fencing generations are stored as `INTEGER`.
- No SQL `REAL` values are used in identity-bearing replay records.
- Booleans, if ever needed, use `INTEGER CHECK (value IN (0,1))`; the first-slice schema needs no boolean columns.
- Timestamps are UTC RFC 3339 strings with fixed precision and trailing `Z`; use one declared precision consistently.
- JSON columns contain validated canonical UTF-8 JSON text using `ras-replay-json-v1`. JSON text is not treated as a substitute for relational constraints.
- SHA-256 values are exactly 64 lowercase hexadecimal characters.
- Opaque identifiers are non-empty bounded strings validated before SQL execution. Identifiers must not contain filesystem paths.

### 3.3 Null and immutability rules

A nullable field means the fact is genuinely absent, not unknown-but-required. Do not use empty strings as null sentinels.

Immutable identity fields are never updated after insert. State/version fields change only through conditional transactions. Attempt rows preserve their identity and initial evidence; a terminal outcome may be filled once, but must never be rewritten after completion.

## 4. Exact first-slice table definitions

The following SQL is a normative schema proposal, not executable migration output. Names and limits are fixed for review; implementation must use parameterized statements and a checksummed migration.

### 4.1 `schema_migrations`

Purpose: independently version the replay database schema.

| Column | Definition | Rule |
|---|---|---|
| `version` | INTEGER PRIMARY KEY | Positive, strictly increasing migration version. |
| `migration_id` | TEXT NOT NULL UNIQUE | Stable immutable migration identifier. |
| `checksum_sha256` | TEXT NOT NULL | 64 lowercase hex characters; exact migration-content checksum. |
| `applied_at` | TEXT NOT NULL | UTC RFC 3339 fixed precision. |

Constraints:
- `CHECK(version > 0)`.
- `CHECK(length(checksum_sha256) = 64)`.
- A migration ID or version already applied with a different checksum is a hard schema-integrity error.
- Applied migration rows are immutable.
- Unknown future schema versions fail closed.
- The initial migration inserts its own record atomically with its DDL where the selected SQLite transaction behavior supports it.

No separate schema metadata table is required.

### 4.2 `replay_jobs`

Purpose: immutable request identity and minimal job lifecycle.

| Column | Definition | Rule |
|---|---|---|
| `job_id` | TEXT PRIMARY KEY | Opaque stable identifier. |
| `idempotency_scope` | TEXT NOT NULL | Caller/workflow namespace. |
| `idempotency_key` | TEXT NOT NULL | Caller-stable request key. |
| `request_digest` | TEXT NOT NULL | Domain-separated digest of canonical request. |
| `canonicalization_version` | TEXT NOT NULL | Initially `ras-replay-json-v1`. |
| `request_json` | TEXT NOT NULL | Canonical validated request, bounded by configured maximum. |
| `partition_key` | TEXT NOT NULL | Deterministic key for the single partition. |
| `partition_digest` | TEXT NOT NULL | Digest of the canonical partition descriptor. |
| `status` | TEXT NOT NULL | `CREATED`, `RUNNING`, `SUCCEEDED`, or `FAILED`. |
| `status_version` | INTEGER NOT NULL | Starts at 0; increments for every accepted job-state transition. |
| `created_at` | TEXT NOT NULL | UTC timestamp. |
| `updated_at` | TEXT NOT NULL | UTC timestamp. |
| `terminal_at` | TEXT | Set only on terminal transition. |
| `error_code` | TEXT | Optional bounded stable domain code for failure. |
| `error_digest` | TEXT | Optional digest of canonical, redacted error details. |

Constraints:
- `UNIQUE(idempotency_scope, idempotency_key)`.
- `CHECK(length(request_digest) = 64)`.
- `CHECK(length(partition_digest) = 64)`.
- `CHECK(status IN ('CREATED','RUNNING','SUCCEEDED','FAILED'))`.
- `CHECK(status_version >= 0)`.
- `CHECK((status IN ('SUCCEEDED','FAILED') AND terminal_at IS NOT NULL) OR (status IN ('CREATED','RUNNING') AND terminal_at IS NULL))`.
- `CHECK((error_code IS NULL AND error_digest IS NULL) OR (status = 'FAILED' AND error_code IS NOT NULL))`.

Immutable after insert: job ID, idempotency scope/key, request digest, canonicalization version, request JSON, partition key/digest, and creation timestamp.

Allowed transitions for this slice:
- `CREATED -> RUNNING`
- `CREATED -> FAILED`
- `RUNNING -> SUCCEEDED`
- `RUNNING -> FAILED`

No transition out of `SUCCEEDED` or `FAILED`. Job success is allowed only after the single partition is committed and its output binding is present and verified. The first slice may leave job status at RUNNING until a separately specified finalization operation; it must not infer success from an artifact's existence.

### 4.3 `replay_partitions`

Purpose: authoritative one-partition state, lease, and fencing generation.

| Column | Definition | Rule |
|---|---|---|
| `partition_id` | TEXT PRIMARY KEY | Opaque stable identifier. |
| `job_id` | TEXT NOT NULL REFERENCES replay_jobs(job_id) | Parent job. |
| `partition_key` | TEXT NOT NULL | Same immutable key as job request. |
| `partition_digest` | TEXT NOT NULL | Same immutable partition descriptor digest. |
| `status` | TEXT NOT NULL | `PENDING`, `LEASED`, `RUNNING`, `COMMITTED`, or `FAILED`. |
| `status_version` | INTEGER NOT NULL | Starts at 0; increments on every accepted state/lease mutation. |
| `lease_owner` | TEXT | Opaque worker ID while lease is active. |
| `lease_expires_at` | TEXT | UTC expiry; null when no lease is held. |
| `fencing_generation` | INTEGER NOT NULL DEFAULT 0 | Monotonically increases on each successful acquisition/reclaim. |
| `attempt_count` | INTEGER NOT NULL DEFAULT 0 | Equals number of acquisition attempts created. |
| `updated_at` | TEXT NOT NULL | UTC timestamp. |
| `committed_output_id` | TEXT | Set only when the partition becomes COMMITTED; references output row by application invariant. |

Constraints:
- `UNIQUE(job_id, partition_key)`.
- `UNIQUE(partition_id, job_id)` to support composite child foreign keys.
- `CHECK(length(partition_digest) = 64)`.
- `CHECK(status IN ('PENDING','LEASED','RUNNING','COMMITTED','FAILED'))`.
- `CHECK(status_version >= 0 AND fencing_generation >= 0 AND attempt_count >= 0)`.
- `CHECK((lease_owner IS NULL) = (lease_expires_at IS NULL))`.
- `CHECK((status IN ('LEASED','RUNNING') AND lease_owner IS NOT NULL) OR (status NOT IN ('LEASED','RUNNING') AND lease_owner IS NULL))`.
- `CHECK((status = 'COMMITTED' AND committed_output_id IS NOT NULL) OR (status != 'COMMITTED' AND committed_output_id IS NULL))`.

The job/partition identity fields never change. A terminal partition cannot be leased again. A failed partition is terminal in this minimal slice; retry policy beyond lease reclaim is deferred.

Indexes:
- `idx_replay_partitions_job_status(job_id, status)`.
- `idx_replay_partitions_status_expiry(status, lease_expires_at)`.

### 4.4 `replay_attempts`

Purpose: preserve one record for each acquired fencing generation.

| Column | Definition | Rule |
|---|---|---|
| `attempt_id` | TEXT PRIMARY KEY | Opaque stable identifier. |
| `job_id` | TEXT NOT NULL | Parent job identity. |
| `partition_id` | TEXT NOT NULL | Parent partition identity. |
| `attempt_number` | INTEGER NOT NULL | Starts at 1 and increments per acquisition. |
| `fencing_generation` | INTEGER NOT NULL | Exact generation granted to this attempt; positive. |
| `worker_id` | TEXT NOT NULL | Worker identity receiving lease. |
| `status` | TEXT NOT NULL | `ACTIVE`, `SUCCEEDED`, `FAILED`, or `FENCED`. |
| `started_at` | TEXT NOT NULL | UTC timestamp. |
| `finished_at` | TEXT | Null while active; set once on terminal outcome. |
| `error_code` | TEXT | Optional stable bounded error code for failed attempt. |
| `error_digest` | TEXT | Optional digest of canonical redacted error details. |

Constraints:
- Composite foreign key `(partition_id, job_id) REFERENCES replay_partitions(partition_id, job_id)`.
- `UNIQUE(partition_id, attempt_number)`.
- `UNIQUE(partition_id, fencing_generation)`.
- `CHECK(attempt_number > 0 AND fencing_generation > 0)`.
- `CHECK(status IN ('ACTIVE','SUCCEEDED','FAILED','FENCED'))`.
- `CHECK((status = 'ACTIVE' AND finished_at IS NULL) OR (status != 'ACTIVE' AND finished_at IS NOT NULL))`.
- `CHECK((error_code IS NULL AND error_digest IS NULL) OR (status = 'FAILED' AND error_code IS NOT NULL))`.

Attempt identity, worker, generation, number, and start time are immutable. An ACTIVE attempt may transition exactly once to SUCCEEDED, FAILED, or FENCED. A stale worker cannot mark its attempt successful after a newer generation has been issued; the lease acquisition transaction may mark the previous ACTIVE attempt FENCED when reclaiming. The transition must be conditional on its current ACTIVE status.

Index:
- `idx_replay_attempts_partition_started(partition_id, attempt_number)`.

### 4.5 `replay_outputs`

Purpose: authoritative immutable binding from one logical output operation to one verified blob.

| Column | Definition | Rule |
|---|---|---|
| `output_id` | TEXT PRIMARY KEY | Opaque stable identifier. |
| `job_id` | TEXT NOT NULL | Parent job. |
| `partition_id` | TEXT NOT NULL | Parent partition. |
| `stage_id` | TEXT NOT NULL | Bounded stable stage identifier; first slice uses one fixed synthetic stage. |
| `logical_output_key` | TEXT NOT NULL | Stable logical output slot. |
| `operation_key` | TEXT NOT NULL UNIQUE | Stable domain-separated identity across retries. |
| `artifact_key` | TEXT NOT NULL UNIQUE | Validated content-addressed locator. |
| `content_sha256` | TEXT NOT NULL | 64 lowercase hex characters. |
| `byte_length` | INTEGER NOT NULL | Nonnegative and bounded by configured maximum. |
| `fencing_generation` | INTEGER NOT NULL | Generation that committed the output. |
| `provenance_json` | TEXT NOT NULL | Canonical provenance with job/partition/stage/input and implementation identity. |
| `committed_at` | TEXT NOT NULL | UTC timestamp. |

Constraints:
- Composite foreign key `(partition_id, job_id) REFERENCES replay_partitions(partition_id, job_id)`.
- `UNIQUE(job_id, partition_id, stage_id, logical_output_key)`.
- `CHECK(length(content_sha256) = 64)`.
- `CHECK(byte_length >= 0)`.
- `CHECK(fencing_generation > 0)`.
- Output rows are immutable; no UPDATE or DELETE in the first slice.
- A blob without an output row is not a committed output.
- A logical output key or operation key already bound to different immutable content is a hard conflict.

Index:
- `idx_replay_outputs_job_partition_stage(job_id, partition_id, stage_id)`.

### 4.6 `replay_outbox`

Purpose: atomically persist the one output-committed event alongside authoritative output state.

| Column | Definition | Rule |
|---|---|---|
| `event_id` | TEXT PRIMARY KEY | Stable deterministic event identity. |
| `aggregate_type` | TEXT NOT NULL | First slice fixed to `replay_partition`. |
| `aggregate_id` | TEXT NOT NULL | Partition ID. |
| `aggregate_version` | INTEGER NOT NULL | Partition status version after commit. |
| `event_type` | TEXT NOT NULL | First slice fixed to `OUTPUT_COMMITTED`. |
| `event_schema_version` | TEXT NOT NULL | Explicit event payload schema version. |
| `operation_key` | TEXT NOT NULL UNIQUE | Same operation key as output row. |
| `payload_json` | TEXT NOT NULL | Canonical event payload; no raw source content or secrets. |
| `created_at` | TEXT NOT NULL | UTC timestamp. |

Constraints:
- `UNIQUE(aggregate_type, aggregate_id, aggregate_version, event_type)`.
- `CHECK(aggregate_version > 0)`.
- Event rows are append-only and immutable.
- No `delivered_at`, delivery attempts, or dispatcher status in this slice.
- Outbox is not authoritative for job/partition/output state; it records the committed fact.

Index:
- `idx_replay_outbox_created(created_at, event_id)` for deterministic diagnostic enumeration only.

## 5. Cross-table invariants and indexes

The database constraints above are necessary but not sufficient. Repository transactions must enforce:

1. Each job has exactly one partition in this vertical slice.
2. The partition key and digest equal the immutable values stored on its job.
3. Each attempt's job/partition pair matches the referenced partition.
4. At most one ACTIVE attempt exists for a partition.
5. The active attempt's fencing generation equals the partition's current generation.
6. A partition can become COMMITTED only with exactly one matching output row.
7. The committed output's generation equals the current partition fencing generation at commit time.
8. An output row and its `OUTPUT_COMMITTED` outbox event are created atomically.
9. The outbox event's aggregate version equals the post-transition partition status version.
10. No stale generation can change partition state, bind output, or emit a successful commit event.
11. Output and outbox rows are immutable after commit.
12. Existing experiment ledger and task-checkpoint paths are never referenced as replay storage.

Do not add triggers for complex cross-row workflow rules unless a later review proves they improve correctness without obscuring transaction authority. The first slice keeps transition authority in explicit repository transactions and database constraints.

## 6. Migration protocol

The initial migration is a single immutable migration, for example `001_replay_vertical_slice_v1`. Its exact checksum is computed from the canonical migration source bytes at implementation time and pinned in the migration registry.

Migration procedure:

1. Open the dedicated replay database using the approved connection policy.
2. Enable and verify foreign keys.
3. Begin a write transaction using the selected supported transaction mode.
4. Read `schema_migrations` if it exists; otherwise recognize a genuinely empty database only.
5. Refuse unknown future versions, gaps, duplicate versions, changed migration IDs, or checksum mismatches.
6. Create the six tables and named indexes in dependency order.
7. Insert the migration registry row with the computed immutable checksum.
8. Commit.
9. Re-open/read back schema version, migration identity, table list, index list, and foreign-key configuration.
10. On any failure, roll back and report a typed migration error; do not attempt destructive repair.

Migration must never run implicitly at module import. Repository construction must require explicit initialization or verify-only mode. No destructive migration or automatic schema reset is allowed.

## 7. Transaction specifications

All write transactions acquire the writer reservation before reading state used in a compare-and-set. `BEGIN IMMEDIATE` is the proposed strategy, subject to target SQLite capability verification. No filesystem I/O occurs while a SQLite write transaction is open.

### T1 — Idempotent job creation and one-partition initialization

**Inputs:** validated canonical request, request digest, idempotency scope/key, deterministic partition key/digest, generated opaque IDs, one trusted UTC timestamp.

Transaction:
1. Query `replay_jobs` by scoped idempotency key.
2. If found with equal request digest, verify immutable partition identity and return the existing job/partition as idempotent success.
3. If found with a different digest or partition identity, return `IDEMPOTENCY_CONFLICT`.
4. Insert job in CREATED/version 0.
5. Insert one partition in PENDING/version 0/generation 0/attempt_count 0.
6. Commit.

A lost acknowledgement is resolved by repeating the same idempotency lookup. The same key must never create a second job.

### T2 — Lease acquisition or reclaim

**Inputs:** partition ID, worker ID, positive lease duration, trusted current UTC timestamp, attempt ID.

Transaction:
1. Read the partition under the write reservation.
2. Reject missing or terminal partitions.
3. If a non-expired lease exists, return `LEASE_UNAVAILABLE`.
4. If an expired lease exists, mark its ACTIVE attempt FENCED with terminal timestamp, conditional on the previous generation.
5. Compute next generation = current generation + 1 and next attempt number = current attempt count + 1; guard integer overflow.
6. Set status LEASED, owner, expiry, generation, attempt count, incremented status version, and updated timestamp.
7. Insert the new ACTIVE attempt with the same generation and attempt number.
8. Commit and return a lease grant containing partition ID, worker ID, generation, expiry, and attempt ID.

The generation is never reset or reused. Lease expiry controls when another worker may attempt reclaim; the generation is the authoritative stale-writer fence.

### T3 — Mark attempt running

Conditional transaction:
1. Require partition status LEASED, matching owner and generation, and a lease not expired under the declared clock rule.
2. Require the matching attempt row to be ACTIVE.
3. Update partition to RUNNING and increment status version.
4. Commit.

A duplicate request may return idempotent success only if the partition is already RUNNING for the same owner/generation. A different owner or generation is stale.

### T4 — Artifact publication (outside SQLite transaction)

1. Validate payload size before writing.
2. Canonicalize payload under `ras-replay-json-v1`.
3. Compute content SHA-256 and expected byte length.
4. Derive content-addressed artifact key from the digest.
5. Write to a unique temporary file under the configured replay artifact root.
6. Flush and sync according to the approved durability profile.
7. Publish final name using a verified no-replace atomic primitive on the same filesystem.
8. If the final object already exists, verify exact digest and length; identical content is idempotent, mismatch is an integrity error.
9. Verify final object and close all handles.

No SQLite write transaction is held during any of these steps. A successfully published blob is still provisional until T5 commits its metadata binding.

### T5 — Atomic output binding, partition commit, attempt completion, and outbox append

**Inputs:** commit command with job/partition IDs, owner, fencing generation, attempt ID, output ID, stage/logical key, operation key, artifact key, digest, byte length, canonical provenance, event ID, event schema version, timestamp.

Transaction:
1. Resolve `operation_key`. If an output already exists and every immutable field matches, verify the corresponding partition/output/outbox state and return idempotent committed success. If any field conflicts, return `LOGICAL_OUTPUT_CONFLICT`.
2. Read authoritative partition and attempt rows.
3. Require partition status RUNNING, matching lease owner, unexpired lease, and exact current fencing generation.
4. Require matching ACTIVE attempt with the same job, partition, owner, attempt ID, and generation.
5. Require the referenced artifact was verified immediately before transaction entry; transaction itself performs no filesystem access.
6. Insert immutable output row.
7. Conditionally update partition to COMMITTED, clear lease owner/expiry, set committed_output_id, increment status version, and update timestamp. Predicate includes partition ID, RUNNING status, expected status version, owner, and fencing generation.
8. Conditionally transition attempt ACTIVE -> SUCCEEDED and set finished_at. Predicate includes attempt ID, partition ID, generation, and ACTIVE status.
9. Insert one `OUTPUT_COMMITTED` outbox event with aggregate version equal to the new partition status version and the same operation key.
10. Commit.

If any step fails, the entire transaction rolls back. No output row, committed partition state, successful attempt transition, or outbox event may remain partially written.

A zero-row conditional update is classified by authoritative read-back as stale, already applied, conflicting, or absent; it is not blindly retried.

### T6 — Uncertain commit acknowledgement

If the client loses the response during/after commit:
1. Reopen a fresh connection.
2. Query by stable operation key.
3. If no output exists, inspect partition generation/status and classify whether the operation may be retried.
4. If output exists, compare all immutable fields and verify the matching partition state and outbox event.
5. Return idempotent success only when the complete authoritative commit tuple agrees.
6. Return conflict/integrity error for partial or inconsistent records; do not create a new operation key.

Never infer success solely from blob existence.

### T7 — Job terminal success (minimal close-out)

This operation is permitted only after T5 and authoritative read-back:
1. Begin write transaction.
2. Verify the single partition is COMMITTED.
3. Verify its committed output row exists and matches partition/job identity.
4. Verify output artifact digest/length were verified by the caller before entering the transaction; no filesystem read occurs inside the transaction.
5. Conditionally update job RUNNING -> SUCCEEDED, increment status version, and set terminal/updated timestamps.
6. Commit.

This first-slice close-out does not publish a dataset release and does not create a release row. If the job lifecycle is intentionally omitted from the prototype, leave the job RUNNING and document that narrower endpoint; never mark it SUCCEEDED speculatively.

## 8. Fencing, time, and retry semantics

### 8.1 Fencing

Fencing generation is a monotonically increasing integer scoped to a partition. Every successful lease acquisition/reclaim increments it transactionally. All mutating commands carry the generation and must compare it against authoritative SQLite state inside the same write transaction as the mutation.

Lease expiry is a liveness rule; fencing generation is the safety rule. A worker whose lease expired may continue computing, but its output commit must fail after a newer generation has been issued.

### 8.2 Clock semantics

Persist lease expiry as UTC RFC 3339 text for cross-process visibility on the single host. Lease-duration measurement within one process should use a monotonic clock. The implementation must define how it obtains a trusted UTC instant for acquisition/renewal and how it handles wall-clock jumps.

Because a monotonic clock cannot be compared across processes/restarts, do not persist monotonic timestamps. The target platform's wall-clock behavior and tolerance remain a capability/design gate. If clock uncertainty prevents a safe expiry decision, fail closed rather than granting overlapping leases.

### 8.3 Retry classification

Retry only bounded transient SQLite busy/locked failures and explicitly classified transient I/O errors. Preserve job idempotency key, operation key, artifact key, and event ID across retries.

Do not retry as transient:
- invalid canonical input;
- idempotency conflict;
- migration/checksum mismatch;
- digest or logical output conflict;
- stale fencing generation;
- terminal partition state;
- unsupported filesystem primitive.

Use bounded backoff with jitter only after implementation approval. On retry exhaustion, return a typed failure/unknown result and require authoritative read-back before any new attempt.

## 9. Query and index inventory

Required indexes in addition to primary/unique indexes:

| Index | Columns | Purpose |
|---|---|---|
| `idx_replay_partitions_job_status` | `(job_id, status)` | Bounded job/partition status lookup. |
| `idx_replay_partitions_status_expiry` | `(status, lease_expires_at)` | Diagnostic/lease eligibility lookup for bounded slice. |
| `idx_replay_attempts_partition_started` | `(partition_id, attempt_number)` | Attempt history in deterministic order. |
| `idx_replay_outputs_job_partition_stage` | `(job_id, partition_id, stage_id)` | Output enumeration for validation. |
| `idx_replay_outbox_created` | `(created_at, event_id)` | Deterministic diagnostic enumeration only. |

Do not add indexes without a concrete query and a measured or correctness-based reason. Unique constraints already create supporting indexes; do not duplicate them.

## 10. Required schema and transaction verification evidence

The following are planned acceptance tests, not tests executed in this phase:

| ID | Invariant | Evidence required |
|---|---|---|
| DB-01 | Fresh database creates exactly six domain/migration tables. | Schema introspection snapshot. |
| DB-02 | Migration checksum/version mismatch fails closed. | Migration refusal test output. |
| DB-03 | Foreign keys enabled on every connection. | Invalid-child insert rejected on fresh connections. |
| DB-04 | Scoped idempotency returns one job for same request. | Competing/repeated create result and row count. |
| DB-05 | Same idempotency key with changed digest conflicts. | Typed conflict and unchanged original row. |
| DB-06 | One job has exactly one deterministic partition. | Unique-constraint and identity consistency evidence. |
| DB-07 | Lease reclaim increments generation and attempt number. | Before/after rows and generation sequence. |
| DB-08 | Stale generation cannot mutate authoritative partition/output. | Old/new worker race result and database snapshot. |
| DB-09 | Attempt identity/history is preserved. | Attempt rows across reclaim and terminal completion. |
| DB-10 | Artifact is immutable and digest verified. | Concurrent put and corruption rejection evidence. |
| DB-11 | Output, partition commit, attempt completion, and outbox are atomic. | Fault-injected rollback leaves none of the commit tuple. |
| DB-12 | Duplicate operation returns idempotent success only for identical tuple. | Exact-match and conflicting-match results. |
| DB-13 | Uncertain acknowledgement resolves through operation read-back. | Simulated lost-response recovery evidence. |
| DB-14 | No filesystem I/O occurs inside SQLite write transaction. | Code review plus instrumented boundary test. |
| DB-15 | Job success requires committed output. | Invalid transition rejected; valid close-out accepted. |
| DB-16 | Replay storage is isolated from existing experiment/checkpoint storage. | Configuration/path assertions and protected-file hashes or equivalent read-only evidence. |

No acceptance test is run or implied by this specification.

## 11. Open decisions before implementation

The following remain unresolved and must be closed in a separate authorization/preflight review:

1. Target OS, filesystem type, mount options, and supported no-replace atomic publication primitive.
2. Actual Python and SQLite runtime versions.
3. Selected SQLite journal and synchronous settings, including durability claim.
4. Busy timeout, retry budget, bounded worker count, and maximum payload size.
5. Timestamp precision, trusted UTC clock source, and wall-clock jump policy.
6. Whether job terminal close-out T7 is included in the first implementation or explicitly deferred.
7. Exact maximum lengths and validation grammars for IDs, scopes, keys, stage IDs, and error codes.
8. Exact canonical JSON parsing behavior for duplicate object keys and integer bounds.
9. Whether schema introspection and migration checksum are computed from SQL source bytes or a separately canonicalized migration representation.
10. Whether an explicit SQLite transaction wrapper can guarantee the selected rollback/commit behavior on the pinned runtime.

No defaults should be guessed to close these questions.

## 12. Authorization and protected boundaries

This is a design document only. It does not authorize:
- source or test file creation/editing;
- database or migration creation;
- artifact-root creation or filesystem writes;
- read-only local worktree/path preflight;
- SQLite or filesystem capability probes;
- test execution or fault injection;
- replay jobs, live traces, provider calls, shadow sessions, pilots, or experiments.

Future approvals must be separate for source edits, test edits, test execution, temporary databases/artifacts, replay integration, and live/experimental activity.

The existing experiment database and `ExperimentLedger`, task-checkpoint manager/schema, C1 executor, provider-agnostic contracts, fixed `FourConditionRunner`, budget/token accounting, OpenAI-specific executor/aggregator, frozen OpenAI pilot configuration, untracked files, and unrelated research remain protected.

## 13. Phase conclusion and next step

**Phase 79E conclusion:** The first-slice six-table schema now has explicit proposed fields, key constraints, indexes, cross-table invariants, migration rules, transaction recipes, fencing semantics, retry classification, and a 16-item evidence matrix. The design is substantially more precise, but platform facts and implementation authorization remain open. The SQL has not been executed or validated against a live SQLite runtime.

**Next phase:** Phase 79F — Replay Persistence Schema Consistency Audit and Pre-Implementation Decision Register. It should audit the Phase 79C–79E contracts for contradictions, resolve or explicitly defer each open schema/transaction decision, and produce a final go/no-go checklist without touching source or runtime state.

**Authorization statement:** No source code or tests were created or changed. No tests, probes, databases, artifact directories, replay jobs, provider calls, shadow sessions, pilots, or experiments were run or created.
