# Phase 78G — Runtime Action Space, Decision Policy, and Action-Value Estimation

**Status:** Design specification complete; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Inputs:** Phases 78A–78F

## 1. Purpose and research relationship

Phase 78G specifies the decision layer that operates after execution begins. It defines the actions available to the runtime orchestrator, how candidate actions are generated and screened, how expected action value is estimated, and how a policy selects among continuing, recovering, switching, or abstaining.

The primary research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

Phase 78F established task-start architecture selection and capability feasibility. Phase 78E established runtime monitoring and uncertainty signals. Phase 78C established lifecycle and ownership constraints. Phase 78G connects these foundations into a decision-policy contract.

The runtime policy proposes a typed action from a consistent runtime snapshot. Independent safety and feasibility checks authorize or reject the proposal. The transition manager or execution controller performs only authorized operations and records their outcomes.

### 1.1 Objectives

1. Define a typed runtime action space and action parameters.
2. Separate action generation, feasibility screening, value estimation, policy selection, authorization, and execution.
3. Define action-value estimation for success, quality, cost, latency, risk, and uncertainty.
4. Account for switching, migration, coordination, abandoned work, and recovery costs.
5. Define rule-based, learned, and uncertainty-aware policy families without prematurely selecting a winner.
6. Specify decision timing, hysteresis, cooldown, and repeated-action control.
7. Establish policy traces, evaluation estimands, and contract tests.

### 1.2 Non-goals

This phase does not implement a policy, train a model, select numerical thresholds, validate a reward function, or run experiments. It does not change the initial selector defined in Phase 78F, the fixed four-condition experiment, or the supporting recovery study.

## 2. Runtime decision contract

A runtime decision is a bounded evaluation over a versioned snapshot of the logical execution. It must be reproducible from the inputs and policy artifacts recorded at decision time.

### 2.1 Decision input

Candidate RuntimeDecisionInput includes:

- decision_id and logical_execution_id;
- task descriptor and version;
- current architecture and architecture-segment identity;
- current ownership epoch and state version;
- immutable runtime-state snapshot reference;
- observation and event watermarks;
- monitor assessments and evidence references;
- current task requirements and remaining-work estimate;
- execution, branch, and coordination history;
- checkpoint and migration readiness;
- external-effect ledger status;
- resource usage, reservations, and remaining budget;
- architecture capability catalog snapshot;
- model/provider configuration snapshot;
- policy version and configuration digest;
- decision deadline and permitted action set.

The decision input must identify which information was available at the decision boundary. No future outcome or post-hoc evaluator information may enter the online policy.

### 2.2 Decision output

Candidate RuntimeDecision includes:

- decision_id and input snapshot identity;
- generated candidate actions;
- feasibility results and exclusion reasons;
- estimated action outcomes and uncertainty;
- selected proposal or abstention;
- policy rationale represented as structured evidence and reason codes;
- policy version and estimator versions;
- safety-gate request/result reference;
- decision timestamp and event sequence;
- idempotency key and decision expiry;
- execution/transition result reference, populated after action handling.

The policy proposal and eventual action outcome are separate records. A proposal is not proof of authorization or execution.

### 2.3 Decision stages

    Consistent runtime snapshot
             |
             v
    Trigger / decision eligibility
             |
             v
    Candidate action generation
             |
             v
    Hard feasibility filtering
             |
             v
    Outcome and cost estimation
             |
             v
    Policy comparison / selection
             |
             v
    Independent safety authorization
             |
             v
    Action dispatch / transition manager
             |
             v
    Outcome observation and trace closure

Each stage should have a typed input/output contract and failure behavior. A failure in estimation or policy evaluation must not silently dispatch a partially evaluated action.

## 3. Runtime action space

The action space represents distinct operational choices. Actions are not interchangeable labels for generic retry behavior.

### 3.1 Action catalog

