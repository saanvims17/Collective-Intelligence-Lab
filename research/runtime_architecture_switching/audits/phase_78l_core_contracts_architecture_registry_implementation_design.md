# Phase 78L — RAS Core Contracts and Architecture Registry: Detailed Implementation Design

**Status:** Design-only specification; no source implementation, tests, or experiments authorized  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch inspected:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78A–78K  
**Scope:** M1 core contracts and M2 architecture registry/capability declarations  
**Audit mode:** Read-only remote inspection before drafting this design

## 1. Purpose and research alignment

Phase 78K concluded that the repository contains useful execution and experiment primitives but not the adaptive RAS control plane. This phase turns the first two development milestones into an implementation-level design: the contracts that define the boundary between orchestration and execution, and the registry that describes which architectures can safely perform which tasks.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

The design is deliberately limited to:
- **M1:** provider- and architecture-neutral core contracts;
- **M2:** architecture descriptors, capability declarations, registry behavior, and feasibility results.

It does not design the complete monitoring, policy, safety, migration, or orchestrator implementations. Those later layers consume the contracts specified here.

### 1.1 Why contracts precede policy

A runtime policy cannot make meaningful decisions if the meaning of an architecture, task requirement, execution event, state snapshot, or action varies across adapters. Without stable contracts, the orchestrator risks comparing incompatible capabilities, treating missing evidence as a negative result, confusing an architecture instance with a logical execution, and dispatching transitions against stale state.

The contracts therefore establish:
1. stable identity and versioning;
2. explicit capability and limitation declarations;
3. immutable observable state boundaries;
4. separation of proposal, authorization, and execution;
5. typed unknown, unsupported, and infeasible outcomes;
6. traceable provenance and resource accounting;
7. provider neutrality.

### 1.2 Non-goals

This phase does not:
- edit or implement Python files;
- add architecture adapters;
- change the existing synchronous `StepExecutor` or `StepExecution`;
- alter C1 execution or checkpoint schemas;
- convert `FourConditionRunner` into a RAS runtime;
- add or modify OpenAI-specific executors, aggregators, or frozen pilot configuration;
- implement ownership epochs, fencing, or migration;
- select thresholds or claim validated capability scores;
- train a learned policy;
- run tests, mock calls, API calls, pilots, or experiments;
- claim literature novelty.

The proposed Python signatures and data models are design contracts, not executable code or evidence that the files already exist.

## 2. Fresh branch inspection and compatibility baseline

### 2.1 Branch and repository

- Repository: `saanvims17/Collective-Intelligence-Lab`
- Branch: `research/race-v2-stochastic-simulator`
- Research root: `research/runtime_architecture_switching/`
- Inspection method: read-only fetch of exact remote paths.

The following current branch files were re-fetched before drafting:
- `research/runtime_architecture_switching/audits/phase_78k_ras_prototype_readiness_implementation_plan.md`
- `research/runtime_architecture_switching/src/agent/c1.py`
- `research/runtime_architecture_switching/src/checkpoint/schema.py`
- `research/runtime_architecture_switching/src/README.md`

The exact proposed paths below were checked and not found at inspection time:
- `research/runtime_architecture_switching/src/ras/contracts/__init__.py`
- `research/runtime_architecture_switching/src/ras/registry/__init__.py`
- this Phase 78L design file.

A 404 for a proposed path establishes only that the exact path was absent on the inspected ref; it does not prove there is no similarly named code elsewhere.

### 2.2 Verified compatibility facts

**Existing synchronous step boundary.** The inspected `src/agent/c1.py` defines:
- frozen `StepExecution` with `ExecutionState`, input/output token counts, and optional request metrics;
- synchronous `StepExecutor.__call__(task, previous_state, step_number) -> StepExecution`;
- `C1Agent` methods for checkpoint capture, persistence, and fixed-step execution.

The existing interface is provider-agnostic at the step boundary. Its synchronous semantics and current callers must remain unchanged. A future RAS adapter may wrap it; it must not silently replace it with an async protocol.

**Existing checkpoint schema.** The inspected `src/checkpoint/schema.py` defines frozen Pydantic models for `Evidence`, `TaskData`, `ExecutionState`, request metrics/attempts, `CheckpointMetadata`, and `Checkpoint`. It intentionally stores observable artifacts and excludes hidden chain-of-thought. The task currently carries a question, evidence, and success criteria. This is a useful input representation but not the complete RAS task-requirement or migration schema.

**Source README constraint.** The inspected `src/README.md` says implementation is intentionally deferred and that planned modules remain subject to design approval. Phase 78L is a design artifact only; it does not override that constraint or authorize source implementation.

### 2.3 Compatibility rule

All RAS contracts are additive and live in a separate `ras` package. They may refer to existing C1/checkpoint concepts through explicit adapters at a later phase, but the core contracts must not import or mutate the existing `agent`, `checkpoint`, `budget`, OpenAI-specific, or fixed-runner implementations.

## 3. Architectural boundary and dependency rules

### 3.1 Proposed package layout

The following is a proposed future layout, not a statement that these files currently exist:

```text
research/runtime_architecture_switching/src/ras/
  __init__.py
  contracts/
    __init__.py
    identifiers.py
    enums.py
    task.py
    architecture.py
    execution.py
    observation.py
    state.py
    action.py
    feasibility.py
    errors.py
    serialization.py
  registry/
    __init__.py
    descriptor.py
    capability.py
    registry.py
    resolver.py
    validation.py
```

This phase specifies the contract and registry boundary only. Monitoring, policy, safety, transition, orchestration, tracing, and evaluation packages remain later milestones.

### 3.2 Dependency direction

The allowed dependency direction is:

```text
contracts  <--- registry
    ^              ^
    |              |
    +---- adapters / later RAS services
```

More precisely:
- `contracts` imports only the Python standard library and the chosen validation/serialization dependency, if approved.
- `registry` may import `contracts`.
- `contracts` must not import `registry`.
- neither package imports provider SDKs, model clients, OpenAI-specific code, benchmark adapters, database implementations, or the fixed experiment runner.
- architecture adapters may implement the contracts, but contracts must not know concrete adapter classes.
- the policy may consume registry query results later, but the registry must not make policy decisions or execute architectures.

### 3.3 Pure metadata boundary

The registry is descriptive and declarative. It may:
- register immutable descriptors;
- validate descriptor structure;
- resolve an architecture ID and version;
- compare declared requirements and capabilities;
- report feasibility and reasons;
- return an immutable registry snapshot.

It must not:
- instantiate an LLM client;
- allocate workers;
- start, pause, or cancel execution;
- import/export runtime state;
- authorize an action;
- estimate empirical success probability without a separately validated model;
- silently fall back to a different architecture.

## 4. Contract design principles

1. **Immutable by default.** Contracts represent observations, requests, and decisions that must be reproducible. Use frozen dataclasses or frozen validated models.
2. **Explicit versioning.** Every persisted or exchanged contract has a schema version; incompatible versions fail closed.
3. **Stable identifiers.** Distinguish task, logical execution, architecture, architecture version, architecture instance, execution segment, event, observation, action proposal, and transition.
4. **No overloaded nulls.** Missing, unknown, unsupported, not applicable, and explicitly empty are distinct states.
5. **Provenance first.** Measured facts, derived metrics, estimates, and declarations are distinguishable.
6. **No hidden reasoning.** Contracts contain task inputs, observable execution artifacts, evidence references, summaries, and measurable outcomes—not hidden chain-of-thought.
7. **No provider types.** Core contracts use provider-neutral IDs and resource units.
8. **No implicit side effects.** A contract describes intent or evidence; execution is a separate capability.
9. **Deterministic serialization.** Canonical representation must be specified before hashing or signing.
10. **Fail closed on ambiguity.** Unknown capability is not treated as support; unknown state is not treated as safe.

## 5. Identity and version contracts

### 5.1 Identifier taxonomy

The implementation should use distinct opaque identifier types, even if their first representation is a validated string:

| Identifier | Scope | Stability |
|---|---|---|
| `TaskId` | User/task objective | Stable for the logical task |
| `LogicalExecutionId` | One attempt to fulfil a task | Stable across architecture switches |
| `ArchitectureId` | Architecture family/type | Stable registry key |
| `ArchitectureVersion` | Version of architecture behavior/contract | Immutable once published |
| `ArchitectureInstanceId` | One concrete runtime instance | Unique per instance |
| `ExecutionSegmentId` | One architecture-owned segment of a logical execution | New ID after each architecture transfer |
| `EventId` | One immutable event | Globally unique within the deployment namespace |
| `ObservationId` | One observation record | Unique and deduplicable |
| `ActionProposalId` | One policy proposal | Unique per proposal |
| `TransitionId` | One attempted transition | Stable across retries/reconciliation |
| `RegistrySnapshotId` | One immutable registry view | Stable for replay |
| `PolicyVersion` | Policy implementation/configuration version | Immutable per published version |

Do not reuse `TaskId` as an execution ID or an architecture ID as an instance ID.

### 5.2 Identifier validation

Candidate requirements:
- non-empty;
- bounded length;
- canonical character policy;
- no whitespace-only values;
- stable string serialization;
- no dependence on display names;
- no reuse after deletion;
- generated IDs should be opaque and non-semantic.

Human-readable labels are separate optional metadata and are never primary keys.

### 5.3 Schema and compatibility versions

At minimum, define:
- `schema_name`;
- `schema_version`;
- `producer_name`;
- `producer_version`;
- optional `minimum_reader_version`;
- `created_at` in UTC;
- optional `correlation_id`.

A major schema version change is incompatible unless a reviewed migration exists. Minor versions may add optional fields only if old readers can safely ignore them. Patch versions must not change semantics.

Architecture version and contract schema version are separate: an architecture implementation may change while continuing to emit the same contract schema.

## 6. Core contract catalogue

### 6.1 Task requirements

Proposed contract: `TaskRequirements`.

Candidate fields:

| Field | Type / meaning | Required |
|---|---|---|
| `task_id` | Task identity | Yes |
| `objective` | Concise objective statement | Yes |
| `success_criteria` | Tuple of independently checkable criteria | Yes |
| `input_modalities` | Declared input kinds | Yes |
| `output_modalities` | Required output kinds | Yes |
| `required_capabilities` | Capability requirements with constraints | Yes |
| `prohibited_capabilities` | Capabilities/actions that must not be used | Yes |
| `tool_requirements` | Required tool classes, not provider clients | Optional |
| `state_constraints` | State retention, export, or privacy requirements | Optional |
| `side_effect_policy` | Allowed external-effect classes | Yes, default deny |
| `resource_limits` | Budget, latency, concurrency, context ceilings | Optional |
| `deadline` | Absolute deadline or duration | Optional |
| `risk_class` | Declared task risk category | Optional |
| `metadata` | Non-authoritative labels | Optional |

Requirements should be typed rather than free-form strings wherever they affect feasibility. Each requirement should carry:
- a stable capability key;
- a constraint operator (e.g. required, forbidden, minimum, maximum, one-of);
- a typed value;
- criticality (hard or soft);
- provenance (user, benchmark, derived, system policy);
- optional verification method.

The task contract describes what must be achieved, not which architecture should execute it.

### 6.2 Capability requirement

Proposed value object: `CapabilityRequirement`.

Candidate fields:
- `capability_key`;
- `constraint`;
- `expected_value`;
- `criticality`;
- `source`;
- `verification`.

Examples of capability keys (illustrative, not claims about available implementations):
- `execution.sequential_steps`;
- `execution.parallel_branches`;
- `coordination.hierarchical`;
- `coordination.role_specialization`;
- `state.export`;
- `state.import`;
- `state.pause_at_boundary`;
- `tools.read_only`;
- `tools.external_write`;
- `input.text`;
- `input.image`;
- `output.structured`;
- `resource.max_concurrency`.

Capability keys require a controlled namespace and documented semantics. Two adapters must not declare the same key with incompatible meanings.

### 6.3 Architecture descriptor

Proposed contract: `ArchitectureDescriptor`.

Candidate fields:

| Field | Description |
|---|---|
| `architecture_id` | Stable architecture family identifier |
| `architecture_version` | Immutable behavior/version identifier |
| `display_name` | Human-readable name |
| `description` | Short architecture summary |
| `capabilities` | Immutable tuple/map of capability declarations |
| `limitations` | Explicit unsupported/conditional behavior |
| `input_contracts` | Supported input schema/media classes |
| `output_contracts` | Supported output schema/media classes |
| `execution_modes` | Supported execution/lifecycle modes |
| `state_transfer_profile` | Export/import/pause declarations |
| `side_effect_profile` | Allowed effect classes and guarantees |
| `resource_profile` | Declared resource constraints/ranges |
| `operational_constraints` | Concurrency, timeout, locality, dependency limits |
| `adapter_contract_version` | Version of the adapter interface |
| `descriptor_schema_version` | Descriptor schema version |
| `status` | Experimental, enabled, deprecated, disabled |
| `provenance` | Source and validation status of declarations |

A descriptor must not contain secrets, API keys, mutable client objects, live worker handles, or user data.

### 6.4 Capability declaration

Proposed value object: `CapabilityDeclaration`.

Each declaration should specify:
- capability key;
- support state;
- scope (architecture, instance, task class, or environment);
- optional typed parameters/limits;
- evidence class;
- evidence reference/version;
- validity interval or expiry;
- known caveats.

Support state must be one of:
- `SUPPORTED`;
- `UNSUPPORTED`;
- `CONDITIONAL`;
- `UNKNOWN`.

Do not represent unknown support as `False`. A missing declaration is also unknown, not unsupported.

Evidence class should distinguish:
- `DECLARED`: asserted by the adapter owner;
- `CONTRACT_TESTED`: contract test evidence exists;
- `EMPIRICALLY_VALIDATED`: validation evidence exists for a stated scope;
- `EXPIRED`: prior evidence is no longer current;
- `DISPUTED`: conflicting evidence exists.

An architecture declaration is not an empirical performance guarantee. In particular, capability support does not imply a probability of task success.

### 6.5 Execution request

Proposed contract: `ExecutionRequest`.

Candidate fields:
- `task_requirements`;
- `logical_execution_id`;
- `execution_segment_id`;
- `architecture_id` and exact `architecture_version`;
- `input_state_ref` or immutable state snapshot;
- `deadline`;
- `resource_budget`;
- `side_effect_policy`;
- `idempotency_key`;
- `correlation_id`.

The request should contain only the state required for execution. It must not contain an authorization token that the policy can fabricate. Ownership/fencing authority belongs to the later safety/transition boundary.

### 6.6 Execution handle and lifecycle result

Proposed contracts:
- `ExecutionHandle`: opaque reference to a concrete execution instance;
- `ExecutionStatus`: `CREATED`, `INITIALIZING`, `READY`, `ACTIVE`, `PAUSE_REQUESTED`, `QUIESCING`, `PAUSED`, `COMPLETED`, `FAILED`, `CANCELLED`, `UNKNOWN`;
- `ExecutionResult`: terminal or yielded result with observable state and usage;
- `ExecutionEvent`: immutable lifecycle event.

