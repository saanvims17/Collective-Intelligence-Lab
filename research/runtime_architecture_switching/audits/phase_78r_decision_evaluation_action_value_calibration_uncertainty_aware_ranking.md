# Phase 78R — RAS Decision Evaluation, Action-Value Calibration, and Uncertainty-Aware Ranking Design

**Status:** Research and implementation design specification; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** `research/race-v2-stochastic-simulator`  
**Depends on:** Phases 78G (action space and policy), 78J (evaluation protocol), 78P (observation/state pipeline), and 78Q (policy input contract and feature eligibility)  
**Scope:** Define how feasible candidate actions are evaluated, calibrated, ranked under uncertainty, and recorded at runtime.  
**Protected systems:** Existing C1 executor, OpenAI-specific executor and aggregator, frozen OpenAI pilot configuration, fixed A/B/C/D `FourConditionRunner`, checkpoint and budget implementations, supporting recovery study, untracked files, and unrelated research.

---

## 1. Purpose and research relationship

Phase 78G defined the runtime action space and the high-level action-value estimation problem. Phase 78J defined the RAS policy comparison and evaluation protocol. Phase 78P defined how observations become architecture-neutral state, while Phase 78Q defined which features are eligible for a particular decision.

This phase specifies the missing decision-evaluation layer between a validated policy input and a policy proposal. It defines:

1. What an action-value estimate means, including its target outcome and time horizon.
2. How success, quality, cost, latency, transition overhead, risk, and external effects are represented.
3. How estimates are calibrated and how their uncertainty is propagated.
4. How actions are ranked conservatively without allowing predicted utility to override hard feasibility or safety constraints.
5. How evidence-poor decisions, monitoring actions, waiting, and abstention are handled.
6. How decision quality is measured without outcome leakage or invalid cross-architecture comparisons.
7. What must be captured in a reproducible decision trace.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

Action-value estimation is a component of that orchestrator. It is not itself the research question, and a calibrated estimator alone does not establish that runtime architecture switching is beneficial.

### 1.1 Three studies remain distinct

| Study | Role | Boundary in this phase |
|---|---|---|
| Primary RAS policy study | Evaluate adaptive runtime selection and switching against fixed and task-start policies | This phase defines decision-level estimates and metrics used by that study |
| Fixed C1-to-C2 causal study | Compare its predefined A/B/C/D treatment package | Not redefined as a runtime policy and not used as a substitute for the RAS policy study |
| Partial-execution recovery study | Compare Continue, Rollback, Fresh Single-Agent Recovery, and Multi-Agent Architecture-Switch Recovery, including side-effect policy | Remains a separate supporting reliability investigation |

The four-condition study's D treatment is a fixed intervention package. Its outcomes may inform architecture capability evidence only when provenance and comparability are established; they must not be treated as direct observations of an adaptive policy's action value.

### 1.2 Design status and epistemic labels

This document is a design specification. It does not assert that an action-value model, calibration dataset, runtime estimator, policy, or adaptive orchestrator currently exists in the repository.

Every future value used by the decision layer must carry an epistemic status:

- **Observed:** Directly measured from a completed or currently running execution.
- **Estimated:** Produced by a statistical or model-based estimator.
- **Predicted:** A prospective estimate for a candidate action.
- **Derived:** Computed deterministically from declared source values.
- **Policy-defined:** A threshold, weight, preference, or decision rule.
- **Unknown:** Not available or not supportable from current evidence.

An unknown value must not silently become zero, average, safe, or favorable.

---

## 2. Decision-evaluation architecture and ordering

Decision evaluation is downstream of validated policy input construction and upstream of the independent safety gate.

### 2.1 Required ordering

1. Receive a sealed, versioned decision input envelope from the Phase 78Q boundary.
2. Validate that the snapshot identity, feature versions, freshness, consistency, and eligibility metadata remain valid for this decision attempt.
3. Enumerate candidate actions from the Phase 78G action space.
4. Apply hard feasibility constraints using authoritative state and capability evidence.
5. Identify the action-specific estimands, required features, outcome horizon, and estimator versions.
6. Produce calibrated or explicitly uncalibrated estimates with uncertainty and support metadata.
7. Apply conservative risk treatment and asymmetric-loss accounting.
8. Rank only candidates that remain feasible and sufficiently supported under the declared policy.
9. Produce a policy proposal bound to the exact input snapshot and estimator versions.
10. Submit the proposal to the independent safety gate.
11. If authorized, submit the action to the transition manager or relevant execution controller.
12. Record actual outcomes and reconcile predicted versus realized values.

### 2.2 Separation of responsibilities

| Component | Responsibility | Must not do |
|---|---|---|
| Feature eligibility validator | Decide whether an input feature is usable for a declared purpose | Impute a favorable value for missing or stale evidence |
| Feasibility evaluator | Enforce hard resource, capability, state, and task constraints | Trade a hard constraint against utility |
| Action-value estimator | Estimate prospective outcomes and uncertainty | Authorize execution or assert safety |
| Risk evaluator | Apply declared uncertainty and loss preferences | Override hard safety constraints |
| Ranking policy | Propose an action among eligible candidates | Execute transitions |
| Safety gate | Independently authorize, reject, or constrain a proposal | Depend on the policy's utility score as proof of safety |
| Transition manager | Execute and verify a permitted transition | Reinterpret the estimator's prediction as actual outcome |
| Outcome evaluator | Compare prediction with realized outcome | Feed post-decision outcomes into the same decision's input |

### 2.3 Feasibility, safety, and utility are different predicates

For candidate action (a), define:

- (F(amid S_t)): action is feasible under authoritative state and capability evidence.
- (G(amid S_t)): action is independently authorized by the safety gate.
- (V(amid S_t)): estimated decision value.

The policy may rank only candidates satisfying feasibility and required evidence rules:

[
mathcal{A}_{rank}(S_t) =
{ainmathcal{A}:F(amid S_t)=1
land E(a,S_t)=1}
]

where (E) means the estimator has enough eligible evidence for the declared ranking mode. The safety gate remains a separate subsequent check. A high (V) cannot make (F=1), cannot make missing hard evidence known, and cannot force (G=1).

An action may be feasible but not authorized. An action may be authorized in principle but lack sufficient evidence for a performance-based ranking. These states must remain distinguishable in the trace.

---

## 3. Action taxonomy and action-specific evaluation

The action set retains the Phase 78G semantics:

