# Phase 79N — Replay Persistence Canonical Test ID Registry and Contract-to-Assertion Traceability Specification

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch reference:** `research/race-v2-stochastic-simulator`  
**Predecessors:** Phase 79G normative six-table/T1–T8 contract; Phase 79K capability-test authorization and isolation plan; Phase 79L readiness matrix; Phase 79M consistency audit and coverage-gap register.  
**Status:** Documentation-only identifier and traceability specification. No test harness, fixtures, source files, test files, databases, artifact directories, or runtime evidence were created.

## 1. Executive decision

Phase 79N establishes a single canonical identifier system for the replay-persistence capability-test design and maps the normative Phase 79G contract to requirement IDs, test-case IDs, fixture IDs, expected assertions, evidence, and authorization classes.

It resolves the legacy SQL/TX/FS identifier collisions documented in Phase 79M. Historical identifiers remain aliases for navigation only; they must not be used as primary keys in future manifests or evidence packages.

**Decision:** GO for documentation-only traceability consolidation. NO-GO for harness creation, capability-test execution, source changes, database/filesystem probes, or replay-persistence implementation.

## 2. Normative baseline and scope

The normative baseline is Phase 79G, as clarified by the Phase 79M coverage audit. The first vertical slice contains exactly six tables:

1. `schema_migrations`
2. `replay_jobs`
3. `replay_partitions`
4. `replay_attempts`
5. `replay_outputs`
6. `replay_outbox`

It contains transactions T1–T8:
- T1: idempotent job creation/retrieval and one partition.
- T2: lease acquisition/reclaim and initial CREATED-to-RUNNING job transition.
- T3: mark the current attempt running.
- T4: publish immutable artifact outside the SQLite write transaction.
- T5: atomic output binding, partition commit, attempt completion, and output-event append.
- T6: authoritative readback after uncertain acknowledgement.
- T7: terminal job success after partition commit.
- T8: atomic terminal failure for the current generation.

The six-table boundary, transaction meanings, composite committed-output foreign key, reusable artifact digest semantics, fencing rules, event identity distinctions, and explicit deferred features remain unchanged.

## 3. Canonical identifier grammar

All new specifications, manifests, fixtures, test reports, and evidence packages must use the following identifiers.

| Identifier class | Grammar | Example | Meaning |
|---|---|---|---|
| Requirement | `RPS-<DOMAIN>-<NNN>` | `RPS-SCH-001` | Normative invariant |
| Test case | `RPS-TC-<DOMAIN>-<NNN>` | `RPS-TC-SCH-001` | One executable assertion scenario |
| Fixture | `RPS-FX-<DOMAIN>-<NNN>` | `RPS-FX-CAN-001` | Frozen synthetic input |
| Evidence item | `RPS-EV-<DOMAIN>-<NNN>` | `RPS-EV-TXN-001` | Evidence record class |
| Authorization scope | `RPS-AUTH-<CLASS>-<NNN>` | `RPS-AUTH-DB-001` | Explicit permission class |

Domain registry:

| Domain | Scope |
|---|---|
| CAN | Canonical serialization and identity |
| SCH | Schema, migration and constraints |
| JOB | Job and partition lifecycle |
| LSE | Lease and attempt lifecycle |
| TXN | Database transaction atomicity and idempotency |
| EVT | Outbox and event identity |
| ART | Artifact content, staging and publication |
| DUR | Durability, crash behavior and recovery boundaries |
| ISO | Isolation, authorization and resource boundaries |
| INT | Cross-resource integration ordering |

### 3.1 Identifier invariants

- IDs are globally unique within their class and repository research namespace.
- IDs are stable once published; do not recycle retired IDs.
- Numeric suffixes are zero-padded to three digits and assigned monotonically within each domain.
- A test case has one primary domain and may reference multiple requirement IDs.
- A requirement may map to multiple test cases.
- A fixture may support multiple tests, but each test must declare the exact fixture version.
- Evidence IDs identify evidence classes, not fabricated evidence instances.
- Authorization IDs are placeholders in this design until an actual authorization is explicitly granted; their presence does not imply permission.
- Renaming an ID requires an alias entry and a migration note; silent renaming is prohibited.

