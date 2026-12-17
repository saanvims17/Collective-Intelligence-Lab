# Phase 79Q — Replay Persistence Manifest Schema-to-Registry Consistency Audit and Static Validation Decision Record

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Audit inputs fetched in this phase:** Phase 79G consolidated contract; Phase 79O manifest schema; Phase 79P validation taxonomy.  
**Additional registry input:** Phase 79N was referenced by the inputs, but the expected canonical registry path could not be retrieved during this audit. Accordingly, no claim is made that individual Phase 79N registry entries were independently verified.  
**Status:** Documentation-only consistency audit. No validator, manifest, registry, fixture, harness, source/test file, database, artifact directory or runtime evidence was created.

## 1. Executive decision

Phase 79Q audits the relationship between the consolidated replay-persistence contract, the logical manifest schema and the proposed static-validation rules. It identifies inconsistencies that must be resolved before a future manifest can be frozen or a validator implemented.

The audit is specification-level, not source-code, test-suite, environment or runtime verification. Phase 79G, 79O and 79P were freshly fetched. The referenced Phase 79N registry could not be fetched at its expected path; registry-level uniqueness and exact alias resolution therefore remain unverified.

**Decision:** GO for documentation reconciliation only. HOLD manifest freeze and validator implementation. NO-GO for source/test changes, fixture/harness/manifest creation, preflight, environment probes, capability tests, database/artifact creation or operational execution.

## 2. Audit scope and evidence standard

### 2.1 Questions

1. Does Phase 79O define a manifest whose fields are sufficient to represent Phase 79G's six-table and T1–T8 contract?
2. Does Phase 79P validate every normative field and relationship introduced by Phase 79O?
3. Are canonical requirement, test, fixture and evidence identifiers consistently defined and used?
4. Are static validity, authorization eligibility, environment qualification and execution outcomes unambiguously separated?
5. Are lifecycle, digest and immutable-result semantics coherent?
6. Can the current specifications be frozen without inventing registry entries or test evidence?

### 2.2 Evidence labels

- **VERIFIED-DOC:** directly checked in the freshly fetched specification text.
- **PARTIAL-DOC:** some relevant fields or rules exist, but the full normative mapping is absent or ambiguous.
- **UNVERIFIED-DEPENDENCY:** relies on a referenced document/registry not successfully retrieved in this audit.
- **DESIGN-GAP:** required rule is absent or insufficiently defined.
- **CONTRADICTION:** two normative statements cannot both be applied as written.
- **DEFERRED:** intentionally excluded by the first-slice contract.

A documentation check does not verify implementation or runtime behavior.

## 3. Inputs and provenance

| Input | Fetch result | Use | Limitation |
|---|---|---|---|
| Phase 79G consolidated contract | Retrieved; 555 lines | Six-table contract, T1–T8 and implementation boundary | No runtime validation |
| Phase 79O manifest schema | Retrieved; 355 lines | Header, requirement/test/fixture/evidence, environment and lifecycle fields | Logical schema only |
| Phase 79P validation taxonomy | Retrieved; 404 lines | Validation stages, diagnostics, error codes and acceptance checklist | Proposed rules only |
| Phase 79N canonical registry | Expected path returned NOT_FOUND | Registry references described by O/P | Exact registry contents not independently verified |

The failed Phase 79N retrieval is not evidence that no registry exists anywhere in the repository. It means only that the expected path was not available at the location queried. No replacement file was guessed.

## 4. Findings summary

| ID | Finding | Severity | Status |
|---|---|---|---|
| Q-01 | Test definition mixes plan metadata with execution status | HIGH | DESIGN-GAP |
| Q-02 | TEST_PLAN versus EXECUTION_RESULTS digest/lifecycle contract is incomplete | HIGH | DESIGN-GAP |
| Q-03 | Canonical registry dependency and exact ID resolution are not verifiable from fetched inputs | HIGH | UNVERIFIED-DEPENDENCY |
| Q-04 | Evidence identifiers are referenced without a fully specified namespace contract in the fetched schema | HIGH | PARTIAL-DOC |
| Q-05 | T1–T8 coverage table uses shortened IDs and does not prove canonical registry membership | HIGH | PARTIAL-DOC |
| Q-06 | Exact six-table schema assertions are described but not represented as a complete field-level manifest assertion model | HIGH | DESIGN-GAP |
| Q-07 | Static acceptance and execution eligibility outcomes need a more explicit two-axis decision model | HIGH | DESIGN-GAP |
| Q-08 | Fixture digest lifecycle and package digest composition need sharper immutability rules | MEDIUM | PARTIAL-DOC |
| Q-09 | Dependency graph ordering and external gate dependencies are not fully typed | MEDIUM | PARTIAL-DOC |
| Q-10 | Diagnostic taxonomy has unresolved classification/aggregation rules | MEDIUM | PARTIAL-DOC |
| Q-11 | Environment capability fields risk conflating declaration, observation and test evidence | HIGH | DESIGN-GAP |
| Q-12 | Result records need an explicit attempt identity and append-only correction model | MEDIUM | PARTIAL-DOC |
| Q-13 | Deferred scope is clearly documented and should remain excluded from first-slice denominator | INFO | VERIFIED-DOC |

