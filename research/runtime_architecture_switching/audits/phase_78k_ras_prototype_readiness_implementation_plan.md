# Phase 78K — RAS Prototype Readiness Audit, Implementation Scope, and Evidence-Gated Development Plan

**Status:** Fresh remote repository audit and design-only readiness plan; no implementation or tests authorized  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch inspected:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78A–78J  
**Audit mode:** Read-only GitHub file inspection; no local working-tree inspection was performed

## 1. Purpose and relationship to the preceding phases

Phases 78A–78J established the RAS research question, repository mapping, contracts, lifecycle and ownership model, state and observation semantics, monitoring, capability modeling, action space, safe transitions, end-to-end orchestration, and evaluation protocol.

This phase answers a narrower engineering question:

> What is actually present in the current research branch, what remains missing for a defensible RAS prototype, and in what order can development proceed without corrupting existing experiments or claiming capabilities that have not been built?

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

This phase does not narrow the research to checkpoint recovery or the predefined C1-to-C2 intervention. Those are supporting evidence layers. The adaptive runtime policy remains the primary research direction.

### 1.1 Objectives

1. Re-inspect the current branch rather than treating the older Phase 78A audit as current truth.
2. Inventory verified implementation foundations and their limits.
3. Classify capabilities as implemented, partial, missing, or unverified.
4. Define the smallest scientifically meaningful prototype scope.
5. Establish a dependency-ordered implementation plan and acceptance criteria.
6. Define a test strategy and evidence gates without executing tests or experiments.
7. Protect existing research code, configurations, and unrelated work.

### 1.2 Non-goals

This document does not implement code, modify existing files, create or run tests, launch model calls, execute a pilot, alter the C1/C2 study, approve confirmatory experiments, or establish literature novelty. A proposed milestone is not an implementation authorization.

## 2. Fresh audit scope and evidence standard

### 2.1 Repository and branch

- Repository: `saanvims17/Collective-Intelligence-Lab`
- Inspected ref: `research/race-v2-stochastic-simulator`
- Research root: `research/runtime_architecture_switching/`
- Audit date context: 2026-12-13
- Method: fetch and inspect individual remote files on the named branch.

The audit did not inspect a local clone, local untracked files, the complete Git tree, or every test and source file. Therefore, conclusions are limited to the exact remote paths inspected. A missing file at one proposed path is evidence that the path was not found, not proof that no equivalent capability exists anywhere in the repository.

### 2.2 Files inspected

| Path | Evidence obtained | Scope limitation |
|---|---|---|
| `README.md` | Repository describes CIL as a controlled experimental research platform | Not a complete source inventory |
| `research/runtime_architecture_switching/README.md` | Research track scope, four-condition design, folder map, status guardrails | Folder map is descriptive and may not enumerate every current file |
| `research/runtime_architecture_switching/audits/phase_78a_repository_mapping.md` | Prior mapping and reusable-foundation claims | Historical audit; not treated as fresh implementation evidence |
| `research/runtime_architecture_switching/audits/phase_78i_runtime_orchestrator_control_loop_end_to_end_ras.md` | Orchestrator design specification | Design is not implementation |
| `research/runtime_architecture_switching/audits/phase_78j_ras_evaluation_framework_experimental_protocol.md` | Evaluation design and authorization gates | Protocol is not empirical evidence |
| `research/runtime_architecture_switching/src/agent/c1.py` | Current C1 step interface and checkpoint capture flow | One sequential architecture path |
| `research/runtime_architecture_switching/src/checkpoint/schema.py` | Immutable Pydantic task, evidence, execution-state, metadata, and checkpoint models | Does not establish a general migration contract |
| `research/runtime_architecture_switching/src/checkpoint/manager.py` | Canonical JSON, SHA-256, exclusive checkpoint creation, load and verification | File integrity is not ownership fencing or semantic migration validation |
| `research/runtime_architecture_switching/src/agent/experiment_runner.py` | Fixed A/B/C/D runner and parallel D execution | Not an adaptive policy orchestrator |
| `research/runtime_architecture_switching/src/budget/guard.py` | Reservation-based token/cost budget guard | Budget enforcement is not action-value estimation |
| `research/runtime_architecture_switching/src/persistence/database.py` | SQLite schema and connection/migration helpers | Experiment persistence is not a durable runtime event log |
| `research/runtime_architecture_switching/src/persistence/experiment_ledger.py` | Four-condition result persistence | Not a decision/transition trace |
| `research/runtime_architecture_switching/tests/test_experiment_runner.py` | Mock tests for four-condition execution behavior | Does not validate adaptive RAS |
| `research/runtime_architecture_switching/tests/README.md` | Planned test categories and mock/live-test guidance | A plan, not evidence that every listed test exists or passes |
| `research/runtime_architecture_switching/decision_log.md` | Existing provisional and open experiment decisions | Not a complete RAS policy decision log |

