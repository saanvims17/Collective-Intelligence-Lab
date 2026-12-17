# Phase 79K — Replay Persistence Capability-Test Authorization Specification and Disposable-Test Isolation Plan

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch reference:** `research/race-v2-stochastic-simulator`  
**Predecessors:** Phase 79G consolidated persistence contract; Phase 79H read-only preflight plan; Phase 79I evidence-intake protocol; Phase 79J evidence-review worksheet.  
**Status:** Documentation-only capability-test specification. No capability test, preflight, environment probe, database creation, filesystem write, source change, test creation, or test execution was performed.

## 1. Executive decision

Phases 79G–79J established a bounded six-table synthetic replay-persistence vertical slice and formalized the evidence gates before implementation. Important SQLite and filesystem properties cannot be established by a read-only inventory alone. They require carefully scoped write-based capability tests against disposable resources on the actual target environment.

Phase 79K defines that future test boundary, isolation model, authorization request, safety controls, and evidence requirements.

**Current decision: NO-GO for capability-test execution and implementation.** This document is not permission to create temporary files, databases, directories, test scripts, or test artifacts. Every operational activity still requires separate explicit approval.

## 2. Goals and non-goals

### 2.1 Goals

The future capability-test stage should establish, on the identified target platform:
- whether the required SQLite schema constraints and composite foreign keys are enforced;
- whether transaction boundaries behave as specified under controlled failures;
- whether concurrent lease acquisition and fencing semantics can be implemented safely with the target SQLite runtime;
- whether immutable artifact publication can use a no-overwrite atomic primitive on the actual filesystem;
- what file and directory synchronization guarantees are available;
- whether the implementation must reject the target filesystem or constrain operation to a supported local filesystem;
- whether observed behavior matches the Phase 79G contract closely enough to proceed to a separate implementation review.

### 2.2 Non-goals

This phase does not:
- implement replay persistence;
- validate RAS policies or compare architectures;
- run the fixed C1/C2 causal study or recovery study;
- create or inspect a live replay dataset;
- access provider APIs, LLMs, or user task data;
- benchmark application performance;
- establish production readiness or distributed-system guarantees;
- authorize source/test creation or execution.

## 3. Prerequisites and authorization gates

Capability testing must not begin until every prerequisite below is satisfied.

| Gate | Required evidence or approval | Current status |
|---|---|---|
| G1 | Explicit approval for read-only repository/worktree/path preflight | NOT ESTABLISHED |
| G2 | Actual preflight completed and reviewed | NOT RUN |
| G3 | Target machine and filesystem identified | UNKNOWN |
| G4 | Proposed paths have no unresolved collisions | UNKNOWN |
| G5 | Protected paths and existing user work confirmed preserved | UNKNOWN |
| G6 | Separate explicit approval for disposable SQLite/filesystem writes | NOT GRANTED |
| G7 | Exact disposable root and cleanup policy approved | NOT DEFINED |
| G8 | Resource/time limits approved | NOT DEFINED |
| G9 | Fault-injection and process-termination scope approved | NOT GRANTED |
| G10 | Operator can stop safely without cleanup or repository mutation | NOT VERIFIED |

A “GO” at G1/G2 is not G6. Read-only inspection authorization does not imply write-probe authorization. Permission to create temporary test resources does not imply permission to create application source files or run the project test suite.

## 4. Isolation architecture

### 4.1 Disposable-root model

If separately authorized, all write-based tests must use a newly designated, user-approved disposable root outside the repository worktree and outside all existing application data roots.

Proposed logical layout (illustrative only; no directory is created by this document):

```text
<approved-disposable-root>/
  authorization.json
  environment-evidence/
  sqlite/
    schema-capability/
    transaction-capability/
    concurrency-capability/
  artifacts/
    atomic-publication/
    durability/
  logs/
  evidence/
  cleanup-manifest.json
```

The actual path must be selected and approved after target-environment identification. Do not assume `/tmp`, a home-directory folder, a repository subdirectory, or the assistant container is appropriate.

### 4.2 Isolation requirements

- The disposable root must be explicitly named in the approval.
- No test may write outside that root, except unavoidable OS-managed temporary resources whose behavior is documented and approved.
- The existing CIL database, experiment ledger, checkpoints, artifacts, datasets, and user files are out of scope.
- No symbolic link may redirect a disposable path into a protected or user-data location.
- Each test family should have a separate subdirectory and database file.
- Every generated resource must be attributable to one test ID and one authorization record.
- No credentials, API keys, provider data, personal data, or real task prompts are permitted.
- Use synthetic fixed payloads and deterministic identifiers.
- If isolation cannot be demonstrated, the test must not run.

### 4.3 Process and concurrency containment

