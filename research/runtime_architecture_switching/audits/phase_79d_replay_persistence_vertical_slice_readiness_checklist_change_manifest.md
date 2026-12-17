# Phase 79D — Replay Persistence Vertical-Slice Readiness Checklist and Change Manifest

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78U–78Z and 79A–79C  
**Status:** Documentation-only change manifest; no source files, tests, databases, or runtime artifacts changed or created.

## 1. Executive decision

**Decision: READY FOR A FUTURE AUTHORIZATION REVIEW; NOT READY TO IMPLEMENT OR EXECUTE.**

Phase 79C narrowed the replay persistence target to a synthetic, single-host vertical slice. This phase translates that contract into an exact proposed file manifest, dependency graph, implementation sequence, and evidence checklist.

The manifest is intentionally smaller than the broad Phase 79A proposal. Phase 79A was a preliminary inventory; Phase 79C is the refined scope authority. In particular:
- the first slice uses six tables, not the earlier seven-table proposal;
- `replay_releases` is deferred;
- generic recovery/reconciliation packages, dispatcher, scheduler, and service layers are deferred;
- the first slice has one synthetic job, one partition, one attempt path, one immutable output, and one transactional outbox event;
- no existing shared source or test file is to be modified.

The branch documents and the targeted files previously fetched are not a substitute for a current local working-tree/path-collision preflight. No such preflight was performed here.

## 2. Authority and precedence

Apply these documents in this order when resolving scope:

1. Phase 79C: normative first-slice behavior and contracts.
2. Phase 79B: unresolved platform facts, no-go decision, and environment questions.
3. Phase 79A: authorization boundaries, additive-only rule, and preflight requirements.
4. Phases 78U–78Z: supporting schemas, persistence design, and earlier detailed proposals.

Where an earlier document lists more files or tables than Phase 79C, use the smaller Phase 79C scope for the first slice. Do not silently import deferred functionality from earlier proposals.

## 3. Proposed exact source manifest

All paths below are proposals only. They have not been checked against the live working tree and must be collision-checked before any future authorized change.

Root:
`research/runtime_architecture_switching/src/ras_replay/`

| Proposed path | First-slice responsibility | Depends on |
|---|---|---|
| `__init__.py` | Minimal package boundary; no eager side effects. | None |
| `contracts/__init__.py` | Exports only stable first-slice records and errors. | contracts modules |
| `contracts/records.py` | Typed immutable records for job, partition, attempt, output, lease, outbox event, commands, and results. | Standard library; existing project validation conventions only if compatible |
| `contracts/errors.py` | Stable error codes and typed failures from Phase 79C. | Standard library |
| `identity/__init__.py` | Identity package boundary. | None |
| `identity/canonical.py` | `ras-replay-json-v1` canonical value validation, byte encoding, and domain-separated digest. | Standard library |
| `identity/keys.py` | Scoped job idempotency identity, operation key, content digest identity, and stable outbox event ID. | `identity/canonical.py`, standard library |
| `persistence/__init__.py` | Persistence package boundary. | None |
| `persistence/protocols.py` | Narrow metadata repository and artifact-store protocols required by this slice. | `contracts/records.py`, `contracts/errors.py` |
| `persistence/sqlite_schema.py` | Six-table DDL, schema version, immutable migration identifiers/checksums, and fail-closed migration runner. | Standard library `sqlite3`, `contracts/errors.py` |
| `persistence/sqlite_metadata.py` | Replay-only connection policy, job/partition/attempt operations, lease/fencing, atomic output/outbox commit, and authoritative read-back. | `sqlite_schema.py`, protocols, identity, contracts |
| `persistence/local_artifacts.py` | Bounded immutable content-addressed write, read, digest verification, and no-overwrite behavior. | Protocols, identity, contracts |
| `persistence/factory.py` | Explicit construction/wiring of replay-only SQLite and local artifact adapters; no global singleton. | Concrete adapters and protocols |

