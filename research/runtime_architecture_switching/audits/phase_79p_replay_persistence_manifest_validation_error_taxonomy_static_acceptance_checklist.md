# Phase 79P — Replay Persistence Manifest Validation Rules, Error Taxonomy and Static Acceptance Checklist

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Normative inputs:** Phase 79G consolidated six-table/T1–T8 contract; Phase 79N canonical identifier and traceability registry; Phase 79O logical test-manifest schema.  
**Status:** Documentation-only validation specification. No validator, manifest instance, schema implementation, fixtures, harness, source/test files, database, artifact directory or runtime evidence was created.

## 1. Executive decision

Phase 79P defines deterministic static-validation behavior for a future replay-persistence test manifest. It standardizes validation stages, error codes, severity, deterministic ordering, fail-closed behavior, acceptance gates, and the distinction between structural validity, authorization, environment qualification and test execution.

The output of a future validator is a reviewable static report. A valid manifest is not an authorization grant, environment capability result, executable test harness, or evidence that any test passed.

**Decision:** GO for documentation-only continuation. NO-GO for validator implementation, manifest creation, fixture/harness creation, source/test modification, preflight, environment probes, database/filesystem capability tests or replay-persistence implementation.

## 2. Validation principles

1. **Deterministic:** identical canonical input and registry/contract revisions produce identical diagnostics and report ordering.
2. **Fail closed:** unknown schema versions, unresolved references, invalid authorization scope and ambiguous identity reject the package.
3. **No inferred permission:** a manifest's authorization declarations are references only; actual grants must be independently verified.
4. **No fabricated evidence:** planned or missing evidence remains NOT_CREATED/NOT_RUN, never PASS.
5. **Layered gates:** parse validity, semantic validity, policy compliance, authorization, environment readiness and execution are separate decisions.
6. **Immutable provenance:** every report identifies exact manifest, contract, registry and validator-rule revisions.
7. **Minimal disclosure:** diagnostics identify field paths and reason codes without printing secrets, raw payloads or host-sensitive values.
8. **Stable identifiers:** canonical Phase 79N IDs are primary; legacy aliases are lookup-only.
9. **No silent repair:** validator reports defects; it does not mutate, normalize or rewrite a frozen manifest.
10. **Explicit unknowns:** unknown platform behavior is reported as UNKNOWN, not guessed.

## 3. Validation stages and outcomes

| Stage | Name | Scope | Successful outcome |
|---|---|---|---|
| V00 | Input boundary | Size, encoding, input type | Input accepted for parsing |
| V01 | Parse and canonical form | Syntax, duplicate keys, canonical serialization | Parsed deterministic representation |
| V02 | Schema version | Manifest kind and supported schema version | Schema recognized |
| V03 | Structural shape | Required/unknown fields, types, enums | Shape valid |
| V04 | Identity registry | ID grammar, uniqueness, domain alignment, aliases | IDs valid |
| V05 | Referential integrity | Requirement/test/fixture/evidence/auth references | References resolved |
| V06 | Coverage and semantics | Requirement mapping, assertions, T1–T8 coverage | Coverage rules satisfied |
| V07 | Dependency graph | DAG, dependencies, topological order | Graph valid |
| V08 | Environment and resource declarations | Profiles, limits, layer compatibility | Declarations coherent |
| V09 | Authorization policy | External grant binding, scope and expiry | Scope compatible; does not authorize by itself |
| V10 | Integrity and provenance | Digests, revisions, immutable package metadata | Integrity metadata consistent |
| V11 | Static acceptance | Aggregate all preceding diagnostics | ACCEPTED or REJECTED |

A stage may be NOT_EVALUATED when a prior stage blocks meaningful evaluation. A later-stage skip must be represented explicitly and must not be counted as success.

### 3.1 Overall static outcomes

- **ACCEPTED:** all required static stages pass; no blocking diagnostic exists.
- **REJECTED:** one or more blocking errors exist.
- **INCOMPLETE:** required inputs/revisions are unavailable, so a complete static determination cannot be made.
- **INVALID_INPUT:** package cannot be safely parsed or bounded.
- **NOT_EVALUATED:** a stage was skipped due to a prior blocking failure.

