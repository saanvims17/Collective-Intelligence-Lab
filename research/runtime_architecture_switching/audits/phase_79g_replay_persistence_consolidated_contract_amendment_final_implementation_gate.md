# Phase 79G — Replay Persistence Consolidated Contract Amendment and Final Implementation Gate

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Supersedes for first-slice implementation decisions:** Relevant conflicting provisions in Phases 79C, 79D, and 79E, as dispositioned by Phase 79F.  
**Status:** Documentation-only consolidated contract. No source files, tests, databases, or runtime artifacts changed or created.

## 1. Executive decision

This document consolidates the approved *design decisions* for the proposed replay-persistence synthetic vertical slice. It is the single normative reference for future implementation planning within the stated boundary. It does not grant implementation authorization.

| Gate | Decision |
|---|---|
| Logical contract consistency | CONDITIONAL PASS, subject to the exact decisions below |
| Schema design | SPECIFIED; not executed against SQLite |
| Target platform capability | NOT VERIFIED |
| Repository/worktree preflight | NOT PERFORMED |
| Source implementation authorization | NOT GRANTED |
| Test creation authorization | NOT GRANTED |
| Test execution authorization | NOT GRANTED |
| Runtime artifact/database authorization | NOT GRANTED |
| Replay/live/experimental activity | NOT GRANTED |

**Overall implementation decision: NO-GO.** The logical design is consolidated, but environment evidence, read-only preflight, and separate user authorization remain mandatory.

The slice is a single-host, local, synthetic persistence proof: one idempotent job, one deterministic partition, sequential lease-generation attempts, one logical output commit, one immutable content-addressed blob, and one durable outbox event.

## 2. Authority, scope, and precedence

This consolidated contract is based on:
- Phase 79B — final contract reconciliation and environment decision record;
- Phase 79C — minimal vertical-slice boundary and canonical identity rules;
- Phase 79D — candidate additive source/test change manifest and readiness process;
- Phase 79E — proposed six-table field-level schema and transaction definitions;
- Phase 79F — 16-finding consistency audit and decision register.

For the first-slice behavior, this Phase 79G document is authoritative where earlier documents conflict. Earlier documents remain historical design records; they are not silently rewritten.

The contract does not expand the research question or convert persistence infrastructure into the RAS contribution. It supports deterministic replay/dataset evaluation only.

## 3. Minimal vertical-slice boundary

### 3.1 Included behavior

1. Validate and canonicalize one synthetic request.
2. Create or retrieve a job using scoped idempotency.
3. Create exactly one deterministic partition for that job.
4. Acquire a lease, or reclaim an expired lease.
5. Increment a monotonically increasing fencing generation on each successful acquisition.
6. Create one immutable-identity attempt row for each acquired generation.
7. Mark the current attempt RUNNING.
8. Produce a bounded synthetic payload outside a database transaction.
9. Publish an immutable content-addressed artifact without replacing an existing object.
10. Atomically bind the logical output, commit the partition, terminalize the attempt as SUCCEEDED, and append one OUTPUT_COMMITTED event.
11. Resolve uncertain acknowledgements through authoritative read-back by stable operation identity.
12. Close the job as SUCCEEDED after verifying the committed partition/output metadata.
13. Support current-generation terminal failure as a single atomic transaction that fails attempt, partition, and job.

Multiple sequential attempts may exist because an expired lease can be reclaimed. At most one ACTIVE attempt may exist for a partition. There are no parallel attempts.

### 3.2 Explicit exclusions

- Multi-partition jobs, task scheduling, queues, background workers, distributed or multi-host operation.
- Lease renewal and voluntary release.
- Automatic retry after terminal failure or recovery from FAILED.
- Outbox dispatcher, consumer, delivery attempts, delivery status, or delivery guarantees.
- Release registry, dataset release publication, split manifests, or broad dataset validation.
- Generic reconciliation service, background repair, garbage collection, reference counting, backup/restore automation.
- Network/cloud filesystems or object storage.
- Live trace ingestion, provider calls, shadow sessions, pilots, benchmarks, or experiments.
- Any change to existing experiment, checkpoint, executor, aggregator, budget, or pilot components.