**Not included in this manifest:** `repositories.py`, generic service container, scheduler, replay engine, worker daemon, outbox dispatcher, release registry, reconciliation framework, GC, live-trace adapters, RAS runtime integration, provider adapters, and cloud/network storage.

A file may be split only if implementation complexity makes a module materially unmanageable. Any new file is a scope change and requires an updated manifest and review; do not create speculative abstraction layers.

## 4. Proposed exact test manifest

Root:
`research/runtime_architecture_switching/tests/ras_replay/`

| Proposed path | Test responsibility |
|---|---|
| `__init__.py` | Test package marker only if required by repository conventions. |
| `test_canonical_identity.py` | Canonical fixtures, versioned digest, invalid values, key determinism, and identity conflicts. |
| `test_sqlite_schema.py` | Migration order/checksum/future-version refusal, foreign keys, effective PRAGMA configuration, and temporary DB isolation. |
| `test_sqlite_idempotency.py` | Job create/retrieve, same-key/same-request, conflicting request, deterministic partition identity. |
| `test_leases_fencing.py` | Acquire, renew, release, expiry boundary, reclaim generation, and stale worker rejection. |
| `test_local_artifacts.py` | Bounded write, no-overwrite publication, identical-content retry, collision/integrity error, and supported crash-window behavior. |
| `test_atomic_output_commit.py` | Output + partition transition + outbox atomicity, rollback, duplicate retry, uncertain-ack read-back, and conflict handling. |
| `test_persistence_isolation.py` | Replay DB/artifact root isolation and proof that protected paths are not written by the replay adapter. |

Tests must use temporary isolated directories and databases created only during an explicitly authorized test run. No test should point at or mutate existing experiment databases, task checkpoints, or user data.

Fault-injection cases should initially be implemented as deterministic unit/integration seams inside these focused test modules. A separate generalized fault-injection framework is not part of the first slice.

## 5. Six-table schema manifest

The first migration creates exactly the following tables:

1. `schema_migrations`
2. `replay_jobs`
3. `replay_partitions`
4. `replay_attempts`
5. `replay_outputs`
6. `replay_outbox`

Do not create `replay_releases` in the first slice. Do not add speculative columns or tables without a documented contract requirement.

### 5.1 Table responsibility and critical constraints

| Table | Critical invariants |
|---|---|
| `schema_migrations` | Ordered version, stable migration ID, exact checksum, applied timestamp; checksum mismatch and unknown future schema fail closed. |
| `replay_jobs` | Unique `(idempotency_scope, idempotency_key)`; same request digest returns existing job; different digest is conflict. |
| `replay_partitions` | Unique `(job_id, partition_key)`; immutable partition identity; state version and fencing generation are authoritative. |
| `replay_attempts` | Append-only attempt identity; records owner and fencing generation; no rewriting history to make a stale attempt current. |
| `replay_outputs` | Unique stable operation identity and logical output identity; stores artifact key, digest, length, and provenance identity. |
| `replay_outbox` | Event ID and uniqueness include aggregate/version/type/ordinal; inserted atomically with output commit; no dispatcher in this slice. |

Exact SQL column types, nullability, foreign keys, indexes, and CHECK constraints must be copied from the final Phase 79C contract into a schema appendix before coding. If Phase 79C leaves any field-level constraint underspecified, resolve it before creating DDL; do not infer a permissive schema.

## 6. Dependency and import plan

The dependency direction is intentionally one-way:

```text
contracts
   ↑
identity
   ↑
persistence.protocols
   ↑
persistence.sqlite_schema
   ↑
persistence.sqlite_metadata
   ↑
persistence.factory

persistence.local_artifacts ─────┘
```

More precisely:
- contracts must not import persistence modules;
- identity must not import SQLite or filesystem adapters;
- protocols must not import concrete adapters;
- SQLite adapter may use contracts, identity, and schema;
- artifact adapter may use contracts and identity, but not SQLite;
- factory is the composition root and may import concrete adapters;
- tests may import public first-slice modules but must not depend on private implementation details unless testing a specifically documented invariant.

