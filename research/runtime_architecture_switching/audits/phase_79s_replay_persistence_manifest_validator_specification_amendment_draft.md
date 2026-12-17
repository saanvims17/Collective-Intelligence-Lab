# Phase 79S — Replay Persistence Manifest and Validator Specification Amendment Draft

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Status:** Documentation-only amendment draft; not a frozen schema, executable manifest, validator implementation or authorization grant.  
**Normative baseline:** Phase 79G six-table/T1–T8 contract.  
**Identifier baseline:** Phase 79N canonical registry, pinned below.  
**Supersedes:** No prior document. This draft is an additive amendment proposal to Phases 79O and 79P; those historical documents remain unchanged.

## 1. Executive decision

Phase 79S converts the amendment plan in Phase 79R into a consolidated logical specification for two distinct immutable package kinds: `TEST_PLAN` and `EXECUTION_RESULTS`. It removes mutable execution status from test definitions, defines independent package digests, separates static package validity from execution eligibility and execution outcomes, formalizes typed schema expectations and prerequisite records, and clarifies package-kind-specific diagnostics.

The canonical registry was fetched at:

`research/runtime_architecture_switching/audits/phase_79n_replay_persistence_canonical_test_id_registry_contract_assertion_traceability.md`

Pinned registry blob SHA: `c425a51bdf931fc3aef536497b6d9994bc4922e7`.

Other freshly fetched baseline revisions:
- Phase 79G contract: `1555f63498fbb861a3b02f9674fb524328109f8a`.
- Phase 79O manifest schema: `1eac9ba196417a041cdff86f701dc64a05cca45f`.
- Phase 79P validation taxonomy: `2158706d077b468b7c0c6ad8f72d2698030b1f3e`.
- Phase 79R amendment plan: `05266f0517eb950aa8c9c9d3d618dd06d9ec8ff5`.

**Decision:** GO for further documentation review. HOLD schema freeze, manifest instance creation and validator implementation. NO-GO for preflight, environment inspection, capability tests, fixtures, harness, source/test changes, database/artifact creation and all operational execution.

## 2. Authority, precedence and change control

### 2.1 Normative hierarchy

If specifications conflict, apply this order:
1. Phase 79G for the replay-persistence data model, six-table boundary, T1–T8 transaction semantics and deferred scope.
2. Phase 79N for canonical identifier grammars, registry entries, aliases and requirement/test/fixture/evidence/authorization traceability.
3. This Phase 79S draft for proposed manifest package and validation semantics, once reviewed and explicitly accepted.
4. Phase 79O and 79P as historical predecessor specifications, subject to the amendments proposed here.
5. Phase 79R as the amendment plan and correction record.

This document cannot alter Phase 79G or Phase 79N semantics by implication. Any change to the six-table schema, transaction behavior, canonical ID or registered assertion requires a separately reviewed contract/registry revision.

### 2.2 Frozen versus draft status

This is a draft. The field names, enums and validation rules below are proposed normative design, not an implemented schema. Values dependent on an approved implementation—such as exact SQL column declarations, migration digest, platform capabilities, resource ceilings or environment identity—remain `TBD` or `UNKNOWN`. They must not be guessed to make a package appear complete.

### 2.3 Immutable revision rule

Any change to a frozen plan's assertions, requirements, fixture bindings, dependencies, resource limits, authorization scope or environment requirements creates a new plan identity/revision and digest. A frozen plan is never edited in place. Results are append-only and never mutate the plan.

## 3. Package model

Exactly two package kinds are defined:

| Kind | Purpose | Mutable after freeze? | Contains test outcomes? |
|---|---|---:|---:|
| `TEST_PLAN` | Immutable statement of intended tests, inputs, assertions, dependencies and execution constraints | No | No |
| `EXECUTION_RESULTS` | Immutable evidence package describing one or more attempts against one exact frozen plan | No; corrections append new records/package revisions | Yes |

A package contains one kind only. Mixing plan definitions and result records is invalid.