The following proposed paths were not found by direct fetch: `research/runtime_architecture_switching/src/ras/README.md`, `research/runtime_architecture_switching/src/ras/__init__.py`, and `research/runtime_architecture_switching/tests/test_checkpoint_manager.py`. This only supports the statement that these exact paths were not found on the inspected ref. It does not rule out equivalent code under another name.

### 2.3 Classification vocabulary

- **Implemented:** the inspected code directly performs the stated function.
- **Partial:** a useful primitive exists, but it does not satisfy the complete RAS capability contract.
- **Missing in inspected paths:** no implementation was found in the inspected files or exact candidate path.
- **Unverified:** repository-wide existence, correctness, or current operational status was not established.
- **Design-only:** specified in research documents but not demonstrated by inspected runtime code.

No classification implies that tests pass unless test execution is explicitly documented. No test execution occurred for this phase.

## 3. Fresh repository findings

### 3.1 Existing foundations verified from source

**Sequential C1 execution interface.** The inspected `c1.py` defines a frozen `StepExecution` result carrying observable `ExecutionState`, input/output token counts, and optional request metrics. Its `StepExecutor` protocol is synchronous and accepts task, previous state, and step number. `C1Agent` captures and persists checkpoints and can execute a fixed number of serial steps. This is a useful provider-agnostic step boundary, not a general asynchronous architecture lifecycle.

**Immutable checkpoint models.** The inspected checkpoint schema uses frozen Pydantic models with forbidden extra fields for `Evidence`, `TaskData`, `ExecutionState`, request metrics/attempts, `CheckpointMetadata`, and `Checkpoint`. The state stores observable artifacts such as completed steps, provisional answer, evidence references, uncertainties, remaining tasks, assumptions, and observable history. Hidden chain-of-thought is explicitly excluded.

**Checkpoint integrity.** The checkpoint manager canonicalizes checkpoint data, calculates SHA-256, persists with exclusive-create semantics, validates the schema on load, and compares the stored digest. This prevents silent overwrite and detects content changes. It does not prove that the checkpoint is current, that no operation remains in flight, that external effects are reconciled, or that a target architecture can safely resume it.

**Fixed four-condition execution.** The inspected experiment runner defines branch, agent, aggregation, and experiment result records; an `Aggregator` protocol; executor factories; and a `FourConditionRunner`. The D condition uses three isolated agents and centralized aggregation. The associated test file contains mock tests for arm execution, checkpoint-state equality, checkpoint loading, invalid step count, and concurrent D-agent execution. These are experimental-condition semantics, not runtime architecture adaptation.

**Budget enforcement.** The inspected budget guard reserves worst-case token allowances before API calls and reconciles provider-reported usage. It blocks unknown model pricing and supports a shared guard across experiment stages. This is a reusable spend-control primitive, but does not predict whether switching is worth its cost.