## 4. Canonical requirement registry

### 4.1 Canonicalization and identity

| Requirement ID | Normative assertion | Required evidence |
|---|---|---|
| RPS-CAN-001 | Canonical serialization is deterministic UTF-8 with sorted object keys and the contract-defined compact representation | Canonical byte length and digest |
| RPS-CAN-002 | Missing fields and explicit null values remain distinguishable | Paired canonical identity vectors |
| RPS-CAN-003 | Unsupported floating-point identity values, NaN and infinities are rejected; integer bounds and boolean/integer distinction are enforced | Validation outcomes and boundary vector IDs |
| RPS-CAN-004 | Duplicate JSON object keys are rejected, including nested duplicates | Parser rejection code |
| RPS-CAN-005 | Operation and event IDs use domain-separated, typed, unambiguous tuple encoding | Stable identity vectors and cross-domain distinction |
| RPS-CAN-006 | Canonical identity remains stable across reconstruction and process restart for identical contract inputs | Recomputed identity comparison |

### 4.2 Schema and migration

| Requirement ID | Normative assertion | Required evidence |
|---|---|---|
| RPS-SCH-001 | Schema contains exactly the six approved tables and no unapproved release/dispatch tables | Exact schema inventory |
| RPS-SCH-002 | Each table has the required columns, types/affinities, nullability, defaults, primary keys and constraints | Schema contract comparison |
| RPS-SCH-003 | All required foreign keys are enforced, including committed-output composite reference | FK metadata and negative insert outcomes |
| RPS-SCH-004 | Required CHECK, UNIQUE and NOT NULL constraints reject invalid states | Constraint-specific negative cases |
| RPS-SCH-005 | Migration identity is the digest of exact committed SQL file bytes | Byte length and SHA-256 comparison |
| RPS-SCH-006 | Required indexes exist for idempotency, lease lookup and event identity without adding out-of-scope schema | Index inventory |

### 4.3 Job and partition lifecycle

| Requirement ID | Normative assertion | Required evidence |
|---|---|---|
| RPS-JOB-001 | T1 creates one job and exactly one partition atomically | Before/after row-state snapshot |
| RPS-JOB-002 | Same idempotency scope/key and same canonical request returns the same logical job without duplicate partition | Stable IDs and row counts |
| RPS-JOB-003 | Same idempotency scope/key with a different canonical request conflicts without mutation | Error code and unchanged state |
| RPS-JOB-004 | Partition COMMITTED implies a valid committed output binding and corresponding output-commit event | Cross-table invariant check |
| RPS-JOB-005 | T7 permits SUCCEEDED only after the single partition is committed | Accepted/rejected terminal transition evidence |
| RPS-JOB-006 | Terminal SUCCEEDED and FAILED states cannot overwrite one another | Cross-terminal negative transition evidence |

### 4.4 Lease and attempt lifecycle

| Requirement ID | Normative assertion | Required evidence |
|---|---|---|
| RPS-LSE-001 | Initial T2 lease acquisition transitions a CREATED job to RUNNING atomically | Job/partition/lease snapshot |
| RPS-LSE-002 | A valid lease uses strict now-before-expiry semantics; equality is expired | Boundary-time vectors |
| RPS-LSE-003 | Reclaim after expiry advances the fencing generation monotonically | Old/new generation evidence |
| RPS-LSE-004 | At most one attempt is ACTIVE for the partition at a time | Attempt-history state snapshot |
| RPS-LSE-005 | Attempt identity/history is append-oriented; an ACTIVE attempt receives at most one terminal transition and terminal history is immutable | Transition and mutation rejection evidence |
| RPS-LSE-006 | A stale generation cannot commit output or terminally fail current state | Stale T5/T8 rejection evidence |

### 4.5 Transaction atomicity and idempotency