ACCEPTED means static package validity only. It does not mean AUTHORIZED, ENVIRONMENT_VERIFIED, READY_TO_EXECUTE or TESTS_PASSED.

## 4. Severity model

| Severity | Meaning | Static disposition |
|---|---|---|
| FATAL | Unsafe or unparseable package boundary; identity ambiguity that prevents reliable interpretation | Reject immediately |
| ERROR | Normative contract/schema violation or broken reference | Reject package |
| HIGH | Missing critical coverage, invalid dependency, insufficient authorization binding or missing mandatory safety control | Reject package |
| MEDIUM | Incomplete but non-blocking metadata or quality issue explicitly allowed by schema | Accept only if policy marks optional; report |
| LOW | Editorial or maintainability issue with no semantic impact | Report |
| INFO | Expected deferred item, explicit UNKNOWN or informational condition | Report; not a pass assertion |

Severity is not a substitute for execution status. A static ERROR does not mean a runtime test failed; it means the plan is invalid.

## 5. Canonical diagnostic record

Each diagnostic has the following logical fields:

| Field | Requirement |
|---|---|
| diagnostic_id | Stable code from section 6 |
| severity | FATAL, ERROR, HIGH, MEDIUM, LOW, INFO |
| stage | V00–V11 |
| subject_type | manifest, requirement, test_case, fixture, evidence, authorization, environment, dependency |
| subject_id | Canonical ID where available; otherwise manifest ID |
| field_path | Deterministic logical path, no raw secret values |
| message_template | Stable, non-sensitive description |
| observed_class | Type/enum/status category, not raw secret content |
| expected_rule | Rule identifier or normative section |
| disposition | REJECT, REPORT, DEFER, NOT_EVALUATED |
| related_ids | Sorted canonical IDs |
| rule_revision | Exact validator-rule revision |

Diagnostics must be sorted by stage, severity rank, diagnostic code, subject ID and field path. Related ID arrays must be lexically sorted. No timestamps, random identifiers or machine-specific paths may affect diagnostic ordering or canonical report digest. A separate report envelope may record generation time and validator build identity.

## 6. Error taxonomy and deterministic codes

### 6.1 Input and parsing

| Code | Severity | Condition | Disposition |
|---|---|---|---|
| RPS-MAN-V001 | FATAL | Input exceeds declared size/complexity bound | REJECT |
| RPS-MAN-V002 | FATAL | Invalid encoding or malformed document syntax | REJECT |
| RPS-MAN-V003 | FATAL | Duplicate object key detected | REJECT |
| RPS-MAN-V004 | ERROR | Canonical serialization cannot be produced under the declared version | REJECT |
| RPS-MAN-V005 | ERROR | Non-finite or unsupported identity-bearing numeric value | REJECT |
| RPS-MAN-V006 | ERROR | Manifest digest mismatch | REJECT |

### 6.2 Schema and structure

| Code | Severity | Condition | Disposition |
|---|---|---|---|
| RPS-MAN-V101 | ERROR | Missing required field | REJECT |
| RPS-MAN-V102 | ERROR | Field has wrong type or invalid shape | REJECT |
| RPS-MAN-V103 | ERROR | Unknown enum value | REJECT |
| RPS-MAN-V104 | ERROR | Unsupported manifest schema version | REJECT |
| RPS-MAN-V105 | ERROR | Forbidden/unknown field under strict schema policy | REJECT |
| RPS-MAN-V106 | ERROR | TEST_PLAN and EXECUTION_RESULTS concerns are mixed in one package | REJECT |
| RPS-MAN-V107 | HIGH | Required resource limit or stop condition absent | REJECT |

### 6.3 Identifiers and references

