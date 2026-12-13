# Phase 78O — A1/A2 Architecture Interoperability, Shared Execution Contracts, and Cross-Architecture State Compatibility

**Status:** Design-only specification; no source implementation, tests, pilots, or experiments authorized  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78A–78N  
**Scope:** Shared A1/A2 contract semantics, architecture-specific state, normalized observations and results, resource comparability, ownership boundaries, transition compatibility, registry evidence, and conformance plan  
**Protected systems:** Existing C1 implementation, OpenAI executor and aggregator, frozen OpenAI pilot configuration, fixed A/B/C/D `FourConditionRunner`, checkpoint and budget implementations, untracked files, and unrelated research

---

## 1. Purpose and research alignment

Phases 78M and 78N define two different architecture adapters:

- **A1:** sequential single-agent execution;
- **A2:** bounded parallel multi-agent execution with isolated workers and centralized aggregation.

A runtime architecture selector cannot compare or switch between A1 and A2 safely if each adapter reports progress, completion, cost, state, or failure in incompatible ways. At the same time, forcing both architectures into one flattened state representation would hide material differences: A1 has one active worker context, while A2 has multiple worker executions, a collection barrier, and an aggregation stage.

This phase defines the interoperability boundary: a common execution envelope with architecture-specific extensions. It specifies which concepts must have identical meanings across adapters, which details remain native to each architecture, and what evidence is required before the registry can compare their capabilities.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

A1/A2 interoperability is a prerequisite for credible RAS evaluation, not a change in the research question. It is not an implementation approval.

## 2. Fresh branch inspection and evidence baseline

The following current-branch files were freshly fetched for this design:

| File | Evidence used |
|---|---|
| `research/runtime_architecture_switching/audits/phase_78l_core_contracts_architecture_registry_implementation_design.md` | Core contract catalogue, identity model, registry and capability semantics |
| `research/runtime_architecture_switching/audits/phase_78m_a1_single_agent_adapter_contract_conformance_design.md` | A1 lifecycle, synchronous adapter constraints, checkpoint boundary and capability claims |
| `research/runtime_architecture_switching/audits/phase_78n_a2_parallel_multi_agent_adapter_coordination_failure_design.md` | A2 worker, dispatch, collection, aggregation, failure and resource semantics |
| `research/runtime_architecture_switching/README.md` | Research identity and existing four-condition experimental design |
| `research/runtime_architecture_switching/src/agent/c1.py` | Frozen synchronous `StepExecutor` protocol, `StepExecution`, and C1 execution behavior |
| `research/runtime_architecture_switching/src/agent/experiment_runner.py` | Existing fixed A/B/C/D treatment implementation and three-worker D execution |
| `research/runtime_architecture_switching/src/checkpoint/schema.py` | Immutable task, evidence, observable execution state, and checkpoint models |
| `research/runtime_architecture_switching/src/budget/guard.py` | Reservation-based shared spend guard and accounting semantics |

### 2.1 Repository-grounded facts

The inspected source confirms:

1. C1 exposes a synchronous provider-neutral step executor returning a frozen `StepExecution`.
2. C1 executes a serial sequence of steps and can capture an observable checkpoint at a caller-selected fixed step.
3. The checkpoint schema stores task/evidence and observable execution state; it does not define a complete cross-architecture migration package.
4. The experiment runner's D treatment constructs three independent workers, runs them concurrently, then aggregates their final observable states.
5. The existing D treatment is fixed experimental code, not a generalized A2 runtime adapter.
6. The budget guard is reservation-based and thread-safe, but remains an application-level safeguard rather than a provider-side spend limit.

### 2.2 Evidence limitations

This audit is based on the listed remotely fetched source and design documents. It does not establish that A1/A2 adapters have been implemented, that cross-architecture migration works, or that any adapter has passed conformance tests. No local test suite was run.

The README describes the existing controlled C1-to-D experiment. That experiment must remain distinct from the broader adaptive RAS policy study. The D-vs-C contrast does not establish the value of a general runtime architecture selector.

## 3. Interoperability design principles

### 3.1 Shared meaning, not identical internal structure

A1 and A2 must share stable semantics for:
- task identity and task requirements;
- logical execution identity;
- architecture identity and version;
- execution segment identity;
- event and observation provenance;
- terminal status and result acceptance;
- resource usage and budget reservations;
- external-effect status;
- ownership and state version;
- trace references and policy visibility.