| Requirement ID | Normative assertion | Required evidence |
|---|---|---|
| RPS-TXN-001 | T1 job and partition creation are all-or-nothing | Injected rollback state comparison |
| RPS-TXN-002 | T2 lease acquisition/reclaim and required job transition are atomic | Commit/rollback state comparison |
| RPS-TXN-003 | T3 attempt-running transition is fenced and state-consistent | Attempt and generation snapshot |
| RPS-TXN-004 | T5 output row, partition binding/status/version, attempt terminal state and outbox event commit atomically | Full four-effect state comparison |
| RPS-TXN-005 | T6 resolves uncertain acknowledgement by stable authoritative readback and does not duplicate logical output/event | Commit-lost-ack and rollback-lost-ack evidence |
| RPS-TXN-006 | T7 job success transition is conditional on authoritative committed partition state | Terminal transition evidence |
| RPS-TXN-007 | T8 atomically fails current attempt, partition and job for the current generation | Full failure-state comparison |
| RPS-TXN-008 | No filesystem operation occurs inside the SQLite write transaction | Ordered operation trace |
| RPS-TXN-009 | Contention, busy timeout and retry behavior remain bounded and do not bypass transaction invariants | Bounded contention outcome record |

### 4.6 Event identity

| Requirement ID | Normative assertion | Required evidence |
|---|---|---|
| RPS-EVT-001 | First-slice successful output commit appends exactly one OUTPUT_COMMITTED event with ordinal zero | Outbox row and ordinal |
| RPS-EVT-002 | Aggregate version, event ordinal and event schema version are distinct fields with distinct semantics | Field-level assertion |
| RPS-EVT-003 | Event identity is deterministic and stable under T6 readback/retry | Repeated event identity comparison |
| RPS-EVT-004 | T8 terminal failure does not create an OUTPUT_COMMITTED event | Outbox before/after state |

### 4.7 Artifact, durability and isolation

| Requirement ID | Normative assertion | Required evidence |
|---|---|---|
| RPS-ART-001 | Artifact content digest is computed from exact published bytes | Content/digest comparison |
| RPS-ART-002 | Final artifact publication is no-overwrite; an existing object is not replaced | Concurrent/conflicting publisher outcomes |
| RPS-ART-003 | Identical content may be reused by distinct logical outputs without conflating output identities | Distinct output rows and shared blob digest |
| RPS-ART-004 | A failed T5 after successful T4 may leave an immutable orphan but cannot expose a partial final object | Artifact inventory and transaction state |
| RPS-DUR-001 | Atomic visibility is assessed separately from no-replace behavior | Publication visibility evidence |
| RPS-DUR-002 | File synchronization and directory-entry synchronization outcomes are recorded separately | Platform operation record |
| RPS-DUR-003 | Each approved crash point yields only documented temporary, orphan or complete-final states | Fault-point inventory |
| RPS-ISO-001 | Writes are confined to an explicitly approved disposable root | Root identity and path audit |
| RPS-ISO-002 | Missing, ambiguous, repository-overlapping or protected-path roots are refused before writes | Fail-before-write evidence |
| RPS-ISO-003 | Authorization scope, expiry and resource ceilings are checked before each permitted operation | Authorization decision record |
| RPS-ISO-004 | Cleanup is separately authorized and never performs implicit recursive deletion | Cleanup decision and inventory |
| RPS-INT-001 | T4 artifact publication completes before T5 begins; DB transaction contains no filesystem I/O | Cross-resource event ordering |

## 5. Canonical test-case registry

The following test IDs are reserved in the specification. They are proposed test cases, not existing test functions.

### 5.1 CAN cases

| Test ID | Requirement(s) | Assertion scenario | Fixture ID(s) |
|---|---|---|---|
| RPS-TC-CAN-001 | CAN-001 | Reordered nested object keys yield identical canonical bytes | RPS-FX-CAN-001 |
| RPS-TC-CAN-002 | CAN-001 | UTF-8 text and escaped control characters match frozen vectors | RPS-FX-CAN-002 |
| RPS-TC-CAN-003 | CAN-002 | Missing optional field differs from explicit null | RPS-FX-CAN-003/004 |
| RPS-TC-CAN-004 | CAN-003 | Integer boundaries and bool-versus-int identity rules | RPS-FX-CAN-005 |
| RPS-TC-CAN-005 | CAN-003 | Float, NaN and infinity inputs are rejected | RPS-FX-CAN-006 |
| RPS-TC-CAN-006 | CAN-004 | Duplicate keys at root and nested object levels are rejected | RPS-FX-CAN-007 |
| RPS-TC-CAN-007 | CAN-005 | Delimiter-ambiguous tuples produce distinct domain-separated IDs | RPS-FX-CAN-008 |
| RPS-TC-CAN-008 | CAN-005/006 | Identity is stable across reconstruction and process restart | RPS-FX-CAN-001 |