**Persistence.** The inspected SQLite database and experiment ledger persist run metadata, A/B/C/D condition results, D-agent outputs, checkpoint hashes, and failure metadata. This is experiment-result persistence. It is not yet evidence of an append-only, causally ordered runtime event stream with decision and ownership records.

### 3.2 Capability status matrix

| RAS capability | Current audit status | Evidence and interpretation |
|---|---|---|
| Provider-agnostic sequential step execution | Implemented | Synchronous `StepExecutor` and `StepExecution` in `src/agent/c1.py` |
| C1 fixed-step checkpoint capture | Implemented | `C1Agent` capture/persist/run-to-checkpoint methods |
| Immutable observable checkpoint schema | Implemented | Frozen Pydantic models in `src/checkpoint/schema.py` |
| Checkpoint integrity verification | Implemented | Canonical serialization and SHA-256 in `src/checkpoint/manager.py` |
| Fixed A/B/C/D experimental orchestration | Implemented | `FourConditionRunner` in `src/agent/experiment_runner.py` |
| Three-agent parallel D execution and aggregation | Implemented as fixed treatment | Runner and mock test; not a general architecture registry |
| Token/cost budget reservation and reconciliation | Implemented | `src/budget/guard.py` |
| Experiment result persistence | Implemented | SQLite database and experiment ledger |
| Mock tests for fixed four-condition behavior | Implemented in inspected test file | Existence is verified; execution status is not |
| General architecture capability registry | Missing in inspected paths | Fixed paths are not a typed registry of capabilities and constraints |
| Architecture-level lifecycle protocol | Partial / design-only | Step interface exists; lifecycle semantics are specified in 78B/78C but not verified in runtime code |
| Task requirement normalization and capability matching | Missing in inspected paths | Checkpoint task has question/evidence/success criteria, not a full capability requirement model |
| Initial architecture selector | Missing in inspected paths | No selector implementation was inspected |
| Versioned runtime observation pipeline | Missing in inspected paths | Request metrics exist; no unified observation stream verified |
| Progress estimator and requirement dependency graph | Missing in inspected paths | Observable execution state exists, but no validated progress estimator was inspected |
| Failure/stall detector | Missing in inspected paths | No monitor implementation inspected |
| Uncertainty estimator and calibration | Missing in inspected paths | Uncertainty strings exist in state; no estimator/calibration layer inspected |
| Runtime state snapshot builder | Missing in inspected paths | Checkpoint is not the full 78D state composition |
| Runtime trigger engine | Missing in inspected paths | No trigger state machine inspected |
| Action candidate generation and feasibility evaluator | Missing in inspected paths | No runtime action candidate engine inspected |
| Action-value/cost estimator | Missing in inspected paths | Budget guard measures/reserves spend, not counterfactual action value |
| Adaptive runtime policy | Missing in inspected paths | No policy implementation inspected |
| Independent action safety gate | Partial at most | Budget and schema/integrity controls exist; no independent action authorization gate verified |
| Migration package and cross-architecture validation | Missing in inspected paths | Checkpoint schema is narrower than Phase 78H package |
| Ownership epochs, leases, fencing, and CAS transfer | Missing in inspected paths | No ownership authority implementation inspected |
| Transition manager and reconciliation state machine | Missing in inspected paths | No transition subsystem inspected |
| End-to-end adaptive RAS orchestrator | Missing in inspected paths | Phase 78I is a design specification, not runtime implementation |
| Decision-level trace with rejected proposals and outcomes | Missing in inspected paths | Experiment ledger is not a decision trace |
| RAS policy evaluator and calibration report | Design-only / unverified | Phase 78J defines evaluation; no adaptive-policy evaluator inspected |
| RAS-specific test suite | Unverified / incomplete evidence | Test README is a plan; only fixed-runner test was directly inspected |
| Policy version registry and reproducibility manifest | Missing in inspected paths | No policy registry inspected |

This table deliberately does not extrapolate from the prior Phase 78A audit. It records what the current inspection supports.

## 4. What the existing implementation can and cannot support