They do not need identical internal state or identical algorithms.

### 3.2 Common envelope with typed architecture-specific payload

Every adapter should expose a common envelope:

[
E_t = (I, T, A, L, S, O, R, X, V)
]

where:

- (I): identity and version metadata;
- (T): task and requirement reference;
- (A): architecture descriptor and instance;
- (L): lifecycle and execution status;
- (S): architecture-specific state reference;
- (O): normalized observations;
- (R): resource and budget accounting;
- (X): external-effect and ownership status;
- (V): trace and schema version references.

The state field (S) is a tagged union or typed reference, not a lossy shared dictionary. An A1 state cannot be parsed as A2 state merely because both contain a text answer. The common envelope exposes shared semantics while preserving architecture-specific state.

### 3.3 No semantic coercion

The following conversions are prohibited unless an explicit, validated mapping exists:
- number of completed workers → task progress;
- number of completed steps → percentage of task completion;
- worker success → logical execution success;
- aggregation completion → accepted task result;
- checkpoint integrity → migration compatibility;
- local cancellation request → confirmed operation termination;
- unknown usage → zero cost;
- equal token ceiling → equal realized compute;
- same task ID → same state version;
- same output schema → equivalent answer quality.

### 3.4 Versioned contracts

Every shared and architecture-specific payload must carry a schema version. Compatibility is defined by an explicit compatibility declaration, not by silently accepting extra fields or attempting best-effort coercion.

## 4. Shared identity and execution hierarchy

### 4.1 Shared identity dimensions

Both architectures use the following identities:

| Identity | Shared meaning |
|---|---|
| TaskId | Stable task identity |
| LogicalExecutionId | One end-to-end attempt to solve the task |
| ArchitectureId | Stable architecture family identifier |
| ArchitectureVersion | Version of architecture semantics |
| ArchitectureInstanceId | Concrete runtime instance |
| ExecutionSegmentId | One contiguous architecture execution segment |
| EventId | Unique event identity |
| ObservationId | Unique observation identity |
| ActionProposalId | Proposed RAS action identity |
| TransitionId | Architecture transition identity |
| PolicyVersion | Runtime policy version |
| SchemaVersion | Contract schema version |

Architecture-native identities remain distinct:

- A1: sequential step identity, executor invocation identity, and step sequence.
- A2: worker slot identity, worker execution identity, aggregation identity, and worker event sequence.

### 4.2 Logical execution versus architecture segment

A logical execution may contain one or more architecture segments:

[
mathcal{E} = (e_1, e_2, ldots, e_k)
]

Each segment has exactly one architecture identity and version. The logical execution ID remains stable across segments. A switch creates a new segment and transition record; it must not overwrite the source segment.

For an A1-to-A2 transition:
- source A1 segment remains in the trace;
- A2 receives a new segment identity;
- worker execution IDs are newly allocated;
- the source state snapshot and its digest are retained;
- the transition record links source and target segments.

For an A2-to-A1 transition:
- A2 worker and aggregation outcomes remain individually traceable;
- A1 receives a new segment identity and a deliberately selected, validated input state;
- the target A1 must not receive an unlabelled concatenation of worker outputs as if it were canonical task state.

### 4.3 Identity uniqueness and retry lineage

Retries do not reuse execution identities. A retry creates a new attempt ID with an explicit parent/retry relationship. Worker slot identity may persist within one A2 instance, but every worker attempt has a new WorkerExecutionId.

## 5. Shared task and requirement contract

### 5.1 Canonical task definition

The shared task contract should contain:
- task ID and schema version;
- objective and natural-language request;
- explicit constraints and forbidden actions;
- success criteria and acceptance tests;
- allowed evidence references and content digest;
- permitted tool/effect capabilities;
- deadline and budget envelope;
- data classification and retention policy;
- task-specific progress measurement definition, if available.

The same canonical task digest must be used by A1 and A2 when they are compared on the same task. Architecture-specific instructions may differ only when those instructions are declared as part of the architecture treatment and included in the experimental/policy trace.

### 5.2 Requirement graph

Task progress should be represented through a requirement graph or equivalent typed requirement structure, not inferred from architecture-specific activity.

Candidate requirement states:
- NOT_STARTED
- IN_PROGRESS
- BLOCKED
- COMPLETED_UNVERIFIED
- VALIDATED
- ACCEPTED
- REJECTED
- UNKNOWN

