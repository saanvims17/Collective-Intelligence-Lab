# Phase 80A — Replay Persistence Manifest Normative Conflict Correction: Decimal Grammar, Stable Validation Stages, Registry Digest and Diagnostic Closure

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent:** Phase 79Z — Replay Persistence Manifest Independent Consistency Review  
**Amendment type:** Documentation-only normative correction to the Phase 79Y package-contract candidate  
**Decision:** GO for independent review of this correction; HOLD schema freeze, validator implementation and all operational activity  
**Execution status:** No code, tests, package, registry export, fixtures, golden-vector artifacts, database, artifact root, probes or runtime evidence created or executed

---

## 1. Purpose and disposition

Phase 80A addresses the eight findings recorded in Phase 79Z. It corrects the normative text without changing the Phase 79G six-table/T1–T8 persistence contract, the Phase 79N identifier registry, or the Phase 79P diagnostic predicates and validation-stage meanings.

| Phase 79Z finding | Phase 80A disposition |
|---|---|
| F-79Z-01 — decimal grammar contradicts examples | Corrected grammar, precision/scale calculation and acceptance table in §4 |
| F-79Z-02 — validation-stage meanings reassigned | Phase 79P V00–V11 names/scopes restored; new checks mapped as subchecks in §5 |
| F-79Z-03 — registry export digest undefined | Versioned digest profile and exact preimage rule in §6 |
| F-79Z-04 — V703 omitted and dispatch incomplete | V006/V702/V703/V705 dispatch and evidence requirements in §7 |
| F-79Z-05 — unpinned Phase 79T inventory attribution | Phase 79N is sole ID source; range summaries are non-normative in §8 |
| F-79Z-06 — golden-vector package incomplete | Complete vector specification requirements and status controls in §9 |
| F-79Z-07 — locator portability unresolved | Explicit conditional environment gate retained in §10 |
| F-79Z-08 — stop/retry precedence unclear | Deterministic precedence table in §11 |

This is a corrective specification, not an implementation report. The corrected rules have not been encoded, executed, or independently tested. Phase 79Z's two byte examples remain limited examples, not a complete golden-vector suite.

## 2. Normative authority and pinned source identities

The following source files were fetched from the target branch for this amendment. Blob identities are exact content pins.