A `TEST_PLAN` can be reviewed and statically accepted while remaining ineligible for execution. An `EXECUTION_RESULTS` package can be structurally valid while all cases are NOT_RUN or BLOCKED. Neither condition implies successful tests.

## 4. Common package envelope

Both package kinds use the following envelope.

| Field | Type | Required | Rule |
|---|---|---:|---|
| `package_id` | string | Yes | Stable unique package identity; never recycled |
| `package_schema_version` | string | Yes | Explicit supported semantic version |
| `package_kind` | enum | Yes | TEST_PLAN or EXECUTION_RESULTS |
| `created_at` | RFC 3339 UTC timestamp | Yes | Canonical timestamp representation |
| `created_by` | string | Yes | Responsible author/system; no credentials |
| `provenance` | object | Yes | Source document revisions and tool/rule identity, where applicable |
| `package_digest_algorithm` | enum | Yes | SHA-256 for this specification baseline |
| `package_digest` | lowercase hex string | Yes when frozen | Digest of canonical package content excluding this field |
| `supersedes_package_id` | string/null | No | Prior package, if formally superseded |
| `supersedes_package_digest` | string/null | No | Exact prior package digest; required with supersedes ID |

### 4.1 Digest computation

1. Validate the input boundary and parse the declared package format.
2. Construct the canonical representation under the declared supported canonicalization version.
3. Remove only the top-level `package_digest` field from the digest input.
4. Serialize the remaining envelope and package body using the pinned canonicalization contract.
5. Compute SHA-256 over exact canonical UTF-8 bytes.
6. Compare the computed value with the supplied digest using constant-time comparison where the implementation environment supports it.

No other field may be omitted from the digest input. The package must not include its own digest recursively. A digest mismatch is a static integrity failure. Canonicalization details remain governed by Phase 79G/79N; no alternate serializer is introduced here.

## 5. TEST_PLAN package schema

### 5.1 Plan header

| Field | Type | Required | Rule |
|---|---|---:|---|
| `manifest_id` | string | Yes | Stable plan identity |
| `manifest_schema_version` | string | Yes | Explicit plan schema version |
| `contract_id` | string | Yes | Phase 79G contract identity |
| `contract_revision` | string | Yes | Immutable contract revision/digest |
| `registry_revision` | string | Yes | Exact Phase 79N registry revision/digest |
| `title` | string | Yes | Human-readable purpose |
| `domains` | string[] | Yes | Registered non-empty domain codes |
| `scope_summary` | string | Yes | Included first-slice capability |
| `excluded_scope` | string[] | Yes | Explicit exclusions |
| `plan_lifecycle` | enum | Yes | DRAFT, REVIEWED, AUTHORIZATION_PENDING, AUTHORIZED, FROZEN, SUPERSEDED, REJECTED |
| `requirements` | array | Yes | Requirement records |
| `test_cases` | array | Yes | Test-definition records |
| `fixtures` | array | Yes | Fixture commitments |
| `evidence_specs` | array | Yes | Evidence-class specifications |
| `prerequisites` | array | Yes | Typed prerequisite nodes |
| `environment_requirements` | object | Yes | Expected capability requirements, not observations |
| `execution_plan` | object | Yes | DAG, ordering, stop conditions and limits |
| `authorization_references` | array | Yes | Registered authorization classes and external decision references where available |

The plan header contains no mutable test execution status and no result records.

### 5.2 Requirement record

| Field | Type | Required | Rule |
|---|---|---:|---|
| `requirement_id` | string | Yes | Exact canonical Phase 79N ID |
| `source_contract_section` | string | Yes | Stable contract section/transaction reference |
| `normative_statement` | string | Yes | One testable invariant |
| `disposition` | enum | Yes | IN_SCOPE, DEFERRED_BY_CONTRACT, SUPERSEDED |
| `test_case_ids` | string[] | Yes | Non-empty for IN_SCOPE |
| `criticality` | enum | Yes | CRITICAL, HIGH, MEDIUM, LOW |
| `rationale` | string/null | Conditional | Required for deferred/superseded |
| `replacement_requirement_id` | string/null | Conditional | Required when superseded by another registered requirement |