## 4. Canonical serialization and stable identity

### 4.1 Canonical request representation

The initial canonicalization label is `ras-replay-json-v1`. The implementation contract must enforce:
- UTF-8 encoded JSON;
- deterministic object-key ordering;
- compact separators;
- no NaN or infinity;
- no floating-point values in identity-bearing structures;
- explicit distinction between missing and null;
- duplicate object keys rejected during parsing;
- bounded integers and bounded input sizes;
- no implicit Unicode normalization;
- timestamps represented as UTC RFC 3339 strings with one fixed precision and trailing `Z`;
- schema validation before identity computation.

Where fractional numeric quantities are required in a future schema, represent them as validated decimal strings with an explicitly versioned grammar. Do not silently coerce binary floats.

### 4.2 Digest and identity rules

All compound identities use versioned canonical encoding and domain separation. Delimiter concatenation is prohibited.

- Request digest: SHA-256 over a domain tag and canonical request bytes.
- Partition digest: SHA-256 over a distinct domain tag and canonical partition descriptor bytes.
- Blob identity: SHA-256 of the exact published payload bytes; artifact key is deterministically derived from this digest using the agreed local key grammar.
- Operation key: deterministic identity over job ID, partition ID, stage ID, and logical output key, with a distinct domain tag.
- Event ID: deterministic identity over aggregate type, aggregate ID, aggregate version, event type, and event ordinal, with a distinct domain tag.
- Migration checksum: SHA-256 over the exact UTF-8 byte sequence of the committed SQL migration file as checked out; do not normalize line endings or whitespace at runtime.

Phase 79H must provide byte-level test vectors: canonical input bytes, domain tags, field order/encoding, digest, operation key, event ID, and migration checksum fixture. No implementation should guess these values.

### 4.3 Idempotency and conflicts

Job uniqueness: `(idempotency_scope, idempotency_key)`. Same key and same request/partition digests returns the existing job and partition. Same key with changed immutable request identity is `IDEMPOTENCY_CONFLICT`.

Output uniqueness:
- `operation_key`;
- `(job_id, partition_id, stage_id, logical_output_key)`.

An identical retry returns idempotent success only when the complete immutable output, partition, attempt, and outbox tuple agrees. Reuse of the same logical output/operation identity with different immutable content is a conflict. Blob identity is content-based and may be reused by multiple logical output rows.

## 5. Normative six-table schema

Exactly six tables are in scope:
1. `schema_migrations`
2. `replay_jobs`
3. `replay_partitions`
4. `replay_attempts`
5. `replay_outputs`
6. `replay_outbox`

No seventh table is permitted in the first slice.

### 5.1 `schema_migrations`

| Column | Type | Constraint/meaning |
|---|---|---|
| `version` | INTEGER | Primary key, positive. |
| `migration_id` | TEXT | NOT NULL UNIQUE, immutable. |
| `checksum_sha256` | TEXT | NOT NULL, 64 lowercase hex. |
| `applied_at` | TEXT | NOT NULL, UTC fixed-precision timestamp. |

Applied migration rows are immutable. Unknown future versions, gaps, changed IDs, or checksum mismatches fail closed.

### 5.2 `replay_jobs`