## 5. Detailed findings and required dispositions

### Q-01 — Test definition mixes plan metadata with execution status

**Evidence:** Phase 79O's test-case record includes `execution_status`, with defaults NOT_CREATED in drafts and NOT_RUN in frozen plans. The same phase requires test plans and execution-results packages to be separate artifacts and says frozen plans are immutable.

**Issue:** A test definition is part of the plan; execution status is a result. Keeping mutable execution status in the test definition creates pressure to mutate a frozen plan after execution and duplicates status in the results package.

**Disposition:** Remove `execution_status` from the immutable test-case definition. The plan may declare `planned_disposition` such as INCLUDED or EXCLUDED_WITH_RATIONALE. Execution status belongs exclusively to result records. A frozen plan is unchanged by execution.

**Acceptance:** No execution-state field appears in the immutable test-definition schema; every execution status is attached to a result record referencing the frozen manifest and test-definition digests.

### Q-02 — Plan/results digest and lifecycle contract incomplete

**Evidence:** Phase 79O distinguishes TEST_PLAN and EXECUTION_RESULTS and gives the header a `package_digest` marked “Plan only”; it also defines separate lifecycle sets, but does not fully specify the result-package identity and digest fields.

**Issue:** An execution-results artifact needs its own immutable identity and digest while also binding to the exact plan digest. “Plan only” leaves the results package's own integrity mechanism underspecified.

**Disposition:** Define separate common package envelope fields and kind-specific fields:
- Both kinds have package ID, schema version, kind, created-at, provenance and package digest.
- TEST_PLAN binds contract and registry revisions and contains frozen test definitions.
- EXECUTION_RESULTS binds one exact plan ID/digest and contains append-only result records.
- Results-package digest is computed over its canonical content excluding its own digest field.
- A result record may be superseded by a new record; neither the original record nor the plan is rewritten.

**Acceptance:** Validator rejects a results package with no exact plan digest binding or a digest mismatch.

### Q-03 — Canonical registry cannot be independently verified

**Evidence:** Phases 79O and 79P refer to Phase 79N canonical requirement/test/fixture/evidence registries and alias rules. The expected Phase 79N file path was unavailable during this audit.

**Issue:** Exact uniqueness, domain coverage, legacy aliases, reserved IDs and the registry revision cannot be validated from the fetched documents alone.

**Disposition:** Keep registry-dependent checks NOT_EVALUATED until the authoritative Phase 79N path and revision are confirmed. Do not infer IDs or alias mappings from examples or shortened labels. Phase 79N's registry must be explicitly referenced by immutable revision/digest in any future plan.

**Acceptance:** A later audit fetches the exact registry document and verifies all primary IDs, aliases, namespace grammars, uniqueness and reserved identifiers. Until then, no manifest freeze.

### Q-04 — Evidence identifier namespace under-specified

**Evidence:** Phase 79O requires evidence specifications and refers to an evidence registry, but the fetched schema does not define an explicit evidence-ID grammar alongside requirement, test and fixture IDs.

**Issue:** A validator cannot reliably distinguish evidence IDs from free-form labels or establish uniqueness and alias behavior.

**Disposition:** Add a canonical evidence namespace in the registry specification, for example `RPS-EV-<DOMAIN>-<NNN>`, only after the registry owner confirms the namespace and reserves it. Until then, evidence references are unresolved symbolic identifiers and cannot pass registry validation.

**Acceptance:** Every evidence specification and evidence reference uses one registered immutable ID; no invented IDs are accepted.

### Q-05 — T1–T8 table uses shorthand IDs

**Evidence:** Phase 79O's T1–T8 table lists values such as JOB-001, TXN-001, LSE-001 and EVT-001/002 rather than the full canonical form described by the Phase 79N namespace convention.

