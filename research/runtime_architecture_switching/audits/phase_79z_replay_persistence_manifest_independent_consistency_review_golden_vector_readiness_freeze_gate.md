# Phase 79Z — Replay Persistence Manifest Independent Consistency Review, Golden-Vector Readiness and Freeze-Gate Reassessment

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent:** Phase 79Y — Replay Persistence Manifest Corrective Amendment  
**Review type:** Independent documentary consistency review; no implementation or execution  
**Decision:** GO for a corrective documentation amendment; HOLD manifest/schema freeze, validator implementation and all operational activity

---

## 1. Executive decision

Phase 79Y materially improves the replay-persistence package contract, but this independent review finds unresolved normative inconsistencies. The most consequential are:

1. The canonical decimal grammar rejects values that its own examples declare valid, including `1.2` and `0.25`.
2. Phase 79Y reassigns the meanings of the Phase 79P validation stages while simultaneously declaring Phase 79P stage meanings authoritative.
3. The registry export includes an `export_digest` field but does not define its digest preimage, leaving a self-referential or implementation-dependent identity.
4. Diagnostic dispatch omits the distinct Phase 79P V703 frozen-package-mutation condition and does not fully reconcile the generic V006 predicate with package-specific V702/V705 routing.
5. The requirement/test range table cites a Phase 79T inventory without pinning that source, although Phase 79N is the canonical registry authority.
6. Golden-vector inputs and expected package digests remain incomplete; the two supplied serializer examples are byte-consistent but do not establish package-digest correctness.
7. Evidence locator rules still depend on platform-specific symlink/hard-link semantics that are not established for the target environment.

These are specification defects or unresolved freeze evidence, not evidence of runtime implementation failure. The correct decision is **HOLD** on freeze and implementation. A narrowly scoped Phase 80A corrective amendment should resolve the normative conflicts before another independent review.

No source/test files, registry export, fixture, manifest instance, database, artifact directory or runtime evidence was created. No tests, probes, provider calls, replay jobs, benchmarks or experiments were run.

## 2. Review basis and exact source identities

The following files were freshly fetched from `research/race-v2-stochastic-simulator` for this review.