| Column | Type | Constraint/meaning |
|---|---|---|
| `job_id` | TEXT | Primary key, opaque stable ID. |
| `idempotency_scope` | TEXT | NOT NULL. |
| `idempotency_key` | TEXT | NOT NULL. |
| `request_digest` | TEXT | NOT NULL, SHA-256. |
| `canonicalization_version` | TEXT | NOT NULL; initially `ras-replay-json-v1`. |
| `request_json` | TEXT | NOT NULL canonical JSON, bounded. |
| `partition_key` | TEXT | NOT NULL deterministic key. |
| `partition_digest` | TEXT | NOT NULL SHA-256. |
| `status` | TEXT | CREATED, RUNNING, SUCCEEDED, FAILED. |
| `status_version` | INTEGER | NOT NULL, starts at 0, increments per accepted transition. |
| `created_at` | TEXT | NOT NULL UTC timestamp. |
| `updated_at` | TEXT | NOT NULL UTC timestamp. |
| `terminal_at` | TEXT | Nullable; required only for terminal states. |
| `error_code` | TEXT | Nullable bounded stable code; required for FAILED. |
| `error_digest` | TEXT | Nullable digest of canonical redacted details. |

Constraints: unique scoped idempotency key; valid status; nonnegative version; digest lengths; terminal timestamp consistency; error fields only on FAILED. Immutable request and identity fields never change.

### 5.3 `replay_partitions`

| Column | Type | Constraint/meaning |
|---|---|---|
| `partition_id` | TEXT | Primary key. |
| `job_id` | TEXT | NOT NULL FK to job. |
| `partition_key` | TEXT | NOT NULL. |
| `partition_digest` | TEXT | NOT NULL SHA-256. |
| `status` | TEXT | PENDING, LEASED, RUNNING, COMMITTED, FAILED. |
| `status_version` | INTEGER | NOT NULL, starts at 0. |
| `lease_owner` | TEXT | Nullable opaque worker ID. |
| `lease_expires_at` | TEXT | Nullable UTC timestamp. |
| `fencing_generation` | INTEGER | NOT NULL, default 0, monotonic. |
| `attempt_count` | INTEGER | NOT NULL, default 0. |
| `updated_at` | TEXT | NOT NULL UTC timestamp. |
| `committed_output_id` | TEXT | Nullable until COMMITTED. |

Constraints: unique `(job_id, partition_key)`; unique `(partition_id, job_id)`; nonnegative counters; lease owner/expiry nullability agrees; only LEASED/RUNNING have a lease; COMMITTED iff committed_output_id is non-null.

The partition also has a composite foreign key:
`(committed_output_id, partition_id, job_id) REFERENCES replay_outputs(output_id, partition_id, job_id)`.
The referenced output table must provide a matching UNIQUE parent key. The target SQLite runtime must verify this exact DDL and insertion/update sequence before implementation. Failure to enforce it is a stop-and-review condition, not permission to weaken integrity.

### 5.4 `replay_attempts`

| Column | Type | Constraint/meaning |
|---|---|---|
| `attempt_id` | TEXT | Primary key. |
| `job_id` | TEXT | NOT NULL. |
| `partition_id` | TEXT | NOT NULL composite FK to partition. |
| `attempt_number` | INTEGER | Positive, unique per partition. |
| `fencing_generation` | INTEGER | Positive, unique per partition. |
| `worker_id` | TEXT | NOT NULL. |
| `status` | TEXT | ACTIVE, SUCCEEDED, FAILED, FENCED. |
| `started_at` | TEXT | NOT NULL UTC timestamp. |
| `finished_at` | TEXT | Null only while ACTIVE. |
| `error_code` | TEXT | Nullable; only FAILED. |
| `error_digest` | TEXT | Nullable redacted digest. |

Attempt identity/history is append-only. Exactly one terminalization update is permitted: ACTIVE -> SUCCEEDED, FAILED, or FENCED, setting finished_at and permitted terminal metadata. Terminal rows cannot be updated or deleted. At most one ACTIVE attempt exists per partition; its generation equals the partition's current generation.

### 5.5 `replay_outputs`