**Issue:** Shorthand may be a display abbreviation, but the schema does not explicitly distinguish display labels from machine references. It also cannot establish that these entries exist in the authoritative registry.

**Disposition:** Require full canonical IDs in machine-readable manifest references. Human-readable tables may show a shortened display label only when an adjacent canonical-ID mapping is available and unambiguous. Do not create or assume missing registry records.

**Acceptance:** All T1–T8 mappings resolve to full canonical test IDs and requirement IDs in the pinned registry revision; aliases are not used as primary references.

### Q-06 — Exact six-table schema assertions lack a complete assertion model

**Evidence:** Phase 79O calls for exact six-table inventory, columns/affinities, constraints, foreign keys, indexes and migration bytes, but its generic test-case schema represents assertions as free-form strings. Phase 79P's error taxonomy does not define field-level schema-diff diagnostics.

**Issue:** Free-form prose is not enough for deterministic comparison of table names, column order/affinity/nullability/defaults, primary keys, unique constraints, foreign keys, checks, indexes and exact migration bytes.

**Disposition:** Add typed schema-expectation records to a future manifest revision:
- table inventory with exact expected names;
- per-column name, ordinal, declared affinity/type, nullability and default semantics;
- primary-key and unique-constraint tuples;
- foreign-key source/target columns and delete/update actions;
- check constraints and permitted status values;
- index name, uniqueness and ordered columns;
- explicit prohibition of `replay_releases` in the six-table first slice;
- migration identity and exact committed SQL-byte digest, when frozen.

The expected values must be sourced from the reconciled Phase 79G contract and later implementation plan, not invented in this audit.

**Acceptance:** Every schema invariant maps to a typed expectation and stable diagnostic; exact migration bytes are checked against a frozen reviewed digest, not a placeholder.

### Q-07 — Static acceptance and execution eligibility need separate axes

**Evidence:** Phase 79P defines overall static outcomes ACCEPTED/REJECTED/INCOMPLETE/INVALID_INPUT/NOT_EVALUATED. It also defines authorization diagnostics that may reject execution eligibility, while saying missing external authorization blocks execution and not necessarily review.

**Issue:** One overall status risks conflating “plan is structurally valid” with “plan is currently authorized to execute.”

**Disposition:** Report two independent decisions:
1. `static_validation_status`: ACCEPTED, REJECTED, INCOMPLETE, INVALID_INPUT or NOT_EVALUATED.
2. `execution_eligibility_status`: ELIGIBLE, INELIGIBLE, NOT_ASSESSED or EXPIRED.

Static validation can accept a well-formed plan while execution eligibility remains INELIGIBLE due to missing authorization or unapproved disposable root. Eligibility never grants permission; the external authorization controller remains authoritative.

**Acceptance:** A missing grant cannot turn a structurally valid plan into a misleading static schema failure, and static ACCEPTED can never be displayed as execution approval.

### Q-08 — Fixture and package digest lifecycle needs exact composition

**Evidence:** Phase 79O says NOT_CREATED fixtures have null digest and FROZEN fixtures require reviewed digest; it also says package digest includes referenced immutable fixture/test-definition digests. It does not fully specify whether planned-but-not-created fixtures can be part of a frozen plan or how unresolved fixture commitments are represented.

**Issue:** A frozen plan cannot bind exact fixture bytes that do not yet exist, while a draft plan may legitimately describe future fixtures.

**Disposition:** Permit symbolic fixture commitments in DRAFT/REVIEWED plans only. Before plan FROZEN, every execution-required fixture must be materialized, reviewed, hashed and bound to immutable bytes, or the plan must explicitly classify it as non-executable/deferred. Do not compute a plan digest that pretends unresolved fixture bytes are fixed.

**Acceptance:** Frozen executable plans have exact fixture content identities; unresolved fixture references block FROZEN status or are explicitly excluded from execution scope.

### Q-09 — Dependency graph lacks typed external prerequisites

**Evidence:** Phase 79O models test-to-test dependencies and gives a broad ordered execution sequence. It also requires authorization and disposable-root gates. It does not define a typed dependency object for external prerequisites such as environment qualification, authorization or fixture freeze.

**Issue:** A test-only DAG cannot express all prerequisites without embedding opaque strings in preconditions.

**Disposition:** Introduce typed prerequisite nodes: TEST_CASE, FIXTURE, AUTHORIZATION, ENVIRONMENT_CAPABILITY and MANIFEST_GATE. Each node has stable identity, required status and evidence reference. The execution graph remains acyclic; test execution requires all relevant prerequisite nodes to satisfy their exact predicates.

