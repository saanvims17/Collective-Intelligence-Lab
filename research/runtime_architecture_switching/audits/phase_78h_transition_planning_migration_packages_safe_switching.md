# Phase 78H — Transition Planning, Migration Packages, and Safe Architecture Switching

**Status:** Design specification complete; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Inputs:** Phases 78A–78G

## 1. Purpose and research relationship

Phase 78H specifies how an approved architecture-switch proposal is converted into a controlled transition between execution architectures. It defines transition planning, migration-package construction, source quiescence, target staging, state validation, ownership transfer, activation, post-commit verification, and recovery from partial or ambiguous outcomes.

The primary research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

Phases 78C and 78D established lifecycle, ownership, state-versioning, and trace foundations. Phases 78E–78G established monitoring, capability feasibility, runtime action selection, and action-value estimation. Phase 78H specifies the transition mechanism required to execute an authorized ArchitectureSwitch or supported JointSwitch.

A policy decision is not a transition. A target being initialized is not a target owning the task. A checkpoint being written is not proof that all in-flight operations are quiescent. The transition protocol must make these distinctions explicit.

### 1.1 Objectives

1. Define transition planning and precondition checks.
2. Specify a versioned migration package and its integrity/provenance requirements.
3. Define source pause, quiescence, export, and target staging semantics.
4. Define migration validation and compatibility checks.
5. Specify ownership transfer, fencing, and activation ordering.
6. Handle failures before, during, and after ownership commit.
7. Define side-effect, idempotency, and reconciliation requirements.
8. Establish transition observability, accounting, and evaluation.

### 1.2 Non-goals

This phase does not implement a transition manager, migration adapter, distributed ownership service, or rollback engine. It does not claim that the current repository provides end-to-end architecture migration. It does not authorize a real architecture switch or modify the fixed FourConditionRunner.

## 2. Transition model and invariants

### 2.1 Logical execution and architecture segments

A logical task execution retains its identity across architecture changes. Each architecture-specific period is a distinct segment with its own instance, configuration, event sequence, resource usage, and lifecycle.

Candidate identities:
- logical_execution_id: stable across the task lifetime;
- transition_id: unique for each proposed/attempted transfer;
- source_segment_id and target_segment_id;
- source_architecture_instance_id and target_architecture_instance_id;
- migration_package_id and package_version;
- ownership_epoch and state_version;
- transition_attempt_id for retry/reconciliation tracking.

A transition must not create a second logical task merely because a new architecture instance is started.

### 2.2 Core invariants

1. **Single active owner:** At most one architecture instance may hold valid execution authority for a logical execution at a time.
2. **Monotonic ownership epoch:** Every committed ownership transfer advances the fencing epoch.
3. **No activation before authorization:** A target may initialize and stage state but cannot execute task work before receiving valid ownership authority.
4. **Validated state only:** A target cannot become active using a migration package that failed integrity, compatibility, or semantic validation.
5. **Source fencing:** After ownership transfer, the source cannot continue mutating canonical task state or performing uncoordinated external effects.
6. **Logical identity continuity:** Task identity, provenance, and accepted completed work remain linked across segments.
7. **Explicit uncertainty:** An ambiguous commit or operation outcome enters reconciliation; it is not guessed to be success or failure.
8. **Side-effect honesty:** The protocol does not claim exactly-once external effects unless the downstream system provides and validates that guarantee.
9. **Auditable transitions:** Every state change, authorization, ownership decision, and transition outcome is traceable.
10. **Budget enforcement:** Transition work and retries remain subject to the authoritative budget and resource controls.

These invariants are stronger than a local process-level lock. Distributed deployments require a durable ownership authority and enforceable fencing at state and side-effect boundaries.

## 3. Transition planning

A transition plan translates an authorized policy proposal into a concrete, bounded execution plan.

### 3.1 Plan inputs

Candidate TransitionPlanInput includes:
- authorized decision and safety-gate references;
- logical execution and active segment identities;
- current state and observation snapshot versions;
- source architecture implementation and lifecycle capabilities;
- target architecture implementation and capability evidence;
- task requirements remaining at the transition boundary;
- migration compatibility declaration;
- checkpoint and event-log watermarks;
- ownership record and current fencing epoch;
- external-effect ledger and in-flight operation inventory;
- source and target resource reservations;
- deadline, budget, and retry limits;
- transition policy and protocol version.