### 5.2 SCH cases

| Test ID | Requirement(s) | Assertion scenario | Fixture ID(s) |
|---|---|---|---|
| RPS-TC-SCH-001 | SCH-001/002 | Exact six-table and field/constraint inventory | RPS-FX-SCH-001 |
| RPS-TC-SCH-002 | SCH-003 | Foreign-key enforcement on every opened connection | RPS-FX-SCH-002 |
| RPS-TC-SCH-003 | SCH-003 | Composite output/partition/job mismatch rejected for each tuple member | RPS-FX-SCH-003 |
| RPS-TC-SCH-004 | SCH-004 | CHECK, UNIQUE and NOT NULL negative cases | RPS-FX-SCH-004 |
| RPS-TC-SCH-005 | SCH-005 | Exact committed migration bytes match migration checksum | RPS-FX-SCH-005 |
| RPS-TC-SCH-006 | SCH-006 | Required index inventory and no unapproved tables/indexes | RPS-FX-SCH-001 |

### 5.3 JOB and LSE cases

| Test ID | Requirement(s) | Assertion scenario | Fixture ID(s) |
|---|---|---|---|
| RPS-TC-JOB-001 | JOB-001 | T1 success creates one job and one partition | RPS-FX-JOB-001 |
| RPS-TC-JOB-002 | JOB-001 | Injected failure between job and partition insert rolls both back | RPS-FX-JOB-002 |
| RPS-TC-JOB-003 | JOB-002 | Same-key/same-request retry returns stable logical identity | RPS-FX-JOB-003 |
| RPS-TC-JOB-004 | JOB-003 | Same-key/different-request conflicts without mutation | RPS-FX-JOB-004 |
| RPS-TC-JOB-005 | JOB-004 | Partition commit cross-table invariants hold | RPS-FX-JOB-005 |
| RPS-TC-JOB-006 | JOB-005/006 | Premature success and cross-terminal overwrite are rejected | RPS-FX-JOB-006 |
| RPS-TC-LSE-001 | LSE-001 | Initial lease atomically moves CREATED job to RUNNING | RPS-FX-LSE-001 |
| RPS-TC-LSE-002 | LSE-002 | Before/equal/after expiry boundary semantics | RPS-FX-LSE-002 |
| RPS-TC-LSE-003 | LSE-003 | Expired lease reclaim increments fencing generation | RPS-FX-LSE-003 |
| RPS-TC-LSE-004 | LSE-004/005 | Single ACTIVE attempt and one-way terminal transition | RPS-FX-LSE-004 |
| RPS-TC-LSE-005 | LSE-005 | Terminal attempt history mutation is rejected | RPS-FX-LSE-005 |
| RPS-TC-LSE-006 | LSE-006 | Stale generation cannot T5-commit or T8-fail | RPS-FX-LSE-006 |

### 5.4 TXN and EVT cases

