# Phase 79U — Replay Persistence Manifest Contract Amendment: Identity, Lifecycle, Digest and Results Semantics

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent:** Phase 79T — Manifest Amendment Consistency Audit and Freeze-Readiness Decision  
**Normative foundations:** Phases 79G, 79N, 79O, 79P, 79R and 79S  
**Status:** Contract amendment candidate; documentation review only; NOT FROZEN  
**Decision:** GO for review of this amendment; HOLD manifest/schema freeze and validator implementation until independent review and explicit freeze decision.

---

## 1. Purpose and authority

Phase 79U resolves the contract-level ambiguities recorded in Phase 79T findings F-79T-01 through F-79T-11. It defines a single interpretation for package identity, plan governance, external eligibility, results history, package aggregation, digest calculation, diagnostics, prerequisites, fixtures, evidence instances and six-table schema expectations.

This document amends the *manifest contract only*. It does not change the Phase 79G replay-persistence storage contract, six-table inventory, transaction recipes T1–T8, Phase 79N identifier assignments, or Phase 79P diagnostic code meanings.

This amendment is a candidate specification. It is not a frozen schema, a generated manifest, an executable authorization, or evidence that a validator or persistence engine exists.

## 2. Amendment summary

| Phase 79T finding | Phase 79U disposition |
|---|---|
| F-79T-01 Duplicate package identity | One canonical `package_id` for every package kind |
| F-79T-02 Self-authorizing plan lifecycle | Governance-only plan lifecycle; authority is external |
| F-79T-03 Undefined result-package aggregation | Deterministic aggregation and transition rules |
| F-79T-04 Append-only history conflicts with RUNNING | Immutable result-event records and successor links |
| F-79T-05 Ambiguous digest preimage | Versioned package canonicalization and exact SHA-256 preimage |
| F-79T-06 Diagnostic-code semantic drift | Preserve Phase 79P predicates and add detail discriminators only |
| F-79T-07 Result ordering and identity gaps | Explicit sequence, attempt and chain invariants |
| F-79T-08 Static validator conflates external state | Separate static validity, observed capability and eligibility |
| F-79T-09 Unspecified schema values | Six exact table names; unknown implementation values remain unresolved |
| F-79T-10 Frozen vs executable fixture semantics | Governance freeze separated from derived execution readiness |
| F-79T-11 Evidence class vs instance | Separate registry class and package evidence-instance identity |

## 3. Package model and canonical identity

### 3.1 Package kinds

Exactly two package kinds are defined:
- `TEST_PLAN`: immutable specification of requirements, tests, fixtures, evidence expectations, prerequisites, resource limits and execution ordering.
- `EXECUTION_RESULTS`: append-only record of execution attempts and their evidence, bound to exactly one frozen TEST_PLAN revision.

A package has exactly one canonical `package_id`. The identifier is package-local and immutable. It is not reused across package revisions or package kinds.

### 3.2 Common package envelope

The common envelope contains:
- `package_kind`;
- `package_schema_version`;
- `package_id`;
- `package_revision`;
- `created_at`;
- `canonicalization_id`;
- `package_digest`;
- `supersedes_package_id` (nullable);
- `supersedes_package_digest` (nullable).

No package-kind-specific field may introduce a second independently writable package identity. The prior `manifest_id` and `results_package_id` fields are removed as primary fields. If a user interface displays “manifest ID” or “results package ID”, those labels are derived aliases of `package_id` and are not serialized.

### 3.3 TEST_PLAN binding

A TEST_PLAN uses the common envelope. It additionally pins:
- the Phase 79G contract revision and digest;
- the Phase 79N registry revision and digest;
- the Phase 79P diagnostic taxonomy revision;
- the validator-rule revision expected to evaluate it;
- the declared requirement/test/fixture/evidence-class sets;
- the typed prerequisite graph;
- the environment expectations and resource ceilings.

The plan does not contain a field that grants permission to execute.