| Action | Meaning | Typical preconditions |
|---|---|---|
| Continue | Keep the current execution and architecture active | Current owner valid; no mandatory stop condition |
| Recover | Apply a defined recovery operation within the current architecture or execution context | Recovery strategy identified; state and effects understood |
| ArchitectureSwitch | Transfer execution to a different architecture family or implementation | Target feasible; migration and ownership protocol available |
| ModelSwitch | Change model/provider allocation while preserving architecture topology | Target model feasible; model-level state/configuration transfer valid |
| JointSwitch | Change architecture and model/provider allocation in one coordinated plan | Both dimensions feasible; combined transition explicitly validated |
| Abstain | Do not initiate a risky or unsupported action; defer, request clarification, or require human review | Evidence, feasibility, or safety is insufficient |

An action must specify its intended scope and target. “Switch” without a target architecture, target implementation, migration plan, or target model configuration is not an executable proposal.

### 3.2 Continue

Continue preserves the current architecture and execution owner. It may include normal next-step execution under the current configuration, but it must not conceal a retry, reset, rollback, or model reconfiguration.

Required fields:
- current architecture/instance identity;
- expected next execution boundary;
- budget and deadline availability;
- unresolved warnings;
- continuation rationale.

Continue is not automatically safe. It is infeasible if the current owner is fenced, state integrity is invalid, the task is cancelled, or a hard safety stop applies.

### 3.3 Recover

Recovery identifies a concrete recovery class rather than a generic instruction to “try again.”

Candidate recovery classes:
- retry a transient failed operation with bounded retry policy;
- resume from a validated checkpoint;
- re-execute a failed step with preserved state;
- rollback to a validated state where rollback semantics exist;
- reconcile an ambiguous external operation;
- restart within the same architecture under an explicit state/effect policy;
- reduce scope or request human intervention.

Each recovery proposal must state:
- recovery type and target execution/segment;
- checkpoint/state version;
- retained and discarded state;
- side-effect policy;
- idempotency and deduplication requirements;
- retry count/deadline/budget;
- expected effect on remaining work;
- conditions under which recovery must stop.

Recovery does not necessarily change architecture. It must not be used as an alias for architecture switching.

### 3.4 ArchitectureSwitch

ArchitectureSwitch changes execution topology or architecture implementation while preserving logical task identity.

Required fields:
- source architecture and instance;
- target architecture family, implementation, and version;
- target capability evidence;
- migration package reference;
- expected ownership transition;
- source quiescence requirements;
- target staging/readiness requirements;
- transition cost and failure bounds;
- post-commit verification plan;
- fallback/reconciliation plan.

The switch must follow Phase 78C lifecycle and ownership semantics. The policy cannot activate a target or transfer ownership itself.

### 3.5 ModelSwitch

ModelSwitch changes model/provider allocation without changing architecture topology.

Required fields:
- source and target model/provider configuration;
- component/role scope;
- model capability and context compatibility;
- prompt/configuration and state portability assessment;
- provider availability and quota;
- expected quality, latency, and cost change;
- model-switch-specific risks and validation.

A change to a supervisor model within a hierarchical architecture may be a ModelSwitch if topology and coordination structure remain unchanged. Replacing the hierarchy with a single agent is an ArchitectureSwitch.

### 3.6 JointSwitch

JointSwitch is a coordinated change to both architecture and model/provider configuration. It must not be represented as two unrelated actions if intermediate configurations would be unsafe or semantically invalid.

The proposal must describe:
- source and target architecture;
- source and target model allocation;
- a single logical transition plan;
- compatibility of every target component;
- combined resource reservation;
- migration and ownership semantics;
- partial-failure handling;
- whether atomic activation is supported or a staged sequence is required.

If the implementation cannot safely coordinate both dimensions, the candidate must be decomposed into a validated sequence or rejected. Do not assume atomicity.

### 3.7 Abstain

Abstain is an explicit policy output, not a missing decision. It is appropriate when:
- all candidate actions are infeasible;
- critical state or external effects are unknown;
- uncertainty is too high for the available risk tolerance;
- expected benefit does not justify transition risk;
- safety authorization is unavailable;
- budget/deadline constraints prevent a defensible action;
- human judgment or task clarification is required.