| Action | Intended meaning | Evaluation target |
|---|---|---|
| Continue | Continue the current execution segment and architecture | Probability of eventual task completion and incremental cost/latency from the current state |
| Recover | Apply a declared recovery operation within the current architecture or execution context | Probability of restoring a valid execution trajectory, recovery cost, and residual risk |
| ArchitectureSwitch | Transfer execution to a different architecture | Post-switch success and quality, migration/coordination overhead, and transition risk |
| ModelSwitch | Change model/provider while retaining the current architecture where compatible | Post-switch outcome and model-transition overhead |
| JointSwitch | Change architecture and model as one coordinated intervention | Joint outcome and combined transition overhead, without pretending effects are separable |
| Abstain | Decline to make an automatic action proposal or request an authorized external decision | Risk avoided, delay introduced, and human/operational cost |

### 3.1 Action identity must be fully specified

An action is not identified solely by a broad label. A candidate record must include:

- Action type and version.
- Source architecture and target architecture, where applicable.
- Source model and target model/provider, where applicable.
- Recovery operation and recovery point, where applicable.
- State-transfer mode and migration package version, where applicable.
- Resource allocation and concurrency configuration.
- Side-effect policy.
- Expected execution boundary and outcome horizon.
- Required capability evidence.
- Estimator and policy versions used to evaluate it.

Two actions with different target architectures, model versions, worker counts, side-effect policies, or state-transfer modes are distinct candidate configurations. They must not be pooled as if they were the same treatment without a justified equivalence rule.

### 3.2 Continue is a real candidate, not a default with zero cost

Continue may have a lower transition overhead but still incur additional generation, tool, coordination, and deadline costs. Its prospective cost must include only future increments from the decision boundary; already incurred cost is historical and must not be charged again.

### 3.3 Recover must identify its semantics

The label Recover is too broad for an estimator unless its operation is specified. A retry, rollback, checkpoint resume, fresh restart, and compensating action have different effects and risk profiles. The action candidate must encode the exact recovery semantics and side-effect behavior.

The supporting recovery study's four named conditions remain unchanged. The RAS action abstraction may refer to those operations, but must not merge their experimental definitions.

### 3.4 ArchitectureSwitch and JointSwitch

ArchitectureSwitch estimates must include the target architecture's execution outcome and the transition required to reach it. JointSwitch is evaluated as a joint intervention. Unless a factorial or other identified design supports decomposition, the system must not calculate its value by simply adding a separately estimated architecture effect and model effect.

### 3.5 Abstain and information-gathering actions

Abstain is an explicit action with a measurable operational cost. It may be preferable when:

- Required state is stale or conflicted.
- Candidate outcome estimates are outside calibration support.
- Transition uncertainty is not bounded.
- The best and second-best actions are statistically or practically indistinguishable.
- The expected harm of a wrong switch exceeds the expected cost of waiting or requesting review.

Information-gathering actions such as refresh observation, wait for a pending event, or request human review should be represented as explicit actions or a clearly typed sub-action family. They must not be hidden as zero-cost estimator side effects.

---

## 4. Action-value estimand and outcome horizon

An action value is meaningful only relative to a declared target, horizon, task population, and cost boundary.

### 4.1 Decision-time estimand

Let (S_t) be the validated decision snapshot, (a) a fully specified feasible candidate, (Y) a vector of outcomes, and (H) the declared horizon. The prospective action-value target is:

[
	heta_a(S_t;H)=
mathbb{E}left[
U(Y_{t:t+H})mid S_t,operatorname{do}(a)
ight]
]

This is a conditional prospective estimand, not a claim that the action's causal effect is identifiable from observational data. The notation (operatorname{do}(a)) is a target intervention definition; identification requires a valid design, assumptions, or an appropriate experimental dataset.

The estimator returns a distribution or a structured set of estimates, not merely a scalar.

### 4.2 Outcome vector

At minimum, the future outcome vector should distinguish:

- (Z): task success under the declared acceptance criteria.
- (Q): output quality or task-specific utility conditional on the declared scoring rule.
- (C): incremental resource cost after the decision boundary.
- (L): incremental wall-clock latency.
- (D): deadline outcome, including whether the task completes before its deadline.
- (X): external-effect and side-effect outcome.
- (R): operational risk or failure severity under a predefined taxonomy.
- (M): transition/migration outcome, where relevant.

Success and quality are not interchangeable. A task can be completed with poor quality; an answer can be high-quality but fail a required tool action. A task-specific evaluator must define acceptance criteria before outcome observation.

### 4.3 Horizon semantics

Each candidate must use a comparable terminal condition. Examples include:

- Completion of the task under a fixed acceptance rubric.
- A fixed decision horizon followed by an explicit incomplete/timeout outcome.
- A fixed remaining budget or deadline boundary.
- A declared terminal execution state.

The horizon must not be extended selectively for an action after observing that action's progress. If action-specific operational constraints require different maximum runtimes, the protocol must define a common task-level deadline and record any action-specific cap separately.

### 4.4 Conditional success and unconditional success

The primary reliability estimate should be the probability of satisfying the full task acceptance criteria within the declared horizon:

[
p_a(S_t)=P(Z=1,D=1mid S_t,operatorname{do}(a))
]

If success conditional on completion is also useful, report it separately:

[
p_a^{complete}(S_t)=P(Z=1mid 	ext{completed},S_t,operatorname{do}(a))
]

Do not substitute conditional-on-completion quality for end-to-end success. Incomplete tasks remain in the denominator for the primary end-to-end reliability outcome.

### 4.5 Remaining effort and terminal states

The estimator may predict remaining steps, tokens, tool calls, or wall-clock time as intermediate quantities. These are not success outcomes. Their prediction intervals and actual values must be retained separately.

A terminal action result must distinguish success, valid partial completion, failure, timeout, cancellation, safety stop, budget stop, and unknown outcome. Unknown or censored outcomes must not be automatically relabeled as failures or successes; the evaluation protocol must specify censoring treatment.

---

## 5. Utility representation and asymmetric loss

A scalar utility can support ranking, but only if its components, units, weights, and trade-offs are explicit.

### 5.1 Multi-objective outcome vector first

The estimator should first expose separate predictions:

[
widehat{mathbf{Y}}_a =
(hat p_a,hat Q_a,hat C_a,hat L_a,hat p_{deadline,a},
hat X_a,hat R_a,hat M_a)
]

Each element must include units, target horizon, uncertainty, provenance, and support. A single opaque score is insufficient for audit or scientific analysis.

### 5.2 Declared utility function

A candidate policy may define a scalar utility such as:

[
U_a =
w_s,u_s(Z,D)+
w_q,u_q(Q)-
w_c,u_c(C)-
w_l,u_l(L)-
w_x,u_x(X)-
w_r,u_r(R)
]

The functions (u_i), weights (w_i), normalization constants, and any task-family-specific configuration must be versioned and predeclared for confirmatory evaluation.

Weights must not be tuned on the confirmatory test outcomes. Where reasonable weights are not defensible, retain a Pareto or constrained multi-objective ranking and report the trade-off rather than inventing a precise scalar.