The planner must revalidate time-sensitive facts. An earlier feasibility decision does not guarantee that a target remains available or that source ownership is unchanged.

### 3.2 Plan contents

A transition plan should specify:
- ordered transition steps and dependencies;
- source pause/quiescence strategy;
- permitted in-flight operation handling;
- checkpoint/export strategy;
- migration-package schema and version;
- target initialization/staging procedure;
- validation rules and compatibility adapters;
- ownership commit operation and fencing semantics;
- target activation/readiness checks;
- source fencing and shutdown behavior;
- post-commit verification;
- pre-commit abort path;
- post-commit reconciliation path;
- timeout, retry, and escalation policy;
- expected resource use and cost ceiling;
- idempotency keys and transition expiry.

### 3.3 Plan validation

Before execution, validate:
- action authorization is current and not expired;
- source ownership epoch and active segment match;
- target capability evidence remains valid;
- target supports required migration and lifecycle contracts;
- all mandatory task requirements are supported;
- external effects have a known handling strategy;
- required resources are reserved or reservable;
- deadline and budget allow the transition;
- transition protocol versions are compatible;
- no conflicting transition is in progress.

If any critical precondition is UNKNOWN, the plan must be deferred or rejected under the applicable assurance profile.

### 3.4 Transition state machine

Candidate transition states:

- PROPOSED
- AUTHORIZED
- PREPARING
- SOURCE_PAUSE_REQUESTED
- SOURCE_QUIESCING
- SOURCE_QUIESCED
- EXPORTING
- PACKAGE_SEALED
- TARGET_INITIALIZING
- TARGET_STAGING
- TARGET_VALIDATING
- READY_TO_COMMIT
- COMMIT_REQUESTED
- OWNERSHIP_COMMITTED
- TARGET_ACTIVATING
- TARGET_ACTIVE
- SOURCE_FENCED
- VERIFYING
- COMPLETED
- ABORTING
- ABORTED
- RECONCILIATION_REQUIRED
- FAILED
- CANCELLED

State transitions must be guarded by explicit preconditions and recorded as events. Terminal status cannot be inferred from a timeout alone.

## 4. Migration package model

The migration package is the portable, versioned representation of the task state needed by the target architecture to continue correctly. It is not merely a prompt transcript or a raw checkpoint dump.

### 4.1 Package design principles

- immutable once sealed;
- schema-versioned and content-addressed;
- integrity protected;
- provenance preserving;
- explicit about omitted, unsupported, and unknown state;
- scoped to a logical execution and transition;
- safe to stage without granting execution authority;
- independent of a particular model/provider where possible;
- minimal enough to avoid unnecessary sensitive-data transfer;
- validated before target activation.

### 4.2 Candidate package sections

**A. Package envelope**
- package_id and schema_version;
- logical_execution_id and transition_id;
- source segment/architecture identity and version;
- target architecture identity/version;
- creation time and source event watermark;
- task/state/checkpoint versions;
- content digest and signature/reference;
- serialization and canonicalization format;
- encryption/key reference metadata where applicable;
- package completeness status.

**B. Task specification**
- canonical task definition reference;
- success criteria and acceptance conditions;
- constraints, prohibitions, and required capabilities;
- task descriptor version;
- remaining-work requirements and dependency graph;
- task-family metadata and provenance.

**C. Validated completed work**
- completed subtask identifiers;
- output artifacts and immutable references;
- validation results and validator versions;
- acceptance/rejection status;
- evidence and source provenance;
- dependencies and lineage;
- whether output is safe to reuse or must be revalidated.

**D. Pending and in-progress work**
- unfinished subtask identifiers;
- current status and owner;
- dependency readiness;
- partial results and confidence/validation status;
- retry and deadline metadata;
- work that must be restarted rather than resumed.

**E. Execution history**
- completed steps and operation identifiers;
- relevant execution events;
- failure/retry history;
- unresolved errors;
- branch/agent state where supported;
- progress estimates with method and confidence;
- policy decisions and transition history references.

**F. Context and evidence**
- relevant conversation/task context;
- retrieved evidence references and content hashes;
- tool outputs and provenance;
- compact summaries with source links;
- unresolved questions and assumptions;
- context truncation/omission manifest.

**G. Tool and external-effect state**
- tool operation IDs and status;
- pending/in-flight operations;
- idempotency keys;
- external-effect ledger references;
- confirmed, rejected, unknown, or reconciliation-required outcomes;
- permissions and scopes required by the target;
- side-effect policy and downstream guarantees.

