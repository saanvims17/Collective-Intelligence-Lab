# Phase 79T — Replay Persistence Manifest Amendment Consistency Audit and Freeze-Readiness Decision

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Audit inputs:** Phases 79G, 79N, 79O, 79P, 79R and 79S  
**Audit type:** Documentation-level consistency and authorization-gate review  
**Decision:** HOLD manifest/schema freeze; GO additive replay-persistence implementation against Phase 79G only; validator implementation remains gated on a reconciled manifest contract.

## 1. Executive decision

This audit compares the Phase 79S TEST_PLAN and EXECUTION_RESULTS amendment draft against the normative six-table/T1–T8 contract (79G), canonical identifier registry (79N), predecessor manifest specification (79O), validation taxonomy (79P), amendment plan (79R), and the actual repository tree on the named branch.

The review finds that Phase 79S materially improves separation of plan definitions, execution results, static validity, and external eligibility. It is not yet safe to freeze as a machine-readable contract. Several identity and lifecycle ambiguities would permit two implementations to interpret the same package differently.

| Workstream | Decision | Reason |
|---|---|---|
| Replay-persistence vertical-slice implementation | GO, strictly against Phase 79G | Six-table and T1–T8 contract is independently normative and sufficiently bounded; additive paths are absent remotely. |
| Manifest package/schema freeze | HOLD | Package identity duplication, lifecycle/authority coupling, results aggregation, digest preimage and result-event semantics need amendment. |
| Manifest validator implementation | HOLD pending amendment | A validator would otherwise encode ambiguous identity and lifecycle rules. |
| Read-only remote repository preflight | PARTIAL | Remote tree and target paths inspected; actual developer worktree/untracked/ignored state is unavailable. |
| Local disposable capability tests | Authorized by user; not yet run in this audit | Must follow implementation in a disposable root. |
| Target Mac environment verification | UNKNOWN | Current execution environment is Linux/overlayfs, not the user's Mac. |
| Live provider, replay, shadow, pilot or adaptive RAS work | NOT AUTHORIZED | Explicitly outside the granted scope. |

No source, test, database or runtime artifact is created by this audit.

## 2. Pinned source revisions

