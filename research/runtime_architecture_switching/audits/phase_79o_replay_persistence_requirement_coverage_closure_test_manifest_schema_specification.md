# Phase 79O — Replay Persistence Requirement Coverage Closure and Test Manifest Schema Specification

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Inputs:** Phase 79G consolidated persistence contract; Phase 79K capability-test authorization/isolation plan; Phase 79L readiness matrix; Phase 79M consistency audit; Phase 79N canonical identifier and traceability registry.  
**Status:** Documentation-only. No manifest instance, schema file, fixture, harness, source file, test file, database, artifact directory or runtime evidence was created.

## 1. Executive decision

Phase 79O defines the logical data contract for a future replay-persistence capability-test manifest and closes documentation-level traceability requirements for the synthetic vertical slice. It specifies package entities, required fields, identity and referential rules, validation order, lifecycle states, evidence linkage, authorization binding and publication semantics.

This is a logical schema specification, not an executable JSON Schema, validator, manifest instance or authorization grant.

**Decision:** GO for documentation-only refinement. NO-GO for manifest creation, harness/fixture creation, source/test changes, database or runtime artifacts, capability tests or implementation.

## 2. Normative scope

The manifest covers only the Phase 79G first vertical slice:
- Exactly six tables: `schema_migrations`, `replay_jobs`, `replay_partitions`, `replay_attempts`, `replay_outputs`, and `replay_outbox`.
- Transactions T1–T8.
- Phase 79N requirement, test, fixture, evidence and authorization identifiers.
- One job with one partition.
- One-host SQLite coordination and local immutable filesystem artifact publication.
- Synthetic inputs and disposable test roots only.

Multi-partition jobs, schedulers, background workers, outbox dispatch, release registries, automatic garbage collection, backup/restore automation, distributed coordination, cloud/network filesystems, production load tests and live RAS experiments remain deferred.

## 3. Manifest package model

A future manifest package is an immutable, versioned description of a test plan. It contains:
1. Manifest header and schema version.
2. Requirement references and dispositions.
3. Test-case definitions, assertions and dependencies.
4. Fixture references and immutable versions.
5. Evidence specifications.
6. Authorization references and scope limits.
7. Environment profile and provenance.
8. Execution order and stop rules.
9. Result records, only in a separate results artifact.
10. Canonical package integrity metadata.

The plan and execution-results package must be separate artifacts. A frozen plan is never edited in place to represent execution results.

## 4. Manifest header schema

| Field | Type | Required | Rule |
|---|---|---:|---|
| manifest_id | string | Yes | Stable unique identity; never reused |
| manifest_schema_version | string | Yes | Explicit semantic version |
| manifest_kind | enum | Yes | TEST_PLAN or EXECUTION_RESULTS, never both |
| title | string | Yes | Human-readable purpose |
| contract_id | string | Yes | Approved first-slice contract |
| contract_revision | string | Yes | Immutable source revision |
| registry_revision | string | Yes | Phase 79N registry revision |
| created_at | timestamp | Yes | UTC RFC 3339 |
| created_by | string | Yes | Responsible author/system; no credentials |
| lifecycle_status | enum | Yes | Section 10 |
| domains | string[] | Yes | Non-empty canonical domain codes |
| scope_summary | string | Yes | Included capability |
| excluded_scope | string[] | Yes | Explicit exclusions |
| package_digest | string | Plan only | Digest of canonical bytes excluding this field |
| supersedes_manifest_id | string/null | No | Prior package when formally superseding |

No manifest may embed secrets, tokens, credentials, private user data, prompts or raw provider responses.

## 5. Requirement record schema

Each requirement reference contains:

| Field | Type | Rule |
|---|---|---|
| requirement_id | string | Canonical `RPS-<DOMAIN>-<NNN>` |
| source_contract_section | string | Stable section/transaction reference |
| normative_statement | string | Invariant, not speculative implementation detail |
| disposition | enum | IN_SCOPE, DEFERRED_BY_CONTRACT, SUPERSEDED |
| test_case_ids | string[] | Non-empty for IN_SCOPE |
| rationale | string/null | Required for deferred/superseded |
| criticality | enum | CRITICAL, HIGH, MEDIUM, LOW |

