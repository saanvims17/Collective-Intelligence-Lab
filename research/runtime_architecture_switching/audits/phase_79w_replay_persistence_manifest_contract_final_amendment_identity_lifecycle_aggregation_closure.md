# Phase 79W — Replay Persistence Manifest Contract Final Amendment: Identity, Lifecycle and Aggregation Closure

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent:** Phase 79V — Replay Persistence Manifest Amendment Consistency Audit and Canonical Validation Vector Design  
**Normative baseline:** Phases 79G, 79N and 79P  
**Amended draft:** Phase 79U  
**Status:** Final amendment candidate; independent review required  
**Decision:** GO for independent documentation review; HOLD manifest/schema freeze; HOLD validator implementation.

---

## 1. Executive decision

Phase 79W resolves the ten specification findings recorded in Phase 79V. It supplies normative amendment text for:

1. Canonical diagnostic identifier spelling and unchanged Phase 79P predicates.
2. Strict package JSON number and string serialization rules.
3. Fixed timestamp grammar and ordering semantics.
4. Linear append-only result correction and supersession chains.
5. Per-test attempt, retry and terminal non-execution policies.
6. Explicit TEST_PLAN and EXECUTION_RESULTS lifecycle transitions.
7. Complete registry crosswalk and referential closure.
8. Evidence-instance cardinality, locator safety and digest binding.
9. Exact immutable contract/registry/taxonomy revision identity.
10. A versioned canonical validation-vector specification and freeze gates.

This is a documentation amendment. It does not create a validator, package instance, fixture, harness or evidence artifact. It does not freeze the schema. Independent review, concrete canonical byte vectors and a separate freeze decision remain required.

### Gate decision

| Gate | Decision |
|---|---|
| Phase 79V findings F-79V-01 through F-79V-10 | Resolved in this amendment draft |
| Phase 79N registry compatibility | Normative closure rules defined; mechanical export/reconciliation pending |
| Phase 79P diagnostic compatibility | Full canonical ID spelling and predicate preservation defined |
| Canonical package JSON profile | Specified; independent byte-vector review pending |
| Result chain and aggregation semantics | Specified; independent review pending |
| Manifest/schema freeze | HOLD |
| Validator implementation | HOLD |
| Phase 79G persistence core | Separate authorized workstream; this document does not alter its scope |

## 2. Authority, precedence and source revisions

### 2.1 Normative precedence

For the replay-persistence vertical slice:
1. Phase 79G remains authoritative for the six-table persistence contract, T1–T8, transaction boundaries, lease/fencing semantics, artifact publication and deferred scope.
2. Phase 79N remains authoritative for canonical requirement, test-case, fixture, evidence-class and authorization-class identifiers and their meanings.
3. Phase 79P remains authoritative for diagnostic IDs, predicates, severity, stage and disposition.
4. Phase 79W amends the Phase 79U manifest-package model only where it explicitly adds precision without contradicting 79G, 79N or 79P.
5. Phase 79U remains the prior amendment draft; conflicting text is superseded by this amendment only after independent acceptance and a separately recorded schema-version decision.

No document in this chain authorizes changing the primary RAS research question or the protected execution components.

### 2.2 Pinned audit inputs

