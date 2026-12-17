# Phase 78Y — RAS Replay Persistence Reference Architecture, Backend Selection Matrix, and Repository Integration Readiness Audit

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Status:** Repository inspection and design recommendation only. No source files or tests were changed or executed.

## 1. Purpose

Phase 78Y connects the replay persistence contracts from Phases 78U–78X to the repository's actual current structure. It identifies existing reusable foundations, distinguishes them from missing replay capabilities, compares plausible backend strategies, and proposes an additive reference architecture and readiness gates.

The key question is not simply "which database should be used?" It is:

> What is the smallest persistence architecture that can satisfy replay determinism, idempotent commits, crash recovery, auditability, and atomic dataset publication without destabilizing the existing C1/C2 experiment infrastructure?

This audit is based on repository files and directory listings retrieved from the research branch. It is not a local filesystem audit, runtime capability test, benchmark, or proof of backend durability under failure.

## 2. Scope and evidence classification

### In scope
- Current repository layout relevant to RAS and replay persistence.
- Existing metadata, experiment-ledger, checkpoint, and artifact conventions.
- Reuse boundaries and missing replay-specific capabilities.
- Backend strategy comparison.
- Recommended logical and physical reference architecture.
- Additive integration layout and staged implementation readiness.

### Out of scope
- Implementing adapters or migrations.
- Running SQLite concurrency or crash tests.
- Selecting a cloud storage vendor.
- Modifying existing experiment or checkpoint code.
- Executing replay, shadow mode, pilots, or experiments.

Evidence labels used below:
- **Observed:** directly present in a fetched repository file or directory listing.
- **Design inference:** a conclusion drawn from the observed structure, not a runtime verification.
- **Recommendation:** a proposed future choice, subject to explicit approval and tests.
- **Unknown:** cannot be established from repository text alone.

## 3. Repository snapshot inspected

The branch root contains:
- `backend/`
- `research/`
- root README and package-lock metadata.

The RAS research track is located under:

```text
research/runtime_architecture_switching/
  architectures/
  artifacts/
  audits/
  benchmark/
  configs/
  data/
  research/
  results/
  scripts/
  src/
  tests/
  budgeting.md
  decision_log.md
  experiment_design.md
  literature_review.md
  methodology.md
  research_problem.md
  statistical_analysis_plan.md
```

The RAS source tree is under `research/runtime_architecture_switching/src/`, not a repository-root `src/` directory. It currently includes:
- `agent/`
- `benchmark/`
- `budget/`
- `checkpoint/`
- `persistence/`
- `runtime_env.py`

The RAS test directory is `research/runtime_architecture_switching/tests/`. It includes tests for the budget guard, C1 agent, checkpoint, experiment ledger, experiment runner, MuSiQue adapter and associated helpers, OpenAI aggregator/executor/token counter, output schema, request metrics, runtime environment, and token estimator validation.

The separate repository-level `backend/` has its own `app/`, `data/`, `scripts/`, and `tests/`. Its application/database files belong to a separate backend application. This audit does not treat that backend database as the RAS replay store or assume that its schema can be reused.

## 4. Existing persistence foundations

### 4.1 SQLite experiment database

**Observed:** `research/runtime_architecture_switching/src/persistence/database.py` defines SQLite tables:
- `experiment_runs`
- `condition_results`
- `agent_results`

It provides:
- connection creation;
- SQLite foreign-key enforcement;
- a transaction-scoped connection context manager;
- schema initialization and additive column migrations;
- deterministic JSON serialization using sorted keys, compact separators, UTF-8-preserving output, and rejection of NaN/infinity.

**Design inference:** The current module is a focused persistence layer for completed four-condition experimental run records. It is not a general replay-job metadata store.

**Not established by inspection:** WAL configuration, busy-timeout policy, multi-process contention behavior, durability under power loss, backup/restore procedures, schema migration governance beyond the visible additive columns, or concurrency behavior under replay-scale workloads.

### 4.2 ExperimentLedger

**Observed:** `research/runtime_architecture_switching/src/persistence/experiment_ledger.py` writes run metadata and condition/agent outcomes through a SQLite transaction. It checks run identity, checkpoint identity, status, and expected D-agent membership. It rejects reuse of a run ID through uniqueness rather than silently overwriting prior results. It supports reading one run and counting runs.

**Design inference:** This is valuable existing infrastructure and should remain the authoritative ledger for the fixed four-condition experiment results. Its semantics should not be stretched into replay-job, stage-output, or dataset-release management.