**H. Resources and budgets**
- cumulative realized usage;
- remaining budget and deadline;
- reservations and reservation ownership;
- target resource requirements;
- per-segment accounting references;
- accounting watermark and reconciliation status.

**I. Ownership and integrity metadata**
- source ownership epoch;
- state version and checkpoint reference;
- source quiescence proof/reference;
- package digest;
- schema and compatibility metadata;
- validation results;
- transition idempotency key.

### 4.3 Required versus optional fields

Each field should have a schema-level requirement classification:
- REQUIRED: transition cannot proceed without it;
- CONDITIONAL: required when a specified task/operation condition applies;
- OPTIONAL: useful but not necessary;
- UNSUPPORTED: source cannot export it;
- UNKNOWN: status cannot be established.

Do not silently replace unsupported state with an empty value. Empty, absent, unknown, and not applicable have different meanings.

### 4.4 Canonicalization and integrity

Package sealing should use deterministic serialization:
1. validate schema and field statuses;
2. normalize representations and ordering;
3. compute canonical content bytes;
4. compute a cryptographic digest;
5. bind digest to package identity, schema version, source state version, and transition ID;
6. optionally sign using an approved signing authority;
7. store immutable package and metadata references.

A digest detects content change; it does not establish that the content is semantically correct or authorized. Signature verification establishes provenance only relative to trusted key management. Neither replaces semantic validation.

### 4.5 Confidentiality and minimization

Migration may cross provider, process, host, or trust boundaries. Before transfer:
- classify fields by sensitivity;
- remove secrets and credentials;
- use references or scoped tokens rather than copying credentials;
- enforce least-privilege target access;
- encrypt package transport and storage where required;
- record access and retention policy;
- avoid transferring unrelated user or task data;
- ensure trace records do not expose raw secrets or unnecessary sensitive content.

The target should receive only information necessary to continue the task under its approved permissions.

## 5. Source quiescence and export

The source must reach a state from which a coherent migration snapshot can be produced.

### 5.1 Pause request

A pause request is a control signal, not proof that execution stopped. The source must acknowledge the request and report its current lifecycle and operation inventory.

### 5.2 Quiescence requirements

Quiescence means:
- no new task operations are admitted;
- active operations are completed, safely cancelled, or explicitly classified as unresolved;
- writes to canonical task state are stopped or serialized;
- tool calls and external effects are accounted for;
- branch/agent activity is stopped at supported barriers;
- checkpoint/event watermarks are consistent;
- the source can prove which work is complete and which remains pending.

A source that cannot establish quiescence must not export a package represented as fully consistent.

### 5.3 In-flight operation classes

Each in-flight operation must be classified:
- COMPLETED_CONFIRMED;
- CANCELLED_CONFIRMED;
- RETRYABLE_NOT_STARTED;
- IN_PROGRESS_TRANSFER_UNSUPPORTED;
- OUTCOME_UNKNOWN;
- RECONCILIATION_REQUIRED.

The protocol must not infer that cancellation succeeded merely because a cancellation request timed out.

### 5.4 Export consistency

The export must bind:
- canonical task-state version;
- event-log sequence/watermark;
- ownership epoch;
- checkpoint identity;
- external-effect ledger watermark;
- resource accounting watermark.

If these sources cannot be aligned into one consistent cut, export must fail or explicitly produce a restricted package whose limitations are accepted by a separate policy. A partial package must never masquerade as a complete one.

## 6. Target staging and migration validation

The target is initialized in a non-owning state. It may load code, model configuration, schemas, and package data, but cannot perform task work or mutate canonical state until ownership activation.

### 6.1 Target staging

Staging includes:
- verify target implementation/version and trust boundary;
- verify package digest/signature;
- validate schema and compatibility adapters;
- load task and state data into isolated staging storage;
- reconstruct pending/completed work;
- validate evidence and artifact references;
- restore tool configuration without exposing credentials;
- register external-effect and idempotency state;
- calculate target resource requirements;
- produce a staged-state digest and readiness report.

### 6.2 Validation layers

**Structural validation**
- required fields and types;
- schema version;
- package identity and digest;
- valid references and serialization.

**Integrity validation**
- content hashes;
- checkpoint integrity;
- signature/provenance where used;
- consistency among package sections.

