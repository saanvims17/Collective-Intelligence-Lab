# Phase 78B — RAS Interface Contracts and Module Dependency Specification

**Status:** Design specification complete; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** `research/race-v2-stochastic-simulator`

## 1. Purpose and scope

This document specifies the foundational Python contracts for the adaptive Runtime Architecture Switching layer. It defines the boundaries between execution architectures, runtime monitoring, policy decisions, migration, safety authorization, and decision tracing.

This is a design artifact. It does not claim that these contracts have been implemented or tested.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

Partial-execution recovery remains a supporting reliability investigation. The fixed C1/C2 experimental runner and its four experimental conditions remain separate from the adaptive RAS orchestrator.

## 2. Architectural contract boundaries

The six foundational contracts are:

| Contract | Responsibility |
|---|---|
| Architecture lifecycle | Defines how an execution architecture starts, executes, pauses, exports state, restores state, and shuts down |
| Runtime observation | Represents timestamped and provenance-aware observations of execution conditions |
| RAS action | Represents a policy proposal without directly executing it |
| Migration package | Transfers validated task and execution state between architectures |
| Safety decision | Independently authorizes, rejects, or defers a proposed action |
| Decision trace | Records the decision lifecycle and its observed outcome |

The orchestrator coordinates these contracts. It must not absorb the responsibilities of the monitor, policy, safety gate, or transition manager.

## 3. Architecture lifecycle contract

**Proposed module:** `src/ras/contracts/architecture.py`

The architecture interface must be provider-agnostic and asynchronous. It should expose stable identity and capabilities, and provide explicit lifecycle operations.

Candidate protocol:

```python
from typing import Protocol

class Architecture(Protocol):
    @property
    def architecture_id(self) -> str: ...

    @property
    def version(self) -> str: ...

    @property
    def capabilities(self) -> "ArchitectureCapabilities": ...

    async def start(self, request: "ExecutionRequest") -> "ExecutionHandle": ...

    async def execute(self, handle: "ExecutionHandle") -> "ExecutionResult": ...

    async def observe(self, handle: "ExecutionHandle") -> "RuntimeObservation": ...

    async def pause(self, handle: "ExecutionHandle") -> "PauseResult": ...

    async def export_state(
        self, handle: "ExecutionHandle"
    ) -> "MigrationPackage": ...

    async def import_state(
        self, package: "MigrationPackage"
    ) -> "MigrationAcceptance": ...

    async def validate_restoration(
        self, handle: "ExecutionHandle"
    ) -> "RestorationValidation": ...

    async def resume(self, handle: "ExecutionHandle") -> "ExecutionResult": ...

    async def cancel(self, handle: "ExecutionHandle") -> "CancellationResult": ...

    async def shutdown(self, handle: "ExecutionHandle") -> "ShutdownResult": ...
```

The exact method signatures are candidates to be reconciled with repository execution primitives before implementation. In particular, long-running execution may be better represented by a handle plus event/observation stream than by one blocking `execute` call.

Required architecture metadata:

- Stable architecture ID and semantic version.
- Supported task and execution capabilities.
- Supported migration schema versions.
- Resource requirements and concurrency limits.
- Pause and cancellation guarantees.
- Whether execution can be resumed from imported state.
- Supported model/provider constraints, without making provider identity part of architecture identity.

Candidate architecture identifiers:

- `A1_SINGLE_AGENT`
- `A2_PARALLEL_MULTI_AGENT`
- `A3_HIERARCHICAL_MULTI_AGENT`
- `A4_SPECIALIZED_MULTI_AGENT`

Model selection and architecture selection remain distinct dimensions.

## 4. Runtime observation contract

**Proposed module:** `src/ras/contracts/observation.py`

A runtime observation is an immutable, timestamped snapshot. It must distinguish measured values from estimates and include provenance and confidence where applicable.

Required field groups:

| Group | Fields / examples |
|---|---|
| Identity | observation ID, task ID, run ID, execution ID, sequence number |
| Time | observed-at timestamp, monotonic elapsed time |
| Architecture | architecture ID and version |
| Progress | completed work, pending work, progress estimate, estimator provenance |
| Reliability | failure signals, retry counts, health status |
| Uncertainty | uncertainty estimate, method, calibration/version metadata |
| Resources | tokens, model calls, elapsed time, measured/estimated cost, remaining budget |
| Coordination | messages, handoffs, synchronization and coordination overhead |
| State | checkpoint ID, integrity status, state version |
| External effects | known pending/committed effects and reconciliation status |

Validation requirements:

- Probabilities and normalized scores must be within their declared ranges.
- Counts and resource quantities must be non-negative.
- Unknown values must be represented as unknown, not silently replaced with zero.
- Each estimate must identify its estimator or measurement source.
- Observations must have monotonic sequence numbers within an execution.
- Stale observations must not overwrite newer runtime state.
- Wall-clock timestamps and monotonic durations must not be conflated.

The monitor reports evidence. It does not decide whether a switch should occur.

## 5. RAS state contract

**Proposed module:** `src/ras/contracts/state.py`

The orchestrator consumes a composed immutable state snapshot:

```
RASState = (
    task_context,
    execution_state,
    runtime_observation,
    architecture_state,
    integrity_state,
    external_effect_state,
    resource_state,
    state_version
)
```

Invariants:

1. All component records refer to the same task and execution.
2. The observation sequence and state version are mutually consistent.
3. The snapshot records its observation time and source versions.
4. State mutation produces a new version rather than modifying a previously observed snapshot.
5. Missing or uncertain information remains explicitly represented.
6. State construction must not infer that an external side effect is reversible merely because it is absent from the local execution record.

## 6. RAS action contract

**Proposed module:** `src/ras/contracts/action.py`

Candidate action types:

- `CONTINUE`
- `RECOVER`
- `ARCHITECTURE_SWITCH`
- `MODEL_SWITCH`
- `JOINT_SWITCH`
- `ABSTAIN`

An action proposal should include:

- Unique action ID and action type.
- Source architecture and optional target architecture.
- Optional target model, separate from architecture identity.
- Observation/state version on which the proposal is based.
- Policy ID and policy version.
- Rationale and evidence references.
- Predicted success, incremental cost, and latency, including estimator provenance and uncertainty.
- Expiry or validity boundary for the proposal.

Action-specific validation:

| Action | Required information |
|---|---|
| Continue | Current execution handle and source architecture |
| Recover | Recovery strategy and affected execution/state reference |
| Architecture switch | Target architecture and migration requirements |
| Model switch | Target model/provider and compatibility requirements |
| Joint switch | Both target architecture and target model |
| Abstain | Explicit reason and safe disposition |

The policy proposes; the orchestrator does not treat a proposal as authorization. Model switching must not be conflated with architecture switching.

## 7. Migration package contract

**Proposed module:** `src/ras/contracts/migration.py`

The migration package is a versioned, integrity-protected transfer object. It should contain:

- Migration, task, run, and execution identifiers.
- Source and target architecture IDs and versions.
- Source state version and checkpoint reference.
- Schema version and creation timestamp.
- Completed work and pending work, with dependency relationships.
- Task goal, constraints, context, evidence, assumptions, and unresolved uncertainties.
- Execution history and failure/recovery history.
- External-effect ledger, including effect status and idempotency keys.
- Resource usage and remaining budget.
- Ownership and fencing metadata.
- Integrity digest and provenance metadata.

Migration invariants:

1. Task identity and constraints remain unchanged.
2. Checkpoint integrity is verified before restoration.
3. Completed work is distinguished from pending or uncertain work.
4. Pending operations have explicit ownership and idempotency semantics.
5. External effects are represented explicitly; unknown effects are not assumed safe to replay or reverse.
6. The target declares compatibility with the package schema and required capabilities.
7. The package is immutable after sealing; changes produce a new package/version.
8. Sensitive data is minimized and protected in persistence and traces.

### Migration lifecycle

1. **Prepare:** stop accepting new work and coordinate in-flight operations.
2. **Quiesce:** reach a defined safe pause boundary, or explicitly record work that cannot be quiesced.
3. **Capture:** create a checkpoint and export transferable state.
4. **Validate:** verify integrity, dependencies, compatibility, budget, and side-effect records.
5. **Initialize:** initialize the target architecture without granting it task ownership prematurely.
6. **Restore:** import the package and validate reconstructed state.
7. **Commit ownership:** transfer execution ownership using a fencing/version mechanism.
8. **Resume:** allow the target to continue only after ownership commit.
9. **Verify:** record transition outcome and reconcile source/target resources.

A failed migration must not silently leave two architectures authorized to execute the same task. If safe rollback is impossible, the system must enter an explicit uncertain/reconciliation state rather than claim successful recovery.

## 8. Safety decision contract

**Proposed module:** `src/ras/contracts/safety.py`

Candidate statuses:

- `APPROVED`
- `REJECTED`
- `REQUIRES_VALIDATION`

A safety decision records:

- Decision ID and proposed action ID.
- State and observation versions checked.
- Status and structured reason codes.
- Budget and resource-limit result.
- State/checkpoint integrity result.
- Architecture and migration compatibility result.
- Ownership and idempotency result.
- External-effect safety/reconciliation result.
- Required human intervention, if any.
- Safety-rule-set version and decision timestamp.

The safety gate is independent of the policy. A high predicted success probability cannot override a corrupted checkpoint, budget violation, ownership conflict, or unsafe external effect.

## 9. Decision trace contract

**Proposed module:** `src/ras/contracts/trace.py`

The trace should record the complete decision lifecycle:

- Task/run/execution identifiers.
- Observation and state version references.
- Candidate actions considered, including rejected proposals.
- Policy ID/version and estimates with provenance.
- Selected proposal and rationale.
- Safety decision and reason codes.
- Transition/migration identifiers and lifecycle events.
- Actual cost, latency, token use, and model calls.
- Final task outcome and evaluation provenance.

Trace records should be append-only or otherwise tamper-evident. They must avoid storing credentials, secrets, or unnecessary personal data. Failed, rejected, timed-out, and cancelled actions must remain visible in the audit trail.

## 10. Error taxonomy

Candidate typed errors:

| Error | Meaning | Required handling |
|---|---|---|
| `ArchitectureInitializationError` | Target initialization failed | Do not transfer ownership |
| `ExecutionFailure` | Current execution failed | Observe and evaluate recovery |
| `StaleStateError` | Proposal refers to an obsolete state version | Reject and re-observe |
| `CheckpointIntegrityError` | Checkpoint integrity failed | Reject migration |
| `MigrationValidationError` | Target cannot restore required state | Abort before ownership transfer |
| `OwnershipConflictError` | Conflicting execution ownership | Block execution and reconcile |
| `BudgetExceededError` | Resource constraint would be exceeded | Reject or halt according to policy |
| `SafetyRejectionError` | Independent safety gate rejected action | Record rejection |
| `TransitionTimeoutError` | Transition exceeded its deadline | Execute defined timeout/reconciliation procedure |
| `DuplicateOperationError` | Duplicate operation detected | Enforce idempotency |
| `ExecutionCancelledError` | Execution was cancelled | Record terminal/cancellation state |

Exceptions must not silently convert an unsuccessful transition into task success.

## 11. Serialization, versioning, and concurrency

- Use explicit schema versions for persisted contracts and migration packages.
- Validate data at trust boundaries, not only at object construction.
- Define forward/backward compatibility rules before accepting older migration packages.
- Preserve canonical serialization for integrity hashing.
- Do not hash unstable representations such as unordered mappings without canonicalization.
- Use idempotency keys for operations that may be retried.
- Use state versions or fencing tokens to reject stale writes and prevent split-brain execution.
- Define cancellation and timeout semantics for every asynchronous lifecycle operation.
- Treat cancellation during ownership transfer as a recoverable protocol state, not an automatic rollback guarantee.

## 12. Module dependency rules

Recommended dependency direction:

```text
contracts
   ↑
architectures / monitoring / state
   ↑
selection / policy / safety / transitions
   ↑
orchestration
   ↓
tracing / evaluation (through emitted records/events)
```

Rules:

1. Contracts must not import concrete provider implementations.
2. Policy must not mutate execution state or execute actions directly.
3. Safety must not rely solely on policy estimates.
4. Transition manager executes only approved actions.
5. Architecture adapters implement shared contracts without changing frozen provider-specific components.
6. The evaluator must not leak future outcomes into runtime policy observations.
7. The adaptive RAS orchestrator must remain separate from the fixed `FourConditionRunner`.
8. Existing OpenAI executor, aggregator, and frozen pilot configuration remain untouched.

## 13. Contract test requirements

| Contract | Required tests |
|---|---|
| Architecture | Interface conformance, lifecycle ordering, pause/cancel semantics |
| Observation | Schema bounds, provenance, monotonic sequence, unknown-value handling |
| RAS state | Snapshot immutability, version consistency, stale-state rejection |
| Action | Discriminated payload validation and required target fields |
| Migration | Integrity mismatch, schema compatibility, missing dependencies, side effects, ownership conflicts |
| Safety | Budget rejection, corrupted state, incompatible target, duplicate execution |
| Trace | Complete event ordering, rejected actions, failed transitions, secret redaction |

Integration scenarios should include:

1. Successful continuation without switching.
2. Runtime stagnation followed by a recovery proposal.
3. A proposed switch rejected by the safety gate.
4. A switch successfully restored and committed.
5. A failed restoration with source ownership retained.
6. A budget constraint preventing a proposed switch.
7. External effects preventing unsafe replay.
8. A stale proposal rejected after a newer observation.
9. Cancellation during each migration stage.
10. Trace reconstruction of successful and unsuccessful transitions.

## 14. Implementation order

1. Reconcile candidate contracts with existing repository primitives.
2. Define typed contract models and serialization/versioning.
3. Add contract-level validation tests.
4. Define architecture lifecycle semantics and ownership protocol.
5. Implement architecture adapters in separate RAS modules.
6. Implement runtime observation and state composition.
7. Implement the independent safety gate.
8. Implement transition management and migration.
9. Implement a deterministic rule-based policy.
10. Add decision tracing and independent evaluation.

Do not begin learned-policy implementation before deterministic lifecycle, safety, and migration behavior is validated.

## 15. Open design decisions

These decisions remain unresolved and must be settled before implementation:

- Whether architecture execution uses task handles, async iterators, event streams, or a hybrid.
- The exact safe-pause guarantee for each architecture.
- The migration schema compatibility policy.
- The ownership/fencing mechanism for distributed execution.
- Which external effects can be reconciled, compensated, or only recorded.
- How uncertainty estimates are calibrated and versioned.
- Whether human approval is required for particular action classes.
- Which cost and latency estimators are authoritative for each experiment.

## 16. Phase conclusion

Phase 78B establishes the proposed contract boundaries, invariants, error taxonomy, dependency rules, and validation requirements for the adaptive RAS layer.

**No implementation, repository tests, or experiments are claimed by this document.** The next phase should specify architecture lifecycle and execution semantics in enough detail to resolve the open interface decisions before implementation.

**Next:** Phase 78C — Architecture Lifecycle, Execution Semantics, and State Ownership.
