# Phase 79A — Replay Persistence Implementation Authorization Review and Repository Change Plan

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78U–78Z  
**Status:** Documentation-only authorization review; no source files or tests changed or executed.

## 1. Decision summary

Phase 78Z provides a sufficiently concrete design to prepare a bounded implementation proposal for the replay-persistence reference adapter. It does **not** establish that SQLite or the target filesystem meets the required durability, atomic-create, locking, or fencing properties. Those properties remain acceptance questions for a separately authorized implementation and verification effort.

**Current decision: implementation is not authorized.** The present “next” instruction advances the research-documentation sequence only. It is not approval to:
- create, edit, delete, or move source files or tests;
- create a database, migration, artifact directory, or runtime data;
- run tests, scripts, capability probes, benchmarks, or fault injection;
- create replay jobs, build datasets, collect traces, or run replay;
- invoke model/provider APIs, shadow sessions, pilots, or experiments.

A future explicit approval should identify which actions are authorized. Approval to edit code does not automatically authorize test execution, database creation, replay jobs, provider calls, or experiments.

## 2. Research boundary and rationale

The primary research question remains whether an orchestrator can adaptively select and switch execution architectures during task execution using task requirements and runtime observations to improve reliability while controlling computational cost.

Replay persistence is evaluation infrastructure. It is not the research contribution, and its completion must not be presented as evidence that adaptive RAS has been implemented or validated.

The fixed C1-to-C2 A/B/C/D causal intervention, the supporting partial-execution recovery investigation, and the adaptive RAS policy comparison remain distinct studies. The replay store must not merge their records or redefine their estimands.

## 3. Scope of the proposed first implementation

If separately approved, implement only a local, single-host reference persistence slice with:
- replay-specific SQLite metadata in a dedicated database file;
- replay-specific immutable local filesystem artifacts;
- typed replay records and errors;
- deterministic canonical serialization and stable operation keys;
- metadata, artifact, and outbox adapters;
- bounded lease/fencing and idempotent output-commit behavior;
- focused synthetic tests and fault-injection tests.

The initial slice must not connect to live trace collection, the full replay pipeline, RAS runtime orchestration, LLM providers, shadow mode, pilots, or confirmatory experiments.

### 3.1 Explicit non-goals

No distributed worker deployment, network filesystem support, cloud storage, PostgreSQL adapter, queue broker, generalized scheduler, automatic artifact garbage collection, multi-tenant authorization layer, or production/high-availability claim is in scope.

## 4. Proposed additive repository change set

The following is a proposed file inventory, not a statement that these files currently exist. Before implementation, inspect the branch and reconcile every path against the live tree. If a proposed path already exists, stop and review its contents; do not overwrite it or silently repurpose it.

Root: `research/runtime_architecture_switching/src/ras_replay/`

| Proposed file | Responsibility |
|---|---|
| `__init__.py` | Minimal package boundary and deliberately limited public exports. |
| `contracts/__init__.py` | Contract package exports. |
| `contracts/records.py` | Immutable typed records/enums for jobs, partitions, attempts, outputs, leases, outbox events, releases, and commands/results. |
| `contracts/errors.py` | Stable typed persistence/domain error taxonomy. |
| `identity/__init__.py` | Identity package boundary. |
| `identity/canonical.py` | Versioned canonical JSON/bytes rules and digest calculation. |
| `identity/keys.py` | Deterministic idempotency and operation-key derivation. |
| `persistence/__init__.py` | Persistence package boundary. |
| `persistence/protocols.py` | MetadataRepository, ImmutableArtifactStore, and OutboxRepository protocols. |
| `persistence/sqlite_schema.py` | Replay-only DDL and ordered, checksummed migrations for the seven Phase 78Z tables. |
| `persistence/sqlite_metadata.py` | SQLite connection policy, transaction helpers, CAS, lease/fencing, and metadata operations. |
| `persistence/local_artifacts.py` | Replay-only immutable filesystem put/read/verify behavior. |
| `persistence/repositories.py` | Narrow composition/wiring of the concrete adapters, if needed; avoid a redundant abstraction layer. |
| `recovery/__init__.py` | Recovery package boundary. |
| `recovery/reconciler.py` | Explicit reconciliation of uncertain commits, orphaned blobs, expired leases, and incomplete publication; no autonomous background service. |

Proposed tests root: `research/runtime_architecture_switching/tests/ras_replay/`