### 5.3 Asymmetric losses

The loss model must distinguish at least:

| Error or event | Potential consequence |
|---|---|
| Unnecessary architecture switch | Transition overhead, lost context, duplicate work, churn |
| Missed beneficial switch | Continued low probability of success, avoidable cost, deadline miss |
| Wrong target architecture | Failed migration, incompatible state, wasted resources |
| Incorrect recovery | Lost progress, repeated side effects, corrupted state |
| Duplicate external action | Irreversible or user-visible side effect |
| Deadline failure | Task value loss or operational SLA violation |
| Budget overrun | Resource violation and potentially uncontrolled spend |
| False confidence | Unsafe automation and systematically poor decisions |
| Unnecessary abstention | Delay and human review burden |
| Failure to abstain | Automatic action under insufficient evidence |

Losses are task- and domain-dependent. They must be elicited and approved before confirmatory evaluation. The estimator must not infer the severity of an external effect from generic language-model confidence.

### 5.4 Avoid double counting risk

If a deadline miss is already included as a terminal failure in the success outcome, a separate deadline penalty may double count it. If transition overhead is included in total incremental cost, do not subtract it again as a separate penalty unless the utility specification explicitly intends an additional transition-risk term.

The utility definition must include a component ledger that states which outcome contributes to which term.

### 5.5 Hard constraints are not loss weights

A strict budget ceiling, forbidden side effect, unsupported target capability, or required state-integrity condition remains a hard feasibility or safety constraint. It must not be converted into a large but finite penalty that an optimistic success estimate could outweigh.

---

## 6. Incremental resource and transition-cost accounting

Cost accounting must be decision-boundary aware and must not double count incurred, reserved, projected, and realized quantities.

### 6.1 Cost categories

For each resource dimension, retain separate fields:

1. **Incurred:** Actual cost consumed before the decision boundary.
2. **Reserved:** Capacity or budget already committed but not yet consumed.
3. **Projected incremental:** Expected additional cost attributable to candidate action (a).
4. **Realized incremental:** Actual cost consumed after action dispatch until the declared terminal boundary.
5. **Released:** Reservation returned after cancellation or completion.
6. **Unattributed:** Cost observed but not reliably attributable to an action or segment.

Resource dimensions may include model input/output tokens, provider charges, tool calls, worker time, CPU/GPU time, storage, network usage, and wall-clock time. Monetary conversion must use a versioned price schedule and currency.

### 6.2 Prospective candidate cost

For candidate (a), estimate:

[
widehat C^{future}_a =
widehat C^{execution}_a+
widehat C^{transition}_a+
widehat C^{coordination}_a+
widehat C^{recovery}_a
]

Only applicable components are included. This is future cost from the decision boundary. Historical incurred cost is reported for whole-task accounting but not charged again to candidate comparisons.

Reserved resources require special treatment. A reservation is not automatically a realized expense. It may constrain feasibility while still being reported separately from predicted consumption.

### 6.3 Transition cost components

Where applicable, include:

- Quiescence and checkpoint creation.
- State serialization, transfer, validation, and import.
- Target architecture initialization.
- Worker/model startup and warm-up.
- Coordination and aggregation.
- Retries caused by transition failure.
- Lost or repeated work.
- Compensation for permitted side effects.
- Cancellation and cleanup.
- Additional latency introduced by the transition.

### 6.4 Shared-resource and concurrent execution allocation

When parallel workers share a budget or execute concurrently, the accounting system must define whether costs are attributed by reservation, actual consumption, or a declared allocation rule. Shared coordination overhead must not be charged in full to every worker.

The same token or tool event must have one canonical accounting identity. Retries and duplicate events must be idempotently reconciled. An unattributed cost must remain visible rather than being silently distributed to make totals look complete.

### 6.5 Cost comparison

Report both:
- **Incremental post-decision cost**, for evaluating the next action.
- **Whole-task total cost**, for end-to-end operational efficiency.

Report raw resource units alongside monetary estimates. A price schedule change must not rewrite historical token counts or imply that an identical workload had identical monetary cost at a different date.

---

## 7. Action-value estimator contract

The estimator must be reproducible, action-specific, and explicit about support limitations.

### 7.1 Conceptual request

An evaluation request should contain:

- Decision ID and immutable snapshot ID.
- Task and task-family identity, with privacy-safe identifiers.
- Candidate action identity and full configuration.
- Outcome horizon and acceptance rubric version.
- Eligible feature values and their quality/provenance metadata.
- Feature schema and transformations version.
- Architecture/model capability evidence.
- Remaining budget, reservations, deadline, and side-effect constraints.
- Estimator version, calibration version, and reference population.
- Required output dimensions and risk mode.

The request must not include post-decision outcomes or future observations.

### 7.2 Conceptual response

For each outcome dimension, return:

- Point estimate, if meaningful.
- Predictive distribution or interval.
- Confidence/credible interval semantics, where applicable.
- Calibration status and evaluation population.
- Sample support and nearest applicable strata.
- Out-of-distribution (OOD) and extrapolation indicators.
- Missing-feature and imputation indicators.
- Estimator version and calibration artifact ID.
- Prediction timestamp and input snapshot digest.
- Known limitations and fallback recommendation.

A probability estimate must state what event it predicts and over what horizon. A cost estimate must state whether it predicts mean, median, quantile, or another summary.

### 7.3 Point estimates are insufficient

The estimator should provide uncertainty for each action. A predicted success probability of 0.80 from 5 comparable observations is not equivalent to 0.80 from 5,000 well-distributed observations. The output must include support and uncertainty rather than allowing the policy to treat the point estimate as exact.

### 7.4 Separate outcome models

Success, quality, cost, latency, and transition failure may require separate estimators. Their errors may be correlated. If the utility calculation combines outcomes, it should account for relevant dependence or explicitly state that independence is an approximation.

A policy must not multiply unrelated marginal probabilities or add marginal variances as if all outcome dimensions were independent without evidence.

### 7.5 Estimator failure

If the estimator times out, emits invalid values, references an unknown version, or cannot score an action, that candidate becomes unevaluable for the affected ranking mode. It is not assigned a zero cost or a low success probability as a convenience.

The policy may still choose a conservative action supported by deterministic rules and hard constraints, or abstain. It must record that the choice was made under estimator degradation.

---

## 8. Calibration of success, quality, cost, and latency

Calibration is outcome- and horizon-specific. A model can be well calibrated for task completion and poorly calibrated for deadline success or transition failure.

### 8.1 Binary success calibration

For predicted success probability (hat p_i) and observed binary outcome (y_i), evaluate:

**Brier score**
[
BS=rac{1}{N}sum_{i=1}^{N}(hat p_i-y_i)^2
]

