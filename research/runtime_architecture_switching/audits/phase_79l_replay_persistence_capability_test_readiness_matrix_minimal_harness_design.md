# Phase 79L — Replay Persistence Capability-Test Readiness Matrix and Minimal Test Harness Design

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch reference:** `research/race-v2-stochastic-simulator`  
**Predecessors:** Phase 79G consolidated persistence contract; Phase 79K capability-test authorization and disposable-isolation plan.  
**Status:** Documentation-only test-harness design. No harness, fixtures, source files, test files, databases, artifact directories, or runtime evidence were created.

## 1. Executive decision

Phase 79K defined the operational safety boundary and candidate capability-test families. Phase 79L converts that plan into a traceable readiness matrix and a minimal harness architecture. Each capability is mapped to:
- a contract invariant;
- a test identifier and controlled fixture;
- a test boundary and expected observation;
- a pass/fail/inconclusive rule;
- required evidence;
- prerequisites and authorization;
- the next decision that the evidence can support.

The harness is deliberately limited to synthetic local persistence behavior. It is not a replay engine, production service, distributed scheduler, or RAS orchestrator.

**Current decision: NO-GO for harness creation or execution.** This document authorizes documentation only.

## 2. Scope and fixed contract baseline

The harness is designed to evaluate the Phase 79G six-table vertical slice:

1. `schema_migrations`
2. `replay_jobs`
3. `replay_partitions`
4. `replay_attempts`
5. `replay_outputs`
6. `replay_outbox`

The normative transaction sequence is T1–T8:
- T1 create/retrieve job and its single partition;
- T2 acquire/reclaim lease and move a newly created job to RUNNING;
- T3 mark the current attempt running;
- T4 publish immutable artifact outside the database transaction;
- T5 atomically bind output, commit partition, complete attempt, and append output event;
- T6 resolve uncertain acknowledgement by authoritative readback;
- T7 close the job as SUCCEEDED only after its partition is committed;
- T8 atomically record terminal failure for the current generation.

The harness must preserve the Phase 79F/79G decisions: six tables only; no release registry; no outbox dispatcher; no lease renewal or voluntary release in the first slice; one output-commit event with ordinal zero; no unique constraint on reusable artifact digest; composite foreign key for committed output; stale generations cannot commit; failure emits no output-commit event.

If any test requires changing these decisions, stop and propose a separate contract amendment. Do not silently adapt the harness.

## 3. Harness design principles

### 3.1 Deterministic and synthetic

- All inputs are fixed synthetic fixtures with stable fixture identifiers.
- No provider, network, live trace, user task, credential, or real dataset access.
- Time-dependent behavior uses an injected test clock where possible; platform wall-clock observations are separately recorded.
- Concurrency tests use bounded local contenders and barriers, not probabilistic sleep-only coordination.
- Randomness, if any is unavoidable, must use a recorded seed and must not define artifact or operation identity.

### 3.2 Isolation-first

- The harness receives an explicit approved disposable root.
- It refuses to initialize if the root is missing, ambiguous, inside the repository, or overlaps protected data roots.
- It creates no implicit default database or artifact path.
- It records the resolved root identity before writing.
- It uses one independent database and artifact subdirectory per test case or isolated test group.
- Cleanup is not automatic; retention follows the separately approved cleanup manifest.

### 3.3 Evidence as output

Every executed case should emit a structured result record containing:
- test ID and requirement ID;
- contract version and migration digest;
- fixture ID;
- environment/evidence-package ID;
- start/end timestamp;
- outcome status;
- expected and observed state summaries;
- relevant row counts and stable identifiers;
- artifact digest/inventory where applicable;
- failure classification;
- log/evidence references.

Do not store raw prompts, credentials, environment secrets, or unrestricted exception dumps.

### 3.4 No false assurance

A test that passes in one local environment proves only the observed behavior in that environment and configuration. It does not establish cross-platform support, production durability, power-loss safety, distributed correctness, or empirical RAS effectiveness.

