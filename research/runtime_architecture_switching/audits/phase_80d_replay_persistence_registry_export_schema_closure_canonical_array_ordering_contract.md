# Phase 80D — Replay Persistence Registry Export Schema Closure and Canonical Array-Ordering Contract

**Research area:** Runtime Architecture Switching (RAS)  
**Repository:** `saanvims17/Collective-Intelligence-Lab`  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent:** Phase 80C — Corrective Amendment: Canonical Zero, Status Namespace Separation, Diagnostic Restoration and Registry Boundary  
**Amendment type:** Documentation-only proposed registry-export schema and canonical ordering contract  
**Decision:** GO for independent review of the proposed export schema; HOLD registry export creation, digest calculation, schema freeze, validator implementation and all operational activity  
**Execution status:** No export, digest, fixture, vector, source code, test, database, artifact root, probe, provider call, replay, pilot, benchmark or experiment was created or executed.

---

## 1. Purpose and decision

Phase 80D addresses the remaining Phase 80B finding F-80B-06, explicitly retained as blocked by Phase 80C. The task is to make the registry-export proposal deterministic at the field level without pretending that Phase 79N already contains a machine-readable export schema.

Phase 79N is the sole authority for canonical identifier allocation and meaning. It is a Markdown registry and traceability specification containing:
- five canonical identifier classes;
- ten identifier domains;
- canonical requirement records;
- canonical test-case records;
- a logical fixture catalogue;
- evidence-class records;
- authorization-class records;
- contract-to-assertion traceability mappings;
- a legacy alias map;
- dependency, authorization and deferred-scope rules.

Phase 79N does **not** define a serialized registry-export object, a field-by-field JSON schema, a complete per-fixture record for every abbreviated range, or a formal array-ordering contract. Phase 80D therefore defines a **proposed projection schema**, not a claim that such an export already exists or is accepted.

### 1.1 Decision

| Area | Phase 80D decision |
|---|---|
| Phase 79N source authority | PRESERVED |
| Registry export field inventory | PROPOSED and enumerated below |
| Array semantics and ordering | PROPOSED and explicit per field |
| Duplicate and alias handling | PROPOSED and explicit |
| Null/missing behavior | PROPOSED and explicit |
| Fixture-range expansion | BLOCKED where Phase 79N supplies only grouped descriptions |
| Source commit pin | Required by Phase 79W; exact commit identity still needs freeze-time retrieval |
| Export artifact creation | HOLD |
| Export digest calculation | HOLD |
| Golden-vector creation/calculation | HOLD |
| Schema freeze | HOLD |
| Validator implementation | HOLD |
| Operational execution | NO-GO |

The proposed contract is suitable for an independent document review. It is not authorization to serialize, export, hash, implement, test or execute anything.

---

## 2. Immutable source pins and authority

The following exact file blobs were freshly retrieved from the target branch before authoring this document.

| Source | Repository-relative path | Git blob SHA | Authority |
|---|---|---|---|
| Phase 80C | `research/runtime_architecture_switching/audits/phase_80c_replay_persistence_manifest_corrective_amendment_zero_status_taxonomy_attempt_aggregation_registry_boundary.md` | `8542753a6bece8ee436ab7f0e1e8e2836854085b` | F-80B-06 remains open; export/digest blocked |
| Phase 79N | `research/runtime_architecture_switching/audits/phase_79n_replay_persistence_canonical_test_id_registry_contract_assertion_traceability.md` | `c425a51bdf931fc3aef536497b6d9994bc4922e7` | Sole canonical ID authority and registry content |
| Phase 79W | `research/runtime_architecture_switching/audits/phase_79w_replay_persistence_manifest_contract_final_amendment_identity_lifecycle_aggregation_closure.md` | `082e6f01e48d9a658ff322ab1d92945aa28b4a5a` | Registry source identity, crosswalk, package JSON and digest rules |
| Phase 79P | `research/runtime_architecture_switching/audits/phase_79p_replay_persistence_manifest_validation_error_taxonomy_static_acceptance_checklist.md` | `2158706d077b468b7c0c6ad8f72d2698030b1f3e` | Diagnostic identity and exact validation predicates |
| Phase 79G | `research/runtime_architecture_switching/audits/phase_79g_replay_persistence_consolidated_contract_amendment_final_implementation_gate.md` | `1555f63498fbb861a3b02f9674fb524328109f8a` | Six-table persistence boundary and T1–T8 |

