# Phase 78S — RAS Policy Decision Rules, Threshold Governance, and Shadow-Mode Decision Audit Design

**Status:** Research and implementation design specification; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78G (action space and policy), 78I (orchestrator control loop), 78J (evaluation protocol), 78Q (policy input validation), and 78R (action-value calibration and uncertainty-aware ranking)  
**Scope:** Convert validated decision inputs and uncertainty-aware action evaluations into governed, reproducible policy proposals; define threshold/configuration lifecycle, override controls, shadow-mode operation, and decision audit.  
**Protected systems:** Existing C1 executor, OpenAI-specific executor and aggregator, frozen OpenAI pilot configuration, fixed A/B/C/D `FourConditionRunner`, checkpoint and budget implementations, supporting recovery study, untracked files, and unrelated research.

---

## 1. Purpose and research relationship

Phases 78G and 78R define the action space, decision evaluation, calibrated outcome estimates, uncertainty, and ranking semantics. Phase 78I defines the orchestrator control loop. Phase 78Q defines the validated policy input envelope. This phase specifies how those components become an explicit, versioned policy decision and how the decision is governed and audited before any live execution is considered.

The primary research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

This phase does not narrow or replace that question. It defines the policy-control and evidence-governance layer needed to test it responsibly.

The objectives are to:

1. Define deterministic policy decision semantics over feasible, supported candidate actions.
2. Specify policy thresholds, margins, hysteresis, cooldowns, abstention, and emergency rules.
3. Establish threshold/configuration ownership, versioning, approval, promotion, rollback, and change control.
4. Define shadow mode as proposal-only operation with no action dispatch.
5. Distinguish shadow-mode evidence from counterfactual evidence and from controlled intervention.
6. Define decision audit records, policy explanations, overrides, and outcome reconciliation.
7. Establish evidence gates from offline evaluation to shadow operation, controlled canary, and any future live deployment.
8. Preserve the independent safety gate and transition manager as separate authorities.

### 1.1 Three research studies remain separate

| Study | Purpose | Treatment in this phase |
|---|---|---|
| Primary RAS policy study | Compare adaptive runtime policies with fixed and task-start baselines | Policy rules and shadow audits support this study |
| Fixed C1-to-C2 causal study | Compare the predefined A/B/C/D treatment package | Remains a separate causal intervention; not converted into a policy or shadow experiment |
| Partial-execution recovery study | Compare Continue, Rollback, Fresh Single-Agent Recovery, and Multi-Agent Architecture-Switch Recovery, including side-effect policy | Remains a supporting reliability investigation with its own conditions |

The four-condition experiment's D arm must not be described as an adaptive policy. Shadow-mode predictions about unchosen actions are not observed counterfactual outcomes.

### 1.2 Status labels

This document is a design artifact. It does not claim that policy governance, shadow execution, override recording, or any runtime decision service currently exists.

Use the following labels in all subsequent artifacts:

- **Specified:** Defined in this document.
- **Implemented:** Present in source code and verified through an approved process.
- **Validated:** Evidence supports the intended behavior under a declared test/evaluation.
- **Authorized:** Explicit approval exists for a named scope and environment.
- **Active:** Running in a declared environment.
- **Deprecated:** Retained for audit but no longer eligible for new use.
- **Revoked:** Explicitly disallowed.
- **Unknown:** Status cannot be established.

A specification is not implementation. A passing unit test is not deployment authorization. A shadow proposal is not an executed action.

---

## 2. Policy decision architecture and authority boundaries

### 2.1 Decision pipeline

The normative sequence is:

1. Receive a sealed Phase 78Q decision input envelope.
2. Validate snapshot identity, feature eligibility, freshness, and monitor health.
3. Generate fully specified candidate actions.
4. Apply hard feasibility checks.
5. Obtain Phase 78R action-value estimates, calibration/support status, and uncertainty.
6. Apply the active, versioned policy rule set.
7. Produce a policy proposal or a typed no-proposal outcome.
8. Record the complete decision audit record.
9. Submit any executable proposal to the independent safety gate.
10. If authorized, pass the approved action to the transition manager or relevant controller.
11. Record execution and outcome events separately.
12. Reconcile predictions against observed outcomes without mutating the original decision record.

### 2.2 Authority separation

| Layer | Authority | Explicitly not authorized to do |
|---|---|---|
| Input validation | Declare which snapshot/features are valid and eligible | Select or dispatch an action |
| Feasibility evaluator | Exclude actions that violate hard constraints | Relax a hard constraint because utility is high |
| Action-value evaluator | Estimate outcomes and uncertainty | Authorize or execute actions |
| Policy engine | Propose an action under a versioned policy | Approve its own proposal or execute transitions |
| Policy configuration governance | Approve, version, promote, suspend, or revoke policy configurations | Change historical decision records |
| Independent safety gate | Authorize, constrain, or reject a proposed action | Rely solely on policy score as safety evidence |
| Transition manager | Execute and verify an authorized transition | Alter policy thresholds or reinterpret predictions |
| Human reviewer/operator | Perform a specifically authorized override or review action | Bypass access control, safety, or immutable audit |
| Outcome evaluator | Reconcile observed results | Rewrite what was known at decision time |

### 2.3 Proposal, authorization, and execution

The following are separate immutable events:

- **Policy proposal:** The policy's recommended action and rationale.
- **Safety authorization:** The independent gate's allow/reject/constrain decision.
- **Dispatch:** The controller's accepted execution request.
- **Execution outcome:** What actually happened.
- **Outcome adjudication:** The final task-level evaluation under the declared rubric.

