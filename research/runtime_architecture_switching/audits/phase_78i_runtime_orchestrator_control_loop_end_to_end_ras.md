# Phase 78I — Runtime Orchestrator Integration, Control-Loop Semantics, and End-to-End RAS Execution

**Status:** Design specification complete; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Inputs:** Phases 78A–78H

## 1. Purpose and research relationship

Phase 78I integrates the preceding RAS design specifications into one end-to-end runtime orchestration model. It defines the control loop from task intake and initial architecture selection through execution, observation, runtime decisions, safe transitions, recovery, termination, and evaluation.

The primary research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

This phase connects repository mapping and dependency boundaries (78A); provider-agnostic contracts (78B); lifecycle, state ownership, and fencing (78C); runtime state, observation consistency, and trace semantics (78D); monitoring and uncertainty estimation (78E); capability modeling and task-start selection (78F); runtime action space and policy (78G); and transition planning and safe switching (78H).

The orchestrator is the coordinating control plane. It does not absorb every responsibility into one class or bypass the contracts of monitoring, policy, safety, lifecycle, ownership, or transition management.

### 1.1 Objectives

1. Define the end-to-end RAS control loop and its state machine.
2. Specify orchestration responsibilities and component boundaries.
3. Define task intake, initial selection, execution, observation, and runtime decision sequencing.
4. Integrate recovery, architecture switching, model switching, and joint switching.
5. Define event handling, decision cadence, concurrency, cancellation, and termination.
6. Establish end-to-end invariants and degraded-mode behavior.
7. Define tracing, accounting, evaluation, and implementation dependencies.

### 1.2 Non-goals

This phase does not implement the orchestrator, connect provider APIs, alter existing executors, execute a pilot, run tests, or authorize experiments. It does not claim that the repository currently contains a complete adaptive RAS implementation.

## 2. End-to-end system boundary

### 2.1 Control plane and execution plane

Separate two cooperating planes.

**Control plane**
- task intake and requirement normalization;
- capability registry and initial architecture selection;
- runtime state assembly;
- monitoring and trigger evaluation;
- candidate action generation;
- feasibility and value estimation;
- runtime policy selection;
- independent safety authorization;
- transition planning and ownership coordination;
- decision/event trace and evaluation metadata.

**Execution plane**
- architecture instances and agent/model components;
- task-step execution and tool invocation;
- state and artifact production;
- checkpoint/export/import;
- external-effect gateway or operation service;
- resource consumption and usage reporting.

The control plane observes and directs execution through typed interfaces. It must not assume direct ownership of architecture internals or mutate execution state outside the authorized lifecycle protocol.

### 2.2 Logical component topology

    Task Request
         |
         v
    Task Intake / Requirement Normalizer
         |
         v
    Capability Registry + Initial Selector
         |
         v
    RAS Execution Coordinator
         |
         +---------------- Execution Plane ----------------+
         |                                                  |
         v                                                  v
    Architecture Instance <----> State / Tools / Effects / Resources
         |
         v
    Events + Observations
         |
         v
    Runtime State Builder
         |
         v
    Monitor Suite (progress / failure / uncertainty / resources)
         |
         v
    Trigger and Decision Eligibility
         |
         v
    Candidate Generator + Feasibility Evaluator
         |
         v
    Action-Value Estimators + Runtime Policy
         |
         v
    Independent Safety Gate
         |
         v
    Action Dispatcher
         |
         +---- Continue / Recover / Model Switch
         |
         +---- Transition Manager: Architecture / Joint Switch
         |
         v
    Outcome Verification + Trace + Accounting
         |
         +----------> next control-loop iteration
         |
         v
    Terminal Evaluation / Human Escalation

This topology is conceptual. Components may be colocated or distributed, but authority boundaries and data contracts remain explicit.

### 2.3 Orchestrator responsibilities

The RAS orchestrator:
- owns logical control-loop state and per-execution coordination;
- obtains consistent, versioned snapshots;
- schedules monitor and policy evaluation;
- enforces decision deadlines and per-execution serialization;
- routes proposals to the safety gate;
- dispatches authorized actions through the correct subsystem;
- waits for and verifies action outcomes;
- updates control-loop state from authoritative events;
- manages termination and unresolved-state escalation;
- ensures trace and resource accounting are closed or explicitly marked incomplete.