An execution handle is not serializable as a migration package and must not be assumed portable across processes.

Every event should include:
- event and correlation IDs;
- task, logical execution, segment, architecture, and instance IDs;
- producer sequence;
- event type;
- UTC timestamp;
- optional monotonic elapsed time within producer scope;
- schema version;
- payload reference or typed payload;
- provenance and integrity metadata.

The event model must not use wall-clock timestamps as the sole ordering authority.

### 6.7 Runtime observation

Proposed contract: `RuntimeObservation`.

Fields:
- observation ID;
- task/execution/segment/architecture/instance identity;
- source and producer;
- source sequence and observed-at time;
- measurement key and typed value;
- epistemic class: `MEASURED`, `DERIVED`, `ESTIMATED`, `DECLARED`, `UNKNOWN`;
- quality/status: `VALID`, `STALE`, `MISSING`, `CONFLICTED`, `INVALID`;
- provenance/evidence reference;
- optional confidence or interval with explicit semantics;
- schema version.

A confidence field must never be assumed calibrated merely because it is numeric. Calibration metadata belongs to the estimator/model that produced it.

### 6.8 Immutable RAS state snapshot

Proposed contract: `RASStateSnapshot`.

The state composes the domains established in Phase 78D:

[
S_t=(T_t,O_t,A_t,W_t,X_t,R_t,V_t)
]

where:
- (T_t): task and requirement state;
- (O_t): observations and monitor outputs;
- (A_t): architecture/segment state;
- (W_t): ownership state;
- (X_t): external-effect state;
- (R_t): resource accounting;
- (V_t): version and watermark metadata.

Candidate snapshot metadata:
- logical execution ID;
- snapshot ID and monotonic snapshot version;
- task version;
- architecture segment version;
- event and observation watermarks;
- ownership epoch, if available;
- checkpoint reference/version;
- registry snapshot ID;
- policy version used for a decision;
- creation time;
- consistency status.

Consistency status should be explicit: `CONSISTENT`, `PARTIAL`, `STALE`, `CONFLICTED`, or `UNKNOWN`. A policy that requires a consistent snapshot must abstain if that condition is not met.

This contract does not implement the state builder or assert that the current checkpoint schema already contains these fields.

### 6.9 RAS action and proposal

Proposed contracts:
- `RASActionType`;
- `RASAction`;
- `ActionProposal`.

Action types:
- `CONTINUE`;
- `RECOVER`;
- `ARCHITECTURE_SWITCH`;
- `MODEL_SWITCH`;
- `JOINT_SWITCH`;
- `ABSTAIN`.

An action proposal should contain:
- proposal ID;
- action type and typed parameters;
- target architecture/model version when relevant;
- source state snapshot ID/version;
- candidate feasibility reference;
- estimated outcome/cost/risk summary;
- uncertainty and estimator provenance;
- policy ID/version;
- creation and expiry times;
- rationale as concise observable features, not hidden reasoning.

A proposal is not authorization and is not executable by itself.

### 6.10 Feasibility result

Proposed contract: `FeasibilityResult`.

Status:
- `FEASIBLE`;
- `INFEASIBLE`;
- `UNKNOWN`;
- `EXPIRED`;
- `NOT_EVALUATED`.

Fields:
- candidate architecture ID/version or action ID;
- task requirements version;
- registry snapshot ID;
- status;
- hard-constraint checks;
- soft capability matches;
- unmet requirements;
- unknown requirements;
- reasons and provenance;
- evaluator version;
- evaluated-at time.

Feasibility is not utility. A feasible architecture can still be a poor choice because of cost, latency, or predicted quality.

### 6.11 Safety decision

Proposed contract: `SafetyDecision`.

Status:
- `AUTHORIZED`;
- `REJECTED`;
- `DEFERRED`.

Fields:
- proposal ID;
- exact state snapshot/version;
- decision and reason codes;
- checks performed;
- authorizer identity/version;
- validity deadline;
- required preconditions.

The safety gate must be a distinct component in later implementation. The policy must not create or forge a safety decision.

### 6.12 Migration package placeholder

The contract catalogue reserves a separate `MigrationPackageRef`/versioned package boundary, but the complete package schema and semantics remain in Phase 78H and the later M9 implementation design. Do not treat `RASStateSnapshot` or the existing checkpoint as a complete migration package.

## 7. Error and uncertainty semantics

### 7.1 Typed error families

Candidate error taxonomy:
- `ContractValidationError`;
- `UnsupportedSchemaVersionError`;
- `UnknownArchitectureError`;
- `ArchitectureVersionUnavailableError`;
- `DuplicateArchitectureRegistrationError`;
- `CapabilityDeclarationConflictError`;
- `RequirementEvaluationError`;
- `StaleRegistrySnapshotError`;
- `StaleStateSnapshotError`;
- `IncompatibleArchitectureError`;
- `ExecutionAdapterError`.

Errors should include a stable machine-readable code, safe message, retryability classification, and correlation identifiers. They must not expose secrets or provider response payloads.

### 7.2 Unknown is a first-class outcome