## 4. Minimal harness architecture

The proposed harness has seven logical components. These are design boundaries, not implemented modules.

| Component | Responsibility | Must not do |
|---|---|---|
| H1 Authorization loader | Validate explicit authorization ID, scope, expiry, allowed test IDs, root and resource limits | Infer approval from branch, chat history, or default config |
| H2 Environment recorder | Record approved OS/Python/SQLite/filesystem facts | Dump secrets or claim unobserved capabilities |
| H3 Isolation guard | Resolve and validate disposable root and deny protected-path overlap | Create directories before authorization/root checks |
| H4 Fixture registry | Load immutable synthetic fixtures and expected invariants | Load live task or provider data |
| H5 Test adapters | Exercise SQLite schema/transactions and filesystem primitives | Reach existing CIL DB/checkpoint/pilot paths |
| H6 Evidence recorder | Persist bounded structured outcomes and hashes | Store raw sensitive payloads or mutate project artifacts |
| H7 Decision summarizer | Aggregate test outcomes into requirement-level status | Convert NOT RUN/INCONCLUSIVE into PASS |

### 4.1 Logical invocation boundary

The eventual harness should accept only an explicit, validated run specification:
- authorization reference;
- environment label;
- disposable root;
- selected test IDs;
- fixed fixture-set version;
- resource ceilings;
- evidence output location within the approved root;
- cleanup disposition (default retain).

Missing or conflicting fields must fail closed. No default root or “run all” mode should be implicit.

### 4.2 Suggested conceptual package boundary

If separately approved for implementation, a future isolated harness could be placed under a new replay-specific test-support package. This phase does not select final source paths or authorize their creation. The exact path must be reconciled with the Phase 79J collision review first.

No existing `database.py`, checkpoint module, `ExperimentLedger`, C1 executor, `FourConditionRunner`, OpenAI executor/aggregator, or frozen pilot configuration may be imported as a write target or modified to support this harness.

## 5. Canonical fixture catalogue

| Fixture ID | Description | Key property exercised |
|---|---|---|
| FIX-CAN-01 | Small canonical request with stable string/integer fields | Deterministic canonical bytes |
| FIX-CAN-02 | Same logical request with object keys reordered | Same canonical identity |
| FIX-CAN-03 | Request with missing optional field | Missing-versus-null distinction |
| FIX-CAN-04 | Request with explicit null | Null identity distinct from missing |
| FIX-CAN-05 | Unsupported floating-point identity value | Rejected, not rounded |
| FIX-CAN-06 | Duplicate JSON object key input | Rejected at parse boundary |
| FIX-DB-01 | Minimal valid job and partition rows | Valid schema path |
| FIX-DB-02 | Invalid foreign-key reference | FK enforcement |
| FIX-DB-03 | Invalid composite committed-output reference | Composite FK |
| FIX-DB-04 | Duplicate idempotency key/same request | Idempotent retrieval |
| FIX-DB-05 | Same idempotency key/different request | Conflict |
| FIX-LEASE-01 | Initial lease acquisition | CREATED to RUNNING |
| FIX-LEASE-02 | Expired lease and next generation | Reclaim/fencing |
| FIX-LEASE-03 | Stale prior generation | Stale commit rejection |
| FIX-OUT-01 | Small deterministic artifact payload | Digest and publication |
| FIX-OUT-02 | Two logical outputs with same content | Immutable blob reuse |
| FIX-TX-01 | Injected transaction failure before commit | Rollback atomicity |
| FIX-TX-02 | Commit succeeded but caller acknowledgement lost | Readback idempotency |
| FIX-FAIL-01 | Current active generation terminal failure | T8 atomic failure |
| FIX-FAIL-02 | Stale generation terminal failure attempt | Fencing rejection |

Fixture bytes and expected digests must be frozen in a future implementation review. This document intentionally does not invent digest values or claim that fixtures exist.

## 6. Requirement-to-test readiness matrix