A policy proposal does not imply authorization. Authorization does not prove dispatch. Dispatch does not prove success.

### 2.4 Policy cannot modify hard constraints

Hard feasibility and safety constraints are defined outside the policy's utility weights. The policy cannot:
- Convert unknown hard state into a favorable default.
- Increase a budget ceiling to make its preferred action feasible.
- Declare an unsupported target architecture compatible.
- Ignore state-integrity or side-effect requirements.
- Treat a predicted success probability as permission to violate a hard constraint.
- Override a safety-gate rejection.

Any change to a hard constraint requires its own authority, review, version, and audit trail. It is not a policy threshold adjustment.

---

## 3. Policy families and evaluation alignment

Retain the Phase 78J policy families:

| ID | Policy | Decision behavior |
|---|---|---|
| P0 | Fixed Single-Agent | Uses the fixed single-agent architecture |
| P1 | Fixed Parallel | Uses the fixed parallel architecture |
| P2 | Fixed Hierarchical | Uses the fixed hierarchical architecture |
| P3 | Fixed Specialized | Uses the fixed specialized architecture |
| P4 | Task-Start Architecture Selector | Selects an architecture at task start; does not adapt based on runtime observations |
| P5 | Rule-Based Runtime RAS | Applies predeclared runtime rules and thresholds |
| P6 | Learned Runtime RAS | Uses learned decision logic under declared support and safety constraints |
| P7 | Uncertainty-Aware Runtime RAS | Uses calibrated estimates, uncertainty-aware ranking, risk rules, and abstention |

The primary policy contrast remains **P7 versus P4**. P0–P3 provide fixed-architecture context; P5 and P6 help isolate rule-based and learned runtime behavior.

### 3.1 Policy identity

A policy is not identified by its human-readable name alone. A complete policy identity includes:

- Policy ID and semantic version.
- Policy implementation build/commit.
- Action-space schema version.
- Input/feature schema version.
- Estimator and calibration artifact versions.
- Utility and risk configuration.
- Threshold set and hysteresis/cooldown configuration.
- Capability registry snapshot or version.
- Safety-gate contract version.
- Environment and execution mode.
- Effective time window and approval record.

Two runs with the same label P7 but different threshold, calibration, or estimator versions are not the same policy configuration for analysis.

### 3.2 Policy version versus configuration version

Keep separate identities for:
- **Policy code version:** Decision algorithm implementation.
- **Policy configuration version:** Parameters and thresholds.
- **Estimator version:** Prediction method.
- **Calibration version:** Mapping and calibration evidence.
- **Feature schema version:** Input definitions and eligibility rules.
- **Capability registry version:** Supported architecture evidence.

This prevents a threshold-only change from being confused with a code change, and prevents a calibration update from being hidden as a policy update.

---

## 4. Policy input and decision contract

The policy consumes only the validated Phase 78Q envelope and Phase 78R evaluation results.

### 4.1 Required decision input

At minimum:
- Decision ID and task/execution/segment identities.
- Immutable snapshot ID/digest and decision timestamp.
- Eligible feature manifest and feature-quality metadata.
- Current architecture and model identity.
- Task requirements and acceptance criteria version.
- Candidate action identities.
- Feasibility outcomes and reason codes.
- Action-value predictions and uncertainty.
- Calibration, support, and OOD status.
- Remaining budget, reservations, and deadline.
- Current transition/cooldown/hysteresis state.
- Monitor health and source freshness.
- Active policy/configuration identity.
- Execution mode: offline, shadow, controlled evaluation, or live.
- Governance authorization state.

### 4.2 Output contract

The policy returns exactly one typed decision outcome:

1. **Propose(action):** A fully specified candidate and its decision rationale.
2. **Abstain(reason):** Evidence or risk conditions require no automatic proposal.
3. **NoFeasibleAction(reason):** No candidate satisfies hard feasibility.
4. **InsufficientEvidence(reason):** Candidate evaluation cannot be supported under the active policy.
5. **DegradedFallback(action, reason):** A specifically preapproved fallback is used under a declared degraded condition.
6. **NoDecision(reason):** Input validation, policy availability, or internal failure prevents a decision.

These outcomes must not collapse into a null action or an ambiguous empty list.

### 4.3 Snapshot binding

Every output must bind to:
- The exact snapshot digest.
- Feature manifest and eligibility version.
- Candidate set digest.
- Estimator/calibration versions.
- Policy code/configuration versions.
- Capability registry version.
- Decision timestamp and event watermark.

If the snapshot is superseded before dispatch, the proposal must be revalidated or invalidated according to a declared freshness rule. It must not be silently applied to a newer state.

### 4.4 Determinism and reproducibility

For fixed inputs, policy configuration, and deterministic estimators, the decision must be reproducible. If sampling is used, record random seed and draw provenance. Nondeterminism must not be hidden behind a deterministic policy label.

---

## 5. Policy decision rules

### 5.1 Candidate processing

The policy must apply the following ordering:

1. Validate the decision input and active configuration.
2. Exclude candidates that fail hard feasibility.
3. Exclude or downgrade candidates whose required features are ineligible.
4. Exclude candidates with invalid estimator output.
5. Apply calibration and OOD support requirements.
6. Calculate uncertainty-aware value under the active risk mode.
7. Apply action-specific thresholds and switching controls.
8. Compare against incumbent action and any eligible information-gathering action.
9. Apply abstention and tie-breaking rules.
10. Emit a proposal or typed no-proposal result.

