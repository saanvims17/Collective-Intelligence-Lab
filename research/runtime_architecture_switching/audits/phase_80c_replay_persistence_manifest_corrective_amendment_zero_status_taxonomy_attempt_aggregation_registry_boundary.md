# Phase 80C — Replay Persistence Manifest Corrective Amendment: Canonical Zero, Status Namespace Separation, Diagnostic Restoration and Registry Boundary

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent:** Phase 80B — Independent Review of Phase 80A  
**Amendment type:** Documentation-only normative correction  
**Decision:** GO for independent review of this amendment; HOLD schema freeze, registry export/digest calculation, validator implementation and all operational activity  
**Execution status:** No code, tests, vectors, registry export, fixtures, database, artifact root, probes, provider calls or runtime evidence created or executed.

---

## 1. Purpose and disposition

Phase 80C corrects the seven findings in Phase 80B while preserving the source-of-truth hierarchy and protected persistence boundary.

| Phase 80B finding | Phase 80C disposition |
|---|---|
| F-80B-01 — canonical zero violates precision minimum | Corrected: exact `0` has precision 1 and scale 0 |
| F-80B-02 — status namespaces conflated | Corrected: attempt, test disposition, test-policy evaluation, package lifecycle and static outcome separated |
| F-80B-03 — V006 narrowed without authority | Corrected: original V006 predicate and V01 stage restored; V702/V703/V705 remain separate V10 predicates |
| F-80B-04 — unversioned package stop-policy modes | Corrected: removed; only Phase 79W per-test fields and package lifecycle rules remain normative |
| F-80B-05 — V702 cross-reference incorrect | Corrected: exact Phase 79W §4 source pin and preimage authority stated |
| F-80B-06 — registry export array semantics incomplete | Explicitly deferred; no export schema or digest may be frozen/calculated until field-level ordering closure |
| F-80B-07 — non-execution and minimum-attempt linkage incomplete | Corrected through Phase 79W TEST_DISPOSITION and package aggregation semantics |

**Important distinction:** Phase 80C resolves the normative ambiguities it can resolve from pinned source contracts. It does not invent a registry export schema to pretend F-80B-06 is closed. That issue remains an explicit blocker for registry export and digest calculation.

## 2. Immutable source pins and authority

The following exact Git blob identities were freshly retrieved from the target branch before authoring this amendment:

