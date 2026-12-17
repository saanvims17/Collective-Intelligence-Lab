# Phase 79Y — Replay Persistence Manifest Corrective Amendment: Registry Closure, Canonical Vectors, Attempt/Correction State Machines and Lifecycle Source of Truth

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent:** Phase 79X — Replay Persistence Manifest Independent Review, Canonical Vector Reconciliation and Freeze-Gate Decision  
**Amendment type:** Normative documentation correction to the replay-persistence manifest package contract  
**Decision:** GO for independent review of this amendment; HOLD schema freeze and validator implementation  
**Execution status:** Documentation-only; no package, fixture, harness, source/test change or runtime activity

---

## 1. Purpose and decision

Phase 79Y resolves the nine findings recorded in Phase 79X. It amends the Phase 79W manifest-package candidate without changing the underlying six-table persistence contract, T1–T8 transaction inventory, Phase 79N identifier registry, or Phase 79P diagnostic predicates.

The amendment supplies:

1. A deterministic registry-export and crosswalk-closure contract.
2. An explicit diagnostic dispatch table for legacy V006 and package-level V702/V705.
3. Canonical decimal-string, Unicode and timestamp rules.
4. A per-test attempt, retry, stop and terminal non-execution state model.
5. An authoritative per-attempt result head and correction-before-retry rule.
6. A single source of truth for package lifecycle governance.
7. Deterministic per-test and package completion aggregation.
8. Evidence-instance uniqueness, cardinality, ownership and locator rules.
9. A bounded byte-level canonical-vector catalogue and review record format.

**This amendment is not a schema freeze.** The byte vectors below define exact input and expected canonical-byte examples where possible, but expected SHA-256 values are intentionally marked NOT CALCULATED until independently computed and reviewed. The target Mac environment and local worktree remain unknown. No validator implementation or test execution is authorized by this phase.

---

## 2. Normative authority and pinned revisions

### 2.1 Precedence

The following order remains normative:

1. Phase 79G — persistence schema, six-table boundary, T1–T8, transaction and state-machine semantics.
2. Phase 79N — canonical requirement, test-case, fixture, evidence-class and authorization-class identifiers.
3. Phase 79P — static validation stages, diagnostic predicates, severity and disposition.
4. Phase 79W as amended by this Phase 79Y document — manifest package contract.
5. Phase 79U and 79V — historical design and audit records, superseded only where a later normative amendment explicitly resolves an issue.

If an apparent conflict remains, the higher-precedence source wins until a new explicit amendment resolves it. No shorthand summary may override a pinned source.

### 2.2 Exact source identities