| Column | Type | Constraint/meaning |
|---|---|---|
| `output_id` | TEXT | Primary key. |
| `job_id` | TEXT | NOT NULL. |
| `partition_id` | TEXT | NOT NULL composite FK to partition. |
| `stage_id` | TEXT | NOT NULL bounded stable stage ID. |
| `logical_output_key` | TEXT | NOT NULL. |
| `operation_key` | TEXT | NOT NULL UNIQUE. |
| `artifact_key` | TEXT | NOT NULL; derived from content digest; **not UNIQUE**. |
| `content_sha256` | TEXT | NOT NULL 64 lowercase hex. |
| `byte_length` | INTEGER | NOT NULL nonnegative and bounded. |
| `fencing_generation` | INTEGER | NOT NULL positive. |
| `provenance_json` | TEXT | NOT NULL canonical provenance. |
| `committed_at` | TEXT | NOT NULL UTC timestamp. |

Unique constraints: `(job_id, partition_id, stage_id, logical_output_key)`; and composite parent key `(output_id, partition_id, job_id)` for the committed-output FK. Artifact key may be shared by distinct logical outputs when content is identical. Output rows are immutable; no update/delete in this slice.

### 5.6 `replay_outbox`

| Column | Type | Constraint/meaning |
|---|---|---|
| `event_id` | TEXT | Primary key, deterministic. |
| `aggregate_type` | TEXT | NOT NULL; first slice fixed to replay_partition. |
| `aggregate_id` | TEXT | NOT NULL partition ID. |
| `aggregate_version` | INTEGER | NOT NULL post-commit partition status_version. |
| `event_type` | TEXT | NOT NULL; first slice fixed to OUTPUT_COMMITTED. |
| `event_ordinal` | INTEGER | NOT NULL, default 0, nonnegative. |
| `event_schema_version` | TEXT | NOT NULL payload schema version. |
| `operation_key` | TEXT | NOT NULL UNIQUE, same as output operation. |
| `payload_json` | TEXT | NOT NULL canonical redacted payload. |
| `created_at` | TEXT | NOT NULL UTC timestamp. |

Unique event tuple: `(aggregate_type, aggregate_id, aggregate_version, event_type, event_ordinal)`. The first slice emits exactly one OUTPUT_COMMITTED event with ordinal 0. Outbox rows are append-only and write-only; there is no dispatcher or delivery state.

## 6. Cross-table invariants

The repository transaction layer must enforce all of the following, in addition to SQL constraints:

1. Each job has exactly one partition.
2. Partition key/digest match the immutable job descriptor.
3. Attempt job/partition identity matches its parent.
4. At most one ACTIVE attempt exists for a partition.
5. Active attempt generation equals current partition fencing generation.
6. COMMITTED partition references exactly one matching output.
7. Output generation equals the current generation at commit.
8. Output binding, partition commit, attempt success, and outbox event are atomic.
9. Outbox aggregate version equals post-transition partition status_version.
10. Stale generations cannot mutate authoritative state or emit successful output events.
11. Output and outbox records are immutable.
12. Replay persistence is isolated from existing experiment and checkpoint persistence.

Do not use triggers for complex workflow logic unless a later design review justifies them. Explicit transactions retain transition authority.

## 7. Normative state machines

### 7.1 Job

| Current | Event | Next |
|---|---|---|
| CREATED | First successful lease acquisition | RUNNING |
| RUNNING | Verified committed partition/output, T7 | SUCCEEDED |
| RUNNING | Current-generation terminal failure, T8 | FAILED |
| SUCCEEDED / FAILED | Any event | No transition |

### 7.2 Partition

| Current | Event | Next |
|---|---|---|
| PENDING | Acquire lease | LEASED |
| LEASED | Current owner starts execution | RUNNING |
| LEASED / RUNNING | Expired lease reclaimed | LEASED |
| RUNNING | Valid output commit | COMMITTED |
| LEASED / RUNNING | Current-generation terminal failure | FAILED |
| COMMITTED / FAILED | Any event | No transition |

