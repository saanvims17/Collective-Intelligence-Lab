# Phase 79B — Replay Persistence Final Contract Reconciliation and Environment Decision Record

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78U–78Z and 79A  
**Status:** Documentation-only repository-evidence review; no source files or tests changed or executed.

## 1. Executive decision

**Decision: NO-GO for implementation and runtime verification at this time. GO for retaining the bounded design as the candidate reference architecture.**

The current branch inspection confirms that the existing RAS codebase already has:
- a dedicated SQLite persistence helper and transactional experiment ledger for the fixed four-condition study;
- deterministic JSON serialization for existing experiment records;
- immutable Pydantic task-checkpoint records;
- exclusive-create checkpoint persistence and SHA-256 integrity verification;
- a small dependency set declared in the RAS project requirements file.

These are useful local conventions, but they do not establish replay-specific persistence conformance. In particular, the existing SQLite helper does not explicitly configure a busy timeout, journal mode, or synchronous mode in the inspected code. The checkpoint writer's exclusive-create behavior and file fsync do not establish all directory-entry durability or crash-recovery guarantees needed by the replay artifact protocol.

The following remain unverified and must not be assumed:
- target operating system and filesystem;
- SQLite runtime version and effective driver behavior;
- journal and durability settings suitable for the intended workload;
- atomic-create and crash durability of the target artifact filesystem;
- concurrency limits and lease-clock assumptions;
- migration crash behavior;
- fault-injection and recovery behavior.

No capability probe, temporary database creation, filesystem write, test, benchmark, or replay job was performed. Phase 79A's authorization boundary remains in force.

## 2. Repository evidence inspected

The following files were fetched from branch `research/race-v2-stochastic-simulator` for this documentation review.

| File | Observed evidence | Boundary |
|---|---|---|
| `research/runtime_architecture_switching/src/persistence/database.py` | SQLite connection helper; row factory; foreign keys enabled; transaction-scoped connection context; experiment schema and additive column migration; canonical JSON with sorted keys, compact separators, UTF-8-preserving output, and NaN rejection. | This is the existing experiment persistence implementation, not a replay adapter. |
| `research/runtime_architecture_switching/src/persistence/experiment_ledger.py` | Fixed experiment run and A/B/C/D result persistence; immutable run-ID insertion behavior; uses the existing database helper and checkpoint hash. | Must remain unchanged; do not add replay tables or replay semantics here. |
| `research/runtime_architecture_switching/src/checkpoint/manager.py` | Checkpoint SHA-256 calculation; exclusive-create file open; file flush and fsync; load-time schema/hash verification; partial-file cleanup on caught write exception. | Task-checkpoint storage only; not a replay artifact-store contract or proof of directory durability. |
| `research/runtime_architecture_switching/src/checkpoint/schema.py` | Frozen Pydantic models with extra fields forbidden; observable execution state; explicit exclusion of hidden chain-of-thought and evaluator-only labels; validation for several metrics and identifiers. | Reuse as a design reference only; do not change the task checkpoint schema for replay persistence. |
| `research/runtime_architecture_switching/requirements.txt` | Declares Pydantic 2.x, pytest 8.x, OpenAI 2.x, python-dotenv 1.x, and pytest-asyncio 0.x ranges. | Does not establish installed versions, Python version, OS, filesystem, or runtime SQLite version. |
| `research/runtime_architecture_switching/pyproject.toml` | Fetch returned NOT_FOUND at this path. | This only establishes that this exact path was not available through the fetch; it does not establish the absence of all project/tool configuration elsewhere. |
| Phase 79A authorization review | Reconfirmed additive-only proposal, protected paths, staged gates, and explicit approval separation. | Governs this phase and any later implementation work. |

### 2.1 Evidence provenance

Fetched file blob identifiers:
- `database.py`: `63a1f080e008d9a4a86c6d5a38e90ad8e4a2a5d3`
- `experiment_ledger.py`: `209e33426796dd688e1d6678757ca228e6c665c1`
- `checkpoint/manager.py`: `e53d99bd06be1fb31770ce1b062a0fd6fd5df525`
- `checkpoint/schema.py`: `b2314c5e47c11d14e5a6ffa7378070693042fe04`
- `requirements.txt`: `2ea9b526e05e290728ed625df157f88457fab074`
- Phase 79A: `dd60285de556e41d1c4749efb336f015b48c3aaf`

This is a targeted file review, not a complete branch-tree or working-tree audit. It does not establish current local untracked files, ignored files, local databases, or a clean worktree.