**Source-pin qualification:** the fetch operation verified exact file blob identities. It did not supply the containing repository commit SHA in its returned file metadata. Phase 79W §5.2 requires a frozen registry pin to include repository full name, commit SHA, repository-relative path and exact blob SHA. Accordingly, the commit SHA is a required unresolved freeze-time field; this document does not invent it. A branch name is descriptive only and is not an immutable trust anchor.

### 2.1 Authority hierarchy

1. Phase 79N alone controls canonical requirement, test-case, fixture, evidence-class and authorization-class IDs and their meanings.
2. Phase 79W controls registry source identity requirements, complete TEST_PLAN crosswalk semantics, package canonicalization and digest-preimage rules.
3. Phase 79P controls validation stages, diagnostic IDs, predicates, severity and disposition.
4. Phase 79G controls the six-table/T1–T8 persistence contract.
5. Phase 80C preserves the above hierarchy and explicitly blocks export/digest calculation until field-level closure is reviewed.
6. Phase 80D proposes a deterministic export projection. It cannot allocate IDs, alter Phase 79N meanings, redefine diagnostics or change the persistence boundary.

If any proposed projection rule conflicts with a pinned source, the source contract prevails and the conflict must be recorded for correction. The projection must not silently reinterpret the source.

---

## 3. Registry content inventory derived from Phase 79N

This section is an inventory of what the pinned source actually contains, not a claim that a JSON export has been generated.

### 3.1 Identifier classes

| Registry class | Canonical grammar | Source section | Proposed export collection |
|---|---|---|---|
| Requirement | `RPS-<DOMAIN>-<NNN>` | §3, §4 | `requirements` |
| Test case | `RPS-TC-<DOMAIN>-<NNN>` | §3, §5 | `test_cases` |
| Fixture | `RPS-FX-<DOMAIN>-<NNN>` | §3, §6 | `fixtures` |
| Evidence class | `RPS-EV-<DOMAIN>-<NNN>` | §3, §7 | `evidence_classes` |
| Authorization class | `RPS-AUTH-<CLASS>-<NNN>` | §3, §10.2 | `authorization_classes` |

All serialized primary IDs must be full canonical IDs. Short forms such as `CAN-001`, `TC-CAN-001` and domain-local shorthand remain explanatory notation only.

### 3.2 Domain catalogue

Phase 79N defines these ten domains and scopes:

| Domain code | Scope |
|---|---|
| ART | Artifact content, staging and publication |
| CAN | Canonical serialization and identity |
| DUR | Durability, crash behavior and recovery boundaries |
| EVT | Outbox and event identity |
| INT | Cross-resource integration ordering |
| ISO | Isolation, authorization and resource boundaries |
| JOB | Job and partition lifecycle |
| LSE | Lease and attempt lifecycle |
| SCH | Schema, migration and constraints |
| TXN | Database transaction atomicity and idempotency |

The table above is sorted by domain code for this proposal. The source table's display order is not declared semantically meaningful. The proposed export therefore treats domain records as a set keyed by `domain_code`.

### 3.3 Requirement records

Phase 79N §4 contains requirement IDs and, for each requirement, a normative assertion and required-evidence description. It contains these domain families:
- CAN: 6 requirements;
- SCH: 6 requirements;
- JOB: 6 requirements;
- LSE: 6 requirements;
- TXN: 9 requirements;
- EVT: 4 requirements;
- ART: 4 requirements;
- DUR: 3 requirements;
- ISO: 4 requirements;
- INT: 1 requirement.

The total is 49 requirement records. The counts are an inventory of the pinned source tables; they do not create new identifiers.

### 3.4 Test-case records

Phase 79N §5 reserves test-case IDs and supplies:
- a primary test ID;
- one or more requirement references;
- an assertion-scenario description;
- one or more fixture references.

These are proposed test cases, not existing test functions. The export must preserve that distinction in a record-kind or status field only if the independently accepted schema explicitly includes such a field. It must not imply implementation or execution.

### 3.5 Fixture catalogue and unresolved range compression

Phase 79N §6 identifies fixture IDs and logical purposes. Some rows identify one fixture ID; others use compact ranges such as `RPS-FX-JOB-001–006`, `RPS-FX-LSE-001–006`, `RPS-FX-TXN-001–009`, and similar grouped entries.

The source does not provide a separate purpose description for every member of those grouped ranges. Therefore:
- the export must not invent per-ID descriptions by splitting a group description into imagined records;
- a range must not be serialized as though the range expression itself were a canonical fixture ID;
- a future projection may expand the range into individual IDs only after an explicit, mechanically checked expansion rule is accepted and each member's exact source-defined metadata is represented without embellishment;
- if the target export schema requires one fully described record per fixture, those grouped entries remain an unresolved source-closure issue until Phase 79N is amended or a reviewed supplement supplies the missing per-fixture metadata.

