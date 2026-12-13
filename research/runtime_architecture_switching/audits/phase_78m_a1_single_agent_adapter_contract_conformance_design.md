# Phase 78M — A1 Single-Agent Architecture Adapter and Contract-Conformance Design

**Status:** Design-only specification; no source implementation, tests, pilots, or experiments authorized  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78A–78L  
**Scope:** A1 single-agent adapter boundary, lifecycle mapping, capability evidence, checkpoint/export distinction, conformance plan  
**Protected systems:** Existing C1 implementation, provider-specific executors, OpenAI executor and aggregator, frozen OpenAI pilot configuration, fixed four-condition experiment runner, checkpoint implementation, budget controls, untracked files, and unrelated research

---

## 1. Purpose

Phase 78L specified provider-neutral RAS contracts and a metadata-only architecture registry. This phase defines the first concrete architecture adapter candidate: **A1, a sequential single-agent architecture**.

The adapter is intended to make an existing single-agent execution primitive visible to a future RAS control plane through explicit lifecycle, observation, capability, and result contracts. It is not a new agent implementation and must not change the behavior of the existing C1 executor.

The design must answer:

1. Which existing single-agent behaviors can be wrapped without semantic changes?
2. How should a synchronous step executor map to RAS execution handles and events?
3. Which lifecycle operations are genuinely supported, conditionally supported, or unknown?
4. What can safely be observed or checkpointed?
5. What is required before A1 can participate in live architecture switching?
6. How should adapter conformance be tested before registry evidence is upgraded?

The central RAS research question remains unchanged:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

A1 is one candidate architecture within that study. Its adapter is infrastructure for the RAS research, not a change in research scope.

## 2. Fresh repository inspection and evidence limitations

### 2.1 Current-branch inspection result

The following paths were requested from GitHub on the target branch during this phase:

| Requested path | Result | Interpretation |
|---|---|---|
| `src/agent/c1.py` | 404 | Current content/location not verified |
| `src/checkpoint/schema.py` | 404 | Current content/location not verified |
| `src/checkpoint/manager.py` | 404 | Current content/location not verified |
| `src/agent/experiment_runner.py` | 404 | Current content/location not verified |
| `src/budget/guard.py` | 404 | Current content/location not verified |
| `src/README.md` | 404 | Current content/location not verified |

The directory-like path `tests` is not a file and cannot be used with the file-fetch operation; no test inventory is claimed from that request.

### 2.2 Verified design context

The Phase 78L design artifact was fetched successfully from this branch. It records the previously inspected architecture boundary as:

- a provider-neutral synchronous `StepExecutor` protocol;
- a `StepExecution` result contract;
- a C1 sequential agent implementation;
- frozen checkpoint-oriented Pydantic models and a checkpoint manager;
- a fixed A/B/C/D experiment runner that is not the adaptive RAS orchestrator.

Those are prior audit findings recorded in Phase 78L, not a claim that the corresponding source files were freshly re-read in this phase. The source paths must be located and re-audited before implementation.

### 2.3 Evidence classification

This document distinguishes:

- **Verified in this phase:** Phase 78L file exists on the target branch; the listed source-path fetches returned 404.
- **Previously recorded audit finding:** synchronous C1 boundary and checkpoint/fixed-runner characteristics described in Phase 78L.
- **Proposed design:** interfaces, lifecycle mappings, capability declarations, and tests specified below.
- **Not established:** current source paths, current implementation details, runtime guarantees, and any conformance result.

No missing source content is reconstructed from memory or inferred from the Phase 78L design alone.

## 3. A1 scope and non-goals

### 3.1 In scope

A1 represents a single sequential execution path that invokes one step executor at a time. Its adapter may:

- translate a RAS execution request into the existing single-agent request shape;
- expose a stable RAS execution handle;
- emit lifecycle and step-result events;
- provide observations derived from explicit execution results and timestamps;
- support pause requests at a documented safe step boundary, if the underlying loop can expose that boundary without changing its semantics;
- report resource usage only when an authoritative measurement source exists;
- expose a result and an explicit terminal status.

### 3.2 Explicitly out of scope

A1 does not, by itself, provide:

- parallel, hierarchical, or specialized multi-agent execution;
- runtime policy decisions;
- architecture selection;
- model/provider selection;
- a migration protocol;
- distributed ownership fencing;
- exactly-once tool execution;
- rollback or compensation of external effects;
- hidden reasoning or chain-of-thought extraction;
- a guarantee that an in-flight provider or tool call can be interrupted;
- an assumption that a checkpoint is a complete migration package.

