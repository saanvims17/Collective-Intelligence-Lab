# Phase 79R — Replay Persistence Manifest Contract Amendment and Canonical Registry Reconciliation Plan

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Inputs:** Phases 79G, 79N, 79O, 79P and 79Q, freshly retrieved from the target branch during this phase.  
**Status:** Documentation-only amendment plan. No prior document was rewritten; no manifest, validator, fixture, harness, source/test file, database or runtime artifact was created.

## 1. Executive decision

Phase 79R resolves a material provenance issue discovered after Phase 79Q: Phase 79N does exist on the target branch, but its actual filename differs from the path queried in Phase 79Q. The authoritative file is:

`research/runtime_architecture_switching/audits/phase_79n_replay_persistence_canonical_test_id_registry_contract_assertion_traceability.md`

Its fetched blob SHA is `c425a51bdf931fc3aef536497b6d9994bc4922e7`.

This registry explicitly defines canonical requirement, test-case, fixture, evidence and authorization identifier grammars, domain codes, concrete entries, legacy aliases, and T1–T8 traceability. Consequently, Phase 79Q findings Q-03, Q-04 and Q-05 require correction: the registry is retrievable; evidence IDs are defined; and full canonical IDs exist in Phase 79N. Remaining concerns are narrower: the manifest must pin the correct registry revision, use full IDs in machine references, and reconcile its execution-status/result-package semantics.

**Decision:** GO for document-level amendment planning. HOLD manifest freeze and validator implementation. NO-GO for preflight, environment inspection, probes, fixtures, harness, database/artifact creation, source/test changes, test execution or experiments.

## 2. Freshly fetched evidence and revision pins