No score is calculated in a way that can resurrect a candidate already excluded by a hard constraint.

### 5.2 Continue rule

Continue is eligible when the current execution remains feasible, state integrity is acceptable, and its required evidence is available.

A switch must not be proposed merely because another action has a marginally higher point estimate. The candidate must satisfy:
- Minimum practical improvement margin.
- Risk-mode requirement.
- Support/calibration requirements.
- Transition feasibility.
- Hysteresis and cooldown rules, unless a declared exception applies.

### 5.3 Recovery rule

Recover requires a fully specified recovery operation, recovery point, side-effect policy, and state-integrity assumptions. A generic retry count or model confidence must not stand in for recovery feasibility.

If recovery could repeat an external side effect, the policy must require idempotency or explicit compensation/authorization evidence. Otherwise the candidate is infeasible or requires human review.

### 5.4 Architecture-switch rule

ArchitectureSwitch requires:
- A distinct, registered target architecture.
- Current and target capability evidence.
- A valid migration/transition plan.
- Required pause/quiescence and state-transfer semantics.
- Sufficient target-state compatibility evidence.
- A supported estimate of transition overhead and outcome.
- Expected improvement beyond the switch margin under the active risk mode.
- Independent safety authorization before execution.

A policy must not infer migration support from the mere existence of a fixed parallel experiment or an architecture label.

### 5.5 Model-switch rule

ModelSwitch requires explicit model/provider compatibility, context-transfer, tool-access, budget, and evaluation evidence. It must be represented as its own candidate and must not silently alter architecture identity.

### 5.6 Joint-switch rule

JointSwitch must be evaluated as a fully specified joint configuration. It requires joint support or a clearly qualified estimate. Independent marginal gains from architecture and model changes cannot simply be added unless an identified design justifies that decomposition.

### 5.7 Abstention rule

Abstain when:
- Required hard state is missing, stale, or conflicted.
- No candidate has adequate support under the active risk mode.
- Transition uncertainty exceeds the approved limit.
- The best candidate's uncertainty overlaps the incumbent within a practical tie margin.
- The expected downside exceeds the declared risk tolerance.
- An external effect cannot be made safe, idempotent, or auditable.
- Monitor or estimator health is below the policy's required state.
- Governance authorization is absent or expired.

Abstention must include a reason code, evidence references, and a next permissible action such as refresh, wait, human review, or safe stop.

### 5.8 Information-gathering rule

Refresh, wait, diagnostic probe, and human review are explicit candidate actions. Each has a deadline and resource cost. The policy may choose one when its expected value of information exceeds its cost and it remains feasible and safe.

Wait must have a bounded duration, wake condition, and retry cap. A policy must not create an unbounded wait loop.

---

## 6. Threshold taxonomy and governance

Thresholds are policy parameters, not informal constants. Each threshold requires a definition, unit, owner, evidence basis, effective version, and approval state.

### 6.1 Threshold classes

| Class | Examples | Governance requirement |
|---|---|---|
| Hard operational limits | Maximum budget, deadline, worker cap | Owned by operational/safety authority; policy cannot relax |
| Evidence thresholds | Minimum calibration support, maximum OOD score, maximum feature age | Based on validation evidence and feature semantics |
| Reliability thresholds | Minimum lower-bound success probability | Based on task consequence and acceptance criteria |
| Improvement thresholds | Minimum utility/value margin for switching | Include transition overhead and practical significance |
| Risk thresholds | Maximum tail loss or failure probability | Based on approved risk tolerance and evidence |
| Stability thresholds | Cooldown, dwell time, reversal limit | Based on measured churn and response requirements |
| Monitoring thresholds | Freshness, event lag, monitor health | Based on observation-source guarantees |
| Abstention thresholds | Maximum uncertainty or insufficient-support criteria | Must define fallback and review path |

### 6.2 Threshold registry record

A threshold record should include:
- Stable threshold ID.
- Human-readable name and semantic definition.
- Numeric/string value and unit, or a typed rule expression.
- Scope: global, task family, action family, architecture, environment.
- Policy/configuration version.
- Rationale and evidence links.
- Owner and approver identities/roles.
- Creation, review, approval, effective, expiry, and revocation timestamps.
- Allowed range and validation rules.
- Change reason and predecessor version.
- Whether it is hard, evidence-based, or preference-based.
- Whether it was pre-registered for a confirmatory study.

A threshold without a clear semantic definition is not eligible for activation.

### 6.3 Threshold hierarchy and precedence

When scopes overlap, precedence must be deterministic. Recommended order:

1. Non-overridable platform and safety constraints.
2. Environment-specific hard operational limits.
3. Task-class constraints.
4. Action/architecture capability constraints.
5. Approved policy thresholds.
6. Nonbinding preference defaults.

A more specific policy threshold may tighten a general limit only if governance allows it. It must not relax a higher-authority hard constraint.

### 6.4 Threshold selection evidence

Thresholds should be chosen using:
- Held-out calibration and validation data.
- Task consequence and severity analysis.
- Resource and deadline constraints.
- Transition overhead distributions.
- Sensitivity analysis.
- Simulation or replay evidence, labeled as such.
- Predefined operational requirements.

Thresholds must not be tuned to maximize the confirmatory test outcome and then evaluated on the same tasks as if the evaluation were independent.

