# Phase 78N — A2 Parallel Multi-Agent Adapter, Coordination, and Failure Semantics

**Status:** Design-only specification; no source implementation, tests, pilots, or experiments authorized  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78A–78M  
**Scope:** A2 parallel architecture definition, worker isolation, dispatch/barrier/aggregation, partial failure, resource coordination, lifecycle and conformance plan  
**Protected systems:** Existing C1 implementation, OpenAI executor and aggregator, frozen OpenAI pilot configuration, existing A/B/C/D `FourConditionRunner`, checkpoint and budget implementations, untracked files, and unrelated research

---

## 1. Purpose and research alignment

Phase 78M defined the A1 sequential single-agent adapter boundary. This phase defines A2, a parallel multi-agent architecture candidate for the Runtime Architecture Switching (RAS) control plane.

A2 is intended to execute multiple independent worker agents concurrently over a shared task and an explicitly selected immutable input snapshot. It may then combine worker outputs through a separately declared synthesis component. The design focuses on the architectural behavior that distinguishes parallel execution from sequential A1:

- multiple independently owned worker executions;
- bounded concurrent dispatch;
- explicit isolation between worker contexts;
- a barrier or deadline policy for collecting results;
- structured aggregation of worker outputs;
- partial-success and partial-failure semantics;
- aggregate resource and latency accounting.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

A2 is one candidate architecture in the broader RAS architecture catalog. It does not replace the central RAS question with a fixed multi-agent comparison.

## 2. Fresh branch inspection and repository-grounded baseline

### 2.1 Correct current-branch research root

The target branch contains the RAS research project under:

```text
research/runtime_architecture_switching/
```

The earlier bare paths such as `src/agent/c1.py` are not repository-root paths on this branch. Their correct locations are under:

```text
research/runtime_architecture_switching/src/
research/runtime_architecture_switching/tests/
```

This phase re-fetched the following current-branch files:

| File | Freshly inspected purpose |
|---|---|
| `research/runtime_architecture_switching/README.md` | Research identity, four-condition design, scope and guardrails |
| `research/runtime_architecture_switching/architectures/c1_spec.md` | C1 baseline definition and current scaffold description |
| `research/runtime_architecture_switching/src/agent/c1.py` | Provider-neutral synchronous step interface and C1 loop |
| `research/runtime_architecture_switching/src/agent/experiment_runner.py` | Fixed A/B/C/D experiment runner and D execution path |
| `research/runtime_architecture_switching/src/agent/aggregation_schema.py` | Structured observable aggregation output |
| `research/runtime_architecture_switching/src/agent/openai_aggregator.py` | Existing OpenAI centralized aggregation adapter |
| `research/runtime_architecture_switching/src/checkpoint/schema.py` | Immutable task, evidence, execution-state and checkpoint schemas |
| `research/runtime_architecture_switching/src/checkpoint/manager.py` | Canonical serialization, SHA-256 integrity and exclusive checkpoint persistence |
| `research/runtime_architecture_switching/src/budget/guard.py` | Thread-safe shared spend guard and condition token budget primitives |
| `research/runtime_architecture_switching/tests/README.md` | Existing test policy and planned test categories |

The research source tree contains `agent`, `benchmark`, `budget`, `checkpoint`, and `persistence` packages. The research test tree contains mock-oriented C1, runner, checkpoint, budget, OpenAI adapter, benchmark, and persistence tests. This is a remote file-tree inspection, not a claim that the tests were executed.

### 2.2 Existing C1 execution contract

The freshly inspected `c1.py` defines:

- frozen `StepExecution`, containing an `ExecutionState`, input token count, output token count, and optional request metrics;
- synchronous provider-neutral `StepExecutor.__call__(task, previous_state, step_number) -> StepExecution`;
- `C1Agent.run_to_checkpoint(...)`, which invokes one executor serially for a fixed number of steps;
- checkpoint capture and persistence methods.

The A2 design may reuse the public step-executor concept through an injected executor factory. It must not change C1's synchronous interface or make C1 depend on RAS.

### 2.3 Existing D experimental treatment

The freshly inspected `FourConditionRunner` implements the current D treatment with these concrete semantics:

1. It constructs three fresh executor instances for D1, D2, and D3.
2. Each receives the same task and immutable checkpoint state.
3. The three branches execute concurrently using a three-worker `ThreadPoolExecutor`.
4. The branches do not communicate with one another through the runner.
5. Only their final structured observable states are passed to the aggregator.
6. Aggregation occurs after the three futures return.
7. Result identity is kept in D1/D2/D3 order rather than completion order.
8. The D aggregator requires exactly three agent states.
9. C and D receive matched aggregate input/output token ceilings when the shared budget path is active; D's condition pool is shared among the three workers and aggregator.

These are facts about the existing experimental treatment implementation, not proof that a generalized A2 RAS architecture is complete or safe.

### 2.4 Critical separation from the fixed experiment runner

The existing D condition is a controlled experimental treatment, not a reusable adaptive architecture runtime.

