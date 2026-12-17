# Phase 79M — Replay Persistence Test Specification Consistency Audit and Coverage-Gap Register

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch reference:** `research/race-v2-stochastic-simulator`  
**Inputs reviewed:** Phase 79G consolidated persistence contract; Phase 79K capability-test authorization/disposable isolation plan; Phase 79L readiness matrix and minimal harness design.  
**Status:** Documentation-only specification audit. This is an audit of the authored documents, not of source code, a test harness, a database, or runtime behavior.

## 1. Executive summary

Phase 79M checks whether the proposed capability-test plan is internally consistent with the Phase 79G six-table, T1–T8 replay-persistence contract and whether the Phase 79L test matrix covers the important invariants without conflating distinct guarantees.

The audit identifies several areas requiring more precise assertions before any harness is created:
- canonical identity coverage needs exact boundary and test-vector assertions;
- schema inventory must assert exact table/index/constraint shape, not merely table presence;
- T1/T2/T3 lifecycle and T8 failure semantics need explicit negative transition tests;
- T5 atomicity must verify the complete multi-record state, including event identity and aggregate version;
- T6 uncertain acknowledgement must distinguish committed and uncommitted outcomes;
- filesystem atomicity, immutability, and durability must remain separate properties;
- concurrency tests need controlled synchronization and repeatable contention outcomes;
- test isolation and cleanup must be validated without touching protected data.

The audit also detects a specification-level test-ID collision: Phase 79L reuses the prefix `SQL-01` for migration checksum while Phase 79K uses `SQL-01` for SQLite runtime identity. Phase 79L's table also uses short labels that do not always correspond to Phase 79K identifiers. A canonical ID registry is therefore required.

**Decision:** GO for documentation-only amendments and test-coverage clarification. NO-GO for harness creation, capability-test execution, source changes, or implementation.

## 2. Audit scope and method

Reviewed normative and supporting requirements from:
- Phase 79G: schema, canonical identity, job/partition/attempt state machines, T1–T8, lease fencing, artifact publication, outbox identity, and authorization boundaries.
- Phase 79K: capability test families SQL/TX/FS/CRASH/ISO, disposable-root controls, stop conditions, cleanup and evidence package.
- Phase 79L: seven logical harness components, synthetic fixtures, requirement-to-test matrix, dependency graph, result taxonomy, resource limits and readiness gates.

Method:
1. Extract each normative invariant from the consolidated contract.
2. Locate one or more proposed test assertions.
3. Check that the assertion directly observes the invariant rather than a weaker proxy.
4. Identify missing negative cases, ambiguous outcomes, duplicate IDs and dependency gaps.
5. Assign a coverage status and documentation-only disposition.

No repository source files, test files, schemas, or runtime artifacts were inspected or modified in this phase. No test was run.

## 3. Coverage status vocabulary

- **COVERED-DESIGN:** a proposed test directly asserts the invariant, but has not been implemented or executed.
- **PARTIAL-DESIGN:** some relevant behavior is mapped, but important boundary cases or evidence are missing.
- **GAP:** no adequate direct assertion is specified.
- **DUPLICATE/AMBIGUOUS:** test identifiers or assertions overlap in a way that could confuse evidence.
- **DEFERRED-BY-CONTRACT:** deliberately outside the first vertical slice.
- **NOT-EXECUTED:** applies to every proposed test in this document; it is not a failure or a pass.

A design-level coverage label is not runtime verification.

## 4. Normative invariant coverage matrix