| Code | Severity | Condition | Disposition |
|---|---|---|---|
| RPS-MAN-V201 | ERROR | Canonical ID grammar invalid | REJECT |
| RPS-MAN-V202 | ERROR | Duplicate canonical ID within its namespace | REJECT |
| RPS-MAN-V203 | ERROR | ID domain disagrees with record domain | REJECT |
| RPS-MAN-V204 | ERROR | Unknown ID absent from referenced registry revision | REJECT |
| RPS-MAN-V205 | ERROR | Dangling requirement/test/fixture/evidence reference | REJECT |
| RPS-MAN-V206 | HIGH | Legacy alias used as primary ID | REJECT |
| RPS-MAN-V207 | ERROR | Alias target missing, cyclic or ambiguous | REJECT |
| RPS-MAN-V208 | ERROR | ID is reused for a different semantic assertion | REJECT |

### 6.4 Coverage and test semantics

| Code | Severity | Condition | Disposition |
|---|---|---|---|
| RPS-MAN-V301 | HIGH | IN_SCOPE requirement has no test mapping | REJECT |
| RPS-MAN-V302 | ERROR | Test has no IN_SCOPE requirement mapping | REJECT |
| RPS-MAN-V303 | HIGH | Required positive assertion missing | REJECT |
| RPS-MAN-V304 | HIGH | Required negative/fault assertion missing | REJECT |
| RPS-MAN-V305 | ERROR | Transaction reference is not one of T1–T8 | REJECT |
| RPS-MAN-V306 | HIGH | Required T1–T8 coverage path missing | REJECT |
| RPS-MAN-V307 | ERROR | Independent properties are improperly combined into one ambiguous test | REJECT |
| RPS-MAN-V308 | INFO | Requirement is explicitly DEFERRED_BY_CONTRACT | DEFER |
| RPS-MAN-V309 | ERROR | Deferred requirement is counted as an in-scope acceptance failure or silently promoted without amendment | REJECT |

### 6.5 Fixtures and evidence

| Code | Severity | Condition | Disposition |
|---|---|---|---|
| RPS-MAN-V401 | ERROR | Fixture reference has no declared version | REJECT |
| RPS-MAN-V402 | ERROR | FROZEN fixture has missing or malformed digest | REJECT |
| RPS-MAN-V403 | ERROR | NOT_CREATED fixture claims reviewed digest/byte evidence | REJECT |
| RPS-MAN-V404 | HIGH | Test lacks mandatory evidence specification | REJECT |
| RPS-MAN-V405 | ERROR | Evidence reference has no schema/class definition | REJECT |
| RPS-MAN-V406 | HIGH | PASS result lacks mandatory evidence pointer | REJECT |
| RPS-MAN-V407 | ERROR | Result references a fixture digest different from the frozen plan | REJECT |
| RPS-MAN-V408 | HIGH | Evidence schema permits secrets, raw prompts or prohibited payload content | REJECT |

### 6.6 Dependencies and execution plan

| Code | Severity | Condition | Disposition |
|---|---|---|---|
| RPS-MAN-V501 | ERROR | Dependency references unknown test | REJECT |
| RPS-MAN-V502 | ERROR | Dependency graph contains a cycle | REJECT |
| RPS-MAN-V503 | HIGH | Test is scheduled before required prerequisite | REJECT |
| RPS-MAN-V504 | ERROR | Implicit or undocumented dependency waiver | REJECT |
| RPS-MAN-V505 | HIGH | Descendant is scheduled despite blocked prerequisite | REJECT |
| RPS-MAN-V506 | ERROR | Layer is incompatible with declared operations | REJECT |

### 6.7 Environment and authorization

| Code | Severity | Condition | Disposition |
|---|---|---|---|
| RPS-MAN-V601 | MEDIUM | Environment capability is UNKNOWN | REPORT |
| RPS-MAN-V602 | ERROR | Environment profile claims capability without evidence reference | REJECT |
| RPS-MAN-V603 | HIGH | Write-capable test has no authorization class reference | REJECT |
| RPS-MAN-V604 | HIGH | External authorization missing, expired, revoked or unverifiable | REJECT execution eligibility |
| RPS-MAN-V605 | HIGH | Requested operation exceeds granted scope/resource limits | REJECT execution eligibility |
| RPS-MAN-V606 | HIGH | Disposable root absent, ambiguous or overlaps protected repository paths | REJECT execution eligibility |
| RPS-MAN-V607 | HIGH | Cleanup or crash injection requested without explicit separate authorization | REJECT execution eligibility |
| RPS-MAN-V608 | ERROR | Manifest self-assertion is treated as authorization proof | REJECT |