| Test ID | Requirement(s) | Assertion scenario | Fixture ID(s) |
|---|---|---|---|
| RPS-TC-TXN-001 | TXN-001 | T1 all-or-nothing creation | RPS-FX-TXN-001 |
| RPS-TC-TXN-002 | TXN-002 | T2 lease and job transition atomicity | RPS-FX-TXN-002 |
| RPS-TC-TXN-003 | TXN-003 | T3 fenced attempt activation | RPS-FX-TXN-003 |
| RPS-TC-TXN-004 | TXN-004 | T5 injects failure at each of four logical writes and checks complete rollback | RPS-FX-TXN-004 |
| RPS-TC-TXN-005 | TXN-005 | T6 commit-succeeded/lost-ack readback | RPS-FX-TXN-005 |
| RPS-TC-TXN-006 | TXN-005 | T6 rollback/lost-ack readback and safe retry | RPS-FX-TXN-006 |
| RPS-TC-TXN-007 | TXN-006 | T7 success conditionality and repeat behavior | RPS-FX-TXN-007 |
| RPS-TC-TXN-008 | TXN-007 | T8 atomic terminal failure and no output event | RPS-FX-TXN-008 |
| RPS-TC-TXN-009 | TXN-008/INT-001 | Filesystem operation is outside DB write transaction | RPS-FX-INT-001 |
| RPS-TC-TXN-010 | TXN-009 | Bounded local contention and retry behavior | RPS-FX-TXN-009 |
| RPS-TC-EVT-001 | EVT-001/002 | Event ordinal zero and distinct version fields | RPS-FX-EVT-001 |
| RPS-TC-EVT-002 | EVT-003 | Event identity stable under uncertain-ack retry | RPS-FX-EVT-002 |
| RPS-TC-EVT-003 | EVT-004 | T8 emits no OUTPUT_COMMITTED event | RPS-FX-EVT-003 |

### 5.5 ART, DUR, ISO and INT cases

| Test ID | Requirement(s) | Assertion scenario | Fixture ID(s) |
|---|---|---|---|
| RPS-TC-ART-001 | ART-001 | Published bytes match content digest | RPS-FX-ART-001 |
| RPS-TC-ART-002 | ART-002 | Existing final object is never overwritten under competing publishers | RPS-FX-ART-002 |
| RPS-TC-ART-003 | ART-003 | Two logical outputs reuse one content blob | RPS-FX-ART-003 |
| RPS-TC-ART-004 | ART-004 | T5 failure leaves only permitted immutable orphan/final object | RPS-FX-ART-004 |
| RPS-TC-DUR-001 | DUR-001 | Atomic visibility observed independently of replacement behavior | RPS-FX-DUR-001 |
| RPS-TC-DUR-002 | DUR-002 | File and directory sync outcomes separately recorded | RPS-FX-DUR-002 |
| RPS-TC-DUR-003 | DUR-003 | Approved crash-point artifact inventory | RPS-FX-DUR-003 |
| RPS-TC-ISO-001 | ISO-001 | All output paths resolve within approved disposable root | RPS-FX-ISO-001 |
| RPS-TC-ISO-002 | ISO-002 | Missing/repository-overlap/symlink escape roots refuse before writes | RPS-FX-ISO-002 |
| RPS-TC-ISO-003 | ISO-003 | Missing, expired or out-of-scope authorization refuses operation | RPS-FX-ISO-003 |
| RPS-TC-ISO-004 | ISO-004 | Cleanup cannot execute without separate approval | RPS-FX-ISO-004 |
| RPS-TC-INT-001 | INT-001 | T4-before-T5 order and absence of filesystem work inside DB transaction | RPS-FX-INT-001 |

## 6. Fixture registry and freeze rules

Fixture IDs are assigned by domain. The following is the canonical logical catalogue; fixture bytes and digests remain NOT CREATED.

| Fixture ID | Domain | Purpose |
|---|---|---|
| RPS-FX-CAN-001 | CAN | Nested object key-order identity vector |
| RPS-FX-CAN-002 | CAN | UTF-8 and escaped-control vector |
| RPS-FX-CAN-003 | CAN | Missing optional field |
| RPS-FX-CAN-004 | CAN | Explicit null |
| RPS-FX-CAN-005 | CAN | Integer bounds and bool distinction |
| RPS-FX-CAN-006 | CAN | Float/NaN/infinity rejection |
| RPS-FX-CAN-007 | CAN | Root/nested duplicate JSON keys |
| RPS-FX-CAN-008 | CAN | Domain-separated ambiguous tuple vectors |
| RPS-FX-SCH-001 | SCH | Expected six-table schema contract |
| RPS-FX-SCH-002 | SCH | Invalid simple foreign-key row |
| RPS-FX-SCH-003 | SCH | Composite foreign-key mismatch rows |
| RPS-FX-SCH-004 | SCH | Constraint negative-case catalogue |
| RPS-FX-SCH-005 | SCH | Exact migration-byte fixture |
| RPS-FX-JOB-001–006 | JOB | Job creation, rollback, idempotency, conflict and terminal-state cases |
| RPS-FX-LSE-001–006 | LSE | Lease, expiry, reclaim, attempt and fencing cases |
| RPS-FX-TXN-001–009 | TXN | T1–T8 transaction and bounded-contention cases |
| RPS-FX-EVT-001–003 | EVT | Event identity, version and failure-event cases |
| RPS-FX-ART-001–004 | ART | Artifact content, replacement, reuse and orphan cases |
| RPS-FX-DUR-001–003 | DUR | Visibility, synchronization and crash inventory cases |
| RPS-FX-ISO-001–004 | ISO | Root, authorization and cleanup refusal cases |
| RPS-FX-INT-001 | INT | Cross-resource ordering case |