The adapter must not invoke the fixed four-condition runner as an A1 implementation. That runner is an experimental treatment harness, not a general-purpose architecture lifecycle API.

## 4. Adapter boundary and dependency rules

The proposed adapter belongs in a separate RAS package, for example:

```text
src/ras/
  architectures/
    a1_single_agent/
      __init__.py
      adapter.py
      handle.py
      event_mapper.py
      capability_profile.py
      errors.py
```

This is a proposed layout only. It must be reconciled with the current branch tree before any files are created.

Dependency direction:

```text
RAS contracts
     ↑
A1 adapter
     ↑
Existing provider-neutral single-agent interface
     ↑
Existing C1 implementation and executor
```

The adapter may depend on the existing public C1/step-executor interface after its exact current location and import contract are verified. The reverse dependency is prohibited: C1 must not import RAS modules.

The adapter must not import or modify:

- OpenAI-specific executor implementations;
- the existing aggregator;
- frozen pilot configuration;
- fixed four-condition runner internals;
- checkpoint persistence internals as a substitute for an explicit migration API.

The adapter should use narrow interfaces and injected dependencies. It should not reach into private C1 fields or infer execution state from mutable implementation internals.

## 5. Proposed A1 architecture descriptor

The registry descriptor is metadata, not executable behavior.

| Field | Proposed value or rule |
|---|---|
| Architecture ID | `a1.single_agent.sequential` |
| Architecture family | `single_agent` |
| Execution topology | One active sequential worker |
| Coordination topology | No inter-agent coordination |
| Execution granularity | One step at a time, subject to verified C1 semantics |
| Provider binding | Injected executor; no provider hard-coding |
| State model | Task input plus explicitly observable step outputs |
| Concurrency | One active step per logical A1 execution unless proven otherwise |
| Pause boundary | Between completed steps only, if adapter can safely control the loop |
| Migration support | UNKNOWN until full export/import and ownership semantics are implemented and validated |
| External-effect guarantees | UNKNOWN unless each tool/effect adapter supplies explicit semantics |
| Runtime switching eligibility | Disabled by default pending safety and migration evidence |

The descriptor must include a version and evidence metadata. A registry must not treat a declared capability as empirically validated.

## 6. Mapping synchronous execution to the RAS lifecycle

### 6.1 Design principle

A synchronous step executor does not automatically implement a fully asynchronous lifecycle. The adapter must not pretend that a synchronous method supports pause, cancellation, streaming events, or interruption merely because the RAS contract defines those operations.

The initial design should preserve the existing synchronous execution boundary and add a narrow wrapper around it.

### 6.2 Proposed adapter interface

The following is an interface sketch, not production code:

```python
class A1SingleAgentAdapter:
    def create(self, request: ExecutionRequest) -> ExecutionHandle: ...
    def run_until_boundary(
        self, handle: ExecutionHandle
    ) -> Sequence[ExecutionEvent]: ...
    def observe(self, handle: ExecutionHandle) -> RuntimeObservation: ...
    def request_pause(self, handle: ExecutionHandle) -> PauseRequestResult: ...
    def get_result(self, handle: ExecutionHandle) -> ExecutionResult: ...
    def cancel(self, handle: ExecutionHandle) -> CancellationResult: ...
```

The method names and return types must be reconciled with the final Phase 78L contracts before implementation. This sketch intentionally omits `export_state`, `stage_import`, and `activate`: those operations must not be exposed as supported until their semantics exist.

### 6.3 Lifecycle mapping

| RAS lifecycle concept | A1 adapter behavior | Initial support status |
|---|---|---|
| Create | Validate request and create adapter-owned handle | Proposed |
| Initialize | Bind the injected executor and establish local run state | Conditional on existing construction semantics |
| Start | Begin sequential execution | Conditional on a verified call boundary |
| Run | Invoke one or more existing steps without altering their order | Candidate supported behavior |
| Observe | Return explicit status and available step/result metadata | Conditional on observable fields |
| Pause request | Set a cooperative pause flag | Conditional |
| Quiesce | Reach a boundary after the current step has returned | Conditional |
| Export | Produce a complete, versioned migration package | Unsupported/unknown |
| Stage import | Restore portable state into a non-owner target | Unsupported/unknown |
| Activate | Acquire authoritative execution ownership | Unsupported/unknown |
| Resume | Continue from an explicitly supported safe state | Unknown until resume semantics verified |
| Cancel | Request cooperative cancellation | Conditional; no hard-stop guarantee |
| Shutdown | Release adapter-owned resources | Conditional on resource ownership |