### 6.5 Threshold uncertainty

If evidence does not support a precise threshold, represent the uncertainty and run sensitivity analyses. Do not report an arbitrary value with false precision. For high-impact limits, use conservative bounds and explicit approval.

---

## 7. Configuration lifecycle and promotion controls

### 7.1 Lifecycle states

A policy configuration should move through:

1. **Draft:** Editable proposal, not executable.
2. **UnderReview:** Awaiting technical, safety, and research review.
3. **ApprovedForOffline:** Authorized only for offline replay/simulation.
4. **ApprovedForShadow:** Authorized for proposal-only shadow evaluation.
5. **ApprovedForCanary:** Authorized for a narrowly bounded controlled evaluation.
6. **ApprovedForLive:** Authorized for a named deployment scope, if such deployment is later justified.
7. **Suspended:** Temporarily ineligible pending investigation.
8. **Revoked:** Permanently ineligible for new decisions.
9. **Archived:** Retained for historical reconstruction.

A state transition must record actor, timestamp, scope, evidence, and approval reference.

### 7.2 Promotion is not automatic

Passing one stage does not automatically authorize the next. Offline success does not imply shadow authorization; shadow performance does not imply canary authorization; canary results do not imply broad live authorization.

### 7.3 Immutable configuration snapshots

Every decision references an immutable configuration snapshot. A policy configuration update creates a new version; it never edits the historical version used by previous decisions.

### 7.4 Rollback

Rollback means selecting a previously approved configuration version for future decisions. It does not rewrite or reverse already executed actions. A rollback must:
- Identify the target version.
- Verify its approval and compatibility.
- Record the reason and authority.
- Define whether active decisions are allowed to complete or must be stopped.
- Preserve all decisions made under the superseded version.

### 7.5 Emergency suspension

A designated authority may suspend a policy/configuration when a critical incident or evidence invalidation occurs. Emergency suspension must be auditable, scoped, and followed by review. It must not be used as an unlogged way to change thresholds.

---

## 8. Change control and confirmatory-study integrity

### 8.1 Change classes

| Change | Example | Required handling |
|---|---|---|
| Code change | New policy branch or ranking algorithm | New code version, review, regression and validation |
| Threshold change | Switch margin or OOD cutoff | New configuration version and sensitivity/validation evidence |
| Calibration change | New probability calibration artifact | New calibration version and held-out validation |
| Feature change | New state feature or changed transformation | Feature schema/version update and leakage audit |
| Capability change | New adapter or migration claim | Capability evidence and conformance validation |
| Utility change | New weights or loss terms | New utility version and consequence rationale |
| Safety rule change | Changed authorization requirement | Separate safety governance and approval |
| Logging change | Changed decision fields or trace semantics | Schema migration and audit compatibility |

### 8.2 Confirmatory freeze

Before a confirmatory RAS evaluation:
- Freeze policy code, configuration, thresholds, estimator, calibration, feature schema, capability evidence, task rubric, and cost schedule.
- Record hashes and effective versions in the experiment manifest.
- Predeclare primary/secondary outcomes, exclusions, and analysis.
- Restrict access to confirmatory outcomes until the planned analysis point where feasible.
- Record all deviations and protocol violations.

A threshold change after unblinding converts the subsequent analysis into a new exploratory or separately registered evaluation. It cannot be silently merged into the original confirmatory result.

### 8.3 Online learning restrictions

Any online policy update must be explicitly disabled in confirmatory evaluation unless online adaptation is itself the registered treatment. If online learning is the treatment, update cadence, data eligibility, safety limits, rollback, and analysis must be specified before the experiment.

---

## 9. Shadow-mode semantics

Shadow mode is a proposal-only execution mode. It evaluates what the candidate policy would recommend while the incumbent execution path remains authoritative.

### 9.1 Core invariant

**A shadow policy must not dispatch, mutate, reserve resources for, or otherwise execute its proposed action.**

Shadow mode may read permitted state and produce a policy proposal. It must not:
- Launch candidate workers.
- Switch architectures or models.
- Pause or cancel the incumbent execution.
- Create a migration package that changes live ownership.
- Invoke external tools or side-effecting APIs for candidate evaluation.
- Reserve or consume candidate-specific execution budget.
- Modify checkpoint, task, or environment state.
- Change incumbent execution behavior.

Read-only computations required for inference must be separately budgeted and monitored. Any diagnostic that can affect external state is not a shadow-safe operation.

### 9.2 Shadow subject and incumbent

For each task, define:
- **Incumbent path:** The execution path that actually runs and remains authoritative.
- **Shadow policy:** The policy whose proposals are recorded but not executed.
- **Decision alignment point:** The exact state snapshot/time at which both are evaluated.
- **Observation boundary:** The events visible to the shadow policy at that point.
- **Outcome horizon:** The terminal criterion used to later evaluate the incumbent's observed outcome.

The shadow policy must consume only data available at its decision timestamp. It must not read future incumbent events.

### 9.3 Shadow output

Each shadow decision records:
- Proposed action or typed no-proposal result.
- Candidate rankings and calibrated uncertainty.
- Snapshot and policy/configuration identities.
- Reason codes and threshold checks.
- Whether the proposal differs from the incumbent.
- Whether the proposal would require a transition.
- Estimated incremental cost and risk.
- Safety-gate simulation result only if a read-only, explicitly designated evaluation mode exists; this is not a real authorization.

A simulated safety result must never be displayed as actual authorization.

