# Phase 79F — Replay Persistence Schema Consistency Audit and Pre-Implementation Decision Register

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Audited documents:** Phases 79B, 79C, 79D, and 79E  
**Status:** Documentation-only consistency audit; no source files, tests, databases, or runtime artifacts changed or created.

## 1. Executive decision

**Design decision: CONDITIONAL GO for a consolidated contract amendment.**  
**Implementation decision: NO-GO.**  
**Runtime verification decision: NO-GO.**

The Phase 79C–79E sequence has a coherent minimal persistence direction, but the audit found material mismatches that must be resolved before implementation. The most consequential are:

1. Job lifecycle cannot reach the RUNNING state required by the success transaction.
2. Phase 79D promises lease renewal/release coverage, but Phase 79E does not specify those operations.
3. Phase 79D's outbox identity includes an ordinal, while Phase 79E omits the ordinal field.
4. Phase 79E makes the artifact key unique in the output table, which prevents distinct logical outputs from referencing the same content-addressed blob.
5. The partition's committed-output reference is only an application invariant, despite being suitable for a relational foreign-key constraint.
6. "Append-only attempts" is used without distinguishing immutable attempt identity from the one permitted terminal-state update.
7. The proposed source/test manifest and the first-slice transaction boundary need a single authoritative list of operations and explicit deferrals.

This phase records decisions and required amendments. It does not itself rewrite the earlier specifications or authorize code changes. Phase 79G should publish a consolidated, internally consistent contract amendment and implementation gate.

## 2. Audit scope and authority

Documents fetched from the target branch for this audit:

- Phase 79B — Final Contract Reconciliation and Environment Decision Record.
- Phase 79C — Contract Amendments and Minimal Vertical-Slice Boundary.
- Phase 79D — Vertical-Slice Readiness Checklist and Change Manifest.
- Phase 79E — Field-Level Schema and SQLite Transaction Specification.

Precedence remains:
1. Phase 79C defines the minimal slice boundary and normative behavior.
2. Phase 79D defines the candidate additive file/test manifest and readiness workflow.
3. Phase 79E supplies the proposed field-level schema and transaction details, subject to corrections in this audit.
4. Phase 79B preserves the NO-GO decision and unverified environment facts.
5. Earlier Phase 78 documents are supporting design history, not authority to enlarge this slice.

The Phase 79E schema is not treated as validated SQL. No live SQLite runtime was queried and no SQL was executed.

## 3. Consistency findings

### F-01 — Job CREATED-to-RUNNING transition is missing

**Evidence:** Phase 79E T1 creates the job with status CREATED. T2 acquires a partition lease but changes only the partition and attempt. T3 changes the partition to RUNNING but does not change the job. T7 requires job status RUNNING before changing it to SUCCEEDED.

**Impact:** A valid execution path leaves the job CREATED, making the specified T7 predicate impossible to satisfy.

**Decision:** Add a job lifecycle transition to T2. On the first successful lease acquisition, atomically change job CREATED -> RUNNING and increment job status_version. On later lease reclaims, require job RUNNING and leave its job status/version unchanged. The job and partition updates, attempt insertion, and lease grant must commit or roll back together.

**Required amendment:** T2 includes a conditional job update in the same transaction as first lease acquisition. If job is terminal or inconsistent with partition state, fail closed.

### F-02 — Job and partition failure transitions are underspecified

**Evidence:** Phase 79E schema permits FAILED states and defines error fields, but no transaction specifies a complete attempt/partition/job failure transition. The job CHECK constraint requires terminal_at for FAILED; partition CHECK requires leases cleared outside LEASED/RUNNING; attempt CHECK requires finished_at for non-ACTIVE states.

**Impact:** Implementers could create partial failure handling or leave state combinations that satisfy individual rows but violate cross-table lifecycle invariants.