Each requirement carries:
- stable requirement ID;
- dependency references;
- validation method;
- evidence references;
- status;
- confidence/uncertainty metadata;
- provenance and observation time.

A1 and A2 can report different activity but must map their evidence to the same task requirements. A worker completing a subtask does not mark a requirement VALIDATED unless its validation rule is satisfied.

### 5.3 Progress comparability

Progress is a task-level estimate derived from requirement state and evidence, with calibration and uncertainty. Architecture-specific counters are diagnostic:
- A1 steps and executor calls;
- A2 workers, worker steps, aggregation stage.

These counters must never be substituted directly for common task progress.

## 6. Shared lifecycle and terminal-state semantics

### 6.1 Common lifecycle envelope

The common execution lifecycle should expose:
- CREATED
- VALIDATING
- READY
- RUNNING
- PAUSE_REQUESTED
- QUIESCING
- PAUSED
- COMPLETING
- COMPLETED
- FAILED
- CANCEL_REQUESTED
- CANCELLING
- CANCELLED
- TIMED_OUT
- PARTIAL
- RECONCILIATION_REQUIRED

Not every architecture supports every state transition. A capability declaration must indicate supported, unsupported, conditional, or unknown operations. A shared enum does not imply all adapters implement every state.

### 6.2 Terminal status is not acceptance

The execution lifecycle status and task-result acceptance are separate dimensions.

For example:
- A1 can complete its configured steps but produce an unvalidated answer.
- A2 can complete every worker and aggregation but still produce unsupported claims.
- A2 can be PARTIAL even if one worker has a useful output.
- Either architecture can be FAILED while still preserving valid intermediate evidence.

The final result envelope should include:
- execution status;
- result availability;
- validation status;
- task acceptance status;
- unresolved operation status;
- confidence/uncertainty and provenance.

### 6.3 Cancellation and timeout

Both architectures must distinguish:
- cancellation requested;
- local execution stopped;
- provider/tool operation terminal;
- operation outcome unknown;
- all resources reconciled.

A timeout is an observation about a deadline, not proof that a remote request stopped.

## 7. Shared observation model and architecture-specific telemetry

### 7.1 Common observation envelope

Each observation should include:
- observation ID;
- task and logical execution IDs;
- architecture instance and segment IDs;
- producer identity;
- source event ID;
- measurement name and typed value;
- unit and aggregation semantics;
- event time and ingestion time;
- producer sequence or causal predecessor;
- epistemic class: MEASURED, DERIVED, ESTIMATED, DECLARED, UNKNOWN;
- quality: VALID, STALE, MISSING, CONFLICTED, INVALID;
- provenance and schema version.

### 7.2 Common normalized observations

A1 and A2 should expose comparable observations for:
- elapsed wall-clock time;
- task requirement status;
- validated progress and remaining-work estimate;
- execution health and failure class;
- current and cumulative resource usage;
- outstanding reservations;
- deadline status;
- external-effect status;
- state integrity and freshness;
- result validation and acceptance;
- trace completeness.

### 7.3 A1-specific observations

A1 retains native metrics:
- current step number;
- completed step sequence;
- step executor invocation count;
- per-step latency and usage;
- sequential loop status;
- current observable execution state.

### 7.4 A2-specific observations

A2 retains native metrics:
- worker count requested, constructed, queued, running, and terminal;
- per-worker execution status;
- queue wait and worker runtime;
- concurrency utilization;
- worker result validation;
- worker disagreement and evidence conflict;
- collection barrier state;
- aggregation status and latency;
- per-worker and aggregator resource usage.

### 7.5 Normalization rules

A normalized observation must preserve the original native observation reference. Derived metrics must record their formula and source IDs. If an architecture cannot produce a metric, the value is UNKNOWN or NOT_APPLICABLE with a reason; it is never silently imputed as zero.

A1's single active worker and A2's multiple worker statuses cannot be reduced to a single generic worker count without retaining architecture-native detail.

## 8. Shared result and evidence contract

### 8.1 Common result envelope

Both architectures should return a versioned result envelope containing:
- logical execution and segment identity;
- architecture identity/version;
- structured output;
- output schema version;
- evidence references;
- requirement coverage;
- validation status;
- acceptance status;
- uncertainty and limitations;
- usage/resource summary;
- trace references;
- external-effect summary.