**Semantic validation**
- task identity and success criteria preserved;
- completed work remains correctly classified;
- dependencies and pending work are coherent;
- evidence provenance is preserved;
- uncertainty and unresolved failures are not erased;
- tool/effect statuses retain their meanings.

**Capability validation**
- target supports required task capabilities;
- target can handle remaining context and state;
- target supports required tool/API operations;
- target lifecycle and observability meet requirements;
- target can enforce permissions and external-effect policy.

**Operational validation**
- resource reservations are valid;
- target health/readiness passes;
- target can meet the remaining deadline and budget;
- no conflicting owner or active transition exists.

### 6.3 Compatibility adapters

A schema-compatible package is not necessarily semantically portable. Any adapter that transforms state between architecture representations must declare:
- source and target schema versions;
- transformation version;
- fields transformed, dropped, or approximated;
- semantic invariants preserved;
- unsupported fields;
- validation evidence and limitations.

Lossy transformation must be explicit and may make the target infeasible for some tasks.

### 6.4 Staged target restrictions

Before ownership commit, the target:
- cannot emit user-visible task results as authoritative;
- cannot mutate canonical execution state;
- cannot perform non-idempotent external effects;
- cannot claim ownership;
- cannot advance the logical execution's authoritative progress.

Readiness probes must be side-effect-free or use isolated test resources.

## 7. Ownership transfer and fencing

Ownership transfer is the commit point of the transition protocol. It must be enforced by an authority that can reject stale writers.

### 7.1 Ownership record

Candidate ownership record:
- logical_execution_id;
- owner architecture and instance;
- monotonic epoch/fencing token;
- state version;
- ownership status;
- lease/heartbeat metadata where applicable;
- transition ID;
- idempotency key;
- commit sequence and authority reference.

### 7.2 Compare-and-swap transfer

Given current owner epoch e, the transfer authority performs a conditional update:

    transfer(
        logical_execution_id,
        expected_owner = source,
        expected_epoch = e,
        target = staged_target,
        transition_id = id
    )

The operation succeeds only if the stored owner and epoch still match the expected source values and no conflicting transfer has committed. On success, the authority advances the epoch to e+1 and returns the new fencing token.

The precise storage/consensus mechanism is an implementation decision. A local in-memory flag is not sufficient for distributed ownership.

### 7.3 Fencing enforcement

Every canonical state mutation and effectful operation must validate the current fencing epoch or an equivalent authority-issued token. Merely telling the source to stop is insufficient.

If downstream tools cannot validate fencing:
- route effects through a fenced gateway or durable operation service;
- use idempotency keys and reconciliation where supported;
- constrain migration to operations with safe semantics;
- otherwise mark the transition infeasible.

### 7.4 Activation ordering

A safe conceptual order is:

1. Source is paused and quiescent.
2. Migration package is sealed and validated.
3. Target is staged and independently validated.
4. Ownership authority conditionally advances epoch to target.
5. Target receives and validates the new fencing token.
6. Target activates as the sole execution owner.
7. Source is fenced from further writes/effects.
8. Post-commit verification confirms target health and authoritative state.
9. Transition is marked complete only after required verification.

The ownership authority's committed record is the source of truth. A local activation acknowledgement is not itself proof of ownership.

### 7.5 Ambiguous commit

If the transfer request times out, the caller must query the ownership authority by transition ID/idempotency key. It must not blindly retry with a new transition identity.

Possible outcomes:
- source still owns epoch e: pre-commit path; retry or abort according to policy;
- target owns epoch e+1: post-commit path; reconcile activation and fencing;
- another owner/epoch is present: conflict; enter reconciliation;
- authority cannot establish status: RECONCILIATION_REQUIRED; do not permit either party to assume ownership.

## 8. Failure handling by transition boundary

Failure behavior depends on whether ownership has committed.

### 8.1 Before ownership commit

Examples:
- source cannot quiesce;
- package export fails;
- integrity/semantic validation fails;
- target initialization or staging fails;
- resources become unavailable;
- safety authorization expires;
- source ownership epoch changes.

Permitted handling:
- abort target staging;
- retain source ownership if still valid;
- resume source only after confirming its state and effect inventory;
- record discarded staging resources;
- reconcile any operations whose outcomes are uncertain.

Do not resume the source if it has lost ownership or if external effects remain unsafe.

