# Phase 78U — RAS Dataset and Replay Schema Contracts, Canonical Serialization, and Versioned Artifact Implementation Design

**Status:** Design specification; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Depends on:** Phases 78B (interface contracts), 78D (event and trace semantics), 78O (shared architecture contracts), 78P (observation pipeline), 78Q (decision-input contract), and 78T (offline replay and dataset evaluation protocol)  
**Scope:** Typed schema design, canonical serialization, validation, immutable artifact interfaces, schema evolution, compatibility, and integrity verification for RAS replay datasets  
**Protected systems:** Existing C1 executor; OpenAI-specific executor and aggregator; frozen OpenAI pilot configuration; fixed A/B/C/D FourConditionRunner; checkpoint, persistence, and budget implementations; supporting recovery study; untracked files; and unrelated research

---

## 1. Purpose and design relationship

Phase 78T defined how immutable execution traces are transformed into replay snapshots, decision records, datasets, and outcome-linked evaluation artifacts. Phase 78U translates those conceptual entities into precise schema and serialization contracts that a future implementation can enforce.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

The purpose here is narrower and foundational: ensure that the data exchanged by replay, dataset, policy-evaluation, and audit components has explicit identity, temporal meaning, provenance, validation rules, canonical bytes, and version compatibility.

This phase defines:

1. A shared versioned artifact envelope and artifact identity model.
2. Typed contracts for source references, normalized events, sealed snapshots, decision records, candidate evaluations, outcomes, replay runs, dataset manifests, and split assignments.
3. Canonical serialization and content-hash rules.
4. Strict validation, semantic invariants, and cross-record referential integrity.
5. Schema versioning, compatibility classes, migrations, and deprecation rules.
6. Immutable repository interfaces for writing, reading, and verifying artifacts.
7. Security, privacy, resource, and corruption handling.
8. Contract conformance and property-based test plans.
9. A staged additive implementation layout and acceptance gates.

The schema design is not an assertion that these models or files currently exist. It does not authorize source changes, tests, replay runs, shadow operation, provider calls, pilots, or experiments.

## 2. Normative language and schema principles

The terms **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT**, and **MAY** are normative.

### 2.1 Core principles

- **Explicit identity:** every persisted entity has a stable identifier in a declared namespace.
- **Explicit time:** event time, ingestion time, decision time, and outcome time are distinct.
- **Explicit provenance:** every derived value traces to source records and transformation versions.
- **Explicit semantics:** observed, derived, predicted, proposed, authorized, executed, and outcome values are not interchangeable.
- **Immutable history:** persisted artifacts are append-only; corrections create new versions.
- **Strict boundaries:** invalid or unknown data does not become a permissive default.
- **Deterministic representation:** equivalent validated artifacts have one canonical serialization under a pinned canonicalization profile.
- **Versioned evolution:** schema changes are classified and migration behavior is explicit.
- **Provider neutrality:** schema contracts do not embed provider-specific executor assumptions.
- **Study separation:** RAS policy replay, fixed C1-to-C2 experiments, and recovery studies retain separate experiment and treatment identities.

### 2.2 Design versus implementation

This specification proposes typed contracts and example field sets. Before implementation, inspect existing repository models and persistence interfaces. Reuse provider-agnostic abstractions where appropriate, but do not change existing C1, provider-specific components, checkpoint or budget behavior, or the fixed experiment runner to make the new schemas fit.

### 2.3 Strictness and unknown fields

Persisted artifacts MUST declare a schema identifier and version. Readers MUST reject unsupported major versions. For a known schema version, unknown fields MUST be handled according to the schema's declared extension policy; silently accepting arbitrary fields into policy-critical records is prohibited.

The default for policy inputs, decision records, manifests, and safety-related metadata is strict validation with forbidden undeclared fields. A forward-compatible extension point may be provided only through a namespaced extension map with its own schema identifier, version, and validation rules. Extensions MUST NOT override canonical fields.

## 3. Artifact identity and common envelope

### 3.1 Artifact categories

The first schema family should cover:

| Artifact | Meaning |
|---|---|
| SourceTraceRef | Reference to an immutable source trace or event bundle |
| SourceEventRecord | Normalized representation of one source event |
| ReplaySpec | Pinned rules for one replay transformation |
| ReplayRunManifest | Inputs, versions, execution environment, and outputs for one replay run |
| ReplaySnapshot | Sealed policy-facing state reconstructed at a decision boundary |
| DecisionRecord | One policy evaluation against one snapshot |
| CandidateEvaluation | One candidate action's eligibility, prediction, and ranking evidence |
| OutcomeRecord | A measured or adjudicated result at a declared horizon |
| DatasetManifest | Immutable membership and lineage declaration for a dataset release |
| DatasetSplitAssignment | Versioned assignment of groups to train/validation/test partitions |
| CohortRecord | Inclusion, exclusion, and sampling record for a shadow or replay cohort |
| AnalysisRunManifest | Dataset, metrics, statistical plan, and output lineage for an analysis |

Each category has a distinct schema identifier. Similar field names do not make different artifact types interchangeable.