- Tests must run as a bounded local process set.
- No distributed worker, network service, queue, daemon, or background scheduler.
- Concurrency tests may start only the explicitly approved number of local processes/threads.
- No test may terminate unrelated processes.
- Process-kill fault injection is prohibited unless the approval names the exact disposable process and scenario.
- No external network calls.
- Resource ceilings must be fixed before execution: wall-clock timeout, worker count, database size, artifact bytes, retry count, and log volume.

## 5. Test family A — SQLite schema and constraint capabilities

These tests use only a disposable database under the approved root.

| ID | Capability | Controlled procedure | Required evidence | Failure interpretation |
|---|---|---|---|---|
| SQL-01 | SQLite runtime identity | Record runtime-reported SQLite version and compile/runtime metadata where safely available | Version record | UNKNOWN if unavailable |
| SQL-02 | Foreign keys enabled | Open disposable connection, set required pragma, read it back | Connection settings record | Fail if enforcement cannot be enabled |
| SQL-03 | Foreign-key enforcement | Create minimal disposable schema and attempt a controlled invalid child insert | Rejected statement and integrity result | Fail if invalid row is accepted |
| SQL-04 | Composite FK support | Apply exact proposed composite parent/child key definition and attempt invalid reference | DDL result and rejected insert | Fail if unsupported or unenforced |
| SQL-05 | Unique parent-key shape | Verify referenced composite parent key is valid under target SQLite | DDL and constraint evidence | Schema contract must be amended if rejected |
| SQL-06 | CHECK/NOT NULL/UNIQUE semantics | Insert valid and deliberately invalid synthetic rows | Constraint outcomes | Fail if invariants are not enforced |
| SQL-07 | Transaction rollback | Force a controlled error before commit and verify no partial DB state remains | Before/after row-state evidence | Fail if partial state persists |
| SQL-08 | Migration identity | Compare exact migration bytes with recorded SHA-256 fixture | Byte count and digest | Fail on mismatch |

No migration or schema may be applied to an existing project database.

## 6. Test family B — Transaction, idempotency, and fencing capabilities

| ID | Capability | Controlled procedure | Required evidence | Failure interpretation |
|---|---|---|---|---|
| TX-01 | Atomic job/partition creation | In disposable DB, commit T1 then read back stable IDs | Row set and identity record | Fail on partial creation |
| TX-02 | Idempotent request replay | Submit identical synthetic create request twice | Same job/partition identity; no duplicate | Fail if duplicate logical job created |
| TX-03 | Key conflict handling | Reuse idempotency key with different canonical request | Deterministic conflict result | Fail if silently accepted |
| TX-04 | Lease acquisition CAS | Race bounded local contenders for one partition | Exactly one active generation | Fail if multiple current owners |
| TX-05 | Lease reclaim fencing | Expire a synthetic lease and acquire a newer generation | Monotonic generation record | Fail if generation does not advance |
| TX-06 | Stale-generation rejection | Attempt output commit with prior generation | Rejected commit and unchanged partition | Fail if stale worker commits |
| TX-07 | T5 atomic output commit | Inject controlled DB failure at approved transaction boundary | Either all output/partition/outbox writes or none | Fail on partial commit |
| TX-08 | Uncertain acknowledgement readback | Simulate lost caller acknowledgement after a committed transaction without corrupting DB | Stable identity readback | Fail if retry duplicates output/event |
| TX-09 | T8 terminal failure | Fail current attempt/partition/job in one transaction | Consistent terminal states; no output event | Fail on partial terminal state |
| TX-10 | T7 job success closure | Close job only after partition commit | SUCCEEDED job with committed output | Fail if premature close allowed |

Concurrency and crash cases must be individually authorized. A simple deterministic transaction rollback test does not imply approval for process-kill or power-loss simulation.

## 7. Test family C — Artifact publication and durability

Filesystem guarantees must be evaluated on the exact intended artifact filesystem. Documentation or API availability alone is not sufficient evidence.

| ID | Capability | Controlled procedure | Required evidence | Failure interpretation |
|---|---|---|---|---|
| FS-01 | Same-filesystem staging | Verify temporary and final parent locations resolve to intended filesystem | Path/device metadata | Reject cross-filesystem publication |
| FS-02 | No-overwrite atomic publish | Publish a synthetic content-addressed blob and race a second publisher for the same final name | One immutable final object; no clobber | Reject primitive if overwrite/race possible |
| FS-03 | Existing destination behavior | Attempt publication when destination already exists | Existing bytes preserved | Fail if replaced |
| FS-04 | Content verification | Read back published bytes and recompute digest | Exact digest match | Fail on mismatch |
| FS-05 | File synchronization | Exercise approved file-sync operation on synthetic payload | Return status and platform details | Mark durability UNKNOWN if unsupported |
| FS-06 | Directory synchronization | Exercise approved parent-directory sync where platform supports it | Return status and platform details | Document platform limitation; no overclaim |
| FS-07 | Crash-orphan behavior | Only if explicitly approved, terminate the disposable publisher at named boundaries | Orphan/final-object inventory | Must never expose partial final object |
| FS-08 | Concurrent immutable reuse | Publish same digest from bounded contenders | One valid immutable object, safe references | Fail on corruption or replacement |

