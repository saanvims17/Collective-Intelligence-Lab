# Phase 78C — Architecture Lifecycle, Execution Semantics, and State Ownership

**Status:** Design specification complete; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Inputs:** Phase 78A repository mapping; Phase 78B interface contracts

## 1. Purpose

This phase specifies how an execution task moves through an architecture lifecycle and, when approved, transfers from one architecture to another.

The central problem is not merely starting a different agent with prior conversation history. A valid runtime architecture switch must preserve task identity, completed work, pending dependencies, execution provenance, resource accounting, external-effect status, and exclusive authority to continue the task.

The central RAS research question remains unchanged:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

Partial-execution recovery remains a supporting reliability investigation. The fixed C1/C2 four-condition experiment remains separate from the adaptive RAS runtime.

## 2. Repository-grounded constraints

The remote repository files inspected for this phase establish the following facts:

| Existing component | Observed behavior | RAS implication |
|---|---|---|
| src/agent/c1.py | StepExecutor is a synchronous, one-step protocol; C1Agent runs a fixed number of serial steps | Do not claim the existing C1 executor already supports asynchronous pause, cancellation, or runtime migration |
| src/checkpoint/schema.py | Frozen Pydantic models capture task, evidence, observable execution state, and request metadata | Reuse as a checkpoint foundation; do not treat this schema as a complete architecture migration package |
| src/checkpoint/manager.py | Canonical JSON hashing, SHA-256 verification, exclusive file creation | Reuse integrity primitives through an adapter; do not overwrite checkpoint semantics |
| src/agent/experiment_runner.py | Fixed A/B/C/D runner with serial A/B/C execution and three concurrent D agents plus aggregation | Preserve fixed experimental behavior; do not repurpose it as the adaptive RAS orchestrator |

The current checkpoint contains task question/evidence/success criteria, observable execution state, and model/prompt/request metadata. It does not by itself represent architecture topology, in-flight operation ownership, distributed leases, pending side effects, or a complete migration lifecycle.

The existing sequential step protocol is synchronous. A future RAS adapter may wrap compatible synchronous operations, but it must not silently change or overwrite the existing executor. Any asynchronous orchestration boundary should be introduced in the isolated RAS layer and tested independently.

## 3. Lifecycle entities and ownership model

The lifecycle separates five entities:

1. **Task:** the stable unit of work and its success criteria.
2. **Execution:** one logical attempt to complete that task.
3. **Architecture instance:** a concrete runtime configuration executing some or all of the logical execution.
4. **Execution handle:** an opaque reference to a live architecture instance and its control channel.
5. **Ownership record:** the authoritative record of which architecture instance may perform task-affecting operations.

A task may have multiple architecture instances over its lifetime, but it must have at most one active execution owner at a time.

### 3.1 Ownership record

Candidate fields:

- task ID and logical execution ID;
- owner architecture ID and instance ID;
- monotonically increasing ownership epoch/fencing token;
- current state version;
- lease/heartbeat metadata where distributed failure detection is required;
- ownership status;
- last committed migration ID;
- idempotency namespace.

The ownership epoch must increase on every successful ownership transfer. Every task-affecting write or external-effect request must be associated with the current epoch, and stale epochs must be rejected wherever the downstream system supports fencing.

A lease timeout alone is not sufficient proof that an old process has stopped. The fencing epoch is the authoritative stale-owner defense.

### 3.2 Single-writer invariant

At any instant:

- at most one architecture instance holds active task-execution ownership;
- a target may be initialized and restored in a staged state without authority to execute task-affecting work;
- the source may retain read-only diagnostic access after transfer, but not write authority;
- the ownership record, not a process-local boolean, determines the authoritative owner.

This is a safety invariant, not an optimization preference.

## 4. Architecture lifecycle state machine

The architecture instance lifecycle and task ownership lifecycle are related but distinct. A runtime may be alive but not authorized to execute.

### 4.1 Candidate instance states

