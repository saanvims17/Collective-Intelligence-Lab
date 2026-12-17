# Phase 79X — Replay Persistence Manifest Independent Review, Canonical Vector Reconciliation and Freeze-Gate Decision

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent:** Phase 79W — Replay Persistence Manifest Contract Final Amendment: Identity, Lifecycle and Aggregation Closure  
**Review type:** Independent documentation and cross-reference audit  
**Decision:** HOLD manifest/schema freeze and validator implementation; GO for a bounded corrective amendment  
**Execution status:** Documentation-only; no runtime or repository source/test activity

---

## 1. Executive decision

Phase 79X independently reviewed the final Phase 79W amendment against the pinned persistence contract, canonical identifier registry, diagnostic taxonomy, and preceding amendment/vector design. The review confirms that Phase 79W materially improves identity, lifecycle, result-chain, evidence, and validation semantics. It does **not** yet establish a freeze-ready, mechanically executable specification.

The six-table persistence contract and T1–T8 transaction inventory remain coherent at the documentation level. The Phase 79N identifier grammars and Phase 79P diagnostic predicates are largely preserved. Phase 79W correctly labels its `RPS-VEC-*` identifiers as a separate vector catalogue rather than Phase 79N registry IDs.

However, independent review found unresolved normative ambiguities and missing concrete evidence:

1. Canonical decimal-string syntax is not defined even though decimal values are permitted as strings.
2. Minimum-attempt, maximum-attempt, early-stop, retry and terminal non-execution rules can produce conflicting completion outcomes.
3. The legacy Phase 79P V006 digest diagnostic and package-level V702/V705 routing need an explicit boundary.
4. Package lifecycle snapshots, external governance events and immutable package digests need one unambiguous ownership rule.
5. Result correction chains need a more precise adjudication model, including the interaction between a correction and a later retry.
6. The vector catalogue specifies expected behaviors but does not yet contain frozen byte inputs, independently calculated expected canonical bytes, or reviewed digest values.
7. The registry crosswalk is described as complete, but the review did not find a mechanically exported, exhaustive, machine-checkable registry inventory in the amendment.
8. Several schema expectation fields remain intentionally unresolved and cannot be frozen as implementation facts.

**Decision:** retain Phase 79W as a reviewed amendment candidate, not as a frozen schema. Create a corrective Phase 79Y amendment and then repeat the independent freeze review. No source, test, database, fixture, harness, or runtime work is authorized by this phase.

---

## 2. Review scope, method and evidence limits

### 2.1 Documents reviewed

The following exact file revisions were fetched from the repository branch for this review.

