# Phase 79V — Replay Persistence Manifest Amendment Consistency Audit and Canonical Validation Vector Design

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent:** Phase 79U — Replay Persistence Manifest Contract Amendment  
**Audit baseline:** Phases 79G, 79N, 79P and 79U  
**Status:** Documentation audit and vector design; NOT FROZEN  
**Decision:** GO for documentation refinement; HOLD manifest/schema freeze; HOLD validator implementation.

---

## 1. Executive decision

Phase 79V mechanically reviews the Phase 79U amendment against the canonical Phase 79N requirement/test/fixture/evidence/authorization registries, Phase 79P diagnostic taxonomy, and Phase 79G persistence contract.

The review confirms that Phase 79U resolves the main Phase 79T identity, lifecycle, result-history, digest, prerequisite, fixture and evidence-class findings at the conceptual level. It also identifies remaining specification defects that must be corrected before freeze:

1. Phase 79U shortens Phase 79P diagnostic identifiers to `Vxxx`, whereas the canonical diagnostic IDs are `RPS-MAN-Vxxx`.
2. Phase 79U refers to a canonicalization identifier for package serialization, but its exact JSON number grammar and byte-level test vectors remain incomplete.
3. The result correction model does not fully define how a terminal result may be superseded while preserving the single-authoritative-successor invariant.
4. Results package completeness needs an explicit policy for required tests with multiple attempts and terminal non-execution statuses.
5. Phase 79U does not yet give a complete canonical registry crosswalk for every test/fixture/evidence/authorization reference.
6. Plan governance transitions and results-package lifecycle transitions need explicit transition tables, not only state descriptions.
7. Evidence-instance identity, storage locator redaction and result-reference cardinality need exact validation rules.

No code or validator is implemented by this phase. No test vectors have been executed. The vectors below are specifications and expected relationships only; digest outputs that depend on the final schema remain intentionally uncomputed.

### Gate decision

| Gate | Decision |
|---|---|
| Phase 79U documentation consistency | PARTIALLY ACCEPTED; amendments required |
| Canonical Phase 79N registry compatibility | PARTIALLY ACCEPTED; full mechanical crosswalk required |
| Phase 79P diagnostic taxonomy compatibility | HOLD until canonical code spelling and predicates are pinned |
| Package canonicalization vectors | DESIGNED; exact schema/digest vectors pending |
| Manifest/schema freeze | HOLD |
| Validator implementation | HOLD |
| Phase 79G persistence-core work | Independent; governed by its own implementation and environment authorization gates |

## 2. Source revisions and audit method