### 3.4 EXECUTION_RESULTS binding

An EXECUTION_RESULTS package uses the common envelope and adds:
- `bound_plan_package_id`;
- `bound_plan_package_digest`;
- `execution_session_id`;
- `result_records`.

The pair (`bound_plan_package_id`, `bound_plan_package_digest`) must exactly identify one FROZEN TEST_PLAN package revision. A result package cannot bind by display alias, short ID, mutable branch name, or “latest” lookup. The plan package digest is checked against the frozen plan bytes before result validation.

A results package may be superseded by a later results package, but the successor must identify the exact predecessor package ID and digest. It must not rewrite or replace prior result records.

## 4. Canonicalization and package digest

### 4.1 Canonicalization identifier

The package-level canonicalization identifier is:

`ras-replay-package-json-v1`

It is distinct from the Phase 79G request identity canonicalization identifier `ras-replay-json-v1` and from the migration checksum rule (exact committed SQL file bytes). These three digest domains must not be conflated.

### 4.2 Digest preimage

For either package kind:
1. Parse the input under strict JSON rules; reject duplicate keys at every object depth.
2. Validate UTF-8 decoding strictly. No replacement decoding is allowed.
3. Construct the package object with exactly the schema-defined fields.
4. Remove only the top-level `package_digest` field from the object used as the digest preimage.
5. Serialize with lexically sorted object keys, compact separators, UTF-8 output, and no insignificant whitespace.
6. Preserve Unicode code points exactly; do not apply implicit NFC/NFD normalization.
7. Reject NaN, positive/negative infinity, and unsupported numeric forms. Identity-bearing values use schema-defined integer/string/boolean types; booleans are not integers.
8. Compute SHA-256 over the exact resulting UTF-8 bytes.

The digest is the lowercase 64-character hexadecimal encoding of SHA-256. No other field is excluded. No path, timestamp, field, or nested object may be silently normalized or omitted.

### 4.3 Digest validation

- Missing or malformed digest is a schema/structure diagnostic.
- A digest that does not equal the recomputed digest is V702.
- A frozen package whose content changes without a new package revision is V703.
- A result package bound to a different TEST_PLAN digest is V705.
- V702 and V705 are distinct predicates and must never be merged.
- A validator report must identify the canonicalization ID and rule revision used.

Constant-time digest comparison may be used as implementation hardening, but it is not a semantic acceptance condition and must not be presented as a cross-platform behavior guarantee.

### 4.4 Canonical vector requirements

Before schema freeze, test vectors must cover:
- sorted nested keys and stable reconstruction;
- UTF-8 and non-ASCII code points;
- escaped control characters;
- explicit null versus absent optional field;
- integer boundaries and bool/int distinction;
- duplicate keys at root and nested levels;
- unsupported numeric values;
- mutation of each field other than package_digest;
- package-kind differences;
- stable digest across independent process reconstruction.

The vectors are required specification artifacts, not claimed to exist or have been executed.

## 5. TEST_PLAN governance lifecycle and execution readiness

### 5.1 Governance lifecycle

The only plan lifecycle values are:
- `DRAFT`: editable working document; not frozen.
- `REVIEWED`: reviewed but not frozen; edits create a new draft revision.
- `FROZEN`: immutable package bytes and digest for this plan revision.
- `SUPERSEDED`: a later plan package explicitly supersedes this revision.
- `REJECTED`: rejected by documented review decision.

The values `AUTHORIZATION_PENDING` and `AUTHORIZED` are removed. No lifecycle value grants or implies execution authority.

### 5.2 Derived execution readiness

Execution readiness is a derived static property:
- `READY`: all plan-level executable prerequisites are structurally complete and all required fixture/evidence specifications are frozen and digest-pinned.
- `NOT_READY`: one or more required plan-level conditions remain unresolved.