### 3.2 Common envelope

Every persisted artifact MUST use a common envelope conceptually equivalent to:

- `artifact_type`: stable schema family identifier.
- `schema_version`: semantic version of that artifact schema.
- `artifact_id`: stable identifier within the artifact namespace.
- `created_at`: UTC timestamp at artifact creation.
- `producer`: component name and version that produced the artifact.
- `content_hash`: hash of the canonical payload, excluding the hash field itself.
- `hash_algorithm`: explicit algorithm identifier.
- `canonicalization_profile`: explicit canonical serialization profile identifier.
- `parent_artifact_ids`: ordered or set-valued parent references with declared semantics.
- `provenance`: source and transformation references.
- `extensions`: optional namespaced extension objects.

The envelope is a conceptual contract, not a mandate to nest every field in one JSON object. A future implementation may use a typed base model or a composition pattern if the resulting serialized representation remains unambiguous.

### 3.3 Artifact identity versus content identity

Artifact identity and content identity MUST be separate:

- `artifact_id` identifies a logical persisted record.
- `content_hash` identifies canonical payload bytes.
- Two artifacts may have different IDs but identical content hashes.
- A changed payload MUST produce a new content hash.
- A corrected or superseding artifact MUST receive a new artifact identity and a supersession relationship; it MUST NOT overwrite the original record.

Content-addressed storage MAY be used internally, but it does not remove the need for logical artifact identity, authorization, or provenance.

### 3.4 Identifier format

Identifiers SHOULD be opaque, collision-resistant, and generated without embedding user content, prompts, secrets, or other sensitive data. A UUID/ULID-style identifier is acceptable if the exact generation and normalization rules are pinned. Identifier format is not a substitute for referential integrity.

No identifier may be derived from raw task text or contain credentials, personal identifiers, or model output.

## 4. Primitive types and normalization rules

### 4.1 Timestamps

All persisted timestamps MUST include timezone information and be normalized to UTC for canonical serialization. A timestamp MUST NOT be stored as an unqualified local time.

Where the original source timestamp is important, retain:
- original timestamp value;
- original timezone/offset or source clock basis, if known;
- normalized UTC timestamp;
- source clock identifier and quality metadata.

The schema MUST distinguish:
- `event_time`: when the event is claimed to have occurred;
- `ingested_at`: when the system received it;
- `recorded_at`: when the durable record was written;
- `decision_time`: the policy decision boundary;
- `outcome_observed_at`: when an outcome became available.

Do not substitute one for another.

### 4.2 Numeric values

- Integer counters MUST be non-negative unless a specific signed semantic is declared.
- Durations MUST carry a unit or use a canonical base unit such as milliseconds or nanoseconds.
- Monetary/resource cost values MUST include currency/unit and accounting basis.
- Probabilities MUST be finite and within [0, 1].
- Scores MUST declare scale, direction, and interpretation.
- NaN and positive/negative infinity MUST be rejected from persisted JSON artifacts.
- Floating-point values MUST have deterministic canonical representations under the selected profile.
- Decimal quantities requiring exact accounting SHOULD use a decimal representation with declared precision and currency/unit, not binary float.

An absent value is not zero. A zero value is not missing. The schema must distinguish both.

### 4.3 Enumerations

Enums MUST use stable serialized string values, not language-specific enum ordinals. Renaming an enum value is a compatibility-breaking change unless an explicit alias/migration preserves prior interpretation.

Unknown enum values MUST fail validation for policy-critical fields. Extensible diagnostic categories may use a namespaced unknown-value representation, but cannot affect policy authorization.

### 4.4 Optionality and null semantics

Every optional field must define what absence means. The schema must distinguish:
- not collected;
- not applicable;
- unknown;
- unavailable due to instrumentation failure;
- withheld/redacted;
- invalid;
- stale;
- conflicted.

A nullable field alone is insufficient when these states materially affect eligibility or interpretation. Use an explicit status plus optional value where needed.

### 4.5 Text and bytes

Text MUST be valid Unicode and normalized according to a declared policy. Canonical serialization SHOULD use UTF-8. Raw binary content MUST be stored as a separately hashed blob or encoded using a declared encoding and size limit. Large payloads SHOULD be referenced by immutable content-addressed blob references rather than inlined in every decision record.

## 5. Source trace and event schemas

### 5.1 SourceTraceRef

A source trace reference SHOULD include:
- source_trace_id;
- source_system and source_component;
- source_trace_schema/version;
- immutable object/blob reference;
- content hash and hash algorithm;
- collection start/end bounds, where known;
- event count or range metadata, where reliable;
- source clock/sequence semantics;
- privacy classification;
- completeness status;
- access classification and retention reference.

The reference MUST NOT expose a public or bearer URL. Storage locators must be access-controlled and resolved only through an authorized repository interface.

### 5.2 SourceEventRecord