| Document | Exact path | Blob SHA | Lines |
|---|---|---|---:|
| 79G | `research/runtime_architecture_switching/audits/phase_79g_replay_persistence_consolidated_contract_amendment_final_implementation_gate.md` | `1555f63498fbb861a3b02f9674fb524328109f8a` | 555 |
| 79N | `research/runtime_architecture_switching/audits/phase_79n_replay_persistence_canonical_test_id_registry_contract_assertion_traceability.md` | `c425a51bdf931fc3aef536497b6d9994bc4922e7` | 436 |
| 79O | `research/runtime_architecture_switching/audits/phase_79o_replay_persistence_requirement_coverage_closure_test_manifest_schema_specification.md` | `1eac9ba196417a041cdff86f701dc64a05cca45f` | 355 |
| 79P | `research/runtime_architecture_switching/audits/phase_79p_replay_persistence_manifest_validation_error_taxonomy_static_acceptance_checklist.md` | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` | 404 |
| 79Q | `research/runtime_architecture_switching/audits/phase_79q_replay_persistence_manifest_schema_registry_consistency_audit_static_validation_decision_record.md` | `310f3683edc22619bcaf63f461feff6c8539bc0b` | 316 |

These are document revisions fetched during this phase. No runtime state or local checkout state was inspected.

## 3. Phase 79Q correction register

| Phase 79Q finding | Revised status | Evidence and disposition |
|---|---|---|
| Q-03 Registry unavailable | CLOSED — path correction | 79N retrieved at the exact path above. Pin its blob SHA in any future plan. |
| Q-04 Evidence namespace absent | CLOSED — prior audit error | 79N defines `RPS-EV-<DOMAIN>-<NNN>` and ten evidence classes. Do not invent a new namespace. |
| Q-05 Canonical IDs missing/shortened | PARTIALLY CLOSED | 79N defines full canonical IDs. Short forms in summary tables are display notation; future machine references must use full IDs. |
| Q-01 Execution status in test definitions | OPEN | 79O still places `execution_status` inside the test-case record while also separating results into another artifact. |
| Q-02 Result-package digest contract | OPEN | 79O defines `package_digest` as “Plan only”; results reference the frozen plan digest but lack an equally explicit result-package digest envelope. |
| Q-06 Typed schema assertions | OPEN | 79N has a schema test/fixture catalogue, but expected table/column/constraint structures remain largely descriptive rather than a fully typed schema-expectation record. |
| Q-07 Two-axis outcomes | PARTIALLY OPEN | 79P prose distinguishes static acceptance and authorization eligibility, but the canonical report/status aggregation still needs an explicit two-axis schema. |
| Q-08 Fixture freeze semantics | PARTIALLY OPEN | 79O permits assigned NOT_CREATED fixture IDs and requires FROZEN fixture digests; clarify when a plan can be frozen but non-executable. |
| Q-09 Typed external prerequisites | OPEN | Dependency order is described, but authorization/environment/fixture gates are not fully represented as typed prerequisite nodes. |
| Q-10 Diagnostic aggregation | OPEN | Error dispositions mix static rejection and execution-eligibility rejection; formalize separate aggregation functions. |
| Q-11 Environment evidence | PARTIALLY OPEN | 79O capability fields and evidence refs exist; separate expected capabilities from observed, authorized evidence. |
| Q-12 Result identity/attempt model | PARTIALLY OPEN | 79O includes retry index and append-only intent; stable result ID and supersession identity need explicit schema. |

**Correction rule:** Phase 79Q remains a historical audit artifact. This phase does not rewrite it. The table above is the authoritative correction record for subsequent documentation.

## 4. Canonical registry reconciliation

### 4.1 Authoritative namespaces

Use the exact Phase 79N grammars:

| Class | Grammar |
|---|---|
| Requirement | `RPS-<DOMAIN>-<NNN>` |
| Test case | `RPS-TC-<DOMAIN>-<NNN>` |
| Fixture | `RPS-FX-<DOMAIN>-<NNN>` |
| Evidence | `RPS-EV-<DOMAIN>-<NNN>` |
| Authorization class | `RPS-AUTH-<CLASS>-<NNN>` |

Registered domains: CAN, SCH, JOB, LSE, TXN, EVT, ART, DUR, ISO and INT.

These are established by Phase 79N. The examples below are drawn from that registry; they are not newly assigned in 79R.

### 4.2 Exact canonical T1–T8 mappings

| Transaction | Requirement IDs | Test-case IDs |
|---|---|---|
| T1 | `RPS-JOB-001`–`003`; `RPS-TXN-001` | `RPS-TC-JOB-001`–`004`; `RPS-TC-TXN-001` |
| T2 | `RPS-LSE-001`–`003`; `RPS-TXN-002` | `RPS-TC-LSE-001`–`003`; `RPS-TC-TXN-002` |
| T3 | `RPS-LSE-004`, `RPS-LSE-005`; `RPS-TXN-003` | `RPS-TC-LSE-004`, `RPS-TC-LSE-005`; `RPS-TC-TXN-003` |
| T4 | `RPS-ART-001`, `002`, `004`; `RPS-TXN-008`; `RPS-INT-001`; `RPS-DUR-001`–`003` | `RPS-TC-ART-001`, `002`, `004`; `RPS-TC-TXN-009`; `RPS-TC-INT-001`; `RPS-TC-DUR-001`–`003` |
| T5 | `RPS-JOB-004`; `RPS-LSE-006`; `RPS-TXN-004`; `RPS-EVT-001`, `002` | `RPS-TC-TXN-004`; `RPS-TC-EVT-001`; `RPS-TC-LSE-006` |
| T6 | `RPS-TXN-005`; `RPS-EVT-003` | `RPS-TC-TXN-005`, `006`; `RPS-TC-EVT-002` |
| T7 | `RPS-JOB-005`, `006`; `RPS-TXN-006` | `RPS-TC-JOB-006`; `RPS-TC-TXN-007` |
| T8 | `RPS-JOB-006`; `RPS-LSE-006`; `RPS-TXN-007`; `RPS-EVT-004` | `RPS-TC-LSE-006`; `RPS-TC-TXN-008`; `RPS-TC-EVT-003` |

The table is normalized from the Phase 79N traceability section. It does not create new test cases or claim that any case has been implemented or run. The six-table schema requirements remain `RPS-SCH-001`–`006`; the exact test catalogue remains `RPS-TC-SCH-001`–`006`.

### 4.3 Evidence and authorization references

Use the registered evidence classes, including `RPS-EV-CAN-001`, `RPS-EV-SCH-001`, `RPS-EV-JOB-001`, `RPS-EV-LSE-001`, `RPS-EV-TXN-001`, `RPS-EV-EVT-001`, `RPS-EV-ART-001`, `RPS-EV-DUR-001`, `RPS-EV-ISO-001` and `RPS-EV-INT-001`.

Use authorization classes from 79N, including `RPS-AUTH-READ-001`, `RPS-AUTH-ENV-001`, `RPS-AUTH-DB-001`, `RPS-AUTH-FS-001`, `RPS-AUTH-CRASH-001`, `RPS-AUTH-CLEAN-001`, `RPS-AUTH-SRC-001` and `RPS-AUTH-EXEC-001`. These are scope labels, not grants.

## 5. Controlled amendment plan

### Amendment A — Immutable test-plan versus execution-results separation

**Source:** 79O sections 3, 6, 8 and 10.

Remove `execution_status` from the immutable test-case definition. The plan test record contains scenario, layer, transaction refs, fixtures, preconditions, steps, positive/negative assertions, dependencies, evidence specifications, authorization class references, resource limits and stop conditions.

Place execution status only in an execution result record. A result must reference the exact frozen plan digest and test-definition digest. The plan remains unchanged after any execution.

### Amendment B — Package envelope and digest semantics

Define a common package envelope for both package kinds: package ID, schema version, kind, creation metadata, provenance and package digest. TEST_PLAN contains the immutable plan and pins contract/registry revisions. EXECUTION_RESULTS contains result records and binds to one exact plan ID/digest.

Compute each package digest over its canonical package content excluding its own digest field. The results package must not replace or mutate the plan digest. A result record must reference the plan digest and exact test-definition digest used.

### Amendment C — Typed schema expectation records

Use existing canonical schema tests `RPS-TC-SCH-001`–`006` and fixtures `RPS-FX-SCH-001`–`005`. Define typed expectation objects for:
- exact six-table inventory;
- column name/order/type affinity/nullability/default;
- primary and unique keys;
- foreign-key source/target tuples and actions;
- CHECK constraints;
- index name, uniqueness and ordered columns;
- migration file identity and exact committed SQL-byte digest.

Do not invent expected SQL, column definitions or migration hashes in this phase. Values must be reconciled to the reviewed 79G contract and a future separately authorized implementation proposal. The first-slice schema remains exactly six tables; no `replay_releases` table is added.

### Amendment D — Two-axis validation report

Retain 79P static outcomes: ACCEPTED, REJECTED, INCOMPLETE, INVALID_INPUT and NOT_EVALUATED.

Add a separate execution-eligibility axis: ELIGIBLE, INELIGIBLE, NOT_ASSESSED and EXPIRED. This is an eligibility assessment, not a grant. The external authorization controller remains authoritative.

Static package acceptance must never imply execution permission. Execution eligibility must never imply a test PASS.

### Amendment E — Typed prerequisite graph

Represent prerequisites as typed nodes: TEST_CASE, FIXTURE, AUTHORIZATION, ENVIRONMENT_CAPABILITY and MANIFEST_GATE. Each node must have a stable reference, required predicate and evidence reference where applicable. The graph remains acyclic and deterministic. A write-capable test cannot be scheduled until all required external gates have been independently satisfied.

### Amendment F — Fixture freeze and plan lifecycle

A logical fixture ID may exist while bytes remain NOT_CREATED. A draft/review plan may describe that state. A FROZEN executable plan must bind every execution-required fixture to reviewed immutable bytes, version and digest. Alternatively, a frozen documentation-only plan must explicitly mark the unresolved fixture-dependent tests as non-executable/deferred; it cannot be represented as ready for execution.

No fixture bytes or digests are generated by this amendment plan.

### Amendment G — Environment expectation versus observation

Separate expected capability from observed capability:
- Plan: REQUIRED, OPTIONAL or NOT_REQUIRED.
- Evidence record: UNKNOWN, VERIFIED, UNSUPPORTED or FAILED.
- Observation includes method, environment identity, evidence ID and authorization reference.

A plan author cannot mark an environment capability VERIFIED. Only independently accepted, authorized evidence can establish that status.

### Amendment H — Result record identity and supersession

Each result record receives a stable result ID, test-case ID, execution-session ID, attempt number, plan digest, test-definition digest, exact fixture versions/digests, status, timestamps, evidence digests and optional supersedes-result ID. Corrections append a new result record and never rewrite history.

## 6. Error-taxonomy amendment plan

Phase 79P's existing code families remain stable; do not recycle or silently redefine codes. Amend the validator specification to clarify package-kind applicability and the two independent verdicts.

| Existing code | Required clarification |
|---|---|
| RPS-MAN-V406 | Applies to EXECUTION_RESULTS validation: PASS without mandatory evidence is invalid. It must not reject a TEST_PLAN merely because no result evidence exists yet. |
| RPS-MAN-V601–608 | Separate static declaration checks from external execution-eligibility assessment. |
| RPS-MAN-V604–607 | Emit execution-eligibility INELIGIBLE; do not conflate with structural manifest REJECTED unless the manifest itself violates a structural rule. |
| RPS-MAN-V701 | Split unavailable contract/registry revision into INCOMPLETE when evidence is missing but not contradictory; REJECTED when a supplied revision is invalid, mismatched or demonstrably inconsistent. Preserve code identity or allocate a new versioned code only through a formal taxonomy revision. |
| RPS-MAN-V702–706 | Define whether each applies to TEST_PLAN, EXECUTION_RESULTS or both, and which digest/provenance chain is checked. |

Severity alone must not determine both axes. Every diagnostic declares its applicable axis, package kind, blocking behavior and deterministic disposition. Do not infer an overall status from ambiguous labels such as `INCOMPLETE/REJECT`.

## 7. Manifest and validation lifecycle

The amended design must distinguish four stages:

1. **Document/registry validity:** the schema, registry, contract and canonical references are available and internally consistent.
2. **Static package validity:** the plan/results package passes deterministic structure, identity, referential, coverage, dependency and integrity checks.
3. **Execution eligibility:** an external authority independently confirms scope, expiry, resource limits and disposable environment prerequisites.
4. **Execution outcome:** authorized test execution creates append-only result records; PASS/FAIL/INCONCLUSIVE/etc. belong here only.

A plan may be statically ACCEPTED and execution INELIGIBLE. A result package may be structurally valid while containing BLOCKED or NOT_RUN cases. None of these states is interchangeable.

## 8. Amendment sequence and acceptance gates

| Order | Work item | Acceptance evidence |
|---:|---|---|
| 1 | Pin Phase 79N path and blob SHA | Exact file fetch and registry digest recorded |
| 2 | Correct Q-03/Q-04/Q-05 dispositions | Correction register in this phase |
| 3 | Normalize T1–T8 mappings | Every full ID resolves to 79N |
| 4 | Amend 79O test/result schema | No execution status in immutable test definitions; separate plan/results digest rules |
| 5 | Amend 79O fixture/environment/prerequisite semantics | Typed fields and fail-closed conditions |
| 6 | Amend 79P taxonomy | Package-kind applicability and two-axis aggregation |
| 7 | Cross-document re-audit | 79G/79N/79O/79P amended revisions agree |
| 8 | Freeze documentation baseline | Reviewer checklist passes; no unresolved high-severity contradictions |

No step in this table authorizes creating a manifest, validator, fixture, harness or runtime artifact.

## 9. Explicit non-goals and protected boundaries

This phase does not:
- create or validate a manifest instance;
- generate fixtures or expected digests;
- implement a validator or typed schema model;
- create a test harness or test files;
- perform read-only preflight or environment inventory;
- inspect local filesystem or repository state;
- run SQLite/filesystem probes or capability tests;
- create databases, artifact directories or disposable roots;
- modify source code or existing tests;
- execute replay, provider calls, shadow sessions, pilots, benchmarks or experiments.

Preserve the six-table contract and T1–T8 semantics. Preserve existing OpenAI-specific executor/aggregator and frozen pilot configuration/artifacts, C1 executor, provider-agnostic interfaces, fixed `FourConditionRunner`, experiment ledger, checkpoint manager/schema, shared budget guard, unrelated research and all untracked/ignored files. All future changes must be additive and replay-specific.

## 10. Relationship to primary RAS research

Replay persistence remains supporting infrastructure for reproducible offline evaluation. The primary research question remains adaptive runtime architecture selection and switching based on task requirements and runtime observations while balancing success, computational cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery study and adaptive RAS policy comparison remain distinct. This phase makes no claim of empirical reliability, causal benefit, implementation completion, policy effectiveness or literature novelty.

## 11. Phase conclusion and next step

Phase 79R corrects the registry-path error in 79Q, pins the actual Phase 79N revision, confirms that canonical evidence and authorization namespaces already exist, and defines a controlled amendment sequence for the remaining plan/results, schema, fixture, prerequisite, environment and validation-status inconsistencies.

**Decision:** GO for documentation-only amendment work. HOLD manifest freeze and validator implementation. NO-GO for all preflight, environment, fixture, harness, source/test and operational work pending separate explicit authorization.

**Next phase:** Phase 79S — Replay Persistence Manifest and Validator Specification Amendment Draft. It will produce the next document-only consolidated schema and validation amendment, using the pinned Phase 79N identifiers and explicitly retaining unresolved implementation values as TBD rather than inventing them.