The implementation must preserve distinctions among:
- no declaration supplied;
- explicitly unsupported;
- conditional support with unmet condition;
- stale evidence;
- conflicting evidence;
- evaluator not run;
- evaluator failed.

Unknown must never silently become supported or unsupported. If a hard task requirement is unknown for a candidate, feasibility is `UNKNOWN`, not `FEASIBLE`.

### 7.3 Validation versus runtime failure

Contract validation errors indicate malformed or incompatible data. Runtime execution failures indicate an adapter or environment problem. Capability mismatch indicates that the architecture cannot satisfy the declared task requirement. These categories must not be collapsed into a generic exception because they imply different recovery and policy behavior.

## 8. Architecture capability vocabulary

### 8.1 Capability dimensions

The initial controlled vocabulary should cover:

1. **Execution topology:** sequential, parallel branches, hierarchical delegation, role specialization.
2. **Coordination:** shared context, independent branches, supervisor/worker, centralized aggregation, voting/consensus if actually implemented.
3. **State:** observable-state export/import, pause boundary, resumability, checkpoint support, context-size constraints.
4. **Input/output:** supported modalities, structured output, schema-constrained output, maximum payload constraints.
5. **Tools and effects:** read-only tools, reversible writes, irreversible writes, human approval requirements.
6. **Reliability controls:** timeout behavior, retry semantics, cancellation semantics, idempotency support, branch isolation.
7. **Resource envelope:** concurrency ceiling, context window class, call limits, estimated/observed cost dimensions.
8. **Deployment:** local/remote, process isolation, network requirements, data residency constraints.

Only capability keys needed by the first supported task classes should be implemented initially. Avoid a large speculative ontology.

### 8.2 Capability declaration examples

Illustrative declarations, not assertions about existing adapters:

| Capability | Declaration | Interpretation |
|---|---|---|
| `execution.sequential_steps` | SUPPORTED | Adapter supports one step at a time |
| `execution.parallel_branches` | UNKNOWN | No validated declaration yet |
| `state.export` | CONDITIONAL | Export supported only at defined safe boundaries |
| `state.import` | UNSUPPORTED | Adapter cannot restore foreign state |
| `tools.external_write` | UNSUPPORTED | External writes prohibited |
| `resource.max_concurrency` | SUPPORTED, value=1 | One concurrent execution per instance |

A capability may be supported at architecture-family level but constrained at instance or environment level. The feasibility resolver must evaluate the most restrictive applicable declaration.

## 9. Architecture registry design

### 9.1 Registry responsibilities

The registry stores immutable architecture descriptors and supports:
- register a new architecture/version;
- retrieve exact architecture ID/version;
- list enabled versions;
- deprecate or disable a version without deleting historical identity;
- validate descriptor completeness and capability-key semantics;
- produce immutable snapshots;
- resolve a task against a specific snapshot;
- explain why a candidate is feasible, infeasible, or unknown.

### 9.2 Registry API shape

Candidate interface, expressed as a design signature:

```python
class ArchitectureRegistry(Protocol):
    def register(
        self, descriptor: ArchitectureDescriptor
    ) -> RegistrySnapshot: ...

    def get(
        self, architecture_id: ArchitectureId,
        version: ArchitectureVersion,
        *, snapshot_id: RegistrySnapshotId | None = None,
    ) -> ArchitectureDescriptor: ...

    def list_enabled(
        self, *, snapshot_id: RegistrySnapshotId | None = None
    ) -> tuple[ArchitectureDescriptor, ...]: ...

    def snapshot(self) -> RegistrySnapshot: ...

    def evaluate(
        self, requirements: TaskRequirements,
        *, snapshot_id: RegistrySnapshotId,
    ) -> tuple[FeasibilityResult, ...]: ...
```

The interface is intentionally synchronous and metadata-only at this stage. Whether the implementation later uses an in-memory registry or durable storage is an open engineering choice. The interface must not expose a method such as `start()`, `execute()`, or `activate()`.

### 9.3 Registration rules

Registration should:
1. validate schema and version;
2. validate architecture ID/version uniqueness;
3. validate every capability key against the controlled vocabulary;
4. validate parameter types and bounds;
5. reject contradictory declarations within the same scope;
6. require provenance for nontrivial claims;
7. require explicit lifecycle/state-transfer declarations before advertising switching compatibility;
8. preserve previously published descriptor versions;
9. create a new immutable registry snapshot.

A descriptor update creates a new architecture version or a new registry snapshot according to the versioning policy. It must not mutate the meaning of an existing snapshot.

### 9.4 Status lifecycle

Candidate descriptor status:
- `EXPERIMENTAL`: registered but not selectable for live execution unless explicitly allowed by configuration;
- `ENABLED`: eligible for feasibility evaluation;
- `DEPRECATED`: retained for reproducibility but not selected for new runs;
- `DISABLED`: not eligible for new selection;
- `RETIRED`: historical only.

Status changes must be traceable. Disabling an architecture does not terminate a currently running execution; lifecycle control is a separate runtime responsibility.

### 9.5 Snapshot semantics

A `RegistrySnapshot` is immutable and contains:
- snapshot ID;
- registry schema version;
- creation time;
- ordered exact architecture descriptors and versions;
- descriptor content digests;
- registry implementation version.