| State | Meaning | May perform task-affecting work? |
|---|---|---:|
| CREATED | Instance allocated, not initialized | No |
| INITIALIZING | Runtime resources and components being prepared | No |
| READY | Initialized and awaiting ownership/activation | No |
| ACTIVE | Holds current execution ownership | Yes |
| PAUSE_REQUESTED | Pause requested; completing safe boundary | Only already-authorized in-flight work |
| QUIESCING | Stops new work and resolves or records in-flight operations | No new work |
| PAUSED | At a declared safe pause boundary | No |
| EXPORTING | Producing immutable transferable state | No |
| STAGED | Target restored and validated but not owner | No |
| COMMIT_PENDING | Ownership transfer transaction is being committed | No new work |
| SUSPENDED | No longer owner; retained for diagnostics or controlled rollback | No |
| COMPLETED | Logical execution finished | No |
| FAILED | Terminal runtime failure | No |
| CANCELLED | Cancellation completed and recorded | No |
| RECONCILIATION_REQUIRED | Ownership or side-effect outcome is uncertain | No |

### 4.2 Legal lifecycle transitions

    CREATED
       |
       v
    INITIALIZING ---> FAILED
       |
       v
    READY
       |
       | ownership granted
       v
    ACTIVE <-----------------------------+
       |                                  |
       | pause request                    | resume after aborted pre-commit
       v                                  |
    PAUSE_REQUESTED                       |
       |                                  |
       v                                  |
    QUIESCING                             |
       |                                  |
       v                                  |
    PAUSED                                |
       |                                  |
       v                                  |
    EXPORTING                             |
       |                                  |
       v                                  |
    SUSPENDED ----------------------------+

    Target path:
    CREATED -> INITIALIZING -> READY
                             |
                             v
                          IMPORTING
                             |
                             v
                          RESTORING
                             |
                             v
                           STAGED
                             |
                             v
                       COMMIT_PENDING
                             |
                  ownership epoch committed
                             |
                             v
                           ACTIVE

    Any ambiguous ownership outcome -> RECONCILIATION_REQUIRED
    Terminal outcomes -> COMPLETED / FAILED / CANCELLED

This diagram is a candidate protocol. The implementation must enforce legal transitions through explicit transition validation rather than relying on comments or caller discipline.

### 4.3 State transition guards

- ACTIVE -> PAUSE_REQUESTED: only the current owner or authorized controller can request pause.
- PAUSE_REQUESTED -> QUIESCING: runtime stops accepting new task work.
- QUIESCING -> PAUSED: all operations are completed, cancelled safely, or recorded as unresolved with explicit status.
- PAUSED -> EXPORTING: snapshot version is stable and no untracked mutation is permitted.
- READY -> IMPORTING: target package and schema are accepted for validation.
- RESTORING -> STAGED: restoration checks pass; target still has no task ownership.
- COMMIT_PENDING -> ACTIVE: only after the ownership authority confirms the new epoch.
- Any failed validation before ownership commit: target remains non-owner and source may resume only after source ownership is revalidated.
- Any ambiguous commit response: neither side may assume ownership; enter reconciliation and query the authoritative ownership record.

## 5. Execution semantics

### 5.1 Logical execution versus execution segment

A logical execution is the end-to-end attempt to complete a task. It may consist of multiple architecture-owned segments:

    LogicalExecution
      ├── Segment 1: A1 single-agent
      ├── Transition 1: A1 -> A3
      ├── Segment 2: A3 hierarchical
      └── Final outcome

Each segment has its own architecture instance ID, start/end times, resource accounting, observation sequence, and terminal status. The logical execution ID and task ID remain stable across transitions.

This distinction permits the evaluator to measure end-to-end outcomes while attributing cost and behavior to individual architecture segments and transitions.

### 5.2 Execution unit and safe points

An architecture must define its smallest observable execution unit and safe pause boundary.

Examples:

- A1 single-agent: one completed step/tool operation or a provider-supported interruption boundary.
- A2 parallel multi-agent: a coordinated barrier after all required agents complete, or after outstanding branches are cancelled/reconciled.
- A3 hierarchical: a supervisor coordination point after child task statuses and dependencies are recorded.
- A4 specialized multi-agent: a role/task boundary where outputs and handoff dependencies are committed.

A pause request does not imply instantaneous interruption. The runtime must report whether it reached a safe boundary, which operations remain in flight, and whether those operations can be resumed, cancelled, or only reconciled.

### 5.3 Execution result semantics

Every execution segment should produce a typed terminal or nonterminal result:

- RUNNING
- YIELDED
- PAUSED
- COMPLETED
- FAILED
- CANCELLED
- UNKNOWN

The result should include the state version, execution handle ID, usage delta, completed/pending work references, and failure metadata when relevant.

UNKNOWN is necessary when a timeout or process loss prevents reliable determination of whether an operation completed. It must not be collapsed into success or failure without reconciliation.

### 5.4 Long-running execution interface

Phase 78B proposed an asynchronous architecture protocol. This phase recommends a handle-and-event model for long-running execution:

- start(request) -> ExecutionHandle
- run(handle) -> AsyncIterator[ExecutionEvent] or an equivalent event subscription
- observe(handle) -> RuntimeObservation
- request_pause(handle) -> PauseRequestResult
- await_quiescence(handle, deadline) -> PauseResult
- export_state(handle) -> MigrationPackage
- stage_import(package) -> StagedExecution
- validate_staged(staged) -> RestorationValidation
- activate(staged, ownership_token) -> ActivationResult
- resume(handle) -> ExecutionStream
- cancel(handle) -> CancellationResult
- shutdown(handle) -> ShutdownResult

This is a conceptual interface, not an instruction to edit the existing StepExecutor. A synchronous adapter may execute a synchronous step in a worker thread where appropriate, but cancellation of the awaiting coroutine must not be mistaken for cancellation of the underlying operation.

## 6. Architecture-specific lifecycle requirements

| Architecture | Execution topology | Required pause boundary | Transferable state |
|---|---|---|---|
| A1 Single-Agent | One sequential executor | Between steps/tool calls, or provider-supported safe interruption | Task context, observable progress, current step, tool state, evidence, usage |
| A2 Parallel Multi-Agent | Independent concurrent agents plus coordinator | Barrier or explicit branch cancellation/reconciliation | Per-agent state, branch status, shared task/evidence, pending joins, coordinator state |
| A3 Hierarchical Multi-Agent | Supervisor and subordinate agents | Supervisor coordination point with child-state accounting | Supervisor plan, child assignments/status, dependency graph, completed outputs, pending tasks |
| A4 Specialized Multi-Agent | Role-specific agents and handoffs | Role/task boundary with handoff state committed | Role assignments, contracts, outputs, unresolved handoffs, dependencies, specialist capabilities |

No architecture may export only a flattened conversation transcript if doing so loses execution dependencies, ownership, or structured outputs needed to continue safely.

### 6.1 A1 — Single-Agent

- Preserve sequential step ordering.
- Record the last committed step and any in-flight tool call.
- Do not infer that a model response is committed until the execution adapter records it.
- A target architecture must receive observable task state and required tool/environment state, not hidden chain-of-thought.
- If an operation cannot be interrupted, wait for completion or record it as unresolved.

### 6.2 A2 — Parallel Multi-Agent

- Assign stable IDs to branches/agents and their outputs.
- Track branch status independently: pending, running, completed, failed, cancelled, unknown.
- Do not discard partial results from completed branches during migration.
- Record synchronization barriers and aggregation status.
- Do not launch duplicate branch work after migration unless an explicit retry policy and idempotency key authorize it.
- Preserve coordinator/aggregator inputs and provenance; do not assume that an aggregator can be safely replayed without accounting for prior effects.

### 6.3 A3 — Hierarchical Multi-Agent

- Preserve the supervisor's observable plan and delegation graph.
- Record each child task's owner, status, dependencies, and output version.
- A switch must not leave child agents running under stale ownership.
- Reassign or terminate children explicitly before target activation.
- Validate that the target hierarchy can satisfy the required coordination and delegation capabilities.

### 6.4 A4 — Specialized Multi-Agent

- Preserve role definitions, capability requirements, handoff contracts, and specialist outputs.
- Validate target role coverage before migration.
- Unresolved handoffs must remain explicit pending work.
- A target must not silently reinterpret completed specialist work as verified if provenance is missing.

## 7. State transfer and ownership protocol

### 7.1 Two-phase ownership transfer

A safe switch should separate preparation/restoration from ownership commit.

**Phase I — Prepare and stage**

