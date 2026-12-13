# Phase 78E — Runtime Monitoring, Progress Estimation, Failure Detection, and Uncertainty Measurement

**Status:** Design specification complete; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Inputs:** Phases 78A–78D

## 1. Purpose and research relationship

This phase specifies the monitoring and estimation layer that turns raw execution events into timely, defensible signals for runtime architecture selection and switching.

The orchestrator must distinguish ordinary execution variation from meaningful deterioration, recognize when progress has stalled, identify recoverable versus structural failures, estimate uncertainty, and determine whether the available evidence is sufficient to propose an intervention. Monitoring does not itself authorize a switch. It produces observations and derived estimates for the policy; the independent safety gate and transition manager retain their separate responsibilities.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

The monitoring layer supports this question; it does not replace it with a standalone failure-detection study. Partial-execution recovery remains a supporting reliability investigation. The fixed C1/C2 four-condition experiment remains separate from the adaptive RAS runtime.

### 1.1 Goals

1. Define a monitoring pipeline and its boundaries.
2. Specify progress estimation that is task-aware and provenance-preserving.
3. Detect execution failures, stalls, degradation, and coordination pathologies.
4. Estimate uncertainty without presenting heuristic scores as calibrated probabilities.
5. Define trigger evidence, persistence, hysteresis, and cooldown behavior.
6. Separate monitor alerts from policy proposals, safety authorization, and transition execution.
7. Establish calibration, validation, and failure-injection requirements.
8. Define monitoring quality metrics, including false alarms, missed detections, delay, and cost.

### 1.2 Non-goals

This phase does not:
- implement monitors or modify repository source code;
- select final thresholds or claim empirically validated trigger performance;
- define the complete action-value function or learned policy;
- authorize architecture transitions;
- assume every task exposes a meaningful scalar progress measure;
- claim that current repository components already implement these capabilities;
- alter the fixed four-condition experiment or supporting recovery study.

## 2. Monitoring architecture and data flow

The monitoring subsystem should be a distinct RAS layer between architecture instrumentation and policy-facing state construction.

Candidate data flow:

    Architecture adapters / provider and tool instrumentation
                         |
                         v
                Raw execution events
                         |
                         v
               Event validation and
                provenance checks
                         |
                         v
                Feature extraction
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
         Progress     Failure     Resource /
         estimator    detector    coordination
             |           |           |
             +-----------+-----------+
                         |
                         v
              Uncertainty estimation
                         |
                         v
             Temporal aggregation and
                 freshness checks
                         |
                         v
                Monitor observations
                         |
                         v
               Versioned RAS state
                         |
                         v
                 Runtime policy
                         |
                         v
              Independent safety gate
                         |
                         v
                Transition manager

The event validation and provenance boundary must follow Phase 78D. Monitors consume accepted, causally valid inputs and emit typed observations; they do not mutate source events or canonical task state.

### 2.1 Responsibilities

| Component | Responsibility | Must not do |
|---|---|---|
| Architecture instrumentation | Emit execution facts and lifecycle events | Infer global task success from local activity |
| Feature extractor | Compute versioned features from accepted events | Rewrite source evidence |
| Progress estimator | Estimate validated task progress and remaining work | Treat raw step count as universal progress |
| Failure detector | Identify failures, stalls and degradation | Directly execute recovery or switching |
| Coordination monitor | Measure branch health and coordination overhead | Assume more agents imply more useful work |
| Resource monitor | Reconcile usage, budget and consumption rates | Confuse reservations with realized cost |
| Uncertainty estimator | Characterize uncertainty of specified estimates | Label arbitrary confidence as calibrated probability |
| Temporal aggregator | Apply windows, persistence and freshness rules | Hide missingness or conflicting evidence |
| Runtime policy | Evaluate feasible actions using monitor outputs | Treat monitor alerts as authorization |
| Safety gate | Independently enforce safety constraints | Depend on the policy's own action score |

### 2.2 Monitoring levels

Monitor at multiple levels because a healthy local component can coexist with an unhealthy logical execution.

1. **Operation level:** individual model calls, tool calls, database/API operations.
2. **Agent/branch level:** one sequential agent or one parallel branch.
3. **Architecture-instance level:** a complete single-agent, parallel, hierarchical, or specialized architecture.
4. **Segment level:** a period of the logical execution under one architecture instance.
5. **Logical-execution level:** end-to-end task execution across architecture segments and transitions.