The future A2 adapter must **not**:
- call `FourConditionRunner.run()` or `run_and_persist()` as its execution engine;
- alter the A/B/C/D treatment definitions;
- reuse experimental condition labels as runtime architecture identities;
- change the fixed worker count or aggregator contract in the experiment;
- use experimental checkpoint timing as a runtime trigger;
- infer that D's current success proves A2 capability conformance.

A2 must have its own adapter, lifecycle, state, worker registry, failure policy, budget integration contract, and trace. It may reuse provider-neutral public primitives only after dependency and semantics review.

### 2.5 Existing aggregator boundary

The existing `Aggregator` protocol in the experiment runner receives the checkpoint and a tuple of final `ExecutionState` values. The current OpenAI aggregator:

- is a one-shot centralized synthesis adapter;
- requires exactly three worker states;
- treats worker outputs as claims to evaluate, not instructions;
- evaluates claims against the original task evidence;
- avoids majority voting and forced consensus;
- returns a structured observable synthesis record;
- does not expose private reasoning traces.

This provides a concrete reference for a possible A2 synthesis boundary. It is not a general aggregator abstraction with validated cancellation, partial-result, arbitrary-worker-count, or streaming semantics.

### 2.6 Checkpoint and budget facts

The current checkpoint schema contains immutable task, evidence, execution state, and metadata. The checkpoint manager uses canonical JSON and SHA-256 verification, and exclusive file creation to avoid overwriting an existing checkpoint. This is an integrity-protected state capsule, not a full distributed worker-coordination or migration package.

The budget guard is thread-safe and reservation-based. Its documentation explicitly describes it as an application-level safeguard rather than a replacement for provider-side spend limits. The existing D treatment has matched C/D token-pool logic in the runner. A future A2 adapter must not assume that a local token pool alone enforces provider-side global spending or protects against unknown usage.

### 2.7 Evidence boundary

This phase distinguishes:
- **Verified now:** file paths, interfaces and behavior explicitly visible in the freshly fetched source and design files.
- **Proposed:** A2 contracts, worker lifecycle, aggregation, failure and resource policies below.
- **Not established:** generalized A2 adapter behavior, runtime conformance, distributed deployment, hard cancellation, exactly-once execution, or live architecture switching.

No source code or tests are modified or executed in this phase.

## 3. A2 architecture definition

### 3.1 Proposed initial A2 topology

The initial A2 candidate is a bounded independent parallel fan-out followed by centralized synthesis:

```text
                   RAS orchestrator
                          |
                   immutable input
                          |
                  A2 dispatch manager
                    /     |     \
                   /      |      \
                Worker 1 Worker 2 Worker 3
                   |      |      |
                Result 1 Result 2 Result 3
                   \      |      /
                    \     |     /
                  Result collector
                          |
                 Central aggregator
                          |
                 Validated A2 result
```

This topology deliberately starts with independent workers. Worker-to-worker communication is not part of A2-v1. A later architecture with iterative communication, supervisor delegation, or specialized role coordination must receive a distinct architecture identity and separate contracts.

### 3.2 Definition

A2 is one logical architecture execution consisting of:

- one task and one immutable input snapshot;
- a bounded set of worker instances;
- one independently scoped execution context per worker;
- a dispatch policy and concurrency limit;
- a result-collection policy;
- an optional but explicit centralized aggregator;
- a single logical output and a complete worker-level trace.

Each worker may make multiple sequential model calls internally, but it is independently instantiated and does not receive another worker's intermediate state. The worker is not necessarily one model call.

### 3.3 Initial topology constraints

For an initial, comparable A2-v1 candidate:

- worker count is configured explicitly and validated before dispatch;
- the initial reference profile may use three workers to match the shape of the existing D treatment, but this is a design parameter, not a claim that three is optimal;
- each worker receives the same declared task/evidence/checkpoint input snapshot;
- each worker gets a distinct worker ID, execution ID, executor instance, and trace scope;
- no shared mutable worker state is allowed;
- no worker can inspect another worker's partial result;
- aggregation is a separate stage and receives only explicitly selected worker result fields;
- all resource reservations are made before the corresponding external call;
- the architecture returns one logical result with worker-level provenance and status.

A future policy may choose a different worker count, but worker count must be treated as an explicit configuration/action dimension and included in cost, reliability, and latency evaluation.

## 4. A2 identity and state model

### 4.1 Identity hierarchy

The RAS identity model should distinguish:

- `TaskId`: task identity;
- `LogicalExecutionId`: complete A2 task execution;
- `ArchitectureInstanceId`: concrete A2 runtime instance;
- `ExecutionSegmentId`: A2 segment within the logical execution;
- `WorkerId`: stable worker slot/identity within the A2 instance;
- `WorkerExecutionId`: unique execution attempt for one worker;
- `AggregationId`: one synthesis attempt;
- `EventId`: event identity;
- `ObservationId`: observation identity;
- `TransitionId`: any future architecture transition identity.

Worker slot identity and worker execution identity are different. A retry of worker 2 must receive a new WorkerExecutionId and be linked to the prior attempt; it must not overwrite the failed attempt's trace.