### 9.4 Shadow resource isolation

Shadow computation must have a separate bounded budget for:
- Inference calls.
- CPU/GPU usage.
- Memory.
- Storage/logging.
- Latency overhead.
- Any read-only feature acquisition.

Shadow processing must not consume the incumbent's execution budget or delay its critical path beyond a predefined overhead ceiling. If shadow processing threatens the incumbent, it must be throttled or disabled.

### 9.5 Shadow failure

If the shadow policy fails, times out, receives stale input, or exceeds its resource ceiling, the incumbent continues unchanged. Record the shadow failure and do not convert it into an incumbent failure.

### 9.6 Shadow mode is not a hidden canary

No candidate action is executed in shadow mode. If a candidate action is actually dispatched for a subset of tasks, the operation is a controlled intervention/canary and requires separate authorization, randomization/selection rules, budgets, safety plan, and analysis.

---

## 10. Shadow-mode evaluation and evidence limits

### 10.1 What shadow mode can establish

Shadow mode can assess:
- Input availability and feature freshness.
- Policy stability and reproducibility.
- Proposal frequency and action distribution.
- Abstention and insufficient-evidence rates.
- Agreement/disagreement with the incumbent's current architecture.
- Estimated transition burden.
- Runtime inference overhead.
- Threshold firing frequency.
- Trace completeness and decision explainability.
- Whether proposals appear operationally plausible under observed evidence.

### 10.2 What shadow mode cannot establish by itself

Shadow mode cannot directly establish:
- That an unchosen architecture would have succeeded.
- That a proposed switch would have improved the task outcome.
- The causal effect of the policy on task success.
- The realized cost or latency of an unexecuted candidate action.
- The safety of a migration path that was never exercised.
- The benefit of a counterfactual recovery action.

The incumbent's observed outcome is not the counterfactual outcome of the shadow proposal.

### 10.3 Counterfactual labels

If later analysis estimates what would have happened under an unchosen action, label it:
- Model-estimated counterfactual.
- Simulator-estimated counterfactual.
- Human-adjudicated hypothesis.
- Experimentally observed counterfactual under randomized assignment.

Do not label an unexecuted proposal as a successful switch or missed opportunity without defensible counterfactual evidence.

### 10.4 Shadow disagreement

A disagreement between shadow policy and incumbent is a review event, not evidence that either is wrong. Audit:
- Whether both had the same snapshot.
- Whether candidate sets matched.
- Whether the policy used eligible features.
- Whether calibration support was adequate.
- Whether thresholds were active and approved.
- Whether the incumbent was a policy baseline or merely the currently deployed operational path.

### 10.5 Shadow evaluation cohorts

Define cohorts by task family, difficulty, architecture, model/provider, state completeness, and resource regime where sample size supports meaningful analysis. Report the coverage and exclusions. Do not selectively report only tasks where the shadow policy produced a switch proposal.

---

## 11. Decision audit record

Every decision, including abstention, no-feasible-action, policy error, and rejected proposal, must be auditable.

### 11.1 Required audit fields

**Identity**
- Decision ID.
- Task, execution, segment, and event-sequence IDs.
- Decision timestamp and event watermark.
- Environment and execution mode.

**Input provenance**
- Snapshot ID/digest.
- Feature schema and eligible feature manifest.
- Missing, stale, conflicted, estimated, and prohibited feature report.
- Capability registry version.
- Current architecture/model and task requirement versions.

**Candidate evaluation**
- Candidate action identities and candidate-set digest.
- Feasibility result and reason codes.
- Estimator/calibration versions.
- Predicted outcome distributions and uncertainty.
- Support/OOD/calibration state.
- Utility and risk-mode configuration.
- Incremental and whole-task cost fields kept separate.

**Policy**
- Policy code/configuration version.
- Threshold registry version and resolved threshold values.
- Hysteresis/cooldown state.
- Candidate ranking and score components.
- Tie-break and abstention checks.
- Proposal/no-proposal outcome.
- Human-readable rationale and machine-readable reason codes.

**Governance and execution**
- Configuration approval reference.
- Shadow/incumbent identity.
- Safety-gate request and response, if submitted.
- Operator override record, if any.
- Transition manager and dispatch references, if any.
- Ownership epoch and transition outcome, where applicable.

**Outcome reconciliation**
- Actual task result and rubric version.
- Actual incremental and whole-task costs.
- Actual latency and deadline status.
- Side-effect and integrity outcomes.
- Prediction residuals and adjudication status.

### 11.2 Immutable audit events

The audit log should be append-only at the logical level. Corrections create a new event referencing the original; they do not overwrite the original decision. Event identity and idempotency keys must prevent duplicate audit records from being counted as separate decisions.

### 11.3 Explanation quality

A decision explanation must state:
- Which candidates were considered.
- Which candidates were excluded and why.
- Which eligible candidate ranked first.
- Which thresholds materially affected the result.
- How uncertainty and risk affected the ranking.
- Why a switch, continue, information action, or abstention was selected.
- Which authority must approve the next step.

Do not generate post hoc narrative that claims the model reasoned about information it did not receive. Explanations should be derived from recorded feature, threshold, and score components.

---

## 12. Human review, override, and incident governance

### 12.1 Override categories

A human may:
- Approve a proposal where policy requires review.
- Reject a proposal.
- Select another candidate from the approved feasible set.
- Force abstention/safe stop.
- Suspend a policy configuration under designated incident authority.