**Decision:** Define one narrow T8 terminal-failure transaction for a currently owned, current-generation attempt. It atomically transitions ACTIVE attempt -> FAILED, RUNNING/LEASED partition -> FAILED, and RUNNING job -> FAILED; clears partition lease fields; sets terminal timestamps and a stable error code; increments job and partition status versions. No failure outbox event is created in this first slice. A stale generation cannot fail current state. Failure before any lease is acquired, automatic retries, recovery from FAILED, and retry policy are deferred.

**Required amendment:** Add T8 and state preconditions. Distinguish terminal failure from transient storage/SQLite errors, which must not be converted into terminal job failure automatically.

### F-03 — Lease renewal and release appear in the test manifest but lack contracts

**Evidence:** Phase 79D lists renewal and release in `test_leases_fencing.py`. Phase 79C describes lease operations and acceptance coverage, but Phase 79E specifies acquisition/reclaim and attempt-running transition without a renewal or release transaction.

**Impact:** The test manifest asks for behavior that has no agreed semantics. An ad hoc renewal/release implementation could weaken fencing or terminal-state protection.

**Decision:** Defer lease renewal and voluntary release from the first vertical slice. The first slice supports acquire, expiry-based reclaim, and terminal completion/failure only. Remove renewal/release from the first-slice acceptance test; retain them as a future extension requiring a new contract.

**Required amendment:** Update the Phase 79D test manifest in the consolidated contract. Do not add unimplemented methods merely to satisfy a test name.

### F-04 — Outbox ordinal is present in one contract but absent in the schema

**Evidence:** Phase 79D states that outbox event identity and uniqueness include aggregate/version/type/ordinal. Phase 79E defines no ordinal column and uses uniqueness on aggregate type, aggregate ID, aggregate version, and event type.

**Impact:** The identity contract and DDL cannot both be implemented as written. Event ID derivation is also not fully bound to the uniqueness tuple.

**Decision:** Add `event_ordinal INTEGER NOT NULL DEFAULT 0` to `replay_outbox`. Require `CHECK(event_ordinal >= 0)`. The uniqueness key becomes `(aggregate_type, aggregate_id, aggregate_version, event_type, event_ordinal)`. The first slice emits exactly one output-commit event for the partition commit with ordinal 0. The stable event ID is domain-separated from the canonical tuple, including the ordinal.

**Required amendment:** Define exact event-ID input encoding in the identity contract and add schema/index/fixture coverage. No dispatcher is introduced.

### F-05 — UNIQUE artifact_key conflicts with content-addressed blob reuse

**Evidence:** Phase 79C defines artifact identity as `sha256/<content_sha256>`. Phase 79E declares `artifact_key TEXT NOT NULL UNIQUE` in `replay_outputs`.

**Impact:** The same immutable blob cannot be referenced by two distinct logical output bindings, even when both outputs intentionally contain identical bytes. This conflates blob identity with logical output identity.

**Decision:** Remove the table-level UNIQUE constraint from `replay_outputs.artifact_key`. Keep `content_sha256` and artifact key immutable, validate that the key is exactly derived from the digest, and preserve uniqueness on `operation_key` and `(job_id, partition_id, stage_id, logical_output_key)`. Identical content may be reused by multiple logical output rows. Physical blob publication remains create-if-absent and digest-verified.

**Required amendment:** Add tests for same digest reused across logical outputs and for digest/key mismatch rejection. This does not authorize reference counting or garbage collection.

### F-06 — committed_output_id lacks a database-level referential constraint

**Evidence:** Phase 79E explicitly treats the partition's `committed_output_id` relationship as an application invariant. The output row already carries job and partition IDs and is inserted before the partition is updated to COMMITTED in T5.

**Impact:** A malformed direct SQL write could leave a COMMITTED partition pointing to a nonexistent output or an output belonging to a different partition.