Every IN_SCOPE requirement maps to at least one test. Deferred requirements are not counted as uncovered first-slice requirements. Superseded requirements identify their replacement or contract amendment.

## 6. Test-case record schema

| Field | Type | Required | Rule |
|---|---|---:|---|
| test_case_id | string | Yes | Canonical Phase 79N ID |
| domain | string | Yes | Must match ID domain |
| title | string | Yes | Unique within package |
| intent | string | Yes | One independently reportable scenario |
| requirement_ids | string[] | Yes | At least one IN_SCOPE requirement |
| layer | enum | Yes | PURE, SQLITE, FILESYSTEM, CROSS_RESOURCE |
| transaction_refs | string[] | No | T1–T8 where applicable |
| fixture_refs | object[] | Yes | Fixture ID/version/digest; empty only with rationale |
| preconditions | string[] | Yes | Explicit and testable |
| operation_steps | string[] | Yes | Ordered synthetic operations |
| positive_assertions | string[] | Yes | Expected valid behavior |
| negative_assertions | string[] | Yes | Forbidden behavior/rejection path |
| dependency_test_ids | string[] | Yes | May be empty |
| evidence_specs | string[] | Yes | At least one evidence class |
| authorization_class_ids | string[] | Yes | Required scopes; never implies permission |
| resource_limits | object | Yes | Time, bytes, rows, processes, concurrency as applicable |
| stop_conditions | string[] | Yes | Fail-closed conditions |
| execution_status | enum | Yes | NOT_CREATED in draft; NOT_RUN in frozen plan |
| notes | string/null | No | Clarification only |

A test must be atomic enough for an unambiguous result. Independent properties such as atomic visibility and no-replace must be separate test IDs.

### 6.1 Test layers

- **PURE:** deterministic canonicalization, identity and static manifest validation; no DB/filesystem writes.
- **SQLITE:** schema, migration, lifecycle, lease and transaction assertions in a separately approved disposable DB.
- **FILESYSTEM:** staging, publication, integrity, durability and isolation assertions in an approved disposable root.
- **CROSS_RESOURCE:** ordering and atomicity boundaries between filesystem publication and SQLite.

Layer is classification, not authorization. Even PURE execution requires separate approval.

## 7. Fixture reference schema

| Field | Type | Rule |
|---|---|---|
| fixture_id | string | Canonical `RPS-FX-<DOMAIN>-<NNN>` |
| fixture_version | string | Immutable version |
| media_type | string | Explicit representation |
| canonicalization_version | string | Required for identity-bearing fixtures |
| byte_length | integer/null | Exact only when bytes exist |
| sha256 | string/null | Null until bytes exist and are independently hashed |
| sensitivity | enum | SYNTHETIC_ONLY |
| source | enum | AUTHORED_SYNTHETIC |
| expected_digest_status | enum | NOT_COMPUTED or REVIEWED |
| lifecycle_status | enum | NOT_CREATED, DRAFT, FROZEN, SUPERSEDED |

A planned fixture may have an assigned ID while remaining NOT_CREATED. Never invent a digest, byte length or expected output. FROZEN requires reviewed bytes, schema version and digest, with immutable publication under separate authorization.

## 8. Evidence specification and result records

### 8.1 Evidence specification

Each evidence spec identifies evidence ID/class/schema version, required fields, allowed types/units, redaction rules, size/retention bounds, associated tests and whether it is mandatory for PASS.

Evidence is limited to synthetic identifiers and bounded operational metadata. Raw prompts, provider outputs, credentials, personal data and unrestricted host paths are prohibited.

### 8.2 Execution result record

A future result record includes:
- manifest ID/digest and test-definition digest;
- test-case ID and exact fixture IDs/versions/digests used;
- authorization IDs and decision references;
- environment profile ID and observed facts;
- start/end timestamps;
- status and deterministic reason code;
- assertion-level outcomes;
- evidence references and digests;
- resource use and limit comparison;
- runner/version identity and retry index;
- stop-rule activation, if any.