### 8.2 A1 result mapping

A1's final observable state and provisional answer are candidate source material for the common result envelope. They are not automatically accepted. Supporting evidence IDs must be checked against the task's allowed evidence set. Remaining tasks and uncertainties remain visible.

### 8.3 A2 result mapping

A2's common result is the validated aggregation output, accompanied by worker-level result envelopes. Worker outputs remain separate artifacts. The aggregator must not overwrite their provenance or make disagreement disappear.

### 8.4 Evidence provenance

Evidence references must resolve to:
- original task evidence;
- permitted tool outputs;
- validated intermediate results;
- worker output artifacts;
- aggregation claims.

A synthesized claim should identify its supporting evidence and, where relevant, the worker artifacts from which it was derived. Worker agreement alone is not evidence support.

### 8.5 Output equivalence

Same output schema does not establish semantic equivalence. Evaluation must compare both outputs against the same task-specific criteria and evidence. The RAS policy may use only online-available validation signals; hidden gold labels remain evaluation-only.

## 9. Resource accounting and cost comparability

### 9.1 Common resource record

Resource records should expose:
- resource type and unit;
- scope: logical execution, segment, worker, aggregation, provider request;
- reserved amount;
- actual amount;
- outstanding/unknown amount;
- pricing/model version when relevant;
- measurement source;
- start/end time;
- reconciliation status.

### 9.2 Architecture-specific accounting

A1 cost includes sequential executor requests and any adapter coordination overhead.

A2 cost includes:
[
C_{A2} = sum_i C_{worker_i} + C_{aggregation}
+ C_{dispatch} + C_{coordination} + C_{retry} + C_{reconciliation}
]

The common logical-execution cost is the sum of all architecture segments and transition overhead. Do not double-count the same provider request at worker and architecture levels; use references and roll-ups with explicit aggregation rules.

### 9.3 Reservations and actual usage

A1 and A2 must use the same semantic definitions for reservation, actual usage, outstanding usage, and unknown usage. A reservation is not actual spend. An unresolved request is not zero usage. A provider-reported usage receipt should be linked to the reservation it reconciles.

The current shared spend guard can inform a future adapter integration, but this specification does not authorize changes to it.

### 9.4 Fairness and resource budgets

A fair comparison must state which resource constraint is held fixed:
- maximum total spend;
- maximum total input/output tokens;
- maximum wall-clock deadline;
- maximum provider calls;
- or a predeclared combination.

Equal per-worker limits do not equalize A1 and A2 total budgets. Equal token ceilings do not guarantee equal realized compute or quality. All actual usage and latency must be reported.

## 10. Shared ownership, state integrity, and external effects

### 10.1 Logical execution ownership

At most one architecture segment may hold authority to advance the canonical logical task state at a time. A2's internal worker concurrency is subordinate to the A2 architecture instance; it does not mean multiple architecture segments own the task simultaneously.

Worker-local scratch/results are not automatically canonical task state. The aggregator or another declared acceptance boundary must promote validated output into the A2 segment result.

### 10.2 Ownership record

A future ownership record should contain:
- logical execution ID;
- active segment and architecture instance;
- owner epoch/fencing token;
- state version and checkpoint version;
- lease/heartbeat status where applicable;
- pending transition ID;
- idempotency namespace;
- external-effect reconciliation status.

Neither current C1 checkpoint capture nor the fixed D runner establishes distributed fencing. Do not claim ownership transfer is implemented.

### 10.3 State integrity

Every transferable state artifact should carry:
- schema version;
- canonical serialization version;
- content digest;
- producer architecture and version;
- source logical execution and segment IDs;
- state version;
- evidence references;
- creation time and provenance.

A valid digest establishes integrity of the serialized artifact, not semantic compatibility or authenticity of its producer.

### 10.4 External-effect ledger

Both architectures must record tool or external effects with:
- effect ID;
- originating segment and worker/request;
- idempotency key where supported;
- request and outcome status;
- confirmation source;
- compensation/reconciliation state.

A2's concurrent workers increase the risk of duplicate effects. The default should be no non-idempotent writes unless serialized or protected by downstream deduplication. A1 and A2 must use the same effect-status vocabulary.

## 11. Cross-architecture state compatibility and migration

### 11.1 Compatibility is directional