## 3. Contract reconciliation decisions

### 3.1 Separate replay persistence boundary — ACCEPT

Retain the Phase 78Z additive namespace:
- `research/runtime_architecture_switching/src/ras_replay/`
- `research/runtime_architecture_switching/tests/ras_replay/`

Replay metadata must use a dedicated database path and replay artifacts a dedicated root. Do not reuse the experiment-ledger database, experiment tables, task checkpoint directory, or task checkpoint envelope.

### 3.2 Canonical serialization — PARTIALLY RESOLVED

The existing `canonical_json` helper uses:
- sorted object keys;
- compact separators;
- `ensure_ascii=False`;
- `allow_nan=False`.

This is a useful precedent, not an instruction to import or modify the protected helper. The replay implementation should define and version its own canonicalization contract in its new namespace. Phase 78Z must be tightened before implementation to specify:
- accepted top-level and nested value types;
- Unicode normalization policy (prefer no implicit normalization unless explicitly versioned);
- integer versus floating-point representation;
- negative zero behavior;
- rejection of NaN and infinities;
- timestamp normalization and timezone requirements;
- treatment of absent fields versus explicit null;
- exact UTF-8 encoding and trailing-byte policy;
- canonicalization version included in the digest domain.

Do not assume that Python's JSON serialization alone is a cross-language canonical JSON standard.

### 3.3 SQLite connection policy — NOT RESOLVED

The inspected helper enables foreign keys, but the fetched implementation does not explicitly set:
- `PRAGMA busy_timeout`;
- journal mode;
- synchronous mode;
- a declared retry budget;
- a replay-specific connection ownership policy.

The helper's default SQLite connection timeout is not a documented replay contract. The replay adapter must have its own explicit connection factory and record its effective settings. Do not change the existing helper to accommodate replay.

Before implementation, choose candidate values on paper and state the intended single-host concurrency envelope. Runtime values and support claims must remain pending until approved capability verification.

### 3.4 Transaction and migration semantics — PARTIALLY RESOLVED

The existing experiment helper demonstrates transaction-scoped connection use, but it does not prove that replay migrations, compare-and-set transitions, leases, output binding, and outbox append satisfy the new invariants.

The replay implementation specification must explicitly require:
- a migration mechanism whose transaction behavior is verified for the actual Python SQLite driver;
- a schema version/checksum check before repository operations;
- write transactions that acquire the writer reservation before reading values used for CAS;
- fencing generation checked in the same authoritative transaction as output binding;
- no filesystem I/O while holding a SQLite write transaction;
- authoritative read-back after uncertain commit acknowledgement;
- bounded, classified retry behavior.

Do not rely on an assumption that a multi-statement migration script is atomic merely because it is passed to a database API. The exact migration execution primitive must be selected and tested under explicit authorization.

### 3.5 Artifact-store durability — NOT RESOLVED

The current checkpoint manager demonstrates `O_CREAT | O_EXCL`, file flush, and `fsync` on the file descriptor. It also removes a partially written checkpoint after a caught exception. It does not establish:
- directory-entry durability after a crash;
- safe behavior under process termination that bypasses exception cleanup;
- filesystem-specific exclusive-create semantics;
- behavior on network, synchronized, or virtualized filesystems;
- atomic publication of a complete artifact;
- safe recovery from a file that exists but is incomplete.

The replay artifact adapter must be independently designed and capability-tested. Do not claim the checkpoint implementation proves replay artifact-store safety. A candidate protocol should write to a uniquely named temporary file, flush and sync the content, publish through a filesystem primitive whose atomicity is supported on the declared target, and sync the containing directory where the platform requires it. Exact protocol and guarantees remain platform-dependent.

### 3.6 Lease clock and fencing — NOT RESOLVED

Use fencing generation as the authority for rejecting stale workers; lease expiry is a liveness/reclamation mechanism, not a substitute for fencing. The implementation contract must settle:
- UTC wall-clock representation for persisted expiry timestamps;
- monotonic clock use for local duration measurement;
- clock-skew assumptions (single-host scope);
- behavior when the wall clock moves backward or forward;
- lease-expiry comparison boundary;
- renewal race semantics;
- maximum lease duration and retry limits.

A stale worker must not commit an output even if it finishes after a lease is reclaimed. The authoritative database transaction must validate the current generation.

### 3.7 Outbox event identity — NEEDS CONTRACT CLARIFICATION

Phase 78Z proposes:
`UNIQUE(aggregate_type, aggregate_id, aggregate_version, event_type)`.