Abstention should include a reason code, unresolved evidence, safe holding behavior, and escalation destination. A task may remain paused or enter a controlled safe state; abstention must not imply that execution has magically stopped.

## 4. Candidate action generation

The action generator enumerates actions supported by the current state, architecture registry, recovery catalog, and deployment configuration.

### 4.1 Generation sources

- monitor triggers and deterioration/opportunity signals from Phase 78E;
- capability mismatch or newly discovered task requirement;
- failure/recovery classification;
- budget, latency, or quota constraints;
- uncertainty and calibration alarms;
- architecture availability/health;
- checkpoint and migration readiness;
- operator or policy-imposed restrictions.

A trigger may prompt evaluation but does not itself select or authorize an action.

### 4.2 Candidate completeness and boundedness

Candidate generation should:
- include Continue when it is valid;
- include only recovery operations with defined semantics;
- include architecture targets passing preliminary catalog checks;
- include model targets compatible with the affected component;
- include JointSwitch only when combined transition support exists;
- always retain Abstain as a policy option;
- cap candidate count using explicit, versioned rules;
- avoid duplicate candidates with semantically equivalent effects.

The candidate set and generation rules must be recorded. An omitted action can bias policy evaluation, so omission reasons matter.

### 4.3 Candidate identity

Each candidate receives a stable identity derived from:
- action type;
- source execution/architecture version;
- target configuration;
- recovery strategy;
- migration plan version;
- relevant resource/constraint snapshot.

Candidate identity supports deduplication, idempotency, and trace linkage. It must not depend on nondeterministic iteration order.

## 5. Hard feasibility and safety screening

The action evaluator first determines whether an action is operationally and legally admissible under the current state. Utility ranking happens only after hard constraints are applied.

### 5.1 Common feasibility dimensions

- task and execution lifecycle status;
- current ownership token and fencing epoch;
- state/checkpoint integrity;
- target architecture/model capability compatibility;
- permission and security boundaries;
- privacy/data handling constraints;
- external-effect ambiguity and idempotency;
- resource and budget reservations;
- deadline and timeout feasibility;
- source quiescence and target readiness;
- transition support and version compatibility;
- cancellation and concurrent-decision status.

### 5.2 Action-specific checks

**Continue**
- owner is active and valid;
- state is sufficiently trustworthy;
- no hard stop or cancellation exists;
- remaining resources and deadline permit continuation.

**Recover**
- recovery strategy is defined and permitted;
- source state/checkpoint is valid for the selected recovery;
- external effects are reconciled or safely fenced;
- retry/rollback semantics are supported;
- retry budget and deadline remain.

**ArchitectureSwitch**
- target architecture is feasible for remaining task requirements;
- target supports required state and lifecycle operations;
- migration package can be constructed and validated;
- ownership transfer can be fenced;
- target resource reservation is available.

**ModelSwitch**
- target model/provider supports the affected role and task;
- context and state can be transferred appropriately;
- credentials/permissions are available without exposing secrets to policy traces;
- quota, rate limits, and budget permit the switch.

**JointSwitch**
- all architecture and model checks pass;
- combined transition sequence is defined;
- no unsafe intermediate state is exposed;
- combined capacity is reserved or safely staged.

**Abstain**
- always available as a decision output, subject to a defined safe-hold/escalation procedure.

### 5.3 Feasibility status

Use explicit statuses:
- FEASIBLE;
- INFEASIBLE;
- UNKNOWN;
- EXPIRED;
- NOT_EVALUATED.

UNKNOWN is not FEASIBLE. A strict safety profile should reject or defer actions whose critical requirements remain unknown. The policy may still choose Abstain.

### 5.4 Safety authority separation

The policy proposes. The independent safety gate authorizes or rejects. The transition manager executes only authorized actions.

The policy must not:
- override permissions;
- fabricate capability evidence;
- bypass the budget guard;
- transfer ownership;
- mark a migration package valid;
- reinterpret an ambiguous external effect as completed;
- suppress a safety rejection by selecting the same action under another label.