Fixture freeze requirements:
- Store canonical source bytes in a future approved fixture package.
- Record fixture schema version and SHA-256.
- Record expected canonical bytes/digests only after independently calculating and reviewing them.
- No fixture may contain credentials, user data, prompts, provider responses or live execution traces.
- A changed fixture receives a new version and digest; do not silently mutate a frozen fixture.

## 7. Evidence registry

Evidence IDs specify the type of record expected, not a claim that the evidence exists.

| Evidence ID | Evidence class | Required fields |
|---|---|---|
| RPS-EV-CAN-001 | Canonical byte evidence | Fixture ID/version, byte length, digest, comparison outcome |
| RPS-EV-SCH-001 | Schema inventory | Table/column/index/constraint inventory, migration digest |
| RPS-EV-JOB-001 | Job/partition state | Stable IDs, status/version snapshots, row counts |
| RPS-EV-LSE-001 | Lease/attempt state | Generation, expiry, attempt IDs/statuses |
| RPS-EV-TXN-001 | Transaction state | Pre/post state, injected boundary, commit/rollback outcome |
| RPS-EV-EVT-001 | Outbox identity | Event ID, aggregate version, ordinal, schema version |
| RPS-EV-ART-001 | Artifact integrity | Relative path, byte length, digest, publication outcome |
| RPS-EV-DUR-001 | Durability observation | OS/filesystem facts, sync operations/results, limits |
| RPS-EV-ISO-001 | Isolation evidence | Approved root identity, resolved paths, refusal/write inventory |
| RPS-EV-INT-001 | Cross-resource order | Ordered operation markers, DB transaction boundaries, artifact state |

Evidence records must avoid secrets and raw payloads. All evidence is scoped to an explicitly authorized disposable root. Missing evidence is NOT RUN/BLOCKED, never PASS.

## 8. Contract-to-assertion traceability

The following table is the minimum traceability requirement. A future machine-readable manifest may encode this mapping, but this document does not create one.

| Contract element | Requirement IDs | Test IDs | Evidence |
|---|---|---|---|
| Canonical serialization and identity | CAN-001–006 | TC-CAN-001–008 | EV-CAN-001 |
| Six-table schema/migration | SCH-001–006 | TC-SCH-001–006 | EV-SCH-001 |
| T1 job/partition creation | JOB-001–003, TXN-001 | TC-JOB-001–004, TC-TXN-001 | EV-JOB-001, EV-TXN-001 |
| T2 lease acquisition/reclaim | JOB-001, LSE-001–003, TXN-002 | TC-LSE-001–003, TC-TXN-002 | EV-LSE-001, EV-TXN-001 |
| T3 attempt activation | LSE-004/005, TXN-003 | TC-LSE-004/005, TC-TXN-003 | EV-LSE-001, EV-TXN-001 |
| T4 artifact publication | ART-001/002/004, TXN-008, INT-001 | TC-ART-001/002/004, TC-TXN-009, TC-INT-001 | EV-ART-001, EV-INT-001 |
| T5 atomic output commit | JOB-004, LSE-006, TXN-004, EVT-001/002 | TC-TXN-004, TC-EVT-001, TC-LSE-006 | EV-TXN-001, EV-EVT-001 |
| T6 uncertain acknowledgement | TXN-005, EVT-003 | TC-TXN-005/006, TC-EVT-002 | EV-TXN-001, EV-EVT-001 |
| T7 success closure | JOB-005/006, TXN-006 | TC-JOB-006, TC-TXN-007 | EV-JOB-001, EV-TXN-001 |
| T8 terminal failure | JOB-006, LSE-006, TXN-007, EVT-004 | TC-LSE-006, TC-TXN-008, TC-EVT-003 | EV-JOB-001, EV-LSE-001, EV-TXN-001, EV-EVT-001 |
| Artifact durability/crash | DUR-001–003, ART-004 | TC-DUR-001–003, TC-ART-004 | EV-DUR-001, EV-ART-001 |
| Isolation/authorization/cleanup | ISO-001–004 | TC-ISO-001–004 | EV-ISO-001 |
| Cross-resource ordering | TXN-008, INT-001 | TC-TXN-009, TC-INT-001 | EV-INT-001 |