| Source | Repository-relative path | File blob SHA |
|---|---|---|
| Phase 79G | `research/runtime_architecture_switching/audits/phase_79g_replay_persistence_consolidated_contract_amendment_final_implementation_gate.md` | `1555f63498fbb861a3b02f9674fb524328109f8a` |
| Phase 79N | `research/runtime_architecture_switching/audits/phase_79n_replay_persistence_canonical_test_id_registry_contract_assertion_traceability.md` | `c425a51bdf931fc3aef536497b6d9994bc4922e7` |
| Phase 79P | `research/runtime_architecture_switching/audits/phase_79p_replay_persistence_manifest_validation_error_taxonomy_static_acceptance_checklist.md` | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` |
| Phase 79U | `research/runtime_architecture_switching/audits/phase_79u_replay_persistence_manifest_contract_amendment_identity_lifecycle_digest_results_semantics.md` | `594438736b7fe4586fa0718589f7047dc62a38c3` |
| Phase 79V | `research/runtime_architecture_switching/audits/phase_79v_replay_persistence_manifest_amendment_consistency_audit_canonical_validation_vector_design.md` | `b9c81e26301ab383ebc18d616f7e8f9abfc630e9` |
| Phase 79W | `research/runtime_architecture_switching/audits/phase_79w_replay_persistence_manifest_contract_final_amendment_identity_lifecycle_aggregation_closure.md` | `082e6f01e48d9a658ff322ab1d92945aa28b4a5a` |

The Phase 79W commit recorded in the preceding phase is `8f724e9ce612511c6b6d66958492f36cf9724ced`. Blob hashes identify the file contents; commit hashes identify repository history. Both are retained where available.

### 2.2 Review method

The review used four passes:

1. **Authority pass:** compare Phase 79W against the normative precedence declared in Phase 79G, 79N and 79P.
2. **Identifier and diagnostic pass:** compare canonical ID grammars, actual registry examples, diagnostic code predicates and vector namespace ownership.
3. **Semantic pass:** inspect canonicalization, package identity, lifecycle, attempts, retries, corrections, evidence, aggregation and validation-axis boundaries for contradictions or underspecification.
4. **Freeze-readiness pass:** distinguish design completeness from concrete vectors, schema facts, environment evidence and external authorization.

This is a documentation review of the fetched files. It is not a repository-wide source audit, local worktree audit, schema introspection, runtime test, target-Mac preflight, or empirical capability verification.

### 2.3 Evidence labels

- **CONFIRMED-DOCUMENT:** directly present in a reviewed source document.
- **REVIEW-FINDING:** a contradiction, ambiguity or missing normative rule identified by comparison.
- **NOT-ESTABLISHED:** evidence required for freeze or implementation was not present in the reviewed documents.
- **DEFERRED-BY-CONTRACT:** deliberately excluded from the first persistence slice; not a coverage defect.

No claim in this document should be interpreted as proof that a source implementation, test, manifest instance, fixture, or runtime artifact exists.

---

## 3. Authority and scope reconciliation

### 3.1 Normative precedence accepted

The following authority order is accepted:

1. **Phase 79G:** six-table persistence contract, T1–T8, transaction boundaries, job/partition/attempt state machines, fencing and immutable artifact semantics.
2. **Phase 79N:** canonical requirement, test-case, fixture, evidence-class and authorization-class identifiers and meanings.
3. **Phase 79P:** diagnostic identifiers, exact predicates, severity and disposition.
4. **Phase 79W:** proposed amendment to the manifest package contract, only where it does not contradict the three preceding authorities.
5. **Phase 79U and 79V:** prior draft and audit/vector-design history; superseded only to the extent a later amendment explicitly and validly resolves a finding.

Phase 79W does not replace the primary RAS research question. Replay persistence remains supporting evaluation infrastructure. Fixed C1/C2 causal work, partial-execution recovery, and adaptive runtime architecture switching remain distinct research layers.

### 3.2 Six-table and transaction boundary

**CONFIRMED-DOCUMENT:** Phase 79G defines exactly these six tables:

1. `schema_migrations`
2. `replay_jobs`
3. `replay_partitions`
4. `replay_attempts`
5. `replay_outputs`
6. `replay_outbox`

The first slice excludes `replay_releases`, a release registry, an outbox dispatcher, multi-partition jobs, a scheduler, automatic garbage collection, distributed locks and cloud/network filesystem support.

Phase 79G also defines T1–T8, including initial job creation, lease acquisition/reclaim, attempt start, artifact publication, atomic output commit, uncertain-acknowledgement read-back, successful job close-out and terminal failure.

**Disposition: ACCEPT.** Phase 79W does not materially expand or replace this persistence boundary. The six-table contract and T1–T8 remain the implementation reference. Manifest-package tables or validator state must not be added to the six-table persistence schema as an unreviewed convenience.

---

## 4. Canonical identifier registry audit

### 4.1 Registry grammar

Phase 79N defines these identifier classes:

| Class | Canonical grammar | Example |
|---|---|---|
| Requirement | `RPS-<DOMAIN>-<NNN>` | `RPS-SCH-001` |
| Test case | `RPS-TC-<DOMAIN>-<NNN>` | `RPS-TC-SCH-001` |
| Fixture | `RPS-FX-<DOMAIN>-<NNN>` | `RPS-FX-CAN-001` |
| Evidence class | `RPS-EV-<DOMAIN>-<NNN>` | `RPS-EV-TXN-001` |
| Authorization class | `RPS-AUTH-<CLASS>-<NNN>` | `RPS-AUTH-DB-001` |

The reviewed registry defines domains CAN, SCH, JOB, LSE, TXN, EVT, ART, DUR, ISO and INT. It includes evidence classes such as `RPS-EV-CAN-001`, `RPS-EV-SCH-001`, `RPS-EV-TXN-001`, and authorization classes such as `RPS-AUTH-READ-001`, `RPS-AUTH-ENV-001`, `RPS-AUTH-DB-001`, `RPS-AUTH-FS-001`, `RPS-AUTH-CRASH-001`, `RPS-AUTH-CLEAN-001`, `RPS-AUTH-SRC-001` and `RPS-AUTH-EXEC-001`.

Phase 79W correctly requires full canonical IDs in serialized primary references and allows short forms only in explanatory prose.

**Disposition: ACCEPT.** No evidence was found that Phase 79W intentionally minted new requirement, test, fixture, evidence-class or authorization-class IDs.

### 4.2 Vector IDs are a separate namespace

Phase 79W explicitly defines `RPS-VEC-CAN-NNN`, `RPS-VEC-DIG-NNN`, `RPS-VEC-ID-NNN`, `RPS-VEC-LC-NNN`, `RPS-VEC-AUTH-NNN`, `RPS-VEC-RES-NNN` and `RPS-VEC-DIAG-NNN) as vector-catalogue identifiers, not Phase 79N registry IDs or fixture IDs.

