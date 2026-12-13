# Phase 78A — Repository-to-Master-Specification Mapping and Dependency Audit

**Status:** Read-only audit completed; this document records findings and a proposed project structure.  
**Audit target:** `saanvims17/Collective-Intelligence-Lab`  
**Branch audited:** `research/race-v2-stochastic-simulator`  
**Research area:** `research/runtime_architecture_switching/`  
**Scope:** Remote repository snapshot. No local working-tree inspection, tests, experiments, or implementation changes were performed as part of this audit.

> This document is an architectural audit and proposal. The proposed structure is not a claim that the listed modules already exist, and it does not authorize implementation.

---

## 1. Research context and scope hierarchy

The central research direction is **Runtime Architecture Switching (RAS)**: an orchestrator adaptively selects and switches execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost.

Three related but distinct evidence layers must remain distinguishable:

1. **Primary RAS research:** evaluate an adaptive runtime policy that chooses whether to continue, recover, switch architecture, switch model, jointly switch, or abstain.
2. **Initial causal architecture-switch study:** evaluate a predefined C1-to-C2 intervention at a controlled checkpoint. This is a causal foundation, not a complete adaptive orchestrator.
3. **Supporting partial-execution recovery investigation:** compare recovery actions and side-effect handling after partial execution failure. This remains a separate study and must not be conflated with the CIL four-condition experiment.

The existing four-condition design retains its definitions:

| Arm | Definition |
|---|---|
| A — Continue | Original C1 execution continues its existing response chain |
| B — Restart | Fresh C1 starts from the original task and fixed evidence |
| C — Resume | Fresh C1 resumes from the common immutable checkpoint |
| D — Switch | Three independent agents receive the checkpoint; centralized aggregation produces the result |

The primary initial causal contrast is D versus C. The supporting recovery study retains its separately defined recovery actions and side-effect factor.

## 2. Repository components mapped to the RAS master architecture

The following inventory is based on the remote files inspected during the audit.

| Master RAS capability | Existing repository foundation | Assessment |
|---|---|---|
| Task characterization | MuSiQue benchmark adapter and task data | Partial |
| Initial architecture selection | No dedicated selector identified in inspected implementation | Missing |
| Architecture registry | Fixed C1 and three-agent execution paths | Partial |
| Execution runtime | C1 agent and `FourConditionRunner` | Partial |
| Runtime monitoring | Request metrics and execution-state records | Partial |
| Runtime state construction | Existing `ExecutionState` and checkpoint schema | Partial |
| Trigger detection | No adaptive trigger component identified | Missing |
| Action-value estimation | No decision-value estimator identified | Missing |
| Adaptive RAS policy | No runtime policy identified | Missing |
| Safety enforcement | Budget guard and schema/integrity validation | Partial |
| Transition management | Checkpoint persistence and fixed experimental branching | Partial |
| Decision-level tracing | Experiment ledger and request metrics | Partial |
| Evaluation | MuSiQue evaluation and experiment outcomes | Partial |
| Policy versioning | No dedicated policy registry identified | Missing |

### 2.1 Reusable foundations

**Execution interface.** `src/agent/c1.py` contains a provider-agnostic `StepExecutor` protocol and `StepExecution` result. This is useful for sequential step execution, but it is not a complete architecture-level lifecycle contract for parallel, hierarchical, or specialized architectures.

**Checkpoint and integrity.** `src/checkpoint/schema.py` defines immutable Pydantic representations of tasks, evidence, execution state, and checkpoint metadata. `src/checkpoint/manager.py` handles canonical serialization, SHA-256 integrity, exclusive checkpoint creation, and verification. This is a sound basis for state capture, but not yet a complete cross-architecture migration protocol.

**Fixed experimental runner.** `src/agent/experiment_runner.py` implements the existing `FourConditionRunner` for predefined A/B/C/D conditions, including the three-agent path and centralized aggregation. Preserve its fixed experimental semantics. Do not repurpose it as the adaptive orchestrator.

**Resource enforcement.** `src/budget/guard.py` and related budget configuration provide spending reservations, usage reconciliation, condition-level controls, and budget-halt behavior. These can be reused as enforcement primitives. They do not estimate the expected value of a runtime switch.

**Persistence.** `src/persistence/database.py` and `src/persistence/experiment_ledger.py` provide experiment persistence. Their current records are oriented around runs, conditions, agents, and resource use; a first-class decision timeline and transition trace are still required for adaptive RAS evaluation.

**Benchmark and evaluation.** The MuSiQue adapter, checkpoint integration, prediction generation, and evaluator provide an initial benchmark path. Generalization to other task families and validation of architecture comparability remain open.

### 2.2 Critical boundary

The existing `FourConditionRunner` does not monitor live task progress and choose among runtime actions. It executes predefined conditions. The adaptive RAS orchestrator must therefore be a separate layer.

The existing checkpoint captures and validates execution state, but does not prove that a target architecture can reconstruct all dependencies, execution ownership, in-flight operations, and external effects. A separate migration package and validation protocol are needed.

Budget enforcement and action optimization are different responsibilities: the budget guard enforces resource limits; an action-value estimator predicts whether an action is worth its incremental cost.