No circular imports, global database connections, module-import filesystem writes, implicit directory creation, or import-time migrations are allowed.

## 7. Configuration and runtime data boundaries

The first slice requires explicit configuration inputs for:
- database path;
- artifact root;
- SQLite journal mode;
- SQLite synchronous mode;
- busy timeout;
- finite retry policy;
- maximum payload bytes;
- maximum worker count;
- lease duration and timestamp precision.

No production defaults should be silently selected for unknown platform capabilities. Configuration must be validated before opening the database or creating the artifact root.

The adapter must reject:
- a database path resolving to the existing experiment ledger;
- an artifact root resolving to the existing task-checkpoint store;
- path traversal or user-controlled artifact path segments;
- unsupported filesystem capability configuration;
- an unknown schema version or migration checksum mismatch.

The exact environment and paths must be provided/approved for a future implementation. Do not infer them from the model/container environment.

## 8. Implementation sequence and stop gates

| Stage | Work (only after authorization) | Required evidence before proceeding |
|---|---|---|
| S0 — Preflight | Read-only branch/worktree/path inventory; inspect existing package conventions; confirm target platform. | No path collision; untracked/ignored work preserved; target OS/filesystem/runtime identified. |
| S1 — Contracts and identity | Add records, errors, canonicalization, and key derivation. | Deterministic fixture tests and reviewed identity derivation. |
| S2 — Schema and connection policy | Add six-table migration and explicit SQLite connection factory. | Migration behavior, checksum refusal, foreign keys, PRAGMAs, and transaction behavior verified on target runtime. |
| S3 — Metadata state transitions | Add job idempotency, partition creation, lease/fencing, attempt history, and output/outbox transaction. | CAS invariants and stale-fence tests pass. |
| S4 — Artifact adapter | Add bounded immutable content-addressed storage. | Target filesystem no-overwrite and durability capability evidence; integrity and crash-window tests pass. |
| S5 — Vertical-slice integration | Wire the adapters and exercise the synthetic one-partition path. | Atomic commit, duplicate retry, uncertain acknowledgement, and isolation gates pass. |

Stop immediately if:
- any proposed file path already exists;
- a protected file appears to require modification;
- the working tree contains untracked or ignored work that could be overwritten or moved;
- target filesystem lacks the required primitive;
- SQLite behavior differs from the declared contract;
- an invariant cannot be implemented without broad shared-code changes;
- a test would touch non-temporary user data;
- an implementation shortcut weakens fencing, immutability, or idempotency.

A stop is a request for a design decision, not permission to alter scope.

## 9. Preflight checklist

Before any future source change, perform a read-only inspection of:
- current branch and HEAD;
- tracked modifications;
- untracked files;
- ignored files in or near proposed destinations;
- all proposed source and test paths;
- existing `ras_replay` directories and names;
- package/test discovery conventions;
- dependency and Python/SQLite version declarations;
- target OS and artifact filesystem;
- actual path resolution for the dedicated database and artifact root.

The preflight must not run cleanup commands, reset, checkout, stash, remove, overwrite, rename, or move user files. Preserve all untracked and ignored work. Record exact findings in a pre-implementation decision note. If the GitHub branch and local checkout differ, treat the local checkout as authoritative for local path collision and worktree safety; do not assume the remote branch describes uncommitted local state.

## 10. Authorization matrix

| Action | Current authorization |
|---|---|
| Read existing repository files for documentation | Permitted for this documentation phase |
| Commit this documentation file | Permitted |
| Read-only source/worktree preflight | Not performed in this phase; request/approval required before implementation work |
| Create source files | Not authorized |
| Create or edit tests | Not authorized |
| Create SQLite database or migration artifact | Not authorized |
| Create artifact root or write files | Not authorized |
| Run unit/integration/fault-injection tests | Not authorized |
| Run replay jobs, collect traces, call providers, shadow, pilot, or experiment | Not authorized |