**Log loss**
[
LL=-rac{1}{N}sum_{i=1}^{N}
[y_ilog(hat p_i)+(1-y_i)log(1-hat p_i)]
]

Log loss requires numerically safe probability clipping for computation, while raw unmodified predictions remain preserved for audit. The clipping constant must be declared.

Also report reliability diagrams with uncertainty intervals, calibration intercept/slope where appropriate, and observed event rates across meaningful probability bins. Avoid overinterpreting small bins.

### 8.2 Expected calibration error caveat

Expected Calibration Error (ECE) depends on binning choices, sample size, and weighting. It can conceal local miscalibration and can look deceptively small with coarse bins. ECE may be reported as a supplementary summary with the binning method and sensitivity analysis, not as the sole calibration criterion.

### 8.3 Cost and latency calibration

For cost and latency, evaluate:
- Mean absolute error and root mean squared error.
- Median absolute error where distributions are skewed.
- Quantile loss for operational quantiles.
- Prediction interval coverage and width.
- Underprediction frequency and magnitude, especially near hard budgets/deadlines.
- Calibration of predicted exceedance probabilities.

A cost model that predicts the mean accurately but underestimates high-cost tails may be unacceptable for budget-constrained automation.

### 8.4 Quality calibration

Quality scores must be anchored to a stable rubric, evaluator version, and blinded assessment protocol where possible. If an LLM judge is used, its identity, prompt, rubric, temperature/configuration, and known reliability must be recorded. Human adjudication and inter-rater reliability should be used for a validation subset.

Do not compare quality values across rubric versions as if they share an unchanged scale.

### 8.5 Transition and side-effect calibration

Transition success, migration integrity, duplicate side-effect probability, and recovery success require separate outcome definitions. Rare severe events need confidence bounds and structured incident review; an absence of observed failures in a small pilot is not evidence that the true risk is zero.

### 8.6 Calibration strata

Assess calibration overall and, where sample size permits, by:
- Task family and difficulty.
- Action type and candidate configuration.
- Source and target architecture.
- Model/provider family.
- State completeness and monitor health.
- Transition type and migration mode.
- Budget/deadline regime.
- In-distribution versus OOD status.

Stratification must be predeclared where used for confirmatory claims. Small strata should be marked underpowered rather than selectively merged after seeing results.

### 8.7 Calibration data separation

Calibration and evaluation must avoid leakage:
- Split by task identity and, where appropriate, by source document or benchmark family.
- Keep all repeated attempts for one underlying task within a compatible split.
- Fit calibration transforms only on training/calibration data.
- Freeze calibration artifacts before confirmatory evaluation.
- Do not recalibrate on the confirmatory outcomes and then report those same outcomes as independent validation.

---

## 9. Uncertainty decomposition and propagation

The decision layer must distinguish uncertainty sources because they imply different remedies.

### 9.1 Required uncertainty categories

| Category | Meaning | Typical response |
|---|---|---|
| Aleatoric | Irreducible outcome variability under the modeled conditions | Reflect in predictive distribution and risk measure |
| Epistemic | Model uncertainty due to limited data or uncertain parameters | Collect evidence, use conservative bounds, or abstain |
| Calibration uncertainty | Uncertainty in the calibration mapping or reliability estimate | Widen intervals and flag weak calibration |
| State/monitor uncertainty | Missing, stale, conflicted, delayed, or low-authority runtime observations | Refresh or wait; exclude ineligible features |
| Transition uncertainty | Uncertainty about pause, export/import, ownership transfer, or target startup | Require stronger evidence or reject transition |
| Distribution-shift uncertainty | Candidate or task lies outside reference support | OOD fallback; no unqualified extrapolation |
| Evaluator uncertainty | Uncertainty in quality labels or acceptance criteria | Human review or report evaluator limitations |

These sources may overlap. The implementation must not add their variances mechanically unless a defensible probabilistic decomposition is available.

### 9.2 Predictive uncertainty

For each outcome, the estimator should provide a predictive distribution or an interval with clear semantics. Epistemic and aleatoric components may be separately reported when the method supports it. Otherwise report a total predictive uncertainty and state the limitation.

### 9.3 Propagation into utility

If utility is a function of uncertain outcomes (U=f(mathbf{Y})), derive its predictive distribution by an appropriate joint method, such as:
- Joint posterior or predictive samples.
- Bootstrap over task-level clusters.
- Monte Carlo propagation using a justified dependence model.
- Conservative interval arithmetic where distributional assumptions are unavailable.

Do not use a plug-in point estimate alone when uncertainty materially changes action ordering.

### 9.4 Correlated outcome uncertainty

Success, cost, latency, and quality are often dependent. For example, a slower architecture may improve success, while a failed transition may increase both cost and latency. Independent marginal sampling can produce impossible combinations and misstate tail risk.

The estimator should preserve joint samples or use a documented dependence approximation. If dependence is unknown, report sensitivity bounds rather than assuming independence.

### 9.5 State uncertainty is not model uncertainty

A stale observation should not be treated as ordinary epistemic uncertainty that can be overcome by a more confident model. If a hard state field is unavailable, the correct response may be to refresh or abstain, not to produce a wider predicted value and proceed.

### 9.6 Confidence and coverage

Every interval must state whether it is:
- A confidence interval for a parameter.
- A posterior credible interval.
- A predictive interval for a future outcome.
- A conformal prediction interval with stated exchangeability assumptions.
- A deterministic worst-case bound.

These are not interchangeable. Empirical coverage must be assessed on held-out data under the intended deployment distribution.

---

## 10. Risk-sensitive ranking

Risk-sensitive ranking expresses preferences among feasible candidates. It does not replace feasibility or safety.

### 10.1 Expected utility baseline

For each supported candidate:

[
widehat V_{mean}(amid S_t)=
mathbb{E}[widehat U_amid S_t]
]

Expected utility is a useful baseline and should be reported even when the operational policy uses a risk-sensitive criterion.

### 10.2 Lower confidence bound

A conservative success-oriented score may use:

[
LCB_{alpha}(p_a)=
hat p_a-kappa_{alpha},widehat{sigma}_{p_a}
]

This is only justified when the uncertainty estimate and distributional assumptions support the chosen bound. A nominal normal multiplier must not be applied blindly to bounded probabilities, sparse data, or non-Gaussian posterior distributions.

Where predictive samples exist, use an appropriate lower quantile and label it accurately as a predictive/posterior quantile rather than a generic confidence bound.

### 10.3 Conditional Value at Risk

For a loss random variable (L_a), define upper-tail CVaR at level (alpha) as the expected loss in the worst (1-alpha) fraction of outcomes, subject to the chosen convention. The convention and estimator must be documented.