A normalized event record SHOULD include:
- event_id and source_trace_id;
- source_event_id and idempotency key, if supplied;
- event_type and event_schema_version;
- event_time and ingested_at;
- source sequence and causal parent references, if available;
- task_id, execution_id, segment_id, architecture_id, and epoch where applicable;
- producer identity/version;
- event payload under a type-specific schema;
- payload hash;
- provenance and source authority;
- correction/retraction relationship;
- ordering quality and ambiguity metadata;
- redaction/availability status.

### 5.3 Event identity and deduplication

Deduplication MUST use a declared source identity or idempotency contract. Similar payloads are not necessarily duplicate events. Two events with the same timestamp and content may represent two separate occurrences.

If a source lacks stable event IDs, a deterministic surrogate key may be derived from a documented tuple of source trace identity, source sequence, event type, and source-provided stable fields. The surrogate MUST be marked as derived and must not be mistaken for a source-native identity.

### 5.4 Event correction and retraction

Corrections MUST be represented as new records linked to the corrected event. The original event remains available for audit. A retraction must state whether it invalidates the event, marks it erroneous, or merely withdraws its authority. Replay logic must consume the correction according to a pinned versioned rule.

### 5.5 Event payload registry

Event payloads SHOULD use a registry keyed by event_type and payload schema version. Generic untyped dictionaries are insufficient for fields that drive state reconstruction, policy eligibility, resource accounting, or safety. Free-form metadata may exist only outside the policy-critical payload and under size/privacy limits.

## 6. Replay specification and run schemas

### 6.1 ReplaySpec

ReplaySpec defines how source traces become snapshots and decisions. It SHOULD include:
- replay_spec_id and version;
- accepted source event schema ranges;
- event normalization version;
- ordering and tie-break policy;
- watermark and allowed-lateness policy;
- correction/retraction semantics;
- snapshot boundary and sealing rules;
- state-builder and feature registry versions;
- eligibility validation version;
- deterministic settings;
- rejection/degraded-data policy;
- canonicalization profile;
- maximum resource limits;
- privacy and access policy references.

A replay spec is immutable once used for a published run. A changed rule creates a new version.

### 6.2 ReplayRunManifest

ReplayRunManifest SHOULD include:
- replay_run_id;
- replay_spec_id and version;
- dataset source references and hashes;
- transformation code commit;
- dependency/environment lock reference;
- start/end timestamps;
- execution mode (offline replay only);
- deterministic settings and seeds;
- task/trace counts discovered, accepted, rejected, and partially processed;
- output artifact references and hashes;
- validation summaries;
- warnings and failure records;
- resource usage;
- producer identity and run status.

The execution mode field MUST prevent a replay manifest from being confused with a shadow session or controlled intervention.

### 6.3 Replay run status

A stable status enum SHOULD include:
- created;
- validating;
- running;
- completed;
- completed_with_exclusions;
- failed;
- cancelled.

A terminal status is immutable. Retrying a failed run creates a new run ID linked to the prior run; it does not rewrite the original status history.

## 7. ReplaySnapshot schema

### 7.1 Required identity and boundary fields

A ReplaySnapshot SHOULD contain:
- snapshot_id;
- task_id and execution_id;
- decision_sequence;
- decision_time;
- logical event watermark;
- architecture epoch/owner reference where relevant;
- source trace references;
- included event IDs or a compact immutable event-range reference;
- excluded-late/corrected event references;
- state schema version;
- feature schema version;
- state-builder version;
- replay_run_id;
- canonical state payload;
- feature eligibility metadata;
- completeness and ambiguity status;
- content hash and canonicalization profile.

### 7.2 Snapshot immutability

Once sealed, a snapshot cannot be updated. A corrected event, changed watermark rule, changed feature calculation, or new state-builder version creates a new snapshot ID and hash. A supersession relation may link the new snapshot to the prior one.

### 7.3 Snapshot quality

Snapshot quality MUST be explicit. At minimum, represent:
- complete;
- complete_with_warnings;
- partial;
- retrospective_only;
- invalid.

The quality state must be accompanied by structured reason codes. A policy-facing validator may reject a snapshot or mark individual features ineligible. It must not silently promote partial or retrospective-only snapshots to complete.

### 7.4 Feature record

A feature record SHOULD include:
- feature_name and feature_schema_version;
- typed value or explicit missing state;
- value type and unit;
- semantic category (observed, normalized, derived, predicted);
- source event/artifact references;
- transformation identifier/version;
- availability time;
- freshness/age;
- quality and eligibility status;
- uncertainty metadata where applicable.

Feature name alone does not define meaning. A feature registry entry must define semantics, units, allowed source types, derivation, temporal eligibility, and use restrictions.

## 8. DecisionRecord and CandidateEvaluation schemas

### 8.1 DecisionRecord

A DecisionRecord SHOULD include:
- decision_id;
- task_id, execution_id, decision_sequence;
- snapshot_id and snapshot hash;
- decision_time and input-sealing time;
- DecisionInputEnvelope schema/version;
- policy identity/version;
- policy configuration and threshold-set versions;
- candidate-generator identity/version;
- action-value estimator and calibration versions;
- eligible candidate IDs;
- ineligible candidate IDs with reason codes;
- proposal action or abstention;
- proposal rationale reference;
- decision status and validation outcome;
- policy runtime/resource measurements;
- replay_run_id or shadow_session_id;
- historical action reference, if known, in a separate field;
- provenance and content hash.