Compatibility must be evaluated as a directed relation:

[
Compat(A_i, S, A_j) in
{COMPATIBLE, TRANSFORMABLE, INCOMPATIBLE, UNKNOWN}
]

A1-to-A2 compatibility does not imply A2-to-A1 compatibility. A2-to-A2 compatibility across versions is also version-dependent.

### 11.2 A1 to A2

A1's observable state may be used as a shared immutable input to independent A2 workers if:
- task and evidence digests match;
- state schema is recognized;
- checkpoint integrity is verified;
- completed work is distinguished from validated requirements;
- provisional answer, assumptions, uncertainties, and remaining tasks remain explicitly labelled;
- the A2 adapter maps the state without silently promoting unverified content to accepted truth.

This is input compatibility, not a claim that A1's in-flight execution can be atomically migrated to A2.

### 11.3 A2 to A1

A2-to-A1 requires an explicit state-selection/normalization step. Candidate inputs include:
- validated aggregator result;
- selected worker outputs with provenance;
- validated requirement graph;
- unresolved conflicts and uncertainty;
- pending work;
- external-effect ledger and resource summary.

The target A1 must not receive all worker contexts as one undifferentiated transcript. The transformation must state which artifacts are canonical, provisional, rejected, or unresolved.

### 11.4 Migration package versus checkpoint

A checkpoint is a persisted execution snapshot. A migration package is a transfer contract that additionally accounts for:
- architecture lifecycle and in-flight operations;
- ownership and fencing;
- pending tool/provider operations;
- external effects;
- resource reservations;
- target capability validation;
- transfer provenance and compatibility report.

Neither the existing checkpoint schema nor an A2 result envelope alone constitutes a migration package.

### 11.5 Quiescence and transition boundary

A1 can potentially pause at a safe sequential step boundary if the adapter proves that no operation remains in flight. A2 requires all relevant worker operations to reach a known safe state, or to be explicitly carried as unresolved with a supported transfer mechanism. The initial A2-v1 design does not claim portable in-flight worker migration.

Until both source quiescence and target state compatibility are validated, the registry must not mark live A1↔A2 switching as supported.

### 11.6 Two-phase ownership transfer

Any future live switch requires:
1. prepare: validate compatibility, reserve resources, request source quiescence, export and seal state, stage target without execution authority;
2. commit: atomically advance ownership epoch, activate target with the new fencing token, verify source fencing and target ownership;
3. reconcile: resolve ambiguous commit, pending calls, side effects, and resource reservations.

If an authoritative ownership service or downstream fencing is unavailable, live switch remains disabled. A restart from a durable, validated checkpoint is not equivalent to atomic live migration.

## 12. Capability registry interoperability

### 12.1 Shared capability vocabulary

The registry should distinguish at least:
- task class/requirement support;
- sequential execution;
- bounded parallel execution;
- worker isolation;
- aggregation;
- pause/quiescence;
- checkpoint capture;
- state export/import;
- migration compatibility;
- external-effect handling;
- cancellation guarantees;
- budget enforcement;
- trace completeness;
- deployment constraints.

### 12.2 Capability evidence dimensions

Every capability declaration should include:
- support state: SUPPORTED, UNSUPPORTED, CONDITIONAL, UNKNOWN;
- evidence class: DECLARED, CONTRACT_TESTED, EMPIRICALLY_VALIDATED, EXPIRED, DISPUTED;
- adapter and architecture version;
- tested configuration and environment;
- evidence artifact/test reference;
- validity scope and expiry/revalidation conditions.

Evidence must be scoped. An A2 mock worker test does not prove remote-worker cancellation. An A2 three-worker test does not prove arbitrary worker counts. An A1 local step-boundary pause does not prove provider request cancellation.

### 12.3 Feasibility is not utility

The registry may establish that A1 or A2 is feasible for a task under declared constraints. It must not rank utility or predict task success merely from capability declarations. Utility estimation and policy selection remain separate layers.

### 12.4 Unknown blocks unsafe transitions

If required state compatibility, cancellation, ownership, effect, or budget capability is UNKNOWN, the corresponding live transition is not FEASIBLE. Unknown should not be converted to conditional support without an explicit condition and evidence.

## 13. A1/A2 comparison matrix