**Acceptance:** No write-capable test can be topologically scheduled before its authorization, environment and disposable-root prerequisites are satisfied.

### Q-10 — Diagnostic aggregation needs stable blocking rules

**Evidence:** Phase 79P defines severity and diagnostic codes but some codes say REJECT while others say “REJECT execution eligibility”; stage-level NOT_EVALUATED and overall outcomes are described without a complete aggregation table.

**Issue:** Two validators could produce different overall statuses for the same diagnostic set, especially when static validity passes but authorization eligibility fails.

**Disposition:** Define aggregation independently for each axis:
- Static status is REJECTED if any FATAL/ERROR/HIGH diagnostic is classified as static-blocking; INCOMPLETE if mandatory static inputs are unavailable without a known contradiction; ACCEPTED only if every mandatory static stage is evaluated with no blocking diagnostics.
- Execution eligibility is INELIGIBLE if a required grant/capability/root condition is absent, expired, revoked or mismatched; NOT_ASSESSED if not requested/evaluated; ELIGIBLE only if all independent external gates affirm the exact scope.
- MEDIUM/LOW/INFO do not block unless a versioned rule explicitly promotes them.

**Acceptance:** The same diagnostic set always yields the same two-axis result; a static error never masquerades as a runtime FAIL.

### Q-11 — Environment declaration versus observation is conflated

**Evidence:** Phase 79O environment profile has fields such as atomic_publish_capability with VERIFIED/NOT_VERIFIED/UNSUPPORTED and evidence_refs. Phase 79P says environment facts must be evidenced or UNKNOWN, but does not distinguish a declared expectation from an observed capability test result.

**Issue:** A manifest author could populate VERIFIED based on assumption or documentation without an authorized capability test.

**Disposition:** Separate:
- `expected_capability` in the plan (REQUIRED, OPTIONAL, NOT_REQUIRED);
- `observed_capability_status` in an environment evidence record (UNKNOWN, VERIFIED, UNSUPPORTED, FAILED);
- `verification_method`, evidence ID, environment identity and authorization reference.

Only an approved capability test or independently accepted evidence can set observed status VERIFIED. OS names and static documentation are not sufficient.

**Acceptance:** Static plan validation checks only that expectations are coherent. Environment qualification remains NOT_ASSESSED until separately authorized evidence exists.

### Q-12 — Result attempt identity and append-only semantics incomplete

**Evidence:** Phase 79O lists retry/attempt index and append-only result records, but does not define a stable result-record ID, attempt identity scope or uniqueness key.

**Issue:** Retries and superseding corrections may be confused, duplicated or overwritten.

**Disposition:** Each result record must have a stable unique result ID, test-case ID, execution session ID, attempt number, manifest digest, test-definition digest, start/end, status, evidence digest and optional supersedes-result ID. A correction creates a new result ID. Attempts are append-only and ordered by an explicit sequence within an execution session.

**Acceptance:** Duplicate result identity is rejected; a superseding record references an existing prior record and does not mutate it.

### Q-13 — Deferred scope is consistently excluded

**Evidence:** Phase 79G and Phases 79O/79P explicitly defer multi-partition scheduling, dispatch, release registry, garbage collection, distributed coordination, cloud/network filesystems, backup/restore and live provider/shadow/pilot work.

**Disposition:** Preserve these exclusions. They are not first-slice coverage gaps and cannot be introduced through a manifest extension without a contract amendment and new authorization.

**Acceptance:** The first-slice denominator includes only approved six-table/T1–T8 requirements.

## 6. Cross-document consistency matrix

| Topic | Phase 79G | Phase 79O | Phase 79P | Audit conclusion |
|---|---|---|---|---|
| Six tables | Normative | Referenced | Partial schema diagnostics | Add typed schema expectation model |
| T1–T8 | Normative transactions | Generic coverage table | Static acceptance table | Reconcile full canonical IDs |
| Plan/results separation | Not primary concern | Declared | Partial lifecycle rules | Separate digests and status fields |
| Requirement/test/fixture IDs | Contract references | Depends on 79N | Depends on 79N | Registry fetch unresolved |
| Evidence IDs | Evidence requirements | Registry referenced | Evidence codes | Namespace needs explicit contract |
| Static vs authorization | No execution grant | External grant required | Two outcomes described in prose | Formal two-axis status |
| Environment capabilities | Platform assumptions | Profile fields | Evidence requirement | Separate expectation from observation |
| Fixtures/digests | Immutable artifacts | NOT_CREATED/FROZEN | Digest errors | Freeze prerequisites need clarification |
| Results | Transaction/evidence semantics | Separate package intended | Result record taxonomy | Stable result ID/attempt scope needed |
| Deferred scope | Explicit | Explicit | Explicit | Consistent; retain exclusions |