A DecisionRecord must not imply that a proposed action was authorized or executed. Authorization and execution are separate artifacts or linked records.

### 8.2 CandidateEvaluation

Each candidate evaluation SHOULD include:
- candidate_evaluation_id and decision_id;
- action type and fully typed action parameters;
- candidate generator version;
- hard feasibility status and reasons;
- required-feature eligibility result;
- predicted outcome target and horizon;
- predicted success/quality/cost/latency values where applicable;
- uncertainty decomposition and interval semantics;
- calibration artifact reference;
- support/OOD status;
- ranking score and objective version;
- constraint results;
- ranking position;
- evaluation status and error details.

A predicted value must include target definition, horizon, unit, model version, and uncertainty semantics. A naked scalar such as `success_score=0.8` is not sufficient.

### 8.3 Proposal versus authorization

The schema must represent at least four separate states:
- proposed by policy;
- authorized by independent safety gate;
- dispatched/executed by transition manager or executor;
- completed/failed/unknown outcome.

An offline replay proposal cannot be assigned an authorization or execution state merely because a historical action resembles it. If historical authorization/execution data exists, it must be linked as a separate historical fact.

### 8.4 Abstention

Abstention is a valid policy output, not a missing proposal. It must include a reason code, such as insufficient evidence, invalid snapshot, stale input, out-of-distribution state, no feasible candidate, uncertainty too high, budget constraint, or policy guardrail. Reason codes must be versioned and measurable.

## 9. OutcomeRecord and label schemas

### 9.1 OutcomeRecord

An OutcomeRecord SHOULD include:
- outcome_id;
- task_id and execution_id;
- linked decision/action/segment references where valid;
- target name and target definition version;
- value and unit;
- label source and evaluator version;
- outcome horizon start/end;
- outcome observed time;
- status (observed, censored, missing, unresolved, adjudicated);
- censoring/missingness reason;
- adjudication and quality metadata;
- provenance and content hash.

### 9.2 No implicit outcome association

An outcome may be linked to an executed action only when the causal/temporal relationship is supported by the execution record. An outcome for a whole task must not be copied to every candidate action evaluated at an earlier decision. Such a copy would falsely imply candidate-specific observed labels.

### 9.3 Label provenance and adjudication

Labels must retain their source and method: automated evaluator, human adjudicator, benchmark oracle, or operational event. The rubric, evaluator version, and blinding status must be recorded. Disagreement and adjudication history should remain auditable.

### 9.4 Censoring and missingness

Censored, missing, unresolved, and negative outcomes must be distinct. Schema validation must prevent unknown status from being mapped to success or failure by default. Any derived binary label must name its derivation version and source status.

## 10. DatasetManifest, split, and cohort schemas

### 10.1 DatasetManifest

DatasetManifest SHOULD include:
- dataset_id and semantic version;
- dataset type and evidence setting;
- creation time and producer;
- source trace and replay-run references;
- immutable membership index or partition references;
- artifact counts by entity type;
- task-family and environment coverage summaries;
- schema and feature registry versions;
- label definitions and horizons;
- inclusion/exclusion criteria version;
- split-assignment artifact reference;
- privacy classification and retention policy;
- known limitations and data-quality summaries;
- parent dataset version and change summary;
- content hash and canonicalization profile.

Dataset type must distinguish historical replay, shadow observation, controlled intervention, and simulator-derived data. A dataset cannot mix these evidence settings without explicit partitioning and separate manifests.

### 10.2 Membership integrity

The manifest must reference the exact immutable artifacts included. A count alone is insufficient. Membership may be represented by a sorted list, immutable index, or Merkle-style manifest, provided the exact membership can be verified and the structure/version is pinned.

### 10.3 DatasetSplitAssignment

A split artifact SHOULD include:
- split_assignment_id;
- dataset_id and manifest hash;
- split strategy/version;
- grouping key and grouping policy;
- train/validation/test group membership;
- temporal cutoffs;
- stratification variables and seed;
- duplicate/task-family audit results;
- leakage audit version and result;
- creation code commit and hash.

A split assignment is immutable once used for a reported result. Changing membership creates a new split artifact and requires a new analysis run.

### 10.4 CohortRecord

A cohort record SHOULD include:
- cohort_id and cohort specification version;
- task/execution identity;
- inclusion/exclusion status and reason;
- sampling method and inclusion probability where applicable;
- eligibility time and basis;
- evidence setting;
- privacy and safety eligibility status;
- authorization reference for any future shadow operation.

A cohort record is not itself authorization to run shadow mode.

## 11. Canonical serialization profile

### 11.1 Requirements

Canonical serialization must ensure that a validated artifact has a deterministic byte representation. The profile must be versioned and tested across supported environments.

A proposed profile identifier is `ras-json-c14n-v1`. It is a project-defined profile inspired by canonical JSON principles; it must not be called RFC-compliant unless it fully implements the relevant standard.