### 4.1 Reusable without changing its semantics

The following components are candidate dependencies for a future RAS layer:

1. **`StepExecutor` and `StepExecution`:** may be wrapped by a new architecture adapter for a single-agent prototype. Their existing synchronous contract must remain intact.
2. **Checkpoint schema and manager:** may be used as an initial observable-state input and integrity primitive. A separate versioned RAS migration package must be introduced rather than silently expanding or redefining the frozen checkpoint contract.
3. **Four-condition runner:** remains the fixed C1/C2 causal experiment implementation. It must not become the adaptive orchestrator.
4. **Budget guard:** may provide cost reservations and actual-usage reconciliation behind a new provider-agnostic resource interface. Do not mistake its spend ceiling for an action-value model.
5. **SQLite experiment ledger:** may continue to store fixed-study results. A separate RAS decision/event trace schema is needed; schema changes to existing experiment tables require their own approved migration plan.
6. **Existing provider-specific integrations:** may be called only through their established boundaries. New provider or architecture support should be additive and separately tested.

### 4.2 Important gaps

A checkpoint is a data capsule, not a live execution handoff. A cost guard is an enforcement primitive, not a policy. A three-agent experimental arm is not a general architecture abstraction. A sequence of metrics is not a consistent runtime observation snapshot. A fixed experimental runner is not an adaptive orchestrator.

The first prototype must therefore add a distinct RAS control plane rather than layering hidden adaptive behavior into the fixed experimental path.

## 5. Minimum viable RAS prototype: recommended scope

### 5.1 Prototype objective

Build a deliberately narrow, inspectable prototype that demonstrates the complete decision path:

1. characterize a task;
2. select an initial architecture;
3. execute through a typed architecture boundary;
4. collect versioned observations;
5. estimate progress, health, uncertainty, and remaining cost;
6. detect a prespecified decision opportunity;
7. generate and evaluate feasible actions;
8. propose a runtime action;
9. obtain independent safety authorization;
10. continue or perform a safe transition;
11. verify the resulting state and ownership;
12. record a complete decision and transition trace.

A prototype that only selects an architecture at task start is not runtime switching. A prototype that only demonstrates migration without an adaptive decision policy is a transition-mechanism prototype, not full RAS.

### 5.2 Architecture subset

Start with the smallest architecture set that can be safely supported by the repository:

- **A1 — Single-agent sequential architecture:** candidate adapter around the existing C1 step interface, preserving the current implementation.
- **A2 — Parallel multi-agent architecture:** candidate only if an independent, reusable runtime adapter can be implemented without borrowing or mutating the frozen C1/C2 experiment runner or its OpenAI-specific components.

The current D arm demonstrates a fixed three-agent execution treatment. It does not, by itself, establish that A2 is a reusable runtime architecture. If a safe independent adapter is not available, the first implementation milestone must remain A1-only and validate contracts, monitoring, task-start selection, shadow policy decisions, and trace semantics. The architecture-switch action must remain unavailable until a second architecture can satisfy the lifecycle and migration contracts.

Do not include hierarchical or specialized architectures in the first prototype unless separate adapters and lifecycle semantics are justified and approved.

### 5.3 First operational mode: shadow mode

The first integrated RAS loop should run in **shadow mode**:

- observe a real or deterministic mock execution;
- build runtime state;
- generate candidates;
- estimate values and uncertainty;
- record the policy's proposed action;
- do not dispatch any architecture/model switch;
- compare proposals with subsequent observed outcomes only for offline analysis.

Shadow mode tests observability, policy determinism, trace completeness, and monitoring overhead without risking state transfer or external side effects. It cannot establish that switching improves task outcomes.

### 5.4 Explicitly out of scope for the first prototype

- learned policy training;
- online reinforcement learning;
- unrestricted tool execution or irreversible external effects;
- distributed multi-host ownership transfer;
- exactly-once external-effect guarantees;
- arbitrary architecture-to-architecture migration;
- broad architecture catalogs;
- automatic policy updates during a run;
- confirmatory benchmark claims;
- use of hidden chain-of-thought as state;
- changes to the frozen C1/C2 experiment.