Every initial selection and runtime decision must record the snapshot ID used. Replaying a decision against the current registry instead of the historical snapshot is not equivalent and may produce a different result.

## 10. Feasibility resolution algorithm

### 10.1 Two-stage evaluation

**Stage A — hard constraints.** Check prohibited capabilities, required modalities, mandatory tool classes, resource ceilings, side-effect restrictions, required state-transfer guarantees, and operational constraints.

**Stage B — soft capability fit.** Score optional capabilities and preferences only after all hard constraints pass. The soft score is descriptive input for later selection; it is not the final architecture utility.

### 10.2 Result logic

- Any verified hard-constraint violation → `INFEASIBLE`.
- No known violation, but at least one mandatory requirement is unknown, stale, or conflicted → `UNKNOWN`.
- All mandatory requirements are supported and their constraints satisfied → `FEASIBLE`.
- Candidate or evidence expired at evaluation time → `EXPIRED`.
- Evaluation not requested or not completed → `NOT_EVALUATED`.

If there are both a known violation and unknown requirements, return `INFEASIBLE` with both the blocking violation and unresolved items preserved in the explanation. The status reflects the decisive known blocker; diagnostics retain all evidence.

### 10.3 No silent substitution

If the requested exact architecture version is unavailable, return an explicit version-unavailable result. Do not silently substitute the latest version. A caller may request a new feasibility evaluation against a new registry snapshot, which must be recorded as a separate decision input.

### 10.4 No fabricated performance probabilities

Capability matching must not infer:
- probability of task success;
- expected quality;
- expected latency;
- expected token cost;
- reliability under distribution shift.

Those require separate estimators and empirical validation in later milestones. Registry metadata may contain resource limits and declared profiles, clearly labeled as declarations rather than measurements.

## 11. Initial architecture descriptors for the prototype

### 11.1 A1 — Single-agent sequential

A future adapter may wrap the existing C1 step interface. The descriptor may declare sequential execution only after the adapter's contract conformance evidence is available. The existence of `StepExecutor` alone does not establish support for pause/resume, export/import, cancellation, or architecture migration.

Initial conservative declaration:
- sequential step execution: candidate supported by existing primitive;
- parallel branch execution: unsupported for this adapter unless separately implemented;
- state export/import: unknown until adapter-specific semantics are defined and tested;
- safe pause/quiescence: unknown;
- external side effects: denied by default;
- concurrency: one sequential step stream per adapter instance.

The adapter must be additive and must preserve the original `StepExecutor` contract.

### 11.2 A2 — Parallel multi-agent

A2 remains conditional. The existing D treatment runs three independent agents from a common checkpoint and aggregates results, but it is part of the fixed C1/C2 experimental runner. It is not automatically a reusable runtime architecture adapter.

Before registering a live A2 adapter, require:
- an independent implementation boundary;
- explicit branch lifecycle and cancellation semantics;
- branch-level identity and result contracts;
- coordination/aggregation contract;
- state export/import and pause semantics;
- budget and concurrency controls;
- evidence that no frozen OpenAI-specific executor, aggregator, or pilot configuration is modified.

Until those conditions are met, A2 should be absent from the enabled live registry or present only as an experimental descriptor with unknown operational capabilities. The registry must not route execution into the fixed D runner.

### 11.3 No premature A3/A4

Hierarchical and specialized architectures remain future candidates. Do not register them as enabled merely because the research design names them. They require concrete adapters, declared lifecycle behavior, and conformance evidence.

## 12. Serialization, integrity, and persistence

### 12.1 Canonical serialization

Before persisted contracts are hashed or signed, define:
- deterministic field ordering;
- stable enum representation;
- explicit timezone normalization;
- deterministic numeric representation;
- treatment of optional/missing fields;
- canonical Unicode normalization;
- rejection of non-finite numeric values;
- schema version inclusion.

Do not assume that ordinary JSON serialization is canonical without a documented policy.

### 12.2 Integrity versus authenticity

A digest detects content changes relative to a trusted digest. It does not authenticate who created the descriptor, prove that a capability claim is true, or establish that the source is trusted. Signatures and trusted publisher identity are separate future controls if required.

### 12.3 Persistence choice

The first registry can be in-memory for deterministic unit/contract tests, provided:
- snapshots are immutable;
- tests can construct exact fixtures;
- descriptors are serializable;
- no production persistence claim is made.

A durable registry store should be a separate decision after single-process requirements are clear. Do not extend or mutate the fixed-study experiment ledger merely to store architecture metadata.

## 13. File-by-file implementation plan

No files are created by this phase. Before implementation, verify each proposed path again and obtain explicit approval for the exact files.