The orchestrator does not:
- invent progress or capability evidence;
- directly execute architecture-specific work;
- authorize its own unsafe proposal;
- directly transfer ownership;
- treat timeout as proof of cancellation or failure;
- silently reset external effects;
- use evaluator-only information as online policy input.

## 3. End-to-end execution lifecycle

### 3.1 Logical execution phases

Candidate top-level phases:

1. RECEIVED
2. NORMALIZING
3. REQUIREMENTS_VALIDATED
4. SELECTING_INITIAL_ARCHITECTURE
5. INITIALIZING
6. READY
7. EXECUTING
8. OBSERVING
9. DECISION_PENDING
10. ACTION_AUTHORIZATION_PENDING
11. ACTION_DISPATCHED
12. RECOVERING
13. TRANSITIONING
14. PAUSED
15. RECONCILIATION_REQUIRED
16. COMPLETION_PENDING_VALIDATION
17. COMPLETED
18. FAILED
19. CANCELLED
20. HUMAN_REVIEW_REQUIRED

These phases describe the logical execution coordinator. Architecture-instance lifecycle states from Phase 78C remain separate. A logical execution may be EXECUTING while one architecture segment is active, or TRANSITIONING while source and target instances occupy different lifecycle states.

### 3.2 State transitions

Every transition between logical phases must have:
- an initiating event or command;
- source phase and expected state version;
- preconditions;
- authorization requirement where applicable;
- durable event record;
- timeout/deadline behavior;
- explicit failure or reconciliation outcome.

Illegal transitions must fail closed. For example, COMPLETED cannot return to EXECUTING without a new, explicitly modeled continuation or child execution. CANCELLED must not be overwritten by a late completion event without reconciliation.

### 3.3 Task intake

At intake:
- assign logical_execution_id and request identity;
- validate task schema and caller permissions;
- normalize task requirements and acceptance criteria;
- identify required tools, data, privacy, and safety constraints;
- estimate context, resource, deadline, and risk needs;
- construct task dependency and remaining-work representation where possible;
- preserve source provenance and normalization version.

Ambiguous or incomplete task requirements may require clarification before architecture selection. The orchestrator must not silently invent acceptance criteria.

### 3.4 Initial architecture selection

Invoke the Phase 78F selector for the initial task-start decision, unless a separately documented re-selection is required before any task execution begins.

The selector:
- screens architecture candidates against hard requirements;
- evaluates capability evidence and operating-domain applicability;
- estimates quality, cost, latency, and uncertainty;
- chooses a feasible initial architecture, fallback, deferment, or abstention;
- records rejected alternatives and rationale.

This task-start decision is not runtime adaptation. Runtime policy begins using observed execution evidence after execution starts.

### 3.5 Initialization and readiness

Before execution:
- instantiate selected architecture and version;
- verify provider/model and tool configuration;
- establish resource reservations;
- create initial ownership record and state version;
- verify lifecycle and observability capabilities;
- ensure required safety controls are available;
- emit readiness evidence.

Initialization failure may trigger a pre-execution fallback selection, but only after revalidating feasibility and recording the failed candidate. Do not count an unexecuted initialization fallback as an in-task runtime architecture switch unless the study definition explicitly says so.

### 3.6 Execution

The active architecture executes through its own adapter and lifecycle contract. The orchestrator receives typed execution events and does not assume that one model call equals one task step or that architecture families share identical execution granularity.

Execution must preserve logical task identity, active architecture segment identity, ownership epoch, state and event versions, operation and effect identifiers, resource reservations and usage, and cancellation/timeout semantics.

## 4. Runtime control-loop semantics

### 4.1 Control-loop iteration

A control-loop iteration is a bounded evaluation over a consistent execution snapshot. It may result in no action beyond normal continuation.

    1. Receive execution events and monitor updates
    2. Validate event identity, ordering, and provenance
    3. Build versioned runtime-state snapshot
    4. Determine whether a policy decision is eligible
    5. Generate candidate actions
    6. Evaluate hard feasibility and constraints
    7. Estimate outcome distributions and action costs
    8. Select proposal or explicit abstention
    9. Obtain independent safety authorization
   10. Dispatch the authorized action
   11. Observe action result and authoritative state changes
   12. Reconcile ownership, effects, budget, and trace
   13. Resume monitoring or enter terminal/escalation state