On reclaim, the prior ACTIVE attempt becomes FENCED, generation increments, and a new ACTIVE attempt is inserted. Lease renewal/release is not part of this slice.

### 7.3 Attempt

| Current | Event | Next |
|---|---|---|
| ACTIVE | Successful T5 output commit | SUCCEEDED |
| ACTIVE | Reclaimed by newer generation | FENCED |
| ACTIVE | Current-generation T8 failure | FAILED |
| Terminal | Any event | No transition |

## 8. Normative transaction inventory

Every write transaction obtains the SQLite writer reservation before reading values used in compare-and-set predicates. `BEGIN IMMEDIATE` is the proposed strategy, subject to target-runtime verification. No filesystem I/O occurs inside a SQLite write transaction.

### T1 — Create/retrieve job and one partition

- Validate request and compute canonical identities before transaction.
- Look up scoped idempotency key.
- Exact digest/partition match returns existing records.
- Changed identity returns IDEMPOTENCY_CONFLICT.
- Otherwise insert job CREATED/version 0 and exactly one partition PENDING/version 0/generation 0.
- Commit both atomically.

### T2 — Acquire/reclaim lease and start job

- Read partition and job under write reservation.
- Reject terminal or inconsistent states.
- Reject an unexpired lease.
- For an expired lease, terminalize prior ACTIVE attempt as FENCED.
- Increment fencing generation and attempt count; create new ACTIVE attempt.
- Set partition LEASED, owner, expiry, incremented partition version.
- On first acquisition only, conditionally transition job CREATED -> RUNNING and increment job version. On reclaim, require job RUNNING and do not change job version.
- Commit lease, attempt, and any first job transition atomically.

### T3 — Mark attempt running

Require partition LEASED, matching owner/generation, lease valid under the common clock rule, and matching ACTIVE attempt. Change partition to RUNNING and increment partition version. Same-generation duplicate may be idempotent; other generations are stale.

### T4 — Publish artifact outside transaction

Validate bounded payload, canonicalize if required, compute digest and byte length, write unique temporary file, flush/sync under the approved durability profile, publish with a no-replace atomic primitive on the same filesystem, then verify final bytes. If final blob exists, accept only exact digest/length match. Blob existence alone is not a committed output.

### T5 — Atomic output commit

- Resolve stable operation key; exact complete prior tuple may return idempotent success; mismatch conflicts.
- Require RUNNING partition, matching owner, current generation, unexpired lease, and matching ACTIVE attempt.
- Verify artifact before transaction entry; no filesystem I/O inside transaction.
- Insert output row.
- Conditionally update partition to COMMITTED, clear lease, set committed_output_id, increment status version.
- Conditionally update attempt ACTIVE -> SUCCEEDED.
- Insert one OUTPUT_COMMITTED event with aggregate version equal to new partition status version and ordinal 0.
- Commit all four effects atomically.

### T6 — Resolve uncertain acknowledgement

Reopen a fresh connection and read by stable operation key. Return success only if output, partition, attempt, and outbox tuple agree completely. If absent, inspect authoritative state before retry. Conflicts or partial state are integrity errors; never mint a new operation identity to bypass uncertainty.

### T7 — Close job successfully

After T5 and authoritative metadata read-back, conditionally change RUNNING -> SUCCEEDED, increment job status version, and set terminal timestamps. Verify exactly one partition is COMMITTED and its output relationship agrees. Filesystem verification occurs before entering the write transaction.

### T8 — Terminal failure

For the current owner and current, unexpired fencing generation only:
- require job RUNNING, partition LEASED or RUNNING, and matching ACTIVE attempt;
- transition attempt ACTIVE -> FAILED with finished_at and stable error metadata;
- transition partition -> FAILED, clear lease owner/expiry, increment version;
- transition job RUNNING -> FAILED, set terminal timestamp/error metadata, increment version;
- commit atomically.