| Proposed test file | Primary coverage |
|---|---|
| `contracts/test_records.py` | Record validation, enum constraints, immutable values, invalid state combinations. |
| `identity/test_canonical.py` | Canonical bytes stability, Unicode/number/null behavior, schema-version separation, digest fixtures. |
| `identity/test_keys.py` | Stable keys across retries; distinct keys across scopes/operations; no time/random dependence. |
| `persistence/test_sqlite_schema.py` | Fresh migration, migration ordering/checksum, foreign keys, constraints, schema-version refusal. |
| `persistence/test_sqlite_metadata.py` | Job idempotency, partition creation, CAS transitions, lease acquire/renew/expiry, fencing. |
| `persistence/test_local_artifacts.py` | Exclusive creation, same-content retry, conflicting-content refusal, partial-write handling, digest/length verification. |
| `persistence/test_output_commit.py` | Atomic output-row/outbox transaction, duplicate operation resolution, logical-output conflict, stale fencing rejection. |
| `persistence/test_outbox.py` | Stable event identity, pending scans, delivery-attempt CAS, duplicate delivery semantics. |
| `persistence/test_release_binding.py` | Immutable release-key binding and conflicting-manifest rejection. |
| `recovery/test_reconciler.py` | Reconciliation classifications and safe repeatability; no destructive cleanup. |
| `fault_injection/test_persistence_crash_windows.py` | Synthetic interruption at explicitly enumerated write/commit/publication boundaries. |
| `test_repository_isolation.py` | Assert replay database/artifact roots are distinct from existing experiment/checkpoint storage; assert protected interfaces remain unchanged where practical. |

The final list may be reduced if a test is redundant, but a required behavior may not be dropped merely to simplify the implementation. Do not add tests to existing test modules unless a separately reviewed need is established.

## 5. Protected files, interfaces, and data

The implementation must be additive and isolated. The following existing components are protected and must remain untouched:

- `src/persistence/database.py` and its existing experiment-result schema/helpers;
- `src/persistence/experiment_ledger.py` and fixed A/B/C/D ledger semantics;
- `src/checkpoint/manager.py`, `src/checkpoint/schema.py`, and the existing task-checkpoint format/hash behavior;
- the C1 sequential executor and provider-agnostic execution contracts;
- the fixed `FourConditionRunner` and its treatment semantics;
- existing budget guards, token reservations/accounting, and checkpoint implementations;
- existing OpenAI-specific executor and aggregator;
- the frozen OpenAI pilot configuration;
- existing RAS source and tests outside the new replay-only namespace;
- all unrelated research files, user work, and untracked files.

Do not alter or delete historical records, existing artifacts, local data, configuration, or untracked work. Do not migrate the experiment ledger into the replay database. Do not reinterpret task-execution checkpoints as replay-job checkpoints.

If implementation appears to require a protected-file change, stop and present the smallest proposed change with rationale for separate approval. Do not work around the boundary by editing a different shared component.

## 6. Required preflight before any future approved source change

Preflight is a future action and has not been performed as part of this phase. Under explicit implementation approval, perform a read-only inspection first:

1. Confirm repository identity and target branch.
2. Confirm the checked-out branch is `research/race-v2-stochastic-simulator`.
3. Inspect working-tree status, including staged, unstaged, ignored, and untracked files.
4. Record the exact baseline commit and relevant file hashes.
5. Inspect the complete current RAS source/test tree and all candidate destination paths.
6. Check imports, package conventions, Python version, test framework/configuration, and existing dependencies using file inspection only.
7. Identify symlinks, generated files, local databases, artifact directories, and user-owned data that could be affected.
8. Confirm no candidate destination is an existing user file.
9. Prepare a path-by-path change manifest before writing anything.
10. Stop if the working tree is dirty or contains unexplained state that cannot be preserved safely. Do not stash, reset, clean, checkout, rebase, or overwrite to make the tree appear clean.

If a clean isolated worktree is required, propose it and obtain approval before creating it. Never remove or relocate existing untracked files.

## 7. Proposed implementation sequence

The sequence below is a proposal only. No stage has started.

### Stage 0 — Read-only branch and contract reconciliation

- Re-fetch Phases 78U–78Z and inspect relevant current source conventions.
- Reconcile proposed module paths with the actual tree.
- Confirm that no existing implementation already supplies a required contract.
- Produce a final path manifest and unresolved-question list.
- Exit if any protected-file change appears necessary.