**Recommendation:** Keep `ExperimentLedger` unchanged. A future replay metadata store may use the same database technology, but it must have a separate schema namespace, explicit adapter boundary, and separately governed migrations.

### 4.3 Checkpoint persistence

**Observed:** `research/runtime_architecture_switching/src/checkpoint/manager.py`:
- canonicalizes checkpoint model data for hashing;
- computes SHA-256;
- writes JSON files using exclusive-create semantics;
- flushes and fsyncs file contents;
- verifies checkpoint envelope, schema, and digest on load.

The checkpoint schema uses immutable Pydantic models and explicitly excludes hidden chain-of-thought and evaluator-only labels.

**Design inference:** This is a useful local immutable-file pattern for task-execution checkpoints. It is not the replay engine's job checkpoint, partition cursor, stage commit ledger, or release manifest.

**Not established by inspection:** parent-directory fsync after file creation, cross-filesystem guarantees, atomic rename behavior, concurrent access semantics beyond exclusive creation, and recovery from every partial-write/power-loss scenario.

**Recommendation:** Preserve the existing checkpoint manager and schema. Reuse the general principles—immutable payloads, explicit identity, digest verification—through a new replay artifact adapter. Do not make replay jobs store their operational state inside task checkpoints.

### 4.4 Existing canonical serialization

**Observed:** There are at least two canonical JSON implementations in the inspected persistence/checkpoint files. The database helper uses `allow_nan=False`; checkpoint hashing serializes model data with sorted keys and compact separators.

**Design inference:** Similar but separately implemented serialization rules can drift. Replay artifacts need one versioned canonicalization contract with explicit numeric, Unicode, null, encoding, and newline semantics.

**Recommendation:** A new replay-specific canonicalization module should be introduced additively. Existing serializers should not be replaced or silently changed, because doing so could change historical checkpoint hashes or experiment records.

### 4.5 Current configuration and artifact evidence

**Observed:** The branch contains:
- `configs/technical_pilot_v1.json`
- `artifacts/technical_pilot_manifest.json`

The configuration labels the technical pilot as frozen pending live execution approval, records live execution as not approved, and records zero generation calls. The manifest contains a three-task MuSiQue sample.

**Interpretation:** These are existing pilot design/configuration artifacts. Their presence does not mean a pilot ran, replay infrastructure exists, or the manifest is approved for confirmatory use. The manifest's provenance and methodological role must remain governed by the existing protocol.

## 5. Existing versus missing capabilities

| Capability | Repository evidence | Readiness assessment |
|---|---|---|
| SQLite metadata persistence | Experiment-run and condition/agent tables | Existing for experiment results; not replay jobs |
| Transactional write of one experiment result | ExperimentLedger transaction | Existing for its current records only |
| Immutable task checkpoint files | Exclusive-create file writes and SHA-256 validation | Existing; distinct from replay checkpoints |
| Canonical JSON helper | Database helper and checkpoint serializer | Partial; replay-wide versioned canonicalization absent |
| Replay job records and lifecycle | No replay-specific store observed in inspected tree | Not implemented |
| Partition plan and partition state | No replay-specific records observed | Not implemented |
| Leases and fencing generations | No replay lease/fencing implementation observed | Not implemented |
| Stage-attempt history | No replay attempt ledger observed | Not implemented |
| Immutable replay artifact repository | No replay-specific artifact adapter observed | Not implemented |
| Logical output ledger | No replay output-binding ledger observed | Not implemented |
| Transactional outbox | No replay outbox observed | Not implemented |
| Replay reconciliation services | No replay reconciler observed | Not implemented |
| Dataset release registry | No replay release registry observed | Not implemented |
| Atomic dataset publication | No replay release binding observed | Not implemented |
| Fault-injection harness | No replay persistence fault harness observed | Not implemented |
| Replay-specific tests | No `tests/ras_replay/` directory observed | Not implemented |

This table is limited to the inspected branch tree and files. It does not claim that no related code exists elsewhere in every branch or uninspected directory.

## 6. Backend requirements derived from the contracts

The selected design must support:

1. Atomic create-if-absent and compare-and-set for metadata records.
2. Unique idempotency-key and logical-output-key constraints.
3. Monotonic fencing generations stored durably.
4. Transactions across related metadata rows, or a clearly defined authoritative-record/reconciliation design.
5. Immutable artifact writes with content verification.
6. Stable authoritative reads after uncertain acknowledgements.
7. Durable append-only attempt and audit evidence.
8. Bounded scans for expired leases, pending outbox entries, and reconciliation.
9. Immutable manifests and conditional release-key binding.
10. A practical local test setup that can exercise crash windows without production services.