Execution readiness is not an authorization decision. A FROZEN plan may be NOT_READY, for example when it is frozen as a documentation baseline while fixture bytes remain uncreated. A plan cannot be READY while a required fixture is NOT_CREATED, DRAFT, missing a digest, or missing byte length.

### 5.3 External eligibility

Eligibility is evaluated by an external trusted controller and has its own status:
- `ELIGIBLE`;
- `INELIGIBLE`;
- `NOT_ASSESSED`;
- `EXPIRED`.

The controller decision must bind to:
- exact package ID and digest;
- exact operation classes;
- exact disposable root and, where applicable, database path;
- resource ceilings and stop conditions;
- authorizing principal/authority;
- grant issue and expiry times;
- cleanup permission as a separate capability;
- crash/fault injection permission as a separate capability.

A plan cannot author, modify, or mint this decision. Static package validation cannot return ELIGIBLE.

## 6. Fixture lifecycle and executable-plan rules

Fixture lifecycle values:
- `NOT_CREATED`;
- `DRAFT`;
- `FROZEN`;
- `SUPERSEDED`.

A fixture in FROZEN state must have:
- canonical fixture ID from Phase 79N;
- fixture version;
- exact byte length;
- SHA-256 digest of exact fixture bytes;
- media/schema description;
- provenance and creation method;
- privacy classification and content-policy validation;
- immutable storage reference.

A TEST_PLAN can be governance-FROZEN while referencing NOT_CREATED or DRAFT fixtures only when its derived execution readiness is NOT_READY. An executable-ready plan requires every fixture required by its in-scope test cases to be FROZEN and digest-pinned.

The plan validator must not fabricate fixture bytes, digests, provenance, or evidence. A fixture digest is not a proof that its referenced bytes remain accessible; byte availability and integrity are runtime evidence.

## 7. Requirement and test definitions

### 7.1 Registry identity

All requirement, test, fixture, evidence-class and authorization-class primary references use full canonical IDs from the exact pinned Phase 79N registry revision.

Canonical forms:
- requirement: `RPS-<DOMAIN>-<NNN>`;
- test case: `RPS-TC-<DOMAIN>-<NNN>`;
- fixture: `RPS-FX-<DOMAIN>-<NNN>`;
- evidence class: `RPS-EV-<DOMAIN>-<NNN>`;
- authorization class: `RPS-AUTH-<CLASS>-<NNN>`.

Short IDs are presentation aliases only and are rejected as primary serialized identifiers. The registry revision must be pinned by immutable revision and digest, not a mutable branch reference.

### 7.2 Immutable test definition

A TEST_PLAN test definition contains:
- canonical test-case ID;
- one or more in-scope requirement IDs;
- test layer (PURE, SQLITE, FILESYSTEM, CROSS_RESOURCE);
- assertion specification;
- expected outcomes and negative cases;
- fixture references and expected fixture digests where frozen;
- evidence-class requirements;
- typed prerequisite references;
- bounded resource and time expectations;
- stop conditions.

Execution status, timestamps, session IDs, attempt numbers, observed values and result evidence do not belong in the immutable test definition.

## 8. EXECUTION_RESULTS append-only result history

### 8.1 Immutable result record

Every result record is immutable once appended. It contains:
- `result_id`;
- `result_sequence`;
- `test_case_id`;
- `execution_session_id`;
- `attempt_number`;
- `result_status`;
- `recorded_at`;
- `test_definition_digest`;
- `fixture_digest_bindings`;
- `evidence_instance_refs`;
- `supersedes_result_id` (nullable);
- `record_kind` (ATTEMPT_START, ATTEMPT_TERMINAL, CORRECTION, INVALIDATION);
- `reason_code` where required.

An update is never performed in place. A transition is represented by appending a new immutable record that explicitly supersedes the prior record.

### 8.2 Result status values

Result statuses:
- `NOT_RUN`;
- `BLOCKED`;
- `SKIPPED_AUTHORIZATION`;
- `RUNNING`;
- `PASS`;
- `FAIL`;
- `INCONCLUSIVE`;
- `INVALIDATED`.