### 8.2 During ownership commit

A timeout or network failure around the compare-and-swap is an ambiguous outcome. Query the authority and reconcile by transition identity. Never infer commit status from the requester's local state.

### 8.3 After ownership commit

Examples:
- target activation fails;
- target cannot validate its fencing token;
- source has not acknowledged fencing;
- target health check fails;
- post-commit state verification detects mismatch.

The source must not simply resume under its old epoch. Recovery options include:
- retry target activation under the committed epoch;
- repair target state while retaining target ownership but keeping execution paused;
- perform a new, higher-epoch transfer to a validated recovery owner;
- enter controlled reconciliation or human intervention.

Any reverse transfer is a new ownership transition with a strictly higher epoch. Never decrement or reuse an epoch.

### 8.4 Failure matrix

| Failure point | Ownership status | Required behavior |
|---|---|---|
| Plan validation | Source owns | Reject plan; no transition |
| Pause/quiescence | Source owns | Abort or safely resume source |
| Export/seal | Source owns | Preserve source; discard invalid package |
| Target staging | Source owns | Clean staging; source remains owner |
| Pre-commit validation | Source owns | Reject target; source may resume after checks |
| Commit request timeout | Unknown until queried | Reconcile authority; neither side assumes |
| Commit confirmed, activation fails | Target owns | Keep task paused; repair or higher-epoch transfer |
| Source fencing uncertain | Target may own | Enforce fencing at authority/effect boundary; reconcile |
| Post-commit verification fails | Target owns unless authority says otherwise | Do not resume source; repair/reconcile |
| Final trace write fails | Ownership already determined | Preserve durable transition record; retry trace closure |

## 9. Rollback, compensation, and external effects

Rollback of execution state is not equivalent to reversing real-world effects.

### 9.1 Distinct concepts

- **State rollback:** restore an earlier internal state version where permitted.
- **Architecture reverse transfer:** move ownership to a previous or recovery architecture using a new epoch.
- **Compensation:** perform a new external operation intended to offset a prior effect.
- **Reconciliation:** determine the actual status of an ambiguous operation.
- **Retry:** issue an operation again under defined idempotency semantics.

These must be separately typed and traced.

### 9.2 External-effect ledger

For every effectful operation, track:
- operation ID and logical task;
- tool/service and operation type;
- request identity or safe digest;
- idempotency key;
- dispatch time and caller;
- fencing/ownership epoch;
- status: NOT_STARTED, DISPATCHED, CONFIRMED, REJECTED, UNKNOWN, COMPENSATION_PENDING, COMPENSATED;
- downstream receipt/reference;
- retry and reconciliation history;
- compensation semantics if available.

Sensitive request bodies and credentials should not be copied into general migration traces.

### 9.3 Exactly-once limitations

A client-side retry cannot guarantee exactly-once behavior if the downstream service does not provide suitable idempotency or transaction semantics. If an operation outcome is unknown, the system must reconcile before retrying when duplicate effects would be harmful.

For services without idempotency or queryable operation status, the task may require human review or a no-retry policy.

### 9.4 Side-effect policy

Each task/operation should define whether effects are:
- retained across architecture transfer;
- safely retried with idempotency;
- compensatable;
- queryable/reconcilable;
- prohibited during transition;
- unsupported for migration.

A policy to “reset side effects” must never mean deleting the ledger or pretending external reality has reverted.

## 10. Resource reservations and transition accounting

Transition planning must reserve capacity for both the transition and the target's remaining execution.

### 10.1 Cost components

Record:
- source quiescence and export cost;
- package serialization, storage, and transfer cost;
- target initialization and staging cost;
- validation cost;
- ownership coordination cost;
- activation and health-check cost;
- abandoned/repeated work;
- external-effect reconciliation/compensation;
- failed transition and retry cost;
- monitoring and trace overhead.

### 10.2 Reservation lifecycle

Distinguish:
- estimate;
- requested reservation;
- confirmed reservation;
- consumed resource;
- released reservation;
- reservation expiry;
- reconciliation adjustment.

A source reservation must not be released before source activity is safely stopped/fenced. A target reservation must cover staging and, where needed, initial post-activation work.

### 10.3 Budget failure

If the transition cannot be funded within the remaining budget, the policy must not bypass the budget guard. It may continue under the source if feasible, choose a cheaper validated action, reduce scope, or abstain.

## 11. Observability and transition trace