**Gate 0:** approved path manifest; no collision with existing or untracked work; all unresolved design choices documented.

### Stage 1 — Pure contracts and identity

- Add typed records, enums, error types, canonical serialization, and stable identity helpers.
- Keep this layer free of filesystem, SQLite, provider, and runtime-orchestrator side effects.
- Add the corresponding focused unit tests.

**Gate 1:** canonical fixtures and key derivation are deterministic; invalid records fail closed; schema/version semantics are explicit.

### Stage 2 — SQLite schema and metadata adapter

- Add the dedicated replay database initializer and checksummed migrations.
- Implement bounded connection configuration and explicit transaction ownership.
- Implement job/partition operations, optimistic version checks, leases, fencing, and output/outbox/release metadata transactions.
- Never touch the experiment-ledger database.

**Gate 2:** schema constraints, foreign-key enforcement, migration checks, CAS, lease/fencing behavior, and transaction atomicity meet the contract on the declared local platform.

### Stage 3 — Immutable artifact adapter

- Add a dedicated replay artifact root.
- Implement safe path/key validation, exclusive create, content verification, and idempotent same-content retries.
- Treat a blob without a metadata binding as uncommitted.
- Do not implement automatic deletion or garbage collection.

**Gate 3:** concurrent create behavior and crash/partial-write behavior are verified on the target filesystem; conflicting content is never silently accepted.

### Stage 4 — Reconciliation and publication

- Implement explicit, bounded reconciliation routines.
- Resolve uncertain acknowledgements by authoritative metadata lookup.
- Detect orphan blobs without deleting them.
- Bind release manifests only after required artifacts and metadata validate.
- Keep reconciliation invocation explicit; no daemon or background worker.

**Gate 4:** reconciliation is repeatable, non-destructive, and produces auditable classifications; release binding is immutable.

### Stage 5 — Synthetic fault-injection and isolation

- Exercise only synthetic records and temporary test directories/databases.
- Inject interruptions at the Phase 78X/78Z transaction and filesystem boundaries.
- Verify stale workers cannot commit after fencing changes.
- Verify retries preserve operation identity and do not duplicate logical outputs.
- Verify protected stores and interfaces are not used or mutated.

**Gate 5:** all approved acceptance tests pass; no live traces, model calls, benchmark tasks, replay dataset, shadow session, or experiment is involved.

### Stage 6 — Documentation and readiness review

- Document exact tested platform and capability-manifest results.
- Document known limits and unverified behaviors.
- Update replay implementation status only from observed evidence.
- Request separate approval before connecting the persistence slice to replay processing.

**Gate 6:** implementation review and evidence report accepted; integration remains separately gated.

## 8. Test execution order and authorization separation

The proposed test order is:

1. Pure record and identity tests.
2. Fresh-schema and migration tests in temporary directories.
3. SQLite metadata contract tests.
4. Local artifact-store contract tests.
5. Output/outbox/release transaction tests.
6. Reconciliation tests.
7. Synthetic crash-window and fault-injection tests.
8. Repository-isolation and protected-boundary checks.
9. Full replay-persistence test directory, only if separately approved.

Test execution is not implied by source-edit approval. Before running any test command, obtain explicit approval for test execution and state the intended command/scope. Never run the entire repository suite by default.

Capability probes that create files, databases, locks, or processes also require explicit authorization. They are not “read-only checks.”

## 9. Acceptance criteria

The reference slice is not accepted merely because modules import or a happy-path job can be stored. Acceptance requires evidence for all applicable items:

- [ ] Dedicated replay database and artifact root are separate from existing persistence/checkpoint stores.
- [ ] Migration identity and checksum validation fail closed.
- [ ] Foreign keys and declared SQLite connection settings are effective on every connection.
- [ ] Job creation is idempotent and rejects same-key/different-request conflicts.
- [ ] Versioned state transitions use transactional compare-and-set.
- [ ] Lease acquisition/renewal and fencing are enforced in the authoritative commit transaction.
- [ ] Stale attempts cannot bind authoritative outputs.
- [ ] Artifact creation is immutable, collision-safe, and digest/length verified.
- [ ] Uncertain acknowledgements are resolved through authoritative reads, not speculative success.
- [ ] Output binding and required outbox event are atomic.
- [ ] Outbox delivery is explicitly at-least-once and consumers can deduplicate.
- [ ] Release keys bind immutable manifest digests.
- [ ] Reconciliation is repeatable and non-destructive.
- [ ] Crash-window tests cover the approved fault matrix.
- [ ] Resource limits, worker bounds, busy timeout, journal mode, and durability settings are documented.
- [ ] Protected files, existing data, and unrelated/untracked work remain unchanged.
- [ ] No unsupported multi-host or production guarantee is claimed.