| Proposed file | Responsibility | Depends on | Acceptance evidence |
|---|---|---|---|
| `src/ras/__init__.py` | Package boundary and public exports only | None | Import surface contains no provider imports |
| `src/ras/contracts/__init__.py` | Stable contract exports | Contract modules | Public API tests |
| `contracts/identifiers.py` | Opaque validated IDs and version values | None | Invalid/empty IDs rejected; serialization stable |
| `contracts/enums.py` | Shared enums and status vocabularies | None | Stable values and exhaustive enum tests |
| `contracts/errors.py` | Typed contract/registry errors | identifiers | Stable error codes and safe messages |
| `contracts/task.py` | Task requirements and capability requirements | identifiers, enums | Constraint and provenance validation |
| `contracts/architecture.py` | Architecture descriptor and capability declarations | identifiers, enums | Immutability, scope, and evidence validation |
| `contracts/execution.py` | Execution request, handle, lifecycle, event, result | identifiers, task, architecture | Identity and lifecycle invariants |
| `contracts/observation.py` | Observation, epistemic class, quality/provenance | identifiers, enums | Unknown/stale/conflict semantics |
| `contracts/state.py` | Immutable RAS state snapshot and watermarks | task, execution, observation | Version/consistency validation |
| `contracts/action.py` | Action types and non-authorizing proposal | identifiers, state | Proposal references exact snapshot/version |
| `contracts/feasibility.py` | Feasibility status, diagnostics, result | task, architecture | Hard/unknown/soft outcomes preserved |
| `contracts/serialization.py` | Canonical serialization policy | all serializable contracts | Stable canonical byte fixtures |
| `registry/__init__.py` | Registry public exports | registry modules | Stable import API |
| `registry/capability.py` | Controlled capability-key definitions | contracts | Duplicate/invalid key tests |
| `registry/descriptor.py` | Descriptor-level validation helpers | contracts | Contradictory descriptor rejected |
| `registry/validation.py` | Registration and version validation | descriptor, capability | Invalid descriptors fail closed |
| `registry/registry.py` | In-memory immutable registry and snapshots | contracts, validation | Snapshot immutability and exact version lookup |
| `registry/resolver.py` | Hard/soft feasibility evaluation | registry snapshot, task | Decision table and diagnostics tests |

The exact module split may be adjusted after a path inventory and dependency review. Do not create empty placeholder files solely to match this table.

## 14. Acceptance criteria for M1 core contracts

M1 is complete only when all of the following are demonstrated:

1. Every identity has a distinct type/semantic role.
2. Contract objects validate required fields, bounds, enums, and schema versions.
3. Immutable contracts cannot be mutated after construction.
4. Unknown, missing, unsupported, stale, conflicted, and not-evaluated states remain distinct through serialization.
5. Task requirements distinguish hard constraints from soft preferences.
6. Architecture descriptors declare capabilities, limitations, evidence, scope, and version.
7. Execution identity distinguishes logical execution, architecture segment, and concrete instance.
8. Execution events include producer sequence and provenance.
9. State snapshots contain explicit consistency and watermark metadata.
10. Action proposals reference the exact state version and cannot authorize execution.
11. Feasibility results preserve hard blockers and unknown diagnostics.
12. Core contracts import no provider-specific SDK or fixed-runner module.
13. Canonical serialization fixtures are deterministic across repeated runs in the supported runtime.
14. No hidden chain-of-thought or evaluator-only outcome enters online contracts.
15. Existing C1 and checkpoint interfaces remain unchanged.

M1 acceptance requires test evidence after explicit test authorization. This phase has not run those tests.

## 15. Acceptance criteria for M2 registry and capability resolution

M2 is complete only when:

1. Registration validates IDs, versions, capability keys, types, scopes, evidence, and contradictions.
2. Duplicate architecture ID/version registrations fail deterministically.
3. Historical descriptors remain retrievable by exact version.
4. Registry snapshots are immutable and have stable identities/digests.
5. Deprecated/disabled descriptors remain available for historical replay but are excluded from new selection as specified.
6. Missing capability declarations produce UNKNOWN, not UNSUPPORTED.
7. A hard requirement with unknown support yields UNKNOWN unless another known hard violation already proves INFEASIBLE.
8. Any verified hard constraint violation yields INFEASIBLE with diagnostics retained.
9. Soft capability matching never overrides a hard constraint.
10. The resolver never invents quality, success, cost, or latency probabilities.
11. Exact architecture version lookup never silently substitutes another version.
12. Registry code performs no execution, model calls, resource allocation, or safety authorization.
13. Registry results record the snapshot ID and evaluator version.
14. The fixed D treatment is not registered as a live adapter by implication.
15. A1 lifecycle and migration capabilities remain unknown until adapter evidence exists.

## 16. Planned test design (not executed)

### 16.1 Contract unit tests

- identifier validation and round-trip;
- schema version acceptance/rejection;
- immutable model behavior;
- enum stability;
- finite numeric and bounded resource values;
- provenance completeness;
- distinction among missing, unknown, unsupported, stale, and conflicted;
- canonical serialization fixtures.

### 16.2 Contract property tests

- serialization/deserialization preserves semantic equality;
- canonical serialization is deterministic;
- identifiers never collide under deterministic test fixtures;
- unknown values are never coerced to supported;
- a proposal cannot be treated as an authorization object;
- state snapshot version and watermarks remain internally consistent.

### 16.3 Registry unit tests