CVaR can represent downside exposure but is sensitive to tail-data scarcity. It must not be used as a false precision device when rare-event evidence is absent.

### 10.4 Robust utility

A robust policy may rank actions by the worst expected utility over a declared plausible model set (mathcal{M}):

[
V_{robust}(a)=
inf_{minmathcal{M}}
mathbb{E}_{m}[U_a]
]

The model set must be evidence-based and versioned. Arbitrarily broad uncertainty sets can make every action look equally poor; overly narrow sets create false confidence.

### 10.5 Risk mode selection

The policy must specify a versioned risk mode, for example:
- Mean-utility mode for low-consequence, well-supported tasks.
- Conservative lower-bound mode for reliability-critical tasks.
- Tail-loss mode for high-severity downside exposure.
- Evidence-first mode when estimator support is weak.
- Abstention mode when hard information is missing or uncertainty exceeds limits.

The mode is determined by declared task requirements and approved policy configuration, not selected opportunistically after observing which candidate wins.

### 10.6 No confidence laundering

A composite score must not conceal a candidate's weak support. Each ranked action must display:
- Point estimate.
- Uncertainty interval/distribution summary.
- Calibration status.
- Support count and support similarity.
- OOD status.
- Dominant uncertainty source.
- Risk adjustment.
- Reason for any penalty or exclusion.

---

## 11. Value of information, refresh, wait, and abstention

When evidence is insufficient, the system should consider whether obtaining better evidence is worth its cost.

### 11.1 Value of information

For an information-gathering action (i), conceptual expected value of information is:

[
VOI(i)=
mathbb{E}_{osim P(omid S_t,i)}
left[max_{ainmathcal{A}_{rank}}V(amid S_t,o)ight]
-
max_{ainmathcal{A}_{rank}}V(amid S_t)
-
C(i)
]

The expression is a design target, not a claim that exact VOI can be computed from current repository capabilities. It requires a model of what the observation could reveal, its reliability, latency, and cost.

### 11.2 Information actions

Candidate information actions may include:
- Refresh a stale observation source.
- Wait for an in-flight worker or tool result.
- Reconcile conflicting events.
- Request a checkpoint integrity verification.
- Run a low-cost diagnostic or probe.
- Request human review.

Each information action must have a defined effect, resource cost, deadline impact, and termination condition. A diagnostic tool call is not free simply because it does not directly advance task content.

### 11.3 Wait is not indefinite continuation

Wait must have a bounded timeout, a wake-up condition, and a maximum retry/refresh count. It must not bypass task deadlines or allow repeated decision loops without progress.

### 11.4 Abstention criteria

Abstention or human review should be considered when:
- Hard state or capability evidence is unavailable.
- The best candidate is outside calibration support.
- Transition uncertainty is unbounded.
- The top candidates are practically tied within a declared decision margin.
- Predicted downside exceeds an approved risk tolerance.
- A high-impact external effect cannot be made idempotent or verified.
- Estimator or monitor health is degraded beyond policy limits.

Abstention is not a generic escape hatch for every difficult task. Its rate, latency, review burden, and downstream success must be measured.

### 11.5 VOI limits

A positive estimated VOI does not authorize an unsafe diagnostic or side effect. The information action itself must pass feasibility and safety checks. The policy must also account for the possibility that waiting makes a deadline failure more likely.

---

## 12. Decision thresholds, margins, hysteresis, and switching churn

A policy that re-evaluates frequently can oscillate between architectures even when estimates are individually reasonable.

### 12.1 Minimum improvement margin

A switch should require a declared minimum expected improvement over the incumbent action:

[
Delta(a, a_{inc}) =
V(amid S_t)-V(a_{inc}mid S_t)
]

Switch only when the improvement exceeds a policy-defined margin and the uncertainty-aware criterion supports the difference. The margin should account for transition overhead and practical significance, not merely numerical score noise.

### 12.2 Hysteresis

Use separate entry and exit thresholds where appropriate. For example, switching into a more expensive architecture may require stronger evidence than remaining in it once a transition has occurred. Thresholds must be versioned and predeclared.

### 12.3 Cooldown and minimum dwell time

A cooldown can prevent repeated switching, but must not block an urgent safety action, a hard failure response, or a required recovery. Cooldown exceptions must be explicit and traceable.

### 12.4 Decision idempotency

Repeated evaluation of the same decision snapshot and policy version should produce the same proposal, except where the estimator is explicitly stochastic and its seed/draws are recorded. Duplicate events must not cause duplicate transition dispatch.

### 12.5 Churn metrics

Track:
- Switches per task.
- Switches per unit time or execution step.
- Reversal rate (A→B→A).
- Time spent in each architecture.
- Cost attributable to transitions.
- Switches that did not improve outcome.
- Missed switch opportunities identified by offline analysis.
- Policy decisions blocked by cooldown or hysteresis.

A lower switch count is not inherently better; the metric must be interpreted with task success and cost.

---

## 13. Estimation approaches and evidence support

Different estimators may be appropriate at different maturity levels. All must expose their limitations.

### 13.1 Model-based estimators

Model-based predictors may use task state, architecture capabilities, progress signals, task family, and resource context to predict outcomes. They require:
- Training data with clear action and outcome definitions.
- Task-level split discipline.
- Feature eligibility compliance from Phase 78Q.
- Calibration and OOD evaluation.
- Versioned preprocessing and model artifacts.
- Drift monitoring and retraining controls.

### 13.2 Empirical conditional estimates

A simple empirical estimator may use outcomes from comparable task/action strata. It is easier to audit but may be sparse and confounded. It must report sample support and confidence bounds, and should not claim causal action effects from observational comparisons.

### 13.3 Hybrid estimators

A hybrid approach may combine mechanistic cost accounting with empirical success/quality prediction. For example, known reservation and price rules can determine a hard budget envelope, while an empirical model estimates future completion cost. Deterministic and learned contributions must be separately visible.

### 13.4 Offline evaluation

Offline policy evaluation may use logged trajectories, but only if the logging policy, action propensities, action support, and observation process are known sufficiently well.

Methods such as inverse propensity weighting, self-normalized weighting, doubly robust estimators, or model-based evaluation require their assumptions to be checked. High-variance weights, poor overlap, unobserved confounding, and state distribution shift can invalidate conclusions.

### 13.5 Off-policy support limits

If a candidate action was rarely or never selected in comparable states, offline evaluation cannot reliably estimate its value without additional assumptions. The system must flag unsupported actions rather than extrapolate silently.

For deterministic logging policies with no overlap, counterfactual action values are generally not identified from the logs alone. A simulator can help explore scenarios but does not replace real-world validation unless its fidelity has been established.

### 13.6 Randomized validation