The exact no-replace primitive must be selected for the target OS/filesystem before execution. A check-then-rename sequence is not automatically equivalent to an atomic no-replace operation. Cross-device rename must not be treated as an atomic publication primitive.

## 8. Test family D — Crash and recovery boundaries

Crash testing is high-impact even when resources are disposable. It requires an additional explicit approval that names each process and fault point.

Candidate boundaries:
1. before temporary artifact creation;
2. during temporary artifact write;
3. after file sync but before publication;
4. after publication but before DB transaction;
5. during output/partition/outbox DB transaction;
6. after DB commit but before acknowledgement;
7. during job terminal-state closure.

For each approved scenario, capture:
- test ID and fault point;
- database state before and after;
- temporary/final artifact inventory;
- content hashes;
- lease generation and attempt state;
- outbox event identity;
- recovery action;
- whether an orphan artifact exists;
- proof that no partial final artifact or stale-generation commit occurred.

Do not simulate actual power loss, host reboot, storage-controller failure, or filesystem corruption under this local capability plan. Those require a separate infrastructure-level safety review and are not necessary for the first bounded slice.

## 9. Test family E — Isolation and negative-boundary checks

| ID | Check | Expected result |
|---|---|---|
| ISO-01 | Disposable root resolves to approved location | No symlink/path escape |
| ISO-02 | Existing CIL DB path is not opened | No access |
| ISO-03 | Checkpoint directory is not opened for writes | No access |
| ISO-04 | OpenAI pilot config/artifacts are untouched | No access |
| ISO-05 | Network is not used | No outbound requests |
| ISO-06 | Synthetic payload only | No private/user task data |
| ISO-07 | Resource ceilings are enforced | Bounded disk, time, workers, retries |
| ISO-08 | Cleanup scope is explicit | Only approved disposable paths eligible |
| ISO-09 | Before/after protected-path fingerprints or metadata | No change detected |
| ISO-10 | No source/test project files are generated | Worktree unchanged |

A negative-boundary test should not deliberately access sensitive files merely to prove they were not changed. Use path-level controls and scoped evidence.

## 10. Test order and stop rules

If all required approvals are later granted, execute in this order:

1. Confirm authorization ID, target environment, and approved disposable root.
2. Reconfirm root is outside repository and protected data roots.
3. Record baseline metadata and resource limits.
4. Run schema-only tests SQL-01 through SQL-08.
5. Review schema results before proceeding.
6. Run deterministic transaction tests TX-01 through TX-03.
7. Review idempotency and state evidence.
8. Run concurrency/fencing tests TX-04 through TX-06 only if concurrency scope is approved.
9. Run atomic commit and uncertain-ack tests TX-07 through TX-10 only if fault scenarios are approved.
10. Run filesystem tests FS-01 through FS-06.
11. Run concurrent publication FS-08 only if approved.
12. Run crash-orphan FS-07 and family D only under separate explicit process-termination approval.
13. Run isolation evidence review.
14. Stop, preserve logs, and report; cleanup only under separately defined cleanup authority.

Immediate stop conditions:
- any write escapes the approved root;
- an existing user/project path is encountered unexpectedly;
- a symlink redirects outside the approved root;
- protected-path metadata changes;
- database corruption or unexpected lock behavior occurs;
- resource ceilings are exceeded;
- an unapproved network/provider call is attempted;
- process identity or test ownership is ambiguous;
- evidence collection would expose secrets or personal data.

On stop, do not automatically delete, restore, reset, or repair. Preserve the disposable state for review unless the approval explicitly authorizes a specific containment action.

## 11. Cleanup and retention contract

Cleanup is a separate destructive action and is not implied by permission to run tests.

Before tests, an approved cleanup manifest must identify:
- exact disposable root;
- all expected child paths;
- file ownership/creation identity;
- whether logs and evidence must be retained;
- retention duration;
- whether deletion is allowed;
- who may approve deletion.

Default safe behavior: retain the disposable test root and evidence until the user reviews the result. Never recursively delete a path based solely on a variable or a broad prefix. Verify exact root identity and manifest before any separately authorized deletion.

## 12. Required capability-test evidence package