| Source | Blob SHA | Authority |
|---|---|---|
| Phase 80B | `f2c29d4d3036126b220a101e961978e64fefc4ce` | Independent findings F-80B-01..07 |
| Phase 80A | `1d7b44ddcb175ee9f0d0a61cf5892abb24ca687c` | Decimal profile, diagnostic dispatch draft, registry export draft and attempt precedence under correction |
| Phase 79P | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` | Validation stage identities and diagnostic predicates |
| Phase 79W | `082e6f01e48d9a658ff322ab1d92945aa28b4a5a` | Canonical JSON/package digest, attempt policy, result events, lifecycle and aggregation |
| Phase 79N | `c425a51bdf931fc3aef536497b6d9994bc4922e7` | Sole canonical identifier registry |
| Phase 79G | `1555f63498fbb861a3b02f9674fb524328109f8a` | Six-table persistence boundary and T1–T8 |

Authority rules:
1. Phase 79P controls validation-stage names, meanings, diagnostic predicates, severity and disposition.
2. Phase 79W controls package canonicalization, digest semantics, attempt/result/lifecycle model and aggregation.
3. Phase 79N alone controls canonical ID allocation and meaning.
4. Phase 79G controls the six-table/T1–T8 persistence boundary.
5. Phase 80A and Phase 80B are amendment/review records; they cannot silently override those source contracts.
6. This amendment cannot allocate identifiers, create a new serialized status, or add package fields without a separately versioned and reviewed schema change.

## 3. F-80B-01 — Canonical zero precision correction

### 3.1 Lexical grammar unchanged

The canonical decimal-string grammar remains the Phase 80A grammar:

```regex
^(?:0|[1-9][0-9]*|(?:0|[1-9][0-9]*)\.[0-9]*[1-9]|-(?:[1-9][0-9]*|(?:0|[1-9][0-9]*)\.[0-9]*[1-9]))$
```

Implementation requirements:
- ASCII digits only and full-string match.
- Exact zero is `0`.
- No negative zero (`-0`, `-0.0`, or negative all-zero fraction).
- No leading plus, exponent notation, whitespace, digit separators, locale decimal separator or Unicode digit.
- No multi-digit integer part beginning with zero.
- A decimal point must have at least one fractional digit.
- Final fractional digit must be nonzero; trailing fractional zeroes are rejected.
- Internal and leading fractional zeroes are retained.

The regular expression is illustrative only if an implementation language's regex semantics differ; the lexical bullet rules and full-string ASCII requirement remain normative. The implementation must demonstrate equivalence with a reviewed test-vector suite before freeze.

### 3.2 Precision and scale

Limits remain:
- maximum precision: 38;
- maximum scale: 18.

For nonzero canonical decimal strings:
- integer digit count is the count of integer-part digits, excluding the mandatory zero when the integer part is exactly `0`;
- scale is the count of fractional digits, or zero for an integer;
- precision is integer digit count plus scale;
- leading fractional zeroes count toward both scale and precision;
- trailing fractional zeroes cannot occur because they are rejected lexically.

**Exact-zero exception:** the unique canonical zero string `0` has precision **1** and scale **0**. This is an explicit special case, not an inference from the ordinary digit-count formula. It resolves the Phase 80A contradiction without accepting negative or alternate zero spellings.

All other accepted values use the ordinary formula. Precision must be between 1 and 38 inclusive; scale must be between 0 and 18 inclusive.

### 3.3 Boundary examples

| Input | Lexical result | Precision | Scale | Profile result |
|---|---|---:|---:|---|
| `0` | Canonical zero | 1 (special case) | 0 | ACCEPT |
| `1` | Canonical integer | 1 | 0 | ACCEPT |
| `-1` | Canonical integer | 1 | 0 | ACCEPT |
| `0.1` | Canonical fraction | 1 | 1 | ACCEPT |
| `0.25` | Canonical fraction | 2 | 2 | ACCEPT |
| `0.0001` | Canonical fraction | 4 | 4 | ACCEPT |
| `1.02` | Internal fractional zero | 3 | 2 | ACCEPT |
| `-0.0001` | Negative nonzero fraction | 4 | 4 | ACCEPT |
| `-0` | Negative zero | — | — | REJECT |
| `0.0` | Alternate zero/trailing zero | — | — | REJECT |
| `1.20` | Trailing fractional zero | — | — | REJECT |
| `00.25` | Leading integer zero | — | — | REJECT |
| `+1.2` | Leading plus | — | — | REJECT |
| `1e-2` | Exponent notation | — | — | REJECT |

A 38-digit nonzero integer is within precision; a 39-digit nonzero integer is outside. A fraction with 19 fractional digits is outside scale even when precision is otherwise within range.

### 3.4 JSON number and boolean boundary

The Phase 79W package rule remains unchanged:
- JSON numeric tokens are bounded signed 64-bit integers only.
- Decimal quantities use canonical decimal strings.
- Boolean values are distinct from integers and must be rejected where an integer is required.
- The decimal-string profile does not authorize decimal JSON numeric tokens.

Phase 79P's V01/V03 stage routing remains authoritative. The numeric-token/boolean distinction is a validation rule, not a new stage or a new public diagnostic code.

## 4. F-80B-02 — Separate status namespaces and precedence model

### 4.1 Normative namespaces

The following status sets are disjoint. A value from one namespace must not be serialized in a field owned by another namespace.

| Namespace | Permitted values | Source |
|---|---|---|
| Attempt terminal status | `PASS`, `FAIL`, `INCONCLUSIVE`, `INVALIDATED` | Phase 79W §7.2 / §8.2 |
| Test non-execution disposition | `NOT_RUN`, `BLOCKED`, `SKIPPED_AUTHORIZATION` | Phase 79W §7.3 / §8.2 |
| Package lifecycle | `OPEN`, `COMPLETE`, `STOPPED`, `INVALIDATED`, `SUPERSEDED` | Phase 79W §9.1 |
| Static validator outcome | `ACCEPTED`, `REJECTED`, `INCOMPLETE`, `INVALID_INPUT`, `NOT_EVALUATED` | Phase 79P §3.1 |
| Test-policy evaluation | Derived evaluation only; not a serialized result status | This amendment |

`RUNNING` is represented by an ATTEMPT_START event and is non-terminal. It is not a test disposition or terminal attempt outcome.

The terms “policy satisfied”, “policy unsatisfied”, “minimum-attempt shortfall” and “incomplete required test” in this amendment are derived evaluation descriptions. They are not new serialized status values.

### 4.2 Corrected decision procedure

The following order determines whether a new attempt may be started. It does not directly assign package lifecycle or static-validator outcomes.

1. **Package/plan eligibility:** if the package is invalid, superseded, invalidated, stopped, or otherwise ineligible under its authoritative lifecycle/authorization state, do not start a new attempt.
2. **Safety and authorization:** if required authorization is missing, expired, revoked, unverifiable or insufficient, do not start a new attempt. Record only the exact applicable test disposition if no attempt has started and the frozen allowlist permits it; otherwise preserve the actual attempt chain and stop the package as required.
3. **Started attempt unresolved:** if an attempt is RUNNING, do not start another attempt.
4. **Correction chain unresolved:** if the latest terminal result has an unresolved or ambiguous correction chain, do not start another attempt.
5. **Maximum reached:** if attempts started equal maximum_attempts, do not start another attempt. Evaluate whether minimum_attempts was met; if not, policy is unsatisfied.
6. **Stop-on-first-failure:** if the authoritative latest attempt result is FAIL and stop_on_first_failure is true, do not start another attempt.
7. **Retry eligibility:** another attempt may start only if the latest authoritative terminal status is in retryable_terminal_statuses, authorization is rechecked when required, no stop condition prohibits continuation, and maximum_attempts is not exceeded.
8. **Minimum-attempt obligation:** if attempts started are below minimum_attempts, the obligation remains unsatisfied. A further attempt may be started only if all preceding gates permit it.
9. **Policy completion:** policy is satisfied only when the attempt policy has been completed under Phase 79W §9.2, including the explicitly allowed non-execution route where applicable. A final FAIL or INCONCLUSIVE can satisfy protocol completion when the retry policy is exhausted or no retry is permitted; it does not become PASS.

This decision procedure does not invent a `STOPPED` test status, `COMPLETE` test status or `INCOMPLETE` test disposition.

### 4.3 Distinct package lifecycle evaluation

After test-policy evaluation:
- `OPEN → COMPLETE` is permitted only under Phase 79W §9.1 and §9.3 when every required in-scope test is policy-complete, no attempt is RUNNING, mandatory evidence and bindings are complete, and all package-level requirements are satisfied.
- `OPEN → STOPPED` is permitted only after all started attempts are terminalized and remaining required tests are explicitly listed as incomplete, under Phase 79W §9.1 and §9.4.
- `OPEN → INVALIDATED` requires a recorded integrity, isolation, provenance or authorization violation as specified by Phase 79W.
- `COMPLETE` and `STOPPED` may be superseded only through the explicit successor relation and reason required by Phase 79W.
- `INVALIDATED` and `SUPERSEDED` remain terminal.

Static validator outcomes are computed independently under Phase 79P. A package lifecycle value is never substituted for a static validator outcome.

## 5. F-80B-03 — Restore V006 without narrowing its predicate

Phase 79P §6.1 defines:

| Code | Exact predicate | Stage | Disposition |
|---|---|---|---|
| `RPS-MAN-V006` | Manifest digest mismatch | V01 | REJECT |

That exact predicate, stage, severity and disposition are preserved. V006 is not redefined as “legacy-only,” and this amendment does not add a new field name or schema field to force an interpretation.

The following distinct Phase 79P V10 predicates remain unchanged:

| Code | Exact predicate | Stage | Disposition |
|---|---|---|---|
| `RPS-MAN-V702` | Frozen manifest package digest mismatch | V10 | REJECT |
| `RPS-MAN-V703` | Frozen package modified without new revision | V10 | REJECT |
| `RPS-MAN-V705` | Execution result references a different manifest digest | V10 | REJECT result |

### 5.1 Stage-based diagnostic routing

- A failure of the manifest digest check defined by Phase 79P V006 is reported as V006 at V01. The predicate is applied as written by the pinned taxonomy; a later amendment cannot narrow it to a particular historical schema family.
- A failure of the frozen manifest package digest check is V702 at V10.
- A same-revision mutation is V703 only when independently established against a trusted pinned frozen baseline or authoritative freeze/provenance record. V703 is not inferred from V702 alone.
- A result-to-manifest binding mismatch is V705 at V10.
- V702 and V703 may coexist only when their distinct predicates are independently established. V705 may coexist when its separate binding predicate is met.

If a schema does not provide enough authoritative information to evaluate one of these predicates, that diagnostic is NOT_EVALUATED or INCOMPLETE according to Phase 79P's prior-stage and unavailable-input rules; it must not be guessed from a similar field.

This section does not add, remove, rename or repurpose a Phase 79P diagnostic.

## 6. F-80B-04 — Remove unversioned package-level stop-policy modes

Phase 80C removes the unversioned package-level modes introduced in Phase 80A:
- `STOP_PACKAGE_ON_FAIL`;
- `CONTINUE_INDEPENDENT_TESTS`;
- `STOP_PACKAGE_ON_BLOCKED_OR_INVALIDATED`.

They are not normative inputs to TEST_PLAN schema v1 under the pinned Phase 79W contract. They must not appear as accepted package fields, digest inputs or validator enums by virtue of Phase 80A prose.

The normative stop controls remain:
- the per-test `stop_on_first_failure` field defined in Phase 79W §7.1;
- the frozen per-test attempt/retry policy;
- package lifecycle and governance transitions defined in Phase 79W §9;
- prerequisite/dependency and external safety/authorization constraints defined by the pinned contract.

If future research establishes a need for a package-level stop-policy field, it requires a separately versioned schema amendment defining the serialized field, enum, default, precedence, dependency behavior, canonicalization, diagnostic behavior and migration compatibility. No such amendment is created here.

## 7. F-80B-05 — Correct V702 digest-preimage authority

V702 verification is governed by the exact canonical package JSON and digest-preimage rules in **Phase 79W §4**, pinned to blob SHA:

`082e6f01e48d9a658ff322ab1d92945aa28b4a5a`.

The incorrect Phase 80A cross-reference to its own §3 is withdrawn. Phase 80A §3 is not the digest-preimage definition.

Phase 80C does not paraphrase or fork the Phase 79W algorithm. The implementation must retrieve the pinned Phase 79W §4 clause and apply it exactly. If the pinned source is unavailable, the check is INCOMPLETE under the Phase 79P revision-availability rules; it must not use a guessed or “latest” algorithm.

## 8. F-80B-07 — Non-execution dispositions and minimum-attempt aggregation

### 8.1 Non-execution disposition requirements

A test-level `NOT_RUN`, `BLOCKED` or `SKIPPED_AUTHORIZATION` disposition is valid only when all of the following hold:
1. No attempt has started for that test/session, unless a separately approved schema amendment defines partial-execution dispositions. Phase 79W does not define such a policy.
2. The exact status is present in that test's frozen `allowed_terminal_nonexecution_statuses`.
3. The disposition is recorded as a separate TEST_DISPOSITION event, not an ATTEMPT_TERMINAL event.
4. The result event uses the Phase 79W event fields and nullable attempt_number rule.
5. A non-sensitive reason_code is recorded.
6. The required evidence pointer is present when required by the frozen test/evidence policy.
7. The disposition does not supersede or rewrite any real attempt result.

The default allowlist remains empty. An unallowlisted disposition cannot make a required test policy-complete.

### 8.2 Minimum-attempt shortfall

If a required test starts fewer than minimum_attempts:
- preserve every started attempt and its immutable terminal/correction chain;
- do not invent an attempt or an attempt number;
- do not write a new test status named INCOMPLETE, STOPPED or COMPLETE;
- evaluate the test policy as unsatisfied unless the exact allowed non-execution route under Phase 79W applies before any attempt starts;
- if the execution package is deliberately halted, transition the package to STOPPED only under Phase 79W §9.1/§9.4, after terminalizing every started attempt and explicitly listing remaining required tests as incomplete;
- do not transition the package to COMPLETE while any required test policy remains unsatisfied.

Reaching maximum_attempts below minimum_attempts is a protocol shortfall, not a PASS and not a successful policy completion.

### 8.3 Final outcomes and completion

A final FAIL or INCONCLUSIVE may satisfy the attempt protocol when retries are exhausted or disallowed, as Phase 79W §9.2 specifies. This means the declared protocol has been completed; it does not mean the task succeeded.

A package COMPLETE state is a protocol-completion statement, not an aggregate success claim. Preserve outcome semantics and report task success separately.

## 9. F-80B-06 — Registry export closure explicitly remains blocked

Phase 80A defines a registry-export canonicalization identifier and a digest preimage, but it does not fully enumerate the export schema's array fields and their ordering semantics. Phase 80B correctly identified that “arrays that represent sets” is not sufficiently precise without a field inventory.

Phase 80C does **not** invent that missing schema. The following restrictions apply until a separately reviewed registry-export schema amendment is accepted:

1. No registry export artifact may be created or declared complete.
2. No registry export digest may be calculated or declared verified.
3. No implementation may infer set-versus-semantic ordering from runtime container types.
4. No canonical ID may be allocated or inferred; Phase 79N remains the sole authority.
5. No array field may be omitted from the schema closure review.

### 9.1 Required schema-closure deliverable

A future registry-export schema amendment must enumerate every array field and specify:
- field name and semantic purpose;
- whether order is semantic or set-like;
- exact sort key for set-like records;
- deterministic tie-breakers where a record carries multiple identifiers;
- duplicate-record rejection behavior;
- treatment of aliases, retired records, deferred records and status metadata;
- null versus missing behavior;
- whether nested arrays have independent ordering rules;
- schema-version and canonicalization-version compatibility.

The export digest preimage remains Phase 80A §6.3's intended rule only after the export schema and every field's ordering semantics are frozen and independently accepted. The profile cannot be treated as operationally ready while its input schema is open.

**Owner:** next documentation phase, Phase 80D — Registry Export Schema Closure and Canonical Array-Ordering Contract.  
**Gate:** no export bytes or digest until Phase 80D is independently reviewed and separately authorized for artifact generation.

This explicitly resolves the ambiguity in the process: F-80B-06 is not silently marked PASS; it is a documented blocker with a named next deliverable.

## 10. Phase 79P validation-stage compatibility

Phase 79P V00–V11 names, scopes, order and skip semantics remain unchanged. Phase 80C adds no stage and does not renumber any stage.

| Concern | Existing stage routing | Constraint |
|---|---|---|
| Input type, encoding, size and parse safety | V00/V01 as defined in Phase 79P | Do not reinterpret stage |
| Canonical form, duplicate keys, numeric token bounds | V01 | Preserve original diagnostics |
| Field type, required/unknown field and enum shape | V03 | Do not introduce a new public code |
| Canonical ID grammar and registry meaning | V04 | Phase 79N is sole authority |
| References and cross-object binding | V05 | Preserve exact source predicate |
| Coverage and test semantics | V06 | No package/test status conflation |
| Dependency graph | V07 | No invented package stop-policy field |
| Environment/resource declarations | V08 | Unknown remains unknown |
| Authorization policy | V09 | Static declarations do not grant authorization |
| Digests, revisions and provenance | V10 | V702/V703/V705 predicates remain distinct |
| Aggregate static acceptance | V11 | Static outcomes remain separate from package lifecycle |

The exact Phase 79P stage table and diagnostic taxonomy control if this summary conflicts with any wording here.

## 11. Six-table persistence and T1–T8 non-regression

Phase 80C changes no persistence schema and adds no table.

The six-table boundary remains exactly:
1. `schema_migrations`
2. `replay_jobs`
3. `replay_partitions`
4. `replay_attempts`
5. `replay_outputs`
6. `replay_outbox`

The T1–T8 transaction inventory remains exactly as defined by Phase 79G. Registry export governance, validator reports, golden vectors and package-governance records are not silently added to these six tables. Any future persistence of those objects requires a separate data-model amendment and approval.

## 12. Corrective acceptance matrix

| Check | Phase 80C state | Evidence status |
|---|---|---|
| F-80B-01 zero precision contradiction | Corrected by explicit precision 1 / scale 0 special case | DOCUMENTED; not executed |
| F-80B-02 status namespace collision | Corrected with disjoint namespaces and separate decision layers | DOCUMENTED; independent review pending |
| F-80B-03 V006 narrowed predicate | Restored exact Phase 79P predicate and V01 stage | DOCUMENTED; independent review pending |
| F-80B-04 unversioned package stop modes | Removed from v1 normative inputs | DOCUMENTED; independent review pending |
| F-80B-05 V702 cross-reference | Corrected to pinned Phase 79W §4 | DOCUMENTED; independent review pending |
| F-80B-06 registry array ordering | Explicitly blocked pending field-level schema closure | OPEN BLOCKER |
| F-80B-07 non-execution/minimum attempts | Linked to allowlist, TEST_DISPOSITION and package lifecycle rules | DOCUMENTED; independent review pending |
| V00–V11 compatibility | Preserved | DOCUMENTED |
| Six-table/T1–T8 boundary | Unchanged | DOCUMENTED |
| Golden vectors | Not generated | NOT CREATED |
| Registry export/digest | Not generated/calculated | BLOCKED |
| Schema freeze | Not approved | HOLD |
| Validator implementation | Not approved | HOLD |
| Target environment | UNKNOWN | No probes authorized/performed |

## 13. Freeze and implementation gates

Schema freeze remains blocked until all of the following are complete:
1. Independent review accepts Phase 80C or issues a further corrective amendment.
2. Phase 80D defines and closes the registry-export schema and field-level array ordering.
3. The canonical package/registry vector specification is generated from the accepted normative sources.
4. Exact vector bytes and digests are calculated in a separately approved artifact task and independently reproduced.
5. The exact Phase 79N registry content is mechanically reconciled without invented IDs.
6. A separate freeze decision records schema version, canonicalization profile, source pins and immutable acceptance evidence.
7. Target-environment constraints are reviewed separately before implementation or capability testing.

A documentation pass does not authorize source edits, validator execution, vector calculation, database creation, filesystem writes, probes, tests, replay jobs, provider calls, shadow sessions, pilots, benchmarks or confirmatory experiments.

## 14. Protected boundaries and research continuity

The following remain unchanged and protected:
- OpenAI-specific executor, aggregator and frozen OpenAI pilot artifacts;
- C1 executor and provider-agnostic interfaces;
- fixed `FourConditionRunner` and A/B/C/D causal-study semantics;
- checkpoint and budget infrastructure;
- experiment ledger and unrelated research;
- all untracked and ignored repository files.

Replay persistence remains supporting infrastructure. The central RAS question remains whether an orchestrator can adaptively select or switch execution architectures using task requirements and runtime observations to improve success while controlling computational cost, latency and risk.

The fixed C1/C2 causal study, partial-execution recovery investigation and adaptive RAS policy comparisons remain separate. No empirical effectiveness or literature novelty is established by this amendment.

## 15. Phase conclusion and next step

**Phase 80C conclusion:** The decimal-zero contradiction, status namespace collision, V006 narrowing, unversioned package stop-policy modes, V702 cross-reference error, and non-execution/minimum-attempt linkage have been corrected at the normative documentation level. Registry export schema closure remains explicitly blocked rather than guessed.

**Next phase:** **Phase 80D — Registry Export Schema Closure and Canonical Array-Ordering Contract.** It must derive the full export field inventory from the pinned Phase 79N source, define every array's ordering/duplicate/null semantics, and undergo independent review before any export artifact or digest is produced.

**Authorization statement:** Documentation-only. No code, tests, vectors, registry export, fixtures, database, artifact root, probes, provider calls, runtime evidence, replay jobs, shadow sessions, pilots, benchmarks or experiments were created or executed.