Status vocabulary:
- **DESIGNED:** test intent and expected observation specified.
- **BLOCKED:** prerequisite or authorization missing.
- **NOT RUN:** no execution occurred.
- **PASS/FAIL/INCONCLUSIVE:** reserved for actual evidence only.

All rows below are **DESIGNED / NOT RUN** unless otherwise stated.

| Requirement | Test IDs | Fixture(s) | Expected observation | Evidence required | Current readiness |
|---|---|---|---|---|---|
| Canonical UTF-8 bytes and stable key order | CAN-01 | FIX-CAN-01/02 | Equivalent object key order yields same bytes | Canonical byte digest and fixture IDs | BLOCKED |
| Missing differs from null | CAN-02 | FIX-CAN-03/04 | Distinct canonical identity | Two canonical digests and bytes metadata | BLOCKED |
| Floating-point identity rejected | CAN-03 | FIX-CAN-05 | Validation error | Error class/code, no payload leakage | BLOCKED |
| Duplicate JSON keys rejected | CAN-04 | FIX-CAN-06 | Parse rejected | Parser outcome | BLOCKED |
| Domain-separated identity encoding | CAN-05 | FIX-CAN-01 | Different domains do not collide | Stable operation/event ID vectors | BLOCKED |
| Exact migration byte checksum | SQL-01 | Frozen migration fixture | Digest equals committed-byte digest | Byte length and SHA-256 | BLOCKED |
| Required six-table schema | SQL-02 | FIX-DB-01 | All and only approved tables present | Schema inventory | BLOCKED |
| Foreign-key enforcement | SQL-03 | FIX-DB-02 | Invalid reference rejected | FK pragma and insert result | BLOCKED |
| Composite committed-output FK | SQL-04 | FIX-DB-03 | Invalid partition/job/output tuple rejected | DDL and constraint result | BLOCKED |
| Required CHECK/UNIQUE/NOT NULL | SQL-05 | FIX-DB-01/04 | Invalid values rejected | Constraint outcomes | BLOCKED |
| T1 atomic creation | TX-01 | FIX-DB-01 | Job and one partition both present or neither | Before/after state snapshot | BLOCKED |
| Same-key idempotency | IDEM-01 | FIX-DB-04 | Same stable job identity | Readback and row counts | BLOCKED |
| Same-key different-request conflict | IDEM-02 | FIX-DB-05 | Deterministic conflict | Error code and unchanged state | BLOCKED |
| T2 initial lease and job start | LEASE-01 | FIX-LEASE-01 | One generation; job RUNNING | Lease/job/partition snapshot | BLOCKED |
| T2 expired lease reclaim | LEASE-02 | FIX-LEASE-02 | Generation increases monotonically | Old/new generation and expiry evidence | BLOCKED |
| T3 one active attempt | LEASE-03 | FIX-LEASE-01/02 | At most one ACTIVE attempt | Attempt history snapshot | BLOCKED |
| Stale generation cannot commit | FENCE-01 | FIX-LEASE-03 | Commit rejected; state unchanged | Prior/current generation and DB readback | BLOCKED |
| T4 artifact written outside DB transaction | ART-01 | FIX-OUT-01 | Artifact exists before T5 transaction | Event sequence and artifact digest | BLOCKED |
| No-overwrite publication | ART-02 | FIX-OUT-01 | Existing destination unchanged | Before/after hashes | BLOCKED |
| Same digest reusable across outputs | ART-03 | FIX-OUT-02 | Two logical outputs reference same blob | Output rows and one blob digest | BLOCKED |
| T5 atomic output/partition/attempt/outbox | TX-02 | FIX-TX-01 | All commit or all rollback | Full transaction state comparison | BLOCKED |
| Event identity and ordinal zero | EVT-01 | FIX-OUT-01 | Deterministic event ID, ordinal zero | Event row and identity vector | BLOCKED |
| T6 uncertain acknowledgement | TX-03 | FIX-TX-02 | Readback resolves prior commit; no duplicate | Stable output/event IDs and row counts | BLOCKED |
| T7 terminal success closure | JOB-01 | FIX-DB-01 | Job succeeds only after partition commit | Job/partition/output state | BLOCKED |
| T8 atomic terminal failure | FAIL-01 | FIX-FAIL-01 | Attempt/partition/job fail consistently | State snapshot; no output event | BLOCKED |
| Stale generation cannot fail current job | FAIL-02 | FIX-FAIL-02 | Rejected; current state unchanged | Generation and state readback | BLOCKED |
| Atomic no-replace filesystem primitive | FS-01 | FIX-OUT-01 | One final object, no clobber | Primitive identity and race outcome | BLOCKED |
| File and directory sync semantics | FS-02 | FIX-OUT-01 | Platform behavior recorded | Return values/platform evidence | BLOCKED |
| Crash-orphan safety | CRASH-01 | FIX-OUT-01 | No partial final object | Fault point and inventory | BLOCKED; extra approval |
| Isolation and protected-path non-interference | ISO-01 | Synthetic roots | No protected path access/change | Root identity and before/after evidence | BLOCKED |