Safety constraints are not merely penalties in an expected-utility function.

## 6. Action outcome and value estimation

Action-value estimation predicts the consequences of taking an action from the current state. It is a decision aid, not a guarantee.

### 6.1 Outcome dimensions

For action a at state S_t, estimate a distribution or defensible interval over:
- probability of eventual task success;
- expected task quality conditional on completion;
- expected remaining execution cost;
- expected wall-clock latency;
- expected coordination overhead;
- expected transition/migration cost;
- expected recovery/reconciliation cost;
- probability and severity of operational failure;
- probability of state loss or inconsistent state;
- probability of external-effect duplication or ambiguity;
- uncertainty in each estimate.

Separate task success from task quality and operational safety. A task can produce a plausible answer while violating state-integrity or external-effect constraints.

### 6.2 Remaining-work framing

The relevant comparison is the value of future outcomes from the current state, not total cost from task start alone.

    V(a | S_t) =
        E[U_terminal | S_t, a]
        - E[C_future | S_t, a]
        - E[L_future_penalty | S_t, a]
        - E[OperationalLoss | S_t, a]

where:
- U_terminal represents task outcome utility;
- C_future includes all remaining execution and action-specific overhead;
- L_future_penalty represents deadline/latency disutility;
- OperationalLoss represents explicitly modeled non-task harms.

This is a conceptual decomposition. Do not double-count costs or safety constraints. Use consistent units and predeclared normalization if a scalar utility is used.

### 6.3 Action-specific cost accounting

Total future cost should distinguish:

    C_future =
        C_execution
      + C_coordination
      + C_migration
      + C_recovery
      + C_abandoned_work
      + C_external_reconciliation
      + C_observation_and_policy

Not every action incurs every term. Continue may still incur monitoring and execution cost. ArchitectureSwitch may incur target initialization, export/import, validation, and abandoned-work cost. ModelSwitch may incur provider setup, context reconstruction, and quota cost.

Record both estimated and realized costs. Do not treat reserved capacity as realized consumption or token ceilings as actual usage.

### 6.4 Switching threshold and value of adaptation

A switch should be considered only when its expected incremental value exceeds the value of continuing or another feasible action by enough to justify estimation error and transition risk.

For candidate switch action s relative to Continue c:

    DeltaV(s, c | S_t) = V(s | S_t) - V(c | S_t)

A positive point estimate alone is insufficient. Decision rules may require:
- a minimum improvement margin;
- a confidence or credible bound above zero;
- persistence across observations;
- acceptable transition risk;
- sufficient remaining task horizon to recover switching overhead.

Thresholds must be calibrated and frozen for evaluation. They are not specified numerically in this phase.

### 6.5 Avoid sunk-cost and optimistic-comparison errors

- Past cost is sunk for prospective action choice, but abandoned work and future rework are not.
- Compare all actions from the same state snapshot and time boundary.
- Include the cost of work lost or repeated during transition.
- Use comparable outcome definitions and evaluation horizons.
- Do not compare best-case target performance with average continuation performance.
- Account for the possibility that switching consumes time and budget without improving the outcome.

## 7. Uncertainty-aware action selection

Action estimates are often sparse, correlated, or out of distribution. A policy must know when it does not know.

### 7.1 Uncertainty dimensions

Preserve separate uncertainty for:
- task progress and remaining work;
- eventual task success/quality;
- failure probability;
- action cost and latency;
- migration completion and duration;
- state portability;
- side-effect reconciliation;
- model/provider behavior;
- distribution shift and estimator applicability.

Do not collapse all uncertainty into a single confidence score unless its semantics and calibration are established.

### 7.2 Decision methods

Candidate methods include:
- expected utility with calibrated predictive distributions;
- conservative lower confidence bounds on benefit;
- upper confidence bounds on cost/risk;
- robust optimization over plausible parameter ranges;
- constrained optimization with explicit safety/resource constraints;
- Pareto ranking for quality, cost, latency, and risk;
- sequential evidence accumulation for repeated observations.