No candidate backend should be accepted based on the presence of a Python client library alone. Its relevant semantics must be verified.

## 7. Backend strategy comparison

The comparison evaluates architectural fit, not vendor product marketing. Actual backend guarantees remain subject to documentation review and approved tests.

| Strategy | Strengths | Limitations / risks | Fit for current stage |
|---|---|---|---|
| SQLite metadata + local immutable filesystem artifacts | Minimal operational overhead; aligns with existing repository dependencies; straightforward isolated tests; supports metadata transactions | Single-node/local deployment assumptions; concurrency and locking limits; no built-in distributed worker coordination; filesystem durability and conditional-write behavior need explicit design | Strong candidate for a bounded local reference implementation |
| SQLite metadata + object storage artifacts | Keeps metadata simple while separating large immutable payloads; closer to scalable artifact layout | Cross-store transaction is impossible in the general case; conditional writes and read-after-write semantics are backend-specific; requires reconciliation | Candidate only after adapter capability review |
| PostgreSQL metadata + object storage artifacts | Strong transactional metadata model and concurrent worker support; suitable for multi-worker deployments | Adds service and operational burden; still no cross-store atomic transaction; deployment, backup, migration, and credentials need governance | Potential later deployment target if measured concurrency needs justify it |
| Embedded key-value/document store + object storage | May fit specific operational constraints | Transaction and query semantics vary; may complicate CAS, reconciliation scans, and relational invariants | No advantage established by current repository evidence |
| Distributed queue + database + object storage | Explicit work distribution and scalable scheduling | More moving parts; queue delivery is generally at-least-once; queue must not become source of truth; additional operations and failure modes | Premature unless measured throughput or distribution requires it |

### 7.1 Recommended staged strategy

**Recommendation A — Local reference implementation:** Use a replay-specific SQLite metadata schema and a replay-specific local immutable artifact-store adapter for deterministic, isolated development and synthetic fixtures. This is a recommendation for the first implementation target, not a claim that the existing experiment database already meets the replay contracts.

**Recommendation B — Preserve portability:** Define adapter protocols so the metadata and artifact stores can later be replaced independently. Keep replay pipeline and state-machine logic free of backend-specific SQL and filesystem operations.

**Recommendation C — Defer distributed infrastructure:** Do not introduce PostgreSQL, cloud object storage, a broker, or distributed worker orchestration until the local implementation demonstrates a concrete requirement that cannot be met safely with the reference backend.

**Recommendation D — No silent promotion:** A local reference backend is not automatically suitable for production, multi-host workers, or large-scale shadow evaluation. A later deployment decision requires a new capability review and workload evidence.

## 8. Proposed logical-to-physical reference architecture

### 8.1 Logical view

```text
Replay Coordinator
    |
    +-- Job / Partition State Machine
    |       |
    |       +-- Metadata Store
    |       +-- Lease + Fencing Authority
    |       +-- Attempt / Checkpoint Records
    |
    +-- Replay Stage Workers
    |       |
    |       +-- Pinned Source Manifest Reader
    |       +-- Immutable Artifact Store
    |       +-- Output Ledger
    |
    +-- Reconciliation Services
    |       +-- Job / Lease Reconciler
    |       +-- Output / Outbox Reconciler
    |
    +-- Dataset Finalizer
            |
            +-- Validation Evidence
            +-- Immutable Release Manifest
            +-- Release Registry
```

### 8.2 Initial local physical mapping

For an approved local prototype, the logical components may map as follows:

| Logical component | Initial local mapping | Boundary |
|---|---|---|
| Replay metadata store | Separate SQLite database file or isolated replay schema | Must not change experiment ledger tables |
| Job/partition state | Replay-specific metadata tables | Versioned compare-and-set transitions |
| Lease/fencing | Metadata transactions with monotonic integer generation | No process-local lock as sole authority |
| Attempt and outbox records | Append-only replay tables | Outbox delivery remains at-least-once |
| Immutable artifacts | Replay-specific filesystem root | Exclusive create, digest verification, safe path handling |
| Output ledger | Replay metadata table | Logical binding is commit authority |
| Release registry | Replay metadata table | Consumer resolves only bound releases |
| Audit evidence | Append-only metadata records plus optional exported files | Never replace authoritative state |

The physical mapping is provisional. SQLite's actual transaction mode, isolation behavior, locking, durability, and crash-recovery properties must be tested against the required contract before the adapter is declared conformant.

### 8.3 Database file isolation