| Contract area | Required invariant | Phase 79L coverage | Audit result | Required documentation amendment |
|---|---|---|---|---|
| Canonical JSON | UTF-8, sorted object keys, compact separators, deterministic bytes | CAN-01 | PARTIAL-DESIGN | Freeze exact byte vectors and escaping cases |
| Missing/null | Missing differs from explicit null | CAN-02 | COVERED-DESIGN | Add nested-field and optional-field vectors |
| Numeric identity | Floating-point identity rejected; integer bounds explicit | CAN-03 | PARTIAL-DESIGN | Add integer boundary and boolean-vs-integer cases |
| JSON parser | Duplicate object keys rejected | CAN-04 | COVERED-DESIGN | Include nested duplicate-key fixture |
| Domain separation | Operation/event IDs use typed, length-prefixed/domain-separated tuples | CAN-05 | PARTIAL-DESIGN | Add cross-domain and ambiguous-concatenation collision vectors |
| Migration identity | Exact committed SQL bytes determine checksum | SQL-01 (79L) | DUPLICATE/AMBIGUOUS | Assign canonical test ID; assert byte-for-byte digest |
| Six-table schema | Exact six-table inventory, required columns, keys and constraints | SQL-02 | PARTIAL-DESIGN | Assert exact normalized schema contract and reject extras |
| FK enforcement | Foreign keys enabled and invalid references rejected | SQL-03 | COVERED-DESIGN | Check each connection and transaction boundary |
| Composite FK | Committed output must match output/partition/job tuple | SQL-04 | COVERED-DESIGN | Add mismatch cases for each tuple member |
| Constraints | CHECK/UNIQUE/NOT NULL and cross-table invariants enforced | SQL-05 | PARTIAL-DESIGN | Map each invariant to a named invalid insert/update |
| T1 creation | Job and exactly one partition created atomically | TX-01 | PARTIAL-DESIGN | Add duplicate partition and failure-at-boundary cases |
| Idempotency | Same scope/key/request returns same logical job | IDEM-01 | COVERED-DESIGN | Assert canonical request digest and stable response fields |
| Key conflict | Same key with different request conflicts | IDEM-02 | COVERED-DESIGN | Assert no row mutation and stable error code |
| T2 lease | Initial acquisition transitions CREATED job to RUNNING | LEASE-01 | PARTIAL-DESIGN | Assert exact status/version changes and rollback behavior |
| Lease reclaim | Expired lease can be reclaimed with greater fencing generation | LEASE-02 | PARTIAL-DESIGN | Assert expiry equality boundary and old owner invalidation |
| T3 attempt | At most one ACTIVE attempt; historical attempts remain immutable after terminal state | LEASE-03 | PARTIAL-DESIGN | Add duplicate-active and terminal-row mutation tests |
| Stale fencing | Stale generation cannot commit output or mutate current state | FENCE-01 | PARTIAL-DESIGN | Assert stale T5 and stale T8 both rejected |
| T4 artifact | Artifact publication occurs outside SQLite write transaction | ART-01 | PARTIAL-DESIGN | Evidence must establish operation ordering and transaction absence |
| No-overwrite | Existing immutable destination is never replaced | ART-02 | COVERED-DESIGN | Add simultaneous same-digest and conflicting-content cases |
| Blob reuse | Same digest may back distinct logical outputs | ART-03 | COVERED-DESIGN | Assert distinct output IDs and one verified blob |
| T5 atomic commit | Output binding, partition commit, attempt success, outbox append atomic | TX-02 | PARTIAL-DESIGN | Enumerate every write and inject failure at each boundary |
| Event identity | Event ID deterministic; ordinal zero; schema version distinct from aggregate version | EVT-01 | PARTIAL-DESIGN | Assert tuple fields and replayed event identity |
| T6 acknowledgement | Readback resolves whether T5 committed, without duplicate writes | TX-03 | PARTIAL-DESIGN | Test both commit-then-lost-ack and rollback-then-lost-ack |
| T7 success | Job succeeds only after its one partition is committed | JOB-01 | PARTIAL-DESIGN | Assert premature close rejected and repeated close idempotent |
| T8 failure | Current attempt/partition/job fail atomically; no output event | FAIL-01 | PARTIAL-DESIGN | Add each failure point and no-event assertion |
| Stale failure | Old generation cannot fail a newer current job/partition | FAIL-02 | PARTIAL-DESIGN | Add explicit stale-generation T8 rejection |
| Atomic publication | Final object appears atomically and without replacement | FS-01 | PARTIAL-DESIGN | Separate atomic visibility from no-replace race behavior |
| Durability | File sync and directory sync semantics are recorded independently | FS-02 | PARTIAL-DESIGN | Specify expected platform-specific guarantees and unknown outcomes |
| Crash orphan | Crash may leave temp/orphan but never partial final object | CRASH-01 | PARTIAL-DESIGN | Define crash points and acceptable object inventory per point |
| Isolation | All writes confined to approved disposable root | ISO-01 | PARTIAL-DESIGN | Add root-escape/symlink and pre-write refusal assertions |