All IDs must resolve against the pinned registry. A manifest cannot create an unregistered requirement or silently change the meaning of a registered ID.

### 5.3 Immutable test-definition record

| Field | Type | Required | Rule |
|---|---|---:|---|
| `test_case_id` | string | Yes | Exact canonical Phase 79N ID |
| `domain` | string | Yes | Must match registered ID domain |
| `title` | string | Yes | Unique within package |
| `intent` | string | Yes | One independently reportable scenario |
| `requirement_ids` | string[] | Yes | At least one IN_SCOPE requirement |
| `layer` | enum | Yes | PURE, SQLITE, FILESYSTEM, CROSS_RESOURCE |
| `transaction_refs` | string[] | No | T1–T8 only, where applicable |
| `fixture_bindings` | array | Yes | Exact fixture ID/version/digest or explicit unresolved commitment |
| `preconditions` | array | Yes | Typed and testable preconditions |
| `operation_steps` | array | Yes | Ordered synthetic operations |
| `positive_assertions` | array | Yes | Expected valid behavior |
| `negative_assertions` | array | Yes | Forbidden behavior/rejection path |
| `dependency_refs` | array | Yes | Typed prerequisite references |
| `evidence_spec_ids` | string[] | Yes | Registered evidence classes |
| `authorization_class_ids` | string[] | Yes | Registered scope classes; never grants |
| `resource_limits` | object | Yes | Explicit numeric bounds or TBD in non-executable draft |
| `stop_conditions` | array | Yes | Fail-closed conditions |
| `planned_disposition` | enum | Yes | INCLUDED, EXCLUDED_WITH_RATIONALE |
| `exclusion_rationale` | string/null | Conditional | Required when excluded |

**Removed field:** `execution_status` is prohibited in this record. NOT_RUN, PASS, FAIL and related statuses belong only to execution result records.

A test must isolate one independently reportable scenario. Atomic visibility, no-replace, content integrity, file durability, directory durability and crash recovery remain distinct properties/tests as prescribed by the registry.

### 5.4 Typed schema expectation records

The plan may reference the schema-test catalogue in Phase 79N and provide typed expectation objects. Each object uses:

- `schema_expectation_id`: stable local identity within the plan.
- `table_name`: exact table name.
- `columns`: ordered array of column expectations.
- `primary_key`: ordered column tuple.
- `unique_constraints`: ordered tuples.
- `foreign_keys`: source/target tuples, referenced table and update/delete actions.
- `check_constraints`: named or canonical SQL-expression expectation.
- `indexes`: name, uniqueness and ordered indexed columns.
- `table_constraints`: other contract-required constraints.
- `source_contract_ref`: exact Phase 79G section and approved schema revision.

Each column expectation includes `name`, `ordinal`, `declared_type`, `affinity`, `nullable`, `default_kind`, and `default_value` where specified.

**Unresolved values:** Exact column declarations, defaults, constraint expressions and index definitions must be taken from the approved schema/migration revision. Where the contract source does not state a value, mark it `TBD`; do not infer it from current source code or common SQLite practice.

The inventory must contain exactly:
1. `schema_migrations`
2. `replay_jobs`
3. `replay_partitions`
4. `replay_attempts`
5. `replay_outputs`
6. `replay_outbox`

The first slice explicitly excludes `replay_releases` and any unapproved dispatch/scheduler tables.

### 5.5 Fixture commitment

| Field | Type | Rule |
|---|---|---|
| `fixture_id` | string | Exact registered Phase 79N ID |
| `fixture_version` | string | Immutable version label |
| `media_type` | string | Explicit representation |
| `canonicalization_version` | string/null | Required when identity-bearing |
| `lifecycle_status` | enum | NOT_CREATED, DRAFT, FROZEN, SUPERSEDED |
| `byte_length` | integer/null | Null until bytes exist and are measured |
| `sha256` | string/null | Null until bytes exist and are independently hashed |
| `sensitivity` | enum | SYNTHETIC_ONLY |
| `source` | enum | AUTHORED_SYNTHETIC |
| `expected_digest_status` | enum | NOT_COMPUTED, REVIEWED |