The selected method should reflect data availability and risk. A mathematically sophisticated score with uncalibrated inputs is not more reliable than a transparent rule.

### 7.3 Correlated estimates

Quality, cost, latency, and failure estimates may be correlated. For example, parallel execution may reduce latency while increasing cost and integration risk. Joint uncertainty should be modeled where enough data exists; otherwise state the independence assumption and test sensitivity.

### 7.4 Abstention under uncertainty

Define abstention conditions before evaluation. Examples:
- no action has a defensible advantage;
- uncertainty intervals overlap materially;
- critical migration or effect state is unknown;
- model is out of distribution;
- estimated transition risk exceeds the allowed envelope.

Measure abstention rate and downstream resolution outcomes. Excessive abstention may make a policy unusable; insufficient abstention may make it unsafe.

## 8. Policy families and comparison

This phase defines candidate policy families, not a selected winner.

### 8.1 P0 — Fixed continuation

Always continue the initially selected architecture unless a mandatory safety stop prevents it. This is a baseline, not an adaptive policy.

### 8.2 P1 — Rule-based runtime policy

Uses explicit monitor signals, validated thresholds, action feasibility, and predeclared rules. Advantages include interpretability and low training-data demand. Risks include brittle thresholds, interactions, and poor generalization.

### 8.3 P2 — Value-based policy

Estimates the expected value of feasible actions and selects the highest-valued action subject to constraints. Its validity depends on calibration, counterfactual coverage, and action outcome data.

### 8.4 P3 — Uncertainty-aware policy

Uses predictive uncertainty and conservative decision criteria to avoid unjustified switching. It may prefer continuation or abstention when evidence is weak.

### 8.5 P4 — Learned policy

Learns a mapping from runtime state to action or action ranking using logged/simulated outcomes. It requires careful treatment of policy-induced data bias, action-selection confounding, sparse outcomes for rarely selected actions, off-policy evaluation assumptions, distribution shift, and safety constraints.

A learned policy must not be deployed solely because it performs well on data generated by its own biased action choices.

### 8.6 P5 — Hybrid policy

Combines hard rule-based safety/feasibility constraints with learned or value-based ranking among permitted actions. This is a candidate architecture for later study, not an asserted optimum.

### 8.7 Policy comparison matrix

| Policy | Runtime adaptation | Data demand | Interpretability | Main evaluation risk |
|---|---|---|---|---|
| P0 Fixed continuation | No | Low | High | Weak adaptive baseline if poorly specified |
| P1 Rule-based | Yes | Low–medium | High | Threshold brittleness |
| P2 Value-based | Yes | Medium–high | Medium | Miscalibrated counterfactual values |
| P3 Uncertainty-aware | Yes | Medium–high | Medium | Over-abstention or conservative bias |
| P4 Learned | Yes | High | Variable | Confounding and distribution shift |
| P5 Hybrid | Yes | Medium–high | Medium–high | Complex interaction and validation burden |

Policy labels are local research identifiers and should be versioned if the candidate set changes.

## 9. Decision timing, hysteresis, and repeated actions

A runtime policy should not reevaluate and switch on every minor metric fluctuation.

### 9.1 Decision eligibility

A decision may be triggered by:
- persistent progress stall or deterioration;
- repeated operation failure;
- rising uncertainty or detected distribution shift;
- newly discovered capability mismatch;
- resource or deadline pressure;
- coordination degradation;
- architecture opportunity with sufficient expected remaining benefit;
- recovery or migration event requiring a new decision.

Not every monitor event should trigger a full policy evaluation. Event aggregation and minimum observation quality are required.

### 9.2 Hysteresis and cooldown

Candidate controls:
- minimum persistence duration or observation count;
- switch-improvement margin;
- cooldown after successful or failed transition;
- maximum switches per execution;
- no-repeat guard for identical failed action;
- minimum remaining-work horizon;
- escalation after repeated policy indecision.