1. Validate the action proposal and safety preconditions.
2. Confirm the current source owner and ownership epoch.
3. Request source pause and stop new work.
4. Reach a safe boundary or explicitly record unresolved in-flight operations.
5. Capture an immutable checkpoint and build a migration package.
6. Verify package integrity, schema compatibility, dependencies, resource state, and external effects.
7. Initialize the target in non-owner mode.
8. Import and restore the package.
9. Validate target state equivalence against required invariants.
10. Mark target as staged; it must not perform task-affecting work.

**Phase II — Commit and activate**

11. Atomically compare-and-swap the ownership record from source epoch e to target epoch e+1.
12. The ownership authority returns a committed ownership token/fencing epoch.
13. Activate the target using that token.
14. Verify the target is active under the committed epoch.
15. Mark the source suspended and revoke its write authority.
16. Resume task execution on the target.
17. Persist transition trace and reconcile resource accounting.

The ownership record is the commit point. A process-local acknowledgement is not sufficient.

### 7.2 Failure handling by stage

| Failure point | Required behavior |
|---|---|
| Before source pause | Source remains owner; abort proposal if necessary |
| During quiescence | Source remains owner but does not start new work; resolve or record in-flight operations |
| Checkpoint/export failure | Do not stage target; source may resume after ownership/state validation |
| Package validation failure | Reject package; source remains owner |
| Target initialization/import failure | Destroy or retain isolated target for diagnostics; source remains owner |
| Target restoration failure | Target cannot activate; source remains owner if its state and epoch remain valid |
| Ownership compare-and-swap rejected | Target remains non-owner; re-read ownership record |
| Ownership commit response lost/ambiguous | Neither process assumes ownership; enter reconciliation and query authoritative ownership record |
| Target activation failure after commit | Target remains logical owner in a non-running/failed state until a controlled recovery or reverse transfer is committed |
| Source shutdown failure after commit | Fence source; do not restore its write authority |
| External-effect status unknown | Block unsafe replay; reconcile with downstream system or require human intervention |

A reverse transfer after commit is a new ownership transfer with a higher epoch. It is not an informal rollback to the old epoch.

### 7.3 Why rollback is not always safe

Restoring a previous checkpoint does not undo an email, payment, database mutation, file upload, or external API request that already occurred. Therefore:

- state rollback and external-effect compensation are different operations;
- compensation must be explicitly defined per effect type;
- idempotency keys should be used for retryable operations;
- if downstream systems do not support idempotency or fencing, duplicate effects may remain possible;
- unknown effect status requires reconciliation rather than automatic replay.

The system must not claim exactly-once external effects unless the relevant downstream guarantees actually provide them.

## 8. Concurrency, cancellation, and timeout semantics

### 8.1 Concurrency control

- Each task has one authoritative ownership epoch.
- State updates carry the epoch and state version.
- Stale epochs and stale state versions are rejected.
- Parallel work inside an architecture is permitted only under the architecture's declared coordination model.
- Architecture switching must account for all child tasks and in-flight operations before ownership transfer.

### 8.2 Cancellation

Cancellation is a request with an observable outcome, not proof that work stopped.

A cancellation result should distinguish:

- cancellation acknowledged before operation start;
- operation cancelled safely;
- operation completed before cancellation took effect;
- operation cannot be cancelled and remains in flight;
- outcome unknown and requires reconciliation.

Cancelling an asyncio task or timing out while awaiting a worker does not prove that a thread, provider request, or external side effect has stopped.

### 8.3 Timeouts

Each lifecycle operation should define:

- deadline and clock source;
- timeout outcome type;
- whether the operation may still be running;
- whether retry is safe;
- reconciliation action;
- whether ownership can change.

Timeouts must not automatically trigger duplicate execution of an operation with unknown completion status.

## 9. Resource and cost accounting across transitions

The logical execution must maintain cumulative accounting across all architecture segments.

Required dimensions:

- input and output tokens;
- model/provider calls;
- tool calls;
- measured and estimated monetary cost;
- wall-clock latency;
- active execution time;
- coordination/communication overhead;
- migration preparation and restoration cost;
- failed/abandoned work cost;
- resource reservations and remaining budget.

Report at least:

    C_total = C_execution + C_coordination + C_migration + C_recovery

This decomposition is a measurement framework, not an assumption that all costs are directly additive in every provider's billing model. Actual billing and resource measurements must be retained separately from estimates.