**Disposition: ACCEPT WITH CONTROL.** Keep vector IDs separate. A vector ID must not be accepted as a test-case ID, fixture ID, evidence-class ID or authorization-class ID. If a vector requires frozen input bytes, that input must resolve to a Phase 79N fixture class plus a versioned package-local fixture record, or to a separately governed vector-catalogue artifact. The vector identifier itself is not evidence that the input exists.

### 4.3 Crosswalk completeness remains unproven

Phase 79W requires every in-scope requirement, test, fixture, evidence class and authorization class to resolve against the pinned registry. That rule is sound. However, a normative statement that the crosswalk is complete is not itself a mechanically checkable export of every registry row and alias.

**Finding F-79X-01 — Registry export and closure evidence missing**

- **Severity:** HIGH
- **Evidence:** Phase 79N contains the canonical registries and traceability tables; Phase 79W specifies the crosswalk validation rules.
- **Problem:** The reviewed package amendment does not include a frozen, exhaustive machine-readable registry export or a reviewed export digest. The exact registry source is pinned, but the proposed crosswalk's completeness cannot be independently recomputed from a compact summary.
- **Disposition:** AMEND.
- **Required correction:** Phase 79Y must define a deterministic registry extraction format and a closure assertion that compares every registry ID, class, domain, alias and disposition against the TEST_PLAN crosswalk. It must not invent new IDs or silently omit deferred entries.
- **Freeze impact:** Blocking.

---

## 5. Phase 79P diagnostic taxonomy audit

### 5.1 Predicate checks

The following Phase 79P predicates were checked against the Phase 79W references:

| Code | Phase 79P predicate | Phase 79W usage reviewed | Disposition |
|---|---|---|---|
| `RPS-MAN-V003` | Duplicate object key detected | Duplicate root/nested keys | ACCEPT |
| `RPS-MAN-V004` | Canonical serialization cannot be produced under declared version | Canonicalization failure | ACCEPT |
| `RPS-MAN-V005` | Non-finite or unsupported identity-bearing numeric value | Unsupported number forms | ACCEPT |
| `RPS-MAN-V006` | Manifest digest mismatch | Legacy taxonomy entry retained; package digest separately routed | CLARIFY |
| `RPS-MAN-V101`–`V107` | Schema/structure predicates | Required fields, types, enum/schema, unknown fields and limits | ACCEPT |
| `RPS-MAN-V201`–`V208` | Identifier/reference predicates | Grammar, duplicates, domain, registry, dangling refs and aliases | ACCEPT |
| `RPS-MAN-V301`–`V309` | Coverage/test semantics | Requirement mapping and test semantics | ACCEPT |
| `RPS-MAN-V401`–`V408` | Fixture/evidence predicates | Fixture version/digest, evidence schema and result evidence | ACCEPT |
| `RPS-MAN-V501`–`V506` | Dependency/execution-plan predicates | Unknown nodes, cycles, ordering and layer compatibility | ACCEPT |
| `RPS-MAN-V601`–`V608` | Environment/authorization predicates | Unknown capability, unsupported claims, authorization, root and self-assertion | ACCEPT |
| `RPS-MAN-V701`–`V706` | Integrity/provenance predicates | Source revision, package digest, immutability, validator revision, plan binding and supersession | ACCEPT |

The full canonical serialized diagnostic spelling with the `RPS-MAN-` prefix is correct. The exact Phase 79P severity and disposition remain authoritative; a later amendment must not redefine them by paraphrase.

### 5.2 V006 versus V702/V705 boundary

**Finding F-79X-02 — Digest diagnostic routing is not fully closed**