Each checkbox must be backed by a test result or an explicit platform capability record. Design statements alone do not satisfy an acceptance gate.

## 10. Unresolved decisions that must be settled before implementation

Phase 78Z intentionally left platform-dependent choices open. The implementation review must resolve and record:

1. Supported operating system/filesystem and whether the artifact root is on a local filesystem.
2. SQLite version and Python sqlite driver behavior.
3. Journal mode and synchronous/durability setting.
4. Busy timeout, retry budget, and maximum active worker count.
5. Clock source and lease-expiry comparison semantics.
6. Atomic exclusive-create primitive and directory durability expectations.
7. Canonical serialization version and numeric/Unicode edge-case policy.
8. Whether the first vertical slice needs a composition module or can expose concrete adapters directly.
9. Exact crash-injection mechanism that does not affect user data.
10. Backup/restore expectations for the local reference prototype.

Do not silently choose production-grade claims for these decisions. If the supported environment is unknown, record the uncertainty and defer the corresponding acceptance claim.

## 11. Explicit authorization matrix

| Action | Current authorization |
|---|---|
| Write and commit this Phase 79A design document | Authorized by continuation of documentation workflow |
| Read/fetch existing repository files for review | Permitted when needed for documentation |
| Add replay source files | **Not authorized** |
| Add or edit tests | **Not authorized** |
| Modify existing source/configuration/tests | **Not authorized** |
| Create SQLite database or migrations in a runtime data directory | **Not authorized** |
| Create artifact directories or run filesystem capability probes | **Not authorized** |
| Run unit, integration, full-suite, or fault-injection tests | **Not authorized** |
| Run replay jobs or construct replay datasets | **Not authorized** |
| Collect live traces or run shadow mode | **Not authorized** |
| Make provider/model calls, pilots, or confirmatory experiments | **Not authorized** |
| Change protected OpenAI/C1/fixed-runner/checkpoint/ledger components | **Prohibited absent a separate, explicit design review and approval** |

A future approval should specify the exact stage(s), permitted paths, whether tests may run, whether temporary databases/files may be created, and any execution limits. Ambiguous approval must be treated as no approval.

## 12. Risks and stop conditions

Stop immediately and report rather than improvising if:
- a destination path already exists or contains user work;
- the branch or baseline differs from the approved target;
- the working tree contains unexplained staged, unstaged, ignored, or untracked changes;
- the implementation requires a protected component to change;
- SQLite/filesystem semantics do not satisfy a required invariant;
- a crash or uncertain commit cannot be classified safely;
- an acceptance test would require live provider calls, real benchmark tasks, or access to existing user data;
- the implementation would broaden into a queue, service, distributed scheduler, or full replay integration.

No destructive cleanup, automatic garbage collection, reset, stash, or overwrite is permitted as a convenience.

## 13. Deliverables and status reporting

If a later implementation is authorized, report each stage separately with:
- exact added paths;
- exact protected paths inspected and confirmed unchanged;
- commit SHA and branch;
- test commands explicitly authorized and their actual outcomes;
- platform/capability evidence;
- unresolved issues and acceptance gates still open.

Do not report “replay persistence implemented” until the relevant code exists and has passed the approved acceptance criteria. Do not report “RAS implemented” or “adaptive switching validated” on the basis of replay-persistence work.

## 14. Next phase

**Phase 79B — Replay Persistence Implementation Readiness: Final Contract Reconciliation and Environment Decision Record.**

Phase 79B should remain documentation-only unless explicit implementation approval is given. It should resolve the open platform and contract decisions where repository evidence supports doing so, distinguish decisions from unknowns, and produce a final go/no-go checklist. If platform facts cannot be established without creating runtime artifacts or running probes, leave them explicitly unresolved rather than testing without approval.

---

**Phase 79A conclusion:** The replay-persistence design is ready for a bounded implementation proposal, but implementation and execution remain unapproved. The next safe step is a documentation-only readiness and decision record.