Results are append-only. Corrections create superseding records; prior results are not rewritten.

## 9. Environment profile schema

| Field | Rule |
|---|---|
| profile_id | Stable profile identity |
| observed_at | UTC timestamp |
| operating_system | OS name/version |
| filesystem_type | Observed value or UNKNOWN |
| filesystem_mount_scope | Disposable-root mount identity; omit sensitive host details |
| python_version | Exact version when relevant |
| sqlite_runtime_version | Exact runtime version when relevant |
| sqlite_compile_options | Only if authorized and relevant |
| relevant_pragmas | Explicit values from disposable connection |
| path_case_behavior | Observed or UNKNOWN |
| atomic_publish_capability | VERIFIED / NOT_VERIFIED / UNSUPPORTED |
| no_replace_capability | VERIFIED / NOT_VERIFIED / UNSUPPORTED |
| file_sync_capability | VERIFIED / NOT_VERIFIED / UNSUPPORTED |
| directory_sync_capability | VERIFIED / NOT_VERIFIED / UNSUPPORTED |
| concurrency_profile | Declared worker/process bounds |
| evidence_refs | Evidence supporting each observed value |

UNKNOWN is valid. Do not infer durability or crash guarantees from OS labels. Environment discovery requires separate authorization when it inspects the target runtime.

## 10. Lifecycle and execution status

### 10.1 Manifest lifecycle

Plan lifecycle: DRAFT, REVIEWED, AUTHORIZATION_PENDING, AUTHORIZED, FROZEN, SUPERSEDED, REJECTED.

A DRAFT may be revised before review. FROZEN plans are immutable. AUTHORIZED refers only to a specific scope and does not mean tests ran.

Results lifecycle: OPEN, COMPLETE, STOPPED, INVALIDATED, SUPERSEDED.

### 10.2 Test execution status

Allowed statuses: NOT_CREATED, NOT_RUN, BLOCKED, RUNNING, PASS, FAIL, INCONCLUSIVE, SKIPPED_AUTHORIZATION, INVALIDATED.

- Only PASS and FAIL represent completed, interpretable outcomes.
- NOT_RUN, BLOCKED, INCONCLUSIVE, SKIPPED_AUTHORIZATION and INVALIDATED are never PASS.
- Missing mandatory evidence prevents PASS.
- A failed prerequisite blocks dependent tests.
- Safety-stop or evidence-integrity failures invalidate affected results.
- Resource-limit breach stops execution; classify FAIL only if the target assertion was falsified, otherwise INCONCLUSIVE, with explicit reason.

## 11. Referential integrity and validation order

A future validator must:
1. Validate schema version and canonical serialization.
2. Validate manifest identity and lifecycle transitions.
3. Validate domain codes and ID grammar.
4. Resolve every requirement, test, fixture, evidence and authorization reference.
5. Confirm test domain matches its ID and requirements are IN_SCOPE.
6. Confirm every IN_SCOPE requirement maps to tests.
7. Confirm every test maps to at least one requirement.
8. Require fixture versions/digests for FROZEN fixtures; reject invented digest fields for NOT_CREATED fixtures.
9. Confirm dependency graph is acyclic and all dependencies exist.
10. Validate transaction references against T1–T8.
11. Validate layer compatibility; T4/T5 ordering tests require CROSS_RESOURCE.
12. Validate evidence schemas and mandatory evidence coverage.
13. Validate authorization scope against operations and limits without widening scope.
14. Require stop conditions for every write-capable test.
15. Validate package digest and immutable publication metadata.

Unknown versions/IDs, duplicate IDs, dangling references, dependency cycles, missing authorization references or incompatible scope cause deterministic fail-closed rejection.

## 12. Dependency and execution-plan rules

Minimum dependency order:
1. Static manifest, ID and traceability validation.
2. Authorization and disposable-root gate.
3. Pure canonicalization/identity cases.
4. Schema and migration cases.
5. T1/T2 lifecycle.
6. T3 attempt-state cases.
7. T4 artifact publication.
8. T5 atomic commit and event.
9. T6 uncertain-acknowledgement cases.
10. T7/T8 terminal states.
11. Durability/crash cases, only with additional approval.
12. Cross-resource integration and evidence-integrity review.