The first implementation should use a separate replay database file, for example `data/ras_replay.sqlite3`, rather than adding replay tables to the existing experiment ledger database. This isolates migration risk and makes backup/fixture lifecycle easier to reason about.

If later evidence supports sharing a physical database, retain separate table namespaces, migration ownership, transaction APIs, and access boundaries. That decision is deferred.

### 8.4 Filesystem artifact isolation

Use a dedicated replay artifact root, for example `data/ras_replay_artifacts/`, with distinct namespaces for:
- temporary attempt writes;
- immutable content-addressed blobs;
- candidate manifests;
- published release manifests;
- quarantine evidence.

Do not write replay artifacts into the task checkpoint directory. Do not add benchmark raw data or generated replay payloads to Git unless licensing and repository policy explicitly permit it.

## 9. Integration boundaries and protected components

### Reusable concepts, not blind reuse
- The SQLite transaction context pattern can inform a new replay metadata adapter after concurrency and failure semantics are tested.
- The existing deterministic JSON helper is a reference, but replay canonicalization needs an explicit versioned contract.
- The checkpoint manager's exclusive-create and SHA-256 pattern can inform the new artifact adapter.
- Existing Pydantic frozen schemas can inform replay record modeling.

### Must remain unchanged
- `src/agent/openai_executor.py`
- `src/agent/openai_aggregator.py`
- frozen OpenAI pilot configuration and its prompt/model identity
- existing C1 executor and fixed `FourConditionRunner`
- existing task checkpoint schema and manager
- existing budget guard and token accounting
- existing experiment ledger semantics and historical records
- untracked files and unrelated research.

The new replay infrastructure must be additive. No existing component should be refactored merely for aesthetic consistency.

## 10. Proposed additive implementation layout

Subject to explicit approval and a fresh status check immediately before implementation:

```text
research/runtime_architecture_switching/
  src/
    ras_replay/
      contracts/
      identity/
      state/
      persistence/
        protocols.py
        sqlite_metadata.py
        local_artifacts.py
        output_ledger.py
        release_registry.py
        outbox.py
      execution/
      recovery/
      publication/
      validation/
  tests/
    ras_replay/
      contracts/
      identity/
      state/
      persistence/
      execution/
      recovery/
      publication/
      fault_injection/
  data/                       # local runtime data; remains untracked
    ras_replay.sqlite3
    ras_replay_artifacts/
```

This is a proposed layout, not a statement that the directory or files exist. Runtime data must remain excluded from Git and must not be committed as test fixtures accidentally.

## 11. Repository readiness assessment

### Ready as foundations
- A bounded RAS source and test tree exists.
- SQLite experiment persistence already exists for completed experimental results.
- Immutable task checkpoint file persistence and SHA-256 verification exist.
- Pydantic schema validation and mock-oriented tests are established.
- Configuration and artifact directories exist.
- A dedicated audit/specification directory is established.

### Not ready for replay implementation without additional design/approval
- No replay-specific database schema or migration system exists.
- No explicit adapter protocols or capability manifest exist in code.
- No lease/fencing implementation exists.
- No replay output ledger, outbox, or release registry exists.
- No replay reconciliation implementation exists.
- No replay-specific fault-injection suite exists.
- No local artifact-store crash/durability guarantees have been verified.
- The exact semantics for SQLite concurrent writers, transaction isolation, and durability have not been measured in this audit.

### Readiness conclusion

**Design readiness: sufficient to begin a narrowly scoped implementation proposal.**  
**Implementation readiness: conditional, not yet approved.**  
**Experimental readiness: not established.**

The repository has enough foundations to avoid starting from zero, but the replay persistence contracts must be implemented in a separate namespace and validated before any replay dataset can be treated as reliable.

## 12. Implementation gates and decision sequence

### Gate 1 — Confirm local reference-backend choice
Review whether SQLite plus local immutable files is acceptable for the first isolated prototype. Confirm expected workload, concurrency model, storage location, and backup/retention assumptions.

### Gate 2 — Verify SQLite and filesystem guarantees
Design and, after approval, run focused isolated tests for:
- concurrent compare-and-set updates;
- unique idempotency-key binding;
- transaction rollback and process termination;
- busy/locked behavior and bounded retry;
- lease generation monotonicity;
- filesystem exclusive create and partial-write recovery;
- file and directory durability assumptions;
- uncertain acknowledgement recovery;
- output-ledger fencing validation.

No such tests were run in Phase 78Y.

### Gate 3 — Implement minimal replay metadata contracts
Add new replay-only records, stores, schema versioning, and migrations. Do not modify the experiment ledger schema or data.