## 5. Identifier collision and registry correction

### 5.1 Finding

Phase 79K uses:
- SQL-01 for SQLite runtime identity;
- SQL-02 for foreign-key setup;
- SQL-03 for FK enforcement;
- SQL-04 for composite FK;
- SQL-05 for CHECK/NOT NULL/UNIQUE;
- SQL-08 for migration identity.

Phase 79L uses SQL-01 for migration checksum and SQL-02 through SQL-05 for schema inventory/constraints. These IDs are not globally stable across the documents.

Phase 79K also uses TX-01 for atomic job creation and Phase 79L uses TX-01 for T1 atomic creation; these are conceptually related but not guaranteed to refer to the same assertion set. Filesystem identifiers also drift: Phase 79K's FS-01 is same-filesystem staging, while Phase 79L's FS-01 is atomic no-replace publication.

### 5.2 Disposition

Introduce a canonical requirement/test namespace in the next documentation amendment:
- Requirement IDs: `RPS-<DOMAIN>-<NNN>`
- Test case IDs: `RPS-TC-<DOMAIN>-<NNN>`
- Fixture IDs: `RPS-FX-<DOMAIN>-<NNN>`

Domain codes:
- CAN — canonicalization and identity;
- SCH — schema and migration;
- JOB — job/partition lifecycle;
- LSE — leases and attempts;
- TXN — database transactions and idempotency;
- EVT — outbox/event identity;
- ART — artifact content and publication;
- DUR — durability and crash behavior;
- ISO — isolation and resource boundaries.

Legacy SQL/TX/FS/CAN identifiers remain historical aliases only. New evidence must use canonical IDs and include a mapping from each legacy identifier. Do not silently rename historical document content.

## 6. Detailed coverage gaps and required assertions

### GAP-01 — Canonical serialization boundary vectors

Add explicit assertions for:
- nested object key ordering;
- UTF-8 non-ASCII text without implicit Unicode normalization;
- escaped control characters;
- empty object vs empty array;
- integer minimum/maximum supported range;
- booleans not accepted as integers where integer identity is required;
- rejection of NaN and infinities;
- duplicate keys at nested levels;
- missing optional field vs explicit null.

Expected evidence: fixture ID, canonical bytes length, digest, rejection code, and a stable expected/observed comparison. Never print secrets or arbitrary user payloads.

### GAP-02 — Operation and event identity collision resistance

The contract requires typed, domain-separated, length-prefixed identity tuples. The test plan should include:
- two different field tuples that would collide under naive delimiter concatenation;
- same tuple under two different domains;
- integer and string representations that must remain distinct;
- changed event ordinal or aggregate version;
- stable identity across process restart/reconstruction.

Expected result: no ambiguous identity; stable identical inputs; distinct semantically distinct tuples.

### GAP-03 — Exact schema contract, not just table count

The schema test must assert:
- exactly the six approved tables;
- required columns, affinities, nullability and defaults;
- primary keys and all unique constraints;
- all foreign keys, including composite parent key;
- indexes required for idempotency, lease lookup and outbox identity;
- CHECK constraints and status-value domains;
- absence of deferred `replay_releases` and other unapproved tables;
- migration checksum equals exact committed SQL bytes.