This is acceptable only if the domain guarantees at most one event of a given type for each aggregate version. If multiple events of the same type may legitimately occur at one version, the uniqueness key must include a stable event ordinal or event identity. Decide and document this before DDL is written. Do not silently rely on insertion order or timestamps to distinguish events.

Outbox delivery remains at-least-once. Delivery acknowledgement must not be represented as exactly-once external delivery.

### 3.8 Output identity and artifact identity — NEEDS CONTRACT CLARIFICATION

The logical output uniqueness constraint and unique operation key in Phase 78Z are retained as the baseline. Before implementation, specify:
- the exact scope and derivation inputs for `operation_key`;
- whether an artifact key is content-addressed or operation-addressed;
- how two logical outputs may reference identical bytes;
- whether output metadata/provenance changes produce a new logical output;
- behavior for same operation key with different content digest;
- behavior for same logical output key with a different operation key.

A retry must resolve to the same logical operation. Conflicting content must produce an explicit conflict, not overwrite a prior artifact or ledger binding.

### 3.9 Release binding and garbage collection — ACCEPT WITH LIMITATION

Keep release keys immutable and bind a release only after manifest and referenced artifacts are verified. Do not add automatic garbage collection in the first slice. Orphan artifacts should be reported and retained until a separately designed, authorized retention/GC protocol exists.

### 3.10 Replay scope — ACCEPT

The first slice remains local and single-host, with bounded workers and synthetic records only. No live traces, RAS runtime integration, LLM/provider calls, shadow sessions, pilot, confirmatory run, multi-host workers, cloud object storage, or queue service.

## 4. Environment decision record

| Decision item | Repository evidence | Current disposition |
|---|---|---|
| Python version | Not established by the fetched requirements file. | UNKNOWN; inspect project/tool configuration under later read-only preflight. |
| Installed Pydantic version | Requirements range only. | UNKNOWN; no environment query executed. |
| Installed pytest version | Requirements range only. | UNKNOWN; no test/environment command executed. |
| Python SQLite driver/runtime version | Not established. | UNKNOWN; no runtime query executed. |
| OS and filesystem | Not established by repository source. | UNKNOWN; requires user environment evidence or approved inspection. |
| Local versus network/synchronized artifact root | Not established. | UNKNOWN; do not assume. |
| SQLite journal mode | Existing helper does not explicitly set it. | UNDECIDED; replay-specific choice and verification required. |
| SQLite synchronous mode | Existing helper does not explicitly set it. | UNDECIDED; replay-specific choice and verification required. |
| SQLite busy timeout/retry | Existing helper does not define a replay policy. | UNDECIDED; bounded policy required. |
| Maximum worker count | Not established. | UNDECIDED; set a conservative explicit limit before implementation. |
| Filesystem atomic publish primitive | Existing checkpoint uses exclusive create, not the full replay publication protocol. | UNKNOWN; platform capability test required. |
| Directory durability | Not established by inspected checkpoint writer. | UNKNOWN; platform-specific protocol required. |
| Lease clock behavior | No replay lease implementation inspected. | UNDECIDED; contract required. |
| Migration atomicity | No replay migration implementation exists in inspected evidence. | UNKNOWN; driver-specific verification required. |
| Backup/restore | Not established. | DEFERRED for prototype; document limitations. |

No environment-specific value should be filled from assumption or from the model's runtime environment. The user's target development machine and the execution environment used by any future tests must be identified explicitly.

## 5. Required contract amendments before implementation

The following amendments should be incorporated into a final implementation spec before source changes:

1. Add a canonicalization version and explicit cross-version digest rules.
2. Define migration transaction execution and checksum mismatch behavior precisely.
3. Define exact SQLite connection settings, retry classification, and concurrency envelope.
4. Define filesystem temporary-write, publication, file sync, directory sync, and incomplete-artifact recovery semantics.
5. Define lease timestamp format, clock assumptions, expiry boundary, and fencing behavior.
6. Clarify outbox uniqueness: one event per type per aggregate version, or stable event ordinal/ID.
7. Define operation-key and artifact-key derivation and all conflicting-retry outcomes.
8. Specify whether the first vertical slice includes reconciliation logic or limits itself to deterministic read-only diagnosis; avoid implementing broad recovery before the persistence primitives are validated.
9. Define how the capability manifest records OS, filesystem, SQLite/Python versions, PRAGMA values, worker count, and test evidence.
10. Define an explicit no-GC rule and safe orphan-artifact retention behavior.

These are contract clarifications, not source changes.

## 6. Final readiness gates