### 6.4 Synchronous wrapper versus asynchronous bridge

Two possible integration shapes are considered:

**Option A — Synchronous adapter (recommended first).**

- The RAS caller invokes the adapter at explicit step boundaries.
- Each invocation performs a bounded amount of synchronous work.
- The adapter returns events accumulated during that invocation.
- Pause is observed between steps, not during a running step.
- The adapter does not claim non-blocking behavior.

Advantages: preserves the existing execution model, easier to reason about, and avoids introducing an unverified concurrency layer.

Limitations: a long-running step blocks the caller; deadline enforcement cannot imply interruption; event delivery is bounded by the return boundary.

**Option B — Async bridge (deferred).**

- A dedicated worker executes the synchronous loop.
- A thread-safe event channel forwards observations to an async consumer.
- Pause/cancel requests are cooperative signals checked at safe boundaries.
- Worker lifecycle and exception propagation are explicit.

This option introduces thread ownership, synchronization, shutdown, backpressure, and cancellation complexity. It must not be introduced merely to make the adapter appear to satisfy an async protocol. It requires a separate design decision and dedicated tests.

**Decision for this phase:** specify the synchronous wrapper as the first implementation candidate. Keep any async bridge as a separately approved extension.

## 7. Execution handle and identity mapping

Each A1 run should preserve the RAS identity hierarchy:

- `TaskId`: stable identity of the task.
- `LogicalExecutionId`: identity of the complete task attempt across any future architecture segments.
- `ArchitectureInstanceId`: identity of this concrete A1 adapter instance.
- `ExecutionSegmentId`: identity of the A1 segment.
- `EventId`: unique event identity.
- `ObservationId`: unique observation identity.
- `ArchitectureVersion`: version of the A1 descriptor and adapter contract.

The handle must not reuse a task ID as an execution ID. Repeated attempts on the same task require distinct logical execution IDs.

Proposed handle contents:

| Field | Requirement |
|---|---|
| Handle ID | Unique, opaque, stable for this adapter run |
| Task ID | Required |
| Logical execution ID | Required |
| Segment ID | Required |
| Architecture instance ID | Required |
| Architecture descriptor version | Required |
| Current lifecycle status | Required |
| Created/started/updated timestamps | Required when available |
| Last completed step index | Optional, explicitly defined |
| Last event sequence | Required for ordered event emission |
| Cancellation/pause request state | Explicit; not inferred from terminal status |
| Ownership epoch | Required only when an authoritative ownership service exists; never fabricated |

The adapter must not generate a pretend ownership epoch or fencing token when no authoritative owner exists.

## 8. Event model and ordering

### 8.1 Candidate event types

- `A1_CREATED`
- `A1_STARTED`
- `A1_STEP_STARTED`
- `A1_STEP_COMPLETED`
- `A1_STEP_FAILED`
- `A1_PAUSE_REQUESTED`
- `A1_PAUSED_AT_BOUNDARY`
- `A1_CANCEL_REQUESTED`
- `A1_CANCELLED_AT_BOUNDARY`
- `A1_COMPLETED`
- `A1_FAILED`
- `A1_STATUS_UNKNOWN`

Events should contain event ID, logical execution ID, segment ID, architecture instance ID, monotonic per-handle sequence, event type, producer timestamp, and a typed payload. Provider response text should not be copied into traces unless the task/evidence policy explicitly allows it.

### 8.2 Ordering guarantees

The adapter may guarantee monotonically increasing sequence numbers for events it emits within one handle, provided event creation is serialized. It must not claim global ordering across independent runs.

Wall-clock timestamps alone are insufficient to establish causal order. A late event must be associated with its originating handle and step, not silently applied to a newer execution.

### 8.3 Event failure

If event persistence or delivery fails, the adapter must distinguish:
- execution failed;
- event delivery failed;
- execution outcome is known but trace is incomplete;
- execution outcome is unknown.

It must not convert an observability failure into a false task failure or report a complete audit trace when events were dropped.