### 6.8 Integrity and provenance

| Code | Severity | Condition | Disposition |
|---|---|---|---|
| RPS-MAN-V701 | ERROR | Contract or registry revision unavailable | INCOMPLETE/REJECT |
| RPS-MAN-V702 | ERROR | Frozen manifest package digest mismatch | REJECT |
| RPS-MAN-V703 | ERROR | Frozen package modified without new revision | REJECT |
| RPS-MAN-V704 | ERROR | Validator report omits validator-rule revision | REJECT |
| RPS-MAN-V705 | HIGH | Execution result references a different manifest digest | REJECT result |
| RPS-MAN-V706 | ERROR | Provenance chain contains inconsistent or missing supersession reference | REJECT |

## 7. Validation rule details

### 7.1 Canonical input boundary

- Enforce explicit maximum byte size, nesting depth, collection size and string length before full semantic processing.
- Reject duplicate JSON object keys at every nesting level.
- Decode using the declared UTF-8 contract; do not silently normalize Unicode.
- Reject unsupported numeric forms in identity-bearing fields.
- Distinguish booleans from integers where typed identity requires it.
- Do not repair malformed input, reorder external files or rewrite the manifest.

### 7.2 Schema strictness

- The validator must select exactly one schema version from the manifest header.
- Unknown fields are rejected unless that specific schema version explicitly defines an extension namespace.
- Extensions must be namespaced, typed and versioned; they cannot override normative fields.
- A future schema version is not interpreted optimistically by an older validator.

### 7.3 Identifier and alias handling

- Canonical IDs are the only accepted primary references.
- Legacy IDs are accepted only in an explicit migration/alias input section, never in frozen test definitions or results.
- Alias resolution must be one-to-one for a given source-document context; ambiguous aliases are errors.
- IDs cannot be reassigned after retirement or supersession.

### 7.4 Coverage semantics

- Every IN_SCOPE requirement must have at least one test case.
- Every test case must point to one or more IN_SCOPE requirements.
- Required T1–T8 positive and negative paths must be represented.
- A coverage mapping is documentation, not evidence of execution.
- Deferred-by-contract requirements are listed separately and excluded from the first-slice denominator.
- No missing test can be waived merely by reducing the manifest's declared domain list.

### 7.5 Dependency semantics

- Dependencies form a directed acyclic graph.
- A topological order must be deterministic for equal-priority independent nodes.
- A test requiring a fixture, environment capability or authorization gate cannot precede that gate.
- Waivers must identify the waived dependency, rationale, authority, scope and expiry; no implicit waiver.
- A prerequisite result of NOT_RUN, BLOCKED, INCONCLUSIVE, FAIL or INVALIDATED does not satisfy a PASS dependency.

### 7.6 Authorization semantics

Static validation may check that required authorization references exist and that declared scope is internally consistent. Only an external trusted authorization source can establish grant validity. A structurally valid authorization reference does not grant permission.

Authorization eligibility is evaluated independently from static package acceptance. Missing or expired authorization blocks execution, not necessarily the ability to review a plan.

## 8. T1–T8 static acceptance checklist