**Traceability rule:** every normative requirement must map to at least one test case or be explicitly marked DEFERRED-BY-CONTRACT. Every test case must map to at least one requirement. Every PASS must cite direct evidence and a fixture version.

## 9. Legacy identifier alias map

The following legacy identifiers are historical labels only. Their exact meaning is document-specific, so the alias map records the source document and the intended canonical mapping.

| Legacy source | Legacy ID | Canonical mapping |
|---|---|---|
| Phase 79K | SQL-01 runtime identity | RPS-SCH-001/005 as applicable; split exact assertions into TC-SCH-001 and TC-SCH-005 |
| Phase 79K | SQL-02 foreign-key setup | RPS-SCH-003 / RPS-TC-SCH-002 |
| Phase 79K | SQL-03 FK enforcement | RPS-SCH-003 / RPS-TC-SCH-002 |
| Phase 79K | SQL-04 composite FK | RPS-SCH-003 / RPS-TC-SCH-003 |
| Phase 79K | SQL-05 constraints | RPS-SCH-004 / RPS-TC-SCH-004 |
| Phase 79K | SQL-08 migration identity | RPS-SCH-005 / RPS-TC-SCH-005 |
| Phase 79L | SQL-01 migration checksum | RPS-SCH-005 / RPS-TC-SCH-005 |
| Phase 79L | SQL-02 exact schema | RPS-SCH-001/002 / RPS-TC-SCH-001 |
| Phase 79L | TX-01 T1 atomic creation | RPS-JOB-001 and RPS-TXN-001 / RPS-TC-JOB-002 and RPS-TC-TXN-001 |
| Phase 79L | FS-01 atomic no-replace | RPS-ART-002 and RPS-DUR-001 / RPS-TC-ART-002 and RPS-TC-DUR-001 |
| Phase 79L | FS-02 sync semantics | RPS-DUR-002 / RPS-TC-DUR-002 |

Where historical IDs were reused or ambiguous, the mapping is intentionally many-to-many. The canonical IDs are the only identifiers for future evidence.

## 10. Test dependency and authorization classes

### 10.1 Dependency order

1. Authorization validation and approved root selection.
2. Pure canonicalization and identity vectors.
3. Read-only environment facts, if separately authorized.
4. Disposable SQLite schema and migration tests.
5. T1 idempotency and T2/T3 lifecycle.
6. T4 artifact staging/publication.
7. T5/T6 transaction and readback.
8. T7/T8 terminal states.
9. Filesystem durability/crash cases, only with additional approval.
10. Cross-resource integration and final evidence review.

A failed prerequisite blocks dependent cases. The harness must not proceed through a failed isolation or schema gate.

### 10.2 Authorization classes

| Authorization ID | Scope | Explicitly does not authorize |
|---|---|---|
| RPS-AUTH-READ-001 | Read-only repository/path inspection | Environment probes, writes, source edits |
| RPS-AUTH-ENV-001 | Read-only target-environment inventory | SQLite/filesystem writes or capability tests |
| RPS-AUTH-DB-001 | Disposable SQLite creation and named DB test IDs | Filesystem fault injection, source edits, broad test suite |
| RPS-AUTH-FS-001 | Disposable filesystem capability cases named in scope | Process termination, crash testing, cleanup |
| RPS-AUTH-CRASH-001 | Specifically listed process-termination/fault-injection cases | Power-loss simulation, production data access |
| RPS-AUTH-CLEAN-001 | Cleanup of named disposable roots after evidence review | Any other deletion |
| RPS-AUTH-SRC-001 | Creation/modification of enumerated replay-only source/test files | Test execution or project-wide changes |
| RPS-AUTH-EXEC-001 | Execution of named tests with declared limits | Replay, provider calls, shadow/pilot/benchmark/experiment |