T8 creates no outbox event. Transient SQLite busy/locked or storage errors are not automatically terminal task failures. A stale generation cannot fail current state. Failure before first lease, automatic retry after terminal failure, and manual repair are deferred.

## 9. Lease time, fencing, and retry policy

A lease is valid only while `now_utc < lease_expires_at`; it is expired at `now_utc >= lease_expires_at`. T2, T3, T5, and T8 use the same timestamp precision and one trusted UTC instant per transaction. Local duration measurement uses a monotonic clock; monotonic values are not persisted or compared across processes.

Fencing generation is the safety mechanism; expiry is a liveness mechanism. A worker may continue computing after expiry, but it cannot commit after a newer generation has been issued.

If clock uncertainty prevents safe expiry determination, fail closed. Multi-host clock guarantees are out of scope.

Only bounded transient SQLite busy/locked and explicitly classified transient I/O failures may be retried. Preserve all stable identities across retries. Invalid input, identity conflicts, schema mismatch, digest mismatch, stale generation, terminal state, and unsupported filesystem primitives are non-retryable. Every uncertain commit requires authoritative read-back.

## 10. Migration, SQLite, and filesystem requirements

### 10.1 Migration

- One immutable initial migration creates exactly the six tables and named indexes.
- Checksum input is exact UTF-8 bytes of the committed SQL file as checked out; no runtime normalization.
- Migration ID/version/checksum are pinned and immutable.
- Unknown future versions, gaps, duplicate IDs, changed checksums, and non-empty unknown schemas fail closed.
- Migration is explicit, never import-time.
- No destructive reset or automatic repair.

### 10.2 SQLite connection contract

Every connection:
- enables and verifies foreign keys;
- applies explicit bounded busy timeout;
- applies approved journal/synchronous settings without silently changing them;
- verifies schema version;
- closes deterministically.

The target SQLite and Python versions are not known. WAL is not assumed. SQLite is a single-host reference backend.

### 10.3 Filesystem artifact contract

- Dedicated replay artifact root, isolated from task checkpoints and existing artifacts.
- Content-addressed immutable object names.
- Unique temporary file and same-filesystem no-replace publication.
- Flush/sync and directory durability behavior specified for target platform.
- Existing object is accepted only after digest and length verification.
- No overwrite; no delete/GC in first slice.
- Filesystem operations never occur inside SQLite write transactions.

## 11. Additive implementation and test manifest

The following is the proposed inventory for a future separately authorized implementation. It is not a statement that these files exist.

### 11.1 Proposed source package

Root: `research/runtime_architecture_switching/src/ras_replay/`

| Proposed module | Responsibility |
|---|---|
| `__init__.py` | Explicit public exports only. |
| `canonical.py` | Canonical JSON, validation, domain-separated identities. |
| `models.py` | Typed request, job, partition, attempt, output, outbox and command/result records. |
| `errors.py` | Stable typed error taxonomy; redaction-safe metadata. |
| `schema.py` | Immutable migration SQL and schema verification constants. |
| `sqlite_store.py` | Connection policy, migrations, transaction wrapper, six-table repository operations. |
| `leases.py` | Lease acquisition/reclaim and fencing command orchestration. |
| `artifacts.py` | Local immutable content-addressed publication and verification. |
| `service.py` | T1–T8 use-case orchestration; no provider or live trace integration. |
| `config.py` | Explicit bounded local DB/artifact paths and runtime limits. |

No scheduler, dispatcher, release registry, generic reconciler, GC, or provider adapter is in this inventory. Module boundaries may be consolidated if the final approved implementation plan demonstrates a smaller dependency surface, but responsibilities and invariants cannot be dropped.

### 11.2 Proposed test package

Root: `research/runtime_architecture_switching/tests/ras_replay/`