These controls must be action- and task-sensitive where justified. Their values require calibration and pre-registration for confirmatory evaluation.

### 9.3 Decision concurrency

Multiple triggers may arrive concurrently. The decision coordinator must:
- bind evaluation to one state/ownership version;
- deduplicate equivalent triggers;
- serialize or safely arbitrate decisions per logical execution;
- invalidate proposals if the state version changes;
- prevent two transitions from claiming the same source owner;
- use idempotency keys and expiry;
- preserve rejected/stale proposals in the trace.

A stale proposal must be re-evaluated against a new snapshot, not blindly replayed.

## 10. Policy learning and counterfactual evidence

Action-value estimates are difficult because only the chosen action's outcome is observed for a given execution.

### 10.1 Data record

For each decision, retain:
- state feature snapshot and provenance;
- candidate set and generation rules;
- feasibility outcomes;
- selected action and propensity/probability where applicable;
- estimator predictions and uncertainty;
- policy version;
- authorization and execution outcomes;
- terminal task outcome;
- realized resource usage and transition overhead;
- censoring, timeout, and missing outcome indicators.

### 10.2 Off-policy evaluation

Possible methods include inverse propensity weighting, doubly robust estimators, outcome modeling, and carefully designed replay/simulation. Each requires assumptions such as action support/positivity, consistent treatment definitions, and adequate confounder measurement.

Do not claim unbiased counterfactual estimates if behavior-policy action probabilities are unavailable, important state variables are unlogged, candidate actions were not feasible or observable under the historical policy, outcomes are censored in action-dependent ways, or simulator dynamics are not validated.

### 10.3 Safe data collection

Exploration must be bounded by hard feasibility and safety constraints. Randomized action selection is not appropriate for actions with unacceptable risk or unsupported migration semantics. A policy may explore only among actions already approved for the relevant environment and task class.

### 10.4 Simulator role

A simulator can support stress testing and controlled policy comparisons, but simulator fidelity must be validated against observed execution. Report simulator-only findings separately from real execution evidence. Never present simulated outcomes as production or benchmark measurements.

## 11. Decision tracing and auditability

Every decision attempt must be reconstructable without storing hidden reasoning or sensitive content.

Candidate PolicyDecisionTrace fields:
- decision and logical execution IDs;
- input state/snapshot versions and watermarks;
- trigger references;
- candidate actions and generation provenance;
- feasibility status and reason codes;
- estimator/predictor versions;
- predicted outcomes, intervals, and assumptions;
- objective/constraint configuration;
- selected action or abstention;
- rejected alternatives and comparative rationale;
- policy version and configuration digest;
- safety-gate decision reference;
- action dispatch/transition reference;
- realized outcomes and costs;
- trace completeness and correction events.

The trace should distinguish observed facts, monitor-derived assessments, model predictions, policy proposals, safety authorization, executed operation, observed outcome, and evaluator-derived labels. This prevents a prediction from being mistaken for a fact or a proposed action from being mistaken for a completed transition.

## 12. Evaluation design

### 12.1 Primary policy-level estimand

The primary adaptive-policy estimand should compare a frozen runtime-adaptive policy with a strong task-start-only architecture selector under the same task distribution, information cutoff, resource constraints, and evaluation horizon.

A candidate outcome is a vector:
- task success rate;
- task quality;
- total realized cost;
- end-to-end latency;
- operational/safety failure rate;
- transition/recovery overhead;
- abstention and unresolved-execution rate.

A scalar primary endpoint may be chosen only with predeclared utility weights and explicit constraint thresholds. Otherwise use a multi-objective primary analysis and report the Pareto frontier.

### 12.2 Required baselines

- fixed A1/A2/A3/A4 where feasible;
- best feasible fixed architecture selected using training/validation data only;
- task-start-only selector from Phase 78F;
- rule-based runtime policy;
- uncertainty-aware policy;
- learned/value-based policy when adequate data and evaluation assumptions exist.

The fixed C1/C2 four-condition study is not a substitute for these RAS policy baselines. Its treatment definition and estimand remain separate.