- **Severity:** MEDIUM
- **Evidence:** Phase 79P defines V006 as “Manifest digest mismatch”; V702 as “Frozen manifest package digest mismatch”; V705 as “Execution result references a different manifest digest”. Phase 79W routes a package's own digest mismatch to V702 and a results-to-plan digest mismatch to V705.
- **Problem:** Phase 79W preserves V006 in the canonical taxonomy list but does not state whether V006 is retained only for a legacy pre-package manifest format, applies to a distinct non-package manifest digest, or is an alias prohibited for package schema v1. This can lead two validators to emit different codes for the same malformed digest.
- **Disposition:** AMEND.
- **Required correction:** State an explicit diagnostic dispatch table by artifact kind and validation stage. For TEST_PLAN and EXECUTION_RESULTS package schema v1, package's own frozen digest mismatch must map to V702; a result package bound to the wrong frozen plan digest must map to V705. V006 must retain its exact Phase 79P predicate but must not be emitted for either of those package-schema-v1 conditions unless Phase 79P is explicitly versioned and amended.
- **Freeze impact:** Blocking for diagnostic conformance vectors.

### 5.3 Other diagnostic checks

- V105 is correctly used for strict-schema forbidden/unknown fields and reintroduced independent identity fields.
- V103/V608 are cited for an invalid self-asserted `AUTHORIZED` lifecycle; the validator must choose the precise predicate based on whether the defect is an unknown enum value or an authorization self-assertion.
- V701 must preserve the Phase 79P distinction between an unavailable pinned revision (INCOMPLETE) and a retrievable but mismatching revision (REJECT).
- V702 and V705 must remain distinct.
- V604/V605/V607/V608 remain external eligibility/safety failures; static validation must not manufacture an authorization grant.

**Disposition:** ACCEPT WITH THE CLARIFICATION ABOVE. Phase 79Y must include diagnostic regression vectors for every changed mapping and must preserve all original predicates and severities.

---

## 6. Canonicalization and package identity review

### 6.1 Accepted elements

The following Phase 79W decisions are internally consistent and accepted:

- One serialized `package_id` for both package kinds; no independent writable `manifest_id` or `results_package_id`.
- Immutable package revisions within a stable package lineage.
- Exact plan binding by package ID, revision and digest.
- Separate canonicalization domains for package JSON, replay request identity, migration SQL checksums and artifact bytes.
- Strict UTF-8 input, duplicate-key rejection, no Unicode normalization, sorted object keys and compact serialization.
- Arrays preserve declared order; set-like arrays require schema-defined sorting.
- Signed 64-bit integer-only JSON numeric values in package schema v1.
- Boolean/integer distinction.
- Fixed UTC timestamp shape with six fractional digits.
- Only the top-level `package_digest` is removed from the digest preimage.
- SHA-256 output encoded as 64 lowercase hexadecimal characters.

These rules are materially more deterministic than an unconstrained JSON serializer. They are not yet sufficient for implementation freeze.

### 6.2 Decimal-string grammar

**Finding F-79X-03 — Canonical decimal strings are undefined**

- **Severity:** HIGH
- **Evidence:** Phase 79W states that decimal quantities, ratios and monetary values must be represented as schema-defined canonical decimal strings.
- **Problem:** “Canonical decimal string” has no grammar. Implementations could disagree on leading zeros, plus signs, negative zero, trailing fractional zeros, exponent notation, decimal point requirements, scale, precision or permitted magnitude.
- **Disposition:** AMEND.
- **Required correction:** Either prohibit decimal strings entirely in package schema v1 unless a field has an explicit field-level grammar, or define a single grammar and field-level scale/precision rules. At minimum, define sign, integer-part grammar, fractional-part grammar, leading/trailing zero policy, negative-zero policy, exponent prohibition, maximum precision and maximum length. Include positive and negative byte vectors.
- **Freeze impact:** Blocking.

### 6.3 Unicode and JSON parser boundary

**Finding F-79X-04 — Unicode scalar and parser conformance needs executable vectors**

- **Severity:** MEDIUM
- **Evidence:** Phase 79W rejects unpaired surrogate code points and requires strict UTF-8, sorted keys and deterministic escaping.
- **Problem:** The rules are conceptually consistent, but the vector table does not provide actual byte sequences for escaped surrogate pairs, invalid surrogate escapes, control characters, non-ASCII keys, and key ordering across representative code points. The parser behavior for escaped surrogate code units must be stated at the JSON-token boundary, not inferred only from the decoded host-language string.
- **Disposition:** AMEND.
- **Required correction:** Add byte-level vectors for valid supplementary-plane characters, invalid/unpaired surrogate escapes, invalid UTF-8, escaped control characters, and key-order comparisons. State that the parser must reject lone surrogate escapes even if a host runtime permits them in strings.
- **Freeze impact:** Blocking for canonical-byte conformance, not for the high-level policy.