The loop must not block normal safe execution merely because a non-critical monitor is delayed. Conversely, a missing critical signal may require pausing or abstaining under the relevant assurance profile.

### 4.2 Decision boundaries

A decision snapshot binds:
- task and logical execution version;
- active segment and architecture instance;
- ownership epoch;
- task-state and checkpoint versions;
- event and observation watermarks;
- monitor result versions;
- external-effect ledger watermark;
- resource accounting watermark;
- capability registry version;
- policy, estimator, and configuration versions.

If any action-relevant version changes before dispatch, the proposal must be revalidated or expired. A decision must never combine incompatible observations from different execution states without an explicit consistency model.

### 4.3 Event-driven and periodic evaluation

Use a hybrid approach:
- event-driven evaluation for material failures, safety events, capability mismatches, budget pressure, and transition outcomes;
- periodic evaluation for gradual progress degradation, uncertainty drift, and opportunity assessment;
- bounded coalescing to prevent event storms;
- explicit maximum observation staleness for critical fields.

The cadence is a design parameter to calibrate. More frequent policy evaluation is not automatically better because monitoring and orchestration have cost and can create instability.

### 4.4 No-action iterations

When no decision is eligible, the orchestrator continues observing and allows the active architecture to proceed. It records enough evidence to explain why no policy evaluation occurred, without creating excessive trace volume.

When a decision is eligible but no alternative beats Continue within uncertainty and risk bounds, Continue may be selected explicitly. This differs from skipping evaluation.

### 4.5 Loop termination and boundedness

Every loop iteration must be bounded by decision deadline, maximum candidate count, estimator timeout, policy computation budget, safety-gate timeout, action dispatch deadline, maximum repeated attempts, and overall task deadline and budget.

A policy timeout must not leave an untracked action in flight. If the safety gate or action dispatcher has an ambiguous outcome, the coordinator enters reconciliation rather than starting a conflicting operation.

## 5. Integration of monitoring and runtime state

### 5.1 Observation ingestion

Incoming observations are validated against Phase 78D contracts:
- logical execution and segment identity;
- producer and sequence;
- event time and ingestion time;
- source and provenance;
- measurement semantics and units;
- quality and epistemic class;
- schema version and integrity.

Out-of-order, duplicate, stale, missing, and conflicting observations remain distinguishable. Corrections are appended as linked events rather than silently overwriting history.

### 5.2 State assembly

The runtime state builder composes the policy-facing state:

    S_t = (T_t, O_t, A_t, W_t, X_t, R_t, V_t)

where:
- T_t: task requirements and validated progress state;
- O_t: runtime observations and monitor assessments;
- A_t: architecture and segment state;
- W_t: ownership and lifecycle state;
- X_t: external effects and state integrity;
- R_t: resources, budget, and deadline;
- V_t: versions, provenance, and observation watermarks.

The builder must expose uncertainty and missingness, not convert unknown values into zeros or optimistic defaults.

### 5.3 Monitor responsibilities

The orchestrator consumes, but does not redefine, the specialist monitors:
- progress and remaining-work estimator;
- operation/architecture failure detector;
- uncertainty and calibration monitor;
- resource and deadline monitor;
- coordination monitor;
- state-integrity and effect-reconciliation monitor;
- capability-fit monitor.

Each monitor reports evidence, quality, confidence/uncertainty, and freshness. Monitor outputs are not policy actions or safety authorizations.

### 5.4 Monitor degradation

If a monitor is unavailable:
- classify whether its signal is critical for the current task/action;
- apply the defined degraded assurance profile;
- suppress actions requiring unavailable evidence;
- continue only if safe and permitted;
- record degraded operation and missing evidence;
- recover monitor service or escalate when necessary.

Do not silently replace a failed monitor with an uncalibrated heuristic.

## 6. Runtime policy and action dispatch integration

### 6.1 Trigger and eligibility

Triggers from Phase 78E indicate that a decision may be warranted. The coordinator applies persistence, hysteresis, cooldown, and duplicate-trigger suppression before invoking the policy.

A trigger is not an action. A trigger cannot bypass candidate generation, feasibility, value estimation, or safety authorization.

### 6.2 Candidate evaluation