### 12.3 Metrics

**Decision quality**
- action selection accuracy where an independently justified oracle/label exists;
- realized incremental value versus Continue;
- regret relative to feasible alternatives or a validated oracle;
- calibration of action outcome estimates;
- feasibility classification errors.

**System outcomes**
- task success and quality;
- realized total cost and cost per successful task;
- end-to-end latency and deadline misses;
- transition success/failure and migration duration;
- duplicated or lost work;
- unresolved external effects;
- resource reservation failures.

**Policy behavior**
- action frequencies by task family and state;
- switch count per task;
- time-to-switch and trigger-to-decision delay;
- unnecessary switch rate;
- missed beneficial switch rate where estimable;
- abstention rate and resolution;
- oscillation/repeated-action rate;
- safety rejection rate.

**Robustness**
- task-family and difficulty strata;
- provider/model outages;
- cost and latency shifts;
- monitor degradation;
- capability metadata staleness;
- missing/late observations;
- distribution shift.

### 12.4 Statistical design

- Freeze policy and estimator versions before held-out evaluation.
- Use task-level grouping to prevent near-duplicate leakage.
- Use paired task instances when comparing policies and report uncertainty intervals.
- Account for stochastic model/provider outputs and repeated runs.
- Predefine exclusions, missing outcomes, timeouts, and failure handling.
- Include all transition and monitoring overhead in realized cost.
- Report subgroup outcomes and adverse events, not only aggregate means.
- Separate exploratory tuning from confirmatory evaluation.

### 12.5 Ablations

Potential ablations:
- no uncertainty adjustment;
- no migration-cost term;
- no hysteresis/cooldown;
- no explicit abstention;
- no capability evidence quality;
- no remaining-work horizon;
- no coordination-health features.

Ablations should be introduced only after a coherent baseline policy exists. Avoid interpreting a multi-component ablation as an isolated causal effect unless the design supports it.

## 13. Contract tests and failure injection

| Test area | Scenario | Expected behavior |
|---|---|---|
| Action schema | Missing target for ArchitectureSwitch | Reject proposal |
| Action distinction | Model-only change labeled ArchitectureSwitch | Contract validation fails |
| Candidate generation | No valid switch target | Continue or Abstain only if feasible |
| Feasibility | Critical requirement UNKNOWN | Exclude under strict profile |
| Safety | Policy proposes prohibited action | Independent gate rejects |
| Ownership | Stale ownership epoch | Proposal invalidated |
| State | Checkpoint integrity failure | No migration proposal may execute |
| Effects | Ambiguous non-idempotent operation | Require reconciliation or safe abstention |
| Budget | Reservation denied | Do not dispatch action |
| Deadline | Transition cannot fit deadline | Mark infeasible or abstain |
| Value estimation | Missing estimate | Preserve UNKNOWN; no fabricated score |
| Uncertainty | Wide/uncalibrated interval | Apply conservative policy |
| Cost | Abandoned work omitted | Estimator/trace completeness fails |
| Comparison | Candidates evaluated on different snapshots | Reject comparison |
| Hysteresis | Single noisy trigger | No premature switch if persistence required |
| Cooldown | Repeated identical failed switch | Suppress or escalate according to policy |
| Concurrency | Two proposals for same owner | Serialize/arbitrate; one valid transition at most |
| Staleness | State changes after proposal | Expire and re-evaluate |
| Idempotency | Duplicate dispatch request | Prevent duplicate transition |
| Abstention | No safe action | Emit explicit abstention and safe-hold behavior |
| Trace | Rejected candidates omitted | Fail trace completeness validation |
| Leakage | Future outcome enters online features | Reject decision input |
| Policy version | Unknown policy artifact | Refuse dispatch and record error |

Failure injection should include estimator timeout, missing monitor streams, duplicate triggers, delayed safety responses, budget guard outage, provider quota exhaustion, target initialization failure, transition timeout, ambiguous commit, and policy artifact mismatch.

## 14. Implementation sequence and dependencies