The graph is a DAG. A test runs only after prerequisites PASS or a documented, explicitly authorized waiver. No implicit waiver exists. A blocked prerequisite blocks descendants.

## 13. T1–T8 coverage contract

| Transaction | Requirement/test coverage | Positive path | Negative/fault path |
|---|---|---|---|
| T1 | JOB-001/002/003; TXN-001 | One job/partition; idempotent retrieval | Partial insert rollback; conflicting request no mutation |
| T2 | LSE-001/002/003; TXN-002 | Initial lease; expired-lease reclaim | Equality expiry; failed acquisition unchanged |
| T3 | LSE-004/005; TXN-003 | Current generation activates one attempt | Stale generation and duplicate terminal transition rejected |
| T4 | ART-001/002/004; DUR-001/002/003 | Verified immutable artifact publication | Existing object not replaced; no partial final object |
| T5 | JOB-004; LSE-006; TXN-004; EVT-001/002 | Atomic output/partition/attempt/event commit | Failure at each logical DB write boundary rolls back all DB effects |
| T6 | TXN-005; EVT-003 | Commit-then-lost-ack readback | Rollback-then-lost-ack safely retries without duplicates |
| T7 | JOB-005/006; TXN-006 | Success only after committed partition | Premature/conflicting transition rejected |
| T8 | JOB-006; LSE-006; TXN-007; EVT-004 | Current generation terminal failure | Stale generation rejected; no output event |

T4 is filesystem work before T5. T4 success followed by T5 rollback may leave an immutable orphan; deletion is not part of the DB transaction. T8 is terminal in this first slice; automatic retry is not implied.

## 14. Filesystem property separation

Never collapse these into one “atomic write” result:
1. **Atomic visibility:** observers see no final name or a complete final object.
2. **No-replace:** an existing final object is not overwritten.
3. **Integrity:** final bytes match content digest.
4. **File durability:** file-content synchronization behavior.
5. **Directory durability:** final-name persistence behavior.
6. **Crash recovery:** allowed states at each approved interruption point.

Each property has distinct assertions and evidence. A platform may support one while another is UNKNOWN/unsupported. Process-kill tests do not establish power-loss guarantees.

## 15. Authorization binding and safety

Every write-capable test declares authorization classes, exact operations, disposable root/database scope, maximum files/bytes/rows/processes/wall time, fault-injection permissions, cleanup permission (default NO), stop conditions and escalation path.

Authorization must be external to the manifest's self-asserted fields and verified by the execution controller. A manifest cannot authorize itself. Missing, expired, revoked or scope-mismatched authorization blocks execution.

Current authorization state:
- Read-only preflight: NOT GRANTED.
- Environment inventory: NOT RUN.
- Disposable root: NOT APPROVED.
- DB/filesystem capability tests: NOT GRANTED.
- Crash/fault injection: NOT GRANTED.
- Source/test modification: NOT GRANTED.
- Test execution: NOT GRANTED.

## 16. Phase 79M coverage-gap closure mapping

| Gap class | Manifest closure rule | Documentation disposition |
|---|---|---|
| Canonicalization boundaries | Distinct vectors for key order, UTF-8/control chars, empty/missing/null, integer/bool, float rejection, duplicate keys | SPECIFIED; fixture bytes NOT CREATED |
| Identity collisions | Typed/domain-separated tuples and stable reconstruction | SPECIFIED; expected digests NOT FROZEN |
| Exact schema | Six-table inventory, columns/affinities, constraints, FKs/indexes and migration bytes | SPECIFIED; implementation NOT VERIFIED |
| T1 partial failure | Job/partition rollback and unchanged-state evidence | SPECIFIED; NOT RUN |
| T2 expiry/reclaim | Before/equal/after boundary, generation and failed-acquisition non-mutation | SPECIFIED; NOT RUN |
| T3 attempt lifecycle | Single active attempt, one terminal transition, immutable history | SPECIFIED; NOT RUN |
| T4/T5 boundary | Publication outside DB transaction; orphan semantics | SPECIFIED; NOT RUN |
| T5 atomicity | Failure at each logical DB write boundary | SPECIFIED; NOT RUN |
| T6 uncertain acknowledgement | Commit/lost-ack and rollback/lost-ack | SPECIFIED; NOT RUN |
| T7/T8 terminal behavior | Positive/negative transitions; no failure output event | SPECIFIED; NOT RUN |
| Filesystem properties | Visibility, no-replace, integrity, file sync, directory sync, crash recovery separate | SPECIFIED; NOT RUN |
| Concurrency/fencing | Bounded contention, generation fencing, stale-writer rejection | SPECIFIED; NOT RUN |
| Isolation/symlink/cleanup | Root containment, refuse-before-write, separately authorized cleanup | SPECIFIED; NOT RUN |
| Deferred features | Explicit exclusions, not counted as first-slice omissions | DEFERRED-BY-CONTRACT |