An override must not silently change a hard constraint or dispatch an unregistered action.

### 12.2 Override record

Record:
- Override ID and linked decision ID.
- Actor identity/role and authorization scope.
- Timestamp.
- Original policy proposal.
- Override action and reason code.
- Evidence available to the reviewer.
- Whether the reviewer saw policy estimates and uncertainty.
- Required second approval, if applicable.
- Safety-gate result.
- Execution outcome and later review.

### 12.3 Override reason taxonomy

Examples:
- New information not present in snapshot.
- Policy input stale or incorrect.
- Operational incident.
- Task-specific requirement.
- Safety concern.
- Resource constraint.
- Policy/estimator malfunction.
- Human judgment under approved review procedure.
- Other, with mandatory explanation.

### 12.4 Overrides are data, not silent corrections

Preserve the original automated proposal. Report override frequency and outcomes. Do not train on overrides as ground-truth labels without reviewing selection bias, reviewer information, and policy context.

### 12.5 Incident response

For a serious event:
1. Preserve all relevant traces and configuration versions.
2. Suspend affected policy/configuration if authorized.
3. Keep the incumbent or safe-stop behavior under its existing authority.
4. Determine whether the issue arose from input, estimator, policy, safety gate, transition, or execution.
5. Record incident severity and affected scope.
6. Require documented approval before reactivation.
7. Add a regression case only after the incident is understood and sanitized.

---

## 13. Shadow-to-controlled-evaluation gates

Progression is evidence-gated and requires explicit authorization.

### 13.1 Gate 0 — Design completeness

Required:
- Policy contract and action semantics are specified.
- Thresholds have owners, units, and evidence requirements.
- Safety and feasibility remain independent.
- Audit schema is defined.
- Shadow invariants are documented.

### 13.2 Gate 1 — Offline replay readiness

Required:
- Deterministic policy behavior for fixed inputs.
- Frozen policy/configuration and estimator versions.
- No outcome leakage.
- Feasibility and abstention tests.
- Calibration and OOD behavior reviewed.
- Reproducible replay manifest and task-level split.
- No live dispatch capability in the replay path.

### 13.3 Gate 2 — Shadow authorization

Required:
- Separate shadow budget and resource isolation.
- Read-only input path.
- No candidate side effects or dispatch path.
- Verified incumbent non-interference.
- Trace completeness and access controls.
- Policy owner and safety reviewer approval.
- Explicit cohort, duration, stop conditions, and overhead ceiling.

### 13.4 Gate 3 — Shadow evidence review

Review:
- Input freshness and coverage.
- Proposal reproducibility.
- Abstention and fallback rates.
- Calibration on outcomes available for evaluated incumbent contexts.
- OOD frequency.
- Shadow inference overhead.
- Threshold firing and switch-proposal frequency.
- Decision trace completeness.
- Disagreement adjudication.

This gate does not prove the benefit of unexecuted switches.

### 13.5 Gate 4 — Controlled intervention/canary design

Before any candidate action is executed:
- Define the causal question and estimand.
- Specify eligible tasks and safety-approved candidate set.
- Define randomization or selection strategy.
- Define task-level budget and hard stop conditions.
- Specify transition conformance and recovery plan.
- Define independent monitoring and incident response.
- Pre-register metrics and analysis.
- Obtain explicit approval for the named environment and scope.

### 13.6 Gate 5 — Live authorization

Any broader live operation requires:
- Evidence from controlled evaluation.
- Demonstrated transition and state-integrity reliability.
- Independent safety review.
- Cost and deadline compliance.
- Human override and incident readiness.
- Rollback and policy suspension capability.
- Named deployment scope, owner, and expiry/review date.

No automatic promotion is allowed.

---

## 14. Shadow and policy evaluation metrics

### 14.1 Operational metrics

- Shadow inference latency and resource use.
- Incumbent latency overhead attributable to shadow processing.
- Shadow timeout/error rate.
- Snapshot freshness and feature coverage.
- Trace completeness and audit write failures.
- Policy/configuration mismatch rate.
- Proposal reproducibility rate.

### 14.2 Decision metrics

- Proposal distribution by action type.
- Continue-versus-switch proposal rate.
- Architecture/model target distribution.
- Abstention and insufficient-evidence rates.
- No-feasible-action rate.
- Degraded fallback rate.
- Threshold firing rates.
- Switch margin distribution.
- Hysteresis/cooldown suppression rate.
- Predicted incremental cost and risk distributions.

### 14.3 Governance metrics

- Policy configuration approval latency.
- Threshold changes per version and change reason.
- Expired or revoked configuration use attempts.
- Override rate and reason distribution.
- Safety-gate rejection rate.
- Emergency suspension count.
- Incidents by policy/configuration version.

### 14.4 Outcome metrics

Where the incumbent actually executes, report its observed task success, quality, cost, latency, deadline, and side-effect outcomes. These are incumbent outcomes, not shadow-proposal outcomes.

For controlled randomized evaluation, report policy-level outcomes under the assigned treatment and preserve intention-to-treat analysis. Report per-protocol analyses only as secondary with clear selection caveats.

### 14.5 Metrics that must not be fabricated

Do not report:
- Shadow switch success rate when switches were never executed.
- Counterfactual cost savings from point estimates as realized savings.
- Missed-switch count without a defensible counterfactual adjudication method.
- Safety success from a simulated safety-gate response.
- Causal improvement from nonrandomized shadow disagreement.

---