**Decision:** Prefer a composite foreign key from `replay_partitions(committed_output_id, partition_id, job_id)` to `replay_outputs(output_id, partition_id, job_id)`, backed by a matching UNIQUE parent key. NULL committed_output_id keeps the FK inactive for non-committed states. Confirm the exact SQLite DDL and insertion/update order in a future target-runtime capability test before implementation. If the pinned SQLite runtime cannot enforce this as specified, stop and return for design review; do not silently downgrade to application-only enforcement.

**Required amendment:** Add the composite parent key and child foreign key to the schema proposal, retain the CHECK linking COMMITTED status to non-NULL output ID, and test cross-partition mismatch rejection.

### F-07 — "Append-only attempt" wording conflicts with terminal status updates

**Evidence:** Phase 79C/79D describe append-only attempt records. Phase 79E permits ACTIVE -> SUCCEEDED/FAILED/FENCED updates.

**Impact:** Literal row immutability would prevent terminalization; unrestricted updates would undermine the audit history.

**Decision:** Define attempts as append-only in identity and history, with exactly one constrained terminalization update. Immutable fields are attempt ID, job ID, partition ID, attempt number, fencing generation, worker ID, and started_at. The only permitted update is ACTIVE -> one of SUCCEEDED, FAILED, or FENCED, setting finished_at and optional failure metadata. Terminal rows cannot be updated or deleted. No later correction-in-place is allowed.

**Required amendment:** Express this as a one-way state transition contract and test repeated terminalization and terminal-row mutation rejection.

### F-08 — One "attempt path" is ambiguous under lease reclaim

**Evidence:** Phase 79D describes one attempt path, while Phase 79C/79E support reclaim with a new fencing generation and new attempt row.

**Impact:** The file manifest could be interpreted as allowing only one attempt total, contradicting reclaim semantics.

**Decision:** The first slice has one job, one partition, and one successful output path, but may have multiple sequential attempt rows due to lease reclaim. At most one ACTIVE attempt exists at any instant. Each successful acquisition creates exactly one attempt for a unique generation. No parallel attempts or scheduler are included.

**Required amendment:** Replace "one attempt path" with "one partition execution path with sequential lease-generation attempts" wherever used.

### F-09 — Lease expiry and fencing are conceptually consistent but need a single boundary rule

**Evidence:** Phase 79C recommends expiry at `now_utc >= lease_expires_at`; Phase 79E requires an unexpired lease for T3/T5 and uses UTC persisted expiry with monotonic local duration measurement.

**Impact:** If different operations use different equality or clock sampling rules, workers could disagree about whether a lease is still valid.

**Decision:** Adopt one rule: a lease is valid only while `now_utc < lease_expires_at`; it is expired when `now_utc >= lease_expires_at`. T2 reclaim, T3 start, T5 commit, and T8 failure must use a single trusted UTC instant per transaction and the same precision. Fencing generation remains the authoritative stale-writer defense. Clock anomalies can delay or accelerate reclaim; multi-host clock guarantees remain out of scope.

**Required amendment:** Add equality and adjacent-precision fixtures; do not introduce a second lease authority.

### F-10 — Event ordinal, event version, and aggregate version need distinct meanings

**Evidence:** Phase 79E uses partition status_version as aggregate_version, while Phase 79D mentions an ordinal. Event schema version is also present.

**Impact:** These three version dimensions could be conflated.

**Decision:**
- `aggregate_version` is the partition status_version after the output-commit transition;
- `event_ordinal` orders multiple events for the same aggregate version; first slice uses 0;
- `event_schema_version` identifies the payload schema and is independent of aggregate version.

The first slice emits one event for one aggregate transition. No ordering or delivery guarantee beyond durable insertion is implied.

### F-11 — Operation identity and event identity need explicit binding

**Evidence:** Phase 79E accepts caller-supplied operation_key and event_id but does not fully specify their exact derivation in the table section. Phase 79C expects stable identities across retries.