## 6. Dependency-ordered implementation milestones

The sequence below is a plan, not authorization to edit files.

### M0 — Repository and design freeze

**Deliverables:** approved module map, protected-path list, baseline commit reference, decision log for unresolved engineering choices.

**Acceptance criteria:**
- every new file has a unique additive path;
- existing protected files are listed explicitly;
- no current experiment configuration is silently reinterpreted;
- unresolved design decisions are labeled rather than hidden.

### M1 — Provider- and architecture-neutral contracts

**Deliverables:** typed contracts for task requirements, architecture descriptors, execution handles/events, observations, RAS state, actions, safety decisions, migration packages, and trace records.

**Acceptance criteria:**
- contracts have stable identifiers and schema versions;
- invalid and unknown values are distinguishable;
- immutable state and explicit provenance are enforced;
- no provider-specific imports appear in core contracts;
- lifecycle semantics distinguish logical execution from architecture segments;
- the existing synchronous `StepExecutor` remains unchanged.

### M2 — Architecture registry and capability declarations

**Deliverables:** registry, architecture descriptor, capability vocabulary, feasibility result, registration validation.

**Acceptance criteria:**
- every registered architecture declares supported task requirements, execution modes, state import/export capabilities, side-effect constraints, resource profile, and known limitations;
- unknown capability is not treated as supported;
- infeasible and unknown feasibility are distinct;
- duplicate IDs and incompatible versions fail closed;
- registry does not instantiate providers or execute work.

### M3 — Execution adapter and event boundary

**Deliverables:** an additive adapter around the existing single-agent step interface; typed lifecycle events; adapter conformance tests.

**Acceptance criteria:**
- existing C1 behavior is not altered;
- adapter events identify logical execution, architecture segment, operation, sequence, and timestamp;
- cancellation and timeout do not falsely imply that an underlying operation stopped;
- execution results preserve observable state and actual resource usage;
- adapter errors are typed and traceable.

### M4 — Runtime observation and consistent state builder

**Deliverables:** observation ingestion/validation, ordering and watermark rules, immutable state snapshots, source-authority metadata.

**Acceptance criteria:**
- observations distinguish measured facts, derived metrics, estimates, and unknowns;
- duplicate, late, stale, missing, and conflicting events are handled explicitly;
- snapshots record task, execution, architecture-segment, event, observation, checkpoint, and policy versions as applicable;
- evaluator-only outcomes are excluded from online state;
- cumulative usage and usage deltas cannot be double-counted.

### M5 — Progress, health, failure, uncertainty, and resource monitors

**Deliverables:** monitor interfaces and initial deterministic/transparent estimators; calibration data contracts.

**Acceptance criteria:**
- progress is based on validated task requirements, not token count or self-reported completion alone;
- attempted, completed, validated, and accepted work are separate states;
- failure detectors distinguish transient, persistent, structural, and unknown conditions;
- uncertainty is target-specific and not automatically interpreted as a calibrated probability;
- resource estimates are separated from realized accounting;
- every monitor output includes provenance, confidence/quality, and version.

### M6 — Task-start selector and runtime trigger engine

**Deliverables:** capability-aware initial selector; trigger state machine; hysteresis and cooldown semantics.

**Acceptance criteria:**
- hard constraints are applied before soft utility;
- the initial selector is distinguishable from the runtime policy;
- trigger state supports suspected, active, suppressed, cleared, and expired states;
- thresholds are configurable and marked provisional until validated;
- trigger decisions are replayable from recorded observations.

### M7 — Action candidates, feasibility, and value estimation

**Deliverables:** typed candidate generator for Continue, Recover, ArchitectureSwitch, ModelSwitch, JointSwitch, and Abstain; feasibility evaluator; action-value estimates.