The first three are terminal non-execution statuses. RUNNING is non-terminal. PASS, FAIL, INCONCLUSIVE and INVALIDATED are terminal attempt outcomes.

### 8.3 Permitted transition graph

For one test/session/attempt identity:
- a new attempt begins with one RUNNING record;
- RUNNING may be followed by exactly one terminal successor: PASS, FAIL, INCONCLUSIVE or INVALIDATED;
- terminal result records are immutable;
- a correction to a terminal outcome is a new CORRECTION record with explicit authority/reason and a link to the prior terminal record; it does not erase the prior record;
- a terminal non-execution status cannot transition into RUNNING. A later attempt requires a new attempt_number and explicit attempt-start record.

A chain must be acyclic. Each successor has exactly one predecessor. A predecessor may have at most one authoritative successor in the same attempt chain. No supersession link may cross test-case ID, session ID or attempt number. Branching, cycles, duplicate terminalization and dangling references are rejected.

### 8.4 Sequence and attempt identity

- `result_sequence` is a positive package-local integer and strictly increases in append order.
- Sequence values are contiguous from 1 within a package. If a writer reserves a sequence and aborts before durable append, that reservation is not part of the package and does not create a gap.
- `result_id` is unique within the results package.
- (`test_case_id`, `execution_session_id`, `attempt_number`, `record_kind`) obeys the transition constraints above; duplicate starts and duplicate terminal outcomes are rejected.
- `attempt_number` begins at 1 and strictly increases per (test_case_id, execution_session_id). It is not reused after FAIL, INCONCLUSIVE or INVALIDATED.
- Append order is the authoritative sequence order; wall-clock timestamps are descriptive and cannot reorder records.

### 8.5 Latest result and authoritative head

For a given test/session/attempt, the authoritative state is the unique valid chain head. For a test case across attempts in a session, the latest attempt number is the current attempt. The results package must not silently collapse or discard earlier attempts.

If two records claim the same sequence, if the chain branches, or if multiple heads exist for one attempt, the package is invalid. The validator must not guess which head is correct.

## 9. Results package lifecycle aggregation

Results package lifecycle values:
- `OPEN`;
- `COMPLETE`;
- `STOPPED`;
- `INVALIDATED`;
- `SUPERSEDED`.

Aggregation is deterministic and evaluated from the immutable result history and pinned TEST_PLAN.

### 9.1 OPEN

OPEN permits appended result records, including RUNNING. It is the only lifecycle in which new attempts may be started, subject to external eligibility at execution time.

### 9.2 COMPLETE

COMPLETE is valid only if:
- every required test case in the bound plan has a terminal authoritative outcome or an explicitly permitted terminal non-execution status;
- no attempt remains RUNNING;
- every PASS has its mandatory evidence;
- all result records bind to the exact plan/test-definition/fixture digests;
- no required test or evidence is missing;
- no integrity, isolation or provenance violation exists.

COMPLETE does not mean all tests passed. The per-test result statuses preserve PASS/FAIL/INCONCLUSIVE/BLOCKED/etc. A summary may report counts, but may not rewrite statuses.

### 9.3 STOPPED

STOPPED prevents any new attempt from being appended. Every RUNNING attempt must first be terminalized by appending an INCONCLUSIVE or INVALIDATED record with a reason. STOPPED cannot coexist with an unresolved RUNNING head. A stopped package may be incomplete and must report remaining required tests.

### 9.4 INVALIDATED

INVALIDATED is terminal and dominates COMPLETE or STOPPED when a package integrity, isolation, provenance or authorization-scope violation is established. It cannot be cleared by changing the package lifecycle field. A new results package must be created if a corrected execution record is needed; the invalidated package remains immutable.

### 9.5 SUPERSEDED

SUPERSEDED requires an explicit successor results package ID and digest. Supersession does not delete or rewrite this package. A successor may contain additional attempts or corrected records, but it must preserve references to the prior package and explain the supersession reason.