| Proposed module | Required coverage |
|---|---|
| `test_canonical_identity.py` | Canonical parsing, duplicate-key rejection, numeric bounds, digest and identity test vectors. |
| `test_sqlite_schema.py` | Exactly six tables, migration refusal, FK enablement, composite committed-output FK and constraints. |
| `test_sqlite_idempotency.py` | Same-request idempotency, changed digest conflict, one partition, first job transition. |
| `test_leases_fencing.py` | Acquire/reclaim, expiry equality, generation increments, stale worker rejection, attempt fencing. No renewal/release. |
| `test_local_artifacts.py` | No-replace publication, identical blob reuse, digest/key mismatch, corruption rejection. |
| `test_atomic_output_commit.py` | T5 atomicity, outbox ordinal zero, idempotent retry, conflict, uncertain acknowledgement. |
| `test_persistence_isolation.py` | Dedicated path/config isolation and protected-file non-interference. |
| `test_job_terminal_states.py` | T7 success close-out, T8 failure, terminal-state immutability. |

Test fixtures must use synthetic payloads only. No external provider calls, live user traces, benchmark datasets, or production credentials.

## 12. Acceptance evidence matrix

All entries below are proposed future acceptance evidence; none has been generated.

| Gate | Required evidence | Stop condition |
|---|---|---|
| A-01 Schema | Fresh DB introspection shows exactly six tables and intended indexes. | Extra/missing table or index mismatch. |
| A-02 Migration | Exact checksum/version verification and mismatch refusal. | Unknown schema accepted or migration mutation. |
| A-03 Referential integrity | FK enabled on every connection; invalid and cross-partition references rejected. | Any FK bypass. |
| A-04 Canonical identity | Pinned byte-level test vectors pass. | Platform-dependent identity. |
| A-05 Idempotency | Same request creates one job/partition; changed digest conflicts. | Duplicate logical job. |
| A-06 Lifecycle | T1/T2/T3/T7/T8 state transitions and versions consistent. | Impossible or partial transition. |
| A-07 Fencing | Reclaim increments generation; stale generation cannot mutate state. | Stale commit/failure accepted. |
| A-08 Attempts | Sequential generation history retained; one active; one terminalization. | Terminal mutation or parallel active attempt. |
| A-09 Artifact durability | No-replace publication and exact digest verification under target FS. | Overwrite, corrupt acceptance, unsupported primitive. |
| A-10 Atomic output | Fault injection proves all-or-none output/partition/attempt/outbox tuple. | Partial commit tuple. |
| A-11 Event identity | Ordinal zero event tuple and deterministic event ID verified. | Duplicate or divergent event identity. |
| A-12 Isolation | Replay paths do not overlap protected data and code. | Any protected-path modification. |
| A-13 Resource bounds | Input, payload, worker, busy timeout, retry limits explicit. | Unbounded resource use. |
| A-14 Recovery semantics | Uncertain acknowledgement read-back returns correct result. | Blind retry or false success. |

## 13. Environment blockers

The following are not resolved by design documentation and must be established on the actual target environment:

1. Target OS, filesystem type, mount options, and path semantics.
2. Atomic no-replace publication primitive and concurrent publication behavior.
3. File and directory sync durability behavior.
4. Actual Python and SQLite runtime versions.
5. Selected SQLite journal and synchronous settings and their verified behavior.
6. Busy timeout, retry budget, maximum payload size, worker bound, and database path.
7. Trusted UTC clock source, precision, and wall-clock jump policy.
8. Identifier grammar and maximum lengths.
9. Duplicate JSON key handling and integer bounds in the chosen parser.
10. Composite foreign-key DDL support and transaction behavior on the pinned SQLite version.
11. Exact migration file checksum test fixture.
12. Read-only worktree/path collision audit including ignored and untracked files.

Do not infer the target machine's properties from a separate execution environment. No environment probes have been run.

## 14. Protected repository boundaries and preflight