Transition trace must connect the policy decision to authoritative ownership and actual execution.

Candidate TransitionTrace:
- transition and decision IDs;
- logical execution and segment IDs;
- source/target architecture and implementation versions;
- plan and protocol versions;
- precondition results;
- source pause/quiescence events;
- checkpoint and package identities/digests;
- package completeness and validation reports;
- target staging/readiness report;
- ownership authority request and committed result;
- old/new ownership epochs;
- target activation and source fencing acknowledgements;
- external-effect reconciliation events;
- resource reservations and realized cost;
- failure/abort/reconciliation actions;
- post-commit verification;
- final transition status and unresolved issues.

Events should be append-only or corrected through explicit linked correction records. Wall-clock timestamps alone are insufficient for ordering; preserve event sequence and causal references.

### 11.1 Transition timing

Measure separately:
- trigger-to-plan latency;
- plan validation time;
- source pause/quiescence time;
- export/sealing time;
- package transfer time;
- target staging/validation time;
- ownership commit latency;
- activation time;
- verification time;
- total task unavailability interval;
- end-to-end transition duration.

This permits identifying whether transition overhead comes from state export, target readiness, coordination, or ownership protocol.

## 12. Evaluation design

### 12.1 Transition-level outcomes

- transition completion rate;
- pre-commit abort rate;
- ambiguous-commit rate and resolution time;
- post-commit activation failure rate;
- state validation failure rate;
- source/target fencing violations;
- lost, duplicated, or re-executed work;
- external-effect ambiguity/duplication;
- transition duration and task pause interval;
- migration package size and transfer cost;
- realized transition resource cost;
- recovery and reconciliation burden.

### 12.2 Task-level outcomes

- task success and quality after transition;
- total cost including transition overhead;
- end-to-end latency;
- time to resume useful work;
- task completion probability after switch;
- cost per successful task;
- rate of unresolved tasks and human escalations.

### 12.3 Comparators and experimental discipline

Compare:
- uninterrupted execution where feasible;
- transition under controlled state sizes and operation types;
- supported architecture pairs and migration capabilities;
- transition with and without selected optional package components only when safe and scientifically justified;
- failure-injected transitions at each lifecycle boundary.

Do not infer the causal benefit of runtime architecture switching solely from a successful migration test. Transition correctness and adaptive-policy effectiveness are separate outcomes.

### 12.4 Safety-critical acceptance criteria

Before any confirmatory adaptive-policy experiment, require evidence for:
- single-owner invariant;
- monotonic fencing;
- package integrity and semantic validation;
- no target execution before commit;
- safe source behavior before and after commit;
- ambiguous-commit reconciliation;
- external-effect accounting;
- budget enforcement;
- trace completeness.

Thresholds and acceptable residual risk must be approved and predeclared. This phase does not assign numeric acceptance values.

## 13. Contract tests and failure injection

| Test area | Scenario | Expected behavior |
|---|---|---|
| Authorization | Expired policy/safety authorization | Reject plan |
| Source ownership | Source epoch changed | Reject stale plan |
| Concurrency | Competing transition exists | Serialize or reject |
| Quiescence | Source reports pause but operation remains active | Do not seal complete package |
| Cancellation | Cancellation request times out | Mark operation unresolved |
| Export consistency | State/event/effect watermarks conflict | Reject or mark restricted package |
| Package integrity | Digest mismatch | Reject package |
| Package schema | Unsupported schema version | Reject or require validated adapter |
| Semantic validation | Completed work loses provenance | Reject target staging |
| Capability | Target lacks required lifecycle support | Mark infeasible |
| Staging | Target attempts task work before commit | Enforce denial |
| Ownership | Compare-and-swap expected epoch stale | Commit rejected |
| Fencing | Source writes using old epoch | Reject write/effect |
| Ambiguous commit | Transfer call times out | Query authority by transition ID |
| Activation | Target activation fails after commit | Keep source fenced; reconcile |
| Reverse transfer | Recovery tries to reuse old epoch | Reject; require higher epoch |
| Side effects | Non-idempotent outcome unknown | Reconcile; do not blind retry |
| Budget | Target reservation denied | Abort before commit |
| Reservation | Source capacity released before fencing | Contract violation |
| Trace | Commit event missing from trace | Transition not considered auditable/complete |
| Retry | Duplicate transition request | Idempotent result; no duplicate ownership transfer |
| Security | Package includes credentials | Reject or sanitize before sealing |
| Partial package | Unsupported fields hidden as empty | Validation failure |
| Shutdown | Source shutdown before ownership status known | Prohibit unsafe shutdown/resume sequence |