Implementation requires explicit approval. Proposed order:

1. Action contracts: typed action variants, parameters, IDs, and validation.
2. Decision snapshot contract: immutable, versioned state and observation watermarks.
3. Candidate generator: bounded, deterministic enumeration and omission reasons.
4. Feasibility evaluator: action-specific constraints and structured reason codes.
5. Estimator interfaces: success/quality, cost, latency, operational risk, and uncertainty.
6. Baseline rule policy: transparent Continue/Recover/Switch/Abstain behavior with frozen thresholds.
7. Decision coordinator: concurrency, idempotency, expiry, and stale-proposal handling.
8. Safety-gate integration: independent authorization and no bypass path.
9. Transition dispatch integration: only through existing lifecycle/ownership contracts.
10. Decision trace: predictions, proposals, authorization, execution, and outcomes.
11. Offline/shadow evaluation: no action dispatch during shadow evaluation.
12. Policy comparison: introduce learned/value-based variants only when data and evaluation assumptions are adequate.

The initial selector from Phase 78F remains a separate task-start component. The runtime policy consumes its selected architecture as context, not as a command that cannot be reconsidered.

## 15. Open research and engineering decisions

1. Which action variants are supported by the first executable RAS prototype?
2. What is the minimum viable recovery taxonomy for the first evaluation?
3. Which terminal utility definition best reflects task reliability and computational cost?
4. Should the primary analysis use constrained scalar utility or multi-objective Pareto comparison?
5. What evidence volume is needed to estimate action-specific counterfactual value?
6. Which uncertainty method is defensible for sparse action outcomes?
7. How should policy handle correlated cost, latency, and success predictions?
8. What constitutes a beneficial switch after accounting for abandoned work and migration cost?
9. How should action values be estimated when no historical support exists for a candidate action?
10. Which abstention conditions require human review versus safe continuation/holding?
11. What decision cadence balances responsiveness with monitoring and policy overhead?
12. Which hysteresis and cooldown parameters should be calibrated on validation tasks?
13. How should a policy handle a switch that commits ownership but cannot confirm target activation?
14. Which policy family should be the first confirmatory adaptive-policy candidate?
15. What simulator validation is required before simulated counterfactuals can inform policy selection?

These remain open. This specification does not claim that a particular policy family is superior or that action-value estimates are currently calibrated.

## 16. Protected boundaries and research integrity

- Design specification only; no source code, tests, pilots, or experiments are authorized by this phase.
- Preserve Runtime Architecture Switching as the primary research question.
- Keep initial architecture selection separate from runtime action selection.
- Keep architecture switching separate from model/provider switching.
- Keep recovery as a distinct action family and supporting reliability investigation.
- Keep the fixed FourConditionRunner and C1/C2 causal study separate from adaptive RAS.
- Do not modify or overwrite the existing OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- If local Ollama support is later approved, use separate provider-specific files and tests with shared provider-agnostic interfaces.
- Preserve untracked files and unrelated research work.
- The policy proposes; the independent safety gate authorizes; the transition manager executes.
- No action-value, calibration, or policy-performance claim is valid without appropriate implementation evidence and held-out evaluation.

## 17. Phase conclusion

Phase 78G defines the runtime action space, candidate generation, action-specific feasibility, action-value estimation, uncertainty-aware decision methods, policy families, decision timing, concurrency controls, trace requirements, and evaluation design.

The central design principle is that **runtime adaptation is a constrained decision process, not a trigger-to-switch rule**. Monitoring evidence can justify evaluating alternatives, but the orchestrator must compare feasible actions from a consistent state, include future execution and transition costs, represent uncertainty honestly, obtain independent authorization, and verify the resulting operation.

This decision layer connects the monitoring and capability foundations to the later adaptive orchestrator while preserving the separate lifecycle, ownership, and safety responsibilities.

**Phase status:** Design specification complete. No source code, tests, pilots, or experiments are claimed.

**Next:** Phase 78H — Transition Planning, Migration Packages, and Safe Architecture Switching.
