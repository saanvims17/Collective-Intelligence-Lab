# Phase 80B — Independent Review of Phase 80A: Decimal Zero, Diagnostic Dispatch, Attempt Lifecycle and Freeze-Gate Reassessment

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent:** Phase 80A — Replay Persistence Manifest Normative Conflict Correction  
**Review type:** Independent documentation-level consistency review  
**Decision:** HOLD acceptance of Phase 80A as a complete normative correction; GO for a narrowly scoped Phase 80C amendment; HOLD schema freeze, validator implementation and operational execution  
**Execution status:** Documentation review only. No code, tests, vectors, registry export, fixtures, database, artifact root, probes, provider calls or runtime evidence created or executed.

---

## 1. Executive result

Phase 80A materially improves the specification: its decimal lexical grammar accepts the intended nonzero fractions below one; its V00–V11 stage-name table matches the pinned Phase 79P stage table; it distinguishes package-digest integrity from frozen-revision mutation; and it makes several attempt-policy constraints explicit.

However, independent comparison with the pinned Phase 79P and Phase 79W sources identifies **five material defects** and two additional clarifications required before the amendment can be accepted as a complete normative correction.

| Finding | Severity | Subject | Decision |
|---|---|---|---|
| F-80B-01 | BLOCKER | Decimal precision rule rejects the explicitly accepted canonical zero | Correct in 80C |
| F-80B-02 | BLOCKER | Attempt table uses package/static outcomes as test dispositions | Correct in 80C |
| F-80B-03 | HIGH | V006 is narrowed to legacy schemas without authority in Phase 79P | Correct in 80C |
| F-80B-04 | HIGH | Package stop-policy modes are introduced without a declared schema field or source contract | Correct in 80C |
| F-80B-05 | HIGH | V702 dispatch cites an incorrect local section for its package-digest preimage | Correct in 80C |
| F-80B-06 | MEDIUM | Registry export ordering/profile needs explicit array-schema closure | Clarify before vector freeze |
| F-80B-07 | MEDIUM | Attempt policy omits explicit reconciliation with allowed non-execution dispositions and minimum-attempt shortfall aggregation | Clarify before vector freeze |

**Overall conclusion:** Phase 80A is a useful corrective draft, but its own acceptance checklist is not sufficient to declare the normative conflicts closed. In particular, zero fails its own precision bound, and test-level states are conflated with package lifecycle/static-validation states.

## 2. Pinned sources and review method

The following exact Git blob identities were freshly fetched from the target branch and used for this review:

| Source | Blob SHA | Relevant authority |
|---|---|---|
| Phase 80A | `1d7b44ddcb175ee9f0d0a61cf5892abb24ca687c` | Proposed correction under review |
| Phase 79P | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` | Validation stages, diagnostic predicates, outcomes and ordering |
| Phase 79W | `082e6f01e48d9a658ff322ab1d92945aa28b4a5a` | Decimal number profile, attempt-policy fields, result event/status model, lifecycle and aggregation |
| Phase 79N | `c425a51bdf931fc3aef536497b6d9994bc4922e7` | Canonical identifier authority |
| Phase 79G | `1555f63498fbb861a3b02f9674fb524328109f8a` | Six-table persistence boundary and T1–T8 |

Method:
1. Compare Phase 80A normative clauses against the exact source clauses, not against summaries.
2. Evaluate the decimal grammar and precision/scale examples as written.
3. Distinguish package lifecycle, test disposition, attempt terminal status and static validator outcome.
4. Check diagnostic routing against the original Phase 79P predicates and Phase 79W digest distinctions.
5. Preserve the six-table/T1–T8 contract and all authorization boundaries.

This is a specification review only. It is not execution of a validator or a golden-vector suite.

---

## 3. F-80B-01 — Canonical zero violates the precision lower bound

**Severity:** BLOCKER  
**Affected clauses:** Phase 80A §§4.2–4.3  
**Source:** Phase 80A decimal precision definition and acceptance table.

Phase 80A defines integer digit count as zero when the integer part is exactly `0`, scale as zero for integer strings, and precision as integer digit count plus scale. It then requires precision between 1 and 38 inclusive.

For the canonical zero string `0`:
- integer digit count = 0, by the stated exclusion rule;
- scale = 0, because there is no decimal point;
- precision = 0 + 0 = 0;
- required precision minimum = 1.

But the acceptance table explicitly marks `0` ACCEPT. The specification therefore accepts and rejects the same input under two simultaneous normative rules.

### Required correction

Choose and state one consistent rule:
- define canonical zero as a special case with precision 1 and scale 0; or
- permit precision 0 only for the exact canonical zero representation.

The first option is more compatible with common fixed-precision storage conventions, but this review does not silently select it as a final schema decision.

Add explicit vectors for:
- `0`;
- `-0` (reject);
- `0.1`;
- `0.0001`;
- maximum precision integer;
- maximum scale fraction;
- one-over-precision and one-over-scale.

**Acceptance condition:** every accepted decimal string must satisfy the declared precision/scale rules, including the exact zero case.

---

## 4. F-80B-02 — Attempt precedence conflates test disposition, package lifecycle and static outcome

**Severity:** BLOCKER  
**Affected clauses:** Phase 80A §11.2, especially priorities 2, 5 and 9; §11.3  
**Source:** Phase 79W §§7–9 and Phase 79P §3.1.

Phase 79W defines separate namespaces and meanings:

- Attempt terminal statuses: `PASS`, `FAIL`, `INCONCLUSIVE`, `INVALIDATED`.
- Test-level non-execution dispositions: `NOT_RUN`, `BLOCKED`, `SKIPPED_AUTHORIZATION`, subject to the exact per-test allowlist.
- EXECUTION_RESULTS package lifecycle states: `OPEN`, `COMPLETE`, `STOPPED`, `INVALIDATED`, `SUPERSEDED`.
- Static validator outcomes: `ACCEPTED`, `REJECTED`, `INCOMPLETE`, `INVALID_INPUT`, `NOT_EVALUATED`.

Phase 80A's precedence table introduces or uses:
- `INCOMPLETE / BLOCKED` as a test disposition;
- `STOPPED with outcome FAIL` as a test disposition;
- `COMPLETE with authoritative outcome` in the test-disposition column.

Those values are not interchangeable. `INCOMPLETE` is a static package-validation outcome; `STOPPED` and `COMPLETE` are package lifecycle states. Neither is a Phase 79W test disposition or attempt terminal status.

### Required correction

Rewrite the precedence table with distinct columns:
1. attempt-chain status / authoritative result head;
2. test disposition (only Phase 79W's declared values);
3. test-policy completion (satisfied / unsatisfied / blocked);
4. package lifecycle transition (OPEN / STOPPED / COMPLETE / INVALIDATED);
5. static validator outcome, where applicable.

Do not invent a new serialized test disposition. When a required test cannot meet its minimum attempt count because of a safety or authorization stop, preserve its exact terminal attempt/non-execution facts and mark the package STOPPED with the test listed as incomplete under Phase 79W's package lifecycle rules. Do not manufacture a new test-level `INCOMPLETE` status.

The `stop_on_first_failure` policy must stop further attempts for that test as specified, while the attempt's actual terminal outcome remains FAIL. Package lifecycle is evaluated separately.

**Acceptance condition:** every status used by the normative attempt model must belong to exactly one declared status namespace, and all transitions must be legal under Phase 79W.

---

## 5. F-80B-03 — V006 is narrowed without a normative basis

**Severity:** HIGH  
**Affected clauses:** Phase 80A §§7.1–7.2  
**Source:** Phase 79P §6.1 and Phase 79W §§4, 12.

Phase 79P defines `RPS-MAN-V006` as **“Manifest digest mismatch”**. It does not restrict that predicate to pre-package or legacy manifest schemas.

Phase 79W separately establishes that:
- a package's own canonical package digest mismatch uses V702;
- a frozen package modified without a new revision uses V703;
- an EXECUTION_RESULTS package bound to a different TEST_PLAN digest uses V705.

Phase 80A introduces the sentence that V006 is a dispatch distinction for pre-package/legacy artifacts and then routes only a pre-package/legacy manifest schema to V006. That is narrower than the Phase 79P predicate and is not supported by the pinned taxonomy. It risks changing the meaning of V006 while claiming to preserve it.

### Required correction

Do not redefine V006 as “legacy only.” Define dispatch by the exact digest object and schema contract:
- package `package_digest` verification under the Phase 79W package profile → V702;
- frozen-baseline same-revision mutation → V703;
- results-to-plan digest binding mismatch → V705;
- a distinct manifest-level digest field whose normative contract is governed by V006 → V006.

The amendment must identify the manifest-level digest field(s) and applicable schema revision from an authoritative source. If no such field/contract can be identified, record the V006 dispatch question as unresolved rather than inventing a legacy-only scope.

V006's Phase 79P predicate, severity, stage and disposition remain unchanged.

**Acceptance condition:** each code is triggered by its exact source predicate; no code's scope is narrowed or broadened by a later summary.

---

## 6. F-80B-04 — Package stop-policy modes lack a declared schema contract

**Severity:** HIGH  
**Affected clause:** Phase 80A §11.4  
**Source:** Phase 79W §7.1 and §§9.1–9.4.

Phase 80A introduces these package-level policy values:
- `STOP_PACKAGE_ON_FAIL`;
- `CONTINUE_INDEPENDENT_TESTS`;
- `STOP_PACKAGE_ON_BLOCKED_OR_INVALIDATED`.

The pinned Phase 79W attempt-policy fields include `minimum_attempts`, `maximum_attempts`, `retryable_terminal_statuses`, `allowed_terminal_nonexecution_statuses`, `retry_requires_authorization_check`, `stop_on_first_failure` and `required_evidence_classes`. Phase 80A does not identify a package-level stop-policy field, its owner, default, schema type, freeze behavior or relationship to the test dependency graph.

A prose list of policy modes is not enough to make those modes valid package inputs. Without a declared field and schema contract, the new modes cannot be represented, frozen, validated or included in the package digest deterministically.

### Required correction

Either:
1. remove §11.4's new package-level modes and limit Phase 80A to the already declared per-test `stop_on_first_failure` field plus Phase 79W package lifecycle rules; or
2. propose a separately versioned package-schema amendment that defines the package-level stop-policy field, enum values, default, precedence, dependency semantics, canonicalization and validation diagnostics.

The second option must not be slipped into package schema v1 by documentation wording alone.

**Acceptance condition:** no policy value is normative unless its serialized field, owner, version and validation behavior are defined.

---

## 7. F-80B-05 — V702 dispatch points to an incorrect local section

**Severity:** HIGH  
**Affected clause:** Phase 80A §7.2  
**Source:** Phase 80A §3 and Phase 79W §4.

Phase 80A routes package digest verification to a “§3/Phase 79W package digest preimage.” But Phase 80A §3 is titled “Scope and compatibility rules”; it does not define the package digest preimage. The canonical package JSON profile and digest preimage are defined in Phase 79W §4.

This is a normative cross-reference error. An implementer following the local section reference cannot retrieve the stated algorithm from Phase 80A §3.

### Required correction

Reference the exact Phase 79W §4 canonical package JSON/digest clauses and the exact pinned blob SHA. If Phase 80C chooses to restate the preimage, reproduce the full algorithm without paraphrase drift and explicitly identify which source revision controls it.

**Acceptance condition:** every normative cross-reference resolves to the intended clause and exact immutable source revision.

---

## 8. F-80B-06 — Registry export array ordering needs schema closure

**Severity:** MEDIUM  
**Affected clause:** Phase 80A §6.1  
**Source:** Phase 79W §4.4 and Phase 79N registry structure.

Phase 80A says registry arrays that represent sets are sorted by canonical ID and arrays with semantic order retain that order. That is directionally correct, but the export contract does not enumerate which arrays are set-like versus semantically ordered, nor define a schema-level ordering rule for records that contain multiple IDs or alias relationships.

The export digest is deterministic only if every array's ordering semantics are specified. “Arrays that represent sets” leaves classification to an implementation unless the export schema itself declares it.

### Required correction

The export schema must define, per array field:
- whether order is semantic or set-like;
- the exact sort key for set-like arrays;
- tie-breakers where a record has multiple identifiers;
- whether duplicate records are rejected before digest calculation;
- whether alias and retired/deferred records participate in the same ordered collection or separate collections.

Do not generate or calculate the export until that field-level schema is frozen and independently reviewed.

---

## 9. F-80B-07 — Non-execution allowlist and minimum-attempt aggregation need exact linkage

**Severity:** MEDIUM  
**Affected clauses:** Phase 80A §§11.1–11.3  
**Source:** Phase 79W §§7.1, 7.3, 8.4 and 9.2–9.3.

Phase 79W requires each test to declare `allowed_terminal_nonexecution_statuses`. A non-execution disposition is permitted only when the exact status is allowlisted. Phase 80A says zero-attempt NOT_RUN/BLOCKED/SKIPPED_AUTHORIZATION cannot be represented as PASS, but it does not explicitly restate that the exact status must be allowlisted and recorded as a TEST_DISPOSITION event with the required reason/evidence.

Phase 80A also says maximum attempts reached below minimum yields a stopped/incomplete outcome. That is directionally safe, but it must map to Phase 79W's package aggregation model: COMPLETE requires every required test to satisfy its frozen attempt policy or an explicitly allowed non-execution disposition; STOPPED requires all started attempts terminalized and unstarted required tests explicitly listed as incomplete. A shortfall must not be represented as a test status that Phase 79W does not define.

### Required correction

- Explicitly require membership in the test's frozen `allowed_terminal_nonexecution_statuses` before accepting any zero-attempt disposition.
- Require the Phase 79W TEST_DISPOSITION event form and reason/evidence fields.
- Define minimum-attempt shortfall as an unsatisfied test policy and aggregate it through the package lifecycle rules; do not add a new test status.
- Preserve all started attempts and their terminal/correction chains.

---

## 10. Areas that passed review

The following Phase 80A areas are consistent at the documentation level, subject to the listed residual gates:

1. **V00–V11 stage names and scopes:** The table in Phase 80A §5 matches Phase 79P §3. The stage identities and names are correctly preserved.
2. **Decimal lexical grammar:** The regular expression accepts `0.25`, `-0.25`, `0.0001`, `1.02` and rejects `-0`, `0.0`, `1.20`, exponent notation and leading-zero integer parts. The defect is in the precision lower bound for exact zero, not in those lexical cases.
3. **V702/V703 distinction:** The propositions are distinct: own package digest mismatch versus same frozen revision mutated without a new revision. V703 correctly requires independent frozen-baseline evidence.
4. **V705 independence:** Results-to-plan binding remains distinct from the results package's own digest.
5. **Phase 79N authority:** The amendment correctly identifies Phase 79N as the sole canonical ID source and does not use Phase 79T as an unpinned registry authority.
6. **Six-table/T1–T8 boundary:** Phase 80A does not claim to alter the Phase 79G persistence boundary.
7. **Execution boundary:** Phase 80A explicitly claims no implementation, tests, vectors, export or runtime evidence were created or run. This review has likewise performed no execution.

These are document-to-document consistency findings, not runtime verification.

---

## 11. Corrective disposition and freeze gate

| Area | Phase 80B assessment | Next action |
|---|---|---|
| Decimal lexical grammar | PASS, with zero precision defect | Add zero special-case rule |
| V00–V11 stage identity | PASS | Preserve exactly |
| V006 dispatch | FAIL | Restore source predicate; define field-based routing |
| V702/V703/V705 distinctions | PASS with reference correction | Keep separate |
| Attempt status model | FAIL | Separate attempt/test/package/static states |
| Package stop-policy schema | FAIL | Remove or separately version |
| Non-execution allowlist | PARTIAL | Link to exact Phase 79W rule |
| Registry export digest ordering | PARTIAL | Define per-array ordering in export schema |
| Six-table/T1–T8 | PASS at documentation level | Preserve |
| Golden-vector readiness | NOT READY | No vectors calculated or promoted |
| Target environment | UNKNOWN | No probes authorized/performed |
| Schema freeze | HOLD | Requires accepted 80C correction and independent review |

### 11.1 Freeze conditions

Schema freeze remains blocked until:
1. Phase 80C resolves F-80B-01 through F-80B-05.
2. F-80B-06 and F-80B-07 are resolved or explicitly deferred with a precise owner and no ambiguity affecting v1 serialization/semantics.
3. A complete vector specification is generated from the accepted normative text.
4. Exact bytes and digests are calculated in a separately approved artifact task and independently reproduced.
5. Registry export closure is checked against the exact Phase 79N blob.
6. A separate independent reviewer accepts the corrected contract.
7. A separate freeze decision records schema/canonicalization version and immutable source pins.

Passing documentation review does not itself authorize implementation or execution.

---

## 12. Next phase: Phase 80C

**Phase 80C — Replay Persistence Normative Amendment: Zero Precision, Status-Namespace Separation, V006 Predicate Restoration and Stop-Policy Schema Boundary.**

Required outputs:
1. Correct the precision calculation for exact zero.
2. Rewrite the attempt precedence model using only Phase 79W-defined attempt, test-disposition and package-lifecycle values.
3. Restore the full Phase 79P V006 predicate and define field/schema-based dispatch without a legacy-only restriction.
4. Remove unversioned package stop-policy modes or explicitly defer them to a separately versioned schema amendment.
5. Correct the V702 digest-preimage cross-reference.
6. Link non-execution dispositions and minimum-attempt shortfalls to Phase 79W's exact TEST_DISPOSITION and aggregation rules.
7. Close registry export array-ordering semantics or explicitly keep registry export digest calculation blocked.

**Phase 80C is documentation-only.** It does not create or calculate vectors, generate a registry export, modify source/tests, inspect the target Mac worktree, create a database/artifact root, run probes, execute capability tests, replay jobs, provider calls, shadow operation, pilots, benchmarks or experiments.

---

## 13. Protected boundaries and research continuity

The following remain unchanged and protected:
- OpenAI-specific executor, aggregator and frozen OpenAI pilot artifacts;
- C1 executor and provider-agnostic interfaces;
- fixed `FourConditionRunner` and A/B/C/D causal-study semantics;
- checkpoint and budget infrastructure;
- experiment ledger and unrelated research;
- all untracked and ignored repository files.

Replay persistence remains supporting infrastructure. The central RAS research question remains whether an orchestrator can adaptively select or switch execution architectures using task requirements and runtime observations to improve task success while controlling computational cost, latency and risk.

The fixed C1/C2 causal study, partial-execution recovery investigation and adaptive RAS policy comparisons remain separate. This review establishes no empirical effectiveness and no literature novelty.

**Final Phase 80B decision:** HOLD Phase 80A normative acceptance pending Phase 80C. GO for documentation-only correction. NO-GO for schema freeze, validator implementation and operational execution.