## 10. Evidence classes and evidence instances

### 10.1 Evidence class

`evidence_class_id` references the Phase 79N registry using `RPS-EV-<DOMAIN>-<NNN>`. It describes the required evidence type and schema. It does not identify a file or prove evidence exists.

### 10.2 Evidence instance

Each actual evidence object has a package-local `evidence_instance_id`, unique within the package, and:
- evidence_class_id;
- exact byte length;
- SHA-256 digest of exact bytes;
- media type/schema version;
- producing test/result reference;
- redacted storage locator;
- creation timestamp;
- privacy and retention classification.

An evidence instance must bind to exactly one registered evidence class and at least one result/test reference permitted by that class. The same content digest may be referenced more than once only through explicit separate instance references; class IDs cannot be used as instance IDs.

Evidence must not contain secrets, raw prompts, credentials, unnecessary personal data or prohibited provider payload. The validator checks schema and declared privacy policy; actual byte inspection is a separate controlled operation.

## 11. Prerequisite graph and status ownership

Prerequisite nodes are typed:
- TEST_CASE;
- FIXTURE;
- AUTHORIZATION;
- ENVIRONMENT_CAPABILITY;
- MANIFEST_GATE.

The graph must be acyclic and deterministically topologically ordered. Each node has a stable identity and declared dependency edges.

| Node type | Static validator may check | External owner |
|---|---|---|
| TEST_CASE | Canonical ID, references, declared ordering | Test runner reports execution outcome |
| FIXTURE | Registry identity, declared version/status/digest shape | Artifact verifier confirms byte availability/integrity |
| AUTHORIZATION | Registered authorization class and reference shape | Trusted authorization controller validates grant/scope/expiry |
| ENVIRONMENT_CAPABILITY | Expected capability declaration and evidence-reference shape | Environment probe supplies observed capability evidence |
| MANIFEST_GATE | Internal package structure and declared gate dependencies | Reviewer/controller supplies review or approval decision |

Static validation outcomes and eligibility outcomes are separate axes. Static validation cannot turn an environment expectation into a verified observation or a declared authorization class into a grant.

## 12. Six-table schema expectations

The Phase 79G storage contract remains exactly these six tables:
1. `schema_migrations`;
2. `replay_jobs`;
3. `replay_partitions`;
4. `replay_attempts`;
5. `replay_outputs`;
6. `replay_outbox`.

No `replay_releases` table, scheduler table, dispatch table, lease-renewal table or multi-partition extension is added by this amendment.

Schema expectation records distinguish:
- `CONTRACT_FIXED`: exact table/field/constraint behavior expressly required by Phase 79G;
- `IMPLEMENTATION_CHOICE`: value chosen by an implementation and recorded for comparison;
- `UNRESOLVED`: not specified by the current contract and therefore not invented.

For unspecified SQL declared types, defaults, CHECK expressions, index names or other implementation details, the manifest records UNRESOLVED/TBD until the implementation choice is reviewed. A documentation DRAFT may contain unresolved fields. An executable-ready frozen plan may not claim those fields as verified or omit required comparisons. The validator must compare only normative fixed facts and explicitly frozen implementation choices.

## 13. Diagnostic taxonomy preservation

Phase 79P diagnostic codes retain their exact predicates. This amendment clarifies package applicability and deterministic detail discriminators; it does not redefine code meanings.