| Dimension | A1 sequential | A2 parallel |
|---|---|---|
| Internal execution | One sequential executor context | Multiple independent worker contexts |
| Native unit | Step | Worker execution plus aggregation |
| Concurrency | One active step sequence | Bounded worker fan-out |
| Intermediate sharing | Sequential state carried step-to-step | No worker-to-worker sharing in A2-v1 |
| Result synthesis | One executor's observable state | Separate centralized aggregator |
| Partial completion | Step-level incomplete state | Worker-level partial results and barrier |
| Main coordination overhead | Sequential orchestration | Dispatch, collection, aggregation |
| Main failure surface | Executor/step/loop | Worker, scheduler, barrier, aggregator |
| Native progress counters | Steps and requirement evidence | Workers, worker stages, aggregation |
| Cost composition | Sequential requests | Worker requests plus aggregator and coordination |
| Pause boundary | Between safe steps, if proven | Requires worker quiescence and collection state |
| Migration readiness | Not established | Not established |
| External effects | Must be explicitly tracked | Must additionally prevent concurrent duplicate effects |

This matrix is descriptive, not a claim that either architecture is better. The RAS policy must use task-specific utility and uncertainty rather than a static assumption that parallelism is superior.

## 14. Interoperability failure modes and required behavior

| Failure | Required behavior |
|---|---|
| Task digest mismatch | Reject comparison/transition |
| Unknown schema version | Reject or quarantine; no best-effort coercion |
| Missing progress evidence | Report UNKNOWN |
| Worker result not terminal | Preserve unresolved status |
| Aggregator output lacks provenance | Do not accept as canonical |
| A1 provisional state mistaken for validated state | Reject promotion |
| A2 worker outputs flattened without lineage | Reject migration package |
| Resource usage double-counted | Mark accounting invalid and reconcile |
| Unknown external effect | Block unsafe retry/switch |
| Source cancellation not confirmed | Keep source operation unresolved |
| Target cannot represent required state | Mark INCOMPATIBLE |
| Ownership authority unavailable | Disable live transfer |
| Trace persistence incomplete | Mark trace incomplete; do not claim auditability |
| Capability evidence expired | Re-evaluate before selection |

## 15. Contract-conformance and compatibility test plan (planned only)

No tests are run in this phase. The proposed suite is:

### 15.1 Shared contract tests
- Both adapters emit valid common identity and version envelopes.
- Logical execution identity remains stable across architecture segments.
- Segment, worker, aggregation, event, and observation identities are unique.
- Unknown, missing, stale, invalid, and not-applicable values remain distinct.
- Event ordering preserves producer sequence and causal references.

### 15.2 Task and progress compatibility
- Same task produces identical canonical task digest across A1/A2.
- Both adapters map evidence to the same requirement IDs.
- Step count and worker count never become task progress without a validated estimator.
- Unverified completion is not promoted to VALIDATED or ACCEPTED.

### 15.3 Result and provenance tests
- A1 and A2 results map to the common result envelope.
- A2 worker and aggregator provenance is preserved.
- Evidence references resolve to permitted artifacts.
- Invalid or unsupported claims are not accepted solely because output schema is valid.
- Evaluation-only labels never enter runtime observations.

### 15.4 Resource accounting tests
- Reservations, actual usage, outstanding usage, and unknown usage have common semantics.
- Worker and aggregator costs roll up once to the architecture and logical execution.
- A1/A2 cost totals do not double-count provider receipts.
- Unknown usage is not zero.
- Budget exhaustion prevents further calls.

### 15.5 Compatibility and migration tests
- A1-to-A2 input compatibility validates task/evidence/state digest.
- A2-to-A1 transformation preserves worker lineage and unresolved conflict.
- Incompatible schema/version is rejected.
- Checkpoint integrity is not mistaken for migration readiness.
- Source quiescence is required before ownership transfer.
- Target is staged as non-owner before commit.
- Ambiguous commit enters reconciliation.
- Source is fenced before target resumes canonical execution.

### 15.6 Non-regression tests
- Existing C1 sync interface remains unchanged.
- Existing OpenAI executor/aggregator and frozen pilot remain unchanged.
- Existing A/B/C/D runner remains unchanged and is not imported as A2 runtime engine.
- Checkpoint and budget implementations remain unchanged.
- Untracked and unrelated research files remain untouched.

## 16. Proposed implementation sequence (not authorized)

Implementation should be staged only after explicit approval and exact file scope.