**Impact:** A caller could accidentally mint a new event ID for a retry or reuse an operation key with a different output tuple.

**Decision:** The operation key is deterministically derived from a domain-separated canonical tuple containing job ID, partition ID, stage ID, and logical output key. Event ID is deterministically derived from a separate domain and the canonical tuple (aggregate type, aggregate ID, aggregate version, event type, ordinal). Both remain stable across retries. The commit transaction verifies stored values rather than trusting newly generated retry IDs.

**Required amendment:** Pin the exact tuple field order, encoding, domain tags, and test vectors in the consolidated identity contract. Avoid ambiguous delimiter concatenation.

### F-12 — Job status and partition status authority needs explicit separation

**Evidence:** Phase 79E has independent status/status_version fields for jobs and partitions. T5 commits a partition; T7 closes the job.

**Impact:** It is unclear whether output commit alone means job success.

**Decision:** Partition COMMITTED means its one logical output has been atomically bound and the outbox event persisted. Job SUCCEEDED means T7 has independently verified the committed partition/output metadata and performed terminal close-out. T5 must not mark the job SUCCEEDED. T8 terminal failure marks both partition and job FAILED atomically.

### F-13 — Error fields and terminal-state constraints need consistent validation

**Evidence:** Job, partition, and attempt records have differing error-field definitions; schema checks require an error_code in some FAILED states but permit an optional digest.

**Impact:** Implementations could produce inconsistent error representations or store sensitive raw details.

**Decision:** Keep stable bounded `error_code` mandatory for terminal FAILED states and `error_digest` optional. Store no raw exception text, prompts, provider payloads, or secrets in these fields. Error digest input must be canonical and redacted. FENCED is not a failure and carries no failure metadata.

**Required amendment:** Define per-table CHECK constraints and ensure T8 writes only the stable code and optional digest.

### F-14 — Migration bootstrap and verification are acceptable but need exact artifact identity

**Evidence:** Phase 79E specifies an immutable initial migration checksum and fail-closed version checks, but leaves open whether checksum bytes are SQL source bytes or a separately canonicalized representation.

**Impact:** Whitespace or line-ending transformations could produce divergent migration identities if the source of checksum bytes is not fixed.

**Decision:** Use the exact UTF-8 byte sequence of the committed migration SQL file after repository checkout as the checksum input; normalize neither line endings nor whitespace at runtime. Store a fixed migration ID and expected SHA-256 constant in the migration registry definition. Verify the runtime file bytes against the pinned constant before execution. Any migration content change requires a new migration ID/version, not an in-place edit.

**Required amendment:** Specify encoding, line-ending preservation, and checksum test vectors in Phase 79G. The initial migration file is not created by this phase.

### F-15 — "Append-only outbox" and diagnostic enumeration are compatible only if rows never mutate

**Evidence:** Phase 79E calls outbox rows immutable and append-only while defining a created_at diagnostic index. No delivery state is included.

**Impact:** Future dispatch semantics could tempt implementers to add delivery columns or mutate events in place.

**Decision:** Keep the first-slice outbox strictly append-only and write-only. There is no delivered flag, attempt count, lease, consumer cursor, or dispatcher. Any future delivery system must be separately designed, likely with a separate delivery ledger or additive schema migration after review.

### F-16 — Job failure and output-commit event semantics must not be conflated

**Evidence:** The outbox event defined in the first slice is OUTPUT_COMMITTED. Failure handling is not defined as an outbox event.

**Impact:** Adding a failure event without schema and identity design could expand the scope and imply dispatch semantics.

**Decision:** T8 writes no outbox event. The first slice's only event type is OUTPUT_COMMITTED. Failure observability is through authoritative job/partition/attempt rows and bounded error metadata. New event types require a separate versioned design.

## 4. Consolidated first-slice state machine

### 4.1 Job