| Code | Preserved predicate | Package applicability |
|---|---|---|
| V401 | Fixture reference has no declared version | TEST_PLAN |
| V402 | FROZEN fixture has missing or malformed digest | TEST_PLAN |
| V403 | NOT_CREATED fixture claims reviewed digest/byte evidence | TEST_PLAN |
| V404 | Test lacks mandatory evidence specification | TEST_PLAN |
| V405 | Evidence reference has no schema/class definition | TEST_PLAN |
| V406 | PASS result lacks mandatory evidence pointer | EXECUTION_RESULTS |
| V407 | Result fixture digest differs from frozen plan | EXECUTION_RESULTS |
| V408 | Evidence schema permits secrets/raw prompts/prohibited payload | TEST_PLAN schema; BOTH when validating actual evidence payload |
| V701 | Contract or registry revision unavailable | BOTH |
| V702 | Frozen package digest mismatch | BOTH |
| V703 | Frozen package modified without new revision | BOTH |
| V704 | Validator report omits validator-rule revision | BOTH |
| V705 | Execution result references a different plan/manifest digest | EXECUTION_RESULTS |
| V706 | Provenance/supersession chain inconsistent or missing | BOTH |

V701 detail discriminators:
- `REVISION_NOT_RETRIEVABLE`: required immutable revision cannot be fetched; overall static result is INCOMPLETE, not a claim that the revision contradicts itself.
- `REVISION_MISMATCH`: a supplied, retrievable revision differs from the exact pinned revision; overall static result is REJECTED.

V702 applies to the digest of the package being validated. V705 applies to the binding between an EXECUTION_RESULTS package and its TEST_PLAN. These are never interchangeable.

Other Phase 79P V001–V006, V101–V107, V201–V208, V301–V309, V501–V506 and V601–V608 retain their exact predicates and severity/disposition unless a future versioned taxonomy amendment explicitly changes them.

## 14. Static validation, execution eligibility and observed evidence

Three separate determinations exist:

1. **Static package validity:** Is the package structurally and semantically valid against its pinned schema, contract, registry and validator rules?
2. **Execution readiness:** Does the plan contain all required frozen fixtures, evidence specifications, test mappings, resource bounds and prerequisite declarations?
3. **External eligibility:** Has an independent trusted authority granted this exact package the required operation scope, environment, disposable root, resources and time window?

An optional fourth record set contains **observed environment evidence**, collected by separately authorized probes. Static validation cannot assert that a live environment has a capability merely because the plan declares it.

The following combinations are valid:
- static ACCEPTED + execution readiness NOT_READY;
- static ACCEPTED + eligibility NOT_ASSESSED;
- static ACCEPTED + eligibility INELIGIBLE;
- static INCOMPLETE because a pinned registry cannot be retrieved;
- static REJECTED because a supplied revision or package digest contradicts the pin.

No status implies another. In particular, static ACCEPTED never implies authorization, and authorization never repairs an invalid package.

## 15. Deterministic validation and reporting

A validator implementation based on this amendment must:
- parse strictly and reject duplicate keys;
- validate the package envelope and canonical digest;
- resolve full canonical IDs against the pinned Phase 79N registry;
- validate exact package-kind separation;
- validate requirement/test/fixture/evidence references;
- validate plan governance lifecycle and derived readiness;
- validate result append-only chain, sequence, attempts and package aggregation;
- validate the prerequisite DAG without asserting external state;
- preserve Phase 79P diagnostic predicates and deterministic ordering;
- report static validity separately from execution readiness and external eligibility.

Diagnostics contain stable codes, severity, stage, subject ID, field path, non-sensitive message template, expected rule, disposition and related canonical IDs. Diagnostics must not include secrets, raw prompts, provider outputs, absolute host paths or raw evidence bytes.

## 16. Versioning and migration

This is a contract amendment candidate to the Phase 79S draft. It must receive an explicit revision identifier and digest when committed. It does not silently mutate frozen prior packages.

A future frozen schema must:
- identify the exact schema version;
- pin the exact contract, registry and diagnostic taxonomy revisions;
- define compatibility/migration from Phase 79S draft fields;
- reject duplicate identity fields rather than selecting one heuristically;
- preserve prior result and evidence records;
- provide deterministic validation vectors and expected diagnostics.

No automatic migration or rewriting of historical manifests is authorized by this document.

## 17. Deferred scope and protected boundaries