A fixture may be registered logically before bytes exist. A DRAFT/REVIEWED plan may contain NOT_CREATED fixture commitments. A FROZEN executable plan must bind every included test's required fixtures to reviewed immutable bytes and digests. A frozen documentation-only plan may leave fixtures unresolved only if all dependent tests are explicitly non-executable and execution eligibility is INELIGIBLE. No implicit fixture waiver exists.

### 5.6 Evidence specification

Each evidence specification includes:
- registered `evidence_id` and evidence class;
- evidence schema version;
- required fields and types/units;
- associated test IDs;
- whether mandatory for PASS;
- redaction rules;
- maximum bytes/records and retention bound;
- prohibited content categories.

Evidence must not include credentials, secrets, raw prompts, raw provider responses, private user data or unrestricted host paths. Evidence IDs identify classes; they are not evidence instances and do not prove evidence exists.

## 6. Typed prerequisite and execution-plan model

### 6.1 Prerequisite node

Each prerequisite has:
- `prerequisite_id`: unique within the plan;
- `prerequisite_kind`: TEST_CASE, FIXTURE, AUTHORIZATION, ENVIRONMENT_CAPABILITY or MANIFEST_GATE;
- `target_ref`: canonical test/fixture/auth class or registered gate reference;
- `required_predicate`: explicit condition;
- `required_status`: exact acceptable state;
- `evidence_refs`: required evidence-class IDs;
- `expiry_policy`: where applicable;
- `failure_disposition`: BLOCK_DESCENDANTS or REJECT_PLAN.

A prerequisite node does not grant authority. Authorization nodes point to an external trusted decision record; a manifest's self-assertion is never proof.

### 6.2 Dependency graph

- The graph is a directed acyclic graph.
- All references resolve within the plan or to a pinned registry/external authority.
- Deterministic topological ordering uses canonical test ID as tie-breaker for otherwise equal independent nodes.
- A prerequisite status of NOT_RUN, BLOCKED, INCONCLUSIVE, FAIL, INVALIDATED or UNKNOWN does not satisfy a PASS dependency.
- Waivers require a separately authorized waiver record with exact dependency, rationale, authority, scope and expiry. No implicit waiver exists.
- External gates (authorization, environment, fixture freeze and manifest validity) are evaluated before any write-capable operation can be scheduled.

### 6.3 Execution order

The first-slice dependency order remains:
1. Static package and registry validation.
2. External authorization and disposable-root gate.
3. Pure canonicalization/identity tests.
4. Schema/migration tests.
5. T1/T2 lifecycle tests.
6. T3 attempt-state tests.
7. T4 artifact publication.
8. T5 atomic DB commit and event append.
9. T6 uncertain-acknowledgement tests.
10. T7/T8 terminal-state tests.
11. Durability/crash tests only with separate additional approval.
12. Cross-resource evidence/integrity review.

This is a proposed schedule only. No execution is authorized.

## 7. Environment requirements and observations

### 7.1 Plan-side expectation

Each capability is declared as REQUIRED, OPTIONAL or NOT_REQUIRED. Relevant capabilities include SQLite runtime/PRAGMA requirements, filesystem atomic visibility, no-replace publication, file sync, directory sync, path containment and concurrency bounds.

### 7.2 Observation-side record

Observed capability records are separate from the plan and contain:
- environment profile ID;
- capability name;
- status UNKNOWN, VERIFIED, UNSUPPORTED or FAILED;
- observed value and unit;
- verification method;
- evidence ID and evidence-instance digest;
- authorization decision reference;
- observation timestamp and expiry/revalidation policy.