| Transaction | Required plan assertions | Required negative path | Static acceptance condition |
|---|---|---|---|
| T1 | Atomic job + one partition; idempotent same request | Partial creation rollback; same key/different request no mutation | Both paths represented and evidence specified |
| T2 | CREATED→RUNNING with initial lease; reclaim advances generation | Equality expiry and failed acquisition no mutation | Boundary and fencing assertions present |
| T3 | Current generation activates one attempt | Stale generation/duplicate terminal transition rejected | One-active/one-terminal invariants mapped |
| T4 | Artifact staging, verification, no-replace publication outside DB write transaction | Interrupted stage cannot expose partial final object | Filesystem properties separately specified |
| T5 | Output, partition binding, attempt completion and outbox event atomically commit | Failure at every logical DB write boundary | Full state rollback assertion and event identity included |
| T6 | Readback resolves commit-then-lost-ack | Rollback-then-lost-ack safe retry | Both uncertainty branches included |
| T7 | Job SUCCEEDED only after partition COMMITTED | Premature/conflicting terminal state rejected | Positive and negative state transitions included |
| T8 | Current generation atomically fails attempt/partition/job | Stale generation rejected; no output event | Failure event absence and terminal constraints included |

This checklist validates representation in the plan only. It does not validate SQLite or filesystem behavior.

## 9. Filesystem acceptance checklist

Each property is independently represented:
- atomic final-name visibility;
- no-replace publication;
- exact content integrity;
- file-content synchronization;
- directory-entry synchronization;
- crash-point recovery behavior.

The manifest must identify platform/environment assumptions and evidence separately. Unsupported/unknown directory durability is not silently treated as success. Process termination cannot stand in for power-loss testing. Crash and destructive fault injection require separate authorization.

## 10. Authorization and safety acceptance checklist

A write-capable plan is execution-ineligible unless:
- an independently verifiable grant exists;
- grant scope identifies exact operation classes and disposable root;
- grant is current and not revoked;
- resource ceilings are explicit;
- stop conditions are declared;
- cleanup permission is separate;
- crash/fault injection permission is separate;
- protected repository boundaries are excluded;
- no provider, shadow, pilot, benchmark or adaptive experiment is included without its own approval.

Current state remains: read-only preflight not authorized; environment inventory not run; disposable root not approved; DB/filesystem tests not authorized; crash injection not authorized; source/test changes not authorized; execution not authorized.

## 11. Static acceptance checklist

A future reviewer should mark each item ACCEPTED, REJECTED or NOT_EVALUATED:

### Package and schema
- [ ] Supported manifest schema version.
- [ ] TEST_PLAN and EXECUTION_RESULTS separated.
- [ ] Required fields and strict types satisfied.
- [ ] Canonical input and package digest verified.
- [ ] Contract and registry revisions resolvable.

### Identity and references
- [ ] Canonical ID grammar and namespace uniqueness.
- [ ] Domain alignment.
- [ ] No legacy alias as primary key.
- [ ] All references resolve.
- [ ] No retired ID reuse or ambiguous alias.

### Coverage and dependencies
- [ ] Every IN_SCOPE requirement maps to tests.
- [ ] Every test maps to IN_SCOPE requirements.
- [ ] T1–T8 positive and negative paths represented.
- [ ] Deferred features excluded with explicit disposition.
- [ ] Dependency graph acyclic and deterministic.
- [ ] No implicit waiver or blocked prerequisite scheduling.

### Fixtures and evidence
- [ ] Fixture status, version and digest claims consistent.
- [ ] No invented digest for NOT_CREATED fixture.
- [ ] Mandatory evidence specs exist.
- [ ] Evidence excludes secrets and prohibited payloads.
- [ ] Any PASS result has required evidence and exact plan/fixture digests.

### Environment, authorization and safety
- [ ] Environment facts evidenced or explicitly UNKNOWN.
- [ ] Resource limits and stop conditions complete.
- [ ] External authorization independently verifiable.
- [ ] Scope, expiry and resource limits match.
- [ ] Disposable root is approved and disjoint from protected paths.
- [ ] Cleanup and crash injection separately authorized.

### Provenance and final report
- [ ] Frozen revisions immutable.
- [ ] Supersession chain consistent.
- [ ] Validator-rule revision recorded.
- [ ] Diagnostics deterministic and redacted.
- [ ] Static ACCEPTED is not represented as execution authorization or test success.