## 9. Safe pause, quiescence, and cancellation

### 9.1 Safe pause boundary

The only initially acceptable pause point is after the current step has returned and before the next step begins.

A pause request during a provider call or tool call is a request, not proof of pause. The adapter should report:
- `REQUESTED`: signal accepted;
- `PENDING_BOUNDARY`: current step has not returned;
- `PAUSED`: safe boundary reached and no new step will start;
- `REJECTED`: request cannot be honored;
- `UNKNOWN`: state cannot be established.

### 9.2 Quiescence

A1 may report quiescence only when:
1. no step invocation is active;
2. no adapter-owned background work remains;
3. no next step can begin without an explicit resume/run command;
4. any known tool/provider operation has a terminal or explicitly unresolved status.

A timeout does not establish quiescence. If an operation may still be running, the state is `UNKNOWN` or `RECONCILIATION_REQUIRED`, not `PAUSED`.

### 9.3 Cancellation

Cancellation is cooperative unless the underlying executor and tool/provider interfaces offer a verified hard-cancellation contract.

The adapter must distinguish:
- cancellation requested;
- cancellation observed at a safe boundary;
- cancellation completed;
- operation outcome unknown.

A cancellation timeout must never be interpreted as proof that a side effect did not occur.

## 10. State visibility and checkpoint boundary

### 10.1 Observable state only

A1 observations may include:
- task and execution identifiers;
- completed step count or index, if authoritative;
- explicit step status;
- validated task/evidence references;
- timestamps;
- explicit error categories;
- measured resource counters, when supplied by an authoritative accounting layer;
- pause/cancel request state;
- known external-effect records.

The adapter must not expose hidden model reasoning or invent intermediate progress estimates from token count, elapsed time, or number of generated messages.

### 10.2 Checkpoint is not migration

The checkpoint artifacts described in prior audits are useful persistence foundations, but checkpoint capture and architecture migration are different operations.

A checkpoint may preserve selected task and execution artifacts. A migration package additionally requires, at minimum:
- complete and versioned task state;
- pending and in-flight operation classification;
- validated completed work and remaining work;
- evidence provenance;
- tool and external-effect ledger;
- idempotency information;
- resource/budget state;
- source execution history;
- ownership and fencing metadata;
- integrity and schema compatibility information.

Until these are available and validated, A1 must not advertise portable migration export/import.

### 10.3 Export support decision

Initial registry declaration:

| Capability | Declaration |
|---|---|
| Sequential execution | SUPPORTED only after adapter conformance |
| Step-boundary observation | CONDITIONAL until source interface verified |
| Cooperative pause | CONDITIONAL |
| Quiescence | CONDITIONAL and boundary-limited |
| Checkpoint capture | UNKNOWN pending current-path audit |
| Complete migration export | UNKNOWN / not enabled |
| Migration import | UNKNOWN / not enabled |
| Ownership fencing | UNSUPPORTED unless separate authority is integrated |
| External-effect reconciliation | UNKNOWN |
| Hard cancellation | UNSUPPORTED unless underlying guarantees are proven |

No capability should be marked `EMPIRICALLY_VALIDATED` before the corresponding tests and evidence are actually produced.

## 11. External effects and tool semantics

A1 must not assume that single-agent execution is side-effect free. A step may call tools, mutate a remote system, send a message, write a file, or trigger an irreversible operation.

Before live switching is permitted, every external operation must have a declared effect model:
- read-only;
- idempotent write;
- non-idempotent write;
- compensatable;
- irreversible;
- unknown.

For each operation, record operation identity, invocation status, result status, idempotency key where supported, and evidence source. A timed-out tool call with unknown completion must remain unresolved.

A1 does not provide compensation simply by retaining a checkpoint. Recovery and compensation remain separate mechanisms.

## 12. Resource accounting

The adapter should forward resource measurements from an authoritative budget/accounting component rather than calculate cost from generated text length alone.

Required distinctions:
- estimated versus actual usage;
- reservation versus consumption;
- cumulative counter versus per-step delta;
- provider-reported usage versus locally measured usage;
- execution cost versus coordination/migration/recovery overhead.

A1 should emit resource observations only with units, source, measurement interval, and confidence/quality metadata. Missing usage is `UNKNOWN`, not zero.

The adapter must not bypass or duplicate existing budget controls. Current budget integration remains unverified until its source path and contract are located on this branch.