### 6.4 Timestamp exactness

**Disposition: ACCEPT WITH VECTOR REQUIREMENT.** The fixed UTC timestamp grammar and explicit sequence-based ordering are sound. The vector suite must include invalid calendar dates, invalid hour/minute/second ranges, missing or extra fractional digits, offsets other than Z, naive timestamps and leap-second notation. Timestamps must remain descriptive and must never replace sequence numbers or fencing generations.

### 6.5 Package revision and digest identity

**Disposition: ACCEPT WITH CLARIFICATION.** The pair `(package_id, package_revision)` expresses lineage order, while `(package_id, package_digest)` identifies exact content. A supersession reference using package ID plus digest can identify an exact predecessor if uniqueness is enforced. Phase 79Y must explicitly state that a digest lookup resolves to exactly one immutable package revision and that the revision/digest pair cannot be rebound. No branch name or mutable “latest” pointer may participate in trust decisions.

---

## 7. Attempt policy, retry and completion review

### 7.1 Existing model

Phase 79W defines:
- positive `minimum_attempts`;
- `maximum_attempts` greater than or equal to minimum;
- retryable terminal statuses;
- allowlisted terminal non-execution statuses;
- authorization recheck for write-capable retries;
- `stop_on_first_failure`;
- required evidence classes;
- default minimum/maximum of one, no retry and no non-execution waiver.

Attempt events use ATTEMPT_START and one terminal outcome. Test-level NOT_RUN, BLOCKED and SKIPPED_AUTHORIZATION dispositions are not attempt outcomes. A retry is a new attempt, not a correction.

### 7.2 Minimum-attempt and early-stop conflict

**Finding F-79X-05 — Attempt policy has ambiguous completion semantics**

- **Severity:** HIGH
- **Evidence:** Phase 79W permits `minimum_attempts > 1`, allows `stop_on_first_failure`, allows retryable terminal statuses, and defines policy completion using attempt policy or an allowlisted non-execution disposition.
- **Problem:** The document does not fully define what happens when a test has one terminal FAIL, `minimum_attempts = 2`, `stop_on_first_failure = true`, and no retry is allowed; nor whether the minimum means “must execute this many attempts” or “must make this many attempts available before policy completion”. A test may otherwise be impossible to complete or could be marked complete while violating its own minimum.
- **Disposition:** AMEND.
- **Required correction:** Define `minimum_attempts` as a hard minimum number of started attempts required for a normal policy-complete test, except where a separate, explicit terminal-stop rule supersedes it. Define the stop rule's precedence and the exact terminal test disposition used when execution halts before the minimum. Do not silently convert a failure into BLOCKED or SKIPPED_AUTHORIZATION. Define whether a test-level non-execution disposition is legal only before any attempt, as the current draft suggests.
- **Freeze impact:** Blocking.

### 7.3 Retry semantics

**Finding F-79X-06 — Retry authorization and status transition matrix needs closure**

- **Severity:** MEDIUM
- **Evidence:** Phase 79W requires retries to respect maximum attempts, retryable terminal status, authorization recheck, predecessor result and stop conditions.
- **Problem:** The draft does not fully specify how INVALIDATED differs from FAIL/INCONCLUSIVE for retry eligibility, whether an authorization recheck can revoke a previously eligible retry, and how a package-level STOPPED state interacts with an otherwise retryable test.
- **Disposition:** AMEND.
- **Required correction:** Define a complete matrix for PASS, FAIL, INCONCLUSIVE and INVALIDATED against retryable statuses; define authorization denial as a stop/eligibility outcome rather than an attempt result; define package STOPPED precedence over all remaining retries. A retry must never be inferred from a generic “transient” label.
- **Freeze impact:** Blocking for results aggregation.

### 7.4 COMPLETE aggregation

The statement that COMPLETE means “protocol complete”, not “all tests passed”, is accepted. However, the exact aggregation function must be deterministic over the frozen test set, attempt policy, terminal result chain, allowlisted non-execution disposition and package stop/invalidation state.

A required test with a terminal FAIL may be policy-complete if the retry policy is exhausted or no retry is permitted, but it must remain a failed test outcome. The package may be COMPLETE with failed tests only if every test is policy-complete and all required evidence and integrity checks pass. COMPLETE must not be treated as a success label.

**Disposition:** ACCEPT IN PRINCIPLE; aggregation truth table required in Phase 79Y.

---