| Source | Path | Blob SHA | Authority |
|---|---|---|---|
| Phase 79G | `research/runtime_architecture_switching/audits/phase_79g_replay_persistence_consolidated_contract_amendment_final_implementation_gate.md` | `1555f63498fbb861a3b02f9674fb524328109f8a` | Six-table boundary and T1–T8 |
| Phase 79N | `research/runtime_architecture_switching/audits/phase_79n_replay_persistence_canonical_test_id_registry_contract_assertion_traceability.md` | `c425a51bdf931fc3aef536497b6d9994bc4922e7` | Canonical ID allocation and meaning |
| Phase 79P | `research/runtime_architecture_switching/audits/phase_79p_replay_persistence_manifest_validation_error_taxonomy_static_acceptance_checklist.md` | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` | Validation stages and diagnostic predicates |
| Phase 79W | `research/runtime_architecture_switching/audits/phase_79w_replay_persistence_manifest_contract_final_amendment_identity_lifecycle_aggregation_closure.md` | `082e6f01e48d9a658ff322ab1d92945aa28b4a5a` | Package identity, digest and lifecycle baseline |
| Phase 79Y | `research/runtime_architecture_switching/audits/phase_79y_replay_persistence_manifest_corrective_amendment_registry_closure_canonical_vectors_attempt_correction_lifecycle.md` | `ad7505827ac7a4e3704e5bed95984e1b952b8a30` | Corrective amendment candidate |
| Phase 79Z | `research/runtime_architecture_switching/audits/phase_79z_replay_persistence_manifest_independent_consistency_review_golden_vector_readiness_freeze_gate.md` | `6e6f999b7f473d4f6b17b0220b4923dffce1c539` | Independent findings F-79Z-01..08 |

### 2.1 Precedence

1. Phase 79G controls the persistence schema, six-table boundary, T1–T8 and transaction semantics.
2. Phase 79N controls canonical requirement, test-case, fixture, evidence-class and authorization-class identifiers.
3. Phase 79P controls validation-stage identity, diagnostic codes, predicates, severity and disposition.
4. Phase 79W controls package identity and lifecycle, as amended only by compatible explicit corrections.
5. Phase 79Y remains amended candidate text; conflicting clauses identified by Phase 79Z are superseded by the exact clauses in this Phase 80A document, subject to independent acceptance and a separately recorded schema-version decision.

No summary, crosswalk table, example or future validator implementation may override the pinned normative sources.

## 3. Scope and compatibility rules

This amendment changes only manifest-package specification text in the areas listed in §1. It does not:
- alter the six-table persistence schema or add a governance table;
- redefine T1–T8;
- change Phase 79N identifiers or allocate new registry IDs;
- change Phase 79P diagnostic codes, predicates, severity or stage meanings;
- authorize schema freeze, validator implementation, source/test edits or operational execution;
- change the central RAS research question or combine fixed causal, recovery and adaptive-policy studies.

The package-level canonicalization identifier remains `ras-replay-package-json-v1`. The registry export receives a separate canonicalization identifier in §6. The Phase 79G request identity serializer and artifact-byte digest remain separate digest domains.

A future package-schema change that alters serialized fields, numeric rules, lifecycle encoding or digest preimage must receive a new package schema/canonicalization revision. This amendment does not silently rewrite already frozen bytes.

---

## 4. Corrected canonical decimal-string grammar

### 4.1 Representation and grammar

Decimal quantities in package schema v1 are strings, never JSON floating-point numbers. The grammar below is normative. It is expressed in ASCII characters:

```text
digit              := "0" | "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9"
nonzero-digit      := "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9"
integer-part       := "0" | nonzero-digit { digit }
fraction-part      := { digit } nonzero-digit
unsigned-decimal   := "0"
                   | nonzero-digit { digit }
                   | integer-part "." fraction-part
decimal-string     := unsigned-decimal
                   | "-" (nonzero-digit { digit }
                   | integer-part "." fraction-part)