| Gate | Required evidence | Status |
|---|---|---|
| R0 — Scope and protected boundary | Additive replay-only scope; protected components listed. | <strong>PASS — design</strong> |
| R1 — Repository conventions | Relevant persistence/checkpoint files inspected. | <strong>PASS — targeted review</strong> |
| R2 — Path collision and worktree preflight | Complete live-tree inspection, working-tree status, ignored/untracked review. | <strong>NOT RUN</strong> |
| R3 — Contract completeness | Amendments in Section 5 resolved in an implementation-ready spec. | <strong>OPEN</strong> |
| R4 — Environment declaration | Target OS/filesystem and Python/SQLite runtime identified. | <strong>OPEN</strong> |
| R5 — SQLite capability | Migration, locking, CAS, and transaction tests on target runtime. | <strong>NOT RUN</strong> |
| R6 — Filesystem capability | Atomic publication, sync, crash-window, and integrity tests. | <strong>NOT RUN</strong> |
| R7 — Synthetic persistence tests | Approved unit, integration, and fault-injection suite. | <strong>NOT RUN</strong> |
| R8 — Isolation | Evidence existing ledger/checkpoints/protected components unchanged. | <strong>NOT RUN</strong> |
| R9 — Integration authorization | Separate approval to connect persistence to replay processing. | <strong>NOT AUTHORIZED</strong> |

**Interpretation:** R0 and R1 are design/review passes only. They are not implementation acceptance. R2–R8 require future authorized inspection or execution. R9 is a separate decision even after the persistence slice passes.

## 7. Go/no-go checklist

### Current decision
- [x] Keep the replay persistence design as a candidate local reference architecture.
- [x] Preserve dedicated replay database and artifact roots.
- [x] Preserve existing experiment ledger and task checkpoint implementations.
- [x] Keep implementation, tests, probes, and runtime work unauthorized.
- [ ] Approve source implementation.
- [ ] Approve database creation or migration.
- [ ] Approve filesystem capability probes.
- [ ] Approve test and fault-injection execution.
- [ ] Approve replay pipeline integration.
- [ ] Approve live trace collection, shadow mode, pilots, or experiments.

### Conditions for a future implementation go decision
A future review may recommend GO only after:
- all Section 5 contract amendments are resolved;
- target platform and runtime are declared;
- path/worktree preflight is completed without destructive cleanup;
- every proposed destination is confirmed safe and additive;
- protected boundaries are preserved;
- implementation and test permissions are explicitly granted at the appropriate scope.

## 8. What this means for the broader RAS research

Replay persistence is a supporting capability. It must not displace the primary RAS research question: whether runtime observations can identify when the current execution architecture is deteriorating and whether a specific alternative is expected to improve success, cost, latency, or risk enough to justify a transition.

Once the replay infrastructure path is resolved, research effort should return to:
- separating deterioration detection from evidence that an alternative is better;
- estimating counterfactual action outcomes under uncertainty;
- defining safe transition and abstention conditions;
- comparing uncertainty-aware runtime adaptation (P7) against task-start selection (P4) and fixed baselines;
- preventing temporal, task-group, and policy-evaluation leakage in replay;
- establishing confirmatory evaluation without conflating the fixed C1/C2 causal study with adaptive RAS.

No novelty claim or empirical performance claim is established by this persistence review.

## 9. Authorization statement

This phase is a documentation-only review. It did not:
- modify source code, tests, configuration, or data;
- inspect the user's local working-tree status;
- create a SQLite database or artifact directory;
- run Python, SQLite, pytest, filesystem probes, or fault injection;
- run replay, collect traces, invoke providers, or conduct experiments.

Phase 79A's authorization matrix remains effective. “Next” authorizes continuation of this documentation roadmap, not implementation or execution.

## 10. Next phase

**Phase 79C — Replay Persistence Contract Amendments and Minimal Vertical-Slice Boundary Specification.**

Phase 79C should resolve the open contract issues from Section 5 into a precise, internally consistent, implementation-ready specification. It should reduce unnecessary scope—especially around reconciliation—without weakening fencing, idempotency, integrity, or crash-safety requirements. It must remain documentation-only unless the user separately authorizes source changes and the relevant verification actions.

---

**Phase 79B conclusion:** The repository contains useful persistence and checkpoint precedents, but none proves replay-specific SQLite or filesystem guarantees. The candidate architecture remains bounded and viable as a design; implementation readiness is blocked by unresolved contracts, unknown target-environment facts, incomplete preflight, and missing capability evidence.