A six-table count alone is insufficient. A schema that contains six tables but omits the composite foreign key is not a pass.

### GAP-04 — T1 atomicity and one-partition invariant

Add cases for:
- successful creation yields one job and exactly one partition;
- retry with same key does not create a second partition;
- forced failure after job insert but before partition insert rolls back both;
- duplicate partition creation is rejected;
- same idempotency key with a different canonical request causes no mutation.

### GAP-05 — T2 lease acquisition and expiry boundary

Test:
- first lease acquisition changes job CREATED to RUNNING exactly once;
- reclaim after expiry increments fencing generation;
- `now_utc < lease_expires_at` is valid;
- `now_utc == lease_expires_at` is expired;
- `now_utc > lease_expires_at` is expired;
- a stale owner cannot renew, commit, or terminally fail after reclaim;
- failed acquisition does not mutate job/partition status.

Renewal is deferred by the first-slice contract; the mention of stale renewal above is a negative-boundary statement only if a renewal API exists. Since renewal is not in scope, the harness must not invent a renewal operation. The executable first-slice assertion is stale commit/failure rejection.

### GAP-06 — T3 attempt history and terminal immutability

Test:
- each acquired generation has at most one attempt row;
- one active attempt at a time;
- an attempt transitions ACTIVE to exactly one terminal state;
- terminal attempt identity/history cannot be rewritten;
- stale generation cannot mark a newer attempt running;
- a failed attempt does not disappear when a later generation is created.

The append-only contract means immutable attempt identity/history with a narrowly permitted one-time terminal transition; it does not mean the active row can never be updated.

### GAP-07 — T4 artifact publication ordering

Test and evidence must distinguish:
1. artifact staging/write;
2. file synchronization;
3. no-replace final publication;
4. final object verification;
5. subsequent T5 SQLite transaction.

There must be no filesystem I/O inside the SQLite write transaction. If publication succeeds and T5 fails, an orphan immutable artifact is an acceptable recoverable outcome. A missing or partial final artifact is not.

### GAP-08 — T5 complete atomicity matrix

The test plan should inject controlled transaction failure before commit at each logical write boundary:
- output row insert;
- partition committed-output binding/status/version update;
- attempt ACTIVE-to-SUCCEEDED update;
- outbox append.

For every injected failure, assert all four effects are absent. For successful commit, assert all four are present and mutually consistent. Include foreign-key consistency and event identity checks. Fault injection must be explicitly authorized and use only disposable DB state.

### GAP-09 — T6 both acknowledgement outcomes

Two distinct paths are required:
- commit succeeded, caller lost acknowledgement: authoritative readback finds the existing output/event and returns the same logical result;
- transaction did not commit, caller lost acknowledgement: readback finds no committed output/event, and retry may safely perform T5 once.

Also test duplicate retry after successful readback. Exactly one logical output and one ordinal-zero event must remain.

### GAP-10 — T7/T8 terminal-state boundaries

T7:
- cannot succeed before partition COMMITTED;
- succeeds only when output binding and outbox commit are authoritative;
- repeated successful closure is idempotent or returns a defined already-terminal result;
- cannot overwrite FAILED.

T8:
- current generation only;
- attempt, partition, and job terminal failure are atomic;
- no output row or OUTPUT_COMMITTED event is created by failure;
- stale generation cannot fail current state;
- repeated failure request has deterministic terminal behavior;
- cannot overwrite SUCCEEDED.

### GAP-11 — Filesystem atomicity vs immutability vs durability

Treat these as separate assertions:
- **Atomic visibility:** observers see no final object or the complete final object, never a partial final object.
- **No replacement:** existing final content cannot be overwritten by a competing publisher.
- **Content integrity:** published bytes match the expected digest.
- **File durability:** file synchronization operation result and platform semantics are recorded.
- **Directory durability:** parent-directory entry synchronization result and platform semantics are recorded.
- **Crash recovery:** each approved fault point yields only documented temp/orphan/final states.