| Document | Exact file blob SHA used |
|---|---|
| Phase 79G | `1555f63498fbb861a3b02f9674fb524328109f8a` |
| Phase 79N | `c425a51bdf931fc3aef536497b6d9994bc4922e7` |
| Phase 79P | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` |
| Phase 79U | `594438736b7fe4586fa0718589f7047dc62a38c3` |
| Phase 79V | `b9c81e26301ab383ebc18d616f7e8f9abfc630e9` |

A Git blob SHA identifies the exact file content. For reproducible provenance, a frozen package must also pin the repository commit SHA containing that blob and the exact repository-relative path. A branch name is descriptive provenance only; it is never an immutable trust anchor.

## 3. Canonical package identity and immutable envelope

### 3.1 Package kinds

Exactly two package kinds exist:
- `TEST_PLAN`;
- `EXECUTION_RESULTS`.

A package has one canonical `package_id`. There is no independently writable `manifest_id` or `results_package_id`. User-interface labels may display derived aliases, but serialized data contains only the canonical identity.

### 3.2 Common envelope

The common envelope contains the schema-defined fields:
- `package_kind`;
- `package_schema_version`;
- `package_id`;
- `package_revision`;
- `created_at`;
- `canonicalization_id`;
- `package_digest`;
- `supersedes_package_id` (nullable);
- `supersedes_package_digest` (nullable).

The package ID is a stable identifier for one immutable package lineage. Each immutable revision has a positive package_revision. A package revision is never edited in place. A new revision is a new immutable package object and explicitly identifies the predecessor package ID and digest where it supersedes one.

The pair `(package_id, package_revision)` is unique within the package lineage. The pair `(package_id, package_digest)` identifies exact immutable bytes. A package digest is never used as a substitute for the package ID.

### 3.3 TEST_PLAN binding

A TEST_PLAN pins:
- exact Phase 79G contract path, repository commit SHA and Git blob SHA;
- exact Phase 79N registry path, repository commit SHA and Git blob SHA;
- exact Phase 79P taxonomy path, repository commit SHA and Git blob SHA;
- validator-rule revision expected to evaluate the plan;
- requirement, test, fixture and evidence-class registry crosswalks;
- per-test attempt policies;
- typed prerequisite DAG;
- expected environment capabilities;
- resource ceilings and stop conditions;
- package lifecycle-at-publication metadata, if included in the selected schema version.

The plan contains no authority-granting field. No lifecycle value, package field or digest grants permission to execute.

### 3.4 EXECUTION_RESULTS binding

An EXECUTION_RESULTS package pins:
- `bound_plan_package_id`;
- `bound_plan_package_revision`;
- `bound_plan_package_digest`;
- `execution_session_id`;
- immutable result event records;
- evidence-instance references;
- result-package lifecycle-at-publication metadata, if included in the selected schema version.

The three-part plan binding must identify one exact FROZEN TEST_PLAN revision and digest. Branch names, display aliases, “latest” pointers and mutable paths are not valid substitutes.

## 4. Canonical package JSON profile

### 4.1 Canonicalization identifier and digest domain

The package-level canonicalization identifier is:

`ras-replay-package-json-v1`

It is distinct from:
- Phase 79G request identity canonicalization: `ras-replay-json-v1`;
- migration checksum: SHA-256 over exact committed SQL file bytes;
- artifact digest: SHA-256 over exact published artifact bytes.

These digest domains must never be conflated.

### 4.2 Input boundary

The package parser must:
1. Accept only strict UTF-8 input; reject invalid sequences and replacement decoding.
2. Accept only one complete JSON document; reject trailing non-whitespace data.
3. Reject duplicate object keys at every nesting level before constructing a mapping.
4. Reject unpaired Unicode surrogate code points.
5. Reject non-finite numeric tokens and non-JSON constants.
6. Enforce the schema-defined maximum byte length, nesting depth, collection count and string length before unbounded processing.
7. Reject unknown fields under the selected strict schema version.
8. Avoid automatic repair, Unicode normalization, field coercion or silent default insertion.

### 4.3 Object and string serialization

Canonical serialization uses:
- UTF-8 output;
- lexically sorted object keys, compared by Unicode code-point sequence;
- no Unicode normalization;
- no insignificant whitespace;
- compact separators: comma between members/items and colon between key and value;
- JSON string escaping for quotation mark, reverse solidus and control characters;
- non-ASCII scalar values emitted directly as UTF-8, not converted to optional ASCII escape sequences;
- JSON literals exactly `true`, `false` and `null`;
- array element order preserved exactly as declared by the schema.

Object key sorting does not reorder arrays. Any array whose semantics are set-like must be sorted by its schema-defined canonical key before serialization; the schema must state this explicitly. The serializer must not infer set semantics.

### 4.4 Number grammar

To eliminate cross-runtime floating-point differences, package schema version 1 permits JSON numeric values only as bounded integers.

- Integer token grammar is the JSON integer grammar: optional leading minus, followed by zero or a non-zero digit and subsequent decimal digits.
- No leading plus sign.
- No leading zero on multi-digit integer tokens.
- No decimal point or exponent notation.
- No negative zero token.
- Numeric range is signed 64-bit: `-9223372036854775808` through `9223372036854775807`.
- Boolean values are not integer values and must pass boolean schema fields only.
- Decimal quantities, ratios or monetary values must be represented as schema-defined canonical decimal strings, not binary floating-point values.
- A field that requires a nonnegative integer or narrower bound must additionally enforce its field-level constraint.

Any decimal, exponent, negative-zero, out-of-range integer, NaN or infinity input is rejected. This is a package-schema rule, not a change to Phase 79G request identity semantics; the two serializers remain separately versioned.

### 4.5 Timestamp grammar

All package timestamps use a fixed UTC representation:
- RFC 3339 calendar date and time;
- literal `T` separator and literal `Z` UTC suffix;
- exactly six fractional-second digits;
- no offset other than `Z`;
- no naive/local timestamps;
- leap-second notation is rejected unless a later schema version explicitly adopts it.

Canonical shape:

`YYYY-MM-DDTHH:MM:SS.ffffffZ`

Timestamps are descriptive metadata. They do not determine result order, attempt order, supersession order or event order. Those are determined by explicit sequence and reference fields. A timestamp must not be rewritten to a different precision during canonicalization.

### 4.6 Package digest preimage

For either package kind:
1. Parse and validate the input under the selected strict schema.
2. Construct the exact schema-defined package object.
3. Remove only the top-level `package_digest` field from the digest preimage.
4. Preserve all other fields, including null values and package metadata.
5. Serialize using Sections 4.3–4.5.
6. Compute SHA-256 over the exact canonical UTF-8 bytes.
7. Encode the digest as exactly 64 lowercase hexadecimal characters.

No other field is omitted, normalized or rewritten. The digest is not computed over pretty-printed source bytes and is not computed over a parsed object that has silently coerced types.

### 4.7 Digest diagnostics

- malformed JSON/UTF-8/duplicate keys retain Phase 79P input diagnostics;
- unsupported number forms use `RPS-MAN-V005`;
- inability to canonicalize under the declared profile uses `RPS-MAN-V004`;
- a package's own digest mismatch uses `RPS-MAN-V702`;
- a frozen package modified without a new revision uses `RPS-MAN-V703`;
- an EXECUTION_RESULTS package bound to a different plan digest uses `RPS-MAN-V705`.

V702 and V705 are different predicates and must never be merged.

## 5. Canonical registry and provenance closure

### 5.1 Canonical ID classes

All primary references use full identifiers from the exact pinned Phase 79N registry:

| Class | Grammar |
|---|---|
| Requirement | `RPS-<DOMAIN>-<NNN>` |
| Test case | `RPS-TC-<DOMAIN>-<NNN>` |
| Fixture | `RPS-FX-<DOMAIN>-<NNN>` |
| Evidence class | `RPS-EV-<DOMAIN>-<NNN>` |
| Authorization class | `RPS-AUTH-<CLASS>-<NNN>` |

Short forms such as `CAN-001` or `TC-CAN-001` may appear in explanatory prose only. They are invalid primary serialized IDs.

### 5.2 Exact registry identity

Each pinned registry source records:
- repository full name;
- repository commit SHA;
- repository-relative file path;
- exact Git blob SHA;
- optional SHA-256 of the exact registry file bytes for export outside Git;
- registry schema/revision identifier.

The commit SHA plus path plus blob SHA identifies the source revision. The optional content SHA-256 supports exported copies. A branch name alone is insufficient.

If the exact revision cannot be retrieved, emit `RPS-MAN-V701` with detail `REVISION_NOT_RETRIEVABLE` and static outcome INCOMPLETE. If it is retrievable but contradicts the pin, emit `RPS-MAN-V701` with detail `REVISION_MISMATCH` and static outcome REJECTED.

### 5.3 Complete registry crosswalk

The TEST_PLAN includes one crosswalk record per referenced ID, with:
- full canonical ID;
- registry record class;
- domain;
- exact pinned registry revision identity;
- semantic description or registry assertion digest;
- disposition: IN_SCOPE, DEFERRED_BY_CONTRACT or NOT_USED;
- relevant reference relationships.

The validator enforces:
1. Every IN_SCOPE requirement maps to at least one registered test.
2. Every test maps to at least one IN_SCOPE requirement.
3. Every test ID is registered and belongs to its declared primary domain.
4. Every fixture reference resolves to a registered fixture class and a package-local fixture version record.
5. Every evidence class reference resolves to a registered evidence class.
6. Every authorization class reference resolves to a registered authorization class; this is structural validation only and does not establish a grant.
7. No primary ID is duplicated within its namespace.
8. No ID is used in a field of the wrong semantic class.
9. No dangling, cyclic, ambiguous or cross-domain reference exists.
10. Every deferred requirement is explicitly marked DEFERRED_BY_CONTRACT and is not silently counted as an in-scope failure or promoted without a versioned amendment.

The complete canonical ID inventory remains the Phase 79N registry. This amendment does not mint or renumber IDs.

## 6. TEST_PLAN lifecycle, review and readiness

### 6.1 Governance lifecycle

The only TEST_PLAN lifecycle states are:
- `DRAFT`;
- `REVIEWED`;
- `FROZEN`;
- `SUPERSEDED`;
- `REJECTED`.

A lifecycle state never grants execution authority.

| Current | Requested next | Rule |
|---|---|---|
| DRAFT | REVIEWED | Allowed with a review record identifying exact package ID, revision and digest |
| DRAFT | REJECTED | Allowed with a rejection record and rationale |
| REVIEWED | FROZEN | Allowed only after freeze gates and immutable digest verification |
| REVIEWED | REJECTED | Allowed with a rejection record |
| REVIEWED | DRAFT | Requires a new immutable package revision; old reviewed package remains retained |
| FROZEN | SUPERSEDED | Allowed only through an external append-only supersession record and explicit successor |
| FROZEN | DRAFT/REVIEWED/REJECTED | Forbidden in place |
| SUPERSEDED | Any | Forbidden; terminal |
| REJECTED | Any | Forbidden; terminal |

The frozen package bytes are never edited to change their historical lifecycle. Later supersession is recorded in a separate append-only governance record or successor package relation. A lifecycle display is a derived view of that record.

### 6.2 Review and freeze record

A review record identifies:
- package ID, revision and digest reviewed;
- reviewer identity/authority class;
- review outcome;
- exact findings and disposition;
- review timestamp in canonical format;
- required follow-up or explicit acceptance.

A freeze record identifies the exact reviewed package bytes, resulting digest, freeze authority and timestamp. The manifest cannot self-assert that a review or freeze approval occurred.

### 6.3 Derived execution readiness

Execution readiness is separate from lifecycle:
- `READY`;
- `NOT_READY`.

A FROZEN plan may remain NOT_READY. READY requires:
- all in-scope requirements and tests mapped;
- all required fixture bytes frozen, accessible and digest-pinned;
- all required evidence specifications defined;
- all per-test attempt policies present;
- prerequisite DAG valid;
- all required schema expectation fields resolved or explicitly classified as non-normative;
- resource ceilings and stop conditions present;
- no unresolved fatal/high static acceptance defect.

Readiness is a derived validator outcome, not a writable field that can override failed checks.

### 6.4 External eligibility

External eligibility is a separate axis:
- `ELIGIBLE`;
- `INELIGIBLE`;
- `NOT_ASSESSED`;
- `EXPIRED`.

A trusted external controller evaluates the exact package ID/revision/digest, operation scope, disposable root, environment, resource/time limits, grant authority, expiry, crash permission and cleanup permission. Static validation cannot return ELIGIBLE. A registered authorization class is not an authorization grant.

## 7. Per-test attempt, retry and non-execution policy

### 7.1 Required policy fields

Every TEST_PLAN test definition declares an immutable attempt policy:
- `minimum_attempts` (positive integer);
- `maximum_attempts` (integer greater than or equal to minimum);
- `retryable_terminal_statuses` (subset of terminal attempt outcomes);
- `allowed_terminal_nonexecution_statuses` (subset of NOT_RUN, BLOCKED, SKIPPED_AUTHORIZATION);
- `retry_requires_authorization_check` (boolean; true for write-capable tests);
- `stop_on_first_failure` (boolean);
- `required_evidence_classes` (canonical Phase 79N evidence-class IDs).

Default policy:
- minimum_attempts = 1;
- maximum_attempts = 1;
- no retryable terminal status;
- no terminal non-execution waiver;
- stop_on_first_failure = false unless explicitly required by the test's safety class.

Any deviation is declared per test and reviewed before freeze. A test cannot inherit an unstated global retry policy.

### 7.2 Attempt semantics

An attempt is one execution instance of one test case in one execution session. Attempt numbers begin at 1 and increase by exactly one for each new attempt of that test/session. Attempt numbers are not reused.

An attempt begins with one RUNNING record. It terminates with exactly one of:
- PASS;
- FAIL;
- INCONCLUSIVE;
- INVALIDATED.

NOT_RUN, BLOCKED and SKIPPED_AUTHORIZATION are terminal non-execution outcomes for a test disposition; they are not attempt terminal states and do not imply an execution occurred.

A new attempt after a terminal outcome is permitted only if:
- the plan's maximum attempt count is not exceeded;
- the previous terminal status is declared retryable;
- required authorization is rechecked;
- the reason and predecessor result are explicit;
- no package or environment stop condition prohibits continuation.

### 7.3 Non-execution outcomes

A required test may be terminally recorded as NOT_RUN, BLOCKED or SKIPPED_AUTHORIZATION only if that exact status is listed in the test's `allowed_terminal_nonexecution_statuses`, with a non-sensitive reason code and evidence pointer when required.

The default allowlist is empty. A package cannot silently convert an unexecuted required test into completion by marking it BLOCKED or SKIPPED_AUTHORIZATION.

## 8. EXECUTION_RESULTS append-only event and correction model

### 8.1 Immutable result event

Every result event is immutable once appended. Its record includes:
- `result_id`;
- `result_sequence`;
- `test_case_id`;
- `execution_session_id`;
- `attempt_number` (nullable only for an authorized test-level non-execution disposition);
- `record_kind`;
- `result_status`;
- `recorded_at`;
- `test_definition_digest`;
- `fixture_digest_bindings`;
- `evidence_instance_refs`;
- `supersedes_result_id` (nullable);
- `reason_code` where required;
- `correction_authority_ref` where required.

No result event is updated or deleted in place.

### 8.2 Record kinds and statuses

Record kinds:
- `ATTEMPT_START`;
- `ATTEMPT_TERMINAL`;
- `TEST_DISPOSITION`;
- `CORRECTION`;
- `INVALIDATION`.

Attempt terminal statuses:
- `PASS`;
- `FAIL`;
- `INCONCLUSIVE`;
- `INVALIDATED`.

Test disposition statuses:
- `NOT_RUN`;
- `BLOCKED`;
- `SKIPPED_AUTHORIZATION`.

`RUNNING` is represented by an ATTEMPT_START event and is non-terminal. It is not a terminal status and cannot satisfy test completion.

### 8.3 Linear result chain

Within one test/session/attempt chain:
1. One ATTEMPT_START creates the attempt.
2. Exactly one ATTEMPT_TERMINAL event may succeed it.
3. The terminal event may be followed by at most one authoritative CORRECTION successor.
4. A correction may itself be followed by one correction successor, creating a linear chain.
5. Every successor references exactly the immediately preceding authoritative head.
6. Every predecessor has at most one successor in the same chain.
7. Cycles, branches, missing predecessors, duplicate heads and cross-test/session/attempt links are invalid.

A correction changes the adjudicated interpretation of the prior terminal result; it does not rewrite the original event or raw evidence, reopen the attempt, or create a new attempt. It must include:
- a registered correction reason code;
- explicit correction authority reference;
- evidence supporting the correction;
- the exact superseded result ID;
- a non-sensitive explanation.

The latest valid chain head is the authoritative adjudication. All predecessor events remain visible and immutable. A correction cannot erase evidence or change the original recorded observation.

### 8.4 New attempts and non-execution dispositions

A retry is a new attempt with the next attempt number and a new ATTEMPT_START. It is not a correction. A test-level non-execution disposition is a separate TEST_DISPOSITION event and cannot be used to supersede a real attempt's terminal result.

A test may have a non-execution disposition only when no attempt has started, unless the plan explicitly defines a separate partial-execution disposition policy. Phase 79W does not define such a policy; therefore any test with a started attempt must resolve that attempt before the package can aggregate the test as terminal.

### 8.5 Sequence and identity

- result_sequence is a positive package-local integer, contiguous from 1 in durable append order.
- An aborted pre-append sequence reservation is not part of the package and does not create a gap.
- result_id is unique within the package.
- attempt_number is positive and strictly increasing per test/session.
- recorded_at is descriptive; result_sequence defines append order.
- result chains cannot cross execution sessions or test definitions.
- a result's test_definition_digest and fixture digest bindings must match the exact frozen plan.

## 9. EXECUTION_RESULTS package lifecycle and aggregation

### 9.1 Lifecycle states

Results package lifecycle values:
- `OPEN`;
- `COMPLETE`;
- `STOPPED`;
- `INVALIDATED`;
- `SUPERSEDED`.

| Current | Requested next | Rule |
|---|---|---|
| OPEN | COMPLETE | Allowed only when every required test satisfies its frozen attempt policy and no attempt is RUNNING |
| OPEN | STOPPED | Allowed only after all started attempts are terminalized; remaining required tests are explicitly listed |
| OPEN | INVALIDATED | Allowed with a recorded integrity, isolation, provenance or authorization violation |
| COMPLETE | SUPERSEDED | Allowed with explicit successor package ID/digest and reason |
| STOPPED | SUPERSEDED | Allowed with explicit successor package ID/digest and reason |
| INVALIDATED | Any | Forbidden; terminal |
| SUPERSEDED | Any | Forbidden; terminal |

A package lifecycle transition is recorded in an append-only package-governance event. It does not mutate prior result records.

### 9.2 Deterministic per-test aggregation

For each required test:
1. Validate the immutable attempt policy.
2. Validate every attempt start/terminal chain.
3. Validate correction chain and identify its unique authoritative head.
4. Count attempts; ensure minimum/maximum constraints are respected.
5. Ensure all retries follow a declared retryable status and policy.
6. Ensure every PASS has all mandatory evidence.
7. Ensure all test/fixture/evidence references match the frozen plan.
8. If no attempt exists, accept a TEST_DISPOSITION only if its status is explicitly allowlisted.
9. Otherwise, a missing attempt or unresolved RUNNING state prevents completion.

A test is policy-complete only when it has:
- at least minimum_attempts valid attempts, with each attempt terminal; or
- an explicitly allowed terminal non-execution disposition and no started attempt.

A final FAIL or INCONCLUSIVE may satisfy attempt-policy completion when retry policy is exhausted or no retry is permitted. COMPLETE means the declared protocol has been completed, not that all tests passed.

### 9.3 Package COMPLETE conditions

A results package may become COMPLETE only if:
- every required in-scope test is policy-complete;
- no attempt is RUNNING;
- no required evidence is missing;
- every PASS has mandatory evidence;
- all results bind to exact plan, test-definition and fixture digests;
- every result chain is linear and unambiguous;
- all package-local sequence numbers are contiguous;
- no integrity, isolation, authorization-scope or provenance violation exists;
- all required package-level resource and stop-condition reporting is present.

BLOCKED, NOT_RUN or SKIPPED_AUTHORIZATION may satisfy completion only when explicitly allowlisted in the frozen plan and supported by required reason/evidence. They do not count as PASS.

### 9.4 STOPPED, INVALIDATED and SUPERSEDED

STOPPED is a deliberate terminal halt. All started attempts must be terminalized; unstarted required tests remain listed as incomplete. STOPPED is not COMPLETE.

INVALIDATED is terminal and records why the package cannot be treated as valid evidence. It cannot be cleared by editing status. A corrected execution requires a new results package with explicit provenance.

SUPERSEDED requires an exact successor package ID/revision/digest. It never deletes or rewrites the predecessor.

## 10. Evidence classes, instances and safe locators

### 10.1 Class versus instance

- `evidence_class_id` is one registered Phase 79N ID such as `RPS-EV-TXN-001`; it defines an evidence schema/type.
- `evidence_instance_id` is a unique package-local identifier for one actual evidence object.
- A class ID is never used as an instance ID.
- Every instance binds to exactly one evidence class.
- By default, one evidence instance is produced by and bound to one result event. Sharing across results is prohibited unless a future schema version defines an explicit shared-evidence policy.

### 10.2 Required instance metadata

An evidence instance records:
- evidence_instance_id;
- evidence_class_id;
- evidence schema version;
- exact byte length;
- SHA-256 digest of exact bytes;
- opaque relative artifact key;
- producing result ID;
- test-case ID;
- execution session ID;
- recorded timestamp;
- privacy/retention classification.

The instance identity and digest are immutable after append.

### 10.3 Locator safety

Evidence locators:
- are opaque relative keys under the approved artifact namespace;
- must not be absolute paths;
- must not contain parent traversal segments;
- must not contain drive letters, UNC prefixes, home-directory expansions or host-specific mount roots;
- must not resolve outside the approved disposable artifact root;
- must not encode secrets or personal information.

An evidence record never embeds raw evidence bytes in the manifest. The verifier checks exact byte length and SHA-256 against the object reached through the authorized relative key. A digest alone does not prove the object remains accessible.

### 10.4 Privacy

Evidence schemas must prohibit credentials, API keys, raw prompts, unnecessary personal data, raw provider responses and unrelated private payloads. Evidence should contain minimal synthetic state, IDs, hashes, status values and operation markers. Evidence validation must not leak sensitive values into diagnostics.

## 11. Prerequisite, environment and authorization status ownership

Prerequisite node types remain:
- TEST_CASE;
- FIXTURE;
- AUTHORIZATION;
- ENVIRONMENT_CAPABILITY;
- MANIFEST_GATE.

The graph is a directed acyclic graph with deterministic topological order. A node's declared status is not an observation.

| Concern | Static package validator | External owner |
|---|---|---|
| Test dependency | Validate IDs, edges and acyclicity | Runner records execution |
| Fixture | Validate registry ID, version/digest shape | Artifact verifier confirms exact bytes |
| Authorization | Validate class/reference shape | Trusted authority verifies grant, scope, expiry and revocation |
| Environment | Validate expected capability declaration | Separately authorized probe records observed capability |
| Review/freeze | Validate required record shape and references | Authorized reviewer/controller supplies decision |

Static validity, derived execution readiness, external eligibility and observed environment evidence remain four distinct outputs. No one axis may be inferred from another.

## 12. Phase 79P diagnostic identity and predicate preservation

### 12.1 Canonical diagnostic spelling

Every serialized diagnostic uses the full canonical ID:
- `RPS-MAN-V001` through `RPS-MAN-V006`;
- `RPS-MAN-V101` through `RPS-MAN-V107`;
- `RPS-MAN-V201` through `RPS-MAN-V208`;
- `RPS-MAN-V301` through `RPS-MAN-V309`;
- `RPS-MAN-V401` through `RPS-MAN-V408`;
- `RPS-MAN-V501` through `RPS-MAN-V506`;
- `RPS-MAN-V601` through `RPS-MAN-V608`;
- `RPS-MAN-V701` through `RPS-MAN-V706`.

The `RPS-MAN-` prefix is part of the identifier. Bare `Vxxx` is display shorthand only and is rejected in serialized diagnostic records.

### 12.2 Predicate preservation

Phase 79P remains authoritative for every code's exact predicate, severity and disposition. In particular:

| Diagnostic ID | Exact preserved predicate |
|---|---|
| RPS-MAN-V003 | Duplicate object key detected |
| RPS-MAN-V005 | Non-finite or unsupported identity-bearing numeric value |
| RPS-MAN-V006 | Manifest digest mismatch |
| RPS-MAN-V401 | Fixture reference has no declared version |
| RPS-MAN-V402 | FROZEN fixture has missing or malformed digest |
| RPS-MAN-V403 | NOT_CREATED fixture claims reviewed digest/byte evidence |
| RPS-MAN-V404 | Test lacks mandatory evidence specification |
| RPS-MAN-V405 | Evidence reference has no schema/class definition |
| RPS-MAN-V406 | PASS result lacks mandatory evidence pointer |
| RPS-MAN-V407 | Result references a fixture digest different from the frozen plan |
| RPS-MAN-V408 | Evidence schema permits secrets, raw prompts or prohibited payload content |
| RPS-MAN-V601 | Environment capability is UNKNOWN |
| RPS-MAN-V602 | Environment profile claims capability without evidence reference |
| RPS-MAN-V603 | Write-capable test has no authorization class reference |
| RPS-MAN-V604 | External authorization missing, expired, revoked or unverifiable |
| RPS-MAN-V605 | Requested operation exceeds granted scope/resource limits |
| RPS-MAN-V606 | Disposable root absent, ambiguous or overlaps protected repository paths |
| RPS-MAN-V607 | Cleanup or crash injection requested without explicit separate authorization |
| RPS-MAN-V608 | Manifest self-assertion is treated as authorization proof |
| RPS-MAN-V701 | Contract or registry revision unavailable |
| RPS-MAN-V702 | Frozen manifest package digest mismatch |
| RPS-MAN-V703 | Frozen package modified without new revision |
| RPS-MAN-V704 | Validator report omits validator-rule revision |
| RPS-MAN-V705 | Execution result references a different manifest digest |
| RPS-MAN-V706 | Provenance chain contains inconsistent or missing supersession reference |

All other Phase 79P predicates remain unchanged. This amendment adds detail discriminators and package applicability as structured attributes; it does not alter the base code's meaning, severity, stage or disposition.

### 12.3 V701, V702 and V705 distinctions

- V701 / `REVISION_NOT_RETRIEVABLE`: pinned immutable source cannot be retrieved; static result INCOMPLETE.
- V701 / `REVISION_MISMATCH`: retrieved immutable source contradicts the pin; static result REJECTED.
- V702: package's own digest does not match its canonical bytes.
- V705: EXECUTION_RESULTS package is bound to a different TEST_PLAN package digest.

These are separate predicates and require separate regression vectors.

## 13. Canonical validation-vector specification

### 13.1 Vector identity

Phase 79V proposed vector IDs. Phase 79W retains the proposed namespace as a design convention:
- `RPS-VEC-CAN-NNN`;
- `RPS-VEC-DIG-NNN`;
- `RPS-VEC-ID-NNN`;
- `RPS-VEC-LC-NNN`;
- `RPS-VEC-AUTH-NNN`;
- `RPS-VEC-RES-NNN`;
- `RPS-VEC-DIAG-NNN`.

These are vector identifiers, not Phase 79N registry IDs or fixture IDs. They must be versioned as a separate vector catalogue and must not be inserted into the Phase 79N registry without an explicit registry revision.

### 13.2 Vector record fields

Every future vector record contains:
- vector_id and vector_version;
- subject domain;
- exact source contract/schema/registry/taxonomy revisions;
- input representation (UTF8_BYTES or STRUCTURED_FIXTURE);
- frozen fixture reference and digest, if used;
- input bytes or deterministic structured input;
- expected accept/reject/incomplete outcome;
- expected canonical bytes when applicable;
- expected SHA-256 only after independent calculation and review;
- expected full diagnostic IDs;
- expected static validity;
- expected execution readiness;
- expected external eligibility;
- rationale and review status.

A vector must not claim expected bytes or digest until independently computed from the frozen rules. No synthetic example is a runtime evidence artifact.

### 13.3 Required pure canonicalization vectors

| Vector | Input/condition | Expected result |
|---|---|---|
| RPS-VEC-CAN-001 | Reordered object keys | Same canonical bytes |
| RPS-VEC-CAN-002 | Reordered nested object keys | Same canonical bytes |
| RPS-VEC-CAN-003 | UTF-8 non-ASCII scalar values | Accepted; no normalization |
| RPS-VEC-CAN-004 | Escaped newline/tab/quote | Exact canonical escaping |
| RPS-VEC-CAN-005 | Missing optional field | Distinct from explicit null |
| RPS-VEC-CAN-006 | Explicit null | Accepted only if nullable |
| RPS-VEC-CAN-007 | Duplicate root key | Reject with RPS-MAN-V003 |
| RPS-VEC-CAN-008 | Duplicate nested key | Reject with RPS-MAN-V003 |
| RPS-VEC-CAN-009 | NaN or infinity | Reject with RPS-MAN-V005 |
| RPS-VEC-CAN-010 | Boolean in integer field | Reject with schema/type diagnostic |
| RPS-VEC-CAN-011 | Signed 64-bit integer bounds | Accept boundaries; reject out-of-range |
| RPS-VEC-CAN-012 | Decimal, exponent or negative-zero token | Reject under v1 number profile |
| RPS-VEC-CAN-013 | Invalid UTF-8 or unpaired surrogate | Reject with input diagnostic |
| RPS-VEC-CAN-014 | Unknown strict-schema field | Reject with RPS-MAN-V105 |

### 13.4 Required digest vectors

| Vector | Mutation | Expected result |
|---|---|---|
| RPS-VEC-DIG-001 | Reorder input object keys | Digest unchanged |
| RPS-VEC-DIG-002 | Change package_id | Digest changes |
| RPS-VEC-DIG-003 | Change package_revision | Digest changes |
| RPS-VEC-DIG-004 | Change created_at | Digest changes |
| RPS-VEC-DIG-005 | Change pinned source revision or blob SHA | Digest changes |
| RPS-VEC-DIG-006 | Change one requirement/test/fixture/evidence reference | Digest changes |
| RPS-VEC-DIG-007 | Replace package_digest with correct recomputed value | Digest preimage unchanged |
| RPS-VEC-DIG-008 | Replace package_digest with incorrect value | Reject with RPS-MAN-V702 |
| RPS-VEC-DIG-009 | Mutate frozen bytes without new revision | Reject with RPS-MAN-V703 |
| RPS-VEC-DIG-010 | Bind results to different plan digest | Reject with RPS-MAN-V705 |
| RPS-VEC-DIG-011 | Change package kind | Canonical bytes and digest differ |
| RPS-VEC-DIG-012 | Reintroduce manifest_id/results_package_id as independent identity | Reject with RPS-MAN-V105 |

### 13.5 Required lifecycle, result and aggregation vectors

| Vector | Condition | Expected result |
|---|---|---|
| RPS-VEC-LC-001 | DRAFT -> REVIEWED with review record | Accept |
| RPS-VEC-LC-002 | REVIEWED -> FROZEN with freeze record | Accept only after gates |
| RPS-VEC-LC-003 | Mutate FROZEN package in place | Reject with RPS-MAN-V703 |
| RPS-VEC-LC-004 | FROZEN -> SUPERSEDED with exact successor | Accept |
| RPS-VEC-LC-005 | Package asserts AUTHORIZED lifecycle | Reject with RPS-MAN-V103/V608 as applicable |
| RPS-VEC-RES-001 | ATTEMPT_START -> PASS | Accept with required evidence |
| RPS-VEC-RES-002 | ATTEMPT_START -> FAIL -> retry permitted -> next attempt | Accept |
| RPS-VEC-RES-003 | Retry after non-retryable terminal status | Reject |
| RPS-VEC-RES-004 | Attempt count exceeds maximum | Reject |
| RPS-VEC-RES-005 | Two terminal outcomes for one attempt | Reject |
| RPS-VEC-RES-006 | One terminal result followed by one authorized correction | Accept; original retained |
| RPS-VEC-RES-007 | Correction chain has two successors from one node | Reject |
| RPS-VEC-RES-008 | Correction lacks authority, reason or evidence | Reject |
| RPS-VEC-RES-009 | Correction crosses test/session/attempt | Reject |
| RPS-VEC-RES-010 | Result sequence has durable gap or duplicate | Reject |
| RPS-VEC-RES-011 | Required test has zero attempts and no allowed disposition | Cannot COMPLETE |
| RPS-VEC-RES-012 | BLOCKED is not in the plan allowlist | Cannot COMPLETE |
| RPS-VEC-RES-013 | SKIPPED_AUTHORIZATION is explicitly allowlisted and supported | May satisfy test policy, never counts as PASS |
| RPS-VEC-RES-014 | COMPLETE package retains RUNNING attempt | Reject |
| RPS-VEC-RES-015 | COMPLETE package meets all test policies but includes FAIL | Accept as protocol-complete, report failure count |

### 13.6 Required registry and evidence vectors

| Vector | Condition | Expected result |
|---|---|---|
| RPS-VEC-ID-001 | Registered full requirement ID in requirement field | Accept |
| RPS-VEC-ID-002 | Registered full test ID in test field | Accept |
| RPS-VEC-ID-003 | Registered fixture ID in fixture field | Accept |
| RPS-VEC-ID-004 | Registered evidence-class ID in class field | Accept |
| RPS-VEC-ID-005 | Registered authorization class without external grant | Structural accept; eligibility NOT_ASSESSED |
| RPS-VEC-ID-006 | Short alias as primary ID | Reject with RPS-MAN-V206 |
| RPS-VEC-ID-007 | Syntactically valid but unregistered ID | Reject with RPS-MAN-V204 |
| RPS-VEC-ID-008 | Registered ID in wrong semantic field | Reject with RPS-MAN-V203 |
| RPS-VEC-ID-009 | Duplicate primary ID | Reject with RPS-MAN-V202 |
| RPS-VEC-ID-010 | Pinned registry revision unavailable | INCOMPLETE with RPS-MAN-V701 |
| RPS-VEC-ID-011 | Retrieved registry blob differs from pin | REJECT with RPS-MAN-V701 |
| RPS-VEC-AUTH-001 | Absolute evidence locator | Reject |
| RPS-VEC-AUTH-002 | Parent traversal in relative locator | Reject |
| RPS-VEC-AUTH-003 | Evidence digest mismatch | Reject |
| RPS-VEC-AUTH-004 | Evidence instance reused across results without shared policy | Reject |
| RPS-VEC-AUTH-005 | Evidence class/instance identity confused | Reject |
| RPS-VEC-AUTH-006 | Package asserts external ELIGIBLE status | Reject with RPS-MAN-V608 |
| RPS-VEC-AUTH-007 | Grant expired or revoked | Eligibility INELIGIBLE with RPS-MAN-V604 |
| RPS-VEC-AUTH-008 | Cleanup requested without separate grant | Eligibility INELIGIBLE with RPS-MAN-V607 |

### 13.7 Diagnostic regression vectors

Before validator implementation, create at least one positive and one negative applicability vector for each diagnostic in the Phase 79P taxonomy:
- RPS-MAN-V001–V006;
- RPS-MAN-V101–V107;
- RPS-MAN-V201–V208;
- RPS-MAN-V301–V309;
- RPS-MAN-V401–V408;
- RPS-MAN-V501–V506;
- RPS-MAN-V601–V608;
- RPS-MAN-V701–V706.

The regression suite must compare exact full diagnostic ID, severity, stage, disposition and deterministic subject/field ordering. A code may have multiple detail discriminators, but its Phase 79P predicate remains unchanged.

## 14. Six-table persistence contract remains unchanged

The manifest amendment does not add or redefine replay persistence tables. The exact Phase 79G table boundary remains:
1. `schema_migrations`;
2. `replay_jobs`;
3. `replay_partitions`;
4. `replay_attempts`;
5. `replay_outputs`;
6. `replay_outbox`.

The T1–T8 transaction semantics remain unchanged:
- T1: idempotent job creation/retrieval and one partition;
- T2: acquire/reclaim lease and initial CREATED-to-RUNNING transition;
- T3: mark current attempt running;
- T4: publish immutable artifact outside SQLite write transaction;
- T5: atomically bind output, commit partition, terminalize attempt and append output event;
- T6: resolve uncertain acknowledgement through authoritative readback;
- T7: close job successfully only after partition commit;
- T8: atomically terminally fail current generation.

No `replay_releases`, scheduler, dispatch, renewal, multi-partition, garbage-collection or backup/restore table is introduced.

The TEST_PLAN and EXECUTION_RESULTS package artifacts are not new rows in these six tables by implication. Their storage and lifecycle remain a separately scoped artifact-design concern.

## 15. Static validation, readiness, eligibility and observed environment

These outputs are independent:

1. **Static validity:** ACCEPTED, REJECTED, INCOMPLETE, INVALID_INPUT or NOT_EVALUATED.
2. **Execution readiness:** READY or NOT_READY, derived from frozen plan completeness.
3. **External eligibility:** ELIGIBLE, INELIGIBLE, NOT_ASSESSED or EXPIRED, supplied by a trusted authority.
4. **Observed environment evidence:** separate records produced only by authorized probes.

Valid combinations include static ACCEPTED + readiness NOT_READY; static ACCEPTED + eligibility NOT_ASSESSED; static ACCEPTED + eligibility INELIGIBLE; and static INCOMPLETE when a pinned source cannot be retrieved.

Static acceptance never implies authorization. A grant never repairs an invalid package. An environment expectation never proves an observed capability.

## 16. Freeze-readiness checklist

Manifest/schema freeze remains HOLD until every item is accepted:

- [ ] Independent review accepts package identity and revision model.
- [ ] Independent review accepts the exact JSON string/number/timestamp profile.
- [ ] Canonical pure-JSON vectors include expected bytes and are independently verified.
- [ ] Package digest vectors are computed from a frozen schema and independently verified.
- [ ] Full Phase 79N registry crosswalk is mechanically reconciled.
- [ ] Full Phase 79P diagnostic regression catalogue is preserved and vectorized.
- [ ] Plan/results lifecycle tables and authority ownership are accepted.
- [ ] Result correction chains are accepted as linear and append-only.
- [ ] Per-test retry and non-execution policies are accepted.
- [ ] Evidence class/instance cardinality and locator constraints are accepted.
- [ ] Six-table schema expectations are mapped without inventing implementation-specific values.
- [ ] Static validity, readiness, eligibility and environment observations remain separate.
- [ ] Schema version and migration path are reviewed.
- [ ] A separate explicit freeze decision is recorded.

Validator implementation remains HOLD until freeze gates are satisfied. Phase 79G persistence-core implementation is a separate workstream under its own authorization and environment boundaries.

## 17. Protected repository boundaries and deferred scope

This amendment does not authorize:
- editing existing source or test files;
- local Mac worktree inspection or environment probes;
- manifest, fixture or harness creation;
- database or artifact-root creation;
- capability tests, crash injection or fault tests;
- replay jobs, live trace ingestion or datasets;
- provider calls, shadow operation, pilots, benchmarks or experiments.

Preserve the existing experiment ledger/database, checkpoint manager/schema, C1 executor, provider-agnostic interfaces, fixed FourConditionRunner and A/B/C/D semantics, shared budget guard, OpenAI-specific executor/aggregator/frozen pilot configuration and artifacts, unrelated research, and all untracked/ignored files.

If implementation proceeds in the separately authorized Phase 79G stream, keep changes additive under the replay-specific namespace and synthetic-only in the disposable test area. No target-Mac verification may be claimed without an actual target-Mac checkout and evidence.

The central RAS research remains adaptive runtime selection and switching among execution architectures. Replay persistence and manifest validation are supporting evaluation infrastructure.

## 18. Phase 79V finding closure matrix

| Phase 79V finding | Closure in Phase 79W | Remaining evidence |
|---|---|---|
| F-79V-01 — Canonical diagnostic identifier prefix omitted | Section 12.1 requires full `RPS-MAN-Vxxx` identifiers in serialized records | Diagnostic regression vectors |
| F-79V-02 — JSON number grammar remains underspecified | Section 4.4 defines integer-only signed 64-bit JSON numeric values and canonical decimal strings | Independent parser/serializer byte vectors |
| F-79V-03 — Terminal correction successor semantics conflict with single-successor rule | Sections 8.3–8.4 define one linear append-only correction chain and forbid branching/reopening | Chain acceptance/rejection vectors |
| F-79V-04 — Required-test aggregation across attempts is incomplete | Sections 7 and 9 define minimum/maximum attempts, retry allowlists, non-execution allowlists and COMPLETE aggregation | Table-driven aggregation vectors |
| F-79V-05 — Plan and results lifecycle transitions need explicit transition tables | Sections 6.1 and 9.1 define allowed transitions and external governance records | Independent lifecycle review |
| F-79V-06 — Registry crosswalk lacks an explicit completeness assertion | Section 5.3 defines complete typed registry crosswalk and referential closure | Mechanical registry export/reconciliation |
| F-79V-07 — Evidence-instance cardinality and storage locator rules incomplete | Section 10 defines one-class identity, default one-result binding, opaque relative keys and path restrictions | Evidence binding and locator vectors |
| F-79V-08 — Registry revision and digest semantics need to be exact | Sections 2.2 and 5.2 pin repository commit, path and exact Git blob SHA, with optional export SHA-256 | Independent provenance retrieval check |
| F-79V-09 — Timestamp representation and ordering remain underspecified | Section 4.5 defines fixed-precision UTC timestamps; explicit sequence fields govern order | Timestamp parser vectors |
| F-79V-10 — Phase 79U canonical package digest vector set not concrete enough | Section 13 defines stable vector IDs, record schema and required vector families | Expected bytes/digests after schema review |

All ten findings are resolved at the specification-text level in this amendment. This does not constitute empirical validation, independent approval or schema freeze.

## 19. Phase conclusion and next step

Phase 79W supplies the final amendment candidate addressing all ten Phase 79V findings. It closes the textual design gaps around canonical diagnostics, deterministic package serialization, lifecycle authority, append-only corrections, retry aggregation, registry identity, evidence safety and validation vectors.

**Decision:** GO for independent review and mechanical contract audit. HOLD manifest/schema freeze. HOLD validator implementation. The Phase 79G persistence core remains a separately authorized implementation workstream.

**Next phase:** Phase 79X — Replay Persistence Manifest Amendment Independent Review, Canonical Vector Reconciliation and Freeze Gate Decision. It should audit this amendment against 79G/79N/79P/79U/79V, verify every normative field and diagnostic mapping, identify any remaining contradictions, and make a documented freeze recommendation. It must not freeze the schema merely by authoring the review.

**Execution statement:** Documentation only. No source files, tests, validator, manifest instance, fixtures, harness, database, artifact root or runtime evidence were created. No tests, probes, provider calls, replay jobs, shadow sessions, pilots, benchmarks or experiments were executed.