**M1 — Shared envelope and serializers**
- Add provider-neutral shared identity, status, observation, result, and resource contracts.
- Add schema-version and canonical serialization rules.
- Keep architecture-specific payloads typed and separate.

**M2 — A1/A2 adapter conformance**
- Implement adapters behind the common envelope.
- Map native A1/A2 events without changing their underlying execution semantics.
- Add mock-only conformance tests.

**M3 — Normalization and comparison**
- Add requirement-progress mapping and common resource roll-up.
- Add capability evidence records and registry compatibility checks.
- Keep utility estimation out of the registry.

**M4 — Offline compatibility validation**
- Test A1-to-A2 and A2-to-A1 state transformations on immutable artifacts.
- Reject unsupported in-flight state.
- No live ownership transfer.

**M5 — Shadow-mode integration**
- Only after earlier conformance evidence and separate authorization, allow RAS to observe A1/A2 envelopes and propose decisions without executing switches.

Live architecture switching requires a separate gate and explicit authorization after ownership, fencing, quiescence, side-effect, and migration evidence exists.

## 17. Open research and engineering decisions

1. Whether shared contracts should use Pydantic models or dataclasses, given existing checkpoint Pydantic conventions and the need for immutable serialization.
2. Whether task requirement graphs are mandatory for all benchmark tasks or a typed optional capability.
3. Which progress estimator can be calibrated across architecture families without privileging A1 steps or A2 worker counts.
4. Whether aggregation output should be the only canonical A2 result or whether a separately validated worker result can satisfy some task classes.
5. How to compare architecture utility when latency and cost constraints conflict.
6. How to account for correlated worker errors and shared model/provider failure.
7. Whether A2 should expose worker-level pause as a capability or only whole-architecture cooperative quiescence.
8. Which state fields can be transformed A1-to-A2 and A2-to-A1 without losing semantic information.
9. What evidence threshold upgrades registry capabilities from CONTRACT_TESTED to EMPIRICALLY_VALIDATED.
10. Whether an authoritative ownership service is available for live migration; if not, the initial RAS prototype remains shadow-mode or restart-based.
11. How to represent external-effect guarantees for architectures with different tool access.
12. How to keep evaluation-only quality labels out of online selection while still calibrating success and uncertainty estimates.

## 18. Protected boundaries and authorization

This phase authorizes documentation only. It does not authorize:
- implementation of shared contracts or adapters;
- edits to C1, checkpoint, budget, persistence, OpenAI-specific components, or the frozen pilot;
- changes to the fixed A/B/C/D experimental runner or treatment definitions;
- creation or execution of tests;
- mock or live pilot execution;
- benchmark execution or provider API calls;
- live architecture switching or ownership transfer;
- cleanup, reset, or modification of untracked or unrelated research files.

Any future implementation request must specify exact files and permitted tests. Additive files are preferred. Existing experimental artifacts and provider-specific components remain protected.

## 19. Conclusion and next phase

A1 and A2 should interoperate through a common, versioned execution envelope while retaining architecture-specific state and telemetry. Shared semantics are essential for meaningful runtime monitoring and policy comparison, but semantic flattening would conceal important differences between a sequential executor and a parallel worker-and-aggregator topology.

The key conclusions are:

1. Task identity, requirement semantics, lifecycle status, result acceptance, resource accounting, provenance, and ownership must be consistent across adapters.
2. Architecture-specific worker/step state must remain typed and traceable.
3. Progress must be based on validated task requirements, not step or worker counts.
4. A1/A2 results require the same task-level acceptance criteria while preserving native provenance.
5. Cost must include all worker, aggregation, coordination, retry, and transition overhead.
6. Checkpoint integrity does not establish migration compatibility.
7. Live switching requires quiescence, state transformation, ownership fencing, and effect reconciliation; none is claimed as implemented here.
8. Registry capability declarations must be evidence-scoped and conservative.

The next phase should define **Phase 78P — RAS Runtime Observation Pipeline, State Builder, and Architecture-Neutral Monitoring Integration Design**. It should specify how A1/A2 native events become validated observations and a consistent policy-facing state snapshot, how freshness and causal ordering are enforced, and how monitoring failures degrade safely without changing either architecture's execution behavior.

**Phase 78O completion condition:** this design is committed and verified as a versioned audit artifact. No source implementation, test result, pilot, or empirical RAS outcome is claimed.