A pass for one property cannot be generalized to the others. If platform documentation or capability behavior is ambiguous, mark INCONCLUSIVE/UNKNOWN and narrow the supported environment.

### GAP-12 — Controlled concurrency and fencing evidence

Use barriers or other deterministic coordination to make contenders reach the critical section under controlled conditions. Assert:
- only one lease generation is current;
- fencing generation is monotonically increasing;
- stale generation cannot commit even if it resumes after a later generation;
- no two successful logical outputs are bound to the same single partition;
- lock timeout and bounded retry behavior are observable;
- all contenders terminate within resource ceilings.

Do not treat a single successful race as statistical proof of concurrency safety. Repeat counts and limits must be predeclared in the authorization and evidence protocol.

### GAP-13 — Isolation, symlink, and cleanup safety

Add explicit refusal cases:
- disposable root missing;
- root equals repository root;
- root is inside repository;
- root resolves through symlink into protected data;
- DB and artifact roots unexpectedly cross filesystems;
- authorization expired or does not include requested test ID;
- resource ceiling missing or exceeded;
- cleanup manifest absent or mismatched.

A refusal test should stop before creating any files. Cleanup remains separate authorization; no automatic recursive deletion.

## 7. Deferred behavior — explicitly not coverage gaps

The following are outside the first vertical slice and should not be added to the harness merely to increase apparent coverage:
- lease renewal and voluntary release;
- multiple partitions per job;
- multi-worker scheduler and background dispatch;
- outbox delivery/consumer state;
- release registry;
- automatic artifact garbage collection;
- backup/restore automation;
- cloud/network filesystem support;
- distributed locking;
- production load/performance benchmarking;
- live traces, shadow mode, pilots, provider calls, or adaptive policy experiments.

These are DEFERRED-BY-CONTRACT, not forgotten requirements. Any future inclusion needs a separately justified contract amendment.

## 8. Corrected test architecture and traceability requirements

The next revision of the harness plan should define four layers:

1. **Pure deterministic tests:** canonicalization, identity encoding, state transition validation, fixture parsing. No filesystem or database writes required.
2. **Disposable SQLite tests:** schema, idempotency, T1–T3, T5–T8 and transaction behavior.
3. **Disposable filesystem tests:** staging, no-replace publication, digest verification and synchronization.
4. **Cross-resource integration tests:** T4-to-T5 ordering, orphan behavior, uncertain acknowledgement, and approved crash points.

Every case must include:
- canonical requirement ID;
- canonical test ID;
- fixture ID/version;
- contract and migration version;
- prerequisites and authorization class;
- expected observation;
- negative assertion;
- evidence fields;
- stop conditions;
- whether the case is pure, DB, filesystem, or cross-resource.

The test manifest must enforce one-to-many mapping from requirements to cases and many-to-one mapping from cases to requirement groups where necessary. No test may exist without a requirement mapping.

## 9. Corrected coverage decision register