**Acceptance criteria:**
- each candidate has preconditions, target, expected benefits, costs, risks, uncertainty, expiry, and required state;
- feasibility distinguishes FEASIBLE, INFEASIBLE, UNKNOWN, EXPIRED, and NOT_EVALUATED;
- sunk costs are not counted as future costs;
- migration, coordination, abandoned work, recovery, latency, and resource costs are explicit;
- estimates do not masquerade as observed outcomes.

### M8 — Runtime policy and independent safety gate

**Deliverables:** deterministic baseline policy, value-based policy, uncertainty-aware decision wrapper, independent authorization gate.

**Acceptance criteria:**
- policy consumes a versioned state snapshot and emits a proposal, not an execution command;
- policy cannot bypass safety authorization;
- the safety gate checks invariants, permissions, budget, ownership, side effects, deadlines, and stale state;
- rejected proposals are traced with reasons;
- abstention is a valid outcome;
- policy version and input snapshot are recorded.

### M9 — Migration and transition subsystem

**Deliverables:** versioned migration package, source quiescence, target staging, semantic validation, ownership authority, fencing, commit/reconciliation workflow.

**Acceptance criteria:**
- one active owner is enforced for each logical execution;
- ownership epochs are monotonic and enforced by the execution/effect boundary;
- target staging grants no execution authority;
- commit uses compare-and-swap or an equivalently linearizable ownership authority;
- ambiguous commits enter reconciliation rather than guessing;
- source fencing and target activation are verified;
- side effects and in-flight operations are represented explicitly;
- no exactly-once claim is made without downstream support.

This milestone is blocked until ownership authority, pause/quiescence guarantees, and external-effect semantics are decided.

### M10 — RAS orchestrator and control-loop integration

**Deliverables:** per-execution coordinator integrating task intake, selection, execution, observations, monitors, triggers, policy, safety, transitions, termination, and escalation.

**Acceptance criteria:**
- one decision/action sequence is serialized per logical execution or concurrency is explicitly controlled;
- stale proposals cannot execute;
- commands are idempotent or deduplicated;
- deadlines, cancellation, retries, and unknown outcomes have explicit semantics;
- the orchestrator never authorizes its own proposal;
- completion requires task-level verification;
- unresolved ownership/effect state prevents false success;
- no logic is inserted into the fixed `FourConditionRunner`.

### M11 — Decision trace, policy versioning, and evaluation interface

**Deliverables:** append-only decision/transition events, policy registry/version metadata, replay tooling specification, evaluator input schema.

**Acceptance criteria:**
- trace records observation snapshot, candidates, rejected candidates, estimates, policy proposal, safety decision, dispatch, transition events, outcomes, and resource reconciliation;
- online and evaluator-only fields are separated;
- event ordering and correction semantics are documented;
- trace can support deterministic replay of policy inputs;
- realized cost is reconciled independently from estimates;
- trace loss or partial closure is visible.

## 7. Development branch and file strategy

### 7.1 Additive package layout

The following is a proposed layout, subject to a fresh path-existence check before any implementation:

```text
research/runtime_architecture_switching/
  src/
    ras/
      contracts/
      architectures/
      registry/
      monitoring/
      state/
      selection/
      policy/
      safety/
      transitions/
      orchestration/
      tracing/
      evaluation/
  tests/
    ras/
      contracts/
      architectures/
      registry/
      monitoring/
      state/
      selection/
      policy/
      safety/
      transitions/
      orchestration/
      tracing/
      evaluation/
  configs/
    ras/
  audits/
```

The exact import/package strategy must be reconciled with the existing project layout before implementation. This diagram does not assert that these directories already exist.

### 7.2 File creation rules