Where ethically and operationally acceptable, randomized assignment among feasible, safety-approved actions provides stronger evidence for action comparisons. Randomization must be at an appropriate unit (often task or task cluster), with predeclared stratification, stopping rules, and budget limits.

Do not randomize actions that violate hard constraints or introduce unacceptable side-effect risk. Safety overrides must be retained and reported.

### 13.7 Sample support and minimum evidence

Minimum support requirements should be defined per action family and task stratum based on power, calibration precision, and risk. There is no universal count that makes an estimator safe. Sparse strata should fall back to a conservative prior/rule only if that fallback is explicitly validated; otherwise abstain.

---

## 14. Out-of-distribution behavior and drift

### 14.1 OOD indicators

Potential OOD signals include:
- Feature values outside training support.
- New task family or tool environment.
- New architecture/model/provider version.
- Changed capability registry or migration protocol.
- Unseen state completeness patterns.
- Changed task acceptance rubric.
- Material change in cost schedule or provider behavior.

An OOD score is evidence about support, not a probability that the action will fail.

### 14.2 OOD action

When a candidate is OOD:
1. Mark the estimate as unsupported or extrapolated.
2. Prevent it from being ranked under a policy mode that requires calibrated support.
3. Permit only a preapproved conservative fallback if its own requirements are met.
4. Otherwise choose an information action or abstain.
5. Record the OOD reason and policy response.

### 14.3 Drift monitoring

Track feature drift, outcome drift, calibration drift, cost prediction drift, transition failure drift, and changes in action selection distribution. A drift alert triggers investigation or a declared degraded mode; it does not automatically retrain or silently change policy thresholds.

### 14.4 Version compatibility

Changes to feature schema, task rubric, architecture adapter, model/provider, estimator, calibration transform, or cost schedule must be versioned. Predictions from incompatible versions must not be pooled without a documented mapping and sensitivity analysis.

---

## 15. Decision ranking algorithm — normative sequence

This section specifies a conservative conceptual algorithm. It is not implementation code.

### 15.1 Inputs

- Validated Phase 78Q decision input envelope.
- Candidate action set with complete action identities.
- Versioned capability and feasibility evidence.
- Estimator and calibration artifacts.
- Risk-mode and utility configuration.
- Hysteresis, cooldown, and decision-margin configuration.
- Independent safety gate interface.

### 15.2 Sequence

1. **Seal input:** Bind the decision to one immutable snapshot, feature schema, and decision timestamp.
2. **Validate freshness:** Recheck the decision-time validity rules; reject a stale or superseded snapshot.
3. **Generate candidates:** Enumerate actions allowed by the task and current architecture.
4. **Canonicalize candidates:** Ensure each candidate has a complete versioned identity.
5. **Check feasibility:** Apply hard capability, resource, state, deadline, and side-effect constraints.
6. **Check feature eligibility:** Confirm each estimator's required features are eligible for the declared purpose.
7. **Estimate outcomes:** Obtain action-specific predictive distributions and support metadata.
8. **Check calibration/OOD:** Mark unsupported or uncalibrated predictions; do not treat them as ordinary candidates.
9. **Propagate uncertainty:** Calculate utility/risk summaries from joint outcome estimates or declared conservative approximations.
10. **Apply policy preferences:** Apply the predeclared risk mode and asymmetric-loss configuration.
11. **Apply switching controls:** Evaluate minimum improvement margin, hysteresis, cooldown, and churn constraints.
12. **Consider information actions:** Estimate whether refresh/wait/review is worthwhile and feasible.
13. **Rank eligible candidates:** Produce ordered candidates with transparent score components and uncertainty.
14. **Apply abstention rule:** Abstain if evidence, risk, or decision-margin criteria require it.
15. **Emit proposal:** Bind proposal to snapshot, candidate identity, estimator, calibration, and policy versions.
16. **Independent safety gate:** Authorize, reject, or constrain the proposed action.
17. **Dispatch:** Only an authorized proposal can be executed by the appropriate controller.
18. **Reconcile:** Compare predicted with observed outcomes and record residuals without rewriting the original decision input.

### 15.3 Deterministic tie-breaking

When two candidates are indistinguishable within the declared decision margin, do not manufacture a precise ordering from insignificant score differences. Apply a predeclared tie-break rule, such as:
- Prefer incumbent Continue when it remains feasible and safe.
- Prefer lower transition overhead when expected task utility is equivalent within tolerance.
- Prefer a bounded information action when it can resolve the ambiguity within deadline.
- Otherwise abstain or request review.

The tie-break rule must not override hard constraints.

### 15.4 Failure behavior

If no candidate is feasible, return a typed no-feasible-action result and invoke the separately specified safe-stop/escalation behavior. Do not rank infeasible actions.

If all candidates are feasible but unsupported, return insufficient-evidence and abstain or use a validated conservative fallback. Do not select the candidate with the largest uncalibrated point estimate.

---

## 16. Decision-level trace and audit provenance

A decision must be reconstructable without relying on mutable runtime state or post hoc narrative.

### 16.1 Required decision record

Capture:
- Decision ID, task ID, execution ID, segment ID, and event sequence.
- Snapshot ID/digest and decision timestamp.
- Feature schema and eligible feature manifest.
- Missing, stale, conflicted, estimated, and prohibited feature report.
- Candidate action identities and canonical configuration digests.
- Feasibility outcomes and reason codes.
- Estimator version and request/response digests.
- Calibration artifact/version and support metadata.
- Predicted outcome distributions and intervals.
- Utility definition, weights, risk mode, and loss configuration.
- Ranking and tie-break result.
- Hysteresis/cooldown state.
- Abstention/VOI calculations, if used.
- Policy version and random seed/draw identifiers where applicable.
- Safety gate request and decision.
- Transition manager outcome and ownership epoch, where applicable.
- Actual realized outcomes and cost reconciliation, stored as later events.

### 16.2 Proposal vs authorization vs execution

These are three different events:
- **Proposal:** Policy's preferred candidate.
- **Authorization:** Independent safety gate's decision.
- **Execution:** Transition or action controller's observed result.

A rejected proposal must remain in the trace. A dispatched action must not be described as successful merely because the policy selected it.

### 16.3 Prediction immutability

Original predictions and input snapshots must remain immutable. Calibration updates or later outcome observations create new records linked to the original decision; they do not overwrite what the policy knew at decision time.

### 16.4 Privacy and leakage

Trace only the minimum task information needed for audit. Sensitive task content should be redacted or represented by controlled references and digests. Post-decision outcomes must be stored in a separate outcome namespace so they cannot accidentally enter decision-time feature construction.

---

## 17. Evaluation metrics and analysis

The evaluation must assess both the estimator and the policy. Better calibration does not automatically mean better task outcomes; a good policy may also use simple estimates effectively.