This is a material blocker to declaring the fixture collection fully closed. It does not authorize assigning new fixture IDs.

### 3.6 Evidence-class records

Phase 79N §7 defines evidence IDs as evidence **classes**, not evidence instances. The source supplies an evidence class, its intended record type and required fields. The export must preserve this distinction and must not imply that evidence records have been generated.

### 3.7 Authorization-class records

Phase 79N §10.2 defines authorization IDs as permission classes and explicitly states that these are not granted permissions. The export must represent them as authorization-class definitions only. It must never encode them as active grants, approvals, approvals-by-default or proof of permission.

### 3.8 Traceability, aliases and deferred scope

Phase 79N also contains:
- §8 contract-element-to-requirement/test/evidence traceability;
- §9 legacy identifier aliases;
- §10.1 test dependency order;
- §10.2 authorization classes;
- §11 features explicitly deferred by the first-slice contract;
- §13 protected repository boundaries and exclusions.

The traceability relationships and legacy alias map are proposed export collections. Dependency ordering and deferred-feature prose are contract metadata, not canonical ID classes. They must not be misrepresented as new ID registries.

---

## 4. Proposed export envelope and field inventory

The following is a proposal for a future export schema identifier:

`ras-replay-registry-export-json-v1`

This name is retained from the Phase 80A/80C discussion as a proposed registry-export canonicalization profile. Phase 80D does not freeze its implementation or create an export instance.

### 4.1 Proposed top-level envelope

The proposed envelope contains exactly these top-level fields:

| Field | Type | Required | Nullability | Meaning |
|---|---|---:|---|---|
| `registry_export_schema_version` | string | Yes | Non-null | Version of the export projection schema |
| `canonicalization_id` | string | Yes | Non-null | Exact registry-export canonicalization profile ID |
| `source_registry` | object | Yes | Non-null | Immutable Phase 79N source pin |
| `registry_metadata` | object | Yes | Non-null | Registry identity and descriptive metadata defined by the accepted schema |
| `domains` | array | Yes | Non-null | Domain catalogue |
| `requirements` | array | Yes | Non-null | Canonical requirement records |
| `test_cases` | array | Yes | Non-null | Canonical test-case records |
| `fixtures` | array | Yes | Non-null | Canonical logical fixture records, subject to §3.5 |
| `evidence_classes` | array | Yes | Non-null | Evidence-class records |
| `authorization_classes` | array | Yes | Non-null | Authorization-class records |
| `traceability` | array | Yes | Non-null | Contract-to-assertion relationship records |
| `legacy_aliases` | array | Yes | Non-null | Historical alias records |
| `export_digest` | string | Yes | Non-null | Lowercase SHA-256 hex digest of the canonical preimage |

No unlisted top-level field is permitted in schema version 1. The exact field inventory is a proposal requiring independent review and versioned acceptance before use.

### 4.2 Proposed source_registry object

| Field | Type | Required | Nullability | Rule |
|---|---|---:|---|---|
| `repository_full_name` | string | Yes | Non-null | Exact `owner/repository` identity |
| `repository_commit_sha` | string | Yes | Non-null | Full immutable commit SHA containing the pinned blob |
| `repository_path` | string | Yes | Non-null | Repository-relative path, forward-slash separated |
| `git_blob_sha` | string | Yes | Non-null | Exact Git blob SHA of Phase 79N |
| `source_file_sha256` | string | No | Non-null if present | Optional SHA-256 of exact exported source-file bytes |

The optional `source_file_sha256` field is omitted when unavailable; it is never serialized as null. The commit SHA is mandatory and cannot be replaced with a branch name, tag alias or “latest” pointer. The source pin must identify the exact Phase 79N file, not merely the repository.

### 4.3 Proposed registry_metadata object

| Field | Type | Required | Nullability | Rule |
|---|---|---:|---|---|
| `registry_name` | string | Yes | Non-null | Stable descriptive registry name |
| `registry_revision` | string | Yes | Non-null | Explicit revision label accepted with this export schema |
| `authority_document` | string | Yes | Non-null | Canonical Phase 79N path |
| `identifier_classes` | array | Yes | Non-null | Full list of the five identifier classes and grammars |

The `identifier_classes` array is set-like, not precedence-ordered. Its records are keyed by the exact class discriminator and sorted by ASCII code-point order of `class_code`. The five classes and their grammar strings must match §3.1 exactly. No new class is permitted by this projection.

The values for `registry_name` and `registry_revision` must be supplied by a separately accepted schema revision decision. Phase 80D does not invent a registry revision value.