## 3. State and contract design implications

Avoid expanding the existing `ExecutionState` into a catch-all RAS object. Separate these conceptual records:

- **ExecutionState:** task progress and current execution result.
- **RuntimeObservation:** time-indexed progress, health, failure, uncertainty, coordination, and resource signals.
- **ArchitectureState:** architecture identity/version, active components, dependency structure, execution ownership, and migration metadata.
- **MigrationPackage:** validated transferable task context, completed work, pending dependencies, failure context, external-effect ledger, resource state, and provenance.

The policy consumes a composed decision state, for example:

```text
S_t = (TaskContext, ExecutionState, RuntimeObservation,
       ArchitectureState, IntegrityState, ResourceState)
```

The action contract should distinguish at least:

- Continue
- Recover
- ArchitectureSwitch
- ModelSwitch
- JointSwitch
- Abstain

The safety gate independently validates feasibility and safety. The transition manager executes an approved transition; it does not decide whether the transition is beneficial.

## 4. Proposed RAS project structure

The following is the recommended target structure for a separately bounded RAS implementation layer. It is a design proposal, not an existing-file inventory.

```text
research/runtime_architecture_switching/
│
├── README.md
├── research_problem.md
├── methodology.md
├── experiment_design.md
├── statistical_analysis_plan.md
├── decision_log.md
│
├── architectures/
│   ├── c1_spec.md
│   ├── architecture_catalog.md
│   └── transition_semantics.md
│
├── benchmark/
│   ├── benchmark_plan.md
│   └── technical_pilot_protocol.md
│
├── audits/
│   └── phase_78a_repository_mapping.md
│
├── src/
│   ├── agent/                         # Existing fixed-study execution components
│   ├── checkpoint/                    # Existing checkpoint infrastructure
│   ├── budget/                        # Existing resource enforcement
│   ├── persistence/                   # Existing experiment persistence
│   ├── benchmark/                     # Existing benchmark adapters/evaluators
│   │
│   └── ras/                           # Proposed isolated adaptive RAS layer
│       ├── __init__.py
│       │
│       ├── contracts/
│       │   ├── architecture.py         # Architecture lifecycle and result contracts
│       │   ├── observation.py          # Runtime observation schema
│       │   ├── state.py                # Composed decision-state schema
│       │   ├── action.py               # Runtime action and rationale schema
│       │   ├── migration.py            # Migration package and transition contracts
│       │   └── trace.py                # Decision and transition trace schema
│       │
│       ├── architectures/
│       │   ├── registry.py             # Architecture registration and lookup
│       │   ├── single_agent.py         # A1 adapter
│       │   ├── parallel_multi_agent.py # A2 adapter
│       │   ├── hierarchical.py         # A3 adapter
│       │   └── specialized.py          # A4 adapter
│       │
│       ├── monitoring/
│       │   ├── runtime_monitor.py      # Collect runtime signals
│       │   ├── progress_estimator.py   # Estimate progress/stagnation
│       │   ├── failure_detector.py     # Classify execution failures
│       │   ├── uncertainty_estimator.py# Estimate uncertainty/calibration
│       │   └── resource_monitor.py     # Observe cost, tokens, latency, budget
│       │
│       ├── state/
│       │   ├── state_builder.py        # Compose policy-visible state
│       │   ├── integrity_validator.py  # Validate state consistency
│       │   └── external_effects.py     # Track side effects and idempotency
│       │
│       ├── selection/
│       │   └── initial_selector.py     # Task-start architecture selection
│       │
│       ├── policy/
│       │   ├── trigger_detector.py     # Detect decision opportunities
│       │   ├── action_value.py         # Estimate outcome/cost/latency value
│       │   ├── rule_based_policy.py    # Transparent adaptive baseline
│       │   ├── learned_policy.py       # Learned runtime policy
│       │   └── uncertainty_aware.py    # Uncertainty-aware policy
│       │
│       ├── safety/
│       │   └── action_safety_gate.py   # Independent action feasibility checks
│       │
│       ├── transitions/
│       │   ├── transition_manager.py   # Execute approved architecture changes
│       │   ├── migration_builder.py    # Build migration package
│       │   ├── migration_validator.py  # Validate target reconstruction
│       │   └── rollback_handler.py     # Handle failed/incomplete transitions
│       │
│       ├── orchestration/
│       │   └── ras_orchestrator.py     # Coordinate monitor-policy-gate-runtime
│       │
│       ├── tracing/
│       │   ├── decision_trace.py       # Record proposed/selected/rejected actions
│       │   └── transition_trace.py     # Record migration lifecycle and outcomes
│       │
│       └── evaluation/
│           ├── policy_evaluator.py     # Compare policy outcomes
│           ├── regret.py               # Evaluate decision regret
│           └── calibration.py          # Evaluate confidence calibration
│
└── tests/
    ├── agent/                          # Existing fixed-study tests
    ├── checkpoint/                     # Existing checkpoint tests
    ├── budget/                         # Existing budget tests
    ├── persistence/                    # Existing persistence tests
    └── ras/                            # Proposed isolated RAS tests
        ├── contracts/
        ├── architectures/
        ├── monitoring/
        ├── state/
        ├── selection/
        ├── policy/
        ├── safety/
        ├── transitions/
        ├── orchestration/
        ├── tracing/
        └── evaluation/
```