## 13. Failure and error taxonomy

The adapter should map underlying failures into typed RAS errors without erasing the original cause:

| Error class | Meaning | Required handling |
|---|---|---|
| Invalid request | Request violates contract | Reject before execution |
| Executor unavailable | Injected executor cannot be used | Fail initialization |
| Step execution failure | A step returns or raises a failure | Emit failure event with step identity |
| Observation unavailable | Runtime status cannot be established | Preserve UNKNOWN |
| Pause unsupported | Safe boundary cannot be guaranteed | Reject or defer pause |
| Cancellation unresolved | Operation may still be active | Reconciliation required |
| Trace persistence failure | Event evidence incomplete | Mark trace degradation |
| Resource accounting unavailable | Usage cannot be measured | Preserve UNKNOWN; do not use zero |
| State integrity failure | State/checkpoint validation fails | Fail closed for migration |
| Ownership unavailable | No authoritative owner/fencing proof | Disallow live transfer |

The adapter may retain the original exception as a local diagnostic object, but serialized traces must use safe, bounded, structured error details and must not leak secrets.

## 14. Capability evidence and registry lifecycle

A1 capability claims should move through evidence states:

1. `DECLARED`: documented by adapter author.
2. `CONTRACT_TESTED`: conformance suite passes against the declared contract.
3. `EMPIRICALLY_VALIDATED`: behavior validated under a defined benchmark and environment.
4. `EXPIRED`: evidence is stale after material implementation/environment change.
5. `DISPUTED`: observed evidence conflicts with the declaration.

The registry must preserve evidence provenance, adapter version, contract version, test-suite version, environment, date, and scope. A successful sequential execution test does not validate pause, cancellation, checkpoint portability, or migration.

Registry snapshots used for a run must be immutable. A running execution should not silently change architecture capability metadata mid-run.

## 15. Contract-conformance test plan (planned only)

No tests are run in this phase. The following is the proposed suite.

### 15.1 Construction and identity

- Valid request produces a unique handle.
- Task ID and logical execution ID remain distinct.
- Repeated task attempts receive distinct execution IDs.
- Architecture descriptor and version are attached to the handle.
- Invalid or incomplete request is rejected before invoking the executor.

### 15.2 Sequential execution semantics

- Step order matches the existing C1 behavior.
- No two A1 steps execute concurrently for one handle.
- Step result mapping preserves success/failure and observable outputs.
- Adapter does not alter prompt, provider, aggregation, or retry behavior.
- Adapter exceptions do not silently convert a failed step into success.

### 15.3 Event and observation semantics

- Event sequence is strictly increasing per handle.
- Every event maps to the correct logical execution and segment.
- Late events cannot mutate a different handle.
- Missing, stale, conflicted, and unknown observations remain distinct.
- Trace-delivery failure is surfaced without fabricating execution outcome.

### 15.4 Pause and quiescence

- Pause requested during a step is pending until the step returns.
- No subsequent step starts after a successful pause boundary.
- Pause is rejected if the implementation cannot establish a safe boundary.
- Timeout does not imply quiescence.
- A1 reports UNKNOWN when a provider/tool operation may still be active.

### 15.5 Cancellation and failure injection

- Cancellation request is distinct from cancellation completion.
- An unresolved operation remains unresolved after timeout.
- Step failure emits the correct terminal state and event.
- Adapter shutdown does not claim an in-flight external operation was stopped.
- Repeated cancellation requests are idempotent at the adapter control boundary.

### 15.6 State and migration boundaries

- Checkpoint data is not accepted as a migration package without explicit conversion and validation.
- Unknown schema versions fail closed.
- Integrity mismatch blocks import.
- Migration/export/import capabilities remain disabled until separate conformance tests exist.
- No ownership token is fabricated.

### 15.7 Resource accounting

- Missing usage remains UNKNOWN.
- Cumulative usage is not double-counted as a per-step delta.
- Reservations and consumption remain separate.
- Provider-reported and locally measured usage retain source attribution.

### 15.8 Non-regression

- Existing C1 behavior remains unchanged.
- Existing OpenAI executor and aggregator remain untouched.
- Frozen pilot configuration remains unchanged.
- Fixed four-condition runner remains unchanged and separate.
- Existing checkpoint and budget modules remain unchanged.
- Untracked and unrelated research files remain untouched.

## 16. File-by-file implementation plan (not authorized)