### 11.2 Canonical JSON rules

The proposed profile should specify:
- UTF-8 encoding without byte-order mark;
- deterministic object-key ordering;
- no insignificant whitespace;
- stable escaping of control characters and Unicode;
- stable string normalization policy;
- stable representation of integers and finite decimals;
- rejection of NaN and infinities;
- timestamps normalized to a fixed UTC representation and precision;
- enum serialization by stable string value;
- arrays preserve semantic order;
- set-valued fields sorted by a documented stable key before serialization;
- absent fields omitted or represented according to one schema-specific rule, never inconsistently;
- null retained only when it has explicit schema meaning;
- no serializer-dependent default values inserted during hashing.

Canonicalization MUST be applied only after schema validation and normalization. Raw source bytes and canonical artifact bytes serve different purposes and both hashes may be retained.

### 11.3 Numeric precision

The profile must define decimal handling. Exact accounting values SHOULD use decimal strings or a typed decimal representation with declared scale. Binary floating-point values used for probabilities and model outputs must be finite and normalized under a documented shortest-round-trip or equivalent deterministic representation. Rounding must not be silently introduced during serialization.

### 11.4 Hash construction

The content hash is computed over canonical payload bytes with the content_hash field omitted. The hash algorithm identifier is stored outside the hashed payload or included in an unambiguous preimage prefix. The exact preimage construction must be fixed to prevent ambiguity.

A proposed construction is:
- canonicalize the artifact payload excluding content_hash;
- prefix a domain separator containing artifact type, schema version, and canonicalization profile;
- hash the concatenated bytes using SHA-256;
- encode the digest in lowercase hexadecimal with a declared prefix convention.

The domain separator prevents identical payload bytes from different artifact types or schema versions from being treated as the same semantic object.

### 11.5 Hash verification

Readers MUST verify the hash before using an artifact in policy evaluation or analysis. A mismatch is an integrity failure, not a warning that can be ignored. Hash verification must not be disabled by a permissive flag in a production research pipeline.

### 11.6 Signature and authenticity distinction

A content hash proves integrity relative to the bytes and hash algorithm; it does not prove who created the artifact or whether the source was trustworthy. If authenticity is required, use a separately governed signature or trusted storage provenance mechanism. Do not treat a valid hash as proof of truth, correctness, or authorization.

## 12. Referential integrity and cross-artifact validation

### 12.1 Required references

The validator must check:
- each decision references an existing snapshot;
- each candidate evaluation references an existing decision;
- each outcome references a valid task/execution and only supported decision/action links;
- each replay snapshot references a valid replay run and source trace set;
- each dataset manifest resolves all membership references;
- each split assignment references the exact dataset manifest hash;
- each analysis run references the exact dataset, split, policy, estimator, and metric versions.

### 12.2 Temporal invariants

Examples of mandatory temporal checks:
- event_time and ingested_at remain distinct;
- a snapshot cannot include an event unavailable at its decision boundary under the replay contract;
- a decision cannot use a feature whose availability time is later than the decision boundary;
- an outcome observation time cannot precede its declared horizon end unless the target definition explicitly permits it;
- a future correction cannot rewrite an already sealed snapshot;
- a policy proposal timestamp cannot precede its input snapshot sealing time.

Clock uncertainty and ambiguous event order must be represented. Validation must not resolve uncertainty by assuming the favorable order.

### 12.3 Identity and ownership invariants

Where applicable:
- task_id is stable across executions of the same task;
- execution_id uniquely identifies one attempt;
- segment_id is scoped to an execution;
- decision_sequence is monotonic within its declared scope;
- architecture epoch and owner references are consistent with the lifecycle trace;
- source event identity is unique within its declared namespace.

### 12.4 Semantic validation

Schema shape alone is insufficient. Semantic validators must verify:
- probability and score ranges;
- unit compatibility;
- declared outcome horizon;
- candidate action parameter completeness;
- feature eligibility and lineage;
- allowed evidence-setting combinations;
- abstention reason presence;
- separation of proposal, authorization, execution, and outcome;
- no policy-input field is sourced from a post-decision outcome;
- no unsupported candidate is marked empirically observed.

## 13. Immutable artifact repository interfaces

The repository abstraction should be provider- and storage-neutral. Proposed conceptual interfaces:

### 13.1 ArtifactWriter

Responsibilities:
- validate typed artifact;
- normalize values;
- canonicalize payload;
- compute content hash;
- write immutable object;
- return artifact reference and verification metadata.

The writer MUST reject duplicate artifact IDs with different content. An identical idempotent write may return the existing reference only if all identity and authorization semantics match.

### 13.2 ArtifactReader

Responsibilities:
- resolve an artifact reference under caller permissions;
- read bytes;
- verify content hash;
- decode using declared schema version;
- validate shape and semantic invariants;
- return an immutable typed object.

The reader MUST reject unsupported major versions and corrupted content. It must not silently upgrade stored bytes in place.

### 13.3 ArtifactIndex