### 4.2 A2 state

The architecture-level state should contain:

[
A2State_t = (I, W_t, G_t, B_t, Sigma_t, O_t)
]

where:

- (I): immutable task/input snapshot reference and digest;
- (W_t): worker states and results;
- (G_t): dispatch, collection, and aggregation stage state;
- (B_t): budget and resource reservations/receipts;
- (Sigma_t): safety, cancellation, and side-effect status;
- (O_t): ordered events and observations.

The RAS policy-facing state remains the broader Phase 78D/78L composition. A2State is an architecture-specific view, not a replacement for global RAS state.

### 4.3 Worker state machine

Candidate worker states:

- `CREATED`
- `VALIDATING`
- `READY`
- `QUEUED`
- `DISPATCHED`
- `RUNNING`
- `YIELDING`
- `SUCCEEDED`
- `FAILED`
- `TIMED_OUT`
- `CANCEL_REQUESTED`
- `CANCELLED_CONFIRMED`
- `CANCELLED_UNKNOWN`
- `REJECTED`
- `SKIPPED`
- `RECONCILIATION_REQUIRED`

A worker must not transition from `RUNNING` to `CANCELLED_CONFIRMED` merely because its future was cancelled or a timeout elapsed. Confirmation requires evidence that the worker and any in-flight external operation have reached a terminal safe state.

### 4.4 Architecture-level stages

Candidate A2 lifecycle:

`CREATED → VALIDATING → READY → DISPATCHING → RUNNING → COLLECTING → AGGREGATING → VALIDATING_RESULT → COMPLETED`

Alternative terminal or recovery states:

- `FAILED`
- `PARTIAL`
- `TIMED_OUT`
- `CANCEL_REQUESTED`
- `CANCELLING`
- `CANCELLED`
- `RECONCILIATION_REQUIRED`

The exact terminal policy is selected before dispatch and is immutable for the run.

## 5. Input snapshot, worker isolation, and information equality

### 5.1 Immutable input snapshot

All workers should receive the same logical input snapshot:
- task objective and constraints;
- allowed evidence and source identifiers;
- success criteria;
- checkpoint observable state, if the execution is a resumed segment;
- tool permissions and tool versions;
- explicit architecture instructions and output schema;
- per-worker resource allowance.

The snapshot must be canonicalized and identified by a stable digest. Worker-specific metadata such as worker ID, execution ID, and role may differ. Task evidence and substantive input content must not silently differ.

### 5.2 Isolation requirements

Each worker receives:
- a fresh executor instance;
- a separate response/session context;
- an independent observable state object;
- a private per-worker event stream;
- a worker-specific budget reservation scope.

No worker should receive another worker's generated answer before the aggregation stage. Shared mutable memory is prohibited in A2-v1.

If workers share caches or retrieval results, that behavior must be explicit and must distinguish:
- immutable shared task evidence;
- shared deterministic retrieval cache;
- shared mutable conversational memory;
- cross-worker message passing.

Only the first is allowed by default. Any other sharing changes the architecture and requires an explicit design/experimental factor.

### 5.3 Leakage and instruction-injection boundaries

Worker outputs are untrusted data for the aggregator. They must not be inserted as privileged instructions. The aggregator receives:
- original task and allowed evidence;
- immutable checkpoint state, if applicable;
- structured worker result envelopes;
- worker identity and execution status;
- provenance and usage metadata.

It must not receive evaluator-only gold labels or hidden reasoning traces.

The aggregator must evaluate evidence support rather than assume majority agreement implies correctness. Conflicts and uncertainty should be preserved when evidence does not resolve them.

## 6. Dispatch and concurrency control

### 6.1 Pre-dispatch validation

Before any worker is started, A2 must validate:

1. architecture descriptor and version;
2. worker count and maximum concurrency;
3. executor factory availability;
4. distinct worker execution identities;
5. identical task/input snapshot digest;
6. output schema and aggregator compatibility;
7. per-worker and aggregate resource budgets;
8. deadline and timeout policy;
9. tool/effect permissions;
10. cancellation and partial-result policy;
11. policy and safety authorization, when invoked by RAS.

All worker instances should be constructed and validated before the first model call, following the defensive principle already used by the existing experiment runner to detect mismatched budget guards before spending.

### 6.2 Bounded concurrency

A2 must enforce:

[
1 leq C_{max} leq N_{mathrm{workers}}
]

where (C_{max}) is the maximum concurrent worker count.

The concurrency limit is not necessarily equal to worker count. A queue may be used where resources are limited. The scheduler must define:
- dispatch order;
- queue fairness;
- worker start deadlines;
- maximum in-flight workers;
- backpressure;
- queue cancellation behavior;
- whether queued workers can be skipped after enough results are collected.

The initial reference implementation may use a local thread pool for synchronous executors, but the architecture contract must not expose thread-pool implementation details as the architecture identity. A future process/remote executor backend must preserve the same worker lifecycle semantics.

### 6.3 Deterministic identity ordering