- register/get/list;
- duplicate ID/version;
- exact version lookup;
- immutable snapshots;
- status lifecycle;
- descriptor validation;
- capability key type/scope validation;
- contradictory declarations;
- expired evidence;
- unknown and conflicting declarations.

### 16.4 Feasibility decision-table tests

Cover:
- all hard requirements supported;
- one hard requirement unsupported;
- one hard requirement unknown;
- known hard violation plus unrelated unknown;
- only soft preferences unmet;
- expired descriptor/evidence;
- prohibited capability present;
- exact requested version absent;
- state import required but unknown;
- side-effect requirement denied.

### 16.5 Boundary tests

- contracts import without provider SDKs;
- registry import does not initialize clients;
- registry evaluation makes no network calls;
- no dependency on `FourConditionRunner`;
- no modification to current C1/checkpoint types;
- no mutable object leaks through descriptor snapshots.

These are planned tests only. No test command has been executed for Phase 78L.

## 17. Open design decisions before implementation

1. **Validation library:** whether to use standard-library frozen dataclasses, Pydantic models, or a deliberately narrow mix. Existing checkpoint models use Pydantic, but RAS contracts should not inherit their schema or semantics automatically.
2. **Identifier representation:** UUID, ULID, or opaque prefixed strings. Choose one policy and keep display labels separate.
3. **Registry persistence:** in-memory first versus durable storage. The first prototype can use in-memory snapshots if replay fixtures preserve exact descriptors.
4. **Capability ontology governance:** who can add keys, deprecate semantics, and resolve conflicting declarations.
5. **Evidence expiry:** fixed TTL versus explicit validity windows by capability class.
6. **Environment scope:** how a declaration is constrained by deployment, provider, model version, region, and runtime configuration without leaking provider-specific details into core contracts.
7. **Resource units:** canonical units for latency, tokens, concurrency, monetary spend, and memory.
8. **Task requirement provenance:** how user/benchmark/system-derived requirements are represented and prioritized.
9. **Schema evolution:** compatibility policy and migration tooling for persisted descriptors and state snapshots.
10. **Adapter contract sync/async bridge:** retain sync C1 adapter and decide separately how a future async architecture protocol wraps it.
11. **Registry trust:** whether descriptor provenance is sufficient for a local research prototype or signed publisher identity is required.
12. **Architecture A2 eligibility:** whether an independent parallel adapter can be designed without touching the fixed D treatment; do not decide this from the existence of the experiment runner alone.

Each decision must be recorded before implementation. None should be silently selected by whichever library or file layout is easiest.

## 18. Protected boundaries

The following must remain unchanged unless separately and explicitly authorized:
- existing `StepExecutor` protocol and `StepExecution` semantics in `src/agent/c1.py`;
- existing `C1Agent` behavior;
- existing immutable checkpoint schemas and checkpoint manager;
- fixed `FourConditionRunner` and A/B/C/D definitions;
- OpenAI-specific executor and aggregator;
- frozen OpenAI pilot configuration;
- existing benchmark adapters, evaluation artifacts, RACE work, and unrelated research;
- all untracked local files (not visible through this remote file inspection).

No new registry descriptor may cause a call into the fixed D runner. No contract may encode provider secrets or hidden reasoning. No architecture may be advertised as migration-compatible until its lifecycle and state-transfer claims are verified.

## 19. Implementation authorization checklist

Before writing any source file, obtain explicit approval for:
- exact branch and base commit;
- exact files to create;
- any dependency addition;
- validation library and identifier format;
- capability vocabulary governance;
- A1 adapter scope;
- whether A2 remains absent/experimental;
- exact test files and test commands;
- confirmation that no protected file will be modified.

Then:
1. re-fetch every target path;
2. inspect current local status and preserve untracked files;
3. create only approved new files;
4. review the diff for accidental protected-file changes;
5. run only explicitly approved tests;
6. report exact commit, paths, test commands/results, and unresolved failures.

## 20. Conclusion and next phase

Phase 78L defines the boundary required before adaptive policy work can be meaningful: immutable provider-neutral contracts, explicit identity and versioning, declared architecture capabilities, immutable registry snapshots, and conservative feasibility outcomes.

The first implementation should remain narrow. M1 contracts should be completed before M2 registry behavior; M2 should be metadata-only and must not instantiate or execute architectures. A1 may be wrapped additively around the existing synchronous C1 boundary, but its pause, export, import, and migration capabilities remain unknown until separately specified and validated. A2 must not be inferred from the fixed D experimental treatment.

**Readiness decision:** the design is sufficiently specified for a focused implementation-authorization review, but implementation has not been authorized and live runtime switching is not yet safe to claim.

**Next phase — Phase 78M: A1 Single-Agent Architecture Adapter and Contract-Conformance Design.** It should specify how the existing synchronous C1 step boundary can be wrapped by a new additive RAS adapter without changing C1, checkpoint, provider-specific, or fixed-study behavior. It should define lifecycle limitations honestly and remain design-only unless exact implementation files and tests are explicitly approved.

---

**Phase 78L conclusion:** establish stable contracts and a conservative metadata-only registry first. Do not implement policy or live switching until adapter conformance, state consistency, and safe transition semantics have their own evidence.