- Create new RAS modules rather than rewriting fixed-study modules.
- Before creating a path, fetch/check whether it already exists on the target branch.
- Never overwrite an existing file without explicit approval and a reviewed diff.
- Do not delete, rename, reformat, or mass-migrate unrelated files.
- Preserve all untracked files in the local working tree; this remote audit did not inspect them.
- Keep provider-specific implementations outside provider-neutral contracts.
- Add local Ollama support, if approved, as separate provider-specific files and tests; do not replace OpenAI-specific components.
- Use explicit schema and policy versions.
- Keep design documents, implementation status, and empirical evidence separate.

## 8. Test strategy — planned, not executed

### 8.1 Unit tests

- schema validation and serialization;
- architecture descriptor and registry behavior;
- capability and feasibility logic;
- observation validation and ordering;
- progress/failure/uncertainty monitor calculations;
- trigger hysteresis and cooldown;
- action generation and value decomposition;
- safety decisions;
- migration package validation;
- ownership epoch and fencing logic;
- trace serialization and replay.

### 8.2 Contract and conformance tests

- each architecture adapter obeys the same lifecycle contract;
- provider-specific adapters cannot leak provider types into core contracts;
- execution events have stable identity and ordering;
- target staging cannot acquire ownership;
- policy cannot directly dispatch;
- transition manager cannot bypass the safety gate;
- evaluator data cannot enter online policy inputs.

### 8.3 Property-based and state-machine tests

Test invariants across generated event sequences:
- at most one active execution owner;
- ownership epochs never decrease;
- no target activation before ownership commit;
- stale state cannot authorize a transition;
- duplicate commands do not duplicate external effects where idempotency is supported;
- invalid migration state never activates;
- completed executions cannot silently resume;
- unknown outcomes are not converted to success.

### 8.4 Fault-injection tests

Inject failures during:
- source pause and quiescence;
- export and package sealing;
- target initialization and staging;
- semantic validation;
- ownership commit;
- target activation;
- source fencing;
- trace persistence;
- budget reservation/reconciliation;
- cancellation and deadline expiry;
- external operation completion with a lost acknowledgement.

### 8.5 Integration and replay tests

- deterministic mock architecture pair;
- end-to-end shadow-mode execution;
- replay from immutable observation/event fixtures;
- resource accounting reconciliation;
- crash/restart recovery from durable state;
- policy version reproducibility.

No test in this plan has been run by this phase. Existing mock tests for the fixed four-condition runner are not substitutes for these RAS tests.

## 9. Evidence and authorization gates

The prototype follows Phase 78J's staged evidence gates.

| Gate | Required evidence | Permitted activity |
|---|---|---|
| 0 — Specification and repository audit | Current path inventory, protected boundaries, approved contracts | Read-only inspection and design |
| 1 — Measurement/evaluator validation | Validated task scoring, event/resource measurement, leakage checks | Mock and offline validation after approval |
| 2 — Mechanism correctness | Contract, property, state-machine, and fault-injection evidence | Deterministic tests after explicit approval |
| 3 — Shadow-mode control loop | Complete observations, replayable proposals, no action dispatch | Shadow execution after explicit approval |
| 4 — Controlled action pilot | Safe eligible transitions, frozen protocol, budget and stop conditions | Pilot only after separate explicit authorization |
| 5 — Confirmatory policy evaluation | Preregistered hypotheses, benchmark split, policy freeze, power plan | Confirmatory experiments only after separate authorization |

Passing a gate requires recorded evidence and review. It is not automatic permission to proceed to the next gate.

## 10. Risks and unresolved engineering decisions