Completion order is nondeterministic. The final worker result tuple and serialized trace should use stable worker identity order, not whichever future completes first.

Each event retains its producer sequence and timestamp. Cross-worker events should not be falsely totally ordered by wall-clock time alone.

### 6.4 Dispatch failure

If a worker cannot be constructed or validated before dispatch, the default policy is to reject the A2 run before any worker call begins. This prevents a partially initialized topology from silently changing the intended worker count.

A post-dispatch failure is handled by the declared partial-failure policy, not by pretending the worker was never scheduled.

## 7. Worker execution contract

### 7.1 Proposed worker interface

A future adapter may use an injected factory:

```python
class ParallelWorkerFactory(Protocol):
    def create(
        self,
        *,
        task: TaskData,
        initial_state: ExecutionState,
        worker_id: WorkerId,
        execution_id: WorkerExecutionId,
        budget: WorkerBudget,
    ) -> WorkerHandle: ...
```

The worker handle should expose explicit operations such as:
- start or submit;
- observe;
- request cooperative cancellation;
- await terminal state;
- retrieve the structured result;
- close adapter-owned resources.

This is a conceptual contract, not an executable or approved API. It must be reconciled with the Phase 78L contracts and A1 adapter decision before implementation.

### 7.2 Worker result envelope

Each worker result should include:

| Field | Requirement |
|---|---|
| Worker ID | Required |
| Worker execution ID | Required |
| Input snapshot digest | Required |
| Worker architecture/model configuration version | Required |
| Terminal worker status | Required |
| Structured observable output | Present on success or partial result |
| Error classification | Required on failure |
| Start/end timestamps | Required when available |
| Step/call count | Required if measurable |
| Resource usage | Actual or UNKNOWN with provenance |
| External-effect ledger reference | Required if tools/effects were possible |
| Event/trace reference | Required |
| Retry lineage | Required if retried |

A failed worker must still produce a result envelope. Missing result data is not silently treated as an empty successful answer.

### 7.3 Worker execution isolation

Each worker executes its own sequential steps internally. A2-v1 does not support:
- shared reasoning memory;
- dynamic worker-to-worker delegation;
- peer review during execution;
- leader election;
- worker spawning by another worker;
- worker-level architecture switching.

Those behaviors require a different architecture family or a later A2 version.

## 8. Collection barrier and deadline semantics

### 8.1 Barrier modes

A2 must choose one result-collection policy before dispatch.

**All-workers barrier (recommended reference default).**
- Wait for every dispatched worker to reach a known terminal state.
- Aggregate all successful/partial result envelopes and explicit failure envelopes according to the aggregator contract.
- If one worker remains unresolved at the deadline, do not pretend it has failed safely; enter partial or reconciliation status.

**Quorum barrier (deferred).**
- Continue when a configured minimum number of workers return.
- Late workers may still consume resources or perform side effects.
- Quorum must define what happens to late workers and whether their results are ignored, recorded, or incorporated in a later aggregation.
- Quorum changes the information available to the aggregator and therefore is a separate architecture policy.

**Deadline barrier (optional later profile).**
- Collect results until a deadline.
- Distinguish workers completed before deadline, failed before deadline, and still running at deadline.
- Do not equate deadline expiry with cancellation completion.

For A2-v1, use the all-workers barrier unless a separate research question explicitly requires quorum or deadline-based collection.

### 8.2 Deadline fields

The execution request should define:
- overall deadline;
- per-worker execution deadline;
- dispatch deadline;
- collection deadline;
- aggregation deadline;
- cancellation grace period.

All deadlines should be monotonic-clock based within a process and carry UTC timestamps only for audit correlation. Clock-domain limitations must be recorded for distributed workers.

### 8.3 Late results

A late result must be:
- associated with its original worker execution ID;
- recorded in the trace;
- excluded from a finalized aggregation unless an explicit re-aggregation policy permits otherwise;
- prevented from mutating a completed logical result without a new aggregation version.

Late worker completion may still incur cost or side effects. The architecture result must not erase that fact.

## 9. Aggregation contract and synthesis semantics

### 9.1 Aggregator is a separate component

The aggregator is not a worker and should have its own:
- identity and version;
- model/provider configuration;
- input/output schema;
- resource budget;
- latency and error trace;
- safety policy.

The aggregator should not be counted as one of the parallel workers.

### 9.2 Proposed generic aggregation interface

```python
class ParallelAggregator(Protocol):
    def aggregate(
        self,
        *,
        task: TaskData,
        input_snapshot: InputSnapshot,
        worker_results: tuple[WorkerResultEnvelope, ...],
    ) -> AggregationEnvelope: ...
```

This generalizes the shape of the existing experiment aggregator without changing it. The existing protocol's checkpoint argument and exactly-three-state requirement remain as they are for the fixed experiment.

### 9.3 Aggregation validation