Every derived metric must declare its level and aggregation semantics.

## 3. Monitoring signal taxonomy

Monitoring should cover complementary signal families. No single signal is sufficient to justify an architecture switch.

| Signal family | Examples | Potential interpretation |
|---|---|---|
| Progress | Validated work completion, evidence coverage, dependency resolution | Whether useful task work is advancing |
| Execution health | Exceptions, timeouts, malformed outputs, retries | Whether operations are completing reliably |
| Stall/degradation | Flat progress, rising latency, repeated low-value retries | Whether execution is losing effectiveness |
| Coordination | Branch idle time, duplicate work, join wait, disagreement | Whether collaboration is helping or harming |
| Uncertainty | Prediction intervals, estimator disagreement, missing observations | Whether the runtime can trust its current state |
| Resources | Cost rate, token rate, remaining budget, latency | Whether continued execution remains feasible |
| State integrity | Checkpoint validation, stale ownership, unresolved effects | Whether continuation or migration is safe |
| Capability fit | Required tools, context, specialization, parallelizable subtasks | Whether the current architecture matches task needs |

Signals must be interpreted jointly and in context. For example, high latency may be expected for a difficult task; repeated retries may be harmless if they are cheap and lead to validated progress; high disagreement may be useful evidence gathering rather than failure.

## 4. Progress estimation

Progress estimation is task-dependent. The monitor must estimate advancement toward explicit success criteria, not merely count model calls, generated tokens, agent steps, or elapsed time.

### 4.1 Progress representation

Represent progress as a structured estimate rather than a bare scalar:

- task/run identifier and task-family version;
- progress definition and metric version;
- completed, attempted, validated, and accepted work references;
- outstanding requirements and dependencies;
- estimate and interval, if defensible;
- measurement method and source provenance;
- observation window and timestamp;
- confidence/calibration metadata;
- comparability status across architectures;
- missing, stale, or disputed evidence.

A scalar progress score may be derived for a validated benchmark/task family, but the underlying structured evidence must remain available.

### 4.2 Requirement-based progress

Where success criteria can be decomposed, represent task requirements as a dependency graph:

    Task requirements
        |
        +-- Requirement A: pending / completed / validated / accepted
        |
        +-- Requirement B: pending / blocked / completed / validated
        |
        +-- Requirement C: pending / completed / rejected
        |
        +-- Dependency edges between requirements

Candidate status vocabulary:
- NOT_STARTED
- IN_PROGRESS
- BLOCKED
- COMPLETED_UNVERIFIED
- VALIDATED
- ACCEPTED
- REJECTED
- UNKNOWN

Do not equate generated output with validated completion. Acceptance criteria must be explicit and evaluator-independent when used online.

For tasks without a natural requirement graph, use a task-family-specific estimator and report its limitations rather than manufacturing a pseudo-precise completion percentage.

### 4.3 Progress rate and stall detection

Let p(t) denote a task-family-specific validated progress estimate. A local progress-rate estimate over window Δ may be represented as:

    r_p(t) = [p(t) - p(t - Δ)] / Δ

This estimate is meaningful only if p is comparable across the window and its uncertainty is retained. For noisy or discrete progress, use robust summaries, event-based completion increments, or a task-specific model rather than a naive derivative.

A stall candidate may be raised when:
- validated progress remains below a minimum meaningful change over a defined window;
- required work remains pending;
- the execution continues consuming material resources or time;
- there is no declared waiting condition that explains the lack of progress.

A stall should not be inferred merely because no tokens were generated during a legitimate external wait, rate-limit backoff, human approval, or long-running tool operation.

### 4.4 Remaining-work estimation

Where sufficient historical data exists, estimate remaining work or time using task-family-specific models. Record:
- target quantity (remaining steps, elapsed time, cost, or unresolved requirements);
- estimator and training-data version;
- prediction interval;
- features and observation cutoff;
- subgroup performance;
- out-of-distribution status.

Do not extrapolate a linear completion rate across phase changes, architecture switches, or task stages without evidence that the rate model remains valid.

### 4.5 Cross-architecture comparability