### 4.4 Proposed requirement record

| Field | Type | Required | Nullability | Rule |
|---|---|---:|---|---|
| `requirement_id` | string | Yes | Non-null | Full Phase 79N canonical ID |
| `domain_code` | string | Yes | Non-null | Registered primary domain |
| `assertion` | string | Yes | Non-null | Exact normative assertion text |
| `required_evidence` | string | Yes | Non-null | Exact required-evidence description |

No alias, short ID or derived status is a substitute for `requirement_id`. The record's primary key is `requirement_id`.

### 4.5 Proposed test-case record

| Field | Type | Required | Nullability | Rule |
|---|---|---:|---|---|
| `test_case_id` | string | Yes | Non-null | Full Phase 79N canonical ID |
| `primary_domain_code` | string | Yes | Non-null | One registered domain |
| `requirement_ids` | array | Yes | Non-null | One or more full requirement IDs |
| `assertion_scenario` | string | Yes | Non-null | Exact scenario text |
| `fixture_ids` | array | Yes | Non-null | One or more full fixture IDs |

The test record's primary key is `test_case_id`. Relationship arrays are set-like references, not execution order.

### 4.6 Proposed fixture record

| Field | Type | Required | Nullability | Rule |
|---|---|---:|---|---|
| `fixture_id` | string | Yes | Non-null | Full Phase 79N canonical fixture ID |
| `domain_code` | string | Yes | Non-null | Registered primary domain |
| `purpose` | string | Yes | Non-null | Exact source-defined purpose |
| `catalogue_status` | string | Yes | Non-null | Explicit source-derived catalogue state, not execution state |

`catalogue_status` is a proposed projection discriminator only. It must use a separately enumerated, versioned vocabulary and must not reuse attempt statuses, test dispositions, package lifecycle values or static validator outcomes. No fixture byte state, digest, fixture version or runtime result may be fabricated from the Phase 79N logical catalogue. If a per-fixture record cannot be supported by exact source content, the fixture collection is INCOMPLETE and export freeze remains blocked.

### 4.7 Proposed evidence-class record

| Field | Type | Required | Nullability | Rule |
|---|---|---:|---|---|
| `evidence_class_id` | string | Yes | Non-null | Full Phase 79N canonical evidence ID |
| `evidence_class_name` | string | Yes | Non-null | Exact source class label |
| `required_fields` | array | Yes | Non-null | Field-name strings from Phase 79N |

The required-fields array describes a set of required field names, not a field-entry sequence. Sort by ASCII code-point order. It does not carry evidence payloads, evidence instances or evidence digests.

### 4.8 Proposed authorization-class record

| Field | Type | Required | Nullability | Rule |
|---|---|---:|---|---|
| `authorization_class_id` | string | Yes | Non-null | Full Phase 79N authorization ID |
| `scope` | string | Yes | Non-null | Exact permitted-scope description |
| `exclusions` | array | Yes | Non-null | Exact list of excluded actions |

The exclusions array is set-like only if Phase 79N semantics are accepted as unordered. Until that semantic classification is independently approved, preserve the source order and mark the field-ordering decision unresolved. Regardless of order, these are class definitions and exclusions, never actual authorization grants.

### 4.9 Proposed traceability record

| Field | Type | Required | Nullability | Rule |
|---|---|---:|---|---|
| `contract_element` | string | Yes | Non-null | Exact contract-element label |
| `requirement_ids` | array | Yes | Non-null | Full requirement IDs |
| `test_case_ids` | array | Yes | Non-null | Full test-case IDs |
| `evidence_class_ids` | array | Yes | Non-null | Full evidence-class IDs |

Each row is keyed by `contract_element`. The three reference arrays are set-like relationships. Their members are sorted by full canonical ID. The contract-element label is exact source text; it is not a new canonical identifier.

### 4.10 Proposed legacy-alias record

| Field | Type | Required | Nullability | Rule |
|---|---|---:|---|---|
| `source_phase` | string | Yes | Non-null | Historical source phase |
| `legacy_id` | string | Yes | Non-null | Exact legacy identifier/label |
| `canonical_mappings` | array | Yes | Non-null | Full canonical IDs, potentially many-to-many |

The alias record key is the tuple (`source_phase`, `legacy_id`). The mapping array is set-like and sorted by full canonical ID. The original legacy spelling is preserved exactly; aliases are never accepted as primary IDs. Duplicate alias records with the same key are rejected, even if their mappings differ.

### 4.11 Fields deliberately excluded