### Gate 4 — Implement immutable local artifact adapter
Add canonical bytes, digest verification, safe path mapping, conditional create, and conservative orphan handling.

### Gate 5 — Implement output ledger and stage commit
Prove that only a valid fencing generation can bind a logical output and that retries resolve through deterministic identities.

### Gate 6 — Implement recovery and release registry
Add reconciliation, validation evidence, and atomic consumer-visible release binding.

### Gate 7 — Fault-injection conformance
Run the approved isolated fault matrix on synthetic data. Record exact test results and unresolved limitations.

### Gate 8 — Replay pipeline integration
Only after all prior gates pass should the replay dataset builder connect to these persistence components.

## 13. Risks and decisions still open

1. **SQLite concurrency envelope:** The appropriate number of concurrent writers and worker processes is unknown. Measure before claiming support.
2. **Durability profile:** File fsync alone does not establish all filesystem or power-loss guarantees; directory metadata and storage environment matter.
3. **Locking and busy behavior:** Explicit connection timeout, transaction mode, and bounded retry policy need design and tests.
4. **Canonicalization version:** Replay-specific canonicalization must not silently change existing checkpoint hashes.
5. **Artifact GC:** Local file deletion must be reference-aware, conservative, and recoverable.
6. **Cross-host operation:** Local filesystem storage is not automatically safe for multi-host workers. Distributed operation requires a new backend decision.
7. **Backup/restore:** Metadata and immutable artifacts must be backed up consistently or recoverably; a SQLite file backup alone is insufficient.
8. **Schema evolution:** Replay record migrations must preserve historical releases and their declared schema versions.
9. **Separate backend application:** The repository-level `backend/` has its own application/database; whether any of it is reusable is unproven and outside this phase's assumption set.
10. **Experiment protocol separation:** Replay artifacts and adaptive-policy evaluation must not alter or silently become part of the fixed C1/C2 causal study.

## 14. Planned acceptance criteria

Before implementation is called ready:
- Every reused foundation has an explicit role and non-role.
- Replay persistence is isolated from the existing experiment ledger and task checkpoint semantics.
- The selected metadata backend has a documented capability manifest.
- The selected artifact backend has verified immutable-write and digest semantics.
- All transaction boundaries have a named authoritative commit record.
- Fencing is checked inside the authoritative commit operation.
- Uncertain acknowledgements can be resolved by deterministic identity.
- Published releases are discoverable only through a verified release binding.
- Runtime data is excluded from Git.
- Protected source files and frozen pilot artifacts remain unchanged.
- All required isolated fault-injection tests pass before replay integration.

These are future criteria, not results achieved by this audit.

## 15. Work not performed

- No source files were edited.
- No database was created or migrated.
- No SQLite concurrency or durability tests were run.
- No filesystem fault-injection tests were run.
- No pytest suite was executed.
- No replay job or dataset was built.
- No OpenAI/provider call, shadow operation, pilot, or experiment was run.
- No cloud or distributed backend was selected.

## 16. Protected boundaries and authorization

This phase authorizes repository inspection and documentation only. It does not authorize source-code changes, tests, database migrations, replay jobs, provider calls, shadow mode, pilots, or experiments.

The primary research remains adaptive Runtime Architecture Switching. The fixed C1-to-C2 causal study and supporting partial-execution recovery investigation remain separate evidence streams.

Preserve all existing OpenAI-specific executor/aggregator code, frozen OpenAI pilot configuration, C1 executor, fixed `FourConditionRunner`, provider-agnostic interfaces, checkpoint/budget implementations, experiment ledger behavior, untracked files, and unrelated research.

Any future implementation must be additive and explicitly approved. Before editing, inspect the current branch status and preserve any new or untracked work.

## 17. Completion definition and next phase

Phase 78Y is complete as a repository readiness audit when the observed repository foundations, missing replay capabilities, backend trade-offs, proposed local reference architecture, integration boundaries, readiness gates, and protected constraints are documented.

**Recommended next phase: Phase 78Z — Replay Persistence Contract-to-Code Mapping, SQLite Capability Verification Plan, and Minimal Prototype Acceptance Specification.**

Phase 78Z should convert the chosen reference architecture into a small, testable implementation specification: exact replay-only SQLite tables and constraints, adapter method signatures, filesystem artifact layout, transaction semantics, and a focused synthetic fault-injection acceptance plan. It should remain design-only until implementation is explicitly approved.

After the replay infrastructure has been implemented and validated, return to the central RAS problem: detecting execution deterioration and estimating whether a particular alternative architecture is likely to improve success enough to justify transition cost and risk.