1. **Synchronous versus asynchronous execution.** Existing C1 is synchronous. A new async lifecycle adapter may wrap it, but cancellation cannot be assumed to stop a synchronous provider call already in progress.
2. **Durable event authority.** Decide whether SQLite is sufficient for a single-process prototype or whether a stronger event-log abstraction is required. Do not confuse the experiment ledger with runtime event durability.
3. **Ownership authority.** Specify the linearizable authority that issues epochs and fencing tokens. Local in-memory locks are insufficient for distributed ownership.
4. **External effects.** Define which tools/effects are allowed, how they are idempotent, and how ambiguous completion is reconciled. Begin with no irreversible external effects.
5. **Architecture compatibility.** Define which state can be transferred, transformed, or must be recomputed for each architecture pair.
6. **Progress validity.** Establish task-specific completion criteria and independent verification before using progress estimates for switching.
7. **Uncertainty calibration.** Obtain held-out calibration data and monitor distribution shift before interpreting estimates probabilistically.
8. **Cost comparability.** Separate estimated from realized costs; include model calls, tokens, latency, coordination, migration, retries, monitoring, and abandoned work.
9. **Concurrency and stale decisions.** Specify event watermarks, policy deadlines, idempotency keys, and per-execution serialization.
10. **Policy evaluation bias.** Switching is selected in response to poor or unusual execution states. Naive switched-versus-not-switched comparisons are confounded by indication.
11. **Scope creep.** Do not add learned policies, many architectures, and broad tool support before the narrow mechanism and shadow loop are validated.
12. **Repository drift.** Re-fetch files and inspect the target branch before implementation; this audit is a snapshot, not a permanent guarantee of repository state.

## 11. Protected boundaries and explicit prohibitions

The following must remain unchanged unless the user explicitly authorizes a specific modification:

- existing provider-agnostic synchronous `StepExecutor` contract and `StepExecution` semantics;
- existing `C1Agent` behavior;
- existing immutable checkpoint schema and SHA-256 manager;
- existing `FourConditionRunner` A/B/C/D definitions and execution semantics;
- existing OpenAI-specific executor and aggregator;
- frozen OpenAI pilot configuration and its prompts/settings;
- existing benchmark adapters, evaluation artifacts, and unrelated research;
- existing RACE work and untracked files.

Additional prohibitions:

- do not convert the fixed C1/C2 experiment into adaptive RAS;
- do not merge the initial causal study with the primary adaptive-policy evaluation;
- do not conflate the partial-execution recovery investigation with either study;
- do not claim tests passed unless they were run and results inspected;
- do not claim a pilot or benchmark result without an authorized execution and preserved artifacts;
- do not claim novelty as established without a current literature audit;
- do not claim safe migration from checkpoint hashing alone;
- do not claim exactly-once external effects without a supporting downstream guarantee.

## 12. Readiness verdict

**Verdict: design-ready for an additive, narrow prototype plan; not implementation-ready for live adaptive architecture switching.**

The branch contains meaningful foundations: a synchronous provider-agnostic step boundary, fixed C1 execution, immutable observable checkpoints, SHA-256 integrity verification, a fixed four-condition experiment runner, budget reservations/reconciliation, SQLite experiment persistence, and mock tests for parts of the fixed runner.

The missing core is the adaptive RAS control plane: architecture registry and capability declarations, initial selector, unified runtime observations, progress/failure/uncertainty monitors, consistent state builder, trigger engine, action candidates and value estimation, adaptive policy, independent safety authorization, migration and ownership fencing, orchestrator, decision trace, and RAS evaluation implementation.

The most defensible next move is not to start with a broad multi-agent runtime or learned policy. It is to approve the additive contracts and architecture registry, preserve the existing experiment implementation, and build toward a deterministic shadow-mode loop. Live switching must wait until a second independently supported architecture and safe ownership/migration semantics exist.

## 13. Next phase

**Phase 78L — RAS Core Contracts and Architecture Registry: Detailed Implementation Design**

Phase 78L should translate M1 and M2 into file-by-file implementation specifications, type definitions, invariants, dependency boundaries, and acceptance tests. It should remain design-only unless implementation is explicitly authorized. Before any source changes, re-check the target branch and path existence, obtain approval for the exact files to create, and preserve all protected components.

---

**Phase 78K conclusion:** the repository has reusable experimental primitives, not a completed adaptive RAS runtime. The next engineering step is additive contract and registry design, followed by a shadow-mode control loop—not modification of the fixed four-condition experiment.