Responsibilities:
- index artifact metadata and parent/child relationships;
- support bounded queries by task, execution, run, dataset, and artifact type;
- preserve exact membership and lineage;
- avoid indexing sensitive raw payload content unnecessarily.

An index is a query aid, not the source of truth. The immutable artifact bytes and manifest determine identity and membership.

### 13.4 ArtifactRef

An ArtifactRef SHOULD contain:
- artifact_type;
- artifact_id;
- schema_version;
- content_hash;
- storage namespace/locator;
- access classification.

The locator must be treated as untrusted input and resolved through an authorized storage adapter. Do not allow arbitrary URL fetches or path traversal.

### 13.5 Transaction and atomicity semantics

Publishing a dataset release should be atomic at the manifest boundary:
1. write and verify all member artifacts;
2. construct and verify the immutable membership index;
3. write the dataset manifest last;
4. mark the dataset release published only when all references resolve and hashes verify.

A partially written release remains unpublished and is represented as an incomplete build/run, not as a valid dataset version.

### 13.6 Concurrency and idempotency

Concurrent writers must not create conflicting content under the same artifact identity. Use compare-and-set or equivalent atomic create semantics. Retries must be idempotent under a stable idempotency key. A retry with changed payload must receive a new artifact identity.

## 14. Schema versioning and compatibility policy

### 14.1 Semantic versioning

Each schema family SHOULD use MAJOR.MINOR.PATCH:
- **MAJOR:** incompatible semantic or structural change.
- **MINOR:** backward-compatible optional field or extension.
- **PATCH:** clarification or validation correction that does not change accepted meaning or canonical interpretation.

A patch release that changes canonical bytes or field meaning is not merely a patch; it requires a new compatibility decision and likely a major version or canonicalization profile version.

### 14.2 Compatibility classes

Compatibility must be assessed independently for:
- reader compatibility;
- writer compatibility;
- semantic compatibility;
- canonical-byte compatibility;
- policy-input compatibility;
- dataset/analysis comparability.

A reader being able to parse an artifact does not imply that a model or policy can safely consume it. A semantically changed feature requires a new feature version even if its JSON type is unchanged.

### 14.3 Compatibility matrix

| Change | Reader impact | Semantic impact | Default classification |
|---|---|---|---|
| Add optional diagnostic field | Usually compatible | None if truly diagnostic | Minor |
| Add required field | Breaks older writers/readers | Potential | Major |
| Rename enum value | Breaks consumers | Yes | Major |
| Change unit or scale | May parse | Yes | Major |
| Change timestamp availability semantics | May parse | Yes | Major |
| Change feature derivation | May parse | Yes | New feature version; usually major for consumer contract |
| Change canonical key/number rules | Changes hashes | Potential | New canonicalization profile |
| Tighten validation to reject formerly accepted data | Writer/reader impact | May change cohort | Major or explicit policy migration |
| Add optional namespaced extension | Compatible if ignored safely | None to core | Minor |
| Change outcome horizon | May parse | Yes | New target/label version |

### 14.4 Migration functions

Migrations must be pure, deterministic, versioned, and separately tested. A migration:
- reads an immutable source artifact;
- validates the source version;
- transforms into a new target artifact;
- records source and target IDs/hashes;
- records migration code/version;
- preserves original data and provenance;
- emits warnings for lossy or ambiguous transformations.

A migration must fail rather than invent missing semantics. For example, an old record without ingestion time cannot be migrated into a faithful decision-time replay record by copying event_time into ingested_at.

### 14.5 Dual-read and dual-write

Dual-read or dual-write may be used during a bounded migration only with an explicit compatibility plan. It must not create two independently mutable sources of truth. The canonical artifact version for each dataset release must be unambiguous.

### 14.6 Deprecation

Deprecation requires:
- announcement/version note;
- consumer inventory;
- migration path or explicit no-migration statement;
- end-of-write and end-of-read dates where applicable;
- retained ability to audit historical artifacts;
- no silent deletion of schema definitions needed to interpret prior datasets.

## 15. Validation architecture and error taxonomy

### 15.1 Validation layers

Validation should be layered:

1. **Decode validation:** bytes decode under the declared encoding.
2. **Envelope validation:** artifact type, version, ID, producer, and hash fields exist.
3. **Schema validation:** field types, required/optional fields, enums, and constraints.
4. **Canonical validation:** canonical bytes and hash match.
5. **Referential validation:** linked artifacts exist and identities match.
6. **Temporal validation:** availability and horizon constraints hold.
7. **Semantic validation:** values and relationships have the declared meaning.
8. **Policy-eligibility validation:** only eligible fields can enter a decision input.
9. **Dataset validation:** membership, splits, and labels are internally consistent.

A record may pass basic schema validation but fail policy eligibility. These outcomes must not be conflated.

### 15.2 Error categories

Use stable machine-readable error categories, for example:
- decode_error;
- unsupported_artifact_type;
- unsupported_schema_major;
- schema_validation_error;
- canonicalization_error;
- content_hash_mismatch;
- duplicate_identity_conflict;
- missing_reference;
- reference_hash_mismatch;
- temporal_invariant_violation;
- semantic_invariant_violation;
- privacy_policy_violation;
- unsupported_evidence_setting;
- feature_lineage_missing;
- policy_input_ineligible;
- dataset_membership_incomplete;
- split_contamination;
- migration_not_supported.