## 8. Result correction and lifecycle governance review

### 8.1 Accepted model

The append-only result event model, contiguous package-local sequence, immutable event records, linear correction successor chain, and separation of retry from correction are accepted in principle. Corrections must not rewrite original evidence, reopen attempts, or create new attempts.

The separation between immutable package bytes and append-only governance events is also correct in principle.

### 8.2 Correction versus later retry

**Finding F-79X-07 — Correction and retry interaction is underspecified**

- **Severity:** HIGH
- **Evidence:** Phase 79W permits a terminal event followed by a linear correction chain and separately permits a new attempt after a retryable terminal outcome.
- **Problem:** The specification does not fully determine whether a retry may begin while a correction is pending, whether correcting FAIL to PASS invalidates a previously started retry, or how a corrected authoritative head participates in the retry policy. Two event histories could otherwise produce different final test adjudications.
- **Disposition:** AMEND.
- **Required correction:** Define one authoritative per-attempt adjudication head. Define whether a correction must be finalized before a subsequent retry is accepted. The safest default is to prohibit starting a retry while the prior attempt has an unresolved correction workflow; once corrected, recompute retry eligibility from the corrected authoritative head. If correction cannot be finalized, mark the test/package INCONCLUSIVE or STOPPED under a declared rule rather than guessing.
- **Freeze impact:** Blocking.

### 8.3 Lifecycle event ownership

**Finding F-79X-08 — Package lifecycle snapshot versus governance event needs one canonical source**

- **Severity:** MEDIUM
- **Evidence:** Phase 79W says lifecycle metadata may appear in the immutable package at publication, while lifecycle transitions are recorded in append-only governance events and the frozen package bytes are never edited.
- **Problem:** If the serialized package contains a field interpreted as its current lifecycle, it can become stale after REVIEWED, FROZEN or SUPERSEDED transitions. If it is only a publication-time snapshot, that meaning must be explicit and it must not be used as current authority.
- **Disposition:** AMEND.
- **Required correction:** Define the package's immutable lifecycle-at-creation/publication field as historical metadata only, or remove it from package schema v1. The current lifecycle must be derived exclusively from the validated append-only governance chain outside the immutable package bytes. Governance events must identify package ID, revision and digest and have their own immutable sequence/identity.
- **Freeze impact:** Blocking.

### 8.4 Package lifecycle aggregation

**Disposition: ACCEPT WITH DETAIL.** The OPEN, COMPLETE, STOPPED, INVALIDATED and SUPERSEDED states are a reasonable results-package lifecycle. Phase 79Y must specify event ordering, terminality, exact successor identity, and whether COMPLETE can be superseded only by a new package revision or by a distinct package lineage. INVALIDATED and SUPERSEDED remain terminal.

---

## 9. Evidence and vector catalogue review

### 9.1 Evidence model

Phase 79W correctly distinguishes registered evidence classes from package-local evidence instances. It also requires digest, byte length, opaque relative locator, producer result, test/session binding and privacy constraints.

**Disposition: ACCEPT WITH ADDITIONAL RULES.** Phase 79Y should define whether evidence instance IDs are globally unique within one results package or scoped to a result chain; define whether multiple evidence instances of the same class may attach to one result; and make the default one-result ownership rule machine-checkable. Locators must be validated after path resolution against the approved root, not only by string checks.

### 9.2 Vector inventory

The reviewed Phase 79W vector catalogue contains proposed families for:
- canonical input and serialization;
- package digest and identity;
- lifecycle;
- result attempts, corrections and aggregation;
- authorization;
- diagnostic dispatch.

The catalogue is a useful coverage design, but a vector name plus expected outcome is not a frozen vector.

**Finding F-79X-09 — Canonical vectors are catalogued, not materialized**

- **Severity:** HIGH
- **Evidence:** Phase 79W requires input bytes/structured fixtures, expected canonical bytes, expected SHA-256 only after independent calculation, exact source revisions and review status. The listed vectors mainly state mutations and expected behavior.
- **Problem:** No reviewed concrete byte-level golden vectors or independently verified digest outputs were established by the documentation audit.
- **Disposition:** AMEND / HOLD.
- **Required correction:** Phase 79Y must define a bounded golden-vector package with exact UTF-8 input bytes, expected canonical bytes, SHA-256 values, expected diagnostics and independent calculation/review records. Include both accepted and rejected cases. Do not invent expected digests or claim a vector passes until independently calculated and reviewed.
- **Freeze impact:** Blocking.