The candidate generator from Phase 78G proposes only supported variants. The feasibility evaluator uses current capability, lifecycle, budget, state, and effect evidence.

Candidates with UNKNOWN critical feasibility must be treated conservatively. Candidate omissions and rejection reasons are retained in the decision trace.

### 6.3 Policy selection

The policy ranks feasible actions or returns Abstain. It consumes only decision-time information. It may propose Continue, a typed Recover operation, ArchitectureSwitch, ModelSwitch, JointSwitch, or Abstain.

The policy must not call architecture adapters or external tools directly.

### 6.4 Independent safety authorization

The safety gate rechecks authorization and action-specific invariants immediately before dispatch. It should receive the exact action proposal, state/version references, resource reservation, and transition plan where applicable.

If authorization is denied:
- do not dispatch;
- record the rejection and reason;
- update decision state;
- consider a new policy decision only against a fresh snapshot;
- avoid relabeling the rejected action to bypass the gate.

### 6.5 Dispatch by action type

| Action | Dispatch target | Completion evidence |
|---|---|---|
| Continue | Active architecture controller | Continued execution event / valid owner |
| Recover | Recovery controller or active architecture adapter | Recovery result and reconciled state |
| ArchitectureSwitch | Transition manager | Ownership commit, target activation, verification |
| ModelSwitch | Model configuration controller | New configuration active and validated |
| JointSwitch | Coordinated transition/configuration manager | Both dimensions committed and verified |
| Abstain | Safe-hold / escalation controller | Safe state and escalation record |

The dispatch result is not necessarily the task outcome. A successful transition may still lead to task failure; a failed transition may leave the task safely recoverable.

## 7. Recovery, model switching, and architecture switching

### 7.1 Recovery path

Recovery must use a typed recovery strategy and preserve state/effect semantics. The recovery controller reports target state/checkpoint, retained/discarded work, operation/effect reconciliation, retries and idempotency, result, and unresolved conditions.

If recovery changes architecture topology, it must be modeled and executed as an architecture transition, not hidden inside a recovery adapter.

### 7.2 Model-switch path

Model switching preserves architecture topology. The configuration controller must validate model/provider capability and role compatibility, ensure context and state portability, apply approved credentials/permissions, reserve target quota/resources, change configuration at a safe boundary, record source and target versions, and verify the new configuration before resuming.

A model change that alters topology or ownership is not merely a ModelSwitch.

### 7.3 Architecture-switch path

Architecture switching delegates to the Phase 78H transition protocol:
- validate transition plan and current authorization;
- pause and quiesce source;
- export and seal migration package;
- stage and validate target;
- commit ownership with monotonic fencing;
- activate target;
- fence source;
- verify and reconcile.

The orchestrator tracks progress but does not implement the ownership authority or migration semantics itself.

### 7.4 Joint switch

JointSwitch must use a coordinated plan with explicit intermediate-state semantics. If the combined transition cannot be made safe, the coordinator must either find a validated sequence of ModelSwitch and ArchitectureSwitch with a fresh decision boundary between them, or reject the joint action and select another feasible action/abstain.

Never assume that two independent successful sub-operations imply a safe combined transition.

## 8. Concurrency, cancellation, and idempotency

### 8.1 Per-execution serialization

At most one state-changing control action may be committed for a logical execution at a time, unless a formally specified concurrency model proves safe composition.

Multiple monitor events may be processed concurrently, but policy proposals and state-changing actions must be serialized or arbitrated against the same ownership/state version.

### 8.2 Concurrent triggers

The coordinator should deduplicate equivalent triggers, coalesce compatible observations, retain distinct safety-critical events, assign decision IDs and idempotency keys, reject stale proposals, prevent conflicting transitions, and record arbitration decisions.

### 8.3 Cancellation semantics

Cancellation is a request propagated to the active architecture, tool operations, and transition manager. It is not proof of termination.

The coordinator must track cancellation requested, acknowledgement received, in-flight operations resolved or unknown, ownership status, external effects reconciled, and final cancellation state.

If cancellation occurs before ownership commit, follow the pre-commit abort protocol. If it occurs after commit, keep the committed owner authoritative and cancel through that owner or a higher-epoch recovery procedure. Never reactivate a stale source merely to satisfy cancellation.

### 8.4 Idempotency