Error records should include artifact identity, field/path, validator version, severity, and safe diagnostic detail. They must not echo secrets or raw private content.

### 15.3 Fail-closed policy

Any integrity failure in a policy-critical artifact blocks policy consumption. Missing optional diagnostic data may be tolerated only if the schema explicitly permits it and the omission does not affect eligibility or interpretation. There is no generic "ignore validation errors" mode for policy inputs.

## 16. Security, privacy, and resource controls

- Artifact locators MUST be resolved through authorized storage interfaces.
- Schema validation MUST enforce payload size and nesting-depth limits.
- Deserialization MUST NOT instantiate arbitrary Python classes or execute code.
- Pickle or other executable object serialization MUST NOT be used for persisted research artifacts.
- External content must be treated as untrusted data, not instructions.
- Sensitive payloads should be redacted or stored separately under stricter access control.
- Logs must avoid secrets and unnecessary raw prompts/outputs.
- Content hashes should not be treated as anonymization; hashes of low-entropy private content may be guessable.
- Access to raw traces, derived snapshots, and aggregated metrics should be separately governed.
- Resource limits must cover event count, payload bytes, recursion depth, and query result size.
- Retention and deletion must follow applicable privacy and research governance requirements.

## 17. Contract conformance and planned test design

No tests are executed in this phase. Future tests should cover the following.

### 17.1 Schema conformance

- required and forbidden fields;
- enum stability;
- null/absent/missing-state distinction;
- numeric bounds and non-finite rejection;
- timestamp timezone normalization;
- unknown extension behavior;
- maximum payload size and nesting depth.

### 17.2 Canonical serialization

- stable key ordering and UTF-8 output;
- identical canonical bytes across supported environments;
- timestamp normalization;
- decimal and floating-point edge cases;
- set ordering and array-order preservation;
- hash stability;
- domain-separation across artifact type/schema/profile;
- hash mismatch rejection;
- absence of serializer-injected defaults.

### 17.3 Temporal and lineage invariants

- post-decision events cannot enter a sealed snapshot;
- late events cannot mutate prior snapshots;
- corrections create new artifacts;
- feature availability cannot exceed decision time;
- outcome horizon and observation time are consistent;
- source references resolve to expected hashes;
- provenance is complete for derived policy features.

### 17.4 Referential and transactional integrity

- dangling references rejected;
- artifact ID collision with different content rejected;
- idempotent identical writes handled safely;
- dataset manifest cannot publish with missing members;
- split artifact cannot reference a different manifest hash;
- partial publication remains unpublished;
- concurrent compare-and-set conflict is surfaced.

### 17.5 Version compatibility and migration

- supported old versions decode without mutation;
- unsupported major versions fail closed;
- deterministic migration yields stable target bytes;
- lossy migrations emit explicit warnings or fail;
- semantic feature changes cannot masquerade as patch updates;
- historical artifacts remain readable under their original schemas.

### 17.6 Evidence and study separation

- replay, shadow, controlled, and simulator datasets cannot be mixed without partitioned manifests;
- replay proposals cannot be marked executed;
- historical actions cannot be overwritten by replay proposals;
- task outcomes cannot be duplicated as candidate-specific labels without valid linkage;
- C1-to-C2 treatment IDs and recovery-study condition IDs remain distinct from P4/P7 policy IDs.

## 18. Proposed additive module and artifact layout

The following is a proposal only; no files are created by this specification:

- research/runtime_architecture_switching/schemas/
  - artifact_envelope.md
  - source_trace_event_schema.md
  - replay_snapshot_schema.md
  - decision_candidate_schema.md
  - outcome_label_schema.md
  - dataset_manifest_schema.md
  - canonicalization_profile.md
  - schema_versioning_policy.md
- src/ras/schemas/
  - base.py
  - identifiers.py
  - primitives.py
  - source_trace.py
  - source_event.py
  - replay_spec.py
  - replay_manifest.py
  - snapshot.py
  - decision.py
  - candidate_evaluation.py
  - outcome.py
  - dataset_manifest.py
  - split_assignment.py
  - cohort.py
  - artifact_ref.py
- src/ras/serialization/
  - normalize.py
  - canonical_json.py
  - hashing.py
  - encode.py
  - decode.py
- src/ras/artifacts/
  - protocols.py
  - writer.py
  - reader.py
  - index.py
  - migrations.py
  - integrity.py
- tests/ras/schemas/
  - test_schema_contracts.py
  - test_temporal_invariants.py
  - test_referential_integrity.py
  - test_canonical_serialization.py
  - test_content_hashing.py
  - test_artifact_immutability.py
  - test_schema_compatibility.py
  - test_migrations.py
  - test_dataset_publication_atomicity.py
  - test_evidence_setting_separation.py