### 9.3 Vector-to-fixture traceability

A vector may reference a Phase 79N fixture class, but the vector identifier is not itself a fixture. Every executable test must pin the exact fixture version and digest. A vector with no frozen bytes remains a design case, not an executable test input.

**Disposition: ACCEPT WITH CONTROL.** Keep the vector catalogue separate from the registry and make each executable vector's fixture binding explicit.

---

## 10. Environment and repository evidence

### 10.1 Target environment

The earlier Phase 79T audit reported facts from a separate execution container, including Linux and particular Python/SQLite versions. Those observations are not evidence about the user's target Mac. Phase 79W correctly states that target OS/filesystem, Python/SQLite runtime, atomic no-replace publication, file/directory durability, clock behavior and local worktree state remain unresolved.

**Disposition: ACCEPT.** Target Mac environment and worktree remain UNKNOWN / NOT INSPECTED. No claim is made that the target machine is ready.

### 10.2 Repository and protected paths

The reviewed persistence design continues to protect:
- existing experiment database and `ExperimentLedger`;
- task-checkpoint manager/schema;
- C1 executor and provider-agnostic execution contracts;
- fixed `FourConditionRunner` and A/B/C/D semantics;
- budget guard and token accounting;
- OpenAI-specific executor, aggregator and frozen OpenAI pilot configuration;
- unrelated source/tests/configuration/artifacts and untracked/ignored files.

No local worktree, untracked/ignored path or target-Mac directory was inspected in Phase 79X.

### 10.3 Authorization boundaries

This phase authorizes only documentation review and a corrective documentation amendment. It does not authorize:
- read-only local worktree preflight;
- environment probes;
- source or test file changes;
- database or artifact-root creation;
- manifest or fixture materialization;
- harness creation;
- capability tests, fault injection or test execution;
- replay construction, provider calls, shadow sessions, pilots, benchmarks or experiments.

Previously recorded narrow synthetic capability-test authorization remains separate from this documentation phase. This review does not exercise it or broaden it.

---

## 11. Consolidated finding register

| Finding | Severity | Topic | Disposition | Freeze blocking |
|---|---|---|---|---|
| F-79X-01 | HIGH | Exhaustive registry export and closure evidence | AMEND | Yes |
| F-79X-02 | MEDIUM | V006 versus V702/V705 dispatch boundary | AMEND | Yes |
| F-79X-03 | HIGH | Canonical decimal-string grammar | AMEND | Yes |
| F-79X-04 | MEDIUM | Unicode/parser byte-level conformance vectors | AMEND | Yes |
| F-79X-05 | HIGH | Minimum attempts versus early stop/completion | AMEND | Yes |
| F-79X-06 | MEDIUM | Retry eligibility and package STOPPED interaction | AMEND | Yes |
| F-79X-07 | HIGH | Correction versus retry ordering/adjudication | AMEND | Yes |
| F-79X-08 | MEDIUM | Lifecycle snapshot versus governance source of truth | AMEND | Yes |
| F-79X-09 | HIGH | Golden canonical vectors not materialized/reviewed | AMEND / HOLD | Yes |

No finding authorizes changing the Phase 79G six-table contract, T1–T8, Phase 79N identifiers, or Phase 79P diagnostic predicates. Corrections should be additive clarifications to the manifest package model and vector catalogue.

---

## 12. Phase 79Y corrective amendment requirements

Phase 79Y should be a narrow, normative amendment with the following deliverables:

1. **Registry export and closure:** deterministic export of the exact pinned Phase 79N registry, all ID classes, aliases, domain membership, deferred dispositions and digest; crosswalk completeness assertion.
2. **Diagnostic dispatch:** exact artifact-kind/stage-to-code mapping, especially V006, V702 and V705, without changing Phase 79P predicates.
3. **Canonical strings and bytes:** decimal-string grammar or prohibition, Unicode parser requirements, timestamp boundary rules, exact package digest preimage and a golden-vector format.
4. **Attempt-policy truth table:** minimum attempts, maximum attempts, retryable outcomes, stop-on-first-failure, authorization denial, non-execution dispositions and policy completion.
5. **Correction/retry state machine:** one authoritative per-attempt head, correction authority, pending correction behavior and retry eligibility after correction.
6. **Lifecycle source of truth:** immutable package metadata versus external governance event chain; exact event identity, ordering and supersession.
7. **Aggregation truth table:** deterministic per-test and package outcomes; explicit statement that COMPLETE is protocol completion, not universal PASS.
8. **Evidence cardinality:** evidence-instance uniqueness, multiplicity, result binding, locator resolution and privacy.
9. **Golden-vector acceptance checklist:** concrete vectors with independent byte/digest review status, clearly separating specified, calculated, reviewed and executed states.