Only independently accepted, authorized evidence can establish VERIFIED. OS labels, package declarations, documentation or a plan author's assertion cannot prove runtime capability. No environment observations are created by this document.

## 8. EXECUTION_RESULTS package schema

### 8.1 Results header

The results package uses the common envelope and adds:
- `results_package_id`;
- `bound_manifest_id`;
- `bound_manifest_digest`;
- `bound_manifest_schema_version`;
- `execution_session_id`;
- `runner_identity` and runner version;
- `authorization_decision_refs`;
- `environment_profile_ref`;
- `results_lifecycle`: OPEN, COMPLETE, STOPPED, INVALIDATED or SUPERSEDED.

A results package must bind exactly one frozen plan digest. Results from different plans cannot be merged into one package.

### 8.2 Result record

| Field | Type | Required | Rule |
|---|---|---:|---|
| `result_id` | string | Yes | Stable unique result identity |
| `test_case_id` | string | Yes | Exact registered test ID |
| `test_definition_digest` | string | Yes | Digest of exact plan test record |
| `execution_session_id` | string | Yes | Parent execution session |
| `attempt_number` | integer | Yes | Positive, monotonically increasing within test/session |
| `result_sequence` | integer | Yes | Unique append order in results package |
| `status` | enum | Yes | NOT_RUN, BLOCKED, RUNNING, PASS, FAIL, INCONCLUSIVE, SKIPPED_AUTHORIZATION, INVALIDATED |
| `started_at` | timestamp/null | Conditional | Required once attempt starts |
| `completed_at` | timestamp/null | Conditional | Required for terminal status |
| `reason_code` | string/null | Conditional | Stable deterministic code for non-PASS outcomes |
| `assertion_outcomes` | array | Yes | One record per declared assertion |
| `fixture_digests_used` | array | Yes | Exact frozen inputs used |
| `evidence_refs` | array | Yes | Evidence instance IDs/digests |
| `resource_usage` | object | Yes | Observed usage and limit comparison |
| `authorization_decision_ref` | string/null | Conditional | Exact external decision for executed operation |
| `supersedes_result_id` | string/null | No | Prior result being corrected/superseded |

A result record is append-only. A correction creates a new result ID and points to the prior record using `supersedes_result_id`. Duplicate result IDs, duplicate sequence values or a supersession cycle are invalid. Supersession never deletes or mutates the old record.

### 8.3 Result status semantics

- NOT_RUN: no attempt began.
- BLOCKED: a prerequisite prevented start.
- RUNNING: attempt began and has no terminal result yet.
- PASS: all required assertions passed and all mandatory evidence is present and integrity-verified.
- FAIL: at least one target assertion was falsified with sufficient evidence.
- INCONCLUSIVE: evidence is insufficient, ambiguous, interrupted or does not support PASS/FAIL.
- SKIPPED_AUTHORIZATION: execution did not start because authorization was absent or invalid.
- INVALIDATED: result cannot be relied upon due to integrity, isolation, safety or provenance violation.

A resource-limit breach is FAIL only when it falsifies the target assertion; otherwise it is INCONCLUSIVE, with a reason code. A safety stop may invalidate the affected result and block descendants. No result status is inferred from the static plan validator.

## 9. Independent validation and eligibility axes

### 9.1 Static validation status

Allowed values:
- ACCEPTED
- REJECTED
- INCOMPLETE
- INVALID_INPUT
- NOT_EVALUATED

Static validation checks package parsing, schema, canonical IDs, registry resolution, referential integrity, coverage, dependencies, package-kind rules, digest integrity and provenance.

### 9.2 Execution eligibility status

Allowed values:
- ELIGIBLE
- INELIGIBLE
- NOT_ASSESSED
- EXPIRED

Eligibility is evaluated by a trusted external authorization controller for an exact package digest, operation scope, resource limits, environment identity and time interval. A manifest cannot grant itself authority.

### 9.3 Execution status

Execution status exists only in result records. It is never a third interpretation of static validation and never inferred from ELIGIBLE.