### 4.1 Structure principles

1. Keep `src/ras/` isolated from the existing fixed experimental runner.
2. Reuse checkpoint, budget, persistence, benchmark, and provider-agnostic execution interfaces through explicit adapters.
3. Keep provider-specific executors and aggregators outside the policy layer.
4. Treat architecture implementations as registered adapters conforming to a shared architecture contract.
5. Keep monitoring, policy, safety, transition execution, and evaluation independently testable.
6. Record proposed, rejected, selected, and completed actions for reproducibility.
7. Do not create every proposed module at once; introduce contracts first and implement incrementally.

## 5. Recommended dependency direction

```text
Task Characterizer
       │
       ▼
Initial Architecture Selector ───► Architecture Registry
       │                                  │
       ▼                                  │
RAS Orchestrator ◄────────────────────────┘
       │
       ▼
Runtime Monitor ──► Runtime State Builder
                          │
                          ▼
                     RAS Policy
                          │ proposed action
                          ▼
                  Independent Safety Gate ◄── Budget Guard
                     │             │
                 Continue        Switch
                     │             │
                     ▼             ▼
              Current Runtime  Transition Manager
                     │             │
                     └──────┬──────┘
                            ▼
                    Decision/Execution Trace
                            │
                 ┌──────────┴──────────┐
                 ▼                     ▼
          Experiment Ledger       Evaluator
```

Dependency rules:

- The RAS policy must not call provider APIs or persistence directly.
- The policy proposes an action; the safety gate authorizes or rejects it.
- The transition manager executes approved transitions but does not optimize the decision.
- Architecture adapters implement the shared architecture contract.
- The evaluator must not leak evaluation-only information into policy-visible observations.
- The ledger stores decision provenance without changing the semantics of existing fixed-study records.

## 6. Implementation dependency order

| Order | Work item | Prerequisite |
|---:|---|---|
| 1 | Architecture and execution contracts | Existing execution interface audit |
| 2 | Observation and decision-state contracts | Existing checkpoint and metrics schemas |
| 3 | Action and decision-trace contracts | State and architecture contracts |
| 4 | Architecture registry and adapters | Architecture contract |
| 5 | Runtime monitor and state builder | Observation contract |
| 6 | Initial task-start selector | Task features and architecture registry |
| 7 | Independent safety gate | Action contract and budget interfaces |
| 8 | Migration package and transition manager | Migration contract and architecture adapters |
| 9 | Rule-based runtime policy | State, action, cost, and safety contracts |
| 10 | RAS orchestrator | Monitor, policy, gate, registry, transition manager |
| 11 | Decision tracing and persistence adapter | Decision and transition trace contracts |
| 12 | Policy evaluation | Traces and benchmark evaluator |
| 13 | Learned and uncertainty-aware policies | Validated baseline traces and training/validation separation |

## 7. Audit findings and unresolved items

| Finding | Required treatment |
|---|---|
| Existing runner is fixed-condition, not adaptive | Preserve it; add a separate RAS orchestrator |
| Existing checkpoint is not a full migration package | Add separate migration contracts |
| Existing ledger lacks a decision timeline | Add a RAS decision-trace layer |
| Budget guard enforces limits but does not value actions | Keep enforcement separate from action-value estimation |
| Step executor is not an architecture lifecycle API | Define an architecture-level contract |
| Fixed C1/C2 implementation is not the full architecture catalog | Add adapters incrementally |
| Technical pilot manifest provenance was unresolved in the earlier scope audit | Do not treat its existence as approval or execution authorization |
| SAP randomization and fixed runner execution order require reconciliation | Resolve before confirmatory runs |
| Technical feasibility pilot differs from methodological pilot | Keep pilot stages distinct |

The final architecture catalog, task families, benchmark validity, evaluator, resource ceilings, policy thresholds, sample size, power analysis, and novelty claim remain open research decisions.

## 8. Protected repository boundaries

The following constraints remain mandatory:

- Do not modify or overwrite the existing OpenAI-specific executor or aggregator.
- Do not alter the frozen OpenAI pilot configuration.
- Do not repurpose or silently change the existing four-condition experiment.
- Preserve existing untracked files and unrelated research work.
- If local Ollama support is needed, add separate provider-specific files and tests, reusing provider-agnostic interfaces where appropriate.
- Do not execute pilots or confirmatory experiments without explicit protocol approval.

## 9. Phase 78A conclusion

The repository provides useful foundations for sequential execution, checkpoint integrity, fixed-condition experimentation, budget enforcement, persistence, and benchmark evaluation. It does not yet implement the adaptive decision and transition capabilities required by the central RAS research question.

**Recommended direction:** introduce a separately bounded `src/ras/` layer, beginning with architecture, observation, action, migration, safety, and trace contracts. Preserve the current experimental infrastructure as a reusable foundation rather than replacing it.

**Phase status:** audit and proposed project structure documented. No code implementation, tests, or experiments are claimed.