| Current | Event | Next | Rule |
|---|---|---|---|
| CREATED | First successful partition lease acquisition | RUNNING | Same transaction as lease and attempt creation. |
| RUNNING | Partition committed and verified, T7 close-out | SUCCEEDED | Terminal; metadata checks must pass. |
| RUNNING | Current attempt terminally fails, T8 | FAILED | Same transaction as partition and attempt failure. |
| SUCCEEDED / FAILED | Any event | No transition | Terminal. |

No job cancellation, pause, retry-after-terminal, or manual repair operation is included.

### 4.2 Partition

| Current | Event | Next | Rule |
|---|---|---|---|
| PENDING | Lease acquired | LEASED | Generation increments; attempt inserted. |
| LEASED | Current owner marks execution started | RUNNING | Owner/generation/expiry validated. |
| LEASED / RUNNING | Lease expires and new owner reclaims | LEASED | Old ACTIVE attempt becomes FENCED; generation increments; new attempt inserted. |
| RUNNING | Output commit T5 | COMMITTED | Output, partition, attempt, and outbox commit atomically. |
| LEASED / RUNNING | Current attempt terminally fails T8 | FAILED | Lease cleared; job and attempt fail atomically. |
| COMMITTED / FAILED | Any event | No transition | Terminal. |

### 4.3 Attempt

| Current | Event | Next |
|---|---|---|
| ACTIVE | Successful output commit | SUCCEEDED |
| ACTIVE | Expired lease reclaimed by newer generation | FENCED |
| ACTIVE | Current-generation terminal failure | FAILED |
| SUCCEEDED / FAILED / FENCED | Any event | No transition |

At most one ACTIVE attempt per partition is allowed. Historical attempt rows remain available.

## 5. Corrected six-table schema decisions

This section records the schema changes Phase 79G must incorporate. It is not executable DDL.

| Table | Decision |
|---|---|
| `schema_migrations` | Keep four-field migration registry; pin exact SQL-byte checksum and immutable migration ID. |
| `replay_jobs` | Keep fields; add T2 CREATED -> RUNNING and T8 RUNNING -> FAILED transaction semantics. |
| `replay_partitions` | Keep fields; add composite FK for committed output reference if verified on target SQLite. |
| `replay_attempts` | Keep fields; define immutable identity plus one ACTIVE-to-terminal update. |
| `replay_outputs` | Remove UNIQUE from artifact_key; keep operation and logical-output uniqueness; add composite UNIQUE parent key for committed-output FK. |
| `replay_outbox` | Add event_ordinal; include it in uniqueness and deterministic event ID. |

The six-table boundary is unchanged. No release table, lease table, dispatcher table, or separate artifact catalog is added.

## 6. Corrected transaction inventory

The consolidated contract must specify these operations and no others for the first slice:

1. **T1 — Create/retrieve job and one partition:** scoped idempotency; exact same request returns same records; changed request conflicts.
2. **T2 — Acquire/reclaim lease:** conditional job start on first acquisition; fence prior active attempt on reclaim; increment generation; insert new attempt.
3. **T3 — Mark attempt running:** current owner/generation and unexpired lease only.
4. **T4 — Publish artifact:** outside database transaction; immutable no-replace publication and digest verification.
5. **T5 — Commit output:** one atomic output row + partition COMMITTED + attempt SUCCEEDED + ordinal-zero OUTPUT_COMMITTED outbox event.
6. **T6 — Resolve uncertain acknowledgement:** authoritative read-back by stable operation identity; no blind new key.
7. **T7 — Close job successfully:** RUNNING -> SUCCEEDED only after committed partition/output metadata is verified.
8. **T8 — Terminal failure:** current active generation only; atomically fail attempt, partition, and job; clear lease; no outbox event.

Explicitly excluded: lease renewal, voluntary release, concurrent attempts, multi-partition scheduling, automatic retries after terminal failure, dispatcher/delivery, release registry, background reconciliation, GC, backup/restore automation, network/cloud storage, live trace ingestion, and provider calls.