### 9.4 Aggregation rules

**Static axis:**
- INVALID_INPUT when the input boundary/parser cannot safely produce a valid package representation.
- REJECTED when any mandatory static invariant is contradicted or a fatal structural/integrity/reference error exists.
- INCOMPLETE when required authoritative input (for example, a referenced registry revision) is unavailable and no contradiction is established.
- ACCEPTED only when every mandatory static stage has been evaluated and no blocking static diagnostic exists.
- NOT_EVALUATED when validation was not performed.

**Eligibility axis:**
- INELIGIBLE when a required grant/capability/root is absent, revoked, scope-mismatched or otherwise denied.
- EXPIRED when a previously valid required authorization/eligibility decision has expired.
- NOT_ASSESSED when no trusted eligibility evaluation was performed.
- ELIGIBLE only when every required external gate affirmatively permits the exact scope and remains valid at decision time.

An accepted plan may be INELIGIBLE. A rejected plan cannot be made executable by an eligibility result. ELIGIBLE is not permission to exceed the external decision's scope and does not authorize additional work.

## 10. Diagnostic record and Phase 79P taxonomy amendment

### 10.1 Canonical diagnostic record

Each diagnostic contains:
- `diagnostic_code`;
- `taxonomy_version`;
- `severity`: FATAL, ERROR, HIGH, MEDIUM, LOW, INFO;
- `applies_to_package_kind`: TEST_PLAN, EXECUTION_RESULTS or BOTH;
- `decision_axis`: STATIC or ELIGIBILITY;
- `stage`: V00–V11 or named eligibility gate;
- `subject_ref`: exact package/requirement/test/fixture/evidence/result ID;
- `message_code` and concise safe explanation;
- `blocking`: boolean for its declared axis;
- `evidence_refs`;
- deterministic sort key.

Sort diagnostics by stage order, decision axis, severity rank, diagnostic code, subject reference and stable message code. Do not sort by timestamps or nondeterministic exception text.

### 10.2 Existing code preservation and applicability

Phase 79P code identities remain stable unless a separately versioned taxonomy amendment explicitly retires or replaces them. The following clarifications apply:

| Code family | Package applicability | Axis and rule |
|---|---|---|
| V001–V006 | BOTH | Input/parse boundary; STATIC |
| V101–V107 | BOTH | Package-kind/schema structure; STATIC |
| V201–V208 | BOTH | Canonical IDs, aliases and references; STATIC |
| V301–V309 | TEST_PLAN | Requirement/test coverage and plan semantics; STATIC |
| V401–V405, V407–V408 | TEST_PLAN or BOTH as applicable | Fixture/evidence specifications and safe schema; STATIC |
| V406 | EXECUTION_RESULTS | PASS result without mandatory evidence; STATIC result-package rejection |
| V501–V506 | TEST_PLAN | Dependency graph and execution-plan consistency; STATIC |
| V601–V603, V608 | TEST_PLAN | Internal declarations and authorization-reference shape; STATIC |
| V604–V607 | TEST_PLAN eligibility evaluation | ELIGIBILITY; INELIGIBLE/EXPIRED as appropriate, not automatically STATIC REJECTED |
| V701 | BOTH | Missing authoritative revision is INCOMPLETE; supplied contradictory/mismatched revision is REJECTED |
| V702–V704, V706 | BOTH | Package digest, frozen immutability, validator provenance and supersession chain; STATIC |
| V705 | EXECUTION_RESULTS | Bound plan digest mismatch; STATIC result-package rejection |

The exact code condition text remains that of Phase 79P unless amended through an explicit taxonomy version. This table clarifies scope and decision axis; it does not silently renumber codes.

### 10.3 Severity and blocking

Severity is descriptive and does not alone determine the decision axis. Each code must explicitly define whether it blocks STATIC, ELIGIBILITY, both, or neither. INFO/MEDIUM/LOW are non-blocking by default; any promotion must be explicit and versioned. A diagnostic cannot block an axis to which it does not apply.