Failure injection should cover process crashes, network partitions, duplicate messages, delayed acknowledgements, stale leases, storage unavailability, corrupted packages, target incompatibility, quota exhaustion, and failures at every point around the ownership commit.

## 14. Implementation sequence and dependencies

Implementation requires explicit approval. Proposed order:

1. Migration package schema and explicit field-status semantics.
2. Package canonicalization, digest, and immutable storage contract.
3. Source pause/quiescence and in-flight operation inventory.
4. Export consistency checks across state, event, effect, and resource watermarks.
5. Target staging interface with non-owner restrictions.
6. Structural, integrity, semantic, capability, and operational validators.
7. Durable ownership authority and monotonic fencing token contract.
8. Two-phase transition coordinator with idempotency and commit reconciliation.
9. Target activation and source fencing integration.
10. External-effect ledger and reconciliation interface.
11. Transition tracing and resource accounting.
12. Failure-injection test suite.
13. Shadow/simulation validation, followed by separately approved controlled execution.

Do not implement a distributed ownership protocol as a local boolean or assume a lease alone prevents stale writes. The storage and downstream effect boundaries must enforce fencing.

## 15. Open research and engineering decisions

1. Which state elements are canonical and mandatory for each architecture pair?
2. Which state is portable across architecture families versus implementation-specific?
3. What is the authoritative ownership service and its consistency model?
4. Can every canonical state store and effectful tool enforce fencing?
5. What quiescence guarantee can each architecture implementation provide?
6. How are long-running or non-cancellable tool operations handled?
7. Which package fields are mandatory for each task family?
8. How are schema evolution and lossy compatibility transformations validated?
9. Which cryptographic signing and key-management model is appropriate?
10. What is the maximum acceptable task pause interval?
11. How should target activation be retried after ownership commit?
12. Which post-commit failures require higher-epoch reverse transfer versus human reconciliation?
13. Which downstream systems provide idempotency or queryable operation status?
14. How should package confidentiality and retention differ across trust boundaries?
15. What minimum failure-injection coverage is required before controlled migration experiments?

These decisions require repository and deployment-specific investigation before implementation. No claim is made that all current architecture adapters support these guarantees.

## 16. Protected boundaries and research integrity

- Design specification only; no source code, tests, pilots, or experiments are authorized by this phase.
- Preserve Runtime Architecture Switching as the primary research question.
- Keep initial architecture selection and runtime action selection separate from transition execution.
- Keep architecture migration distinct from model/provider reconfiguration unless a validated JointSwitch is explicitly used.
- Keep recovery and external-effect compensation separately typed.
- Keep the fixed FourConditionRunner and C1/C2 causal study separate from adaptive RAS.
- Do not modify or overwrite the existing OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- If local Ollama support is later approved, use separate provider-specific files and tests with shared provider-agnostic interfaces.
- Preserve untracked files and unrelated research work.
- A migration package is not ownership; staging is not activation; a request timeout is not proof of abort.
- The ownership authority and downstream enforcement points, not local process assumptions, establish the single-owner guarantee.
- Do not claim exactly-once external effects without downstream guarantees and validation.
- No transition reliability claim is valid without implementation evidence and failure-injection evaluation.

## 17. Phase conclusion

Phase 78H defines a complete conceptual protocol for safe architecture switching: transition planning, migration-package construction, source quiescence, target staging, multi-layer validation, monotonic ownership transfer, fencing, activation, post-commit verification, and failure reconciliation.

The key safety boundary is the ownership commit. Before commit, the source remains the owner and the target is a non-owning staged candidate. After commit, the target is the only eligible owner and the source must remain fenced. Ambiguous outcomes require authority-based reconciliation rather than assumptions or blind retries.

This transition protocol is a necessary execution foundation for adaptive RAS, but transition correctness alone does not prove that switching improves task outcomes. That claim requires separate policy-level evaluation against strong fixed and task-start baselines.

**Phase status:** Design specification complete. No source code, tests, pilots, or experiments are claimed.

**Next:** Phase 78I — Runtime Orchestrator Integration, Control-Loop Semantics, and End-to-End RAS Execution.