| Source | Blob SHA | Lines | Role |
|---|---|---:|---|
| Phase 79G | `1555f63498fbb861a3b02f9674fb524328109f8a` | 555 | Six-table and T1–T8 persistence authority |
| Phase 79N | `c425a51bdf931fc3aef536497b6d9994bc4922e7` | 436 | Canonical identifier registry |
| Phase 79P | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` | 404 | Validation stages and diagnostic predicates |
| Phase 79W | `082e6f01e48d9a658ff322ab1d92945aa28b4a5a` | 895 | Package identity, lifecycle and aggregation baseline |
| Phase 79X | `f58369c4c8d884aa1402f50d186bfd9f415339e3` | 504 | Independent review findings |
| Phase 79Y | `ad7505827ac7a4e3704e5bed95984e1b952b8a30` | 851 | Corrective amendment under review |

The Phase 79Y commit and blob identities are recorded as repository evidence in the preceding phase. This review independently re-fetched the exact branch paths and confirmed the blob identities above. The Phase 79T inventory cited by Phase 79Y §4.4 was not among the pinned normative sources and is not treated as authority.

### 2.1 Precedence applied

- Phase 79G controls the six-table/T1–T8 persistence contract.
- Phase 79N controls identifier allocation and meaning.
- Phase 79P controls validation-stage definitions, diagnostic predicates, severity and disposition.
- Phase 79W controls package identity and lifecycle, as amended only by explicit compatible later rules.
- Phase 79Y is a candidate amendment and cannot silently reassign higher-precedence definitions.

## 3. Finding register

| Finding | Severity | Area | Decision |
|---|---|---|---|
| F-79Z-01 | BLOCKER | Decimal grammar contradicts valid examples | Correct before freeze |
| F-79Z-02 | BLOCKER | Validation-stage namespace conflicts with Phase 79P | Correct before validator design |
| F-79Z-03 | HIGH | Registry export digest preimage undefined | Correct before export generation |
| F-79Z-04 | HIGH | V703 omitted and V006/V702 dispatch incomplete | Correct before diagnostic vectors |
| F-79Z-05 | HIGH | Registry range provenance points to unpinned Phase 79T | Pin or remove secondary authority |
| F-79Z-06 | HIGH | Golden-vector package is not yet calculable/reviewable | Complete before freeze |
| F-79Z-07 | HIGH | Evidence locator portability and hard-link detection unresolved | Environment gate remains open |
| F-79Z-08 | MEDIUM | Attempt stop/retry precedence needs a fully explicit decision table | Clarify before validator acceptance |

---

## 4. F-79Z-01 — Canonical decimal grammar is internally inconsistent

**Severity:** BLOCKER  
**Source:** Phase 79Y §6.2

Phase 79Y defines:

```text
decimal := "0" | positive | negative
positive := nonzero-integer [ "." fractional ]
negative := "-" nonzero-integer [ "." fractional ]
nonzero-integer := [1-9] { digit }
fractional := digit { digit } nonzero-digit
```

This grammar contradicts the examples in the same section:

- `1.2` is declared valid, but `fractional` requires an initial `digit`, then zero or more digits, then a final `nonzero-digit`; the shortest accepted fraction therefore has two digits.
- `0.25` is declared valid, but the grammar permits only the exact integer token `0` or a positive/negative value whose integer part begins with `1–9`. It does not admit a zero integer part followed by a fractional part.
- The negative grammar similarly excludes valid negative fractions between -1 and 0, such as `-0.25`, although no explicit example currently tests that case.

The grammar is therefore not a formal encoding of the stated examples. An implementation could follow the grammar and reject valid examples, or follow the examples and accept strings outside the grammar.

### Required correction

Replace the grammar with a complete sign/integer/fraction model that explicitly allows zero integer parts for nonzero fractions while rejecting numeric negative zero. At minimum, the corrected specification must distinguish:

- exact zero: `0`;
- positive integer: nonzero integer part;
- negative integer: minus plus nonzero integer part;
- positive fraction with integer part zero or nonzero;
- negative fraction with integer part zero or nonzero, provided the overall value is nonzero.

The fractional component must permit one or more digits and require the final digit to be nonzero, without requiring two digits. Include explicit valid and invalid cases for `0.2`, `0.25`, `-0.25`, `1.2`, `1.20`, `-0`, `-0.0`, and `0.0`.

The generic 38-digit precision rule also needs an exact counting definition: state whether leading integer zeroes and the mandatory zero before a decimal point count toward precision, and define scale as the number of fractional digits after canonical trailing-zero removal. The rule must be unambiguous for `0.25`, `0.0001`, and large integer values.

**Acceptance condition:** the grammar, examples, parser acceptance table and future vector cases describe one identical language. No decimal golden vector should be frozen before this is corrected.

---

## 5. F-79Z-02 — Phase 79Y reassigns Phase 79P validation-stage meanings

**Severity:** BLOCKER  
**Sources:** Phase 79P §3; Phase 79Y §14

Phase 79P assigns stable meanings to stages:

| Stage | Phase 79P meaning |
|---|---|
| V00 | Input boundary |
| V01 | Parse and canonical form |
| V02 | Schema version |
| V03 | Structural shape |
| V04 | Identity registry |
| V05 | Referential integrity |
| V06 | Coverage and semantics |
| V07 | Dependency graph |
| V08 | Environment and resource declarations |
| V09 | Authorization policy |
| V10 | Integrity and provenance |
| V11 | Static acceptance |

Phase 79Y §14 retains the same stage labels but changes several meanings:

- V03 becomes identifiers rather than structural shape.
- V04 becomes references/coverage rather than identity registry.
- V05 becomes dependencies rather than referential integrity.
- V06 becomes attempt/results semantics rather than coverage and semantics.
- V07 becomes fixture/evidence rather than dependency graph.
- V08 merges environment and authorization.
- V09 becomes integrity/provenance rather than authorization.
- V10 becomes lifecycle/aggregation rather than integrity/provenance.

This is not merely an expansion of checks inside a stage; it changes the stable stage taxonomy. The statement that Phase 79P stage meanings remain authoritative cannot simultaneously be true.

### Required correction

Preserve Phase 79P V00–V11 as the externally visible stage namespace. New checks may be defined as named subchecks or rule groups beneath those stages, without changing stage identity. For example, attempt/retry semantics can be placed under the existing coverage/semantics stage or another explicitly justified existing stage, but the mapping must not redefine V06.

If a new stage taxonomy is genuinely necessary, it requires a separately versioned taxonomy amendment with explicit compatibility and migration rules. Do not silently reuse the same V00–V11 labels with different meanings.

**Acceptance condition:** every diagnostic report's stage field resolves to the Phase 79P stage definition for the pinned taxonomy revision. A validator must never emit a stage label whose meaning depends on whether the reader consulted Phase 79P or Phase 79Y.

---

## 6. F-79Z-03 — Registry export digest is self-referential/underspecified

**Severity:** HIGH  
**Source:** Phase 79Y §4.2

The future registry export is required to contain an `export_digest` field. Phase 79Y does not define:

- which fields are included in the digest preimage;
- whether `export_digest` itself is excluded;
- which canonicalization profile serializes the export;
- whether the source commit and blob SHA are part of the digest preimage;
- how the export digest is encoded and verified.

If the digest covers the complete export including its own value, the definition is circular. If it excludes the field, that exclusion is currently implicit and implementation-dependent.

### Required correction

Define a versioned export canonicalization profile and a digest-preimage rule. The rule should state exactly which top-level field is removed (if any), preserve all other fields, define canonical JSON bytes, and specify lowercase SHA-256 hex encoding. The registry export's own digest must be distinct in name and domain from a package digest, fixture digest and source Git blob SHA.

Also define whether the source commit is required in addition to the source blob SHA. The blob SHA identifies content; the commit identifies the repository revision context. Both can be retained as provenance fields without conflating them.

**Acceptance condition:** two independent implementations can serialize the same export and derive exactly the same digest from a fully specified preimage.

---

## 7. F-79Z-04 — Diagnostic dispatch omits V703 and incompletely reconciles V006/V702

**Severity:** HIGH  
**Sources:** Phase 79P §6.1 and §6.8; Phase 79W §4.7; Phase 79Y §5

Phase 79P distinguishes:
- V006 — manifest digest mismatch;
- V702 — frozen manifest package digest mismatch;
- V703 — frozen package modified without a new revision;
- V705 — execution result references a different manifest digest.

Phase 79W explicitly retains V702 for a package's own digest mismatch, V703 for mutation of a frozen package without a new revision, and V705 for a results package bound to a different plan digest.

Phase 79Y's dispatch table maps legacy digest mismatch to V006, package's own digest mismatch to V702 and results-to-plan binding mismatch to V705, but it does not include V703. A frozen package whose content has changed while retaining its frozen revision is not necessarily the same condition as a package whose declared digest simply fails to match its current bytes. The two conditions must remain distinguishable where evidence supports that distinction.

There is also a wording gap: Phase 79P's V006 predicate is generic (“Manifest digest mismatch”), while Phase 79Y narrows it to a legacy pre-package format. Phase 79Y must make clear that this is an artifact/schema-version dispatch refinement, not a rewrite of the Phase 79P predicate.

### Required correction

Add an explicit V703 row with its exact Phase 79P predicate and a reliable way to establish the frozen baseline against which mutation is detected. Define diagnostic precedence when both V702 and V703 appear to apply, and whether they may be emitted together or one is a consequence of the other.

Retain V006 only for the precise legacy artifact/schema path where its original predicate applies. For package-schema-v1, route the package's own digest mismatch to V702 and the frozen-revision mutation condition to V703. Keep V705 exclusively for results-to-frozen-plan digest binding mismatch.

Do not infer V703 solely from a mismatch between a package's declared digest and its current bytes; that proves an integrity mismatch, not necessarily the historical fact that a previously frozen package was modified. The validator needs an independently pinned frozen baseline or provenance event.

**Acceptance condition:** diagnostic regression vectors distinguish at least (a) legacy V006, (b) package digest V702, (c) post-freeze mutation V703 and (d) plan/results binding V705, including combinations and precedence.

---

## 8. F-79Z-05 — Registry range table cites an unpinned secondary inventory

**Severity:** HIGH  
**Sources:** Phase 79N registry; Phase 79Y §2.2 and §4.4

Phase 79Y correctly states that Phase 79N is the sole authority for identifier allocation and meaning, but §4.4 describes its requirement/test ranges as the “previously recorded Phase 79T crosswalk inventory.” Phase 79T is not pinned in Phase 79Y's normative source table.

The table is a useful review aid, and the visible Phase 79N registry does contain the corresponding canonical requirement and test-case records. The problem is provenance: a frozen export cannot treat an unpinned secondary inventory as an independent authority or silently inherit possible omissions from it.

### Required correction

Either:
1. Remove the Phase 79T attribution and state that the ranges are a compact summary mechanically reconciled against the pinned Phase 79N registry; or
2. Pin Phase 79T by exact path, commit and blob SHA, explicitly mark it non-normative, and record that Phase 79N wins on every conflict.

The future export must enumerate every full canonical ID from Phase 79N rather than synthesize ranges as if ranges were allocated identifiers. The export review must check all five identifier classes, including fixtures, evidence classes and authorization classes, and preserve alias/deferred status.

**Acceptance condition:** the source of every exported ID is traceable to Phase 79N and the export's full-ID set is reconciled exactly against that file. No ID is inferred from a range alone.

---

## 9. F-79Z-06 — Golden-vector package is not yet ready for freeze

**Severity:** HIGH  
**Sources:** Phase 79N §6–7; Phase 79W §13; Phase 79Y §7

The two byte examples supplied in Phase 79Y are internally consistent at the simple JSON-object level:

- `RPS-VEC-CAN-014` input decodes to `{"b":2,"a":1}`; expected output decodes to `{"a":1,"b":2}`.
- `RPS-VEC-CAN-015` contains a duplicate `a` key and is correctly specified as a rejection.

These examples establish only a small serializer/parser behavior. They do not provide a complete TEST_PLAN package, a complete EXECUTION_RESULTS package, a package digest preimage, or any expected package digest. The remaining named vectors have placeholder descriptions rather than frozen input bytes. Phase 79Y itself correctly marks all of them SPECIFIED, not BYTES_CALCULATED or INDEPENDENTLY_REVIEWED.

### Required correction and vector work

Before freeze, the vector catalogue must include complete, frozen byte inputs and expected outcomes for:

1. Decimal positive/negative/fractional boundary cases after F-79Z-01 is corrected.
2. UTF-8 invalid byte sequences, Unicode scalar and surrogate-escape boundaries.
3. Integer boundaries and boolean/integer separation.
4. Package canonicalization, including null/missing distinction and exact digest preimage.
5. Package ID/revision/supersession identity.
6. Lifecycle legal and illegal governance transitions.
7. Attempt/retry/early-stop and correction/retry interleavings.
8. V006/V702/V703/V705 dispatch.
9. Evidence cardinality and locator rejection.
10. Registry export digest and exact full-ID closure.

Each vector must reference a real full Phase 79N fixture class ID, not a fabricated fixture ID. Vector IDs remain in the separate `RPS-VEC-*` namespace and must not be accepted as registry IDs. Each vector must identify the exact source contract blob SHA, expected canonical bytes, expected diagnostics and digest where applicable, calculation method and independent review state.

No expected digest should be invented or backfilled from an unverified implementation. The documented examples may remain as specification examples, but they are not a golden-vector suite.

**Acceptance condition:** every required vector is frozen, independently recalculated/reviewed, and traceable to the exact contract and fixture revisions. “Calculated” and “executed” remain separate states.

---

## 10. F-79Z-07 — Evidence locator policy remains environment-dependent

**Severity:** HIGH  
**Sources:** Phase 79Y §12; Phase 79G environment blockers

Phase 79Y requires relative paths under an approved disposable root, rejects traversal and symlink traversal by default, and requires verification of regular-file type, byte length and SHA-256. It also says to reject hard-link or alias behavior if it defeats the immutability policy.

The last requirement is not yet an executable portable rule. Filesystem APIs differ in how they expose link counts, file identity, mount boundaries, case sensitivity, path normalization and race-resistant resolution. A path-string check plus a later resolved-path check can also be vulnerable to time-of-check/time-of-use changes unless the implementation uses platform-appropriate descriptor-relative operations and revalidates identity.

### Required correction

Keep this as an explicit environment-dependent gate. Before claiming locator safety, specify the supported OS/filesystem profile and the exact mechanism for:
- opening and resolving beneath the approved root without following prohibited links;
- detecting or safely handling hard links and aliases;
- preventing path replacement between validation and read;
- checking regular-file identity and content after open;
- recording root-relative evidence without leaking unrelated host paths.

If a target platform cannot provide the required guarantee, fail closed or explicitly narrow the supported profile. Do not claim universal hard-link rejection.

**Acceptance condition:** an approved target-environment profile and a separate, authorized synthetic capability test establish the exact guarantees. This phase does not authorize or perform those checks.

---

## 11. F-79Z-08 — Attempt stop/retry precedence needs an explicit combined truth table

**Severity:** MEDIUM  
**Sources:** Phase 79Y §§8.3–8.7 and 11

Phase 79Y establishes sensible individual rules: retries require explicit policy, corrections block retries until resolved, maximum attempts are hard limits, and safety/authorization/package stop states take precedence. However, the combined interaction of:
- `stop_on_first_failure`;
- a FAIL status explicitly listed as retryable;
- `minimum_attempts` greater than the number of attempts already started;
- a package-level stop policy;
- an unresolved correction;
is not presented in one exhaustive truth table.

For example, §8.4 permits retrying FAIL only when explicitly listed and within the maximum. §8.5 says a first FAIL with `stop_on_first_failure = true` immediately prevents further attempts and stops the package according to its declared stop policy. The intended precedence appears to be that stop-on-first-failure overrides retryability, but the table should state this unambiguously and distinguish test-local stopping from package-wide stopping.

### Required correction

Add a decision table whose inputs include authoritative attempt head, correction state, authorization/safety state, package state, stop-on-first-failure, retryable status set, attempts started, minimum and maximum attempts, and package stop policy. For every combination class, define:
- whether a new attempt may start;
- whether the test is COMPLETE, INCOMPLETE or STOPPED;
- whether the package remains OPEN or becomes STOPPED;
- whether a minimum-attempt shortfall is recorded;
- whether the test outcome remains FAIL/INCONCLUSIVE/INVALIDATED.

Do not let policy completion convert a failed outcome to PASS or allow an unmet minimum to disappear.

**Acceptance condition:** one deterministic precedence function can be derived from the table without undocumented tie-breaking.

---

## 12. Cross-checks that passed at the documentation level

The following items were checked against the freshly fetched sources and did not reveal a new contradiction in this review:

1. **Normative source pins:** Phase 79Y's stated blob SHAs for 79G, 79N, 79P, 79W and 79X match the freshly fetched file blobs.
2. **Identifier namespace separation:** Phase 79Y correctly keeps `RPS-VEC-*` separate from Phase 79N requirement, test, fixture, evidence and authorization IDs.
3. **Evidence class versus instance:** Phase 79Y correctly distinguishes a Phase 79N evidence-class ID from a package-local evidence instance.
4. **Attempt/correction immutability:** the correction chain preserves original execution events/evidence and introduces a new adjudication head rather than rewriting history.
5. **Lifecycle authority:** current package lifecycle is external to immutable package bytes; the package itself cannot assert current authorization.
6. **Six-table boundary:** Phase 79Y explicitly preserves the six Phase 79G tables and does not silently add governance tables to the minimal replay store.
7. **T1–T8 boundary:** Phase 79Y does not redefine the eight transaction meanings.
8. **Execution boundary:** the amendment does not authorize source edits, tests, database creation, filesystem probes, replay, provider calls, shadow sessions, pilots, benchmarks or experiments.
9. **Primary RAS research scope:** replay persistence remains supporting evaluation infrastructure and does not replace adaptive runtime architecture selection/switching as the central research question.

These are documentary consistency checks only. They do not demonstrate implementation correctness or empirical behavior.

---

## 13. Golden-vector calculation readiness

| Area | Current state | Freeze readiness |
|---|---|---|
| Simple key-order byte example | Input/output hex specified and mutually consistent | Partial only |
| Duplicate-key rejection example | Input hex specified; expected rejection stated | Partial only |
| Decimal grammar | Contradictory; requires correction | BLOCKED |
| Unicode/parser vectors | Required families listed; complete bytes absent | BLOCKED |
| Package digest vectors | Full package bytes and expected digest absent | BLOCKED |
| Registry export vector | Export digest preimage undefined | BLOCKED |
| V703 mutation vector | Diagnostic dispatch incomplete | BLOCKED |
| Attempt/correction vectors | Families named; exhaustive byte/state cases absent | BLOCKED |
| Evidence locator vectors | Target filesystem semantics unknown | BLOCKED |
| Independent second review | Not performed | BLOCKED |

No vector has been promoted to BYTES_CALCULATED, INDEPENDENTLY_REVIEWED or EXECUTED by this phase. No golden-vector artifact was created.

---

## 14. Freeze-gate reassessment

| Gate | Decision | Reason |
|---|---|---|
| Phase 79Y documentary consistency | <span>FAIL — corrective amendment required</span> | F-79Z-01 and F-79Z-02 are blocking normative contradictions |
| Registry authority and closure | HOLD | Phase 79T provenance in range summary must be reconciled to pinned 79N |
| Diagnostic taxonomy | HOLD | V703 omission and stage/predicate routing need correction |
| Canonical scalar profile | HOLD | Decimal grammar and precision counting unresolved |
| Registry export identity | HOLD | Export digest preimage unspecified |
| Golden vectors | HOLD | Complete bytes, digests and independent review absent |
| Attempt/correction semantics | CONDITIONAL HOLD | Combined stop/retry truth table required |
| Evidence locator portability | HOLD | Target platform and filesystem unknown |
| Schema freeze | **NO-GO** | Multiple blocking/high findings remain |
| Validator implementation | **NO-GO** | Stage taxonomy and scalar/diagnostic contracts are not stable |
| Operational testing | **NO-GO** | No new authorization; target Mac/worktree remain uninspected |

### 14.1 What would permit the next review

A subsequent amendment must:
1. Close F-79Z-01 through F-79Z-08 with exact section-level corrections.
2. Preserve Phase 79P stage identity or formally version the taxonomy without reusing meanings.
3. Pin the source-of-truth registry and define the export digest preimage.
4. Preserve all Phase 79P diagnostic predicates, including V703.
5. Include a complete golden-vector calculation plan with frozen input/output bytes and independent review requirements.
6. Keep environment-dependent locator claims explicitly conditional until target facts are available.
7. Preserve all Phase 79G and Phase 79N boundaries.

---

## 15. Authorization and protected-boundary statement

This phase is documentation-only. It does not authorize:
- source or test creation/modification;
- registry export, fixture, manifest or golden-vector artifact creation;
- read-only local worktree or target-Mac preflight;
- environment probes;
- SQLite/database or artifact-root creation;
- filesystem writes, fault injection or crash testing;
- test execution, replay jobs, provider calls or live trace ingestion;
- shadow operation, pilots, benchmarks or experiments.

All protected components remain unchanged by this phase: OpenAI-specific executor/aggregator/frozen pilot artifacts, C1 executor, provider-agnostic interfaces, fixed `FourConditionRunner`, checkpoint and budget infrastructure, experiment ledger, unrelated research, and all untracked/ignored files.

---

## 16. Relationship to primary RAS research

Replay persistence remains supporting offline-evaluation infrastructure. The central research question remains whether an orchestrator can adaptively select or switch execution architectures using task requirements and runtime observations to improve success while controlling cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery investigation and adaptive RAS policy comparison remain separate. This review establishes no empirical effectiveness and does not establish literature novelty.

---

## 17. Conclusion and next phase

**Phase 79Z conclusion:** Phase 79Y is not ready for schema freeze. The independent review identified two blocking specification contradictions (decimal grammar and validation-stage reassignment), five high-priority closure items, and one medium-priority attempt-policy clarification. The simple key-order and duplicate-key examples are byte-consistent, but the golden-vector suite remains incomplete.

**Decision:** GO for a corrective documentation amendment only. HOLD schema freeze, validator implementation and all operational activity.

**Next phase:** **Phase 80A — Replay Persistence Manifest Normative Conflict Correction: Decimal Grammar, Stable Validation Stages, Export Digest and Diagnostic V703 Closure.** It should close the blocking/high specification defects first, then add the attempt decision table and explicit environment-dependent evidence gate. A later independent review should reassess the corrected contract before any vector package is frozen.

**Execution statement:** No code, tests, registry export, fixtures, manifest, golden-vector artifacts, databases, artifact directories, probes, capability tests, replay jobs, provider calls, shadow sessions, pilots, benchmarks or experiments were created or run.