Use stable idempotency keys for decision dispatch, recovery operations, model configuration changes, transition planning and commit, external effect operations, cancellation, and reconciliation requests.

Duplicate messages must return or discover the authoritative result rather than execute a second state-changing action.

### 8.5 Timeouts and late events

Timeout means the caller did not receive a result within its deadline. It does not establish that the operation failed or stopped.

Late events must be correlated with operation and transition identities, checked against current versions, and reconciled. A late completion cannot overwrite a newer authoritative state without an explicit conflict-resolution rule.

## 9. Resource, budget, and deadline coordination

### 9.1 Unified accounting

The orchestrator coordinates a shared accounting view but preserves component-level ownership of usage records.

Track architecture/model execution, parallel branch and coordination overhead, monitor and policy overhead, checkpoint/export/import, migration and validation, recovery and repeated work, external-effect reconciliation, and storage/network/orchestration overhead where measurable.

### 9.2 Reservation lifecycle

Before dispatching an action, ensure required resources are reserved or approved under the authoritative budget guard. Reservations are not realized usage. Release or reconcile them only when the associated operation is known to have stopped or transferred safely.

### 9.3 Budget/deadline pressure

If projected remaining cost or latency violates hard limits, reject infeasible actions, consider a cheaper feasible architecture/model or reduced scope, consider safe recovery, continue only if permitted, or abstain/escalate.

The policy must not trade away mandatory safety constraints for a lower estimated cost.

### 9.4 Cost attribution

Maintain per-segment and per-action accounting and roll it up to logical execution totals without double-counting cumulative counters and deltas. Attribute failed transition and abandoned-work costs to the logical task, not only the target segment.

## 10. End-to-end invariants

The integrated RAS system must preserve these invariants:

1. One logical execution identity persists across architecture segments.
2. Only one valid execution owner exists at any time.
3. Ownership epochs advance monotonically.
4. No target performs task work before ownership commit and activation.
5. All policy decisions use consistent, versioned snapshots.
6. Monitor evidence, predictions, proposals, authorizations, actions, and outcomes remain distinct.
7. Hard feasibility and safety constraints cannot be offset by utility scores.
8. Unknown critical state is never silently treated as safe or zero.
9. Every state-changing action has authorization, idempotency, and outcome tracking.
10. Timeouts and cancellation requests do not imply operation termination.
11. External effects are reconciled and never erased by state rollback.
12. All execution, monitoring, transition, and recovery overhead is included in cost accounting.
13. Online policy inputs exclude future outcomes and evaluator-only labels.
14. The fixed C1/C2 FourConditionRunner remains separate from adaptive RAS.
15. Existing OpenAI-specific executor, aggregator, and frozen pilot remain unchanged.

## 11. Failure and degraded-mode behavior

### 11.1 Failure domains

Consider failures in task intake/normalization; capability registry and initial selector; architecture initialization and execution; event transport and state builder; monitors and uncertainty estimators; candidate generator and action estimators; policy runtime/artifact; safety gate; budget/resource authority; action dispatcher; transition manager and ownership authority; checkpoint/package storage; external-effect gateway; trace and persistence.

### 11.2 Fail-closed versus continue-safe

Not every component failure requires the whole task to stop. Classify failures by action relevance and safety criticality.

Examples:
- Non-critical monitor unavailable: continue only if current task/action assurance profile allows it.
- Progress estimator unavailable: suppress progress-triggered switches; possibly continue under a conservative policy.
- Ownership authority unavailable during switch: do not transfer; keep source state only if its ownership is still verifiably valid.
- Safety gate unavailable: do not dispatch state-changing actions that require its authorization.
- Budget guard unavailable: do not bypass spending limits; use only a preauthorized bounded mode if explicitly defined.
- Trace persistence unavailable: apply a declared durability policy; safety-critical transitions may need to pause rather than proceed without auditability.
- External-effect status unknown: reconcile or abstain from duplicate effectful operations.

### 11.3 Safe-hold behavior

Safe-hold is a defined execution state, not a vague pause. It specifies which owner remains authoritative, whether task/tool operations are blocked, which observations and heartbeats continue, how in-flight effects are resolved, resource reservation policy, escalation target and timeout, and conditions for resuming or terminating.

If ownership cannot be established, neither source nor target may assume authority. The execution enters RECONCILIATION_REQUIRED.