After source paths are located and exact contracts are re-audited, a future implementation proposal may include:

| Proposed file | Responsibility | Dependency |
|---|---|---|
| `src/ras/architectures/a1_single_agent/adapter.py` | Adapter boundary and lifecycle orchestration | RAS contracts, verified C1 interface |
| `handle.py` | Adapter-owned handle state and lifecycle guards | RAS execution contracts |
| `event_mapper.py` | Map step outcomes to RAS events | RAS event contracts |
| `capability_profile.py` | Conservative A1 capability declaration | Registry contracts |
| `errors.py` | Typed adapter errors | RAS error taxonomy |
| `tests/ras/architectures/a1_single_agent/test_adapter_contract.py` | Contract conformance | Adapter |
| `test_lifecycle.py` | Pause/cancel/terminal lifecycle | Adapter |
| `test_event_mapping.py` | Event identity and ordering | Event mapper |
| `test_non_regression.py` | Verify protected behavior remains unchanged | Existing public interfaces |

This table does not authorize creation of these files. Exact package layout, test conventions, and source interfaces must be verified first.

## 17. Acceptance criteria for a future A1 implementation

A1 should be considered ready for registry use only when all applicable criteria are met:

1. Current source paths and public interfaces have been freshly inspected.
2. Adapter is additive and does not modify C1 or provider-specific code.
3. Sequential step semantics are preserved.
4. Handle identity and event ordering are deterministic within a run.
5. Observation fields have explicit provenance and unknown semantics.
6. Pause is supported only at a proven safe boundary.
7. Cancellation does not claim interruption without evidence.
8. External effects and unresolved operations are represented explicitly.
9. Resource usage is sourced from authoritative accounting.
10. Checkpoint and migration package remain distinct.
11. Migration/export/import and live switching are disabled until ownership and state-transfer guarantees are independently validated.
12. Contract and non-regression tests pass in an explicitly authorized implementation phase.
13. Registry evidence is scoped to the exact adapter version and test environment.
14. No protected component or unrelated work is modified.

Passing A1 conformance does not validate the RAS policy, action-value estimator, safety gate, or end-to-end architecture switching.

## 18. Open decisions

Before implementation, resolve:

- Where the current C1 and checkpoint modules live on this branch.
- Whether the current C1 loop exposes a clean between-step control boundary.
- Whether step execution can return partial state safely.
- Whether the adapter can be synchronous end-to-end or needs a worker bridge.
- Which events are persisted and what durability guarantees exist.
- How tool calls expose idempotency and completion state.
- Which component is authoritative for execution ownership.
- Whether the checkpoint manager can expose a stable public read-only API.
- How resource usage is reconciled with the existing budget guard.
- Which A1 capabilities are required for the first shadow-mode RAS prototype.
- Whether A1 should support only fresh task-start execution initially, with all resume/migration capabilities disabled.

These decisions must be answered with current source inspection or explicit engineering decisions, not assumptions.

## 19. Protected boundaries and authorization

This phase authorizes documentation only.

It does not authorize:
- source-code edits;
- test creation or execution;
- pilot execution;
- benchmark runs;
- provider changes;
- migration or live architecture switching;
- modification of the fixed four-condition runner;
- changes to OpenAI-specific executor, aggregator, or frozen pilot configuration;
- cleanup, reset, or overwrite of untracked files.

Any implementation phase must receive explicit approval with a bounded file list and test scope. Existing protected components must remain untouched.

## 20. Conclusion and next phase

A1 is the lowest-complexity architecture candidate for connecting the RAS contract layer to an existing sequential executor. The safe initial design is a separate synchronous adapter that preserves step semantics, emits explicit lifecycle events, and reports only observable state.

The key boundary is that **wrapping sequential execution does not create migration capability**. Pause is boundary-limited, cancellation is cooperative, and checkpoint capture is not equivalent to portable state transfer. Without verified external-effect semantics and authoritative ownership fencing, A1 must not participate in live architecture switching.

The immediate prerequisite is to locate and re-audit the current C1, checkpoint, runner, budget, and test files on this branch. Once that is complete, the next design phase should define **A2 Parallel Multi-Agent Architecture Adapter and Coordination/Failure Semantics**, while keeping A2 independent of the fixed four-condition experimental runner.

**Phase 78M completion condition:** this design is recorded as a versioned audit artifact; no implementation or experimental claim is made.