Explicit approval must distinguish at least:
1. permission for source-file creation;
2. permission for test-file creation;
3. permission for test execution;
4. permission for temporary database and filesystem artifacts;
5. permission for replay pipeline integration;
6. permission for live traces, provider calls, shadow sessions, pilots, or experiments.

Approval for one category does not imply approval for another.

## 11. Acceptance evidence matrix

| Gate | Required evidence | Result now |
|---|---|---|
| M0 — Scope freeze | Phase 79C minimal slice and Phase 79D manifest agree. | Design documented |
| M1 — Collision-free paths | Current local preflight confirms all destinations are new and safe. | Not assessed |
| M2 — Worktree preservation | Untracked/ignored files identified and preserved. | Not assessed |
| M3 — Contract completeness | Field-level DDL constraints and platform settings resolved. | Partially open |
| M4 — Identity | Canonical fixture and stable-key evidence. | Not executed |
| M5 — SQLite | Target-runtime migration, transaction, CAS, lock/retry evidence. | Not executed |
| M6 — Filesystem | Target-filesystem atomic publication and durability evidence. | Not executed |
| M7 — Fencing | Stale generation cannot mutate authoritative state. | Not executed |
| M8 — Atomic commit | Output, partition state, and outbox are all-or-nothing. | Not executed |
| M9 — Retry semantics | Stable identity resolves duplicate/uncertain acknowledgement. | Not executed |
| M10 — Isolation | Existing experiment/checkpoint/protected components unchanged. | Not assessed |
| M11 — Scope discipline | No dispatcher, release registry, scheduler, GC, live integration, or experiments. | Design documented |

No design-only row is an implementation pass. The first slice is accepted only when all applicable runtime gates have approved evidence.

## 12. Reconciliation with earlier proposal inventories

Phase 79A's preliminary inventory included additional files and a seven-table model derived from Phase 78Z. Phase 79C supersedes that broad proposal for the first vertical slice.

The controlling first-slice differences are:
- six tables, with `replay_releases` deferred;
- no generic recovery package or broad reconciler;
- no separate outbox dispatcher;
- no scheduler or worker daemon;
- no replay engine or dataset builder integration;
- no production service/container abstraction;
- one explicit factory only if needed to compose the two concrete adapters.

Do not interpret a path mentioned in Phase 79A as authorization to create it. Only the Phase 79D source and test manifests are candidates for a future, separately authorized change.

## 13. Research boundary

Replay persistence remains evaluation infrastructure. It does not answer the central RAS research question: whether runtime evidence can distinguish deterioration of the current architecture from evidence that a specific alternative is likely to improve success, cost, latency, or risk enough to justify switching.

After this bounded persistence design is resolved, return research attention to deterioration signals, counterfactual action-value estimation, uncertainty-aware decision-making, safe switching, and P7-versus-P4 evaluation. Keep the fixed C1/C2 causal intervention and supporting recovery study separate from adaptive RAS policy evaluation.

No RAS implementation, novelty proof, or empirical effectiveness claim is established by this phase.

## 14. Phase conclusion and next step

**Phase 79D conclusion:** The first replay persistence implementation has a concrete additive file manifest, eight focused test modules, a one-way dependency plan, a six-table schema boundary, and staged acceptance gates. The manifest is ready for a future authorization review, but live path collision checks, worktree preservation, field-level DDL completion, and target-platform capability evidence remain outstanding.

**Next phase:** Phase 79E — Replay Persistence Field-Level Schema and SQLite Transaction Specification. It should turn the six-table outline into exact column definitions, constraints, indexes, and transaction pseudocode, resolving remaining schema-level ambiguity without creating code or a database.

**Authorization statement:** No source code or tests were created or changed. No tests, probes, databases, artifact directories, replay jobs, provider calls, shadow sessions, pilots, or experiments were run or created. The current no-go decision remains in force.