## 15. Experiment alignment and statistical integrity

### 15.1 Primary RAS comparison

Retain P7 vs P4 as the primary policy contrast. The policy versions, thresholds, estimator, calibration, feature schema, task rubric, and cost schedule must be frozen before confirmatory evaluation.

### 15.2 Fixed baselines

P0–P3 remain fixed architecture baselines. P4 remains task-start selection. P5 and P6 remain additional runtime-policy comparisons. Do not alter their definitions after inspecting confirmatory outcomes.

### 15.3 Separate causal study

The C1-to-C2 A/B/C/D experiment keeps its own:
- Treatment definitions.
- Primary D-versus-C contrast.
- A/B secondary operational baselines.
- Randomization and run-order requirements.
- Budget and task assignment rules.
- Outcome and analysis plan.

It is not the shadow study and not a substitute for policy evaluation.

### 15.4 Separate recovery study

The recovery study retains Continue, Rollback, Fresh Single-Agent Recovery, and Multi-Agent Architecture-Switch Recovery, plus its side-effect policy factor. Policy audit data may help explain decisions but must not silently alter recovery conditions.

### 15.5 Statistical reporting

- Use task/task-cluster units consistent with Phase 78J.
- Report effect sizes and uncertainty intervals.
- Preserve repeated-task dependence.
- Predefine exclusions and missing outcome handling.
- Separate exploratory shadow analyses from confirmatory randomized results.
- Report policy version and configuration for every cohort.
- Do not pool materially different policy versions without a declared analysis strategy.

---

## 16. Security, privacy, and audit access

### 16.1 Least privilege

- Shadow policy receives read-only state access.
- Policy configuration editing is separate from decision execution permissions.
- Threshold approval is role-scoped.
- Safety-gate authority is independent.
- Operator overrides require authenticated identities and explicit scope.
- Audit-log mutation/deletion is not available to ordinary policy operators.

### 16.2 Sensitive data

Store only the minimum task data needed to reproduce the decision. Prefer references, digests, and redacted fields over full prompt/tool content. Access to raw traces must be restricted and logged.

### 16.3 Configuration integrity

Policy and threshold artifacts should be content-addressed or otherwise integrity-checked. A runtime must reject:
- Unknown configuration versions.
- Invalid signatures/approval references where signatures are used.
- Expired or revoked configurations.
- Incompatible feature/estimator schemas.
- Partial or malformed threshold sets.

### 16.4 Audit availability

Audit failure must not silently produce an unaudited live action. In shadow mode, audit failure should stop or mark shadow processing degraded while leaving the incumbent untouched. In any future live mode, the required fail-closed/fail-safe behavior must be separately specified by the safety authority.

---

## 17. Proposed additive module layout

This is a proposed design only. Actual repository structure must be inspected before implementation.

```text
src/ras/
  policy/
    __init__.py
    decision_contract.py
    rule_engine.py
    threshold_registry.py
    configuration.py
    configuration_lifecycle.py
    hysteresis.py
    abstention_rules.py
    explanations.py
    governance.py
    shadow_runner.py
    shadow_isolation.py
    audit_schema.py
    audit_writer.py
    override.py
    promotion_gates.py
    protocols.py

tests/ras/
  policy/
    test_decision_contract.py
    test_rule_ordering.py
    test_hard_constraint_precedence.py
    test_threshold_resolution.py
    test_configuration_versioning.py
    test_configuration_lifecycle.py
    test_hysteresis_cooldown.py
    test_abstention_and_fallback.py
    test_shadow_no_dispatch.py
    test_shadow_resource_isolation.py
    test_shadow_incumbent_non_interference.py
    test_audit_immutability.py
    test_override_governance.py
    test_promotion_gates.py
```

### 17.1 Dependency direction

- Policy consumes Phase 78Q validated inputs and Phase 78R evaluation results.
- Policy configuration references versioned estimator, calibration, feature, and capability artifacts.
- Policy emits proposals to the independent safety gate.
- Shadow runner uses a read-only execution path and cannot import live dispatch capabilities.
- Audit writer records policy events and later outcome events with distinct schemas.
- Governance controls configuration eligibility, not runtime action execution.
- Transition manager remains a separate execution authority.

### 17.2 Shadow isolation as an architectural property

No-dispatch behavior must not depend only on a runtime boolean flag in a component that also has unrestricted live execution access. Prefer a distinct interface/capability boundary so a shadow policy cannot call action dispatch, tool execution, worker launch, state mutation, or resource reservation APIs.

---

## 18. Planned verification and test design

No tests are run in this phase. These are future acceptance tests.

### 18.1 Policy semantics

- Fixed input and configuration yield a reproducible decision.
- Infeasible candidates are never ranked as executable.
- Unknown hard constraints cannot be compensated by utility.
- Every policy outcome is one of the typed decision variants.
- A proposal is bound to its exact input and configuration versions.
- A superseded snapshot cannot be dispatched without revalidation.

### 18.2 Threshold governance

- Threshold IDs are unique and semantically typed.
- Unit/range validation rejects malformed values.
- Higher-authority hard constraints take precedence.
- Unapproved, expired, or revoked configurations cannot activate.
- Configuration changes create new immutable versions.
- Rollback selects a prior approved version without rewriting history.
- Confirmatory freeze detects post-freeze threshold changes.

### 18.3 Decision stability