## 11. Static validation stages

The V00–V11 order from Phase 79P is retained, with package-kind-aware checks:

| Stage | TEST_PLAN | EXECUTION_RESULTS |
|---|---|---|
| V00 Input boundary | Parse/size/depth/duplicate-key limits | Same |
| V01 Canonical form | Canonical plan representation | Canonical results representation |
| V02 Schema version | Supported plan schema | Supported results schema |
| V03 Structure | Plan envelope/body only | Results envelope/body only |
| V04 IDs | Requirements/tests/fixtures/evidence/auth classes | Tests/results/evidence instances |
| V05 References | Plan registry and cross-references | Exact plan digest and test-definition references |
| V06 Coverage | IN_SCOPE requirement coverage and T1–T8 representation | Result coverage relative to plan; missing results not silently PASS |
| V07 Dependencies | DAG and typed prerequisite consistency | Recorded prerequisite/result ordering |
| V08 Environment/resources | Expected capabilities and declared limits | Observed environment and usage evidence |
| V09 Authorization | Required authorization classes and scope declarations | Exact external decisions for executed operations |
| V10 Integrity/provenance | Contract/registry/plan digest and source provenance | Bound plan digest, results digest and evidence integrity |
| V11 Acceptance | Static plan validity | Static results-package validity |

Execution eligibility is a separate external evaluation, not a static stage outcome.

## 12. Coverage and first-slice contract

The validator must resolve every requirement, test, fixture, evidence and authorization class against the pinned Phase 79N registry. Machine-readable references must use full canonical IDs; historical aliases are navigation-only and are rejected as primary IDs.

Coverage includes:
- exactly six approved tables;
- all Phase 79G T1–T8 transaction semantics;
- every IN_SCOPE requirement mapped to at least one test;
- every included test mapped to at least one IN_SCOPE requirement;
- positive and negative paths defined for each applicable transaction;
- separate filesystem properties for atomic visibility, no-replace, integrity, file sync, directory sync and crash recovery;
- all fixture/evidence references resolvable and correctly versioned.

The registry's existing mappings are authoritative. This draft does not duplicate or reassign the complete registry. Any discrepancy between a short display label and canonical ID must be resolved using Phase 79N, not guessed.

The six-table boundary remains:
`schema_migrations`, `replay_jobs`, `replay_partitions`, `replay_attempts`, `replay_outputs`, `replay_outbox`.

Deferred features remain excluded from the first-slice denominator: multi-partition scheduling, outbox dispatcher, release registry, automatic garbage collection, distributed workers/locks, cloud/network filesystems, backup/restore automation, live traces, shadow operation, pilots, provider calls and adaptive-policy experiments.

## 13. Safety, authorization and isolation invariants

- Authorization class IDs are identifiers for required permission categories, not grants.
- The manifest never authorizes itself.
- Eligibility is bound to exact package digest, operations, resource ceilings, disposable root/database, expiry and authority.
- Cleanup is separately authorized; default cleanup permission is NO.
- Missing, ambiguous, repository-overlapping or protected-path roots fail closed before writes.
- Environment discovery and capability tests require separate authorization.
- PURE tests also require explicit execution approval; “no DB writes” is not blanket permission.
- Fault injection, crash tests, source/test modifications and execution are separately scoped.
- No raw prompts, provider responses, credentials, secrets, personal data or unrestricted host paths in manifests or evidence.
- Any safety/isolation violation stops affected work and marks affected results INVALIDATED as appropriate.

## 14. Required validator report

A future validator report must include:
1. package ID, kind, schema version and digest;
2. contract and registry path/revision/digest;
3. validator and taxonomy revision;
4. static validation status;
5. execution eligibility status and authority reference, or NOT_ASSESSED;
6. counts by requirement disposition, test domain/layer and fixture lifecycle;
7. full-ID referential-integrity results;
8. requirement-to-test and test-to-requirement coverage;
9. T1–T8 positive/negative representation;
10. typed dependency DAG validation and deterministic order;
11. environment expectation/observation separation;
12. diagnostics with stable ordering and applicable decision axis;
13. deferred-feature inventory;
14. explicit statement that validation does not execute tests or grant permission.