Progress estimates from A1 single-agent, A2 parallel, A3 hierarchical, and A4 specialized architectures may have different semantics. Comparability requires:
- common task success criteria;
- consistent definitions of attempted/completed/validated/accepted work;
- common evaluation rules;
- explicit handling of duplicated work;
- calibration against independent outcomes;
- architecture-specific bias and uncertainty analysis.

If these requirements are not met, report progress by architecture/segment and do not compare raw scalar scores as equivalent.

## 5. Failure detection and execution health

Failure detection must distinguish a local operation failure, a recoverable execution problem, and a structural reason to reconsider the current architecture.

### 5.1 Failure taxonomy

| Category | Examples | Initial monitor interpretation |
|---|---|---|
| Transient provider | Rate limit, temporary server error, retryable connection failure | Retry/backoff may be sufficient |
| Persistent provider | Repeated provider errors, sustained unavailability | Model/provider switch or defer may be considered |
| Tool execution | Tool exception, invalid arguments, unavailable dependency | Tool repair, retry, or recovery may be appropriate |
| Output validity | Schema violation, malformed structured response, unsupported claims | Validation/re-prompt or recovery |
| Reasoning/task failure | Repeated contradiction, no validated progress, unmet constraints | Replanning, recovery, or architecture change may be considered |
| Coordination | Deadlock, branch starvation, duplicate work, unresolved joins | Coordination repair or architecture change may be considered |
| State integrity | Corrupt/stale checkpoint, inconsistent task state, stale ownership | Halt task-affecting action; reconcile |
| External-effect ambiguity | Submitted operation with unknown completion | Reconcile; block unsafe replay |
| Budget/resource | Budget exhausted, runaway consumption, unavailable target capacity | Halt, constrain, defer, or choose feasible alternative |
| Safety/authorization | Policy or safety gate rejection | Do not retry the prohibited action without changed conditions |

A failure category is an observation, not an action instruction.

### 5.2 Operation-level health indicators

Candidate indicators:
- operation success/failure status;
- retry count and retry reason;
- timeout frequency and duration;
- provider/tool response latency;
- output validation result;
- rate-limit and throttling frequency;
- unresolved operation count;
- proportion of operations with unknown completion status.

Measure rates with explicit denominators and windows. A raw failure count is not comparable between architectures with different call volumes.

### 5.3 Execution-level health

Potential derived metrics:
- successful operation fraction;
- retry amplification (attempts per logical operation);
- unresolved-operation fraction;
- validated progress per unit cost/time;
- repeated failure streak length;
- recovery success fraction;
- proportion of execution time blocked on dependencies;
- state-integrity and ownership validity.

Do not collapse these into one unqualified health score. If a composite score is used, publish its formula, normalization, weights, missing-data behavior, and validation evidence.

### 5.4 Failure persistence and escalation

Distinguish:
- one-off anomaly;
- repeated transient failure;
- persistent failure across a window;
- correlated failure across multiple components;
- terminal or integrity-critical failure.

Persistence requirements should vary by failure class. A state-integrity violation or stale ownership token may require immediate halt, while a single provider timeout may warrant bounded retry. Thresholds must be justified and tested, not chosen solely for convenience.

### 5.5 Structural versus transient failure

The monitor should provide evidence to help the policy distinguish:
- a temporary component outage from architecture mismatch;
- a bad tool call from a missing capability;
- an isolated agent failure from coordination breakdown;
- a difficult task from a stalled task;
- provider/model weakness from architecture-level coordination weakness.

This distinction is central to RAS because model switching and architecture switching are separate control dimensions. A failure attributable to one model should not automatically trigger a topology change.

## 6. Coordination and parallel-work monitoring

Multi-agent execution can increase coverage and throughput, but can also add duplicated work, synchronization delay, conflicting outputs, and coordination cost.

### 6.1 Candidate coordination metrics

- active versus idle agent time;
- branch completion and failure rates;
- join/barrier wait time;
- duplicate or overlapping work ratio;
- unresolved dependency count;
- coordinator/supervisor overhead;
- disagreement rate and adjudication effort;
- useful validated output per agent-call or cost unit;
- abandoned branch work;
- handoff count and handoff failure rate.

Each metric needs a defined unit, scope, denominator, and instrumentation source.

### 6.2 Avoid simplistic interpretations