A NOT_EVALUATED item prevents overall static ACCEPTED when it is mandatory. A checklist is not complete merely because no errors were observed in a partial run.

## 12. Deterministic report format

A future report contains:
1. Report schema/version.
2. Manifest ID and digest, if computable.
3. Contract/registry revisions.
4. Validator build and rule revision.
5. Overall static outcome.
6. Stage outcome V00–V11.
7. Diagnostic count by severity and code.
8. Ordered diagnostic list.
9. Requirement coverage totals and unmapped IDs.
10. T1–T8 positive/negative coverage matrix.
11. Dependency DAG result and topological order.
12. Fixture/evidence completeness.
13. Environment UNKNOWN/VERIFIED inventory.
14. Authorization eligibility decision, clearly separate from static validity.
15. Deferred-by-contract inventory.
16. Report digest and provenance.

No host-specific path, secret, prompt, provider output or raw artifact content should appear in diagnostics. Sensitive detail is represented by stable classifications and redacted references.

## 13. Versioning and change control

- Diagnostic codes are permanent; retired codes remain reserved.
- A code's meaning must never be silently changed.
- A severity change or changed rejection behavior increments the validator rule major version.
- Additive diagnostics that preserve semantics increment the minor version.
- Editorial changes with no semantic impact increment patch version.
- A manifest schema breaking change requires a new schema major version and migration specification.
- Frozen reports retain the exact validator/rule version used at evaluation time.
- New contract requirements receive new Phase 79N IDs; existing IDs are not recycled.
- Every schema/contract/registry migration must define old-to-new mappings and handling for unknown fields/references.

## 14. Non-goals and deferred capabilities

This validation specification does not authorize or implement:
- lease renewal/release;
- multiple partitions;
- schedulers or worker services;
- outbox dispatch;
- release registry;
- garbage collection;
- backup/restore;
- distributed locks or cloud/network filesystems;
- performance/load benchmarks;
- live trace replay, shadow operation, provider calls, pilots or adaptive RAS experiments.

These remain DEFERRED_BY_CONTRACT unless a separately reviewed contract amendment changes scope.

## 15. Protected repository boundaries

Any future work remains additive and replay-specific. Preserve existing OpenAI-specific executor/aggregator and frozen pilot artifacts; C1 executor and provider-agnostic interfaces; fixed `FourConditionRunner` and A/B/C/D semantics; experiment ledger; checkpoint manager/schema; shared budget guard; unrelated research; and all untracked/ignored files.

This phase does not authorize repository preflight, environment inspection, source/test changes, manifest creation, schema implementation, database/artifact directory creation, probes, test execution, replay, provider calls, shadow sessions, pilots, benchmarks or experiments.

## 16. Relationship to primary RAS research

Replay persistence is supporting offline-evaluation infrastructure. The primary research question remains adaptive runtime architecture selection and switching from task requirements and runtime observations while balancing success, computational cost, latency and risk.

The fixed C1/C2 causal intervention, partial-execution recovery investigation and adaptive RAS policy comparison remain separate. This phase makes no claim of implementation, empirical reliability, causal benefit, policy effectiveness or literature novelty.

## 17. Phase conclusion and next step

Phase 79P defines deterministic static-validation stages, diagnostic schema, severity semantics, stable error taxonomy, T1–T8 acceptance checklist, filesystem and authorization gates, report ordering, and versioning rules.

**No validator or manifest instance was created. No fixtures, harness, source/test changes, repository preflight, environment inspection, SQLite/filesystem probe, database/artifact directory, test execution, replay, provider call, shadow session, pilot, benchmark or experiment was performed.**

**Decision:** GO for documentation-only continuation. NO-GO for validator/manifest/harness/fixture implementation and all operational execution pending separate authorization and prerequisites.

**Next phase:** Phase 79Q — Replay Persistence Manifest Schema-to-Registry Consistency Audit and Static Validation Decision Record. It will audit the specifications for internal contradictions, ambiguous rules and missing validation coverage, without implementing a validator or creating a manifest.