### 11.4 Recovery from orchestrator failure

The orchestrator itself may crash or restart. Recovery requires durable logical execution state, event log and decision trace, authoritative ownership record, idempotency keys and operation statuses, transition manager state, external-effect ledger, and resource reservation records.

On restart, reconstruct state from authoritative durable records, reconcile in-flight operations, and validate ownership before dispatching any action. Do not infer the last successful action from an in-memory flag.

## 12. End-to-end trace and observability

### 12.1 Trace hierarchy

Use linked trace entities:
- TaskRequestTrace;
- LogicalExecutionTrace;
- ArchitectureSegmentTrace;
- Observation/MonitorTrace;
- PolicyDecisionTrace;
- SafetyAuthorizationTrace;
- ActionExecutionTrace;
- TransitionTrace;
- ExternalEffectTrace;
- ResourceAccountingTrace;
- TerminalEvaluationRecord.

Each trace entity has stable IDs, schema versions, event sequence, timestamps, provenance, and parent/causal references.

### 12.2 Required causal chain

A reviewer should be able to reconstruct:

    task requirements
       -> initial candidate set and selection
       -> architecture initialization
       -> execution observations
       -> monitor evidence and trigger
       -> candidate actions and feasibility
       -> predicted outcomes and uncertainty
       -> policy proposal
       -> safety authorization
       -> action dispatch
       -> recovery/transition/model change outcome
       -> subsequent execution
       -> terminal result and realized cost

Rejected actions, stale proposals, safety denials, and unresolved outcomes are part of the trace, not discarded noise.

### 12.3 Operational telemetry

Monitor control-loop iteration duration, event ingestion lag and observation freshness, policy and estimator latency, safety-gate latency, action dispatch and transition duration, queue depth and coalescing rate, stale/duplicate event rates, monitor coverage and degraded intervals, resource reservations and realized usage, unresolved ownership/effect states, and trace completeness.

Telemetry must distinguish operational health from task success. A responsive orchestrator can still make poor decisions.

### 12.4 Privacy and trace minimization

Do not store hidden reasoning, raw secrets, or unnecessary sensitive task content in decision traces. Prefer references, hashes, structured assessments, and minimal excerpts required for audit. Apply retention and access controls to task, evidence, and provider metadata.

## 13. Evaluation of the integrated RAS system

### 13.1 Separate component correctness from policy effectiveness

Evaluate at least three levels:

**Level 1 — Contract and transition correctness**
- lifecycle and ownership invariants;
- package validation;
- fencing and ambiguous-commit behavior;
- idempotency and cancellation;
- trace and accounting completeness.

**Level 2 — Control-loop reliability**
- event/state consistency;
- decision freshness;
- safe dispatch;
- recovery from component outages;
- orchestrator restart and reconciliation;
- bounded overhead and no conflicting actions.

**Level 3 — Adaptive-policy effectiveness**
- task success and quality;
- total realized cost;
- end-to-end latency;
- cost per successful task;
- beneficial and unnecessary switching;
- recovery effectiveness;
- safety/operational failure;
- abstention and human escalation.

Passing Level 1 does not prove Level 2. Passing Levels 1 and 2 does not prove that adaptive policy improves task outcomes.

### 13.2 Primary policy comparison

The primary policy-level comparison remains a frozen runtime-adaptive policy against a strong task-start-only selector, with fixed architecture baselines and consistent task/resource conditions.

Use identical task instances or defensible paired designs, equivalent information cutoffs, predeclared budgets and deadlines, frozen policy/estimator versions, held-out task groups, actual realized cost and transition overhead, uncertainty intervals, and subgroup analysis.

The C1/C2 four-condition causal study remains a separate experiment with its own treatment definition and estimand.

### 13.3 Ablation and sensitivity analysis

Potential system ablations:
- event-driven only versus hybrid event/periodic control;
- monitor subsets;
- no hysteresis/cooldown;
- no explicit uncertainty adjustment;
- no migration-cost term;
- no state/effect quality signal;
- no abstention;
- different decision cadences;
- different architecture capability coverage.

Ablations must preserve safety constraints. Do not disable ownership fencing or required authorization merely to measure a performance difference.

### 13.4 Generalization and stress testing