The test IDs above are proposed identifiers, not existing test names or executed test cases.

## 7. Test dependency graph and execution order

The harness should use a staged dependency graph so later tests do not mask foundational defects.

1. Authorization and root validation.
2. Environment capture and isolation guard.
3. Canonical serialization and identity vectors.
4. SQLite schema and constraints.
5. Deterministic T1/idempotency.
6. Lease acquisition, reclaim, and fencing.
7. Artifact staging/publication.
8. T5 atomic output commit and T6 readback.
9. T7/T8 terminal state transitions.
10. Filesystem durability and optional fault injection.
11. Isolation evidence review and final decision.

A failed prerequisite blocks dependent tests. For example:
- failed canonical identity blocks idempotency/event identity tests;
- failed composite FK blocks T5 committed-output integrity acceptance;
- failed lease fencing blocks concurrent worker safety acceptance;
- failed no-overwrite publication blocks artifact persistence acceptance;
- unproven isolation blocks every write-based test.

Do not continue past a blocking failure merely to collect more output.

## 8. Failure taxonomy and result model

Each case should produce exactly one top-level outcome:
- PASS — direct evidence demonstrates the stated invariant.
- FAIL — test ran and contradicted the invariant.
- INCONCLUSIVE — test ran but did not establish the invariant.
- NOT RUN — intentionally not attempted.
- BLOCKED — prerequisite or authorization missing.
- ERROR — harness/test infrastructure failed before a valid assertion could be made.

A result record should include:
- immutable run ID and test-case ID;
- requirement ID and contract version;
- authorization ID;
- fixture ID/version;
- environment evidence ID;
- outcome and bounded error code;
- expected/observed summary;
- evidence artifact references and digests;
- start/end timestamps;
- resource-limit observations;
- reviewer disposition.

A harness ERROR must never be converted to PASS. A missing result record is NOT RUN or BLOCKED, not success.

## 9. Evidence traceability and acceptance mapping

Each normative contract invariant should map to at least one test and each test should map back to a requirement. The future test manifest should reject:
- tests without requirement IDs;
- requirement IDs with no test or explicit waiver;
- fixture IDs not in the frozen fixture catalogue;
- unrecognized contract versions;
- evidence paths outside the approved root;
- result records without authorization and environment IDs;
- PASS records lacking direct observation evidence.

Proposed traceability chain:

```text
Phase 79G contract invariant
        |
        v
Requirement ID
        |
        v
Test ID ----> Fixture ID
        |
        v
Observed state + evidence digest
        |
        v
Requirement-level disposition
        |
        v
Separate implementation-scope decision
```

A passing test suite can support only the properties it directly observes. It cannot establish production readiness or research effectiveness.

## 10. Resource and execution limits