The target architecture's required resources must be reserved or checked before ownership commit where possible. A switch that cannot afford target activation should not strand the source after ownership transfer.

## 10. Required lifecycle events and trace provenance

Candidate append-only event types:

- ARCHITECTURE_CREATED
- ARCHITECTURE_READY
- OWNERSHIP_GRANTED
- EXECUTION_STARTED
- EXECUTION_PROGRESS
- PAUSE_REQUESTED
- QUIESCENCE_REACHED
- CHECKPOINT_CAPTURED
- MIGRATION_PACKAGE_VALIDATED
- TARGET_STAGED
- OWNERSHIP_TRANSFER_COMMITTED
- TARGET_ACTIVATED
- SOURCE_FENCED
- EXECUTION_RESUMED
- TRANSITION_ABORTED
- RECONCILIATION_REQUIRED
- EXECUTION_COMPLETED
- EXECUTION_FAILED
- EXECUTION_CANCELLED

Each event should include task/run/execution IDs, architecture instance, ownership epoch, state version, timestamp, causation/correlation ID, and relevant artifact references. Do not log secrets or hidden chain-of-thought.

## 11. Contract and integration test matrix

| Test | Expected invariant |
|---|---|
| Lifecycle transition validation | Illegal state transitions are rejected |
| Single active owner | Two architecture instances cannot both hold current write authority |
| Stale fencing token | Old source epoch cannot mutate task state after transfer |
| Safe pause | No new work begins after quiescence is acknowledged |
| In-flight operation | Unresolved operation is recorded and not blindly replayed |
| Immutable export | Exported migration package cannot change after sealing |
| Target staging | Staged target cannot execute task-affecting work |
| Ownership commit | Exactly one epoch transition is committed |
| Lost commit acknowledgement | Both runtimes reconcile against authoritative ownership record |
| Pre-commit target failure | Source remains owner and can resume after validation |
| Post-commit target failure | Recovery requires a new controlled transition |
| Parallel branch migration | Completed, pending, failed, and unknown branches remain distinguishable |
| Hierarchical migration | Child assignments and dependencies are preserved |
| External side-effect replay | Duplicate effects are blocked or governed by idempotency/compensation policy |
| Cancellation timeout | Unknown completion is not treated as cancellation success |
| Resource continuity | Segment and transition costs reconcile to logical-execution totals |
| Trace reconstruction | Event log reconstructs ownership and lifecycle history |

## 12. Open decisions before implementation

The following decisions require explicit resolution:

1. Whether the ownership authority is a transactional database record, lease service, or another mechanism supported by the deployment environment.
2. Whether all target execution backends can enforce fencing tokens on task-state writes and external-effect requests.
3. Which safe-pause guarantees each architecture can actually provide.
4. How to represent provider calls and tool operations whose completion status is unknown.
5. Which external effects support idempotency, compensation, or reconciliation.
6. Whether architecture instances are local processes, remote workers, or both.
7. Whether execution events are persisted synchronously or through a durable event log.
8. How resource reservations are coordinated across concurrent agents and migration overhead.

These are implementation and deployment decisions; they must not be presented as already solved by the current repository.

## 13. Implementation boundaries and protected components

- Implement lifecycle and ownership protocols only inside the isolated RAS layer after explicit approval.
- Reuse existing checkpoint integrity primitives through adapters where appropriate.
- Do not modify or overwrite the existing OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- Do not repurpose or change the fixed FourConditionRunner.
- Do not silently convert the existing synchronous StepExecutor contract into an asynchronous API.
- Preserve untracked files and unrelated research work.
- No code, tests, pilots, or confirmatory experiments are authorized by this design document.

## 14. Phase conclusion

Phase 78C defines the candidate architecture lifecycle, safe pause boundaries, logical execution versus architecture segments, single-writer ownership invariant, two-phase migration/ownership transfer, failure handling, fencing, cancellation, external-effect semantics, and lifecycle test requirements.

The repository audit confirms useful checkpoint and execution foundations, but does not establish that the current implementation already provides architecture-level pause/resume, distributed ownership, migration staging, or fencing. These capabilities remain design requirements.

**Phase status:** Design specification complete. No implementation, tests, or experiments are claimed.

**Next:** Phase 78D — Runtime State Model, Observation Consistency, and Event/Trace Semantics.