**Closure means documentation traceability only.** It is not empirical coverage, code coverage, environment qualification, test readiness or implementation approval.

## 17. Canonical serialization and versioning

- Canonicalize manifest bytes using the Phase 79G/79N identity contract.
- Exclude the package-digest field from its own digest input.
- Include schema version, contract revision, registry revision and referenced immutable fixture/test-definition digests in package identity.
- Avoid floating-point identity-bearing limits; use integer units or canonical timestamp strings.
- Any change to assertions, fixtures, authorization scope, dependencies or resource limits creates a new immutable revision.
- Never rewrite frozen artifacts or recycle IDs.
- Execution results reference the exact frozen manifest digest, not merely its title.

## 18. Required future validator output

A future static validator reports:
- manifest identity/schema version and contract/registry revisions;
- requirement counts by disposition/criticality;
- test counts by domain/layer;
- fixture counts by lifecycle;
- requirement-to-test and test-to-requirement matrices;
- duplicate, dangling, unknown-ID and alias errors;
- dependency DAG validity and topological order;
- T1–T8 positive/negative coverage;
- evidence and authorization completeness;
- resource-limit completeness and deferred-feature inventory;
- canonical package digest;
- final status and deterministic error codes.

Successful static validation means only that the package is structurally and semantically well-formed. It does not verify environment capabilities or imply a test passed.

## 19. Protected repository boundaries

Future work must remain additive and replay-specific. Preserve the existing OpenAI-specific executor/aggregator and frozen pilot artifacts; C1 executor and provider-agnostic interfaces; fixed `FourConditionRunner` and A/B/C/D semantics; experiment ledger; checkpoint manager/schema; shared budget guard; unrelated research; and all untracked/ignored files.

Do not modify source/tests, perform preflight or environment inspection, create databases/artifact directories, run probes, add distributed infrastructure or execute experiments under this documentation-only scope.

## 20. Relationship to primary RAS research

Replay persistence remains supporting offline-evaluation infrastructure. It does not replace or narrow the central RAS question: whether an orchestrator can adaptively select and switch execution architectures from task requirements and runtime observations while balancing success, cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery study and adaptive RAS policy comparison remain distinct. This phase makes no claim of implementation, measured reliability, causal benefit, policy effectiveness or literature novelty.

## 21. Phase conclusion and next step

Phase 79O defines the logical test-manifest schema, record relationships, lifecycle, validation sequence, dependency rules, authorization binding, result taxonomy, serialization/versioning and coverage-closure mapping for the six-table T1–T8 slice.

**No manifest instance/schema implementation, fixture, harness, source/test change, repository preflight, environment inspection, SQLite/filesystem probe, database/artifact directory, test execution, replay, provider call, shadow session, pilot, benchmark or experiment was performed.**

**Decision:** GO for documentation-only continuation. NO-GO for manifest/harness/fixture creation, implementation, capability testing and operational execution pending separate authorization and prerequisites.

**Next phase:** Phase 79P — Replay Persistence Manifest Validation Rules, Error Taxonomy and Static Acceptance Checklist. It will formalize deterministic validation and error semantics without creating a validator or manifest instance.