The registry export must not include:
- fixture bytes, generated fixtures or fixture digests;
- evidence instances or runtime evidence;
- active authorization grants or approval claims;
- environment observations or capability claims;
- execution outcomes, PASS/FAIL results or test-run records;
- mutable branch pointers as source identity;
- inferred IDs or undocumented per-fixture metadata;
- replay database rows or operational state;
- package attempt policies or execution-session records.

Those objects belong to separately governed package or execution artifacts and cannot be smuggled into a registry projection.

---

## 5. Canonical array-ordering contract

The Phase 79W package JSON profile preserves array order and explicitly prohibits inferring set semantics from runtime container types. The proposed registry-export profile must therefore define the semantics of each array field before serialization.

### 5.1 Ordering vocabulary

Each array field must be assigned exactly one of these classifications:

- **SET:** membership is semantic; order is not. The schema defines a unique key and deterministic ordering.
- **SEQUENCE:** order is semantic and must be preserved exactly as defined by the source contract.
- **UNRESOLVED:** the source does not establish whether order is semantic. Export/digest freeze is blocked for the field until reviewed.

No array may be classified based on the implementation language's list/set/map type or the order observed in one Markdown rendering.

### 5.2 Field-level ordering matrix

| Array field | Classification | Primary sort key / preservation rule | Tie-breaker | Current disposition |
|---|---|---|---|---|
| `domains` | SET | `domain_code`, ascending ASCII | None; duplicate code rejected | Proposed |
| `registry_metadata.identifier_classes` | SET | `class_code`, ascending ASCII | None; duplicate class rejected | Proposed |
| `requirements` | SET | `requirement_id`, ascending ASCII | None; duplicate ID rejected | Proposed |
| `test_cases` | SET | `test_case_id`, ascending ASCII | None; duplicate ID rejected | Proposed |
| `test_cases[].requirement_ids` | SET | Full requirement ID, ascending ASCII | None; duplicate reference rejected | Proposed |
| `test_cases[].fixture_ids` | SET | Full fixture ID, ascending ASCII | None; duplicate reference rejected | Proposed |
| `fixtures` | SET | `fixture_id`, ascending ASCII | None; duplicate ID rejected | Proposed, subject to §3.5 |
| `evidence_classes` | SET | `evidence_class_id`, ascending ASCII | None; duplicate ID rejected | Proposed |
| `evidence_classes[].required_fields` | SET | Field name, ascending ASCII | None; duplicate field rejected | Proposed |
| `authorization_classes` | SET | `authorization_class_id`, ascending ASCII | None; duplicate ID rejected | Proposed |
| `authorization_classes[].exclusions` | UNRESOLVED | Do not reorder until source semantics reviewed | Not defined | BLOCKER |
| `traceability` | SET | `contract_element`, ascending Unicode code-point order | Duplicate label rejected | Proposed |
| `traceability[].requirement_ids` | SET | Full requirement ID, ascending ASCII | None; duplicate reference rejected | Proposed |
| `traceability[].test_case_ids` | SET | Full test-case ID, ascending ASCII | None; duplicate reference rejected | Proposed |
| `traceability[].evidence_class_ids` | SET | Full evidence-class ID, ascending ASCII | None; duplicate reference rejected | Proposed |
| `legacy_aliases` | SET | `source_phase`, then `legacy_id`, ascending Unicode code-point order | No duplicate tuple key | Proposed |
| `legacy_aliases[].canonical_mappings` | SET | Full canonical ID, ascending ASCII | None; duplicate mapping rejected | Proposed |
| Any future nested array | UNRESOLVED | Must be added to a versioned field inventory | Must be specified per field | BLOCKER |

**No SEQUENCE array is currently approved in the proposed registry projection.** The dependency order in Phase 79N §10.1 is a semantic sequence, but this proposal excludes it from the canonical ID registry export. If a future export includes it, it must be introduced as a separately declared SEQUENCE field with source-defined order preserved exactly; it must not be sorted.

### 5.3 Sorting comparator

For fields marked SET:
1. Compare the declared key as a sequence of Unicode scalar values.
2. For canonical IDs, domain codes, class codes and field names restricted to ASCII by their grammar, use ascending bytewise ASCII order.
3. For free-text keys such as `contract_element` and `source_phase`, use ascending Unicode code-point sequence without Unicode normalization.
4. Do not apply locale collation, case folding, whitespace trimming, Unicode normalization or numeric-aware sorting.
5. Do not use timestamps, insertion order, source line number or runtime object address as tie-breakers.
6. A duplicate primary key or duplicate set member is a validation error, not an opportunity to add a hidden tie-breaker.

### 5.4 Duplicate-record behavior