The completed evidence package should contain:
1. authorization record and scope;
2. target environment identity;
3. preflight review decision;
4. disposable-root identity and baseline;
5. test inventory and exact versions;
6. per-test input fixture IDs;
7. commands or harness identifiers and exit status;
8. SQLite schema/pragma and transaction observations;
9. filesystem primitive and durability observations;
10. concurrency/fencing outcomes;
11. artifact hashes and final/temp object inventory;
12. fault-injection records, if separately approved;
13. resource usage and limit compliance;
14. protected-path before/after evidence;
15. deviations, UNKNOWNs, failures, and limitations;
16. cleanup disposition and approval reference.

Evidence must distinguish:
- PASS: requirement directly demonstrated;
- FAIL: test ran and requirement was violated;
- INCONCLUSIVE: test ran but could not establish the property;
- NOT RUN: not attempted;
- BLOCKED: authorization or prerequisite missing.

Do not summarize an inconclusive or unrun test as a pass.

## 13. Acceptance gates after capability testing

A future implementation-scope review may be considered only if:
- all required schema constraints pass on the target SQLite version;
- composite foreign-key behavior is demonstrated;
- idempotency and transaction invariants pass;
- stale fencing generations cannot commit;
- artifact publication is demonstrably no-overwrite and atomic on the target filesystem;
- required durability semantics are established or the contract is explicitly narrowed to a supported guarantee;
- no protected or user paths were modified;
- resource and isolation limits held;
- every failed/inconclusive item has an explicit disposition;
- evidence is reproducible and complete.

Passing this capability suite is not implementation approval, test-suite approval, or experiment approval. It only supplies evidence for a separate implementation decision.

## 14. Relationship to Phase 79G's six-table contract

The capability suite validates platform assumptions needed by the existing six-table design:
- `schema_migrations`
- `replay_jobs`
- `replay_partitions`
- `replay_attempts`
- `replay_outputs`
- `replay_outbox`

It does not authorize expanding the schema, adding a release registry, dispatcher, scheduler, multi-partition engine, distributed worker, or automatic garbage collector.

The normative T1–T8 transaction semantics, event ordinal, artifact reuse behavior, composite committed-output foreign key, and terminal-state constraints remain governed by Phase 79G unless a later documented amendment supersedes them.

## 15. Authorization matrix

| Activity | Status after Phase 79K |
|---|---|
| Documentation of capability-test plan | COMPLETE |
| Read-only repository preflight | Requires separate explicit approval |
| Read-only environment inventory | Requires separate explicit approval |
| Create disposable root | Requires separate explicit approval |
| Create disposable SQLite DB/schema | Requires separate explicit approval |
| Write temporary/final test artifacts | Requires separate explicit approval |
| Execute schema/transaction tests | Requires separate explicit approval |
| Execute concurrency tests | Requires separate explicit approval |
| Execute crash/process-termination tests | Requires additional explicit approval |
| Cleanup/delete disposable resources | Requires separate explicit approval |
| Create application source modules | Requires separate explicit approval |
| Create project test modules | Requires separate explicit approval |
| Run project test suite | Requires separate explicit approval |
| Replay jobs/dataset/shadow/pilot/benchmark/experiment | Requires separate explicit approval |

The word “next” advances the documentation roadmap. It is not authorization for any activity in this matrix.

## 16. Current decision

**Capability-test execution: NO-GO.**  
**Replay-persistence implementation: NO-GO.**  
**Documentation-only planning: COMPLETE for Phase 79K.**

The preflight authorization and evidence prerequisites remain unresolved. No environment-specific guarantee is claimed.

## 17. Relationship to the primary RAS research

The central research question remains whether an orchestrator can adaptively select or switch execution architectures based on task requirements and runtime observations to improve task reliability while controlling cost and risk.

Replay persistence is supporting offline evaluation infrastructure. This capability-test plan contributes no empirical result about architecture switching, policy quality, task success, cost, or latency. The fixed C1/C2 causal intervention, partial-execution recovery investigation, and adaptive RAS policy evaluation remain distinct.

## 18. Phase conclusion and next step

Phase 79K provides a bounded capability-test specification, disposable isolation architecture, test families for SQLite/transactions/filesystem/fencing, stop rules, evidence package, acceptance gates, and independent authorization matrix.

**No preflight, environment inspection, SQLite/filesystem probe, database creation, artifact write, source/test change, test execution, replay, provider call, shadow session, pilot, benchmark, or experiment was performed.**

**Next phase:** Phase 79L — Replay Persistence Capability-Test Readiness Matrix and Minimal Test Harness Design. It may refine the harness architecture and traceability without creating or executing it. Operational testing remains blocked pending explicit authorization and completed prerequisites.