These are authorization classes, not granted permissions. Every actual authorization must identify scope, approver, time window, resource limits and revocation/expiry.

## 11. Coverage and deferred-feature rules

The following remain deliberately deferred by the first-slice contract and must not be treated as missing coverage:
- lease renewal and voluntary release;
- multiple partitions per job;
- scheduler/background workers;
- outbox dispatch and consumer delivery state;
- release registry;
- automatic garbage collection;
- backup/restore automation;
- cloud/network filesystem or distributed lock support;
- production performance/load testing;
- live trace replay, shadow sessions, provider calls, pilots, benchmarks or adaptive policy experiments.

Any future inclusion requires a separately reviewed contract amendment and new requirement/test IDs. Existing IDs must not be repurposed.

## 12. Implementation-readiness decision

| Readiness item | Current status |
|---|---|
| Normative six-table/T1–T8 baseline | DOCUMENTED |
| Canonical requirement registry | DOCUMENTED |
| Canonical test-case registry | DOCUMENTED |
| Canonical fixture catalogue | LOGICAL IDS ASSIGNED; FIXTURE BYTES NOT CREATED |
| Evidence registry | DOCUMENTED; NO EVIDENCE GENERATED |
| Legacy alias mapping | DOCUMENTED |
| Read-only preflight authorization | NOT GRANTED / NOT RUN |
| Target environment | UNKNOWN |
| Disposable root | NOT APPROVED |
| Harness source/tests | NOT CREATED |
| Capability execution | NOT AUTHORIZED / NOT RUN |
| Crash/fault injection | NOT AUTHORIZED / NOT RUN |
| Replay-persistence implementation | NO-GO |

The identifier system is ready for a future implementation proposal only after path-collision review, preflight evidence, environment qualification and separate operational authorizations. It is not a claim that the test harness is ready to run.

## 13. Protected repository boundaries

Any future work must remain additive and replay-specific. Do not modify:
- existing OpenAI-specific executor or aggregator;
- frozen OpenAI pilot configuration or artifacts;
- C1 executor or provider-agnostic interfaces;
- fixed `FourConditionRunner` and A/B/C/D semantics;
- existing experiment ledger or checkpoint manager/schema;
- shared budget guard or unrelated research.

Preserve untracked/ignored files. Do not create or delete files in this documentation-only phase. No distributed infrastructure, cloud service, queue, or production backend is authorized.

## 14. Relationship to primary RAS research

Replay persistence remains supporting offline-evaluation infrastructure. The primary research question remains adaptive runtime architecture selection and switching based on task requirements and runtime observations, balancing task success, computational cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery study and adaptive RAS policy comparison remain distinct. This identifier registry does not establish implementation, empirical effectiveness, causal benefit or literature novelty.

## 15. Phase conclusion and next step

Phase 79N establishes canonical requirement, test-case, fixture, evidence and authorization identifier grammars; defines a domain registry; maps the Phase 79G six-table/T1–T8 contract to specific proposed assertions; records legacy aliases; and formalizes traceability, dependency and authorization rules.

**No harness or fixture was created. No repository preflight, environment inspection, SQLite/filesystem probe, database or artifact directory creation, source/test change, test execution, replay, provider call, shadow session, pilot, benchmark or experiment was performed.**

**Decision:** GO for documentation-only continuation. NO-GO for implementation and all operational testing pending separate authorization and prerequisites.

**Next phase:** Phase 79O — Replay Persistence Requirement Coverage Closure and Test Manifest Schema Specification. It will check registry completeness, define a future manifest's required fields and validation rules, and close any remaining documentation-only traceability defects. No manifest file, harness, fixtures or tests will be created or executed.