Protected:
- existing `database.py`, experiment database, and `ExperimentLedger`;
- task-checkpoint manager and schema;
- C1 executor and provider-agnostic execution contracts;
- fixed `FourConditionRunner` and A/B/C/D treatment semantics;
- budget guard and token accounting;
- OpenAI-specific executor, aggregator, and frozen OpenAI pilot configuration;
- all unrelated source, tests, configuration, artifacts, and untracked/ignored files.

Before any separately approved source change, perform a read-only preflight:
1. Confirm repository and branch.
2. Inspect worktree status including untracked and ignored paths.
3. Enumerate proposed target paths and parent directories.
4. Detect file, directory, symlink, case-folding, and import-name collisions.
5. Verify no proposed path overlaps protected paths.
6. Record existing hashes and status of any potentially affected path.
7. Stop on any unexpected or ambiguous path; never overwrite or clean automatically.

This preflight is not performed by this phase and requires separate approval.

## 15. Explicit authorization matrix

| Activity | Current authorization |
|---|---|
| Documentation-only Git commit | Allowed for this phase sequence. |
| Read-only repository/worktree/path preflight | Not authorized. |
| Source-file creation or editing | Not authorized. |
| Test-file creation or editing | Not authorized. |
| Temporary SQLite DB creation | Not authorized. |
| Artifact-root creation or filesystem writes | Not authorized. |
| SQLite/filesystem capability probes | Not authorized. |
| Test execution or fault injection | Not authorized. |
| Replay job or dataset construction | Not authorized. |
| Live trace ingestion or provider calls | Not authorized. |
| Shadow sessions, pilots, benchmarks, experiments | Not authorized. |

Approvals are independent. Source-edit approval does not authorize tests; test creation does not authorize test execution; database approval does not authorize filesystem probing; and runtime verification does not authorize replay/experimental work. A user saying “next” authorizes the next documentation phase only.

## 16. Final implementation gate

### Logical design gate

<badge color="success">Consolidated</badge>

The first-slice logical design has a single transaction inventory, six-table boundary, explicit state machines, stable identity rules, corrected event ordinal, artifact reuse semantics, and defined failure behavior.

### Environment gate

<badge color="warning">Open</badge>

Platform and SQLite capability facts remain unverified. They require an approved target-environment review and evidence for the blockers in Section 13.

### Repository gate

<badge color="warning">Open</badge>

The worktree/path preflight has not been performed. Existing untracked and ignored content must be preserved.

### Authorization gate

<badge color="warning">Closed — no implementation approval</badge>

No source, test, database, filesystem, or runtime activity is authorized.

**Final decision: NO-GO for implementation.** Phase 79G closes the documentation reconciliation step, not the implementation authorization step. The next action is a separate authorization review for read-only preflight and environment evidence. Only after those results are reviewed may source implementation be considered.

## 17. Relationship to the primary RAS research

Replay persistence remains supporting evaluation infrastructure. The central research question remains whether an orchestrator can detect runtime deterioration and estimate whether a specific alternative execution architecture is likely to improve success, cost, latency, or risk enough to justify switching.

The fixed C1/C2 causal intervention, partial-execution recovery investigation, and adaptive RAS policy evaluation remain separate research layers. This infrastructure design does not establish novelty or empirical effectiveness.

## 18. Phase conclusion and next step

**Phase 79G conclusion:** The six-table synthetic persistence vertical slice has been consolidated into one normative contract covering schema, canonical identity, state machines, T1–T8 transactions, fencing, artifacts, outbox identity, proposed source/test inventory, acceptance evidence, environmental blockers, protected paths, and independent authorization gates.

**Next phase:** Phase 79H — Replay Persistence Read-Only Preflight Authorization Request and Environment Evidence Plan. It should present the exact limited scope of read-only repository/path inspection and the separate target-environment facts required, without performing those actions unless explicitly authorized.

**Authorization statement:** No source code or tests were created or changed. No tests, probes, databases, artifact directories, replay jobs, provider calls, shadow sessions, pilots, or experiments were run or created.