- Hysteresis prevents marginal oscillation.
- Cooldown applies only to declared actions and exceptions.
- Emergency/safety response is not blocked by ordinary cooldown.
- Repeated identical decision events are idempotent.
- Tie-breaking is deterministic and recorded.
- Abstention reasons are stable and machine-readable.

### 18.4 Shadow isolation

- Shadow runner cannot access dispatch interfaces.
- Shadow proposals do not launch workers or models.
- Shadow mode does not pause, cancel, or mutate incumbent execution.
- Shadow mode does not reserve candidate execution budget.
- Side-effecting tools are inaccessible from shadow context.
- Shadow resource ceilings are enforced.
- Shadow timeout/failure leaves incumbent unchanged.
- Audit failure is visible and triggers the declared degraded behavior.

### 18.5 Audit and overrides

- Proposal, authorization, dispatch, and outcome are separate records.
- Audit events are append-only and idempotent.
- Every threshold resolution records its source/version.
- Overrides require an authenticated, authorized actor and reason.
- Original proposal remains immutable after override.
- Simulated safety outcomes cannot be recorded as actual authorization.

### 18.6 Evidence and promotion

- Gate progression requires explicit approval.
- Shadow success cannot auto-authorize a canary.
- Controlled evaluation requires a registered estimand and safety plan.
- Expired or revoked policy versions are rejected.
- Policy versions and cohort membership are reproducible.

---

## 19. Open decisions before implementation

1. Which role owns policy code, threshold configuration, calibration artifacts, and safety rules?
2. What approval separation is required between policy author and threshold approver?
3. Which thresholds are global versus task-family/action-specific?
4. What minimum sample support is required before a threshold is eligible for shadow use?
5. What is the initial shadow cohort and how is it selected?
6. What is the permitted shadow inference budget and incumbent-overhead ceiling?
7. Which state sources are safe and permitted for read-only shadow access?
8. What is the authoritative policy for stale snapshots between proposal and safety review?
9. Which fallback behavior is approved for monitor or estimator failure?
10. What exact evidence is required for Gate 1 and Gate 2?
11. Which human override roles and scopes are required?
12. How will reviewer decisions be recorded without introducing outcome leakage?
13. What controlled evaluation design can safely identify the effect of executing a proposed switch?
14. What is the incident severity taxonomy and suspension authority?
15. What retention and access policy applies to decision traces and sensitive task content?

These questions require explicit decisions. This specification does not invent numeric thresholds, assign named individuals, or claim approvals.

---

## 20. Evidence-gated implementation sequence

1. **Contract alignment:** Reconcile policy decision variants with Phases 78G, 78Q, and 78R.
2. **Configuration schema:** Define immutable policy and threshold configuration records.
3. **Pure rule engine:** Implement deterministic decision logic without execution capabilities.
4. **Governance validation:** Add approval-state, expiry, revocation, and compatibility checks.
5. **Audit schema:** Implement append-only proposal/configuration/override records.
6. **Offline replay:** Evaluate deterministic decisions against frozen historical/synthetic inputs.
7. **Shadow isolation:** Build a read-only runner without dispatch, mutation, or reservation interfaces.
8. **Shadow validation:** Verify incumbent non-interference, resource isolation, and trace completeness.
9. **Shadow operation:** Only after explicit Gate 2 approval, run the declared cohort and stop conditions.
10. **Evidence review:** Assess proposal quality, coverage, stability, overhead, and calibration limits.
11. **Controlled intervention design:** Separately authorize randomized or otherwise defensible execution of candidate actions.
12. **Live integration:** Consider only after transition, safety, cost, governance, and controlled-evaluation evidence is accepted.

Each step is independently gated. No implementation or operation is authorized merely because the previous step is specified.

---

## 21. Acceptance criteria for Phase 78S

This design phase is complete when it specifies:

- A typed policy decision contract.
- Clear separation of policy proposal, safety authorization, dispatch, and outcome.
- Alignment with P0–P7 and the P7-vs-P4 primary comparison.
- Deterministic decision ordering for Continue, Recover, ArchitectureSwitch, ModelSwitch, JointSwitch, information actions, and Abstain.
- Threshold taxonomy, ownership, versioning, precedence, and evidence requirements.
- Configuration lifecycle, approval, promotion, suspension, revocation, and rollback.
- Confirmatory freeze and change-control requirements.
- Shadow-mode no-dispatch and no-side-effect invariants.
- Shadow resource isolation and incumbent non-interference.
- Explicit limitations on counterfactual claims from shadow observations.
- Decision audit, override, incident, and privacy requirements.
- Evidence gates from offline replay through any future controlled/live evaluation.
- Planned tests, open decisions, additive module layout, and protected repository boundaries.

---

## 22. Final research position and next phase

Phase 78S specifies how a runtime policy becomes governed and auditable. It prevents an adaptive orchestrator from silently changing its thresholds, conflating its proposal with authorization, or presenting unexecuted shadow recommendations as observed improvements. It also establishes shadow mode as a strictly read-only evaluation stage, not a hidden deployment or causal experiment.

The next dependency is **Phase 78T — RAS Offline Replay, Shadow-Mode Dataset Construction, and Decision-Level Evaluation Protocol**. It should define how immutable event traces are converted into replayable decision snapshots, how task-level splits and leakage controls are enforced, how shadow cohorts and replay manifests are formed, and how proposal quality and operational overhead are assessed while preserving the limits of counterfactual inference.

**Phase status:** Design specification only. No source code was changed, no tests were run, and no pilot, shadow operation, provider call, or experiment was executed.