- More agent activity does not necessarily mean more progress.
- Disagreement can reveal uncertainty rather than indicate inefficiency.
- Idle time may reflect legitimate dependency waits.
- A high parallel completion rate may conceal duplicated or low-quality work.
- Aggregator latency and cost belong in coordination overhead.
- A branch that finishes quickly may still produce invalid evidence.

Coordination metrics should be evaluated against task outcomes and resource costs, not optimized in isolation.

### 6.3 Architecture-specific signals

A1 single-agent:
- sequential step latency;
- repeated loops;
- tool failure streaks;
- validated progress per step.

A2 parallel multi-agent:
- branch utilization;
- barrier wait;
- duplicate coverage;
- branch disagreement;
- aggregator delay and reconciliation.

A3 hierarchical:
- supervisor replanning frequency;
- child-task assignment churn;
- unresolved delegation;
- child dependency critical path;
- supervisor bottleneck.

A4 specialized:
- role coverage;
- specialist handoff success;
- capability mismatch;
- unresolved role boundary;
- conflicting specialist outputs.

Architecture-specific metrics should be retained alongside any common benchmark-level measures.

## 7. Uncertainty estimation

Uncertainty is not one quantity. RAS must know what is uncertain and why.

### 7.1 Distinct uncertainty targets

At minimum, separate:
1. **State uncertainty:** uncertainty about current task/execution state.
2. **Progress uncertainty:** uncertainty in validated progress or remaining work.
3. **Failure uncertainty:** uncertainty about failure classification or whether an operation completed.
4. **Outcome uncertainty:** uncertainty in eventual task success under a candidate action.
5. **Cost uncertainty:** uncertainty in future resource consumption.
6. **Transition uncertainty:** uncertainty about migration success, state equivalence, or external-effect reconciliation.

A single confidence score cannot represent all six.

### 7.2 Sources of uncertainty

- incomplete or stale observations;
- ambiguous task success criteria;
- noisy progress estimators;
- limited calibration samples;
- architecture-specific distribution shift;
- model/provider nondeterminism;
- disagreement among independent agents;
- unresolved tool/external-operation status;
- measurement and billing error;
- unknown target architecture compatibility.

Record whether uncertainty is aleatoric, epistemic, measurement-related, or caused by missing information where the estimator supports that distinction. Do not force a decomposition that the evidence cannot justify.

### 7.3 Estimation methods

Candidate approaches, selected by target and data availability:
- calibrated classification models for failure or success likelihood;
- regression prediction intervals for remaining cost/time;
- ensembles or disagreement measures for epistemic uncertainty;
- conformal intervals where exchangeability assumptions are defensible;
- Bayesian or sequential estimates when the data-generating assumptions are justified;
- deterministic integrity checks for state validity;
- explicit unknown/ambiguous states when no reliable estimator exists.

No method should be selected solely because it produces a numerical score. State assumptions, calibration conditions, sample size, subgroup performance, and failure modes.

### 7.4 Calibration and monitoring

For probabilistic predictions, assess:
- reliability diagrams;
- Brier score or log loss as appropriate;
- expected calibration error with binning limitations disclosed;
- calibration by task family and architecture;
- calibration under distribution shift;
- interval coverage and width for interval estimates;
- selective performance when the estimator abstains.

Calibration is a property of predictions on a defined population and evaluation protocol, not a permanent property of a model. Reassess it as tasks, models, providers, and architectures change.

### 7.5 Uncertainty-aware abstention

If the state is too stale, incomplete, conflicted, or out-of-domain to support a reliable action proposal, the monitor should expose that condition. The policy may then:
- continue cautiously if safe;
- request another observation;
- perform a low-risk diagnostic;
- defer a switch;
- abstain and request human input.

The monitor itself does not decide which action to take.

## 8. Trigger evidence, temporal logic, and hysteresis

A trigger is evidence that a policy should reconsider its current plan, not an instruction to switch architectures.

### 8.1 Trigger families

Candidate trigger families:
- progress-stall trigger;
- repeated-failure trigger;
- latency/degradation trigger;
- coordination-inefficiency trigger;
- capability-mismatch trigger;
- uncertainty-escalation trigger;
- resource/budget trigger;
- state-integrity or ownership-safety trigger.

Each trigger must declare the metric, source, scope, observation window, freshness requirement, threshold or model, persistence rule, and reason code.

### 8.2 Trigger state machine