| Source | Path | Blob SHA |
|---|---|---|
| 79G | `research/runtime_architecture_switching/audits/phase_79g_replay_persistence_consolidated_contract_amendment_final_implementation_gate.md` | `1555f63498fbb861a3b02f9674fb524328109f8a` |
| 79N | `research/runtime_architecture_switching/audits/phase_79n_replay_persistence_canonical_test_id_registry_contract_assertion_traceability.md` | `c425a51bdf931fc3aef536497b6d9994bc4922e7` |
| 79O | `research/runtime_architecture_switching/audits/phase_79o_replay_persistence_requirement_coverage_closure_test_manifest_schema_specification.md` | `1eac9ba196417a041cdff86f701dc64a05cca45f` |
| 79P | `research/runtime_architecture_switching/audits/phase_79p_replay_persistence_manifest_validation_error_taxonomy_static_acceptance_checklist.md` | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` |
| 79R | `research/runtime_architecture_switching/audits/phase_79r_replay_persistence_manifest_contract_amendment_canonical_registry_reconciliation_plan.md` | `05266f0517eb950aa8c9c9d3d618dd06d9ec8ff5` |
| 79S | `research/runtime_architecture_switching/audits/phase_79s_replay_persistence_manifest_validator_specification_amendment_draft.md` | `90cdaf3a06ab86ef9390dab8143c2ecf315acb8c` |

The branch head at audit time was `a057e50c5ebf76bffb21e33b681ee8a109e77a57`. Phase 79N's registry path is the actual canonical path above; no guessed alternate registry filename is used.

## 3. Audit method and evidence limits

1. Fetched the six named documents from the target branch and compared their normative statements.
2. Retrieved the Phase 79N requirement and test-case registry sections and checked the canonical identifier grammar and mappings.
3. Retrieved the exact Phase 79P diagnostic code table and compared Phase 79S package-kind/axis clarifications.
4. Inspected remote directory listings for `src/`, `src/persistence/`, `src/checkpoint/`, `tests/`, and `audits/`.
5. Inspected the declared requirements, pytest configuration, replay-related existing persistence/checkpoint files, and frozen pilot configuration.
6. Read only the execution container's runtime metadata. No target-machine or filesystem write probe was run.

This is not a full local worktree audit. The GitHub contents API cannot reveal uncommitted, untracked, ignored, or locally modified files on the user's Mac. No claim is made that the user's working tree is clean.

## 4. Confirmed canonical registry coverage

The Phase 79N registry contains the following requirement families and canonical test cases. These are registered IDs, not existing executable test functions.

| Domain | Requirement IDs | Canonical test-case range |
|---|---|---|
| CAN | `RPS-CAN-001`–`RPS-CAN-006` | `RPS-TC-CAN-001`–`RPS-TC-CAN-008` |
| SCH | `RPS-SCH-001`–`RPS-SCH-006` | `RPS-TC-SCH-001`–`RPS-TC-SCH-006` |
| JOB | `RPS-JOB-001`–`RPS-JOB-006` | `RPS-TC-JOB-001`–`RPS-TC-JOB-006` |
| LSE | `RPS-LSE-001`–`RPS-LSE-006` | `RPS-TC-LSE-001`–`RPS-TC-LSE-006` |
| TXN | `RPS-TXN-001`–`RPS-TXN-009` | `RPS-TC-TXN-001`–`RPS-TC-TXN-010` |
| EVT | `RPS-EVT-001`–`RPS-EVT-004` | `RPS-TC-EVT-001`–`RPS-TC-EVT-003` |
| ART | `RPS-ART-001`–`RPS-ART-004` | `RPS-TC-ART-001`–`RPS-TC-ART-004` |
| DUR | `RPS-DUR-001`–`RPS-DUR-003` | `RPS-TC-DUR-001`–`RPS-TC-DUR-003` |
| ISO | `RPS-ISO-001`–`RPS-ISO-004` | `RPS-TC-ISO-001`–`RPS-TC-ISO-004` |
| INT | `RPS-INT-001` | `RPS-TC-INT-001` |

Phase 79N also defines fixture IDs, evidence-class IDs and authorization-class IDs. Their presence in the registry does not create fixture bytes, evidence instances, or grants. The canonical grammar remains:
- `RPS-<DOMAIN>-<NNN>`
- `RPS-TC-<DOMAIN>-<NNN>`
- `RPS-FX-<DOMAIN>-<NNN>`
- `RPS-EV-<DOMAIN>-<NNN>`
- `RPS-AUTH-<CLASS>-<NNN>`

The Phase 79S requirement to resolve full IDs against the pinned Phase 79N revision is correct. Short forms such as `CAN-001` in explanatory tables are display notation only and must never be accepted as machine primary IDs.

## 5. Finding register

### F-79T-01 — Package identity is duplicated

**Severity:** HIGH  
**Evidence:** 79S common envelope defines `package_id`; TEST_PLAN header additionally defines `manifest_id`; EXECUTION_RESULTS header additionally defines `results_package_id`.  
**Impact:** Two identifiers can diverge, leaving unclear which one participates in package digest, registry references, supersession, result binding and validator reports.  
**Required resolution:** Make `package_id` the single canonical identity for either package kind. Remove `manifest_id` and `results_package_id` as independent identity fields. For a results package, `bound_manifest_id` must equal the TEST_PLAN's `package_id`; `bound_manifest_digest` pins its digest. If compatibility aliases are needed, they must be derived presentation aliases and excluded from canonical input, never independently writable fields.  
**Closure evidence:** Updated schema tables, digest preimage examples, binding examples and tests proving mismatch cannot be represented.

### F-79T-02 — Plan lifecycle incorrectly contains AUTHORIZED

**Severity:** CRITICAL  
**Evidence:** 79S plan lifecycle includes `AUTHORIZATION_PENDING` and `AUTHORIZED`, while Sections 9 and 13 correctly state that eligibility is an external controller decision and the manifest cannot authorize itself.  
**Impact:** A plan could appear authorized by changing its own lifecycle field. This contradicts the trust boundary and could be mistaken for permission to write.  
**Required resolution:** Plan lifecycle must describe document governance only: `DRAFT`, `REVIEWED`, `FROZEN`, `SUPERSEDED`, `REJECTED`. Remove authorization states. Keep external eligibility exclusively on the independent eligibility axis, bound to package digest, operations, disposable root/database, resource limits, authority and expiry.  
**Closure evidence:** Enum update and negative validator tests proving no plan field can grant or imply authorization.

### F-79T-03 — Results package lifecycle aggregation is underspecified

**Severity:** HIGH  
**Evidence:** 79S defines package lifecycle `OPEN`, `COMPLETE`, `STOPPED`, `INVALIDATED`, `SUPERSEDED`, while individual result records include `RUNNING`.  
**Impact:** A package could be marked COMPLETE while an attempt remains RUNNING, or STOPPED while a result remains indefinitely RUNNING. Different validators may aggregate package status differently.  
**Required resolution:** Specify deterministic package-level aggregation. COMPLETE requires all required test cases to have a terminal, non-RUNNING latest result and all required evidence/coverage conditions satisfied. STOPPED forbids new attempts and requires any in-flight attempt to be terminalized as INCONCLUSIVE or INVALIDATED through an append-only result event/record. INVALIDATED dominates COMPLETE/STOPPED when integrity or isolation is violated. SUPERSEDED requires an explicit successor package and digest. OPEN may contain RUNNING results.  
**Closure evidence:** Complete transition table and table-driven aggregation tests.

### F-79T-04 — Append-only result semantics conflict with RUNNING status

**Severity:** CRITICAL  
**Evidence:** 79S says result records are append-only and corrections create a new result ID, but a result status can be RUNNING and later must become terminal. It does not specify whether the same row mutates or a new row supersedes it.  
**Impact:** Either append-only history is violated or a running attempt cannot be closed unambiguously.  
**Required resolution:** Model result history as immutable events/records. A RUNNING record may be followed by a new record with a new `result_id`, same test/session/attempt identity, next `result_sequence`, and `supersedes_result_id` pointing to the RUNNING record. Only the latest valid chain head is authoritative. Define permitted transitions: RUNNING → PASS/FAIL/INCONCLUSIVE/INVALIDATED; NOT_RUN/BLOCKED/SKIPPED_AUTHORIZATION are terminal records and cannot transition. Corrections to terminal outcomes require a new explicitly classified correction/supersession record and retained prior evidence.  
**Closure evidence:** Transition matrix, chain validation and duplicate/cycle/branch rejection tests.

### F-79T-05 — Digest contract needs one exact preimage statement

**Severity:** HIGH  
**Evidence:** 79S removes only top-level `package_digest`, uses SHA-256 over canonical UTF-8, and refers to Phase 79G/79N canonicalization. Phase 79G defines `ras-replay-json-v1` for request identity and exact SQL bytes for migration identity, but does not fully define the generic package canonicalization envelope.  
**Impact:** A package digest can differ across serializers or implementations despite equivalent data.  
**Required resolution:** Pin a package canonicalization identifier and exact byte contract: strict UTF-8; duplicate-key rejection at parse boundary; sorted object keys; compact separators; no non-finite or floating identity values; no implicit Unicode normalization; exact JSON scalar distinction; top-level `package_digest` omitted and no other field omitted; SHA-256 over the resulting bytes. Do not add constant-time comparison as a correctness requirement; use it as an implementation hardening measure where available. Keep request identity and migration checksum preimages separate and unchanged.  
**Closure evidence:** Canonical byte vectors and package digest vectors for both package kinds, including null/missing, Unicode and nested-object cases.

### F-79T-06 — Diagnostic taxonomy mapping must preserve original code semantics

**Severity:** HIGH  
**Evidence:** 79P exact definitions: V401 fixture version absent; V402 malformed frozen fixture digest; V403 NOT_CREATED fixture claims reviewed digest/byte evidence; V404 mandatory evidence spec absent; V405 evidence class/schema absent; V406 PASS result lacks mandatory evidence pointer; V407 result fixture digest differs from frozen plan; V408 evidence schema permits prohibited content. V701 contract/registry revision unavailable; V702 frozen manifest digest mismatch; V703 frozen package modified without new revision; V704 validator report omits validator-rule revision; V705 execution result references a different manifest digest; V706 provenance/supersession inconsistency. 79S's package-kind clarification maps V406 to EXECUTION_RESULTS and V705 to EXECUTION_RESULTS and separates V701 missing from contradictory revisions.  
**Impact:** A package-kind-aware validator may accidentally change the meaning of a stable diagnostic code or classify a missing registry as a hard contradiction.  
**Required resolution:** Preserve the exact Phase 79P predicates. V401–V405 and V407–V408 remain fixture/evidence specification checks on TEST_PLAN (or BOTH only where a result's evidence payload is being validated). V406 is EXECUTION_RESULTS only. V701 is INCOMPLETE when the pinned authoritative revision cannot be retrieved; a supplied revision that is present but mismatches the required pinned revision is REJECTED under the same code with a distinct deterministic detail discriminator. V702 is the package's own frozen digest mismatch. V705 is a results package bound to a different plan digest. Do not conflate V702 and V705.  
**Closure evidence:** Exact code-to-predicate mapping and one positive/negative test per distinction.

### F-79T-07 — Result identity, sequence and attempt rules are incomplete

**Severity:** HIGH  
**Evidence:** 79S requires unique result IDs, unique sequence values and monotonically increasing attempt numbers within test/session, but does not define contiguous versus merely increasing sequences, same-attempt terminalization, duplicate event identity, or branching supersession.  
**Impact:** Two histories could both validate while disagreeing about the authoritative result.  
**Required resolution:** Define package-local `result_sequence` as strictly increasing and unique; gaps are allowed only if explicitly recorded as reserved/aborted sequence numbers, otherwise require contiguous 1..N. Define attempt_number as positive and strictly increasing per (test_case_id, execution_session_id). A test attempt has one RUNNING head at most; it can have exactly one terminal successor. A supersession chain must be acyclic, single-parent/single-child for a RUNNING terminalization, and must not cross test, session or attempt identities. Duplicate result ID, sequence, attempt start or terminal outcome is rejected.  
**Closure evidence:** Deterministic ordering rules and tests for duplicates, gaps, branching, cross-attempt links and cycles.

### F-79T-08 — Prerequisite node state is conflated with static validation

**Severity:** HIGH  
**Evidence:** 79S defines typed prerequisite nodes and status predicates, while also requiring environment and authorization gates to be evaluated before write-capable operations. Static validation stages include environment/resource and authorization-reference shape.  
**Impact:** A static validator could incorrectly claim a live capability or current grant is verified from a declaration.  
**Required resolution:** Static validation checks only declared structure, registered class IDs, expected capabilities and reference shape. Runtime observations and authorization decisions are external evidence records, not produced by the static validator. Eligibility controller evaluates evidence freshness, authority, exact digest/scope/root and expiry. The prerequisite DAG can represent external gates but must not itself evaluate or mint them.  
**Closure evidence:** Typed node status ownership matrix and tests that static validation returns NOT_ASSESSED for external eligibility.

### F-79T-09 — Six-table schema expectation must remain contract-derived

**Severity:** MEDIUM  
**Evidence:** 79G fixes exactly six tables and their named fields/constraints; 79S correctly leaves implementation-dependent column values TBD.  
**Impact:** Over-eager manifest generation could invent column defaults, SQL expressions, index names or exact types not normatively specified.  
**Required resolution:** Preserve exactly the six table names. For each typed schema expectation, distinguish contract-fixed facts from implementation choices. Use explicit `TBD`/unresolved state for unspecified declared type/default/check expression/index name; validator must reject an executable frozen plan with unresolved required expectations, but permit a documentation draft marked non-executable.  
**Closure evidence:** Six-table assertion and no fabricated SQL expectation values.

### F-79T-10 — Fixture freeze and executable-plan semantics need explicit decision

**Severity:** MEDIUM  
**Evidence:** 79S permits a frozen documentation-only plan with unresolved fixtures only if non-executable and eligibility INELIGIBLE.  
**Impact:** “FROZEN” can be read as executable-ready despite missing immutable fixture bytes.  
**Required resolution:** Distinguish document immutability from execution readiness. FROZEN means immutable plan content only. A separate derived `execution_readiness` value may be READY/NOT_READY and cannot grant authority. An executable plan requires every included fixture to be FROZEN with byte length and reviewed digest; otherwise it remains non-executable. Eligibility remains separately external.  
**Closure evidence:** Lifecycle/readiness matrix and negative validator tests.

### F-79T-11 — Evidence class IDs and evidence instance IDs need distinct namespaces

**Severity:** MEDIUM  
**Evidence:** 79N defines `RPS-EV-<DOMAIN>-<NNN>` as evidence classes; 79S uses `evidence_id` for class specifications and `evidence_refs` for instances without a separate grammar.  
**Impact:** A registry class ID may be mistaken for proof that an evidence file exists.  
**Required resolution:** Name the registry field `evidence_class_id`; use separate package-local `evidence_instance_id` and content digest for actual evidence. Evidence instances must bind to one class, one result/test, and one exact byte digest; no evidence instance can be synthesized by a class reference.  
**Closure evidence:** Typed schema and dangling/mismatched instance tests.

### F-79T-12 — Target environment and local worktree evidence remain incomplete

**Severity:** HIGH  
**Evidence:** Remote tree inspection found the target additive directories absent. The available container reports Python 3.13.5, SQLite 3.46.1 and Linux overlayfs. No local checkout exists in this execution environment; Git clone failed due unavailable DNS.  
**Impact:** Remote branch checks cannot detect local untracked/ignored files on the user's Mac. The container cannot establish the target Mac's Python/SQLite versions, mount options, no-replace behavior or fsync guarantees.  
**Required resolution:** Continue only in an isolated disposable environment for this implementation session. Mark target-machine facts UNKNOWN. Before deployment/use on the Mac, run the approved read-only local collision/status review and platform capability suite in a user-controlled disposable root. Do not overwrite or clean any local content.  
**Closure evidence:** Captured local status/path inventory and target-platform evidence; neither is available yet.

## 6. Phase 79P diagnostic code preservation matrix

| Code | Exact predicate retained | 79S disposition |
|---|---|---|
| V401 | Fixture reference has no declared version | TEST_PLAN |
| V402 | FROZEN fixture has missing or malformed digest | TEST_PLAN |
| V403 | NOT_CREATED fixture claims reviewed digest/byte evidence | TEST_PLAN |
| V404 | Test lacks mandatory evidence specification | TEST_PLAN |
| V405 | Evidence reference has no schema/class definition | TEST_PLAN |
| V406 | PASS result lacks mandatory evidence pointer | EXECUTION_RESULTS |
| V407 | Result fixture digest differs from frozen plan | EXECUTION_RESULTS |
| V408 | Evidence schema permits secrets/raw prompts/prohibited payload | TEST_PLAN or BOTH for actual evidence content |
| V701 | Contract or registry revision unavailable | BOTH; unavailable => INCOMPLETE, contradictory supplied revision => REJECTED |
| V702 | Frozen package digest mismatch | BOTH |
| V703 | Frozen package modified without new revision | BOTH |
| V704 | Validator report omits validator-rule revision | BOTH |
| V705 | Results package references a different plan digest | EXECUTION_RESULTS |
| V706 | Provenance/supersession chain inconsistent or missing | BOTH |

This mapping is a preservation audit, not a new taxonomy version. Any future change to a predicate requires an explicit versioned amendment.

## 7. Remote repository preflight observations

### 7.1 Repository and branch

- Repository: `saanvims17/Collective-Intelligence-Lab`
- Branch: `research/race-v2-stochastic-simulator`
- Branch head observed: `a057e50c5ebf76bffb21e33b681ee8a109e77a57`
- Repository is public and GitHub reports push permission for the connected account.

### 7.2 Additive path collision checks

Remote contents listing showed:
- `research/runtime_architecture_switching/src/ras_replay/`: absent at audit time.
- `research/runtime_architecture_switching/tests/ras_replay/`: absent at audit time.
- Existing `src/persistence/`, `src/checkpoint/`, `src/agent/`, and `tests/` remain separate.
- Existing `database.py`, `experiment_ledger.py`, checkpoint manager/schema, C1, OpenAI executor/aggregator and frozen pilot configuration are present and are protected.

Remote absence does not prove local absence. GitHub's contents API does not expose uncommitted/untracked/ignored local state.

### 7.3 Environment evidence

The isolated execution container reports:
- Python 3.13.5.
- SQLite 3.46.1.
- Linux x86_64, overlayfs.
- Pydantic 2.13.5.
- pytest 9.0.2 (outside the repository's declared `pytest>=8,<9` range).
- `python-dotenv` import available.

No filesystem write probe, crash test, SQLite capability test or benchmark has been run in this audit. These versions are not attributed to the user's Mac.

## 8. Implementation authorization and safe sequencing

The user explicitly authorized:
1. Read-only repository/environment preflight.
2. Additive replay-persistence implementation, manifest schemas, validator, minimal harness and tests.
3. Capability-test execution in a disposable test area.

This authorization does not waive the unresolved manifest/schema freeze gate. The safe sequence is:

1. **Replay persistence core:** implement only the Phase 79G six-table/T1–T8 vertical slice in new `src/ras_replay/` files. Do not edit existing persistence/checkpoint/agent modules.
2. **Disposable tests:** create a fresh, explicitly bounded temporary root outside the repository and run synthetic-only tests. No cleanup of unrelated content.
3. **Manifest amendment:** close F-79T-01 through F-79T-11 in a new documentation revision.
4. **Schema freeze decision:** request/review a separate explicit freeze decision after amendment closure. Until then, validator schemas are provisional and must not be labelled frozen.
5. **Validator/harness:** implement only against the reviewed versioned contract; keep static validation separate from external eligibility.
6. **Target Mac verification:** repeat path collision/read-only preflight and platform-specific tests in the actual target environment before relying on durability claims.

No live provider calls, live traces, replay jobs/datasets, shadow sessions, pilots, benchmarks or adaptive RAS experiments are included.

## 9. Protected repository boundaries

The following remain unchanged:
- `src/persistence/database.py` and `src/persistence/experiment_ledger.py`;
- `src/checkpoint/manager.py` and `src/checkpoint/schema.py`;
- C1 executor and provider-agnostic execution contracts;
- fixed `FourConditionRunner` and A/B/C/D treatment semantics;
- shared budget guard and token accounting;
- OpenAI-specific executor, aggregator and frozen OpenAI pilot configuration/artifacts;
- all unrelated source, tests, configs, artifacts, research and untracked/ignored files.

New code must be additive under the dedicated replay namespace. No automated cleanup or destructive migration is permitted.

## 10. Freeze-readiness checklist

| Gate | Status | Closure condition |
|---|---|---|
| Canonical package identity | HOLD | One `package_id` per package |
| Plan lifecycle vs authority | HOLD | No self-authorizing lifecycle values |
| Results lifecycle aggregation | HOLD | Deterministic aggregation and terminalization |
| Append-only result history | HOLD | Immutable status-event chain |
| Package digest bytes | HOLD | Exact canonicalization and vectors |
| Error taxonomy preservation | HOLD | Exact V401–V408/V701–V706 predicates |
| Result identity/order | HOLD | Monotonic, acyclic, single-head rules |
| Prerequisite ownership | HOLD | Static validator cannot assert live eligibility |
| Six-table schema expectations | CONDITIONAL | Six names fixed; unspecified values stay TBD |
| Fixture readiness | HOLD | FROZEN plan distinct from execution readiness |
| Evidence class/instance distinction | HOLD | Separate identities and digests |
| Remote additive paths | PASS | Target paths absent remotely |
| Actual local worktree | UNKNOWN | Local status/untracked/ignored inventory unavailable |
| Target Mac capabilities | UNKNOWN | Platform evidence unavailable |

**Decision: manifest/schema freeze remains HOLD.** Phase 79S is not a safe frozen validator contract. The next documentation amendment should resolve F-79T-01 through F-79T-11. The independent Phase 79G replay-persistence core may proceed under the user's explicit implementation authorization, subject to the isolated-workspace limitation recorded above.

## 11. Phase conclusion and next step

Phase 79T confirms that the Phase 79N canonical requirement and test-case IDs are available and that the Phase 79P code identities can be preserved. It identifies concrete package identity, lifecycle, append-only result, digest, environment/authorization and evidence-model issues that must be resolved before manifest/schema freeze.

**Next:** implement the Phase 79G replay-persistence core additively in the dedicated replay namespace and synthetic test area. In parallel, author Phase 79U to close the manifest-contract findings. The manifest validator must remain gated until the corrected contract is reviewed and separately frozen.

**Execution statement:** This phase changed documentation only. No source/tests, databases, artifact roots, fixtures, harness, capability tests, provider calls, replay jobs, shadow sessions, pilots, benchmarks or experiments were created or executed.