| Source | Path | Git blob SHA |
|---|---|---|
| Phase 79G | `research/runtime_architecture_switching/audits/phase_79g_replay_persistence_consolidated_contract_amendment_final_implementation_gate.md` | `1555f63498fbb861a3b02f9674fb524328109f8a` |
| Phase 79N | `research/runtime_architecture_switching/audits/phase_79n_replay_persistence_canonical_test_id_registry_contract_assertion_traceability.md` | `c425a51bdf931fc3aef536497b6d9994bc4922e7` |
| Phase 79P | `research/runtime_architecture_switching/audits/phase_79p_replay_persistence_manifest_validation_error_taxonomy_static_acceptance_checklist.md` | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` |
| Phase 79W | `research/runtime_architecture_switching/audits/phase_79w_replay_persistence_manifest_contract_final_amendment_identity_lifecycle_aggregation_closure.md` | `082e6f01e48d9a658ff322ab1d92945aa28b4a5a` |
| Phase 79X | `research/runtime_architecture_switching/audits/phase_79x_replay_persistence_manifest_independent_review_canonical_vector_reconciliation_freeze_gate.md` | `f58369c4c8d884aa1402f50d186bfd9f415339e3` |

A future TEST_PLAN must pin both repository commit and Git blob identity for each normative file. A branch name, mutable URL or “latest” reference is not a source identity.

---

## 3. Finding closure register

| Phase 79X finding | Phase 79Y disposition | Closure section |
|---|---|---|
| F-79X-01 — Registry export/closure | Corrected by deterministic registry export and exact set-equality rule | §4 |
| F-79X-02 — V006/V702/V705 routing | Corrected by artifact-kind/stage dispatch | §5 |
| F-79X-03 — Decimal-string grammar | Corrected by canonical decimal grammar and field constraints | §6 |
| F-79X-04 — Unicode/parser vectors | Corrected by parser-boundary rules and byte-vector catalogue | §7 |
| F-79X-05 — Minimum attempts/early stop | Corrected by attempt-policy semantics and truth table | §8 |
| F-79X-06 — Retry/status interaction | Corrected by retry matrix and authorization/stop precedence | §8 |
| F-79X-07 — Correction/retry ordering | Corrected by authoritative attempt head and correction barrier | §9 |
| F-79X-08 — Lifecycle source of truth | Corrected by external append-only governance ledger | §10 |
| F-79X-09 — Golden vectors absent | Corrected at specification level; byte/digest review still pending | §12 |

“Resolved by specification” is not equivalent to “implemented”, “tested”, “empirically verified” or “freeze accepted”.

---

## 4. Canonical registry export and crosswalk closure

### 4.1 Registry authority

Phase 79N remains the sole authority for identifier allocation and meaning. Phase 79Y does not mint, rename, recycle or silently extend registry IDs.

Canonical grammars:

- Requirement: `RPS-<DOMAIN>-<NNN>`
- Test case: `RPS-TC-<DOMAIN>-<NNN>`
- Fixture: `RPS-FX-<DOMAIN>-<NNN>`
- Evidence class: `RPS-EV-<DOMAIN>-<NNN>`
- Authorization class: `RPS-AUTH-<CLASS>-<NNN>`

Domains remain CAN, SCH, JOB, LSE, TXN, EVT, ART, DUR, ISO and INT. The canonical full ID is required in serialized references. Short suffix notation is explanatory prose only.

### 4.2 Deterministic export representation

A future registry export MUST be derived from the exact pinned Phase 79N file, not manually reconstructed from this amendment. The export is a deterministic UTF-8 JSON document with:

- `registry_source_path`;
- `registry_source_commit`;
- `registry_source_blob_sha256`;
- `export_schema_version`;
- `identifier_classes`;
- `domains`;
- `entries`;
- `aliases`;
- `retired_or_deferred_entries`;
- `export_digest`.

Each entry contains:
- canonical ID;
- class;
- domain or authorization class;
- exact normative description;
- status (ACTIVE, ALIASED, RETIRED or DEFERRED);
- canonical replacement ID when aliased;
- source section/table locator.

No entry may be omitted because it is not used by the current test plan. Unused and deferred entries remain present with explicit disposition. The export must preserve the exact ID and meaning; it may normalize whitespace in the export representation but must not rewrite the source description's meaning.

### 4.3 Crosswalk closure algorithm

Let:
- (R) = all requirement IDs in the pinned registry;
- (T) = all test-case IDs;
- (F) = all fixture IDs;
- (E) = all evidence-class IDs;
- (A) = all authorization-class IDs;
- (P_R,P_T,P_F,P_E,P_A) = the corresponding IDs referenced by the frozen TEST_PLAN.

The validator must establish:
1. Every referenced ID exists in the correct registry class.
2. Every active in-scope registry ID has exactly one explicit plan disposition: INCLUDED, DEFERRED_BY_SCOPE with rationale, or NOT_APPLICABLE with rationale and reviewer.
3. Every included requirement has one or more test references, unless Phase 79N explicitly defines it as non-executable and the plan records that disposition.
4. Every test's primary domain matches its canonical ID domain.
5. Every fixture reference resolves to an exact fixture class and immutable fixture version/digest before execution eligibility.
6. Every evidence reference resolves to a registered evidence class; package-local evidence instances do not masquerade as evidence-class IDs.
7. Every write-capable test references the exact authorization class and separately verified external authorization instance.
8. Aliases resolve to one canonical ID; cycles, ambiguous aliases and alias chains with multiple terminal IDs are rejected.
9. IDs from the vector namespace `RPS-VEC-*` are never accepted in registry-ID fields.

The active-registry closure condition is set equality after explicit dispositions:

[
R = R_{mathrm{included}} cup R_{mathrm{deferred}} cup R_{mathrm{not applicable}}
]

with pairwise disjoint sets. Equivalent conditions apply to test, fixture, evidence and authorization entries. An empty or missing disposition is not a pass.

### 4.4 Known catalogue ranges

The ranges below are the previously recorded Phase 79T crosswalk inventory. They are a review aid, not a substitute for extraction from the pinned Phase 79N source.

| Domain | Requirement suffixes | Test-case suffixes |
|---|---:|---:|
| CAN | 001–006 | 001–008 |
| SCH | 001–006 | 001–006 |
| JOB | 001–006 | 001–006 |
| LSE | 001–006 | 001–006 |
| TXN | 001–009 | 001–010 |
| EVT | 001–004 | 001–003 |
| ART | 001–004 | 001–004 |
| DUR | 001–003 | 001–003 |
| ISO | 001–004 | 001–004 |
| INT | 001 | 001 |

The fixture, evidence and authorization entries must likewise be extracted from Phase 79N; this amendment deliberately does not infer a complete range from examples.

### 4.5 Export and closure statuses

- NOT_CREATED — no export exists.
- DRAFT — generated but not reconciled.
- RECONCILED — exact set equality and all descriptions/aliases reviewed.
- FROZEN — immutable export digest approved and pinned by the plan.
- SUPERSEDED — replaced by a new export revision with an explicit chain.

A package cannot be execution-eligible while the export is merely DRAFT or RECONCILED. It must pin a FROZEN export. This is a documentary rule; no export file is created in this phase.

---

## 5. Diagnostic dispatch without predicate drift

### 5.1 Phase 79P predicates remain unchanged

Phase 79P remains authoritative for diagnostic code, predicate, severity and disposition. Phase 79Y only defines which existing predicate is selected for the package artifact kind and validation stage.

Canonical diagnostic identifiers use the full prefix `RPS-MAN-Vnnn`.

### 5.2 Package-schema-v1 dispatch

| Artifact and condition | Required diagnostic | Notes |
|---|---|---|
| Legacy, pre-package manifest digest mismatch where the legacy schema is explicitly selected | V006 | Retains the exact Phase 79P legacy predicate |
| TEST_PLAN or EXECUTION_RESULTS package's own declared digest does not match canonical package bytes | V702 | Package-level frozen digest mismatch |
| EXECUTION_RESULTS binds to a different TEST_PLAN digest than the exact frozen plan it claims to execute | V705 | Cross-package plan-binding mismatch |
| Pinned source revision cannot be retrieved or verified as available | V701 | Preserve Phase 79P unavailable-revision predicate |
| Pinned source revision is available but its actual identity differs from the declared identity | V706 or the precise Phase 79P provenance predicate applicable to the mismatch | Do not misclassify as unavailable |
| Canonical JSON contains duplicate object keys | V003 | Reject before ordinary object materialization |
| Canonical serialization cannot be produced under the declared profile | V004 | Preserve exact Phase 79P predicate |
| Non-finite or unsupported identity-bearing numeric value | V005 | Preserve exact Phase 79P predicate |
| Unknown/forbidden schema field | V105 | Do not substitute an authorization diagnostic |
| Package claims authority solely through its own field or declaration | V608 | Self-assertion is not external authorization |

The validator must not emit V006 for either package-schema-v1 condition mapped to V702 or V705. V006 remains available only when the validator explicitly processes the legacy artifact format whose Phase 79P predicate defines it.

### 5.3 Diagnostic ordering

When multiple independent diagnostics apply:
1. Parse/input-boundary diagnostics precede schema diagnostics.
2. Schema diagnostics precede identifier/reference diagnostics.
3. Identifier/reference diagnostics precede coverage/dependency diagnostics.
4. Fixture/evidence diagnostics precede environment/authorization diagnostics.
5. Integrity/provenance diagnostics are emitted in the Phase 79P stage order.
6. Within one stage, diagnostics are sorted by canonical diagnostic ID, then stable JSON Pointer, then stable subject ID.

The validator must not stop after the first ordinary validation error unless the input cannot be safely parsed or bounded. Fatal input errors may prevent later stages and must be reported as NOT_EVALUATED, not silently omitted.

---

## 6. Canonical package scalar rules

### 6.1 JSON integer values

Phase 79W's integer profile is retained:
- signed 64-bit integer values only;
- no leading plus;
- no leading zero on multi-digit integer tokens;
- no decimal point or exponent notation;
- no negative-zero token;
- boolean is not an integer;
- field-specific narrower bounds remain mandatory.

### 6.2 Canonical decimal strings

A decimal-valued field must explicitly declare `format: canonical-decimal-v1`, maximum precision and maximum scale. Fields without that declaration must not accept decimal strings merely because a string is syntactically valid.

Canonical grammar:

```text
decimal := "0" | positive | negative
positive := nonzero-integer [ "." fractional ]
negative := "-" nonzero-integer [ "." fractional ]
nonzero-integer := [1-9] { digit }
fractional := digit { digit } nonzero-digit
digit := "0" ... "9"
nonzero-digit := "1" ... "9"
```

Normative consequences:
- No leading plus.
- No leading zeros except the single integer part `0`.
- No exponent notation.
- No whitespace.
- No trailing fractional zero.
- No decimal point without fractional digits.
- No negative zero; zero is represented exactly as `0`.
- No thousands separators or locale-specific punctuation.
- ASCII digits and ASCII minus/decimal-point characters only.
- Precision and scale are bounded by each field's schema declaration; the generic parser also enforces a maximum of 38 total digits and maximum scale of 18.
- A field may impose stricter bounds, but may not widen the generic bounds.
- Decimal strings are compared numerically only after parsing under this grammar; their canonical string representation remains the identity-bearing form.

Examples:

| Input | Valid? | Reason |
|---|---|---|
| `0` | Yes | Canonical zero |
| `12` | Yes | Canonical integer-valued decimal |
| `-12.5` | Yes | Canonical negative decimal |
| `0.25` | Yes | Canonical fractional decimal |
| `1.2` | Yes | No trailing zero |
| `+1` | No | Leading plus prohibited |
| `01` | No | Leading zero |
| `-0` | No | Negative zero |
| `-0.0` | No | Negative zero and trailing zero |
| `1.0` | No | Trailing fractional zero |
| `1.` | No | Empty fractional component |
| `.5` | No | Integer component required |
| `1e3` | No | Exponent notation prohibited |
| ` 1` | No | Whitespace prohibited |

### 6.3 Unicode and JSON parser boundary

The parser must:
- accept only valid UTF-8 input bytes;
- reject invalid UTF-8 before decoding;
- reject duplicate object keys at every nesting level before constructing a lossy map/dictionary;
- reject unpaired UTF-16 surrogate escapes, including lone high and lone low surrogate escapes;
- accept a valid escaped surrogate pair only when it decodes to one Unicode scalar value;
- reject Unicode noncharacters only if the package schema explicitly prohibits them; absent such a prohibition, preserve valid Unicode scalar values;
- perform no Unicode normalization;
- preserve string scalar sequences exactly;
- use the canonicalization profile's exact escaping behavior.

Object keys are ordered by lexicographic comparison of their UTF-8 byte sequences after valid JSON string decoding, not by locale collation. The serializer emits the single profile-defined escaped representation. Arrays preserve order unless the schema explicitly declares a set-like array and supplies a deterministic sort key.

### 6.4 Timestamp profile

The timestamp profile remains:

`YYYY-MM-DDTHH:MM:SS.ffffffZ`

Rules:
- UTC only; literal uppercase `Z`.
- Exactly six fractional digits.
- Gregorian calendar date and valid hour/minute/second ranges.
- No offsets, local/naive timestamps, omitted fractions or extra fractional digits.
- Leap-second notation is rejected.
- Timestamp values are descriptive metadata only; event sequence, attempt number and fencing generation determine protocol order.
- A clock moving backward does not reorder append-only events.

### 6.5 Digest preimage

For package canonicalization identifier `ras-replay-package-json-v1`:
1. Parse strict UTF-8 JSON under the rules above.
2. Reject duplicate keys and invalid scalar values.
3. Validate the package schema and identity-bearing field constraints.
4. Remove only the top-level `package_digest` member from the parsed package object.
5. Canonically serialize the remaining object under the exact v1 serializer.
6. Compute SHA-256 over those exact UTF-8 bytes.
7. Encode as 64 lowercase hexadecimal characters.

No other field is omitted or normalized for digest calculation. Nested fields named `package_digest` are ordinary data unless the schema forbids them. The digest algorithm is not applied to pretty-printed source bytes.

---

## 7. Canonical byte-vector package specification

### 7.1 Vector record schema

Each future vector record contains:

- `vector_id` — `RPS-VEC-*` namespace only;
- `vector_revision`;
- `vector_family`;
- `fixture_class_id` — full Phase 79N fixture ID;
- `input_encoding`;
- `input_bytes_hex`;
- `expected_disposition` — ACCEPT or REJECT;
- `expected_canonical_bytes_hex` when accepted;
- `expected_diagnostic_ids` when rejected;
- `expected_package_digest` when applicable;
- `calculation_method`;
- `independent_reviewer`;
- `review_status`;
- `source_contract_blob_sha`;
- `notes`.

Review states are SPECIFIED, BYTES_CALCULATED, INDEPENDENTLY_REVIEWED, EXECUTED and SUPERSEDED. Each state requires its own evidence. A vector must never be labelled EXECUTED merely because its expected bytes or digest have been calculated.

### 7.2 Initial byte-level examples

The following examples specify serializer behavior only. They are not complete TEST_PLAN packages and therefore do not have package digests.

| Vector | Input UTF-8 bytes (hex) | Expected canonical UTF-8 bytes (hex) | Status |
|---|---|---|---|
| `RPS-VEC-CAN-014` | `7b2262223a322c2261223a317d` | `7b2261223a312c2262223a327d` | SPECIFIED |
| `RPS-VEC-CAN-015` | `7b2261223a312c2261223a327d` | Reject: duplicate key | SPECIFIED |
| `RPS-VEC-DIG-012` | A complete package fixture with top-level digest omitted from preimage | Pending full fixture bytes | SPECIFIED |
| `RPS-VEC-ID-011` | Two distinct canonical domain-separated identity tuples | Pending frozen tuple bytes | SPECIFIED |
| `RPS-VEC-LC-018` | Lifecycle event history with one illegal transition | Reject under lifecycle validator | SPECIFIED |
| `RPS-VEC-AUTH-008` | Package containing self-asserted authority but no external grant | Reject with Phase 79P self-assertion diagnostic | SPECIFIED |

For `RPS-VEC-CAN-014`, the input represents the JSON object with keys `b` then `a`; expected canonical bytes represent the same object with keys sorted `a` then `b`. The hexadecimal sequences above are the exact byte encodings of those ASCII strings.

For `RPS-VEC-CAN-015`, the parser must reject duplicate key `a`; it must not silently keep the first or last value.

The remaining vector IDs are retained from the Phase 79V/79W catalogue. They are not reallocated or treated as Phase 79N fixture IDs. Their exact input bytes and expected digests remain NOT CREATED / NOT CALCULATED.

### 7.3 Required vector families

The full vector set must include:
- nested key-order equivalence;
- duplicate keys at root and nested levels;
- valid non-ASCII text and supplementary-plane scalar;
- invalid UTF-8;
- lone high and lone low surrogate escapes;
- valid escaped surrogate pair;
- control-character escaping;
- integer lower/upper boundaries and out-of-range values;
- boolean/integer confusion;
- decimal grammar positive and negative cases;
- invalid date/time and timestamp formatting;
- package digest preimage behavior;
- package ID/revision/digest uniqueness and supersession;
- lifecycle legal/illegal transitions;
- minimum/maximum attempt and retry/stop combinations;
- correction and retry interleavings;
- evidence cardinality and locator traversal;
- V006/V702/V705 diagnostic routing.

### 7.4 Golden-vector acceptance

A vector is golden only after:
1. Its input bytes are frozen and content-addressed.
2. Expected canonical bytes are calculated by an independently implemented or independently reviewed reference method.
3. Expected digest is calculated from the exact stated preimage.
4. A second reviewer checks the bytes and digest independently.
5. The source profile and registry revisions are pinned.
6. The vector record is immutable and its own digest is recorded.

No golden-vector digest is asserted by this phase. The examples above remain SPECIFIED, not BYTES_CALCULATED or INDEPENDENTLY_REVIEWED.

---

## 8. Attempt, retry and stop semantics

### 8.1 Definitions

- **Attempt:** one execution instance of one test case in one execution session.
- **Attempt number:** positive integer beginning at 1, contiguous within that test/session.
- **Attempt terminal status:** PASS, FAIL, INCONCLUSIVE or INVALIDATED.
- **Test disposition:** a test-level status such as NOT_RUN, BLOCKED or SKIPPED_AUTHORIZATION where no attempt is validly started.
- **Retry:** a new attempt after a prior attempt has a terminal authoritative outcome and the frozen policy permits another attempt.
- **Correction:** an append-only adjudication event that changes the authoritative interpretation of an existing attempt without rewriting the original event/evidence or creating a new attempt.

### 8.2 Minimum and maximum attempts

`minimum_attempts` is the minimum number of started attempts required for normal policy completion. It is not merely a minimum number of retry opportunities.

`maximum_attempts` is the hard upper bound on started attempts. No event, correction or package restart may exceed it within the same test/session.

The default remains:
- minimum = 1;
- maximum = 1;
- no retryable terminal statuses;
- no terminal non-execution waiver;
- `stop_on_first_failure = false` unless safety requires otherwise.

### 8.3 Policy precedence

The following precedence is normative:

1. Independent safety gate and external authorization.
2. Package STOPPED or INVALIDATED state.
3. Test-level terminal non-execution disposition where no attempt has started.
4. Unresolved correction barrier.
5. Attempt maximum.
6. Retryable terminal status and retry policy.
7. Minimum-attempt completion requirement.
8. Ordinary policy completion.

No lower-priority rule can override a higher-priority stop or authorization denial.

### 8.4 Retry matrix

| Authoritative prior attempt head | Retryable by default? | Required handling |
|---|---|---|
| PASS | No | Test outcome PASS; no further attempt |
| FAIL | No | Retry only if FAIL explicitly appears in retryable set and max not reached |
| INCONCLUSIVE | No | Retry only if explicitly listed and max not reached |
| INVALIDATED | No | No automatic retry; requires explicit policy entry and reviewer rationale |
| Correction pending | No | Retry prohibited until correction chain is resolved |
| Correction finalized as PASS | No | Test outcome PASS; prior failure cannot trigger retry |
| Correction finalized as FAIL/INCONCLUSIVE/INVALIDATED | No by default | Re-evaluate explicit retry policy using corrected authoritative head |
| Authorization denied | No | Record test/package eligibility stop; do not create an attempt |
| Package STOPPED | No | No further attempts |
| Package INVALIDATED | No | No further attempts |

A retry is permitted only if all are true:
- package remains OPEN and not STOPPED/INVALIDATED;
- no correction is pending for the previous attempt;
- the authoritative prior attempt head is in the frozen retryable set;
- started attempts are fewer than `maximum_attempts`;
- authorization is currently valid for the exact operation where required;
- the attempt's fixture, plan and execution-session identities remain pinned;
- the stop-on-first-failure policy does not prohibit continuation.

### 8.5 Stop-on-first-failure

When `stop_on_first_failure = true`, a terminal FAIL immediately prevents further attempts for that test and stops the package according to its declared stop policy. If the test has not reached `minimum_attempts`, it is policy-complete with a terminal failed outcome only through an explicit STOPPED disposition that records the unmet minimum; it is not marked as a successful or ordinary completed test.

The policy must include `early_stop_disposition` with one of:
- STOPPED_FAILURE;
- STOPPED_AUTHORIZATION;
- STOPPED_SAFETY;
- STOPPED_EXTERNAL_PREREQUISITE.

This field is required whenever `stop_on_first_failure` is true or an early stop can occur. A stop disposition does not rewrite the attempt status.

### 8.6 Non-execution dispositions

NOT_RUN, BLOCKED and SKIPPED_AUTHORIZATION are legal only when zero attempts have started. They are mutually exclusive terminal test dispositions and require a reason code and evidence pointer where available.

- NOT_RUN: no execution was scheduled/started under the plan.
- BLOCKED: a declared prerequisite or environment capability prevented start.
- SKIPPED_AUTHORIZATION: the operation was not started because a required external authorization was absent, expired, revoked or out of scope.

These dispositions cannot be used to conceal a FAIL, replace an unmet minimum after a started attempt, or erase an attempt history.

### 8.7 Attempt policy completion

A test is policy-complete only if one of the following is true:
1. A valid test-level non-execution disposition exists and no attempt has started.
2. A terminal authoritative attempt head exists, no correction is pending, and the retry policy is exhausted or no retry is permitted.
3. An explicit early-stop disposition exists and the package/test stop rules have been satisfied.

If the minimum attempt count is unmet without a valid early-stop disposition, the test is INCOMPLETE, not COMPLETE.

---

## 9. Append-only correction and authoritative attempt head

### 9.1 Event model

Every attempt has one immutable ATTEMPT_START event and one initial terminal event. Corrections are separate immutable events with:
- stable correction event ID;
- test ID and attempt ID;
- predecessor adjudication-event ID;
- corrected adjudication outcome;
- correction reason code;
- reviewer/authority reference;
- evidence references;
- event sequence and timestamp.

The original attempt event and evidence are never edited or deleted.

### 9.2 Linear correction chain

For each attempt:
- zero or more correction events may exist only if the governing review policy explicitly permits them;
- every correction points to exactly one predecessor adjudication event;
- each adjudication event has at most one correction successor;
- cycles, forks, cross-attempt links and cross-test links are invalid;
- the current authoritative head is the unique terminal node in the correction chain;
- a correction must not change the underlying execution evidence; it changes only the adjudicated interpretation.

The first terminal attempt event is the initial head. A correction creates a new head. The previous head remains visible as history.

### 9.3 Correction barrier before retry

A new attempt MUST NOT start while the prior attempt has an unresolved correction workflow. This avoids two competing histories in which a later retry is initiated from a result that is subsequently corrected.

After the correction chain is finalized:
1. Recompute the authoritative attempt head.
2. Re-evaluate retry eligibility from that head.
3. Recheck maximum attempts and package stop state.
4. Recheck external authorization where required.
5. Only then may a new attempt start.

If a correction workflow cannot be resolved within the declared review boundary, the test becomes INCONCLUSIVE or the package becomes STOPPED according to the frozen plan. The system must not guess an outcome.

### 9.4 Correction authority

A correction is not an ordinary executor action. It requires a separately identified reviewer/authority, reason code, immutable evidence references and an append-only audit event. The package itself cannot authorize its own correction. If no correction authority is defined, correction is unavailable and the original attempt head remains authoritative.

---

## 10. Package lifecycle and governance source of truth

### 10.1 Immutable package bytes

The package object contains immutable content and identity:
- package kind and schema version;
- stable package ID;
- positive package revision;
- creation timestamp;
- canonicalization profile;
- package digest;
- exact supersession predecessor identity, if any;
- plan/results content.

It MUST NOT contain a field that claims to be the package's current lifecycle status. If a historical lifecycle-at-publication field is retained for compatibility, it must be explicitly named as historical metadata and must never be used as current authority. Preferred v1 rule: omit lifecycle status from package bytes.

### 10.2 External governance ledger

Current lifecycle is derived only from an append-only governance event chain outside the immutable package bytes. Each governance event contains:
- governance event ID;
- package ID, revision and digest;
- prior governance event ID;
- event sequence;
- event kind;
- actor/authority identity reference;
- timestamp;
- reason code;
- optional reviewer evidence reference.

Governance event identity is deterministic from a domain-separated canonical tuple containing package ID, revision, digest, sequence, event kind and predecessor event ID. The exact tuple encoding must be pinned by the canonical identity profile; delimiter concatenation is prohibited.

The ledger must be append-only. A governance event cannot rewrite a package, replace a prior event or assert an authorization grant absent an external authority record.

### 10.3 TEST_PLAN lifecycle

Allowed states:
- DRAFT
- REVIEWED
- FROZEN
- SUPERSEDED
- REJECTED

Allowed transitions:

| From | To | Condition |
|---|---|---|
| DRAFT | REVIEWED | Required review checks pass; reviewer identity recorded |
| DRAFT | REJECTED | Normative defect or unsafe scope identified |
| REVIEWED | FROZEN | Independent approval and all freeze gates satisfied |
| REVIEWED | REJECTED | Review finds blocking defect |
| FROZEN | SUPERSEDED | A new immutable plan revision is approved and explicitly supersedes it |
| REJECTED | — | Terminal |
| SUPERSEDED | — | Terminal |

No transition to AUTHORIZED exists. Authorization is external and independent from package lifecycle. A FROZEN plan may still be ineligible to execute.

### 10.4 EXECUTION_RESULTS lifecycle

Allowed states:
- OPEN
- COMPLETE
- STOPPED
- INVALIDATED
- SUPERSEDED

Rules:
- OPEN is the initial state after results-package publication.
- COMPLETE requires every test to be policy-complete, all required result/evidence references valid, no unresolved correction, and all result sequence/integrity checks passed.
- COMPLETE does not mean all tests passed.
- STOPPED is terminal for the current results package; no new attempts or result events except explicitly permitted administrative closure metadata.
- INVALIDATED is terminal and means the results package cannot be used as valid evidence for its declared plan.
- SUPERSEDED is terminal and points to one exact successor package identity.
- No transition reopens a terminal package. A new execution requires a new results package revision or lineage under the frozen plan's rerun policy.
- A results package may be COMPLETE with FAIL/INCONCLUSIVE test outcomes only when those tests are policy-complete and the plan explicitly permits the corresponding terminal outcomes.

### 10.5 Governance chain validity

The current lifecycle is the result of replaying the full governance event chain in contiguous sequence order. The validator rejects:
- missing predecessor;
- duplicate sequence;
- fork or cycle;
- event targeting a different package revision/digest;
- illegal state transition;
- missing actor/authority reference;
- mutable package bytes after freeze;
- supersession with ambiguous successor;
- a self-asserted authorization event.

A governance chain with missing events is INCOMPLETE, not accepted.

---

## 11. Deterministic test and package aggregation

### 11.1 Per-test outcome

Per-test outcome and policy-completion are separate fields.

| Condition | Test outcome | Policy-complete? |
|---|---|---|
| Valid NOT_RUN disposition, zero attempts | NOT_RUN | Yes, if plan permits |
| Valid BLOCKED disposition, zero attempts | BLOCKED | Yes, if plan permits |
| Valid SKIPPED_AUTHORIZATION disposition, zero attempts | SKIPPED_AUTHORIZATION | Yes, if plan permits |
| Authoritative head PASS, no correction pending | PASS | Yes |
| Authoritative head FAIL, retry remains permitted and available | FAIL_PENDING_RETRY | No |
| Authoritative head FAIL, retry exhausted/prohibited | FAIL | Yes |
| Authoritative head INCONCLUSIVE, retry remains permitted and available | INCONCLUSIVE_PENDING_RETRY | No |
| Authoritative head INCONCLUSIVE, retry exhausted/prohibited | INCONCLUSIVE | Yes |
| Authoritative head INVALIDATED | INVALIDATED | Yes only as invalid terminal evidence; package eligibility fails |
| Minimum attempts unmet without legal early stop | INCOMPLETE | No |
| Correction pending | CORRECTION_PENDING | No |
| Package stopped before remaining test starts | BLOCKED or NOT_RUN as declared by stop policy | Yes only with explicit stop disposition |

The aggregation function must not convert a failed or invalidated attempt into PASS because the package itself reaches COMPLETE.

### 11.2 Results package completion

A results package may transition OPEN → COMPLETE only when:
1. Every test in the frozen plan has exactly one final test disposition/outcome.
2. Every test is policy-complete under §8.
3. No correction chain is pending.
4. Every attempt sequence is contiguous and within policy limits.
5. Every evidence reference resolves and satisfies required cardinality/digest rules.
6. The results package binds to the exact frozen plan package ID, revision and digest.
7. No test or package is STOPPED or INVALIDATED.
8. The governance chain is valid and the completion event is authorized by the external governance authority.

If any required test is unfinished, the package remains OPEN or transitions to STOPPED under the plan. COMPLETE is protocol completion, not universal success.

### 11.3 Aggregate summary

A derived summary may report:
- tests_total;
- tests_policy_complete;
- tests_pass;
- tests_fail;
- tests_inconclusive;
- tests_invalidated;
- tests_not_run;
- tests_blocked;
- tests_skipped_authorization;
- attempts_started;
- attempts_passed;
- attempts_failed;
- attempts_inconclusive;
- attempts_invalidated;
- correction_count;
- unresolved_correction_count.

The summary is derived from immutable result events and must not be treated as a replacement for the event ledger.

---

## 12. Evidence-instance cardinality and locator rules

### 12.1 Class versus instance

A Phase 79N `RPS-EV-*` identifier names an evidence class. A package-local `evidence_instance_id` identifies one concrete evidence record. The two namespaces are never interchangeable.

### 12.2 Uniqueness and cardinality

- Evidence instance IDs are unique within one EXECUTION_RESULTS package.
- An evidence instance is immutable and has exactly one evidence class.
- An evidence instance is owned by exactly one test/session/attempt or by one explicitly declared package-level event.
- An instance cannot be rebound to another attempt or test.
- Multiple evidence instances of the same class may attach to one attempt only when the plan's evidence requirement declares multiplicity.
- Each required evidence class has an explicit minimum and maximum instance count per result scope.
- Default cardinality is exactly one per required evidence class per applicable attempt.
- Optional evidence has minimum zero and an explicit maximum.
- Evidence referenced by a correction or governance event must be separately identified and cannot be substituted for execution evidence.

### 12.3 Locator safety

Evidence locators are opaque relative paths under the approved disposable evidence root. Validation must:
- reject absolute paths, drive prefixes, URI schemes and network paths;
- reject `.` and `..` traversal components;
- reject NUL and platform separator ambiguity;
- resolve the path against the approved root and verify the resolved path remains beneath that root;
- reject symlink traversal unless the exact symlink behavior has been separately specified and approved; default is reject symlinks;
- verify regular-file type, byte length and SHA-256;
- reject hard-link or alias behavior if it defeats the declared immutability policy;
- never follow a path outside the disposable root.

String-level path checks alone are insufficient. The resolved path and root identity must be recorded in evidence metadata without exposing unrelated host paths.

### 12.4 Privacy

Evidence must not contain credentials, access tokens, personal data, provider prompts/responses, user documents, live production traces or unrelated local files. Synthetic-only evidence is required for the capability-test slice.

---

## 13. Six-table persistence boundary remains unchanged

Phase 79Y does not modify Phase 79G's persistence schema or transaction inventory.

Exactly six tables remain in scope:
1. `schema_migrations`
2. `replay_jobs`
3. `replay_partitions`
4. `replay_attempts`
5. `replay_outputs`
6. `replay_outbox`

T1–T8 retain their Phase 79G meanings. The manifest package and its governance/result records are a separate specification concern and do not authorize additional persistence tables in the minimal replay store. Any implementation mapping of package governance into these tables requires an explicit, separately reviewed mapping and cannot be assumed from this document.

Deferred features remain deferred: release registry, scheduler, multi-partition, lease renewal/release, outbox dispatcher, automatic garbage collection, backup/restore automation, cloud/network filesystems, distributed locks, live traces, provider calls, shadow, pilots, benchmarks and adaptive experiments.

---

## 14. Updated static validation stages

The Phase 79P stages and diagnostic meanings remain authoritative. Phase 79Y adds clarifying checks within those stages:

- **V00 input boundary:** strict UTF-8, bounded input size and duplicate-key-preserving parser.
- **V01 canonical parse:** JSON syntax, Unicode scalar validity, canonical decimal and integer token rules.
- **V02 schema:** package kind, version, exact required/forbidden fields.
- **V03 identifiers:** full canonical ID grammar, class correctness and pinned registry resolution.
- **V04 references/coverage:** exact crosswalk closure, alias resolution and fixture/evidence references.
- **V05 dependencies:** typed DAG, deterministic topological order and no cycles.
- **V06 attempt/results semantics:** retry matrix, minimum/maximum attempts, early-stop dispositions, correction barrier and result sequence.
- **V07 fixture/evidence:** frozen fixture binding, evidence cardinality, digest and resolved locator safety.
- **V08 environment/authorization:** expected capabilities versus observed evidence; external authorization validity and scope.
- **V09 integrity/provenance:** package digest, exact pinned source revisions, immutable revision and plan/results binding.
- **V10 lifecycle/aggregation:** governance event chain, legal transitions and deterministic completion.
- **V11 report:** stable diagnostic order and independent static-validity/execution-eligibility outcomes.

These are validation-stage responsibilities, not new diagnostic identifiers. Every diagnostic emitted must resolve to an existing Phase 79P code and preserve its exact predicate and severity. If no existing code accurately expresses a new defect, the validator reports the closest valid stage as INCOMPLETE only where Phase 79P permits; a new diagnostic code requires a separate taxonomy amendment.

---

## 15. Independent review checklist and freeze gates

Phase 79Y is ready for independent documentary review when:
- all nine Phase 79X findings are explicitly addressed;
- the registry export algorithm is deterministic and source-pinned;
- diagnostic dispatch preserves Phase 79P predicates;
- decimal, Unicode, integer and timestamp rules are internally consistent;
- attempt/retry/stop semantics form a complete truth table;
- correction/retry ordering is deterministic;
- lifecycle authority is external to immutable package bytes;
- evidence cardinality and locator rules are explicit;
- the six-table/T1–T8 boundary remains unchanged.

Schema freeze requires additional evidence not produced here:
1. Exact registry export generated from Phase 79N, independently reconciled and digest-pinned.
2. Full golden-vector inputs, canonical outputs, expected digests and independent review.
3. Diagnostic regression vectors for V006/V702/V705 and all preserved Phase 79P mappings.
4. Complete lifecycle/attempt/correction transition vectors.
5. Typed schema expectation reconciliation against the actual approved implementation design, without inventing unknown column or index details.
6. Independent reviewer sign-off.
7. Separate target-environment and worktree preflight.
8. Separate authorization for any write-capable implementation or test activity.

Static validity, execution readiness, external authorization and observed environment capability remain independent axes.

---

## 16. Decision and authorization boundary

### GO

- Independent documentation review of Phase 79Y.
- Mechanical review of the written grammars, state tables, registry-export algorithm and vector catalogue.
- Preparation of a subsequent freeze-gate decision document.

### HOLD

- Manifest/schema freeze.
- Validator implementation against this candidate schema.
- Creation of the registry export or fixture package as a repository/runtime artifact.
- Creation of a manifest instance.
- Harness or test-fixture implementation.
- Capability-test execution.

### NO-GO in this phase

- Source/test changes.
- Local worktree or environment probes.
- Database or artifact-root creation.
- Filesystem writes, fault injection or crash tests.
- Replay jobs, provider calls, live traces, shadow sessions, pilots, benchmarks or experiments.
- Changes to OpenAI-specific executor, aggregator, frozen pilot configuration, C1 executor, fixed runner, checkpoint manager, experiment ledger or unrelated files.

The target Mac OS/filesystem/runtime and local worktree remain UNKNOWN / NOT INSPECTED. The separate execution container's prior version observations do not establish target-Mac readiness.

---

## 17. Relationship to the primary RAS research

Replay persistence remains supporting evaluation infrastructure. The central research question remains adaptive runtime architecture selection and switching based on task requirements and runtime observations to improve success while controlling cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery investigation and adaptive RAS policy comparison remain separate. This amendment makes no empirical claim about adaptive RAS effectiveness and does not establish research novelty.

---

## 18. Phase conclusion and next phase

**Phase 79Y conclusion:** The nine Phase 79X findings have been addressed at the normative documentation level. Registry closure, diagnostic routing, canonical scalar rules, attempt/retry semantics, correction ordering, lifecycle authority, aggregation and evidence rules are now specified. A small number of example canonical byte vectors are specified, but the complete golden-vector package and independent digest review remain outstanding.

**Next phase:** **Phase 79Z — Replay Persistence Manifest Amendment Independent Consistency Review, Golden-Vector Calculation Readiness and Freeze-Gate Reassessment.**

**Execution statement:** No source code or tests were created or changed. No registry export, package instance, fixture, golden-vector artifact, harness, database, artifact directory, environment probe, capability test, replay job, provider call, shadow session, pilot, benchmark or experiment was created or run in this phase.