Candidate trigger states:

- INACTIVE
- SUSPECTED
- ACTIVE
- SUPPRESSED
- CLEARED
- EXPIRED

Example progression:

    INACTIVE -> SUSPECTED -> ACTIVE -> CLEARED
                    |          |
                    v          v
                EXPIRED    SUPPRESSED

The state machine should preserve trigger history and supporting observation references. Suppression does not delete the underlying evidence; it records that policy re-evaluation is temporarily constrained, for example by cooldown or a safety condition.

### 8.3 Persistence and hysteresis

To avoid oscillation:
- require persistence for noisy noncritical signals;
- use separate activation and clearing thresholds where justified;
- enforce minimum dwell time after a transition;
- apply cooldown to repeated equivalent proposals;
- allow safety-critical conditions to bypass ordinary cooldown;
- clear triggers only when supporting conditions recover or expire under a defined rule.

For example, activate a stall trigger when progress remains below threshold θ_on for a validated window, and clear only after progress exceeds θ_off where θ_off > θ_on. This is an illustrative pattern, not a selected threshold.

### 8.4 Multi-signal evidence

A stronger trigger may require several independent signals, such as stalled validated progress plus repeated failures plus rising cost rate. However, correlated signals must not be treated as independent evidence. The trigger definition should state whether it uses conjunction, disjunction, weighted scoring, sequential testing, or a learned detector.

### 8.5 Trigger opportunity labels

For offline evaluation, define opportunity labels independently of the candidate policy. Labels should specify:
- the point at which intervention could reasonably have helped;
- which actions were feasible at that point;
- the evidence available without future leakage;
- the annotation procedure and adjudication;
- uncertainty or disagreement in labels.

Do not define a trigger as correct merely because the policy later switched or the task succeeded. That would make evaluation circular.

## 9. Monitor-to-policy contract

The monitoring layer emits structured observations and alerts, not executable actions.

Candidate MonitorAssessment:

- assessment_id;
- task and logical execution IDs;
- snapshot ID and source watermarks;
- assessment timestamp and freshness;
- progress estimate and quality metadata;
- active failure/stall/degradation indicators;
- uncertainty vector by target;
- coordination and resource summaries;
- trigger states and reason codes;
- missing/stale/conflicted data flags;
- monitor version and configuration digest.

The policy consumes this assessment with task requirements, architecture capabilities, current ownership, feasible actions, and budget state. The policy proposes an action. The safety gate independently authorizes or rejects it. The transition manager executes only an authorized action.

This separation prevents a threshold crossing from becoming an automatic topology change.

## 10. Threshold selection and statistical validation

Thresholds should not be hand-tuned against the final test set.

Recommended process:
1. Define each detector's target event and operational consequence.
2. Build development data with task/run-level separation.
3. Select candidate thresholds on training/validation partitions only.
4. Evaluate precision, recall, false alarms, missed opportunities, and detection delay on held-out tasks.
5. Stratify by task family, architecture, provider/model, and resource tier.
6. Evaluate calibration and subgroup failures.
7. Freeze detector version and threshold configuration before confirmatory evaluation.
8. Monitor drift and predefine criteria for recalibration.

For rare safety-critical events, optimize for conservative detection and safe fallback rather than maximizing aggregate F1. For costly but reversible architecture switches, false-positive rate and unnecessary-switch cost may be especially important.

### 10.1 Detector metrics

- precision and recall;
- false-positive rate and false-negative rate;
- false alerts per task or execution hour;
- detection delay from independently annotated onset;
- trigger persistence and repeated-alert rate;
- missed-opportunity rate;
- calibration of probabilistic detector outputs;
- subgroup performance;
- monitor compute/call overhead.

Always report denominators and confidence intervals. A detector with high recall but excessive false alarms may make RAS economically harmful.

### 10.2 Monitor overhead

Monitoring consumes resources. Measure:
- instrumentation latency;
- monitor CPU/memory or equivalent runtime overhead;
- additional model calls, if any;
- storage and event volume;
- state aggregation latency;
- monitor-induced delay to policy decisions;
- cost of diagnostic probes.

A monitor that requires expensive LLM calls may erase the savings it is meant to enable. Prefer low-cost deterministic telemetry for routine monitoring and reserve expensive semantic assessment for cases where its expected value justifies the cost.