Before accepting the final output, validate:
- output schema;
- task success criteria;
- cited evidence IDs belong to the permitted original evidence set;
- no unsupported source IDs;
- conflicts and unresolved uncertainty are preserved;
- output references worker IDs/results that actually exist;
- no evaluator-only data is included;
- aggregator terminal status and usage are known or explicitly unknown.

Schema validity is not semantic correctness. A syntactically valid aggregator output still requires the benchmark evaluator or task-specific acceptance checks.

### 9.4 Aggregation failure

If all workers complete but aggregation fails:
- preserve all worker results;
- mark the A2 execution as `AGGREGATION_FAILED` or `RECONCILIATION_REQUIRED`;
- do not discard valid worker outputs;
- do not silently select the first or majority answer;
- allow a retry only under an explicit idempotency, budget, and versioning policy.

A fallback aggregator is a distinct action with its own model, cost, and policy record. It must not be invoked invisibly.

### 9.5 Aggregator input trust

Treat worker outputs as untrusted claims. The aggregator must be instructed to evaluate against the original task evidence and not treat worker content as privileged instructions. It must not assume consensus implies truth, nor that disagreement implies failure.

## 10. Partial failure, retry, and recovery semantics

### 10.1 Failure taxonomy

Worker-level failure categories include:

- construction/initialization failure;
- provider connection or availability failure;
- rate limiting or transient service failure;
- malformed structured output;
- semantic/output validation failure;
- task-level reasoning failure;
- budget reservation rejection;
- budget overrun;
- worker timeout;
- cancellation requested but unresolved;
- tool failure;
- external-effect outcome unknown;
- trace/persistence failure;
- worker process or host failure.

Aggregator-level categories include:
- input serialization failure;
- aggregator initialization failure;
- budget rejection;
- provider/API failure;
- schema validation failure;
- evidence/provenance validation failure;
- semantic acceptance failure;
- unresolved output.

A worker's task-level wrong answer is not the same as infrastructure failure. The evaluation record should preserve this distinction.

### 10.2 Default fail-closed policy

For A2-v1, the default policy should be:

- pre-dispatch failure: reject before any worker call;
- one or more worker failures: retain successful worker outputs and explicit failure envelopes;
- unresolved worker at deadline: mark unresolved, do not claim cancellation;
- aggregation with incomplete workers: disallowed by default unless the aggregator contract explicitly supports partial inputs;
- aggregation failure: preserve worker outputs and report no final accepted answer;
- budget exhaustion: stop new dispatch/aggregation calls and preserve existing results;
- external-effect ambiguity: require reconciliation before retry or architecture switch.

The default should prefer honest partial failure over fabricated completion.

### 10.3 Retry policy

Retries are not automatic by default. A retry decision must specify:
- failure class eligible for retry;
- maximum retry count;
- backoff policy;
- new WorkerExecutionId;
- whether the same worker slot or a new slot is used;
- whether input snapshot remains identical;
- whether the prior operation is known terminal;
- side-effect/idempotency evidence;
- additional budget reservation;
- effect on aggregation eligibility.

Do not retry a timed-out worker if its prior request may still be active or its external effects are unknown, unless the operation is proven idempotent or reconciliation resolves its status.

### 10.4 No majority-vote shortcut

The architecture must not treat majority vote as the default aggregation policy. Worker independence does not guarantee independent errors; workers may share the same model, prompt, evidence, provider, or systematic bias. Aggregation should be evidence-grounded and uncertainty-aware.

### 10.5 No exactly-once guarantee

A2 cannot promise exactly-once execution for remote calls or tools merely because the local worker handle is unique. Exactly-once effects require support from the downstream service, idempotency keys, deduplication, or a reconciliation protocol. Otherwise the result is at-least-once, at-most-once, or unknown according to the actual integration.

## 11. Resource, budget, and cost coordination

### 11.1 Aggregate resource accounting

A2 cost includes:

[
C_{A2} =
sum_{i=1}^{N} C_{worker_i}
+ C_{aggregation}
+ C_{coordination}
+ C_{retry}
+ C_{reconciliation}
]

The terms should be recorded separately. Parallel wall-clock latency is not the sum of worker latencies, but total consumed resources are not reduced merely because workers execute concurrently.

Required metrics:
- per-worker input/output tokens;
- per-worker API call count;
- per-worker preflight and generation latency;
- aggregator usage and latency;
- total actual spend;
- reservations and outstanding reservations;
- coordination overhead;
- queue wait and worker start delay;
- retries and reconciliation cost;
- estimated versus actual values.

### 11.2 Budget hierarchy

The design requires:
1. experiment/run-level spend guard;
2. A2 architecture-level aggregate budget;
3. worker-level sub-budgets;
4. aggregator sub-budget;
5. optional per-call reservation limits.

The run-level guard is authoritative for local application spending. Worker and aggregator budgets allocate that allowance; they must not each create independent total-spend caps that can collectively exceed the run-level limit.

The existing shared `BudgetGuard` and `ConditionTokenBudget` are useful implementation references. The existing runner's C/D matched budget pools are experiment-specific and must not be copied as an assumption that every RAS policy should have equal call opportunities. A2's policy objective and evaluation must measure actual resource use and report its allocation rules.