## 7. Corrected identity and uniqueness register

| Identity | Required uniqueness | Retry behavior |
|---|---|---|
| Job | `(idempotency_scope, idempotency_key)` | Same request digest returns same job; different digest conflicts. |
| Partition | `(job_id, partition_key)` | Deterministic same partition only. |
| Attempt | `(partition_id, attempt_number)` and `(partition_id, fencing_generation)` | New generation creates a new attempt; never reuse generation. |
| Logical output | `(job_id, partition_id, stage_id, logical_output_key)` | Existing identical binding is idempotent; different binding conflicts. |
| Operation | `operation_key` | Same immutable tuple only; mismatch is conflict. |
| Blob | Content digest and derived artifact key | Same bytes may be reused by multiple logical outputs; verify existing blob. |
| Outbox event | `(aggregate_type, aggregate_id, aggregate_version, event_type, event_ordinal)` | Same event tuple yields same event ID and payload; mismatch is integrity failure. |

All compound identities must use versioned canonical encoding and domain separation, not delimiter concatenation. The exact byte-level test vectors are a Phase 79G deliverable.

## 8. Corrected first-slice test manifest

Keep the Phase 79D eight-module test layout, with the following scope corrections:

| Test module | Required first-slice coverage |
|---|---|
| `test_canonical_identity.py` | Canonical value rejection, stable digests, job/partition/operation/event IDs, ordinal fixtures. |
| `test_sqlite_schema.py` | Exactly six tables, migration checksum/version refusal, FK enablement, composite output FK, schema constraints. |
| `test_sqlite_idempotency.py` | Same request idempotency, changed request conflict, exactly one partition, job state start. |
| `test_leases_fencing.py` | Acquire, expiry equality boundary, reclaim, generation increment, stale attempt fencing; **no renewal/release** in this slice. |
| `test_local_artifacts.py` | Content-addressed publication, identical blob reuse, no-overwrite, corruption and digest/key mismatch. |
| `test_atomic_output_commit.py` | T5 atomicity, output/attempt/partition/outbox tuple, ordinal zero, duplicate retry, uncertain acknowledgement. |
| `test_persistence_isolation.py` | Dedicated replay paths and protected-file non-interference. |
| `test_job_terminal_states.py` | T7 successful close-out; T8 current-generation terminal failure; terminal-state immutability. |

The eighth test module is added because job/partition/attempt lifecycle behavior is now explicit and should not be hidden inside unrelated test files. Any new path must be added to the Phase 79D manifest through the Phase 79G consolidation before implementation.

All tests remain proposed and unexecuted.

## 9. Open decisions retained as explicit blockers

The audit resolves logical contract mismatches but cannot resolve environmental facts. These remain hard pre-implementation blockers:

| ID | Blocker | Required evidence |
|---|---|---|
| E-01 | Target OS, filesystem, mount options | User-approved target environment record. |
| E-02 | Atomic no-replace publication primitive | Capability evidence on target filesystem, including concurrent publication. |
| E-03 | File and directory durability semantics | Platform-specific sync behavior and failure model. |
| E-04 | Python and SQLite versions | Actual runtime version capture on approved target. |
| E-05 | SQLite journal/synchronous settings | Explicit configuration and target-runtime behavior evidence. |
| E-06 | Busy timeout, retry budget, worker limit, payload cap | Approved bounded configuration. |
| E-07 | Wall-clock source and jump tolerance | Documented clock assumptions and fail-closed rule. |
| E-08 | Exact identifier length/grammar | Final validation table. |
| E-09 | Canonical JSON duplicate-key and integer bounds | Pinned parser behavior and fixtures. |
| E-10 | Migration SQL-byte checksum process | Versioned fixture and immutable migration policy. |
| E-11 | Composite foreign-key DDL compatibility | SQLite capability test on approved runtime. |
| E-12 | Local worktree and path collisions | Read-only preflight; preserve untracked and ignored files. |