Reject the complete export before digest calculation if any of the following occur:
- duplicate domain code;
- duplicate identifier-class code;
- duplicate requirement ID;
- duplicate test-case ID;
- duplicate fixture ID;
- duplicate evidence-class ID;
- duplicate authorization-class ID;
- duplicate traceability `contract_element` key;
- duplicate legacy-alias (`source_phase`, `legacy_id`) tuple;
- duplicate member in any SET relationship array;
- duplicate nested field name in a required-fields set;
- same canonical ID registered in multiple incompatible classes;
- alias is promoted to a primary ID;
- two records with the same primary key disagree on any non-key field.

No “last record wins”, silent deduplication, overwrite, merge or source-order precedence is permitted. Exact duplicate source rows are also rejected and reported; they are not silently collapsed.

### 5.5 Relationship closure

After ordering and before any digest calculation, the proposed export must satisfy:
- every test requirement reference resolves to exactly one requirement record;
- every test fixture reference resolves to exactly one fixture record;
- every traceability requirement/test/evidence reference resolves to exactly one matching record class;
- every primary ID conforms to the Phase 79N grammar and its declared domain;
- no canonical ID appears in a semantically incompatible field;
- every legacy mapping resolves to a canonical ID of the expected class;
- every canonical registry record is included exactly once in its collection;
- no record is added solely because a range shorthand appears in a prose summary;
- no deferred feature is promoted into the registry without a new reviewed Phase 79N revision.

This is structural closure only. It does not establish fixture existence, evidence existence, authorization or execution readiness.

---

## 6. Null, missing and empty-value contract

Phase 79N and Phase 79W require missing fields and explicit null values to remain distinguishable. The proposed export projection applies the following rules.

### 6.1 Required non-null fields

Every required field in §§4.1–4.10 is present and non-null. Missing or null required values reject the export. Empty strings are invalid for IDs, keys, descriptions and required source-pin values.

### 6.2 Optional source-file digest

`source_registry.source_file_sha256` is optional:
- if known and verified from exact source bytes, include it as a 64-character lowercase hexadecimal string;
- if unavailable, omit the field;
- explicit null is invalid;
- an empty string is invalid.

The absence of this optional field does not waive the mandatory Git commit/path/blob source identity.

### 6.3 Empty arrays

An empty array is permitted only where the source registry legitimately defines zero members for that collection and the accepted schema explicitly allows it. For the five canonical ID classes and ten domains currently defined in Phase 79N, the corresponding top-level arrays are expected to be non-empty. Empty required relationship arrays are invalid where Phase 79N requires at least one relationship.

An empty array is not interchangeable with a missing field or null.

### 6.4 No implicit defaults

The export process must not:
- insert missing fields with guessed defaults;
- convert null to empty string or empty array;
- convert empty array to null;
- omit explicit values because they match a presumed default;
- trim or normalize source text;
- convert shorthand references without a typed, deterministic expansion rule.

### 6.5 Unknown fields

Unknown fields are rejected under the proposed strict schema version. A future field requires a new export-schema version and compatibility review; it cannot be added silently to v1.

---

## 7. Alias, retired, deferred and historical-record treatment

### 7.1 Legacy aliases

Legacy aliases are retained only in the dedicated `legacy_aliases` collection. Each alias record preserves the exact source phase and legacy spelling and maps to one or more full canonical IDs. Aliases:
- are not primary identifiers;
- cannot be used in TEST_PLAN primary-ID fields;
- do not receive new canonical ID allocation;
- may be many-to-many where Phase 79N explicitly records that relationship;
- must not be silently rewritten or deleted in a later export revision.

### 7.2 Retired identifiers

Phase 79N states that published IDs are stable and must not be recycled. It does not define a complete retired-ID record schema or a dedicated retired collection. Therefore:
- no `retired_ids` collection is introduced by this proposal;
- no ID is marked retired based on absence from a partial table or a guessed lifecycle;
- if a later source revision explicitly records retired IDs, the export schema must add a versioned retired-record field with exact status, replacement/alias rules and ordering;
- retired IDs remain reserved and cannot be reassigned.

### 7.3 Deferred records and deferred features

Phase 79N §11 lists features deferred by the first-slice contract. These are scope exclusions, not canonical requirement/test/fixture/evidence/authorization IDs. They are not added to the ID registry export as synthetic records.

A requirement explicitly marked `DEFERRED_BY_CONTRACT` in a future TEST_PLAN crosswalk follows Phase 79W semantics. That disposition is not a new registry identifier or an export lifecycle status. The registry export must not infer deferred requirement status from the deferred-feature prose.

### 7.4 Source additions and removals