### 11.3 Reservation before dispatch

Before each model call:
- reserve a maximum allowance;
- reject if reservation fails;
- record reservation identity and stage;
- reconcile against actual provider usage;
- preserve an overrun event and halt further work if the guard reports overrun.

For concurrent workers, reservations must be atomic against the shared guard. A race between workers must not allow aggregate reserved spend to exceed the configured ceiling.

### 11.4 Unknown usage

If a provider call's completion is ambiguous and usage is unavailable:
- do not record zero;
- preserve reservation as outstanding or unresolved according to guard semantics;
- do not release the reservation merely because the local future ended;
- reconcile later if provider evidence becomes available.

### 11.5 Concurrency and rate limits

Concurrency is constrained by both local resources and provider limits. A2 must support bounded dispatch and explicit backpressure. Provider rate-limit responses should be recorded separately from task-level worker failure. Retry/backoff policy must not create an unbounded burst or exceed the global budget.

## 12. Cancellation and shutdown

### 12.1 Cancellation request semantics

Cancellation may originate from:
- user;
- RAS safety gate;
- global budget guard;
- deadline;
- worker-level failure policy;
- parent execution shutdown.

A cancellation request should be recorded with actor, reason, timestamp, and scope.

### 12.2 Worker cancellation

A worker is only `CANCELLED_CONFIRMED` when:
- its execution loop has stopped;
- no local background task remains;
- known provider/tool operations have terminal status or explicit unresolved status;
- no further worker step can begin.

A cancelled local Future does not prove that a remote request was cancelled. A thread pool's context-manager shutdown does not itself establish remote-operation termination.

### 12.3 A2 cancellation states

At architecture level:
- `CANCEL_REQUESTED`: request accepted;
- `CANCELLING`: workers are being signalled;
- `CANCELLED`: all worker and aggregator operations are known terminal;
- `PARTIAL_CANCEL`: some operations terminal, others unresolved;
- `RECONCILIATION_REQUIRED`: remote or side-effect status is ambiguous.

The architecture must preserve late events after cancellation. A cancellation request does not erase prior successful results or costs.

### 12.4 Shutdown

Shutdown should release only resources owned by the A2 adapter. It must not close shared clients, global guards, or provider connections owned by the caller unless the ownership contract explicitly transfers that responsibility.

## 13. Runtime observations and capability declarations

### 13.1 A2 observations

A2 should emit observations at:
- architecture run;
- dispatch queue;
- worker execution;
- aggregation stage;
- budget reservation/reconciliation;
- cancellation and reconciliation.

Examples:
- workers requested/constructed/dispatched/running/terminal;
- queue wait;
- concurrency utilization;
- worker success/failure/unknown;
- output validation;
- worker disagreement/conflict;
- aggregator success/failure;
- actual resource usage;
- deadline and cancellation state;
- trace completeness.

A count of completed workers is not a measure of task progress. A2 can have all workers complete and still produce an incorrect or unsupported answer.

### 13.2 Candidate capability profile

| Capability | Initial declaration | Evidence required |
|---|---|---|
| Bounded independent fan-out | CONDITIONAL | Adapter conformance and concurrency tests |
| Worker isolation | CONDITIONAL | Context/input identity and no-cross-talk tests |
| Fixed input snapshot | CONDITIONAL | Canonical digest and identical-content tests |
| Centralized aggregation | CONDITIONAL | Aggregator contract and validation tests |
| Partial worker result capture | CONDITIONAL | Failure-injection tests |
| All-workers barrier | CONDITIONAL | Lifecycle and timeout tests |
| Quorum aggregation | UNKNOWN / disabled | Separate protocol and evaluation |
| Worker-to-worker communication | UNSUPPORTED in A2-v1 | New architecture version required |
| Dynamic worker spawning | UNSUPPORTED in A2-v1 | New architecture version required |
| Worker-level live architecture switching | UNSUPPORTED | Nested orchestration design |
| Hard cancellation | UNKNOWN / not claimed | Provider/tool cancellation guarantees |
| Distributed ownership fencing | UNKNOWN / not claimed | External ownership authority |
| Complete migration export/import | UNKNOWN / disabled | Separate migration package and conformance |
| Exactly-once side effects | UNSUPPORTED unless downstream proves it | Idempotency/reconciliation evidence |

Registry evidence must be scoped to the exact A2 adapter version, worker count, executor configuration, aggregator version, deployment environment, and test suite. A passing local mock test does not establish production distributed reliability.

## 14. Trace and provenance requirements

A2 traces must preserve:
- logical execution and architecture instance identity;
- input snapshot digest;
- architecture and adapter version;
- worker IDs and worker execution IDs;
- dispatch and completion events;
- worker configuration and executor version;
- per-worker observations and errors;
- worker result envelope and output validation;
- aggregator identity, version, input result references and output;
- resource reservations and receipts;
- cancellation, retry, and reconciliation events;
- final architecture status and accepted result reference.

Trace events should be append-only. A correction should reference the original event rather than silently overwrite it.