Before any run, an explicit authorization must set:
- maximum total wall-clock duration;
- maximum duration per test;
- maximum local worker/process count;
- maximum database bytes;
- maximum artifact bytes;
- maximum fixture count and payload size;
- maximum retry count;
- maximum log/evidence volume;
- maximum temporary storage;
- exact permitted process-termination scenarios (default none).

The harness must fail closed if a required limit is missing or exceeded. No default values should silently expand authority.

## 11. Readiness assessment

| Readiness dimension | Required for first capability run | Current state |
|---|---|---|
| Normative contract baseline | Phase 79G stable | DOCUMENTED |
| Test intent and traceability | Phase 79L matrix | DOCUMENTED |
| Fixture bytes and frozen digests | Approved implementation fixture set | NOT CREATED |
| Read-only preflight | Authorized and completed | NOT AUTHORIZED / NOT RUN |
| Target environment | Identified and recorded | UNKNOWN |
| Disposable root | Explicitly approved | NOT DEFINED |
| Harness source | Separately approved and implemented | NOT CREATED |
| Test files | Separately approved and implemented | NOT CREATED |
| SQLite/filesystem capability execution | Separately approved | NOT RUN |
| Crash/process-termination tests | Additional approval | NOT AUTHORIZED |
| Evidence review | Actual package available | BLOCKED |

**Readiness conclusion: NOT READY.** The design is sufficiently structured for a later implementation proposal, but no operational prerequisite is currently satisfied by this document.

## 12. Implementation and test authorization boundaries

The following remain separate decisions:
1. read-only repository/path preflight;
2. read-only target-environment inventory;
3. creation of disposable directories and databases;
4. creation of harness source and test files;
5. execution of deterministic schema/transaction tests;
6. execution of concurrency tests;
7. execution of process-termination/fault-injection tests;
8. cleanup/deletion of disposable resources;
9. application implementation;
10. project-wide test execution;
11. replay/dataset/shadow/pilot/benchmark/experiment execution.

Approval for one item does not authorize another. “Next” is documentation progression, not operational permission.

## 13. Protected boundaries

No proposed harness may:
- edit or overwrite the existing OpenAI-specific executor or aggregator;
- edit the frozen OpenAI pilot configuration or artifacts;
- change C1 executor or provider-agnostic interfaces;
- alter `FourConditionRunner` or fixed A/B/C/D semantics;
- repurpose the existing experiment ledger or checkpoint store;
- overwrite or clean untracked/ignored files;
- write into existing user/project data locations;
- add distributed infrastructure or cloud services without separate measured justification and approval.

Any future implementation must be additive and replay-specific, subject to fresh path-collision review.

## 14. Relationship to the primary RAS research

Replay persistence remains supporting infrastructure for deterministic offline evaluation. It is not the research contribution itself.

The central RAS question remains whether runtime observations can support a safe, uncertainty-aware choice among continuing, recovering, or switching execution architectures, with measurable improvements in success, cost, latency, and risk.

The fixed C1/C2 causal intervention, partial-execution recovery study, and adaptive RAS policy comparison remain separate. No capability-test design result establishes policy effectiveness, causal benefit, or literature novelty.

## 15. Phase conclusion and next step

Phase 79L completes a documentation-level traceability matrix and minimal harness design. It specifies components, synthetic fixtures, proposed test IDs, requirement mapping, dependency order, result semantics, evidence traceability, resource ceilings, and readiness gates.

**No harness or fixture was created. No preflight, environment inspection, SQLite/filesystem probe, database or artifact directory creation, source/test change, test execution, replay, provider call, shadow session, pilot, benchmark, or experiment was performed.**

**Next phase:** Phase 79M — Replay Persistence Test Specification Consistency Audit and Coverage-Gap Register. It should audit the Phase 79K/79L test plan against the six-table/T1–T8 normative contract, identify missing/overlapping assertions, and refine documentation only. Operational testing remains NO-GO pending separate authorization and prerequisites.