| Source | Pinned revision |
|---|---|
| Phase 79G | `1555f63498fbb861a3b02f9674fb524328109f8a` |
| Phase 79N | `c425a51bdf931fc3aef536497b6d9994bc4922e7` |
| Phase 79P | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` |
| Phase 79U | `594438736b7fe4586fa0718589f7047dc62a38c3` |

Method:
1. Fetched the exact Phase 79U, 79N, 79P and 79G files from the named branch.
2. Compared canonical requirement and test-case tables in 79N against 79U's grammar and examples.
3. Compared fixture and evidence class namespaces and the 79N authorization-class registry against 79U's package model.
4. Compared every Phase 79U diagnostic-code family with the exact Phase 79P taxonomy.
5. Compared the Phase 79U six-table boundary with the Phase 79G six-table contract.
6. Designed static test-vector specifications. No vector code, manifest, fixture bytes or digest file was created.

This is a documentation-level audit. It is not a source-code audit, schema introspection, environment preflight or runtime verification.

## 3. Canonical Phase 79N registry audit

### 3.1 Requirement registry

The following exact canonical requirement IDs are registered in Phase 79N:

| Domain | Canonical requirement IDs |
|---|---|
| CAN | `RPS-CAN-001` through `RPS-CAN-006` |
| SCH | `RPS-SCH-001` through `RPS-SCH-006` |
| JOB | `RPS-JOB-001` through `RPS-JOB-006` |
| LSE | `RPS-LSE-001` through `RPS-LSE-006` |
| TXN | `RPS-TXN-001` through `RPS-TXN-009` |
| EVT | `RPS-EVT-001` through `RPS-EVT-004` |
| ART | `RPS-ART-001` through `RPS-ART-004` |
| DUR | `RPS-DUR-001` through `RPS-DUR-003` |
| ISO | `RPS-ISO-001` through `RPS-ISO-004` |
| INT | `RPS-INT-001` |

The ranges above are exact contiguous ranges from the 79N requirement registry. Phase 79U may use short domain/range notation in explanatory prose, but serialized references must always use full IDs.

### 3.2 Canonical test-case registry

Phase 79N defines the following canonical test-case IDs:

| Domain | Canonical test-case IDs |
|---|---|
| CAN | `RPS-TC-CAN-001` through `RPS-TC-CAN-008` |
| SCH | `RPS-TC-SCH-001` through `RPS-TC-SCH-006` |
| JOB | `RPS-TC-JOB-001` through `RPS-TC-JOB-006` |
| LSE | `RPS-TC-LSE-001` through `RPS-TC-LSE-006` |
| TXN | `RPS-TC-TXN-001` through `RPS-TC-TXN-010` |
| EVT | `RPS-TC-EVT-001` through `RPS-TC-EVT-003` |
| ART | `RPS-TC-ART-001` through `RPS-TC-ART-004` |
| DUR | `RPS-TC-DUR-001` through `RPS-TC-DUR-003` |
| ISO | `RPS-TC-ISO-001` through `RPS-TC-ISO-004` |
| INT | `RPS-TC-INT-001` |

Phase 79U correctly requires full canonical test IDs and removes execution status from immutable test definitions. Its eventual machine-readable plan must resolve each test ID against the exact pinned 79N revision; a syntactically valid but unregistered ID is invalid.

### 3.3 Fixture registry

Phase 79N registers fixture identifiers in these domains:
- CAN: `RPS-FX-CAN-001` through `RPS-FX-CAN-008`;
- SCH: `RPS-FX-SCH-001` through `RPS-FX-SCH-005`;
- JOB: `RPS-FX-JOB-001` through `RPS-FX-JOB-006`;
- LSE: `RPS-FX-LSE-001` through `RPS-FX-LSE-006`;
- TXN: `RPS-FX-TXN-001` through `RPS-FX-TXN-009`;
- EVT: `RPS-FX-EVT-001` through `RPS-FX-EVT-003`;
- ART: `RPS-FX-ART-001` through `RPS-FX-ART-004`;
- DUR: `RPS-FX-DUR-001` through `RPS-FX-DUR-003`;
- ISO: `RPS-FX-ISO-001` through `RPS-FX-ISO-004`;
- INT: `RPS-FX-INT-001`.

Phase 79U uses the correct fixture namespace and its examples are within the registered domains. The notation `RPS-FX-XXX-001–006` is a range shorthand only; each fixture must appear as a complete individual ID in a serialized package.

### 3.4 Evidence and authorization registries

Phase 79N defines evidence-class IDs:
- `RPS-EV-CAN-001`;
- `RPS-EV-SCH-001`;
- `RPS-EV-JOB-001`;
- `RPS-EV-LSE-001`;
- `RPS-EV-TXN-001`;
- `RPS-EV-EVT-001`;
- `RPS-EV-ART-001`;
- `RPS-EV-DUR-001`;
- `RPS-EV-ISO-001`;
- `RPS-EV-INT-001`.

The registered authorization classes include:
- `RPS-AUTH-READ-001`;
- `RPS-AUTH-ENV-001`;
- `RPS-AUTH-DB-001`;
- `RPS-AUTH-FS-001`;
- `RPS-AUTH-CRASH-001`;
- `RPS-AUTH-CLEAN-001`;
- `RPS-AUTH-SRC-001`;
- `RPS-AUTH-EXEC-001`.

An evidence-class or authorization-class ID is a registry reference only. It is not an evidence instance, proof of a grant, or proof that the named operation has occurred.

### 3.5 Registry closure rule

Before freeze, a machine-readable registry crosswalk must enumerate every requirement, test, fixture, evidence-class and authorization-class ID used by the plan, with:
- full canonical ID;
- namespace/domain;
- exact registry revision and digest;
- semantic record type;
- reference target, if applicable;
- whether the record is in-scope, deferred, or not used.

The validator must reject:
- short IDs in primary fields;
- IDs with an unregistered suffix;
- valid IDs used in the wrong namespace;
- duplicate primary IDs within a namespace;
- a test-to-requirement mapping not supported by the plan;
- a fixture/evidence/authorization ID presented as another record type.

## 4. Phase 79P diagnostic taxonomy audit

### 4.1 Canonical diagnostic identifiers

Phase 79P's canonical diagnostic IDs are not bare `Vxxx` strings. They are the full identifiers:

`RPS-MAN-V001` through `RPS-MAN-V706` for the specific entries defined in Phase 79P.

The suffix is the stable numeric rule code. The `RPS-MAN-` prefix is part of the canonical serialized diagnostic identifier. Phase 79U's abbreviated table is acceptable as explanatory shorthand only; it is not sufficient for a machine-readable validator contract.

### 4.2 Predicate preservation table

| Canonical diagnostic ID | Predicate that must remain unchanged | Phase 79U disposition |
|---|---|---|
| `RPS-MAN-V401` | Fixture reference has no declared version | Preserve |
| `RPS-MAN-V402` | FROZEN fixture has missing or malformed digest | Preserve |
| `RPS-MAN-V403` | NOT_CREATED fixture claims reviewed digest/byte evidence | Preserve |
| `RPS-MAN-V404` | Test lacks mandatory evidence specification | Preserve |
| `RPS-MAN-V405` | Evidence reference has no schema/class definition | Preserve |
| `RPS-MAN-V406` | PASS result lacks mandatory evidence pointer | Preserve |
| `RPS-MAN-V407` | Result references fixture digest different from frozen plan | Preserve |
| `RPS-MAN-V408` | Evidence schema permits secrets, raw prompts or prohibited payload | Preserve |
| `RPS-MAN-V601` | Environment capability is UNKNOWN | Preserve |
| `RPS-MAN-V602` | Environment profile claims capability without evidence reference | Preserve |
| `RPS-MAN-V603` | Write-capable test has no authorization class reference | Preserve |
| `RPS-MAN-V604` | External authorization missing, expired, revoked or unverifiable | Preserve |
| `RPS-MAN-V605` | Requested operation exceeds granted scope/resource limits | Preserve |
| `RPS-MAN-V606` | Disposable root absent, ambiguous or overlaps protected paths | Preserve |
| `RPS-MAN-V607` | Cleanup/crash injection requested without separate authorization | Preserve |
| `RPS-MAN-V608` | Manifest self-assertion treated as authorization proof | Preserve |
| `RPS-MAN-V701` | Contract or registry revision unavailable | Preserve |
| `RPS-MAN-V702` | Frozen manifest package digest mismatch | Preserve |
| `RPS-MAN-V703` | Frozen package modified without new revision | Preserve |
| `RPS-MAN-V704` | Validator report omits validator-rule revision | Preserve |
| `RPS-MAN-V705` | Execution result references a different manifest digest | Preserve |
| `RPS-MAN-V706` | Provenance chain has inconsistent/missing supersession reference | Preserve |

The remaining Phase 79P ranges `RPS-MAN-V001–V006`, `RPS-MAN-V101–V107`, `RPS-MAN-V201–V208`, `RPS-MAN-V301–V309`, and `RPS-MAN-V501–V506` also remain unchanged. The complete Phase 79P table is normative; this document does not reproduce or renumber every entry.

### 4.3 Applicability is not predicate mutation

A future validator may attach package-kind applicability and a detail discriminator to a diagnostic. These are additional structured attributes and must not change the predicate, severity, stage, or disposition assigned by Phase 79P.

For V701:
- `REVISION_NOT_RETRIEVABLE` means the pinned revision cannot be retrieved; static outcome is INCOMPLETE.
- `REVISION_MISMATCH` means the retrieved revision contradicts the pin; static outcome is REJECTED.

For V702:
- recomputation of the package's own digest fails.

For V705:
- the EXECUTION_RESULTS package's bound plan digest differs from the pinned TEST_PLAN digest.

V702 and V705 are distinct and must produce distinct diagnostics.

## 5. Phase 79G storage-boundary compatibility

Phase 79U retains exactly the six Phase 79G persistence tables:
1. `schema_migrations`;
2. `replay_jobs`;
3. `replay_partitions`;
4. `replay_attempts`;
5. `replay_outputs`;
6. `replay_outbox`.

The following remain outside the Phase 79G first slice:
- `replay_releases`;
- scheduler/worker/dispatch tables;
- multiple-partition expansion;
- lease renewal/release;
- outbox dispatch/delivery state;
- garbage collection;
- backup/restore automation;
- distributed lock coordination.

The manifest package model in Phase 79U is a specification artifact and does not add tables to the persistence database. Package/result history must not be implemented by silently extending the six-table replay store. Any later manifest artifact persistence design requires a separate architecture decision.

## 6. Phase 79U finding register

### F-79V-01 — Canonical diagnostic identifier prefix omitted

**Severity:** HIGH  
**Evidence:** Phase 79P serializes diagnostic IDs as `RPS-MAN-Vxxx`; Phase 79U tables and narrative use `Vxxx`.  
**Impact:** A machine validator may emit unstable or noncanonical diagnostic IDs.  
**Resolution:** Use full `RPS-MAN-Vxxx` identifiers in all schema fields, fixtures, reports and APIs. Bare `Vxxx` is permitted only as a documented display suffix.  
**Closure evidence:** Exact canonical ID list and tests rejecting bare suffix in serialized records.

### F-79V-02 — JSON number grammar remains underspecified

**Severity:** HIGH  
**Evidence:** 79U says reject unsupported numeric forms and identity-bearing numbers use schema-defined integer/string/boolean types, but does not define parser acceptance for JSON exponent notation, negative zero, integer bounds or decimal forms in non-identity fields.  
**Impact:** Different runtimes may parse and reserialize semantically similar numeric values into different byte sequences.  
**Resolution:** Before freeze, define allowed JSON number token grammar per field. For identity-bearing fields use bounded integers only. For all other numeric fields either prohibit floating point and represent decimal quantities as canonical decimal strings, or define exact decimal lexical preservation. Explicitly reject negative zero if numeric normalization would collapse it.  
**Closure evidence:** Parser token vectors, integer boundary vectors and exact expected bytes.

### F-79V-03 — Terminal correction successor semantics conflict with single-successor rule

**Severity:** HIGH  
**Evidence:** 79U Section 8.3 permits a correction to a terminal result by appending a CORRECTION record, while also stating a predecessor may have at most one authoritative successor. It does not specify whether a correction supersedes the terminal record or a previous terminalization record, nor how the correction chain is represented.  
**Impact:** Multiple corrections can create competing heads or ambiguous audit history.  
**Resolution:** Make all result records immutable events. A terminal result may be superseded only by one CORRECTION successor with mandatory correction authority, reason, evidence and explicit supersedes pointer. A correction may itself be superseded only by another correction that points to the immediately preceding authoritative correction. The chain is linear; every prior node has at most one successor; the latest chain head is authoritative. No correction can reopen an attempt.  
**Closure evidence:** Transition graph and vectors for valid one-correction, repeated correction, branching, cycle, cross-attempt and missing-authority cases.

### F-79V-04 — Required-test aggregation across attempts is incomplete

**Severity:** HIGH  
**Evidence:** 79U says COMPLETE requires each required test to have a terminal authoritative outcome or permitted terminal non-execution status, but does not define how many attempts are required or which terminal non-execution states are permitted by plan.  
**Impact:** A package could become COMPLETE after a single BLOCKED or SKIPPED_AUTHORIZATION result where the plan intended the test to execute, or after one failed attempt when retry policy requires more.  
**Resolution:** TEST_PLAN must declare per-test attempt policy: minimum/maximum attempts, retryable terminal outcomes, and allowed terminal non-execution statuses. COMPLETE requires each test to satisfy its declared policy. BLOCKED/SKIPPED_AUTHORIZATION/NOT_RUN may satisfy completion only when explicitly allowed by the plan and accompanied by a reason/evidence record. Default policy is one attempt and no terminal non-execution waiver.  
**Closure evidence:** Table-driven aggregation vectors covering zero, one, multiple, retryable and non-execution outcomes.

### F-79V-05 — Plan and results lifecycle transitions need explicit transition tables

**Severity:** MEDIUM  
**Evidence:** 79U lists lifecycle values and some semantics but not all permitted/forbidden transitions or authority ownership.  
**Impact:** Independent implementations may permit REVIEWED -> DRAFT, FROZEN -> DRAFT, or INVALIDATED -> OPEN inconsistently.  
**Resolution:** Define explicit transition tables. Plan: DRAFT -> REVIEWED or REJECTED; REVIEWED -> DRAFT (new revision only), FROZEN or REJECTED; FROZEN -> SUPERSEDED only; SUPERSEDED and REJECTED terminal. Results: OPEN -> COMPLETE, STOPPED or INVALIDATED; COMPLETE/STOPPED -> SUPERSEDED only; INVALIDATED -> terminal; SUPERSEDED terminal. Any post-freeze change creates a new package ID/revision and explicit supersession.  
**Closure evidence:** Transition table, actor/authority mapping and invalid-transition vectors.

### F-79V-06 — Registry crosswalk lacks an explicit completeness assertion

**Severity:** MEDIUM  
**Evidence:** 79U requires full IDs from Phase 79N but does not enumerate a canonical registry coverage manifest for each package record.  
**Impact:** A valid ID may exist but be omitted from coverage; a test may be declared without its requirement mapping or fixture/evidence bindings.  
**Resolution:** Freeze requires a complete registry crosswalk with exact full IDs, semantic type, domain, registry digest and in-scope/deferred disposition. Every in-scope requirement maps to one or more tests; every test maps to one or more in-scope requirements; every fixture/evidence reference resolves to its registered class and package instance as applicable.  
**Closure evidence:** Mechanically generated coverage report and negative dangling/wrong-domain vectors.

### F-79V-07 — Evidence-instance cardinality and storage locator rules incomplete

**Severity:** MEDIUM  
**Evidence:** 79U says each evidence instance binds to exactly one class and at least one result/test reference, but it does not specify whether one evidence instance may be shared across multiple result records or how a locator is safely represented.  
**Impact:** Shared evidence could blur provenance, and absolute paths or host-specific locators could leak private environment details.  
**Resolution:** Default to one evidence instance per producing result record. Sharing is allowed only by explicit immutable references and a declared shared-evidence policy in the class definition. Store opaque relative artifact keys, not absolute host paths. Enforce uniqueness of evidence_instance_id, immutable digest/length, and exact class/test/result binding.  
**Closure evidence:** Cardinality matrix and tests for duplicate IDs, wrong class, cross-session binding, absolute-path rejection and digest mismatch.

### F-79V-08 — Registry revision and digest semantics need to be exact

**Severity:** HIGH  
**Evidence:** 79U says pin registry revision and digest but does not specify whether digest is a Git blob SHA, commit SHA, or content digest of a canonical registry artifact.  
**Impact:** Different implementations may resolve different registries while claiming the same pin.  
**Resolution:** Store both immutable repository commit SHA and exact registry file Git blob SHA; optionally also store a canonical content SHA-256 if the registry is exported outside Git. Validation must fetch exact path at exact commit and verify file blob identity. Branch names are provenance labels only, not trust anchors.  
**Closure evidence:** Pinned registry identity example and mismatch/unavailable vectors.

### F-79V-09 — Timestamp representation and ordering remain underspecified

**Severity:** MEDIUM  
**Evidence:** 79U uses created_at, recorded_at and supersession timestamps without exact timestamp grammar, precision or clock-source policy.  
**Impact:** Lexical sorting, offset conversion or precision truncation could change deterministic package bytes and result ordering.  
**Resolution:** Define timestamps as RFC 3339 UTC strings with literal `Z`, fixed precision (recommend six fractional digits), no leap-second representation unless explicitly supported. Timestamps are descriptive; result_sequence remains authoritative. Reject offset-bearing or naive timestamps in canonical package fields.  
**Closure evidence:** Equivalent-time, invalid-offset, precision and ordering vectors.

### F-79V-10 — Phase 79U canonical package digest vector set not concrete enough

**Severity:** HIGH  
**Evidence:** 79U lists vector categories but provides no stable vector IDs, input bytes, expected canonical bytes, expected reject reason or digest output.  
**Impact:** Implementations cannot be compared independently.  
**Resolution:** This phase defines a vector catalogue in Section 7. Exact package-level digest outputs remain pending the frozen schema/envelope. Pure canonical JSON vectors can be fixed now; package digest vectors must be generated after schema freeze and independently reviewed.  
**Closure evidence:** Versioned vector file, deterministic expected outputs and independent implementation comparison.

## 7. Canonical validation vector catalogue

These are proposed specification vector IDs. They are not fixture IDs from Phase 79N and do not replace the registry's fixture namespace. No vector bytes or expected digests are claimed to have been generated.

### 7.1 Pure JSON canonicalization vectors

| Vector ID | Input/condition | Expected outcome |
|---|---|---|
| `RPS-VEC-CAN-001` | Object keys supplied in reverse lexical order | ACCEPT; canonical output sorts keys lexically |
| `RPS-VEC-CAN-002` | Nested object keys supplied in different orders | ACCEPT; identical canonical bytes |
| `RPS-VEC-CAN-003` | UTF-8 non-ASCII scalar values | ACCEPT; strict UTF-8 output, no Unicode normalization |
| `RPS-VEC-CAN-004` | Escaped newline, tab and quote | ACCEPT; exact JSON escaping profile |
| `RPS-VEC-CAN-005` | Optional field absent | ACCEPT if schema permits absence; differs from explicit null |
| `RPS-VEC-CAN-006` | Optional field explicitly null | ACCEPT only if nullable; canonical null token retained |
| `RPS-VEC-CAN-007` | Duplicate top-level key | REJECT: RPS-MAN-V003 |
| `RPS-VEC-CAN-008` | Duplicate nested key | REJECT: RPS-MAN-V003 |
| `RPS-VEC-CAN-009` | NaN, Infinity or -Infinity token | REJECT: RPS-MAN-V005 |
| `RPS-VEC-CAN-010` | Boolean supplied where integer required | REJECT: RPS-MAN-V102 or field-specific type diagnostic |
| `RPS-VEC-CAN-011` | Integer below/above declared bounds | REJECT: field-bound diagnostic under pinned rule |
| `RPS-VEC-CAN-012` | Exponent/decimal/negative-zero token | HOLD until F-79V-02 grammar is frozen |
| `RPS-VEC-CAN-013` | Invalid UTF-8 byte sequence | REJECT: RPS-MAN-V002 |
| `RPS-VEC-CAN-014` | Unknown field under strict schema | REJECT: RPS-MAN-V105 |

### 7.2 Package identity and digest vectors

| Vector ID | Mutation | Expected outcome |
|---|---|---|
| `RPS-VEC-DIG-001` | Same TEST_PLAN reconstructed with reordered input keys | Same canonical bytes and digest |
| `RPS-VEC-DIG-002` | Change package_id | Digest changes |
| `RPS-VEC-DIG-003` | Change package_revision | Digest changes |
| `RPS-VEC-DIG-004` | Change created_at | Digest changes |
| `RPS-VEC-DIG-005` | Change pinned contract revision/digest | Digest changes |
| `RPS-VEC-DIG-006` | Change one requirement/test/fixture/evidence reference | Digest changes |
| `RPS-VEC-DIG-007` | Change only package_digest to recomputed correct value | Digest preimage unchanged; package validates |
| `RPS-VEC-DIG-008` | Change package_digest to wrong value | REJECT: RPS-MAN-V702 |
| `RPS-VEC-DIG-009` | Change nested field without new frozen revision | REJECT: RPS-MAN-V703 |
| `RPS-VEC-DIG-010` | Bind results to different plan digest | REJECT: RPS-MAN-V705 |
| `RPS-VEC-DIG-011` | Same bytes but TEST_PLAN vs EXECUTION_RESULTS kind | Different canonical package bytes/digest |
| `RPS-VEC-DIG-012` | Include legacy manifest_id as independent field | REJECT: RPS-MAN-V105 |

Concrete digest literals are deliberately not supplied until the package schema, field types, timestamp grammar and number grammar are frozen. Invented hashes would create false evidence.

### 7.3 Registry and identifier vectors

| Vector ID | Condition | Expected outcome |
|---|---|---|
| `RPS-VEC-ID-001` | Registered full requirement ID | ACCEPT |
| `RPS-VEC-ID-002` | Registered full test-case ID | ACCEPT |
| `RPS-VEC-ID-003` | Registered fixture ID in fixture field | ACCEPT |
| `RPS-VEC-ID-004` | Registered evidence-class ID in evidence_class_id | ACCEPT |
| `RPS-VEC-ID-005` | Registered authorization-class ID in authorization_class_id | ACCEPT structurally; grant remains NOT_ASSESSED |
| `RPS-VEC-ID-006` | Bare short ID such as CAN-001 | REJECT: RPS-MAN-V206 |
| `RPS-VEC-ID-007` | Syntactically valid but unregistered ID | REJECT: RPS-MAN-V204 |
| `RPS-VEC-ID-008` | Fixture ID supplied as requirement ID | REJECT: RPS-MAN-V203 |
| `RPS-VEC-ID-009` | Duplicate canonical primary ID in namespace | REJECT: RPS-MAN-V202 |
| `RPS-VEC-ID-010` | Registry file unavailable at pinned commit | INCOMPLETE: RPS-MAN-V701 |
| `RPS-VEC-ID-011` | Registry file retrievable but blob differs from pin | REJECT: RPS-MAN-V701 |

### 7.4 Lifecycle and results-history vectors

| Vector ID | Condition | Expected outcome |
|---|---|---|
| `RPS-VEC-LC-001` | DRAFT -> REVIEWED | ACCEPT |
| `RPS-VEC-LC-002` | REVIEWED -> FROZEN after review gate | ACCEPT |
| `RPS-VEC-LC-003` | FROZEN -> DRAFT in same package identity | REJECT |
| `RPS-VEC-LC-004` | FROZEN -> SUPERSEDED with explicit successor | ACCEPT |
| `RPS-VEC-LC-005` | Plan lifecycle claims AUTHORIZED | REJECT: RPS-MAN-V103 |
| `RPS-VEC-LC-006` | OPEN results package contains RUNNING head | ACCEPT |
| `RPS-VEC-LC-007` | COMPLETE results package has RUNNING head | REJECT |
| `RPS-VEC-LC-008` | STOPPED package has unresolved RUNNING head | REJECT |
| `RPS-VEC-LC-009` | INVALIDATED package changed back to OPEN | REJECT |
| `RPS-VEC-LC-010` | Duplicate result_sequence | REJECT |
| `RPS-VEC-LC-011` | Result chain cycle | REJECT |
| `RPS-VEC-LC-012` | Two successors branch from one result | REJECT |
| `RPS-VEC-LC-013` | Cross-test/session/attempt supersession | REJECT |
| `RPS-VEC-LC-014` | RUNNING -> PASS with mandatory evidence | ACCEPT if evidence class requires it |
| `RPS-VEC-LC-015` | PASS -> correction without authority/reason | REJECT |
| `RPS-VEC-LC-016` | BLOCKED satisfies required test without plan waiver | REJECT |
| `RPS-VEC-LC-017` | Required test has zero attempts in COMPLETE package | REJECT |
| `RPS-VEC-LC-018` | Attempt exceeds declared maximum | REJECT |

### 7.5 Authorization and environment vectors

| Vector ID | Condition | Expected outcome |
|---|---|---|
| `RPS-VEC-AUTH-001` | Authorization class ID exists but no external grant | Static ACCEPTED; eligibility NOT_ASSESSED/INELIGIBLE |
| `RPS-VEC-AUTH-002` | Package self-asserts ELIGIBLE | REJECT: RPS-MAN-V608 |
| `RPS-VEC-AUTH-003` | External grant references different package digest | Eligibility INELIGIBLE |
| `RPS-VEC-AUTH-004` | External grant scope omits requested write operation | Eligibility INELIGIBLE: RPS-MAN-V605 |
| `RPS-VEC-AUTH-005` | Grant expired | Eligibility INELIGIBLE: RPS-MAN-V604 |
| `RPS-VEC-AUTH-006` | Environment capability declared but not observed | Static report UNKNOWN/NOT_ASSESSED; no fabricated observation |
| `RPS-VEC-AUTH-007` | Disposable root missing or overlaps protected repository | Eligibility INELIGIBLE: RPS-MAN-V606 |
| `RPS-VEC-AUTH-008` | Cleanup requested without separate grant | Eligibility INELIGIBLE: RPS-MAN-V607 |

## 8. Lifecycle transition tables required for the next amendment

These tables are proposed closure requirements for Phase 79W; they do not silently amend Phase 79U.

### 8.1 TEST_PLAN governance lifecycle

| Current state | Requested next state | Decision |
|---|---|---|
| DRAFT | REVIEWED | Allowed after review record |
| DRAFT | REJECTED | Allowed with rejection record |
| REVIEWED | FROZEN | Allowed after immutable digest and review evidence |
| REVIEWED | REJECTED | Allowed with rejection record |
| REVIEWED | DRAFT | New package revision only; old package retained |
| FROZEN | SUPERSEDED | Allowed with explicit successor package ID/digest |
| FROZEN | DRAFT/REVIEWED/REJECTED | Forbidden in-place |
| SUPERSEDED | Any state | Forbidden |
| REJECTED | Any state | Forbidden; new package ID required |

A lifecycle transition record is external governance evidence, not an editable field update inside frozen bytes. The frozen package records its lifecycle at freeze time; later supersession is represented by a separate append-only governance record or successor package relation.

### 8.2 EXECUTION_RESULTS lifecycle

| Current state | Requested next state | Decision |
|---|---|---|
| OPEN | COMPLETE | Allowed only after complete aggregation gate |
| OPEN | STOPPED | Allowed after all RUNNING attempts terminalized |
| OPEN | INVALIDATED | Allowed with integrity/safety finding |
| COMPLETE | SUPERSEDED | Allowed with explicit successor |
| STOPPED | SUPERSEDED | Allowed with explicit successor |
| INVALIDATED | Any state | Forbidden; successor is a new package |
| SUPERSEDED | Any state | Forbidden |

### 8.3 Attempt/result transition graph

The next amendment must distinguish:
- attempt identity;
- immutable result event;
- current authoritative result head;
- correction authority;
- attempt retry policy;
- package aggregation.

A correction does not reopen the attempt or authorize a new attempt. A new attempt uses the next attempt number under the same declared test/session policy.

## 9. Vector artifact schema proposal

Each future vector record should contain:
- `vector_id` (Phase 79V vector namespace; not a Phase 79N registry ID);
- `vector_version`;
- `subject` (JSON_CANONICALIZATION, PACKAGE_DIGEST, REGISTRY, LIFECYCLE, RESULTS, AUTHORIZATION, TAXONOMY);
- `input_representation` (UTF8_BYTES or STRUCTURED_FIXTURE);
- `input_bytes_base64` or a frozen fixture reference;
- `expected_outcome`;
- `expected_canonical_bytes_base64` when applicable;
- `expected_digest_hex` only after independently computed and reviewed;
- `expected_diagnostic_ids` using full `RPS-MAN-Vxxx` IDs;
- `expected_static_axis`;
- `expected_readiness_axis`;
- `expected_eligibility_axis`;
- `rationale`;
- `source_contract_revision`;
- `review_status`.

No vector should include secrets, real user data, live provider output, absolute host paths or production credentials.

## 10. Required amendments before freeze

Phase 79W must resolve:
1. Canonical diagnostic ID prefix in every schema and report.
2. Exact JSON number grammar and timestamp representation.
3. Linear correction/supersession chain semantics.
4. Per-test retry and non-execution policy required for COMPLETE.
5. Explicit plan/results lifecycle transition authority and records.
6. Full registry crosswalk and completeness assertions.
7. Evidence instance cardinality and safe locator representation.
8. Exact registry commit/blob/content digest pinning.
9. Concrete pure canonical JSON expected-byte vectors.
10. Package digest vectors after the package schema is frozen.
11. Taxonomy regression vectors for all 79P codes, not only V401–V408/V701–V706.
12. Independent review of the six-table boundary and separation from manifest artifact storage.

## 11. Protected boundaries and deferred scope

Phase 79V does not change the Phase 79G six-table contract, T1–T8 transaction semantics, the Phase 79N canonical registry, or Phase 79P diagnostic predicates.

It does not authorize or perform:
- repository source or test changes;
- local worktree inspection or preflight;
- environment probes;
- manifest/fixture/harness creation;
- database or artifact-root creation;
- capability-test execution or fault injection;
- replay jobs, datasets or live trace ingestion;
- provider calls, shadow sessions, pilots, benchmarks or experiments.

Preserve the existing database/experiment ledger, checkpoint manager/schema, C1 and provider-agnostic interfaces, fixed FourConditionRunner and A/B/C/D semantics, budget guard, OpenAI-specific executor/aggregator/frozen pilot configuration, and all unrelated or untracked/ignored content.

The primary RAS research question remains adaptive runtime selection and switching among execution architectures. Replay persistence and manifest validation remain supporting evaluation infrastructure.

## 12. Phase conclusion and next step

Phase 79V confirms that the Phase 79U amendment is directionally consistent with the Phase 79N registry and Phase 79G six-table boundary, but it is not yet freeze-ready. The most important remaining corrections concern canonical diagnostic IDs, exact canonical JSON number/timestamp rules, result correction chains, per-test retry aggregation, explicit lifecycle transitions, and complete registry/evidence crosswalks.

**Decision:** GO for a further documentation amendment. HOLD manifest/schema freeze. HOLD validator implementation.

**Next phase:** Phase 79W — Replay Persistence Manifest Contract Final Amendment: Diagnostic Identity, Lifecycle Transition and Result Aggregation Closure. Phase 79W should resolve the findings above and produce a freeze-candidate specification. It must still not declare the schema frozen without independent review and a separate explicit freeze decision.

**Execution statement:** Documentation only. No source files, tests, validators, manifests, fixtures, harnesses, databases, artifact roots or runtime evidence were created. No tests, probes, provider calls, replay jobs, shadow sessions, pilots, benchmarks or experiments were executed.