Implementation must inspect the current repository and reuse existing Pydantic or other typed-model conventions only where compatible. Do not add a parallel model framework without justification. Any new dependency requires explicit review and approval.

## 19. Implementation sequence after approval

1. Inspect current branch model, persistence, checkpoint, trace, and manifest conventions without modifying files.
2. Produce a mapping from conceptual artifacts in 78T to existing types and identified gaps.
3. Freeze schema identifiers, versioning rules, primitive normalization, and canonicalization profile.
4. Implement base envelope, identifiers, and primitive types in new additive modules.
5. Implement source trace/event and replay specification/run schemas.
6. Implement sealed snapshot, feature lineage, and decision-input references.
7. Implement decision, candidate evaluation, proposal, and abstention schemas.
8. Implement outcome, censoring, dataset manifest, split, and cohort schemas.
9. Implement canonical serialization and domain-separated content hashing.
10. Implement immutable artifact repository protocols and a storage adapter only after interface review.
11. Implement migrations and referential/temporal validators.
12. Add conformance tests and property-based tests.
13. Run approved tests only after explicit authorization.
14. Review compatibility and protected-file diff before any commit.

No implementation step is authorized by the presence of this roadmap.

## 20. Acceptance gates

### Gate 1 — Schema completeness

- Every persisted artifact has a stable type and version.
- Identity, timestamps, provenance, and semantic status are explicit.
- Observed, predicted, proposed, authorized, executed, and outcome records are distinct.
- Missing, unknown, stale, invalid, and censored states are not collapsed.

### Gate 2 — Canonical bytes and integrity

- Canonicalization profile is fully specified and versioned.
- Hash preimage and domain separation are unambiguous.
- Identical validated artifacts reproduce identical bytes and hashes.
- Hash mismatch blocks consumption.
- Canonicalization does not mutate source artifacts.

### Gate 3 — Referential and temporal integrity

- Every reference resolves to the expected immutable artifact.
- Decision-time features are temporally eligible.
- Late events and corrections cannot mutate sealed snapshots.
- Outcome horizons and labels remain distinct from policy inputs.
- Dataset membership is complete and verifiable.

### Gate 4 — Compatibility and migration

- Schema compatibility classes are documented.
- Unsupported major versions fail closed.
- Migrations are deterministic and preserve original artifacts.
- Semantic changes receive new versions.
- Historical artifacts remain interpretable.

### Gate 5 — Security and governance

- Deserialization is non-executable.
- Locators are access-controlled.
- Payload and query limits are enforced.
- Privacy classification and retention are represented.
- Hashes are not treated as authenticity or anonymization.

### Gate 6 — Repository safety

- All additions are additive.
- Existing C1 and OpenAI-specific components remain unchanged.
- Frozen pilot configuration and fixed FourConditionRunner remain unchanged.
- Checkpoint and budget code remain unchanged.
- Untracked files and unrelated research remain untouched.
- Tests and experiments occur only after explicit approval.

## 21. Protected boundaries and non-goals

This phase does not:
- create schema or source-code modules;
- modify existing model or persistence code;
- alter the existing C1 executor;
- alter the OpenAI-specific executor or aggregator;
- alter the frozen OpenAI pilot configuration;
- modify or repurpose the fixed A/B/C/D FourConditionRunner;
- modify checkpoint or budget implementations;
- merge the fixed architecture-switch study or recovery study into RAS policy replay;
- add a serialization dependency;
- run tests, replay jobs, benchmarks, pilots, or experiments;
- start online shadow mode or call any model provider;
- authorize live architecture switching;
- claim that P7 is superior to P4.

The new schema layer must be additive and provider-agnostic. Existing OpenAI-specific components and frozen pilot artifacts remain protected. Existing untracked files and unrelated research must be preserved.

## 22. Phase conclusion

Phase 78U turns the Phase 78T replay and dataset concepts into a concrete schema and artifact contract. The most important distinction is between syntactic validity and semantic eligibility: a record can be well-formed yet still be temporally invalid, unsupported, incomplete, or unsuitable for policy consumption.

Canonical serialization and hashing make artifacts reproducible and tamper-evident relative to their bytes; they do not prove truth or authenticity. Immutable versioning preserves historical meaning. Strict temporal, provenance, and referential validation prevent future outcomes or corrected events from leaking into past decision inputs.

The primary RAS research question remains adaptive runtime architecture selection and switching under reliability and cost constraints. P7 versus P4 remains the primary policy comparison. The fixed C1-to-C2 causal study and supporting recovery study remain separate. All implementation, test, replay, shadow, and experiment activity remains gated by explicit approval.

**Phase status:** Design specification only. No source code was changed, no tests were run, and no replay, pilot, shadow operation, provider call, or experiment was executed.

**Next:** Phase 78V — RAS Replay Engine and Dataset Builder: Component-Level Architecture, Deterministic Processing Pipeline, and Failure-Recovery Design. This should define the implementation architecture and execution sequence for the replay/dataset pipeline over the approved schemas, including bounded processing, checkpoints for replay jobs, idempotency, partial failures, resource isolation, and publication semantics, while preserving all protected repository boundaries.