### 17.1 Estimator metrics

| Dimension | Metrics |
|---|---|
| Binary reliability | Brier score, log loss, calibration intercept/slope, reliability diagram |
| Probability uncertainty | Predictive interval coverage, interval width, proper scoring rules |
| Cost | MAE, RMSE, quantile loss, budget-exceedance calibration, underprediction tail |
| Latency | MAE, quantile loss, deadline-exceedance calibration |
| Quality | Rubric-specific error, rank correlation where appropriate, human agreement |
| Transition | Migration success calibration, integrity failures, transition latency/cost prediction error |
| OOD | Detection coverage, false alarm rate, unsupported-action rate |
| Confidence | Coverage conditional on support and task strata |

### 17.2 Policy metrics

- End-to-end task success within horizon.
- Quality under fixed acceptance rubric.
- Whole-task and incremental cost.
- Deadline success and latency.
- Transition frequency and transition cost.
- Recovery frequency and recovery outcome.
- Wrong-switch and unnecessary-switch rate, using a defensible counterfactual or adjudication protocol.
- Missed beneficial-switch opportunities, with clear limits on counterfactual identification.
- Abstention rate, human review burden, and post-review outcome.
- Budget/deadline violation rate.
- Side-effect duplication and integrity incident rate.
- Calibration-aware decision regret, where the reference action value is estimable.
- Policy stability and switching churn.

### 17.3 Regret

For a known or estimable reference value (V^*(S_t)), decision regret is:

[
Regret_t = V^*(S_t)-V(a_tmid S_t)
]

In real deployments, (V^*(S_t)) is generally not observed. Regret must therefore be labeled estimated or simulation-derived and accompanied by assumptions. It must not be presented as ground truth when counterfactual outcomes are unavailable.

### 17.4 Primary RAS policy comparison

Retain Phase 78J's policy comparison:
- P0 Fixed Single-Agent.
- P1 Fixed Parallel.
- P2 Fixed Hierarchical.
- P3 Fixed Specialized.
- P4 Task-Start Architecture Selector.
- P5 Rule-Based Runtime RAS.
- P6 Learned Runtime RAS.
- P7 Uncertainty-Aware Runtime RAS.

The primary policy contrast remains P7 vs P4. P4 selects at task start; P7 can adapt to validated runtime evidence. This phase supplies decision-evaluation methods for P5–P7 but does not change the primary contrast.

The evaluation should also report P7 against fixed baselines to expose whether adaptive complexity is justified. The P7 vs P4 comparison must use matched task populations, budgets, acceptance criteria, and declared policy versions.

### 17.5 Keep the C1/C2 and recovery studies separate

The fixed A/B/C/D C1-to-C2 intervention must retain its own estimand and treatment definitions. It is not a policy baseline called P1 or P7.

The partial-execution recovery study must retain its four recovery conditions and side-effect factor. Its results may inform risk taxonomies and recovery action evidence, but do not replace the primary RAS evaluation.

### 17.6 Statistical analysis

Use task-level or task-cluster-level resampling to respect repeated attempts and correlated outcomes. Report effect sizes and uncertainty intervals, not only p-values. Predefine primary metrics, multiplicity handling, exclusions, stopping rules, and subgroup analyses in the protocol.

Calibration comparisons should use paired predictions on the same held-out examples where possible. Policy comparisons should preserve paired task assignments or randomization structure. Avoid pooling different task families without reporting heterogeneity.

---

## 18. Ablations and sensitivity analyses

Planned analyses should isolate the contribution of decision-evaluation components:

1. Point-estimate ranking vs uncertainty-aware ranking.
2. Mean utility vs lower-bound or tail-risk policy.
3. Calibrated vs uncalibrated estimator.
4. Joint outcome model vs independent marginal approximation.
5. OOD gating enabled vs disabled in offline analysis only.
6. Hysteresis and cooldown enabled vs disabled.
7. VOI-enabled refresh/wait vs direct action ranking.
8. Asymmetric loss terms included vs omitted.
9. Cost accounting with and without explicit transition components.
10. Abstention threshold sensitivity.
11. Calibration method sensitivity and binning choices.
12. Feature-quality and monitor-health degradation.

Ablations that would disable hard safety checks or authorize unsafe transitions are not deployment experiments. They may be evaluated in a simulator or retrospective analysis with no external side effects, and must be labeled accordingly.

---

## 19. Implementation boundary and proposed additive modules

This section is a proposed layout, not a claim that these modules exist.

Potential additive package:

```text
src/ras/
  evaluation/
    __init__.py
    action_value.py
    outcome_schema.py
    predictive_distribution.py
    uncertainty.py
    calibration.py
    cost_model.py
    utility.py
    risk.py
    value_of_information.py
    ranking.py
    abstention.py
    support.py
    trace.py
    protocols.py

tests/ras/
  evaluation/
    test_action_value_contract.py
    test_outcome_horizons.py
    test_cost_accounting.py
    test_calibration_metrics.py
    test_uncertainty_propagation.py
    test_risk_sensitive_ranking.py
    test_ood_and_support_gating.py
    test_value_of_information.py
    test_hysteresis_and_churn.py
    test_decision_trace.py
```

Actual repository structure must be inspected before implementation. Existing modules should be reused only through stable, compatible interfaces; no speculative file should be created during this design-only phase.

### 19.1 Dependency direction

- Evaluation consumes validated decision inputs from the Phase 78Q contract.
- Evaluation consumes capability and feasibility evidence but does not own capability registration.
- Evaluation produces proposals and trace records for the policy/orchestrator.
- Evaluation does not import provider-specific executors.
- Evaluation does not own architecture lifecycle, migration, checkpoint persistence, budget reservation, or safety authorization.
- Outcome reconciliation consumes later execution events and must not mutate sealed decision inputs.

### 19.2 Provider neutrality

The evaluation layer must remain provider-agnostic. Model/provider-specific metadata may appear as typed candidate attributes or adapter evidence, but no OpenAI-specific executor or aggregator should be modified to implement this design.

### 19.3 Existing systems remain protected

Do not:
- Rewrite or repurpose the existing C1 executor.
- Modify the OpenAI-specific executor or aggregator.
- Change the frozen OpenAI pilot configuration.
- Turn the fixed `FourConditionRunner` into an adaptive orchestrator.
- Change the A/B/C/D treatment definitions.
- Change the supporting recovery study's frozen conditions.
- Rewrite checkpoint, persistence, or budget implementations as part of this phase.
- Delete, overwrite, or normalize untracked files.
- Run tests, pilots, provider calls, or experiments without explicit approval.

---

## 20. Planned verification and test design

No tests are run in this phase. The following are future acceptance tests.

### 20.1 Contract and identity tests