Evaluate across task families and decomposability profiles, context sizes and tool-use patterns, architecture pairs and migration compatibility, provider/model outages, noisy/missing/delayed/conflicting observations, cost/latency shifts, coordination failures, state portability, and external-effect classes.

Report unsupported task/architecture domains rather than extrapolating beyond evidence.

## 14. Contract tests and end-to-end failure injection

| Test area | Scenario | Expected behavior |
|---|---|---|
| Intake | Invalid or ambiguous required task fields | Reject or request clarification |
| Initial selection | No feasible architecture | Defer, fallback if valid, or abstain |
| Initialization | Selected architecture fails readiness | Record and re-evaluate before execution |
| Snapshot | Mixed state/ownership versions | Reject decision snapshot |
| Observation | Duplicate/out-of-order event | Deduplicate/order without losing provenance |
| Monitor | Critical monitor unavailable | Apply degraded profile; suppress unsupported actions |
| Trigger | Event storm | Coalesce and preserve critical events |
| Candidate set | Unsupported action target | Exclude with reason |
| Feasibility | Critical capability UNKNOWN | Conservative rejection/deferment |
| Policy | Estimator timeout | No partially evaluated dispatch |
| Safety | Safety gate unavailable/denies | Do not dispatch |
| Staleness | State changes after proposal | Expire and re-evaluate |
| Continue | Owner fenced | Reject continuation |
| Recovery | Effect outcome unknown | Reconcile before unsafe retry |
| Model switch | Context/configuration incompatible | Reject or use validated adapter |
| Architecture switch | Target tries work before commit | Deny execution |
| Ownership | Competing transfer | One authoritative commit at most |
| Ambiguous commit | Transfer response times out | Query authority; reconcile |
| Cancellation | Cancel races with transition | Resolve according to commit boundary |
| Budget | Reservation denied | Do not bypass guard |
| Orchestrator crash | Restart during transition | Reconstruct from durable state and authority |
| Late event | Old segment emits delayed completion | Reconcile; do not overwrite newer state |
| Trace | Decision/action link missing | Mark trace incomplete |
| Cost | Migration/monitor overhead omitted | Accounting validation fails |
| Leakage | Evaluator outcome appears in policy input | Reject input |
| Termination | Late event after terminal state | Apply explicit reconciliation rule |

End-to-end failure injection should include crashes at every logical lifecycle boundary, message duplication, event delay/reordering, provider timeouts, target initialization failures, safety-gate outage, budget authority outage, package corruption, ownership authority partition, and external operation ambiguity.

## 15. Implementation architecture and sequence

Implementation requires explicit approval. Proposed decomposition:

    research/runtime_architecture_switching/src/ras/
      contracts/
      architectures/
      monitoring/
      state/
      selection/
      policy/
      safety/
      transitions/
      orchestration/
      tracing/
      evaluation/

Candidate orchestration modules:
- orchestration/execution_coordinator.py: logical execution lifecycle and per-task serialization;
- orchestration/control_loop.py: event/periodic decision cadence and bounded iterations;
- orchestration/ras_orchestrator.py: composition and dependency wiring;
- orchestration/action_dispatcher.py: typed action routing;
- orchestration/reconciliation.py: recovery after ambiguous outcomes/restarts;
- orchestration/termination.py: terminal validation and safe closure.

Candidate implementation order:

1. Freeze and review all provider-agnostic contracts.
2. Implement durable logical execution and event/state versioning.
3. Integrate architecture registry and task-start selector.
4. Integrate one existing architecture adapter without changing its provider-specific internals.
5. Integrate observation ingestion and state builder.
6. Integrate monitors in read-only/shadow mode.
7. Implement decision eligibility and deterministic candidate generation.
8. Implement feasibility evaluator and transparent baseline policy.
9. Integrate independent safety and budget authorities.
10. Integrate Continue and bounded Recover actions.
11. Integrate transition manager only after ownership and migration contracts are enforceable.
12. Integrate ModelSwitch and JointSwitch only after separate compatibility and safety validation.
13. Add durable trace, restart reconciliation, and end-to-end accounting.
14. Validate contracts and failure injection in an isolated environment.
15. Run shadow evaluation before any controlled action-dispatch pilot.
16. Conduct separately approved policy evaluation with frozen baselines and preregistered outcomes.

Do not begin with a fully learned policy. First establish a deterministic, auditable control loop and safe action boundaries.