Any future registry change requires a new immutable Phase 79N revision and updated source pin. Existing IDs are not renumbered, recycled or silently removed. New IDs must follow Phase 79N's monotonic allocation rules and be explicitly recorded in the revised source. An export from one source revision cannot be mutated in place to represent another.

---

## 8. Canonicalization and digest-preimage boundary

### 8.1 Profile identity

The proposed export canonicalization ID is:

`ras-replay-registry-export-json-v1`

It is distinct from the Phase 79W package profile `ras-replay-package-json-v1`, Phase 79G request identity `ras-replay-json-v1`, migration checksums and artifact-content digests.

### 8.2 Digest preimage

The Phase 80A/80C intended registry-export rule is retained as a proposal:
1. validate the complete export under the accepted registry-export schema;
2. construct the exact export object;
3. remove only the top-level `export_digest` field from the digest preimage;
4. preserve every other field and value, including explicit nulls where the accepted schema permits them;
5. serialize using the accepted registry-export canonicalization profile and all accepted array-ordering rules;
6. compute SHA-256 over the exact canonical UTF-8 bytes;
7. encode as exactly 64 lowercase hexadecimal characters.

No nested field named `export_digest` is removed. No source pin, metadata, record, alias or relationship array is omitted from the preimage. No pretty-printed source bytes are hashed. No unlisted normalization or field rewrite is permitted.

### 8.3 Boundary with Phase 79W package digest

The registry-export digest is not the TEST_PLAN or EXECUTION_RESULTS package digest. Phase 79W §4.6 removes only the top-level `package_digest` from a package digest preimage. The registry-export proposal removes only top-level `export_digest` from its own preimage. These profiles are separate and must not be conflated.

### 8.4 No digest calculation in this phase

The exact schema remains proposed and contains unresolved fields. No registry export or digest is created, calculated, asserted, tested or independently reproduced in Phase 80D. The preimage description is a normative proposal for review only.

---

## 9. Versioning and compatibility

### 9.1 Version ownership

The export schema version, canonicalization ID and Phase 79N registry revision are distinct:
- export schema version controls field names, types, requiredness and ordering semantics;
- canonicalization ID controls deterministic serialization and digest preimage;
- registry revision identifies the semantic source registry.

Changing any field inventory, type, requiredness, nullability, ordering classification, sort key, duplicate behavior, alias rule or source expansion rule requires a new export schema version or a separately reviewed amendment explicitly compatible with the current version.

### 9.2 Compatibility rules

- An export must pin exactly one Phase 79N revision.
- A registry source revision change requires a new export instance.
- A field-ordering change requires a new canonicalization or schema revision; it cannot be silently applied to an existing digest domain.
- Unknown fields are rejected in v1.
- Missing required fields are rejected.
- Old exports remain immutable and interpretable under their original schema/canonicalization identifiers.
- A new registry revision cannot retroactively alter an earlier export's record meanings.

### 9.3 Source-text changes

For exact text fields (`assertion`, `required_evidence`, `assertion_scenario`, `purpose`, `scope`, `exclusions` and `contract_element`):
- preserve source text exactly as published;
- do not normalize Unicode;
- do not trim whitespace;
- do not rewrite punctuation or Markdown text;
- do not substitute a paraphrase;
- any editorial change in Phase 79N changes the source blob and therefore requires a new source pin and export revision.

A projection parser may remove Markdown table delimiters and surrounding cell syntax to extract the cell value, but it must preserve the actual cell content exactly and be covered by a separately reviewed deterministic extraction rule. If extraction cannot distinguish content from formatting without ambiguity, export closure remains blocked.

---

## 10. Open issues and explicit blockers

The following issues prevent acceptance of a frozen export schema or digest:

| ID | Issue | Why it remains open | Required closure |
|---|---|---|---|
| 80D-01 | Fixture range compression | Phase 79N §6 groups multiple fixture IDs under one purpose; no per-ID metadata is supplied for every member | Amend Phase 79N or approve a precise lossless grouped-record projection |
| 80D-02 | Authorization exclusions ordering | Phase 79N lists exclusions but does not declare their order semantic or set-like | Independent semantic ruling; then specify SEQUENCE or SET |
| 80D-03 | Export metadata values | Registry name/revision and exact schema version decision are not pinned | Approve exact immutable values |
| 80D-04 | Source commit pin | Exact blob is known, but containing repository commit SHA was not returned by the file fetch metadata | Retrieve and pin commit SHA at freeze time |
| 80D-05 | Markdown extraction semantics | Phase 79N is Markdown, not a structured source schema | Define and review exact extraction/parser rules or create a separately governed structured source |
| 80D-06 | Canonical identifier-class field values | Class discriminator labels must be fixed without inventing aliases or class spellings | Approve exact five class-code/value mapping |
| 80D-07 | Fixture catalogue completeness | Some catalogue rows use ranges and grouped purposes; per-fixture identity and purpose crosswalk is not fully explicit | Reconcile every fixture ID one-to-one with source-supported metadata |
| 80D-08 | Alias key semantics | Historical IDs may be labels with embedded descriptive text; extraction boundary must be exact | Approve exact alias source-field extraction and duplicate-key semantics |
| 80D-09 | Authorization class exclusion semantics | Exclusion phrases may be sentence fragments whose order/punctuation may affect interpretation | Preserve exact source sequence or explicitly approve set semantics |
| 80D-10 | Independent approval of ordering matrix | This is a proposed field-level contract, not an independently accepted schema | Phase 80E independent review |