| ID | Finding | Severity | Disposition | Gate |
|---|---|---|---|---|
| M-01 | Test ID collisions across 79K/79L | HIGH | Canonical registry required | Before harness creation |
| M-02 | Canonicalization boundary vectors incomplete | MEDIUM | Add fixture/assertion specification | Before harness creation |
| M-03 | Domain-separated identity collision tests incomplete | HIGH | Add explicit vectors | Before harness creation |
| M-04 | Exact schema shape under-specified | HIGH | Add full schema assertion inventory | Before harness creation |
| M-05 | T1 partial-failure and one-partition assertions incomplete | HIGH | Add boundary cases | Before harness creation |
| M-06 | T2 expiry equality and failed-acquire semantics incomplete | HIGH | Add boundary cases | Before harness creation |
| M-07 | T3 terminal-attempt immutability incomplete | MEDIUM | Add history assertions | Before harness creation |
| M-08 | T4 ordering evidence incomplete | HIGH | Add cross-resource ordering proof | Before harness creation |
| M-09 | T5 write-boundary failure matrix incomplete | CRITICAL | Add each write boundary and full-state assertions | Before harness creation |
| M-10 | T6 covers commit-ack-loss but not rollback-ack-loss | HIGH | Add both outcomes | Before harness creation |
| M-11 | T7/T8 negative terminal-state transitions incomplete | HIGH | Add cross-state rejection cases | Before harness creation |
| M-12 | Atomicity, no-replace and durability conflated | CRITICAL | Separate properties and verdicts | Before harness creation |
| M-13 | Concurrency repeatability and bounded coordination incomplete | HIGH | Add controlled contention protocol | Before harness creation |
| M-14 | Isolation root/symlink/authorization refusal cases incomplete | CRITICAL | Add fail-before-write checks | Before harness creation |
| M-15 | Deferred capabilities could be mistaken for omissions | LOW | Label explicitly deferred | Resolved in this document |

## 10. Updated acceptance gates

Before a future harness implementation proposal:
- all CRITICAL and HIGH findings above must be incorporated into a revised test specification;
- canonical test/requirement/fixture IDs must be stable and unique;
- every Phase 79G invariant must map to a direct assertion or an explicit deferred disposition;
- T1–T8 must each have success and relevant negative-path assertions;
- filesystem atomicity, no-replace, integrity and durability must have separate verdicts;
- evidence records must distinguish PASS, FAIL, INCONCLUSIVE, NOT RUN, BLOCKED and ERROR;
- disposable-root and protected-path refusal behavior must be specified;
- resource ceilings and fault-injection permissions must be separate authorization fields.

Passing these documentation gates does not authorize implementation or execution.

## 11. Authorization and repository protection

This audit does not grant permission for:
- read-only repository preflight or environment inspection;
- disposable directory/database creation;
- harness source or test-file creation;
- SQLite/filesystem writes or probes;
- test execution, concurrency testing, process termination or fault injection;
- cleanup/deletion;
- changes to existing CIL database, experiment ledger, checkpoint manager/schema, C1 executor, provider-agnostic contracts, fixed `FourConditionRunner`, budget guard, OpenAI-specific executor/aggregator, or frozen pilot configuration;
- replay, dataset, shadow, pilot, benchmark, provider call, or experiment execution.

Existing untracked/ignored files and unrelated research must remain untouched. Any later source proposal must be additive and replay-specific, after a fresh path-collision review.

## 12. Relationship to primary RAS research

Replay persistence is supporting offline evaluation infrastructure. This audit does not change the central RAS question: whether an orchestrator can adaptively select or switch execution architectures from task requirements and runtime observations to improve success while controlling cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery investigation, and adaptive RAS policy evaluation remain separate research layers. No source implementation or empirical result is implied. Literature novelty remains unproven.

## 13. Phase conclusion and next step

Phase 79M identifies and registers specification-level coverage gaps, duplicate/ambiguous test identifiers, and required direct assertions for canonical identity, exact schema shape, T1–T8 lifecycle semantics, filesystem properties, concurrency, and isolation. It explicitly distinguishes deferred-by-contract capabilities from genuine omissions.

**Decision:** GO for documentation-only refinement; NO-GO for harness creation, capability execution, source changes, and replay-persistence implementation.

**Execution statement:** No repository preflight, environment inspection, SQLite/filesystem probe, database or artifact directory creation, source/test change, test execution, replay, provider call, shadow session, pilot, benchmark, or experiment was performed.

**Next phase:** Phase 79N — Replay Persistence Canonical Test ID Registry and Contract-to-Assertion Traceability Specification. It will consolidate the corrected identifiers and close the documentation traceability gaps without creating or running tests.