Deferred by the Phase 79G contract: lease renewal/release, multiple partitions, scheduler/workers, outbox dispatch, release registry, garbage collection, backup/restore, distributed locks, cloud/network filesystems, performance benchmarks, live trace replay, shadow operation, provider calls, pilots and adaptive RAS experiments.

All future implementation remains additive under the dedicated replay namespace. Preserve:
- existing persistence database and experiment ledger;
- checkpoint manager and schema;
- C1 executor and provider-agnostic interfaces;
- fixed FourConditionRunner and A/B/C/D semantics;
- shared budget guard and token accounting;
- OpenAI-specific executor, aggregator and frozen OpenAI pilot configuration/artifacts;
- unrelated source, tests, configs, artifacts, research, and all untracked/ignored files.

No existing file may be overwritten or cleaned as part of this amendment.

## 18. Finding closure matrix

| Finding | Resolution in this amendment | Closure status |
|---|---|---|
| F-79T-01 | Sections 3.1–3.4 | Resolved in draft; review required |
| F-79T-02 | Section 5 | Resolved in draft; review required |
| F-79T-03 | Section 9 | Resolved in draft; review required |
| F-79T-04 | Section 8 | Resolved in draft; review required |
| F-79T-05 | Section 4 | Resolved in draft; vectors still required |
| F-79T-06 | Section 13 | Resolved in draft; taxonomy regression vectors required |
| F-79T-07 | Section 8.3–8.5 | Resolved in draft; chain tests still required |
| F-79T-08 | Sections 5.3, 11, 14 | Resolved in draft; ownership tests still required |
| F-79T-09 | Section 12 | Resolved in draft; implementation mapping pending |
| F-79T-10 | Section 6 | Resolved in draft; fixture/readiness vectors required |
| F-79T-11 | Section 10 | Resolved in draft; evidence binding vectors required |

“Resolved in draft” means a normative textual proposal exists. It does not mean the requirement has been empirically verified or the schema is frozen.

## 19. Freeze-readiness gates

Manifest/schema freeze remains HOLD until all of the following are completed:
1. Independent review accepts the single package identity and binding model.
2. Canonicalization byte vectors are authored and independently checked.
3. Result chain and lifecycle transition tables are approved.
4. Phase 79P diagnostic regression vectors are authored and checked.
5. Canonical Phase 79N IDs and all fixture/evidence class references are mechanically reconciled.
6. Six-table schema expectations are mapped to the eventual additive implementation without fabricated SQL values.
7. Fixture/evidence class and instance identity rules are approved.
8. Static validation, execution readiness, external eligibility and observed environment evidence remain separate in the final schema.
9. A versioned schema specification and migration statement are reviewed.
10. A separate explicit freeze decision is recorded.

Validator implementation remains HOLD until the freeze gate is met. The replay-persistence core may proceed independently under Phase 79G and the user's implementation authorization, in an isolated workspace and with synthetic-only tests.

## 20. Phase conclusion and next step

Phase 79U provides a complete amendment candidate for the 11 Phase 79T contract findings. It defines a canonical package identity, external-only authority, governance lifecycle, derived readiness, immutable append-only result history, deterministic aggregation, exact digest preimage, Phase 79P code preservation, prerequisite ownership, six-table schema expectation semantics, and distinct evidence classes/instances.

**Decision:** GO for independent documentation review and mechanical consistency audit. HOLD manifest/schema freeze. HOLD validator implementation. GO for separately scoped Phase 79G replay-persistence implementation in an isolated workspace.

**No implementation or execution is claimed in this phase.** No validator, manifest instance, fixture, harness, database, artifact root, source code or test file was created or executed.

**Next phase:** Phase 79V — Replay Persistence Manifest Amendment Mechanical Consistency Audit and Canonical Validation Vector Design. It will check every Phase 79N ID reference, diagnostic predicate, lifecycle transition, package digest rule and six-table assertion against this amendment, then prepare deterministic validation vectors. It will not freeze the schema by itself.