## 16. Repository integration boundaries

The current repository mapping identified useful foundations but did not establish a complete adaptive RAS implementation. Before implementation, inspect the current branch state and exact interfaces again.

Potential reuse, subject to fresh inspection:
- provider-agnostic StepExecutor and StepExecution contract;
- immutable checkpoint schemas and integrity manager;
- existing persistence and experiment ledger;
- budget guard and usage reconciliation;
- fixed four-condition runner and its experiment-specific adapters.

Integration rules:
- Keep the fixed FourConditionRunner as the separate C1/C2 causal experiment.
- Do not silently convert the existing synchronous StepExecutor into a new asynchronous lifecycle protocol. Introduce an adapter or separate protocol if approved.
- Do not modify or overwrite the existing OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- If local Ollama support is approved, create separate provider-specific files and tests, reusing provider-agnostic interfaces.
- Preserve untracked files and unrelated research.
- Do not infer current implementation status from this design specification; perform a fresh repository audit before any code changes.

## 17. Open research and engineering decisions

1. What is the minimal end-to-end RAS prototype that can test the central research question without overstating capability?
2. Which architecture families and migration pairs should be supported first?
3. What task families provide meaningful variation in decomposability, uncertainty, and tool use?
4. Which state authority and event persistence guarantees are available in the target deployment?
5. Which monitors are mandatory for the first safe action set?
6. What is the first permitted runtime action beyond Continue?
7. Should the first prototype permit ArchitectureSwitch, ModelSwitch, or only shadow proposals?
8. What assurance profile governs missing or delayed monitor evidence?
9. What is the maximum acceptable control-loop overhead?
10. Which terminal success/quality metric and cost accounting boundary are primary?
11. How should policy evaluation handle censored tasks, abstentions, and human escalation?
12. Which policy and estimator versions are frozen for confirmatory evaluation?
13. What failure-injection evidence is required before action dispatch?
14. What constitutes sufficient external-effect and ownership enforcement for controlled experiments?
15. How should simulator results be bridged to real execution evidence?

These questions remain open and must be resolved through targeted audits, design review, and approved experiments—not assumed by the orchestrator design.

## 18. Protected boundaries and research integrity

- Design specification only; no source code, tests, pilots, or experiments are authorized by this phase.
- Preserve Runtime Architecture Switching as the primary research question.
- Runtime adaptation remains distinct from task-start architecture selection.
- The fixed C1/C2 FourConditionRunner remains a separate causal experiment, not the adaptive RAS orchestrator.
- Partial-execution recovery remains a supporting reliability investigation.
- Architecture switching, model switching, recovery, and joint switching remain distinct typed actions.
- The policy proposes; independent safety controls authorize; dedicated controllers execute.
- Ownership transfer is enforced by an authority and fencing at state/effect boundaries, not by local flags.
- Do not claim exactly-once external effects without downstream guarantees.
- Do not modify or overwrite the existing OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- If local Ollama support is approved, use separate provider-specific files and tests with shared provider-agnostic interfaces.
- Preserve untracked files and unrelated research work.
- Do not claim the repository implements the integrated architecture until verified by code inspection and tests.
- No claim of adaptive-policy superiority is valid without held-out evaluation against strong baselines and full cost accounting.

## 19. Phase conclusion

Phase 78I integrates the RAS design into a complete control-loop specification. It connects task intake, capability-based initial selection, architecture execution, runtime observation, monitoring, trigger evaluation, candidate generation, action-value estimation, policy selection, independent authorization, recovery, model reconfiguration, architecture migration, reconciliation, termination, and evaluation.

The orchestrator is a coordinator over explicit contracts—not a monolithic agent with implicit authority. It must use consistent snapshots, serialize state-changing decisions, preserve one-owner semantics, distinguish proposals from authorization and execution, account for all overhead, and recover from ambiguous operations using durable authoritative records.

The integrated design supports the central RAS hypothesis, but does not establish its empirical validity. Implementation correctness, control-loop reliability, and adaptive-policy effectiveness are separate evaluation levels and must be demonstrated independently.

**Phase status:** Design specification complete. No source code, tests, pilots, or experiments are claimed.

**Next:** Phase 78J — RAS Evaluation Framework, Experimental Protocol, Baselines, and Statistical Analysis Plan.