No blocker may be closed by calculating a digest over an incomplete or self-asserted schema.

---

## 11. Independent-review acceptance checklist for Phase 80E

Phase 80E must independently verify, against the exact pinned source text:

1. All five identifier classes and their grammars match Phase 79N §3.
2. All ten domain codes and scope meanings match Phase 79N §3.
3. Every requirement record in §4 is included exactly once.
4. Every test-case record in §5 is included exactly once.
5. Every fixture ID is accounted for without inventing per-ID metadata.
6. Every evidence class and required field matches Phase 79N §7.
7. Every authorization class and exclusion matches Phase 79N §10.2.
8. Every traceability relationship matches Phase 79N §8.
9. Every legacy alias maps exactly as Phase 79N §9 states.
10. No deferred feature is promoted to a canonical ID.
11. Every array field, including nested arrays, appears in the ordering matrix.
12. Every SET field has a unique key, comparator, tie-breaker policy and duplicate rule.
13. Every SEQUENCE field preserves source-defined order.
14. Every UNRESOLVED field is treated as a freeze blocker.
15. Missing, null and empty values are distinct and field-specific.
16. The export source pin includes commit SHA, path and blob SHA.
17. The registry-export digest removes only top-level `export_digest`.
18. The registry-export profile remains separate from Phase 79W package digest.
19. No implementation, fixture, vector, export or operational action is implied by documentation acceptance.
20. Phase 79G's six-table/T1–T8 contract remains unchanged.

Phase 80E may accept, reject or return this proposal for correction. It must not create an export or calculate a digest as part of the review.

---

## 12. Protected persistence and research boundaries

The Phase 79G persistence boundary remains exactly six tables:
1. `schema_migrations`;
2. `replay_jobs`;
3. `replay_partitions`;
4. `replay_attempts`;
5. `replay_outputs`;
6. `replay_outbox`.

T1–T8 meanings remain unchanged. This registry-export proposal adds no persistence table, queue, scheduler, dispatch service, release registry, worker, cloud backend or distributed coordination mechanism.

The following repository components remain protected:
- OpenAI-specific executor, aggregator and frozen OpenAI pilot configuration/artifacts;
- C1 executor and provider-agnostic interfaces;
- fixed `FourConditionRunner` and A/B/C/D causal-study semantics;
- checkpoint and budget implementations;
- experiment ledger and unrelated research;
- all untracked and ignored files.

Replay persistence remains supporting infrastructure. The central research question remains adaptive Runtime Architecture Switching: whether an orchestrator can select or switch execution architectures based on task requirements and runtime observations to improve task success while controlling cost, latency and risk. The fixed C1/C2 causal study, recovery investigation and adaptive RAS policy comparisons remain separate.

This document establishes no empirical effectiveness, causal benefit, implementation readiness or literature novelty.

---

## 13. Final decision and next phase

**Phase 80D decision:** GO for independent documentation review of the proposed field-level registry-export schema and ordering contract. HOLD schema freeze, export creation, digest calculation, golden vectors, validator implementation and all operational activity.

**Required next phase:** **Phase 80E — Independent Audit of Phase 80D Registry Export Schema, Fixture Closure and Canonical Ordering.**

Phase 80E must audit the proposed field inventory and every array rule against the exact Phase 79N/79W source revisions, resolve or retain each blocker, and make an explicit acceptance decision. If source-level fixture metadata or extraction semantics are insufficient, Phase 80E must recommend a narrowly scoped Phase 79N amendment rather than inventing records.

**Execution statement:** Documentation only. No registry export, digest, canonical vector, fixture, validator, source/test change, database, artifact root, environment probe, provider call, replay, shadow session, pilot, benchmark or experiment was created or executed.