- Every action candidate has a complete canonical identity.
- Outcome horizons and acceptance rubric versions are explicit.
- Estimator output includes units, uncertainty semantics, support, and version.
- Candidate predictions are bound to the exact decision snapshot digest.
- Post-decision outcome fields cannot enter the decision input.

### 20.2 Feasibility and safety separation tests

- An infeasible candidate is excluded before ranking.
- An unknown hard constraint cannot be offset by high predicted utility.
- A policy proposal cannot authorize itself.
- A safety rejection prevents dispatch.
- A high score cannot bypass target capability or state-integrity requirements.

### 20.3 Calibration tests

- Brier and log-loss calculations match known examples.
- Probability clipping is deterministic and separately logged.
- Reliability-bin boundaries are deterministic.
- ECE reports binning configuration and is not treated as sole acceptance criterion.
- Cost and latency quantile metrics use correct quantile-loss definitions.
- Calibration artifacts are not fitted on confirmatory outcomes.

### 20.4 Uncertainty and ranking tests

- Point estimates with different uncertainty produce different risk-adjusted ranks where expected.
- Correlated outcomes are not silently treated as independent.
- OOD and low-support actions are marked unsupported.
- A high uncalibrated score cannot defeat a supported conservative action by default.
- Robust and CVaR modes are deterministic for fixed inputs/seeds.
- Tie-breaking is stable and policy-versioned.

### 20.5 Cost-accounting tests

- Incurred cost is not charged again as future incremental cost.
- Reservations are distinct from realized consumption.
- Transition cost is included once.
- Duplicate accounting events are idempotent.
- Unattributed cost remains visible.
- Shared coordination cost is not duplicated across workers.

### 20.6 Information and abstention tests

- A stale observation can trigger refresh/wait rather than a speculative switch.
- Wait has a bounded timeout and deadline-aware termination.
- VOI includes the information action's cost and latency.
- Abstention has a typed reason and measurable outcome.
- No-feasible-action and insufficient-evidence are distinct results.

### 20.7 Stability and trace tests

- Hysteresis prevents marginal oscillation.
- Cooldown cannot block declared emergency/safety behavior.
- Duplicate decision events do not dispatch duplicate actions.
- Proposal, authorization, dispatch, and completion remain distinct trace events.
- Original prediction records remain immutable after outcome reconciliation.

### 20.8 Evaluation tests

- Primary policy comparison uses the Phase 78J policy definitions.
- P7 vs P4 is not conflated with the fixed A/B/C/D experiment.
- Recovery outcomes remain in the separate recovery study.
- Task-level resampling respects repeated task attempts.
- Counterfactual regret is labeled estimated when the reference action value is not observed.

---

## 21. Open decisions before implementation

The following decisions require explicit resolution before the estimator or policy is implemented:

1. Which task families and acceptance rubrics are in the first RAS evaluation population?
2. What is the canonical task-level horizon and deadline semantics?
3. Which outcome dimensions are primary, secondary, or diagnostic?
4. Is the initial utility constrained multi-objective, scalar, or both for reporting and ranking?
5. Which cost dimensions have reliable provider/tool accounting?
6. Which transition-cost components can be measured versus estimated?
7. What minimum evidence support is required per action/task stratum?
8. Which calibration methods are justified by available sample sizes?
9. What OOD detector and fallback policy are acceptable?
10. Which risk mode is appropriate for each task class and consequence level?
11. What decision margin, hysteresis, cooldown, and emergency exceptions are appropriate?
12. Which information-gathering actions are actually available and safe?
13. How will human review outcomes be captured without contaminating automated-policy evaluation?
14. Which randomized validation design is ethically and operationally acceptable?
15. What constitutes an adequate calibration and safety evidence threshold before shadow-mode or live use?

These are not resolved by selecting arbitrary numeric thresholds in code. They require evidence, explicit policy ownership, and versioned decisions.

---

## 22. Evidence-gated implementation sequence

Recommended sequence:

1. **Schema-only design:** Finalize typed outcome, estimator response, uncertainty, and decision trace contracts.
2. **Deterministic accounting:** Specify and test event identity, reservation, incremental-cost, and transition-cost reconciliation using synthetic fixtures.
3. **Offline metric library:** Implement calibration and prediction-error metrics without connecting to live orchestration.
4. **Baseline estimators:** Establish simple empirical and deterministic cost baselines with support reporting.
5. **Calibration pipeline:** Create task-level splits and frozen calibration artifacts.
6. **Uncertainty propagation:** Validate predictive intervals and joint-outcome treatment on held-out data.
7. **Offline ranking:** Evaluate ranking and abstention against historical/synthetic traces without dispatch.
8. **Shadow-mode evaluation:** Only after separate approval, produce proposals without execution and compare them with outcomes.
9. **Controlled validation:** Only after protocol, safety, budget, and experiment authorization, compare approved actions.
10. **Live runtime integration:** Only after transition, ownership, migration, and independent safety evidence is accepted.

No step authorizes the next automatically. Each requires a documented gate and explicit approval.

---

## 23. Acceptance criteria for this design phase

Phase 78R is complete as a design artifact when it clearly specifies:

- Action-specific outcome estimands and comparable horizons.
- Separate success, quality, cost, latency, deadline, side-effect, and transition outcomes.
- Incremental versus whole-task cost accounting.
- Calibration methods and their limitations.
- Uncertainty categories and propagation.
- Risk-sensitive ranking without weakening hard constraints.
- Asymmetric loss and transition churn.
- Value-of-information, refresh, wait, and abstention behavior.
- OOD and insufficient-support handling.
- Policy decision ordering and deterministic tie-breaking.
- Decision trace provenance and outcome immutability.
- Metrics and statistical analysis aligned with Phase 78J.
- Distinct boundaries for the RAS, C1/C2, and recovery studies.
- Additive implementation plan and protected repository boundaries.
- Explicit open decisions and evidence gates.

---

## 24. Final research position and next phase

This phase makes the action-value layer scientifically and operationally auditable: a candidate action is evaluated against a defined future outcome, a common horizon, explicit resource boundaries, calibrated evidence, and uncertainty-aware risk preferences. It also prevents three dangerous category errors: treating utility as feasibility, treating a policy proposal as safety authorization, and treating a predicted outcome as an observed result.

The next design dependency is **Phase 78S — RAS Policy Decision Rules, Threshold Governance, and Shadow-Mode Decision Audit Design**. It should translate the estimator outputs and ranking semantics defined here into versioned policy rules, decision thresholds, shadow-mode comparisons, override governance, and decision audit procedures, while retaining the independent safety gate and transition manager.

**Phase status:** Design specification only. No source code was changed, no tests were run, and no pilot, provider call, or experiment was executed.