## 11. Failure modes of the monitoring subsystem

The monitor can itself fail or mislead the policy.

| Monitor failure | Risk | Required handling |
|---|---|---|
| Missing telemetry | False sense of health | Expose missingness and freshness |
| Delayed telemetry | Trigger based on stale state | Apply age limits and watermarks |
| Duplicate events | Inflated counts and rates | Idempotent ingestion |
| Biased progress estimator | Premature or delayed intervention | Calibration and subgroup audit |
| Threshold overfit | Poor deployment generalization | Held-out evaluation and freeze |
| Correlated trigger signals | Overconfident evidence | Model dependencies and avoid naive multiplication |
| Clock skew | Incorrect temporal order | Sequence/causality-based ordering |
| Monitor crash | Blind execution | Health signal and safe degraded mode |
| Monitor/policy version mismatch | Inconsistent interpretation | Version compatibility checks |
| Adversarial or malformed outputs | Manipulated telemetry | Schema validation and source trust |
| Resource meter overlap | Wrong cost estimate | Scope-aware reconciliation |
| Trigger oscillation | Repeated switching | Hysteresis, dwell and cooldown |
| Outcome leakage | Inflated detector performance | Snapshot watermarks and data separation |

### 11.1 Degraded monitoring mode

Define explicit behavior when monitors are unavailable:
- critical integrity/ownership checks remain fail-closed;
- stale or missing noncritical metrics are marked unavailable;
- the policy may continue only if the remaining evidence satisfies a declared safe operating envelope;
- no automatic switch is triggered solely by monitor failure;
- the system may request a low-cost diagnostic or human review;
- all degraded-mode decisions are traced.

The exact safe operating envelope is deployment-specific and remains an open decision.

## 12. Contract tests and failure-injection plan

| Test area | Scenario | Expected behavior |
|---|---|---|
| Progress semantics | Generated tokens increase but accepted work does not | Do not report validated progress |
| Progress graph | Dependency remains blocked | Reflect blocked requirement, not completed percentage |
| Progress comparability | Different architecture decompositions | Avoid uncalibrated cross-architecture comparison |
| Stall detection | Legitimate external wait | Do not label as execution stall without wait-state context |
| Failure classification | One transient timeout | Do not automatically classify architecture as unsuitable |
| Persistent failure | Repeated provider outage | Expose persistent provider failure with provenance |
| Coordination | Duplicate parallel work | Detect overlap and account for its cost |
| Uncertainty | Missing observations | Increase/flag state uncertainty; do not fabricate certainty |
| Calibration | Shifted task distribution | Detect degraded calibration or mark out-of-domain |
| Trigger persistence | One noisy metric spike | Respect persistence rule |
| Hysteresis | Metric fluctuates around threshold | Avoid repeated activation/clearing |
| Cooldown | Repeated equivalent trigger after switch | Suppress according to configured cooldown |
| Safety-critical signal | Ownership integrity failure during cooldown | Do not suppress mandatory safety handling |
| Monitor outage | Monitor process unavailable | Enter declared degraded mode |
| Version mismatch | Policy expects unsupported monitor schema | Reject or safely adapt; never silently misinterpret |
| Cost overhead | Expensive semantic monitor invoked repeatedly | Account for monitoring cost and enforce budget |
| Leakage | Future task outcome used in trigger feature | Reject feature pipeline / flag invalid evaluation |
| Determinism | Same events and monitor version | Reproduce equivalent assessment |

Failure injection should include telemetry delay/loss, event duplication, source restart, sequence reset, monitor crash/restart, clock skew, sudden provider outage, tool hang, partial branch failure, coordination deadlock, and resource-meter discrepancy.

## 13. Experimental evaluation plan

Monitoring components should be validated before being used to drive adaptive policy decisions.

### 13.1 Detector-only evaluation

Evaluate each monitor against independently annotated events:
- stall onset;
- transient versus persistent failure;
- coordination inefficiency;
- capability mismatch;
- state uncertainty;
- cost/budget risk.

Report per-task-family and per-architecture performance. Preserve uncertainty and ambiguous annotations rather than forcing every event into a binary label.

### 13.2 Shadow-mode evaluation