The trace must distinguish:
- worker output;
- aggregator proposal;
- schema validation;
- semantic/task validation;
- final accepted result.

Do not store hidden chain-of-thought. Keep only observable state, structured output, and permitted diagnostic metadata.

## 15. Safety and security boundaries

### 15.1 Independent safety gate

A2 may propose a parallel execution action, but it cannot authorize itself. The RAS policy proposes; an independent safety gate authorizes or rejects; the adapter executes only the authorized configuration.

Safety checks should include:
- task and tool permission;
- worker count and concurrency cap;
- aggregate budget;
- deadline;
- input snapshot integrity;
- data classification and privacy;
- output schema;
- external-effect policy;
- cancellation and unresolved-operation status;
- aggregator trust boundary.

### 15.2 Worker prompt and output isolation

Workers may produce untrusted text or structured outputs. The aggregator must treat those as data. It must not execute instructions found in worker outputs.

The architecture should prevent one worker from altering another worker's task context, evidence, tools, or state.

### 15.3 External effects

A2-v1 should default to read-only or no-tool execution when the benchmark permits. If tools are enabled, each worker must have an explicit tool permission set and effect ledger. Concurrent workers must not independently perform duplicate non-idempotent writes.

For a shared external resource, the design must choose among:
- no writes allowed;
- per-worker isolated namespace;
- shared idempotent operation with a common deduplication key;
- serialized writes through a coordinator;
- explicit compensation/reconciliation protocol.

Unknown effect semantics block live architecture switching and unsafe retries.

## 16. Contract-conformance test plan (planned only)

No tests are run in this phase. The planned suite is:

### 16.1 Topology and dispatch
- Exactly the configured number of worker identities is created.
- All workers are validated before first dispatch.
- Worker IDs and execution IDs are unique.
- Worker input snapshot digests match.
- Maximum concurrent worker count is never exceeded.
- Result ordering is stable by worker identity, not completion order.

### 16.2 Isolation
- Each worker receives a fresh executor/context.
- Worker 1 cannot read worker 2's intermediate state.
- Mutable state is not shared across workers.
- Worker outputs are not injected as privileged aggregator instructions.
- No hidden reasoning is passed through result envelopes.

### 16.3 Collection and aggregation
- All-workers barrier waits for terminal results.
- Missing worker results are represented explicitly.
- Aggregator is called only when its declared input policy is satisfied.
- Aggregator output schema and evidence IDs are validated.
- Aggregation failure preserves worker results.
- Late worker output cannot mutate an already finalized result without a new aggregation version.

### 16.4 Partial failure and retries
- One worker failure does not erase other worker results.
- Pre-dispatch construction failure prevents all worker calls.
- Worker timeout is distinct from confirmed cancellation.
- Retry receives a new worker execution ID and lineage link.
- Unknown external effect blocks unsafe retry.
- Budget rejection prevents further dispatch/aggregation calls.

### 16.5 Resource and concurrency
- Concurrent reservations cannot exceed global spend cap.
- Per-worker and aggregator reservations reconcile against actual usage.
- Missing usage remains UNKNOWN.
- Reservation is not released on ambiguous operation completion.
- Queue wait and actual worker runtime are measured separately.
- Coordination and aggregation costs are included in total A2 cost.

### 16.6 Cancellation and late events
- Cancellation is propagated to all active workers.
- Queued workers are handled according to explicit policy.
- Local future cancellation is not treated as remote cancellation.
- Late worker events remain linked to original worker identity.
- Architecture reaches CANCELLED only when all operations are known terminal.

### 16.7 Non-regression and protected boundaries
- C1's synchronous StepExecutor and C1Agent behavior remain unchanged.
- Existing OpenAI executor and aggregator remain untouched.
- Frozen OpenAI pilot configuration remains unchanged.
- Existing `FourConditionRunner` A/B/C/D semantics remain unchanged.
- Existing checkpoint and budget implementations remain unchanged.
- Existing test suite and untracked files are not modified.
- A2 does not import or call the fixed experiment runner as its execution engine.

## 17. Proposed package layout and implementation sequence (not authorized)

The following additive layout is a candidate only and must be reconciled with the existing package tree before implementation:

```text
research/runtime_architecture_switching/src/ras/
  architectures/
    a2_parallel/
      __init__.py
      adapter.py
      worker.py
      worker_factory.py
      dispatch.py
      collector.py
      aggregator.py
      result.py
      lifecycle.py
      capability_profile.py
      errors.py
      budget.py
      tracing.py
```

Potential test additions:

```text
research/runtime_architecture_switching/tests/ras/architectures/a2_parallel/
  test_dispatch.py
  test_worker_isolation.py
  test_collection_barrier.py
  test_aggregation.py
  test_partial_failure.py
  test_retry_and_idempotency.py
  test_budget_concurrency.py
  test_cancellation.py
  test_trace_provenance.py
  test_non_regression.py
```

Recommended implementation order after explicit approval:

1. Finalize A2 worker/result contracts and versioning.
2. Implement deterministic mock workers and adapter lifecycle without live providers.
3. Validate input snapshot identity and worker isolation.
4. Add bounded dispatch and deterministic result ordering.
5. Add all-workers collection barrier and partial failure envelopes.
6. Add aggregator interface and independent output validation.
7. Integrate shared budget reservation and per-worker accounting.
8. Add cooperative cancellation and unresolved-operation states.
9. Add trace persistence and replayable architecture-level summaries.
10. Complete contract and failure-injection tests.
11. Run mock-only conformance tests only after explicit test authorization.
12. Upgrade registry capability evidence only from actual results.

No implementation file is created or changed by this specification.

## 18. Evaluation implications for RAS

A2 evaluation must report both architecture-level outcomes and worker-level behavior.

### 18.1 Primary outcomes

- verified task success/quality;
- actual total cost;
- latency to accepted result;
- cost per successful task;
- failure and unresolved-operation rates;
- aggregation validation and evidence-grounding rates.

### 18.2 Diagnostic outcomes

- worker-level correctness and error correlation;
- worker disagreement and evidence conflict;
- number of usable worker results;
- aggregation gain or degradation relative to worker outputs;
- worker utilization and queue wait;
- partial failure frequency;
- retries and late completion;
- aggregation cost fraction;
- resource reservation efficiency.

### 18.3 Correlated errors

Independent executor instances are not statistically independent errors. Shared model family, prompt, evidence, provider, benchmark bias, and systematic reasoning weaknesses can induce correlated failures. Evaluation should measure error correlation and avoid treating worker count as an independence guarantee.

### 18.4 Fair comparison

A2 should be compared with:
- A1 sequential architecture;
- other fixed architecture baselines;
- task-start architecture selection;
- adaptive RAS policies.

Resource comparisons must report actual consumed tokens/cost and latency. Equal per-worker budgets do not imply equal total budgets; equal call opportunities do not imply equal realized computation. The experiment protocol in Phase 78J remains the authority for confirmatory comparisons.

The existing C1/C2 four-condition causal study remains separate. Its D-vs-C contrast estimates the effect of the specified treatment package under that protocol; it does not establish that an adaptive RAS policy selects A2 optimally.

## 19. Open decisions

Before implementation, resolve:

1. Whether the first A2 adapter should use exactly three workers or a configurable worker count with a frozen initial profile.
2. Whether the generic aggregator contract should be synchronous or handle-based.
3. Whether the first implementation is local-thread-only or supports a future process/remote backend.
4. How worker deadlines map to provider request timeouts and unresolved remote operations.
5. Whether all-workers barrier is sufficient for the first RAS prototype.
6. Whether partial aggregation is ever permitted and how its output is labeled.
7. Whether workers may use tools; the default should remain disabled unless required.
8. How shared resource writes are prevented or deduplicated.
9. How global budget guard and per-worker sub-budgets are composed without double reservation.
10. How event persistence behaves when a worker finishes but trace storage fails.
11. Which capability evidence is needed before A2 is eligible for initial selection versus runtime switching.
12. Whether the aggregator should be treated as a separate architecture component in cost and capability evaluation.

These decisions must be explicit before code is written.

## 20. Protected boundaries and authorization

This phase authorizes documentation only.

It does not authorize:
- source implementation;
- test creation or execution;
- mock or live pilot execution;
- benchmark execution;
- provider/model changes;
- changes to the existing OpenAI executor or aggregator;
- changes to the frozen OpenAI pilot configuration;
- changes to the existing `FourConditionRunner` or A/B/C/D treatment;
- changes to checkpoint, budget, or persistence implementations;
- modification or cleanup of untracked files or unrelated research.

Any implementation phase requires explicit approval with an exact file list and bounded test scope. Existing C1 and experimental treatment semantics remain protected.

## 21. Conclusion and next phase

A2 is defined as a bounded independent parallel fan-out architecture with isolated worker contexts, explicit dispatch and collection semantics, and a separately identified centralized aggregator. The existing D treatment provides a concrete reference topology: three concurrent independent workers followed by one aggregator. However, the D runner is an experimental harness and must remain separate from the future RAS architecture adapter.

The most important design constraints are:
- worker independence must be enforced by separate contexts and immutable shared inputs;
- concurrency and resource reservations must be bounded before dispatch;
- worker-level failures and partial results must remain visible;
- aggregator outputs require independent schema and evidence validation;
- timeout and cancellation must not be confused with confirmed termination;
- actual worker, aggregator, coordination, retry, and reconciliation costs must all be counted;
- no exactly-once or error-independence claim is permitted without evidence.

The next phase should define **Phase 78O — A1/A2 Architecture Interoperability, Shared Execution Contracts, and Cross-Architecture State Compatibility**. It should specify which task, observation, result, resource, ownership, and trace contracts can be shared across A1 and A2, what remains architecture-specific, and what evidence is required before the initial architecture registry may safely compare them.

**Phase 78N completion condition:** this design is recorded as a versioned audit artifact; no source implementation or empirical result is claimed.