```

The grammar is supplemented by these semantic constraints:

1. The exact zero representation is `0`.
2. A decimal point, when present, must be followed by at least one digit.
3. The final fractional digit must be nonzero; trailing fractional zeroes are forbidden.
4. A leading plus sign is forbidden.
5. Multi-digit integer parts may not begin with zero.
6. Negative integer zero and negative fractional zero are forbidden. The grammar already excludes `-0`, `-0.0` and all-zero fractional forms.
7. No exponent notation, whitespace, digit separators, locale-specific decimal separator or Unicode digit is permitted.
8. A fractional value whose integer part is zero is valid when its fractional part is nonzero.

Equivalent regular expression, with ASCII mode and full-string matching:

```regex
^(?:0|[1-9][0-9]*|(?:0|[1-9][0-9]*)\.[0-9]*[1-9]|-(?:[1-9][0-9]*|(?:0|[1-9][0-9]*)\.[0-9]*[1-9]))$
```

The regex and semantic constraints are both normative. An implementation must not broaden the accepted language by trimming whitespace, normalizing digits or coercing JSON numbers.

### 4.2 Precision and scale

The profile limit is **38 precision digits** and **18 scale digits**.

For a canonical decimal string:

- Integer digit count is the number of digits in the integer part after excluding its mandatory zero when the integer part is exactly `0`. For a nonzero integer part, count every digit, including internal and trailing integer zeroes.
- Scale is the number of digits after the decimal point; it is zero for integer strings.
- Precision is integer digit count plus scale.
- The mandatory integer zero in values between -1 and 1 does not count toward precision.
- Leading fractional zeroes do count toward scale and precision because they determine the decimal position.
- Canonical trailing fractional zeroes do not occur; they are rejected before precision is calculated.
- Require precision between 1 and 38 and scale between 0 and 18, inclusive.

Examples:
- `0.25`: integer digit count 0, scale 2, precision 2.
- `0.0001`: integer digit count 0, scale 4, precision 4.
- `1000.01`: integer digit count 4, scale 2, precision 6.
- `12345678901234567890123456789012345678`: precision 38, scale 0; within the profile.
- A 39-digit nonzero integer is outside the profile.
- A fractional string with 19 fractional digits is outside the profile even if its precision is otherwise below 38.

This definition is a schema-level bound. It does not claim that every database backend will store the value as a native decimal type; storage representation must preserve the canonical string exactly.

### 4.3 Acceptance table

| Input | Result | Reason |
|---|---|---|
| `0` | ACCEPT | Unique zero representation |
| `1` | ACCEPT | Positive integer |
| `-1` | ACCEPT | Negative integer |
| `0.2` | ACCEPT | One fractional digit; nonzero |
| `0.25` | ACCEPT | Fractional value with zero integer part |
| `-0.25` | ACCEPT | Negative nonzero fractional value |
| `1.2` | ACCEPT | One fractional digit |
| `1.20` | REJECT | Trailing fractional zero |
| `-0` | REJECT | Negative zero |
| `-0.0` | REJECT | Negative zero and trailing fractional zero |
| `0.0` | REJECT | Non-canonical zero; exact zero is `0` |
| `00.25` | REJECT | Leading integer zero |
| `+1.2` | REJECT | Leading plus |
| `1e-2` | REJECT | Exponent notation |
| `.25` | REJECT | Missing integer part |
| `1.` | REJECT | Missing fractional digits |
| `1.02` | ACCEPT | Internal fractional zero is significant |
| `-0.0001` | ACCEPT | Negative nonzero fraction |

### 4.4 JSON numeric values

The Phase 79W package rule remains unchanged: JSON numeric values are bounded signed 64-bit integers only. Decimal quantities use §4.1 strings. Boolean values remain distinct from integers. The decimal-string profile must not be used to admit decimal JSON number tokens.

**Validator stage mapping:** decimal lexical/semantic checks are subchecks under Phase 79P V03 (Structural shape) when validating field type/shape, and V01 (Parse and canonical form) when canonical serialization cannot be formed. Numeric JSON-token rejection remains V005 under V01. Do not create a new externally visible validation stage.

---

## 5. Stable Phase 79P validation stages restored

Phase 79P's stage names and scopes are authoritative and unchanged:

| Stage | Exact name | Scope |
|---|---|---|
| V00 | Input boundary | Size, encoding, input type |
| V01 | Parse and canonical form | Syntax, duplicate keys, canonical serialization |
| V02 | Schema version | Manifest kind and supported schema version |
| V03 | Structural shape | Required/unknown fields, types, enums |
| V04 | Identity registry | ID grammar, uniqueness, domain alignment, aliases |
| V05 | Referential integrity | Requirement/test/fixture/evidence/authorization references |
| V06 | Coverage and semantics | Requirement mapping, assertions, T1–T8 coverage |
| V07 | Dependency graph | DAG, dependencies, topological order |
| V08 | Environment and resource declarations | Profiles, limits, layer compatibility |
| V09 | Authorization policy | External grant binding, scope and expiry |
| V10 | Integrity and provenance | Digests, revisions, immutable package metadata |
| V11 | Static acceptance | Aggregate all preceding diagnostics |

### 5.1 New check-to-stage mapping

| Check family | Stage | Reason |
|---|---|---|
| Decimal-string field type and grammar | V03 | Schema field type and shape |
| Decimal precision/scale bounds | V03 | Field-level structural constraint |
| Decimal canonical byte serialization | V01 | Canonical form |
| Registry export structure and supported registry revision | V02/V03 | Schema version and structural shape |
| Canonical ID syntax, uniqueness and domain | V04 | Identity registry |
| Full-ID membership and crosswalk references | V05 | Referential integrity |
| Missing requirement/test/assertion/T1–T8 coverage | V06 | Coverage and semantics |
| Attempt/retry/stop policy coherence | V06 | Test semantics and coverage |
| Correction-chain references and allowed ordering | V05/V06 | Referential integrity plus test/result semantics |
| Lifecycle transition legality and provenance | V10 | Immutable lifecycle/provenance evidence |
| Package digest and frozen revision integrity | V10 | Integrity and provenance |
| Execution-results to plan digest binding | V10 | Package provenance binding |
| Environment profile declarations | V08 | Environment and resource declarations |
| Actual external authorization scope/expiry reference | V09 | Authorization policy |
| Aggregate ACCEPTED/REJECTED/INCOMPLETE | V11 | Static acceptance |

The table adds subchecks only. It does not change stage identity, order, skip semantics or Phase 79P diagnostic predicates. A stage skipped because a prerequisite stage blocks evaluation remains NOT_EVALUATED and is never counted as passing.

### 5.2 Diagnostic report compatibility

Every future diagnostic report must identify the exact Phase 79P taxonomy blob SHA and preserve:
- the full diagnostic code;
- its original predicate;
- its severity and disposition;
- its Phase 79P stage;
- deterministic ordering requirements.

A validator may add a more specific explanatory message or field path, but it may not repurpose a code or stage label. Any new diagnostic code requires a separately reviewed taxonomy amendment and must not be improvised in this package correction.

---

## 6. Registry export identity and digest

### 6.1 Registry authority and export profile

The pinned Phase 79N file is the sole source for canonical ID allocation and meaning. The future deterministic export uses the distinct canonicalization identifier:

`ras-replay-registry-export-json-v1`

This profile reuses the Phase 79W canonical JSON rules for UTF-8, duplicate-key rejection, sorted object keys, compact separators, Unicode scalar handling, array order and integer-only JSON numbers. Registry export arrays that represent sets must be sorted by the exact canonical ID string in ascending Unicode code-point order. Arrays with declared semantic order retain that order.

### 6.2 Required export envelope

A future export must include, at minimum:
- `export_schema_version`;
- `canonicalization_id`;
- source repository full name;
- source repository commit SHA;
- source repository-relative Phase 79N path;
- source Phase 79N Git blob SHA;
- complete records for all registry classes present in Phase 79N;
- explicit status/alias/deferred fields exactly as defined by the registry source;
- `export_digest`.

The export must not invent, infer or allocate identifiers. It must enumerate full canonical IDs, not ranges or suffix shorthand. Phase 79T is not a normative input to this export and is not required to establish registry closure.

### 6.3 Digest preimage

The export digest is defined as follows:

1. Parse and validate the complete export under the declared export schema.
2. Copy the complete top-level export object.
3. Remove exactly one top-level member named `export_digest`.
4. Preserve every other member and value, including source commit SHA, source path, source blob SHA, status fields and null values.
5. Serialize using `ras-replay-registry-export-json-v1`.
6. Compute SHA-256 over the exact canonical UTF-8 bytes.
7. Encode exactly 64 lowercase hexadecimal characters.

No other field is omitted or rewritten. The `export_digest` member is not included in its own preimage. This digest domain is distinct from the package `package_digest`, fixture digest, artifact digest and Git blob SHA.

### 6.4 Source identity and reproducibility

The source blob SHA pins exact Phase 79N content. The source commit SHA and repository-relative path pin the repository context in which that content was selected. Both must be retained as provenance. A branch name or “latest” pointer is not an immutable source identity.

A registry export is not yet created or calculated by this document. The source records must be mechanically extracted and reconciled in a separately authorized future artifact task; no ID inventory is copied or guessed here.

---

## 7. Diagnostic dispatch: V006, V702, V703 and V705

### 7.1 Preserve original predicates

The Phase 79P diagnostic codes remain unchanged:

| Code | Exact Phase 79P predicate | Stage | Disposition |
|---|---|---|---|
| RPS-MAN-V006 | Manifest digest mismatch | V01 | REJECT |
| RPS-MAN-V702 | Frozen manifest package digest mismatch | V10 | REJECT |
| RPS-MAN-V703 | Frozen package modified without new revision | V10 | REJECT |
| RPS-MAN-V705 | Execution result references a different manifest digest | V10 | REJECT result |

The phrase “legacy” below is a dispatch distinction for pre-package manifest artifacts; it does not change the V006 predicate. V006 is not a general replacement for V702 or V703.

### 7.2 Dispatch table

| Input condition | Required diagnostic |
|---|---|
| Pre-package/legacy manifest schema with its legacy manifest digest failing verification | V006 |
| TEST_PLAN or EXECUTION_RESULTS package schema v1 whose own declared `package_digest` does not match the §3/Phase 79W package digest preimage | V702 |
| Independently established frozen package bytes/revision differ from the pinned frozen baseline while the same revision identity is retained | V703 |
| EXECUTION_RESULTS `bound_plan_package_digest` differs from the exact referenced frozen TEST_PLAN digest | V705 |

A package-schema-v1 digest mismatch must not be routed to V006 merely because an earlier document used the word “manifest.” Schema kind/version and digest field determine dispatch.

### 7.3 V702 and V703 coexistence and precedence

V702 and V703 test different propositions:
- V702 establishes that the package's current bytes do not match its own declared digest.
- V703 establishes that a package previously frozen at a specific revision has been modified or replaced without issuing a new immutable revision.

Emit V702 when the package's declared digest fails its own digest calculation. Emit V703 only when a separately pinned frozen baseline or trusted append-only freeze/provenance record establishes the historical frozen bytes/revision and proves the same revision identity now resolves to different bytes.

Both diagnostics may be emitted for the same package when both predicates are independently established. V703 must not be inferred solely from V702. Diagnostic sorting follows Phase 79P; neither code suppresses the other.

If no trusted frozen baseline exists, report the V702 integrity mismatch if applicable, and mark the historical V703 determination INCOMPLETE/NOT_EVALUATED as appropriate. Do not claim post-freeze mutation from an untrusted package self-assertion.

### 7.4 V705 is independent

V705 compares the results package's plan binding with the exact frozen plan package identified by the plan ID/revision/digest tuple. A valid results package digest does not prove that its plan binding is correct. V705 may coexist with V702 or V703 if the independent predicates are met.

---

## 8. Registry closure and Phase 79T disposition

1. Phase 79N remains the only normative identifier registry.
2. Every exported identifier must be a full canonical identifier present in the exact pinned Phase 79N revision.
3. A range summary is a display convenience only; it is not an allocation, membership proof or substitute for a full-ID list.
4. No range summary is required for the future export. If one is shown in a review report, it must be explicitly labelled non-normative and reconciled against the enumerated Phase 79N records.
5. Phase 79T is not pinned by this amendment and has no authority over the export or registry closure. No requirement/test ranges are attributed to Phase 79T in this amendment.
6. Export closure must separately enumerate and reconcile requirements, test cases, fixtures, evidence classes and authorization classes.
7. Preserve aliases, retired/deferred states and semantic descriptions exactly as recorded in Phase 79N. Aliases remain lookup-only and cannot be primary serialized IDs.
8. A missing or ambiguous registry record is a closure failure, not permission to create a plausible identifier.

**Acceptance condition:** the future export's full-ID set equals the active/allowed canonical registry set selected under the exact Phase 79N status rules, with every excluded alias/retired/deferred record accounted for under those same rules. The actual set comparison remains pending; this phase does not assert it has been performed.

---

## 9. Golden-vector specification and readiness

### 9.1 Vector record contract

Each future vector record must include:
- unique vector ID in the separate `RPS-VEC-*` namespace;
- vector family and normative rule under test;
- exact source document path and blob SHA;
- exact fixture class ID from Phase 79N, where a fixture is required;
- complete input bytes encoded as hex or an explicitly specified UTF-8 literal;
- exact expected canonical output bytes, or exact rejection diagnostic(s);
- expected digest preimage bytes and expected lowercase SHA-256 digest when digest behavior is under test;
- expected validation stage and diagnostic ordering where relevant;
- calculation method/tool version;
- independent reviewer identity/record and review disposition;
- state distinguishing SPECIFIED, BYTES_CALCULATED, INDEPENDENTLY_REVIEWED and EXECUTED.

A vector ID is never a Phase 79N registry ID. No invented fixture ID is permitted. If no suitable fixture class exists, the vector remains blocked pending a separately reviewed Phase 79N registry amendment.

### 9.2 Mandatory vector families

The future suite must cover:
1. Decimal grammar, precision, scale, sign and zero boundaries from §4.
2. Invalid UTF-8, duplicate keys, Unicode scalar/surrogate behavior and no-normalization cases.
3. Signed 64-bit integer boundaries and boolean/integer separation.
4. Package canonicalization, null versus missing, array ordering and exact package digest preimage.
5. Registry export canonicalization, export digest preimage and full-ID closure.
6. Package ID, revision, supersession and frozen-baseline identity.
7. Legal/illegal lifecycle transitions and external governance ledger ordering.
8. Attempt, retry, minimum/maximum, early-stop and package-stop precedence.
9. Correction chain and correction-before-retry barrier.
10. V006/V702/V703/V705 independent and co-occurring conditions.
11. Evidence cardinality, locator traversal, symlink and platform-specific hard-link behavior.
12. Results-to-plan binding and deterministic aggregation.

### 9.3 State discipline

- SPECIFIED means the normative case is described; it does not mean bytes or expected digests exist.
- BYTES_CALCULATED means exact input/output/preimage bytes and expected digest values have been calculated from the pinned specification.
- INDEPENDENTLY_REVIEWED means a second reviewer has independently reproduced the expected result and recorded agreement.
- EXECUTED means an authorized implementation/test was run against the vector and evidence is retained.

No vector is promoted automatically from one state to another. This phase creates no vector artifact and promotes no existing vector to a later state.

---

## 10. Evidence locator portability remains a conditional gate

The Phase 79Y locator requirements remain in force: evidence paths are relative to an approved disposable root; traversal and prohibited symlink traversal are rejected; regular-file type, byte length and SHA-256 are verified; host-sensitive absolute paths are not disclosed.

The following cannot be claimed portably without a pinned target OS/filesystem profile:
- no-follow path resolution beneath a root;
- hard-link and alias detection/handling;
- race-resistant open and verification;
- mount-boundary and case-folding behavior;
- file identity checks across validation and read;
- file/directory durability guarantees.

Therefore:
1. Environment capability remains UNKNOWN until established on the actual approved target environment.
2. The implementation must fail closed if it cannot enforce the selected profile.
3. A path-string prefix check alone is insufficient.
4. No universal hard-link rejection claim is permitted.
5. Any capability test requires its own explicit authorization and synthetic disposable scope.

No target-Mac facts are inferred from this document or from a separate model execution environment.

---

## 11. Attempt, retry and stop precedence

### 11.1 Decision inputs

The authoritative decision is made from:
- current TEST_PLAN policy revision;
- authoritative attempt event head;
- correction-chain state;
- package lifecycle state;
- external authorization/safety state;
- test result status and whether it is in the retryable status set;
- `stop_on_first_failure`;
- attempts started, `minimum_attempts` and `maximum_attempts`;
- test-local stop policy and package-level stop policy.

The policy is deterministic and evaluated in the precedence order below. A retry is a new immutable attempt event, not an edit to a prior attempt.

### 11.2 Precedence table

| Priority | Condition | New attempt allowed? | Test disposition | Package disposition |
|---:|---|---|---|---|
| 1 | Authorization revoked/expired, safety stop, invalid package or terminal package lifecycle | NO | BLOCKED or INVALIDATED according to the authoritative cause | STOPPED or INVALIDATED |
| 2 | Unresolved correction or ambiguous authoritative result head | NO | INCOMPLETE / BLOCKED | Remains OPEN only if no package stop is required; otherwise STOPPED |
| 3 | Test has no attempt and is explicitly NOT_RUN/SKIPPED_AUTHORIZATION/BLOCKED under policy | NO | Preserve exact zero-attempt disposition | Apply package stop policy |
| 4 | Attempts started have reached `maximum_attempts` | NO | Finalize from authoritative latest result; record any unmet minimum | Apply package aggregation/stop policy |
| 5 | Latest attempt is FAIL and `stop_on_first_failure = true` | NO | STOPPED with outcome FAIL | Apply declared package-level stop policy |
| 6 | Latest status is retryable, correction is resolved, authorization/safety pass, stop-on-first-failure is false, and attempts remain below maximum | YES, if policy's retry predicate is true | IN_PROGRESS pending next attempt | OPEN unless package stop policy independently stops |
| 7 | Latest status is not retryable, or retry predicate is false | NO | Finalize latest outcome; do not relabel as PASS | Apply package aggregation/stop policy |
| 8 | Attempts started are below minimum and no higher-priority stop applies | YES only if another attempt is otherwise permitted by policy and below maximum | IN_PROGRESS; record minimum-attempt obligation | OPEN |
| 9 | No remaining attempts and minimum has been met | NO | COMPLETE with authoritative outcome | Aggregate package status |

Priority 8 applies only after the higher-priority checks and does not override a safety/authorization stop, unresolved correction, terminal state, maximum-attempt limit, or stop-on-first-failure. If the minimum cannot be met because a higher-priority stop applies, record the shortfall explicitly; do not invent attempts.

### 11.3 Required outcome invariants

1. `minimum_attempts` must be positive and no greater than `maximum_attempts`.
2. `maximum_attempts` is a hard ceiling; no policy may exceed it.
3. `stop_on_first_failure` overrides a retryable FAIL status.
4. A retryable status alone does not authorize a retry; all higher-priority gates must pass.
5. A correction must be resolved and the authoritative result head established before another attempt begins.
6. A zero-attempt NOT_RUN/BLOCKED/SKIPPED_AUTHORIZATION disposition cannot be represented as a completed PASS.
7. Reaching maximum attempts with fewer than minimum attempts records a minimum-attempt shortfall and a stopped/incomplete outcome, never a silent success.
8. Package-level stop policy is evaluated after test-local disposition and may stop remaining tests; it cannot rewrite completed test outcomes.
9. STOPPED describes execution disposition, not a replacement for the observed outcome (for example, FAIL remains FAIL).
10. INVALIDATED and BLOCKED remain distinct from FAIL and PASS.
11. Policy completion is not task success. It must never turn FAIL, INCONCLUSIVE, INVALIDATED or BLOCKED into PASS.

### 11.4 Package stop-policy interpretation

The package stop policy is applied to the test-local terminal disposition:
- **STOP_PACKAGE_ON_FAIL:** stop remaining not-yet-started tests after a final FAIL; retain all already recorded outcomes.
- **CONTINUE_INDEPENDENT_TESTS:** permit independent tests to continue only when their prerequisites remain satisfied and authorization/safety gates remain valid.
- **STOP_PACKAGE_ON_BLOCKED_OR_INVALIDATED:** stop remaining tests when a blocking prerequisite or package-integrity condition makes further execution unsafe or uninterpretable.

A package stop never deletes or rewrites an attempt event. A stopped descendant is recorded as NOT_RUN/BLOCKED with zero attempts only when no attempt was actually started.

---

## 12. Six-table and T1–T8 persistence boundary

This amendment does not change the Phase 79G persistence design.

The six-table boundary remains exactly:
1. `schema_migrations`
2. `replay_jobs`
3. `replay_partitions`
4. `replay_attempts`
5. `replay_outputs`
6. `replay_outbox`

The T1–T8 transaction inventory remains unchanged. Package governance lifecycle records, validator reports and golden vectors are not silently added to these six tables. Any future persistence of those objects requires a separate data-model amendment and approval.

---

## 13. Corrective acceptance checklist and residual gates

| Check | Required state after this amendment | Evidence status |
|---|---|---|
| Decimal grammar covers valid zero-integer fractions | Normative rule supplied | DOCUMENTED; not executed |
| Decimal precision/scale deterministic | Counting rule supplied | DOCUMENTED; not executed |
| Phase 79P stages unchanged | Exact stage table reproduced | DOCUMENTED; independent review pending |
| Registry export digest preimage | Exact profile and field exclusion supplied | DOCUMENTED; no export calculated |
| V006/V702/V703/V705 predicates distinct | Dispatch and co-occurrence rules supplied | DOCUMENTED; no diagnostic vectors |
| Registry source authority | Phase 79N only | DOCUMENTED; no full-ID set comparison |
| Golden-vector catalogue | Required record/state contract supplied | INCOMPLETE; no vectors generated |
| Evidence locator portability | Explicit environment gate | UNKNOWN |
| Attempt/retry/stop precedence | Deterministic priority table supplied | DOCUMENTED; no implementation |
| Six-table/T1–T8 compatibility | Preserved | DOCUMENTED; no runtime verification |

### 13.1 Conditions before another independent review

The next review should:
1. Independently check the decimal grammar against every acceptance-table row and calculate precision/scale edge cases.
2. Verify all V00–V11 names and scopes against the pinned Phase 79P file.
3. Check every diagnostic predicate and stage assignment against Phase 79P, especially V006/V702/V703/V705.
4. Check the registry digest preimage rule for exact field inclusion/exclusion and domain separation.
5. Review attempt precedence for completeness and consistency with Phase 79W correction/lifecycle semantics.
6. Confirm no change to Phase 79G six-table/T1–T8 definitions.
7. Keep registry export and golden-vector calculation as pending artifacts, not implied completed work.
8. Reassess freeze only after independent acceptance and a separate decision.

**This document does not declare the schema frozen or the validator ready.**

---

## 14. Authorization and protected-boundary statement

Phase 80A is documentation-only. It does not authorize:
- source or test creation/modification;
- registry export generation or fixture/golden-vector artifact creation;
- local worktree or target-Mac preflight;
- environment or filesystem probes;
- SQLite/database or artifact-root creation;
- filesystem writes, fault injection or crash testing;
- test execution, replay jobs, provider calls or live trace ingestion;
- shadow operation, pilots, benchmarks or experiments.

Protected components remain unchanged: OpenAI-specific executor, aggregator and frozen pilot artifacts; C1 executor; provider-agnostic interfaces; fixed `FourConditionRunner`; checkpoint and budget infrastructure; experiment ledger; unrelated research; and all untracked/ignored files.

No cleanup, overwrite, reset or repository-wide mutation is performed.

---

## 15. Relationship to primary RAS research

Replay persistence remains supporting offline-evaluation infrastructure. The central research question remains whether an orchestrator can adaptively select or switch execution architectures using task requirements and runtime observations to improve task success while controlling computational cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery investigation and adaptive RAS policy comparisons remain separate research layers. This amendment establishes no empirical effectiveness and no literature novelty.

---

## 16. Conclusion and next phase

**Phase 80A conclusion:** The eight Phase 79Z findings now have explicit corrective normative text. The decimal grammar admits valid fractions below one while rejecting non-canonical zero and trailing-zero forms; precision and scale are defined; Phase 79P stages are restored without relabeling; registry export digest preimage is specified; V006/V702/V703/V705 are distinct; Phase 79N is the sole ID authority; evidence locator portability remains conditional; and attempt/retry/stop precedence is explicit.

**Decision:** GO for independent documentation review. HOLD schema freeze, validator implementation and all operational activity. No golden-vector values, registry export, tests or runtime evidence are claimed.

**Next phase:** **Phase 80B — Independent Review of Phase 80A Decimal Grammar, Validation-Stage Compatibility, Diagnostic Dispatch, Registry Digest and Attempt-Policy Completeness.** The review should challenge the corrected clauses independently and either accept them or issue a narrowly scoped follow-up amendment.

**Execution statement:** No source/test files, registry export, fixtures, manifest instances, golden-vector artifacts, databases, artifact directories, probes, capability tests, replay jobs, provider calls, shadow sessions, pilots, benchmarks or experiments were created or run.