## 15. Acceptance checklist for this draft

| ID | Draft acceptance condition | Status |
|---|---|---|
| S-01 | Two mutually exclusive package kinds | SPECIFIED |
| S-02 | Common envelope and independent package digest | SPECIFIED |
| S-03 | Test definitions contain no execution status | SPECIFIED |
| S-04 | Results bind exact frozen plan and test-definition digests | SPECIFIED |
| S-05 | Canonical registry pinned to Phase 79N revision | SPECIFIED |
| S-06 | Typed six-table schema expectations, unresolved values marked TBD | SPECIFIED |
| S-07 | Fixture freeze versus non-executable draft semantics | SPECIFIED |
| S-08 | Typed prerequisite graph and deterministic topological order | SPECIFIED |
| S-09 | Expected environment capability separated from observed evidence | SPECIFIED |
| S-10 | Append-only result identity and supersession | SPECIFIED |
| S-11 | Static, eligibility and execution states separated | SPECIFIED |
| S-12 | V406 and V701 package-kind/axis clarifications | SPECIFIED |
| S-13 | Six-table/T1–T8 scope preserved | SPECIFIED |
| S-14 | No implementation, runtime or authorization implied | SPECIFIED |

“SPECIFIED” means described in this draft only. It does not mean implemented, independently approved, tested or empirically verified.

## 16. Explicit non-goals and protected repository boundaries

This phase does not:
- edit Phases 79G, 79N, 79O, 79P or 79R;
- create a manifest instance, JSON/YAML file, validator, schema code or CLI;
- create fixture bytes, digests, test functions or a harness;
- inspect the local checkout, untracked files, ignored files or environment;
- perform read-only preflight, filesystem inspection or environment inventory;
- run SQLite/filesystem probes, capability tests, crash tests or benchmarks;
- create a database, artifact directory or disposable root;
- modify source code, existing tests, executors, aggregators or pilot configurations;
- execute replay, provider calls, shadow operation, pilots or experiments.

Preserve the existing OpenAI-specific executor, aggregator and frozen pilot configuration/artifacts; C1 executor; provider-agnostic interfaces; fixed `FourConditionRunner`; experiment ledger; checkpoint manager/schema; shared budget guard; unrelated research; and all untracked/ignored files. Any later implementation must be additive and replay-specific and requires separate explicit approval.

## 17. Relationship to primary RAS research

Replay persistence remains supporting infrastructure for reproducible offline evaluation. It does not replace or narrow the central Runtime Architecture Switching question: whether an orchestrator can adaptively select or switch execution architectures from task requirements and runtime observations while balancing success, cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery investigation and adaptive RAS policy comparison remain separate. This draft makes no claim of empirical reliability, causal benefit, policy effectiveness, implementation completion or literature novelty.

## 18. Phase conclusion and next step

Phase 79S provides a consolidated amendment draft for the logical TEST_PLAN and EXECUTION_RESULTS packages and their validator. It resolves the principal design ambiguities identified in Phases 79Q and 79R while preserving the Phase 79G contract and Phase 79N registry. It intentionally leaves implementation-specific schema values and runtime capabilities unresolved rather than inventing them.

**Decision:** GO for documentation review and consistency audit. HOLD schema freeze, validator implementation and manifest instance creation. NO-GO for preflight, environment probes, fixtures, harness, source/test changes, databases, runtime artifacts, capability tests or experiments.

**Next phase:** Phase 79T — Replay Persistence Manifest Amendment Consistency Audit and Freeze-Readiness Decision. It will compare this draft against 79G/79N/79O/79P/79R, verify all canonical references and status transitions, record remaining contradictions and decide whether a documentation baseline can be frozen. No code, validator or manifest instance will be created or executed.