## 7. Required amendment set before manifest freeze

The following are mandatory, in priority order:

1. Remove execution status from immutable test-case definitions; keep it in results only.
2. Define common package envelope and distinct TEST_PLAN/EXECUTION_RESULTS digest binding.
3. Retrieve and pin the authoritative Phase 79N registry revision; verify all canonical IDs and aliases.
4. Define and reserve the evidence identifier namespace.
5. Replace shorthand IDs in normative mappings with full canonical references.
6. Add typed six-table schema expectation records.
7. Formalize separate static-validation and execution-eligibility outcomes.
8. Define fixture freeze requirements and package digest composition.
9. Add typed external prerequisite nodes to the dependency graph.
10. Specify deterministic diagnostic aggregation.
11. Separate environment expectations from observed capability evidence.
12. Define stable append-only result IDs and attempt identity.

No amendment in this list is implemented by Phase 79Q.

## 8. Revised static decision model

A future report must display two independent axes:

| Axis | Values | Meaning |
|---|---|---|
| Static validation | ACCEPTED, REJECTED, INCOMPLETE, INVALID_INPUT, NOT_EVALUATED | Whether the manifest package is structurally and semantically valid |
| Execution eligibility | ELIGIBLE, INELIGIBLE, NOT_ASSESSED, EXPIRED | Whether external authorization/environment/root prerequisites currently permit the requested execution scope |

Additional execution outcomes are separate and only exist after authorized execution:
- NOT_RUN
- BLOCKED
- PASS
- FAIL
- INCONCLUSIVE
- INVALIDATED

No status may be promoted across axes. Static ACCEPTED does not imply execution eligibility. Execution eligibility does not imply tests passed.

## 9. Readiness and authorization disposition

| Activity | Current disposition |
|---|---|
| Documentation reconciliation | GO |
| Phase 79N registry verification | BLOCKED on authoritative path/revision retrieval |
| Manifest freeze | HOLD |
| Validator implementation | HOLD |
| Manifest instance creation | NOT AUTHORIZED |
| Fixture/harness creation | NOT AUTHORIZED |
| Read-only repository preflight | NOT AUTHORIZED |
| Environment inventory/probes | NOT AUTHORIZED |
| SQLite/filesystem capability tests | NOT AUTHORIZED |
| Source/test modifications | NOT AUTHORIZED |
| Test execution/replay/provider calls | NOT AUTHORIZED |

The absence of authorization is not a technical failure. It is a separate governance condition.

## 10. Protected repository boundaries

All future work remains additive and replay-specific. Preserve existing OpenAI-specific executor/aggregator and frozen pilot artifacts; C1 executor and provider-agnostic interfaces; fixed `FourConditionRunner` and A/B/C/D semantics; experiment ledger; checkpoint manager/schema; shared budget guard; unrelated research; and all untracked/ignored files.

No source code or tests were changed. No local repository preflight, filesystem inspection, environment probe, database/artifact directory creation, validator execution, test run, replay, provider call, shadow session, pilot, benchmark or experiment was performed in this phase.

## 11. Relationship to primary RAS research

Replay persistence is supporting infrastructure for reproducible offline evaluation. It does not replace or narrow the central Runtime Architecture Switching research question: adaptive selection and switching among execution architectures using task requirements and runtime observations while balancing success, cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery investigation and adaptive RAS policy comparison remain separate. This audit makes no claim of empirical reliability, causal benefit, policy effectiveness, implementation completion or literature novelty.

## 12. Phase conclusion and next step

Phase 79Q finds that the manifest/validator design is directionally coherent but not ready to freeze. The most important unresolved issues concern immutable plan/results separation, canonical registry verification, typed schema expectations, two-axis validation/eligibility, fixture freeze semantics, typed external prerequisites and evidence-backed environment capability records.

**Decision:** GO for documentation-only amendment work. HOLD manifest freeze and validator implementation. NO-GO for all source, fixture, harness, manifest-instance, environment and runtime activities pending separate authorization.

**Next phase:** Phase 79R — Replay Persistence Manifest Contract Amendment and Canonical Registry Reconciliation Plan. It will translate Q-01–Q-12 into a controlled document-level amendment plan, first resolving the registry source/revision and avoiding invented canonical IDs. No validator or manifest instance will be created.