Phase 79Y must not claim vectors are executed merely because expected bytes have been calculated. Pure canonicalization vectors may be independently calculated as documentation artifacts; running a validator or capability test remains a separately authorized action.

---

## 13. Freeze-gate matrix

| Gate | Required condition | Phase 79X status |
|---|---|---|
| Normative precedence | 79G/79N/79P remain authoritative | <strong>PASS — DOCUMENTARY</strong> |
| Six-table/T1–T8 boundary | Exact names and transaction scope preserved | <strong>PASS — DOCUMENTARY</strong> |
| Canonical registry | Full ID grammars and vector namespace separation | <strong>PASS — DOCUMENTARY</strong> |
| Registry crosswalk | Exhaustive machine-checkable export and closure | <strong>OPEN</strong> |
| Diagnostic taxonomy | Exact dispatch, no predicate drift | <strong>OPEN</strong> |
| Canonical JSON | Complete byte-level rules and decimal grammar | <strong>OPEN</strong> |
| Golden vectors | Concrete input/canonical bytes/digests independently reviewed | <strong>OPEN</strong> |
| Attempt policy | No conflicting minimum/retry/stop outcomes | <strong>OPEN</strong> |
| Correction/retry | Deterministic adjudication and ordering | <strong>OPEN</strong> |
| Lifecycle | Immutable bytes and external governance source of truth | <strong>OPEN</strong> |
| Evidence | Cardinality, binding and locator rules complete | <strong>PARTIAL</strong> |
| Target environment | Actual target platform and filesystem evidence | <strong>UNKNOWN</strong> |
| Local worktree | Read-only collision/untracked/ignored-path preflight | <strong>NOT INSPECTED</strong> |
| External authorization | Specific operation grants and resource scope | <strong>NOT ASSESSED HERE</strong> |

**Freeze rule:** all normative gates must be closed by a reviewed amendment and all required documentary vectors must have an explicit reviewed status. Environment and authorization gates remain independent; a frozen schema does not grant permission to execute tests or modify the repository.

---

## 14. Final decision

### Accepted

- Phase 79W's package identity direction and immutable revision model.
- Strict JSON input and deterministic serialization direction.
- Full Phase 79N identifier grammar and separate vector namespace.
- Phase 79P diagnostic prefix and predicate preservation principle.
- Append-only result events and linear correction-chain direction.
- Separation of static validity, execution readiness, external eligibility and observed environment.
- Phase 79G six-table/T1–T8 persistence boundary.
- Protected repository and runtime boundaries.

### Requires amendment

F-79X-01 through F-79X-09, as recorded in the finding register.

### Gate outcome

- **GO:** Phase 79Y corrective documentation amendment.
- **HOLD:** manifest/schema freeze.
- **HOLD:** validator implementation based on the not-yet-frozen package schema.
- **NO-GO in this phase:** source/test edits, manifest/fixture/harness creation, DB/artifact writes, environment probes, capability tests, replay, provider calls, shadow/pilot/benchmark/experimental activity.

Phase 79W is retained as the latest amendment candidate but is not declared frozen or implementation-ready. Phase 79Y must close the nine findings and provide a revised freeze recommendation.

---

## 15. Relationship to primary RAS research

Replay persistence remains a supporting evaluation-infrastructure investigation. The central research question remains whether runtime orchestration can select and switch execution architectures using task requirements and runtime observations to improve success while controlling cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery investigation, and adaptive RAS policy comparison remain separate. This phase makes no empirical claim about adaptive RAS effectiveness and does not establish research novelty.

---

## 16. Phase conclusion and next step

**Phase 79X conclusion:** Independent documentation review confirms that the six-table persistence contract and identifier namespaces are preserved, but the manifest package contract is not ready to freeze. Nine findings require a bounded corrective amendment, and target-Mac/worktree evidence remains unknown.

**Next phase:** **Phase 79Y — Replay Persistence Manifest Corrective Amendment: Registry Closure, Canonical Golden Vectors, Attempt/Correction State Machines and Lifecycle Source of Truth.**

**Execution statement:** No source code or tests were created or changed. No test, probe, database, artifact directory, manifest instance, fixture, harness, replay job, provider call, shadow session, pilot, benchmark or experiment was created or run in this phase.