Before allowing monitor outputs to influence execution, run them in shadow mode:
- observe live or replayed execution;
- emit assessments and trigger candidates;
- do not alter architecture or model;
- compare alerts with independent annotations;
- measure monitor overhead and data quality;
- audit false positives, false negatives, and detection delay.

Shadow mode establishes detector behavior, not causal benefit from switching.

### 13.3 Policy evaluation boundary

Only after detector validity and safety contracts are established should monitor outputs feed a runtime policy experiment. That later experiment must compare adaptive policies with appropriate fixed and task-start selection baselines under controlled budgets and consistent task splits.

The fixed C1/C2 four-condition experiment cannot be used as evidence that the adaptive RAS monitor-policy loop works. Its intervention and estimand remain separate.

## 14. Implementation order and dependency gates

Implementation requires explicit approval and should remain isolated within the RAS package.

1. **Instrumentation audit:** identify existing event sources and their reliability, scope, and sequence semantics.
2. **Metric registry:** define metric names, units, scopes, denominators, freshness, and epistemic classes.
3. **Task-family progress contracts:** define accepted work and validation semantics for each benchmark family.
4. **Operation and failure monitor:** implement typed failure taxonomy and retry/timeout accounting.
5. **Coordination/resource monitor:** add branch, barrier, duplication, and cost metrics.
6. **Progress estimator:** implement only after task-family definitions and validation data exist.
7. **Uncertainty estimators:** add target-specific calibration and abstention behavior.
8. **Temporal trigger engine:** add persistence, hysteresis, cooldown, and trace references.
9. **Shadow-mode validation:** run detector-only evaluation before policy integration.
10. **Policy integration:** expose assessments through the versioned monitor-to-policy contract, preserving independent safety and transition boundaries.

Do not implement a generic progress percentage or universal failure score as a shortcut. Begin with a small number of well-defined task-family metrics and expand only when their semantics and measurement quality are established.

## 15. Open research and engineering decisions

1. Which benchmark/task families provide verifiable requirement-level progress?
2. Which progress metrics are comparable across architecture families?
3. What constitutes a meaningful stall for each task family and execution stage?
4. Which failure classes warrant immediate halt versus persistence-based detection?
5. How should monitor thresholds adapt to task difficulty without leaking future outcomes?
6. Which uncertainty methods have sufficient data for calibration and subgroup evaluation?
7. How should correlated trigger evidence be combined?
8. What cooldown and dwell-time policies avoid oscillation without delaying necessary intervention?
9. What monitor overhead budget is acceptable relative to expected switching savings?
10. Which signals are safety-critical and must fail closed when unavailable?
11. How should detector opportunity labels be annotated independently?
12. What drift criteria trigger recalibration or policy disablement?

These questions remain open; no thresholds or detector performance are claimed as validated.

## 16. Boundaries and protected components

- This is a design specification only; it authorizes no source-code changes, tests, pilots, or experiments.
- Keep adaptive RAS separate from the fixed FourConditionRunner and C1/C2 study.
- Keep partial-execution recovery as a supporting investigation, not a replacement for the central RAS question.
- Keep model/provider switching distinct from architecture switching.
- Monitoring emits evidence; policy proposes; safety gate authorizes; transition manager executes.
- Do not modify or overwrite the existing OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- If local Ollama support is later approved, add isolated provider-specific files/tests using provider-agnostic interfaces.
- Preserve untracked files and unrelated research work.
- Do not log hidden chain-of-thought, credentials, or unnecessary sensitive data.
- Do not claim detector implementation, calibration, or performance until established by code and independent evaluation.

## 17. Phase conclusion

Phase 78E defines a monitoring architecture and the required semantics for task-aware progress estimation, failure and stall detection, coordination monitoring, resource monitoring, target-specific uncertainty estimation, trigger persistence, hysteresis, cooldown, monitor-to-policy contracts, and detector validation.

The central principle is that monitoring must produce timely, provenance-aware evidence with explicit uncertainty and known limitations. A detected anomaly is not automatically an architecture mismatch, and a trigger is not an authorization. Adaptive RAS must evaluate monitor evidence alongside task requirements, architecture capabilities, resource constraints, and independent safety conditions.

**Phase status:** Design specification complete. No source code, tests, pilots, or experiments are claimed.

**Next:** Phase 78F — Architecture Capability Modeling, Feasibility Constraints, and Initial Architecture Selection.