No blocker may be waived by assuming the local model/container environment matches the user's development machine.

## 10. Implementation authorization gate

The current authorization state remains:

| Activity | State |
|---|---|
| Documentation-only Git commit | Allowed |
| Read-only branch/worktree/path preflight | Not performed; separate approval required |
| Source-file creation or edits | Not authorized |
| Test-file creation or edits | Not authorized |
| Temporary SQLite DB creation | Not authorized |
| Artifact-root creation or filesystem writes | Not authorized |
| SQLite/filesystem capability probes | Not authorized |
| Unit/integration/fault-injection test execution | Not authorized |
| Replay jobs or dataset construction | Not authorized |
| Live traces, provider calls, shadow sessions, pilots, experiments | Not authorized |

Any later authorization must explicitly enumerate which of these activities is permitted. Source approval does not authorize tests; test creation does not authorize test execution; temporary artifacts do not authorize replay runs; and a documentation "next" does not authorize runtime actions.

## 11. Protected repository boundaries

The following remain unchanged and protected:
- existing experiment database, `database.py`, and `ExperimentLedger`;
- task-checkpoint manager and schema;
- C1 executor and provider-agnostic execution contracts;
- fixed `FourConditionRunner` and A/B/C/D treatment semantics;
- budget guard and token accounting;
- OpenAI-specific executor, aggregator, and frozen OpenAI pilot configuration;
- all unrelated source, tests, configuration, artifacts, and untracked/ignored work.

The proposed replay package remains additive under `research/runtime_architecture_switching/src/ras_replay/`, with dedicated tests under `research/runtime_architecture_switching/tests/ras_replay/`. Any collision is a stop condition, not permission to overwrite.

## 12. Go/no-go decision

### GO
- Continue documentation-only reconciliation.
- Publish a consolidated Phase 79G contract amendment containing the decisions in this register.
- Preserve the six-table, single-host, synthetic first-slice boundary.
- Keep implementation and empirical claims separate from design.

### NO-GO
- Do not implement until Phase 79G is reviewed and the environment blockers are resolved.
- Do not execute SQL, create a database, probe filesystem capabilities, run tests, or generate runtime artifacts.
- Do not expand to a scheduler, replay engine, dispatcher, release registry, reconciler, GC, live traces, or provider calls.
- Do not modify protected components or infer authorization from the phase sequence.

**Final decision:** The schema is not yet implementation-ready. The logical inconsistencies are now enumerated with proposed resolutions; environmental capability and authorization gates remain open.

## 13. Relationship to the primary RAS research

Replay persistence remains supporting evaluation infrastructure, not the research contribution itself. The central RAS question remains whether runtime evidence can identify deterioration in the current architecture and estimate whether a particular alternative is likely to improve task success, cost, latency, or risk enough to justify switching.

The fixed C1/C2 causal intervention, partial-execution recovery investigation, and adaptive RAS policy evaluation remain distinct. Nothing in this audit establishes that adaptive switching is novel or empirically effective.

## 14. Phase conclusion and next step

**Phase 79F conclusion:** The audit identified and dispositioned 16 logical consistency findings across lifecycle transitions, lease operations, outbox identity, content-addressed artifact reuse, referential integrity, attempt immutability, and transaction semantics. It also produced a corrected transaction inventory, state machines, identity register, test scope, and 12 environmental blockers.

**Next phase:** Phase 79G — Replay Persistence Consolidated Contract Amendment and Final Implementation Gate. It should incorporate the accepted resolutions into one authoritative versioned contract, update the proposed file/test manifest, and state the final implementation gate. It must remain documentation-only unless separate explicit authorization is provided.

**Authorization statement:** No source code or tests were created or changed. No tests, probes, databases, artifact directories, replay jobs, provider calls, shadow sessions, pilots, or experiments were run or created.
