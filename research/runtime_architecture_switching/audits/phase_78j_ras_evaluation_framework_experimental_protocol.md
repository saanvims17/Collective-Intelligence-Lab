# Phase 78J — RAS Evaluation Framework, Experimental Protocol, Baselines, and Statistical Analysis Plan

**Status:** Research and evaluation specification; no experiment authorized  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Depends on:** Phases 78A–78I

## 1. Purpose and central research question

This phase defines how the Runtime Architecture Switching (RAS) research program should be evaluated empirically. It translates the system design into falsifiable hypotheses, estimands, comparison conditions, benchmark requirements, outcome metrics, statistical procedures, ablations, and reproducibility controls.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

The evaluation must distinguish three propositions:

1. **Mechanism correctness:** the system can execute decisions and transitions while preserving state, ownership, safety, and accounting invariants.
2. **Policy effectiveness:** runtime adaptation makes better decisions than fixed or task-start-only alternatives.
3. **Practical value:** any reliability or quality improvement justifies its additional computation, latency, coordination, and operational complexity.

Evidence for one proposition does not establish the others. In particular, a successful transition test does not prove adaptive-policy benefit, and a favorable benchmark result does not prove safe transition semantics.

### 1.1 Scope

This specification covers:
- confirmatory research questions and hypotheses;
- treatment conditions and baselines;
- benchmark and task sampling;
- experimental units, pairing, randomization, and repetitions;
- primary and secondary estimands;
- outcome, cost, latency, safety, and switching metrics;
- statistical analysis and uncertainty reporting;
- power and sample-size planning;
- ablation, robustness, and generalization studies;
- leakage prevention, reproducibility, and threats to validity;
- staged authorization gates for experiments.

### 1.2 Explicit non-goals

This phase does not:
- execute any benchmark or experiment;
- change source code or existing experiment configuration;
- select numerical thresholds without pilot evidence;
- assert that RAS is superior;
- merge the C1/C2 causal study with the adaptive RAS policy study;
- replace the supporting partial-execution recovery investigation;
- establish literature novelty.

All numerical sample sizes, thresholds, and acceptance criteria not grounded in existing validated evidence remain to be determined through a documented pilot and preregistration.

## 2. Research questions and hypotheses

### 2.1 Primary research question

**RQ1 — Adaptive runtime value:** Does a runtime-adaptive architecture policy improve task success or quality relative to a strong task-start-only architecture selector under matched task, information, and resource conditions?

### 2.2 Secondary research questions

**RQ2 — Cost effectiveness:** Does runtime adaptation improve task success per unit of realized computational cost, or reduce cost while preserving non-inferior task quality?

**RQ3 — Switching value:** Under what observed execution conditions does architecture switching improve outcomes enough to justify migration, coordination, and abandoned-work costs?

**RQ4 — Decision quality:** Are runtime action choices better calibrated and more effective than fixed rules or value-based policies that do not explicitly account for uncertainty?

**RQ5 — Transition reliability:** Can the transition mechanism preserve task state, ownership, external-effect semantics, and execution continuity under realistic failures?

**RQ6 — Generalization:** Do adaptive-policy benefits persist across held-out task families, architecture pairs, difficulty levels, and execution perturbations?

**RQ7 — Operational overhead:** How much latency, computation, monitoring overhead, and failure surface does the adaptive control loop add?

### 2.3 Confirmatory hypotheses

The confirmatory hypotheses should be declared before the confirmatory evaluation dataset and outcomes are examined.

- **H1 — Reliability benefit:** The runtime-adaptive policy has a higher task success probability than the task-start-only selector on the prespecified target task distribution.
- **H2 — Cost effectiveness:** The runtime-adaptive policy has a better prespecified cost-effectiveness outcome than the task-start-only selector, subject to a non-inferiority constraint on task quality.
- **H3 — Conditional switching benefit:** When a prespecified runtime trigger indicates material degradation or an actionable capability mismatch, an authorized switch has positive expected incremental utility relative to continuing the current architecture.
- **H4 — Transition correctness:** The transition subsystem preserves the declared ownership, integrity, and side-effect invariants within the tested failure model.
- **H5 — Uncertainty-aware decision quality:** An uncertainty-aware policy improves decision quality or reduces harmful switching compared with an otherwise matched policy without uncertainty-aware decision handling.

H4 is a mechanism-correctness hypothesis and should not be conflated with task-level policy effectiveness. H3 requires careful causal identification: observational comparisons between switched and non-switched tasks are confounded because switching is triggered by execution conditions. A causal claim requires randomized intervention at eligible decision points or another defensible identification design.

### 2.4 Null and alternative hypotheses

For a binary success outcome, define the task-level success probability under policy p as:

\[
\theta_p = P(Y=1 \mid p,\mathcal D)
\]

where \(\mathcal D\) is the prespecified target task distribution.

For the primary comparison between runtime-adaptive policy R and task-start selector B:

\[
H_{0}: \theta_R-\theta_B \leq 0
\]

\[
H_{1}: \theta_R-\theta_B > 0
\]

A one-sided superiority test is appropriate only if the direction and analysis were preregistered and a two-sided interval is also reported. Otherwise, use a two-sided test and report the direction and uncertainty.

For cost effectiveness, define the chosen primary cost-effectiveness estimand before data collection. Do not select whichever cost metric looks most favorable after observing results.

## 3. Evaluation layers and claims

### 3.1 Layer A — Contract and transition correctness

Purpose: establish that lifecycle and transition mechanisms meet their declared invariants.

Evaluate:
- state and schema validation;
- snapshot consistency;
- ownership fencing and monotonic epochs;
- source quiescence and target staging;
- migration-package integrity and semantic validation;
- idempotency and duplicate request handling;
- ambiguous commit reconciliation;
- cancellation and timeout behavior;
- external-effect reconciliation;
- durable restart and recovery;
- trace completeness and resource accounting.

Primary evidence is contract testing, deterministic state-machine testing, property-based testing, and controlled failure injection. These results support bounded engineering claims, not general task-quality superiority.

### 3.2 Layer B — Control-loop reliability

Purpose: establish that the integrated orchestrator makes and dispatches decisions reliably.

Evaluate:
- event ordering and deduplication;
- state snapshot freshness;
- decision/action version matching;
- bounded policy and estimator execution;
- safety-gate enforcement;
- no conflicting state-changing actions;
- restart and reconciliation;
- budget and deadline enforcement;
- monitor degradation behavior;
- trace and accounting completeness.

Report failure rates with denominators and confidence intervals. A test suite passing is evidence only for the tested scenarios and coverage.

### 3.3 Layer C — Adaptive-policy effectiveness

Purpose: test whether runtime adaptation improves task-level outcomes relative to strong alternatives.

Evaluate:
- task success and accepted quality;
- total realized cost;
- latency;
- cost per successful task;
- switching and recovery outcomes;
- unnecessary or harmful switches;
- abstention and escalation;
- safety and operational failures;
- performance by task family and difficulty.

Only Layer C directly addresses the primary adaptive-policy effectiveness claim.

## 4. Experimental conditions and baselines

### 4.1 Policy-level comparison

The principal policy experiment should compare the following conditions, subject to actual architecture availability and feasibility.

| ID | Condition | Decision behavior | Role |
|---|---|---|---|
| B0 | Fixed Single-Agent | Uses one fixed single-agent architecture throughout | Simple fixed baseline |
| B1 | Fixed Parallel | Uses a fixed parallel multi-agent architecture | Coordination baseline |
| B2 | Fixed Hierarchical | Uses a fixed hierarchical architecture | Decomposition baseline |
| B3 | Fixed Specialized | Uses a fixed specialized-agent architecture | Role-specialization baseline |
| B4 | Task-Start Selector | Selects an architecture before execution and does not adapt at runtime | Primary comparator |
| B5 | Rule-Based Runtime RAS | Applies prespecified runtime triggers and deterministic action rules | Transparent adaptive baseline |
| B6 | Value-Based Runtime RAS | Selects among feasible actions using estimated incremental utility | Decision-quality baseline |
| B7 | Uncertainty-Aware Runtime RAS | Uses value estimates with explicit uncertainty handling and abstention | Candidate primary adaptive policy |

The exact set of fixed architectures depends on which candidates are implemented and supported for the benchmark. Do not include a nominal baseline that cannot execute the same task distribution or does not satisfy the same task constraints.

### 4.2 Primary comparison

The primary confirmatory comparison is:

**B7 — Uncertainty-Aware Runtime RAS versus B4 — Task-Start Selector.**

This isolates the value of runtime adaptation over a strong initial architecture selection strategy, provided both arms receive equivalent task information and use the same architecture capability catalog.

B4 must be a genuinely competent selector, not an intentionally weak baseline. It may use task requirements and pre-execution metadata, but it must not receive future runtime observations unavailable at task start.

### 4.3 Secondary comparisons

- B7 versus B5: contribution of value estimation and uncertainty handling over deterministic rules.
- B7 versus B6: contribution of explicit uncertainty-aware decision handling.
- B7 versus fixed architecture baselines: comparison with non-adaptive execution strategies.
- B6 versus B4: value of runtime adaptation without the full uncertainty-aware policy.
- B5 versus B4: value of a transparent rule-based runtime policy.

These comparisons should be prespecified and multiplicity-controlled or explicitly labeled exploratory.

### 4.4 Baseline fairness

All conditions must use:
- identical task instances or a defensible matched assignment;
- the same acceptance criteria and evaluation rubric;
- equivalent permitted input information;
- equivalent external tools and data access;
- comparable provider/model availability where possible;
- common hard safety constraints;
- prespecified budget and deadline rules;
- the same terminal evaluation process.

Equal maximum budgets do not imply equal realized computation. Report actual cost, calls, tokens, latency, retries, coordination, monitoring, and migration overhead.

### 4.5 Keep the four-condition causal study separate

The existing C1/C2 four-condition study remains a distinct causal experiment:

| Arm | Definition |
|---|---|
| A — Continue | Original C1 executor continues its existing response chain |
| B — Restart | Fresh C1 starts from the original task and fixed evidence |
| C — Resume | Fresh C1 resumes from a common immutable checkpoint |
| D — Switch | Three independent agents receive the checkpoint; a centralized aggregator combines outputs |

Its primary contrast remains D versus C under the frozen treatment definition. A and B remain secondary operational baselines.

This is not the adaptive RAS policy experiment. It does not test task-start selection versus runtime adaptation, and it must not be relabeled as evidence for the entire RAS orchestrator.

The recovery study also remains separate, retaining its own Continue, Rollback, Fresh Single-Agent Recovery, and Multi-Agent Architecture-Switch Recovery conditions and side-effect policy factor.

## 5. Benchmark and task sampling

### 5.1 Target task distribution

Define the intended deployment/task population before choosing benchmark tasks. The benchmark should represent task characteristics that plausibly influence architecture choice and runtime adaptation.

Candidate task dimensions:
- task family and domain;
- decomposition structure;
- number and dependency depth of subtasks;
- ambiguity and underspecification;
- evidence volume and context length;
- tool-use requirements;
- need for independent verification;
- sequential versus parallelizable work;
- expected interaction length;
- error detectability;
- state portability;
- external-effect risk;
- deadline and resource constraints.

A benchmark consisting only of tasks that are naturally parallelizable would bias the study toward multi-agent systems. A benchmark consisting only of short self-contained tasks would under-test runtime switching. The task mix must represent the stated target population and include cases where switching is unnecessary or harmful.

### 5.2 Task strata

Prespecify strata such as:

1. Low versus high decomposition potential.
2. Low versus high evidence/context burden.
3. Tool-free versus tool-dependent tasks.
4. Low versus high ambiguity.
5. Low versus high verification requirements.
6. Low versus high state portability.
7. Low versus high external-effect risk.
8. Easy, moderate, and difficult task levels based on independently defined criteria.

Strata must be defined without looking at policy outcomes. Avoid deriving difficulty labels from the success or failure of the tested policies.

### 5.3 Task inclusion and exclusion

Define inclusion criteria before sampling. Each task should have:
- an immutable task identifier;
- source and licensing/provenance record;
- task family and stratum labels;
- input snapshot or reproducible input reference;
- acceptance criteria;
- evaluation rubric;
- allowed tools and evidence;
- safety classification;
- benchmark version.

Exclusions must be recorded with reasons. Do not silently remove tasks because a particular architecture performs poorly.

### 5.4 Held-out evaluation

Split tasks by source, template, entity, or task-family grouping where needed to avoid near-duplicate leakage.

Use at least:
- development tasks for implementation and debugging;
- validation tasks for policy and estimator selection;
- held-out confirmatory tasks for final evaluation.

Where repeated stochastic runs are used, all repetitions of the same underlying task must remain in the same split. A random row-level split is insufficient when related tasks share templates or content.

### 5.5 Benchmark versioning

Freeze:
- task IDs and task content;
- acceptance criteria and rubric;
- task-family labels;
- split assignments;
- tool/data snapshots;
- benchmark adapter versions;
- evaluator version.

Any post-freeze modification creates a new benchmark version and must be documented. Results from materially different benchmark versions must not be pooled without justification.

## 6. Experimental unit, assignment, and repetitions

### 6.1 Experimental unit

The default experimental unit is one task execution under one assigned policy condition, with the underlying task instance as the pairing/blocking unit when the same task is evaluated under multiple conditions.

Do not treat multiple model calls, agents, branches, subtasks, or trace events from one task execution as independent task-level observations.

### 6.2 Paired design

Where feasible, run each policy condition on the same task instances using matched input snapshots and evaluation criteria. This reduces variation due to task difficulty.

Pairing does not eliminate stochastic execution variation. Repeated independent runs may be required for stochastic policies or providers.

### 6.3 Randomization

Randomize:
- condition execution order within task blocks;
- run order across time windows;
- provider/model ordering where applicable;
- task order within benchmark strata.

Randomization should reduce temporal confounding from service load, provider changes, rate limits, and infrastructure drift.

Record the randomization seed, assignment manifest, run order, and any deviations.

### 6.4 Repetitions

Choose repetitions based on:
- baseline success rate and variance;
- minimum practically meaningful effect;
- within-task correlation;
- stochasticity of model/provider execution;
- expected missing/censored runs;
- planned subgroup and interaction analyses.

A single run per task-condition is generally insufficient to characterize stochastic variability. However, repeated runs on the same task are not equivalent to independent new tasks. Analysis must model task clustering or use task-level aggregation consistent with the estimand.

### 6.5 Run failures and exclusions

Distinguish:
- task failure caused by the system;
- provider/infrastructure outage;
- evaluator failure;
- invalid task data;
- budget/deadline termination;
- safety abstention;
- incomplete or censored execution.

Do not automatically exclude infrastructure failures. If outages are part of the intended deployment environment, they are outcomes. If an external incident invalidates a run, apply a prespecified exclusion rule and report sensitivity analyses.

## 7. Outcomes and metrics

### 7.1 Primary outcome

Select one primary task-level outcome before confirmatory evaluation.

Candidate primary outcome:

**Verified task success:** a binary indicator that the execution satisfies all mandatory acceptance criteria under the frozen evaluation protocol.

Define success precisely:
- all mandatory requirements are satisfied;
- evidence supports the result;
- no disqualifying safety or integrity violation occurred;
- evaluator adjudication follows a frozen rubric.

If partial quality is important, collect a separate quality score. Do not silently redefine success based on a favorable quality threshold after results are seen.

### 7.2 Quality outcomes

Potential secondary outcomes:
- rubric-based quality score;
- completeness;
- factual correctness;
- evidence support;
- instruction compliance;
- consistency;
- artifact validity;
- human acceptance where relevant.

Use blinded evaluation where possible. Evaluators should not know the policy condition or whether a switch occurred when that information is not needed to score the artifact.

For subjective scoring:
- publish rubric dimensions and anchors;
- use multiple independent raters where feasible;
- assess inter-rater reliability;
- adjudicate disagreements under a prespecified procedure;
- report raw and adjudicated scores.

### 7.3 Cost outcomes

Measure total realized cost per logical task, including:
- model/provider charges;
- input and output tokens;
- repeated or abandoned work;
- agent/branch coordination;
- monitor and policy computation;
- candidate estimation;
- checkpointing and serialization;
- migration and target initialization;
- recovery and retries;
- tool/API usage;
- storage and network costs where material.

Use actual billing or usage records where available. If cost is estimated from tokens or proxy rates, label it estimated and report the conversion assumptions.

Keep distinct:
- reserved budget;
- estimated cost;
- metered usage;
- billed cost;
- unpriced overhead.

Do not double-count cumulative usage and incremental deltas.

### 7.4 Latency outcomes

Report:
- end-to-end wall-clock latency;
- time to first useful result where meaningful;
- time to verified completion;
- decision-loop latency;
- transition duration;
- recovery duration;
- queue and provider wait time.

Use consistent clock boundaries. Report median and tail quantiles, not only means. Censored or timed-out executions must remain represented in latency and success analyses.

### 7.5 Switching outcomes

Measure:
- switch frequency per task;
- switch frequency per eligible decision;
- architecture transition success rate;
- time spent transitioning;
- migration bytes/state size where available;
- abandoned work and recomputation;
- beneficial switch rate;
- harmful switch rate;
- unnecessary switch rate;
- switch reversals;
- time to benefit after switch;
- switch decision precision/recall against a defensible oracle or adjudication protocol.

Definitions must be fixed:
- **Beneficial switch:** a switch whose outcome improves the prespecified counterfactual or randomized comparison outcome under a defined horizon.
- **Harmful switch:** a switch that worsens the relevant outcome or violates a prespecified operational constraint.
- **Unnecessary switch:** a switch where a prespecified no-switch comparator performs at least as well within a declared tolerance and without higher cost.

These labels cannot be assigned reliably from the switched execution alone. Use randomized eligible-decision interventions, controlled replay, or carefully qualified counterfactual estimation. Avoid treating the policy's own predicted value as ground truth.

### 7.6 Safety and reliability outcomes

Report:
- ownership invariant violations;
- invalid target activation attempts;
- state-integrity failures;
- duplicate external effects;
- unresolved external-effect states;
- unauthorized action dispatches;
- budget/deadline violations;
- failed or ambiguous transitions;
- cancellation/reconciliation failures;
- trace incompleteness;
- human escalation rate.

For rare events, report exact counts and confidence intervals. Zero observed violations does not prove zero risk; provide the upper confidence bound and the number of relevant exposure opportunities.

### 7.7 Composite outcomes

Avoid creating an opaque single score that combines success, quality, cost, and safety with arbitrary weights.

If a utility score is needed for policy training or exploratory analysis:
- define components and units;
- justify weights independently;
- run sensitivity analysis;
- report every component separately;
- do not replace the primary outcome with the composite after observing results.

## 8. Primary estimands and cost-effectiveness

### 8.1 Primary task-success estimand

For the target task distribution, define:

\[
\Delta_{\mathrm{success}}
=
P(Y=1\mid R)-P(Y=1\mid B4)
\]

where R is the frozen runtime-adaptive policy and B4 is the task-start selector.

Estimate the absolute risk difference and report a confidence interval. Also report relative risk and odds ratio as supplementary effect measures, not substitutes for the absolute difference.

### 8.2 Quality estimand

For a prespecified quality measure Q:

\[
\Delta_Q=E[Q\mid R]-E[Q\mid B4]
\]

Specify the scale, direction, missing-data rule, and whether the estimand is marginal across tasks or conditional on task strata.

### 8.3 Cost estimand

For total realized cost C:

\[
\Delta_C=E[C\mid R]-E[C\mid B4]
\]

Report absolute and relative cost differences. Cost distributions may be skewed; use suitable robust summaries and uncertainty intervals.

### 8.4 Cost per successful task

A useful operational summary is:

\[
CPS_p=
\frac{\sum_i C_{ip}}{\sum_i Y_{ip}}
\]

where the denominator is the number of verified successful tasks under policy p.

This ratio is undefined if no task succeeds and can be unstable with small success counts. Report its uncertainty using a method appropriate to the paired/clustered design, and always report success probability and mean cost separately.

### 8.5 Joint quality-cost interpretation

Do not claim a cost-effectiveness improvement merely because one policy has lower average cost if it also has materially lower task quality.

Use a prespecified decision framework, for example:
- superiority in task success with cost not exceeding a declared margin;
- non-inferior task success with materially lower cost;
- improved success per cost under a declared utility/threshold analysis.

The non-inferiority margin must be justified before confirmatory evaluation. It must not be selected from observed results.

### 8.6 Conditional action estimands

For the value of a switch at an eligible decision point, define the decision-time state and eligibility rule before randomization.

Among eligible decision points, compare:
- authorized switch strategy;
- continue-current-architecture strategy;
- where necessary, safe abstention or recovery alternative.

Randomize at the decision point only if doing so is safe and operationally valid. Account for repeated decision points nested within tasks and interference between decisions within the same execution.

If randomization is not feasible, report conditional associations or model-based estimates with explicit assumptions; do not call them causal effects.

## 9. Statistical analysis plan

### 9.1 General principles

- Freeze the analysis plan before unblinding confirmatory outcomes.
- Analyze by assigned policy condition as the primary intention-to-treat-style comparison.
- Preserve task pairing and repeated-run clustering.
- Report effect sizes and uncertainty intervals, not p-values alone.
- Report all prespecified outcomes, including unfavorable results.
- Distinguish confirmatory, secondary, exploratory, and post hoc analyses.
- Publish denominators and missingness for every metric.

### 9.2 Binary task success

For paired task-level binary outcomes:
- use a paired analysis such as McNemar's test for a simple one-run-per-condition paired design;
- use a mixed-effects logistic model or an appropriate marginal model when repeated runs and task strata require modeling;
- consider cluster-robust uncertainty at the task level where supported by the design;
- report absolute risk difference and confidence interval.

Check whether the selected method matches the actual assignment and repetition structure. Do not apply an independent-samples test to paired observations.

### 9.3 Continuous quality outcomes

For paired continuous outcomes:
- report paired mean or median differences as appropriate;
- inspect distributions and ceiling/floor effects;
- use paired permutation or bootstrap intervals where justified;
- use mixed-effects models for repeated runs and nested task structure;
- report standardized effects only as supplementary measures.

Ordinal rubric scores may require ordinal regression or robust nonparametric summaries. Do not assume interval-scale properties without justification.

### 9.4 Cost and latency

Cost and latency are often right-skewed and may contain heavy tails or timeouts.

Report:
- arithmetic mean for aggregate resource accounting;
- median and quantiles for typical execution;
- paired differences or ratios;
- bootstrap confidence intervals clustered at the task level where appropriate;
- sensitivity analyses for extreme values and censored runs.

Log transformation may help model positive skew but changes interpretation. Zero costs and censored observations require explicit treatment.

### 9.5 Repeated runs and hierarchical structure

A task may have multiple repetitions, and each execution may contain segments, decisions, agents, and tool operations. These lower-level records are not independent task replicates.

Use a hierarchical analysis or task-level aggregation that reflects:
- task identity;
- run/repetition;
- policy condition;
- task stratum;
- relevant provider/time block.

Specify random effects and covariance assumptions before analysis. If the data do not support a complex model, prefer a transparent paired task-level analysis over an unstable model with many parameters.

### 9.6 Multiple comparisons

Prespecify:
- one primary comparison;
- one primary outcome;
- a limited set of confirmatory secondary comparisons.

Use a family-wise error control method such as Holm adjustment for a defined family of confirmatory tests. False-discovery-rate control may be appropriate for broader exploratory analyses, but label those results exploratory.

Do not report only the best-performing policy among many unadjusted comparisons.

### 9.7 Subgroup and interaction analysis

Potential prespecified moderators:
- task decomposability;
- difficulty;
- tool dependence;
- evidence/context burden;
- uncertainty;
- architecture capability gap;
- migration compatibility;
- external-effect risk.

Test interactions directly. A statistically significant effect in one subgroup and a non-significant effect in another does not by itself establish that subgroup effects differ.

Avoid overinterpreting small subgroup samples. Report subgroup sample sizes and uncertainty intervals.

### 9.8 Calibration and decision quality

For predicted task success, action value, cost, and transition risk:
- use held-out calibration data;
- report calibration plots and reliability summaries;
- use Brier score or log loss for probabilistic predictions where appropriate;
- report interval coverage and width for predictive intervals;
- evaluate selective risk and coverage for abstaining policies;
- assess calibration by task family and difficulty.

Calibration is distinct from discrimination. A model can rank outcomes well while producing inaccurate probabilities.

### 9.9 Missing, censored, and invalid outcomes

Predefine handling for:
- provider outage;
- benchmark/evaluator outage;
- budget stop;
- deadline timeout;
- safety abstention;
- user/human escalation;
- incomplete artifact;
- corrupted trace;
- unknown operation outcome.

Do not code all missing outcomes as success or exclude them all. For the primary operational estimand, failures caused by the assigned policy or its resource use should ordinarily remain attributed to that policy. External invalidation rules must be explicit and accompanied by sensitivity analysis.

### 9.10 Statistical reporting

For every primary and secondary result report:
- condition sample sizes;
- task and run denominators;
- point estimate;
- confidence interval;
- exact p-value when a test is used;
- effect direction and units;
- analysis population;
- missingness and exclusions;
- adjustment method;
- model specification;
- deviations from preregistration.

Avoid binary language such as “proved” or “no effect” based only on a p-value threshold.

## 10. Power and sample-size planning

### 10.1 Inputs required

Before calculating sample size, specify:
- baseline task-success probability;
- minimum practically meaningful absolute difference;
- desired statistical power;
- type-I error rate;
- paired discordance rate or within-task correlation;
- number of task strata and planned interactions;
- repeated-run structure;
- expected invalid/censored fraction;
- multiplicity adjustment;
- intended analysis method.

These values must come from independent prior evidence, a separately labeled pilot, or a justified conservative assumption.

### 10.2 Paired binary design

For a paired binary comparison, sample-size planning should use the expected proportions of discordant pairs, not only the two marginal success rates. The number of tasks required depends strongly on how often the policies disagree on success.

A simple independent-proportion calculation is not an adequate substitute when the confirmatory design is paired.

### 10.3 Clustered and repeated execution

If several repetitions are collected per task, account for within-task correlation. Increasing repetitions on a small number of tasks may add less generalizable information than sampling additional independent tasks.

Power calculations should reflect the actual planned hierarchical structure. If analytic calculations are difficult, use simulation based on the proposed assignment and analysis model.

### 10.4 Practical significance

Define a minimum practically meaningful effect separately from statistical detectability. A very small improvement can become statistically significant with a large sample while having negligible deployment value.

Likewise, a meaningful estimated benefit with a wide interval may indicate insufficient evidence rather than proof of no benefit.

### 10.5 No invented sample size

This phase intentionally does not prescribe a fixed number of tasks or runs. A numerical target without baseline rates, discordance, effect threshold, and clustering assumptions would be arbitrary. Complete a documented power analysis before confirmatory data collection.

## 11. Ablation and sensitivity plan

### 11.1 Policy ablations

Subject to safety and implementation readiness:
- remove uncertainty-aware decision handling;
- remove action-value estimation;
- replace learned/value policy with transparent rules;
- remove hysteresis and cooldown;
- remove migration-cost estimation;
- remove explicit abstention;
- restrict runtime actions to Continue and Recover;
- disable one non-critical monitor at a time in a controlled test environment.

Each ablation should isolate one mechanism where possible. If multiple components change simultaneously, interpret the result as a treatment-package comparison.

### 11.2 Control-loop ablations

Compare:
- event-driven control only;
- periodic control only where safe and meaningful;
- hybrid event-driven plus bounded periodic reconciliation;
- alternative prespecified decision cadences;
- alternative event-coalescing windows.

Measure both policy outcomes and monitoring/orchestration overhead.

### 11.3 Architecture and migration sensitivity

Evaluate:
- architecture family pairs;
- migration package size;
- state portability;
- source quiescence behavior;
- target initialization cost;
- transition failure modes;
- varying coordination overhead.

Do not generalize from one architecture pair to all possible architecture transitions.

### 11.4 Robustness scenarios

Test controlled perturbations:
- delayed, duplicated, missing, and conflicting observations;
- provider/model latency and availability changes;
- tool failures;
- resource-price changes;
- context growth;
- uncertain progress estimates;
- coordination failures;
- checkpoint corruption;
- ambiguous external effects;
- cancellation during transition.

Separate realistic deployment stressors from adversarial or synthetic stress tests.

### 11.5 Sensitivity to cost assumptions

Where provider or infrastructure costs are estimated:
- report rate-card date and source;
- recompute results under plausible price changes;
- distinguish measured from imputed costs;
- report whether policy ranking changes under alternate assumptions.

## 12. Causal identification for runtime switching

### 12.1 Why naive switched-versus-not-switched comparisons fail

Switches occur because the runtime state has changed: the task may be harder, progress may have stalled, or the active architecture may be failing. These conditions also affect eventual success and cost.

Therefore, comparing all switched executions with all non-switched executions is confounded by indication. A worse outcome among switched tasks does not prove switching is harmful; a better outcome does not prove switching caused the improvement.

### 12.2 Randomized eligible-decision intervention

Where safe, define an eligibility rule using decision-time information, then randomize eligible decision points between:
- an authorized candidate switch strategy;
- continuing the current architecture;
- another prespecified safe action where scientifically necessary.

Use task-level or decision-point-level randomization depending on interference and operational constraints. If multiple decision points within one task are randomized, model dependence and treatment history.

Never randomize an action that violates hard safety constraints or lacks a valid transition mechanism.

### 12.3 Sequential decision effects

A runtime action changes future state and future eligibility. Standard single-decision estimates may not capture the value of an entire adaptive policy.

For whole-policy effectiveness, randomize or assign complete policy strategies at the task level. For local action value, use eligible-decision randomization with a prespecified horizon and outcome.

Do not conflate local switch efficacy with end-to-end policy effectiveness.

### 12.4 Off-policy and counterfactual estimates

If observational logs are used:
- define the behavior policy and action probabilities;
- check overlap/positivity;
- identify confounders available at decision time;
- use appropriate inverse-propensity, doubly robust, or sequential estimators only when assumptions are credible;
- report sensitivity to unmeasured confounding;
- do not extrapolate into unsupported action/state regions.

Offline policy evaluation is not a substitute for controlled evaluation when action propensities or outcome models are unreliable.

## 13. Leakage prevention and policy freezing

### 13.1 Information boundary

At decision time, the policy may use only information that would have been available to the deployed orchestrator at that time.

Prohibited online inputs include:
- terminal success labels;
- future execution events;
- future tool outputs;
- evaluator comments not yet available;
- future cost totals;
- post-run annotations;
- benchmark split labels that encode outcomes.

### 13.2 Dataset separation

Keep:
- training data for learned policy/estimators;
- validation data for model and threshold selection;
- confirmatory held-out tasks for final claims.

Where a policy is updated after inspecting confirmatory outcomes, the updated policy requires a new version and a new confirmatory evaluation set.

### 13.3 Freeze manifest

Before confirmatory evaluation, record:
- policy code and artifact hash;
- estimator versions and calibration data;
- architecture and provider versions;
- task benchmark and split hashes;
- prompt and configuration versions;
- tool/data snapshots;
- budget and deadline settings;
- safety profile;
- randomization seeds and run manifest;
- analysis plan and evaluator version.

Any deviation must be timestamped, justified, and classified as a protocol deviation.

## 14. Reproducibility and auditability

### 14.1 Run manifest

Each run should record:
- experiment and run IDs;
- task and split IDs;
- policy and configuration versions;
- architecture and provider/model identifiers;
- initial selection and runtime action history;
- input/evidence snapshot references;
- random seeds where supported;
- resource and budget limits;
- start/end times;
- evaluator and benchmark versions;
- termination and censoring reason.

### 14.2 Immutable artifacts

Retain:
- preregistration/protocol;
- task manifest and split assignments;
- policy and estimator artifacts;
- run-level event and decision traces;
- transition and ownership records;
- raw usage and cost records;
- evaluator outputs;
- analysis scripts and environment lockfiles;
- final aggregate tables and plots.

Protect sensitive task data and credentials. Reproducibility does not justify storing secrets or unnecessary private content.

### 14.3 Independent evaluation

Where feasible:
- blind evaluators to policy condition;
- separate implementation and scoring roles;
- freeze evaluation criteria;
- adjudicate disputed outcomes;
- retain audit trails for manual decisions.

### 14.4 Reporting negative results

Report:
- policies that do not improve outcomes;
- task strata where switching is harmful;
- cost and latency penalties;
- transition failures;
- monitor/policy calibration failures;
- unsupported domains;
- protocol deviations.

Do not select only successful examples or only favorable benchmark subsets.

## 15. Threats to validity

### 15.1 Construct validity

Task success, quality, uncertainty, progress, and cost may be imperfect proxies for real-world value. Mitigate through explicit definitions, independent rubrics, multiple metrics, and sensitivity analyses.

### 15.2 Internal validity

Provider drift, time-of-day load, task order, evaluator bias, unequal information, and inconsistent budgets may confound comparisons. Mitigate through randomization, pairing, blinding, run manifests, and controlled infrastructure where possible.

### 15.3 External validity

Results from a small set of task families, providers, models, or architecture pairs may not generalize. Report the tested domain precisely and replicate across independent task sources and execution environments.

### 15.4 Statistical conclusion validity

Small samples, repeated-run dependence, multiple comparisons, heavy-tailed cost, and post hoc subgroup analysis can produce misleading conclusions. Use power planning, appropriate hierarchical methods, multiplicity control, and complete reporting.

### 15.5 Implementation validity

A benchmark may test a simplified simulator or adapter rather than the deployed system. Distinguish simulation, controlled integration, and real-provider evidence. Document which safety and ownership guarantees are enforced by actual infrastructure versus mocked interfaces.

### 15.6 Researcher degrees of freedom

Flexible task exclusions, policy thresholds, utility weights, stopping rules, and metric selection can bias results. Preregister these choices and maintain a deviation log.

## 16. Staged experimental authorization gates

No experiment should begin merely because this protocol exists.

### Gate 0 — Specification and repository audit

Required:
- reconcile protocol with current branch and actual code;
- verify the exact experiment and policy artifacts;
- confirm protected components and untracked-file preservation;
- identify missing implementation and unsupported capabilities.

Output: repository-grounded readiness report.

### Gate 1 — Measurement and evaluator validation

Required:
- freeze task success and quality definitions;
- validate benchmark adapters;
- validate evaluator reliability;
- validate cost and latency instrumentation;
- establish missing/censored outcome handling.

Output: measurement validation report.

### Gate 2 — Mechanism correctness

Required:
- approved contract and state-machine tests;
- transition and ownership failure injection;
- cancellation and ambiguous-commit validation;
- external-effect and budget reconciliation;
- trace completeness.

Output: bounded mechanism-correctness evidence.

### Gate 3 — Shadow-mode control loop

Required:
- runtime policy observes and proposes but does not dispatch state-changing actions;
- compare proposals with safe baseline behavior;
- assess calibration, stale decisions, overhead, and false triggers;
- verify no future information leakage.

Output: shadow-mode evaluation report.

### Gate 4 — Controlled action pilot

Requires separate explicit authorization. Begin with a narrowly scoped, reversible, low-risk action set and enforce independent safety controls. Establish stopping rules and human oversight.

Output: pilot feasibility and safety report, not a confirmatory superiority claim.

### Gate 5 — Confirmatory policy evaluation

Requires:
- frozen policy and estimator;
- frozen benchmark and evaluator;
- completed power analysis;
- preregistered hypotheses and analysis;
- validated cost and outcome instrumentation;
- approved safety and operational readiness.

Output: confirmatory result with all prespecified outcomes and uncertainty.

## 17. Stopping rules and operational safeguards

Define stopping rules before controlled evaluation for:
- ownership or state-integrity invariant violation;
- unauthorized action dispatch;
- duplicate or unreconciled external effect;
- hard budget/deadline breach;
- trace or accounting corruption beyond allowed tolerance;
- unexpected safety event;
- transition failure above a prespecified threshold;
- provider/infrastructure instability invalidating the comparison.

Stopping rules must distinguish:
- stopping an individual execution safely;
- pausing an experimental arm;
- suspending the entire experiment;
- invalidating a run for a prespecified external reason.

Do not stop early merely because an interim result looks favorable unless a valid sequential design and alpha-spending/stopping procedure were preregistered.

## 18. Analysis outputs and reporting structure

The final evaluation report should include:

1. Research question and preregistered hypotheses.
2. System, policy, architecture, and provider versions.
3. Benchmark population, task strata, and split construction.
4. Experimental assignment, pairing, randomization, and repetitions.
5. Primary task-success result with absolute effect and confidence interval.
6. Quality and acceptance results.
7. Total realized cost and cost-effectiveness.
8. End-to-end and tail latency.
9. Switch frequency, transition reliability, and switch outcomes.
10. Safety, ownership, and external-effect outcomes.
11. Calibration and abstention performance.
12. Prespecified subgroup and interaction analyses.
13. Ablations and robustness results.
14. Missingness, exclusions, censoring, and protocol deviations.
15. Threats to validity and unsupported domains.
16. Reproducibility artifacts and limitations.
17. Conclusions limited to the evidence actually obtained.

Include task-level paired plots and distributions where they aid interpretation. Aggregate averages must not conceal severe failures or subgroup regressions.

## 19. Repository and experiment boundaries

This phase is a research protocol only.

- Do not modify source code, experiment manifests, benchmark data, or frozen pilot configuration.
- Do not run tests, pilots, benchmarks, or experiments without explicit approval.
- Preserve the existing fixed FourConditionRunner as the separate C1/C2 causal experiment.
- Preserve the supporting partial-execution recovery study and its distinct conditions.
- Do not conflate the fixed four-condition study with adaptive RAS policy evaluation.
- Do not modify or overwrite the existing OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- If local Ollama support is approved, use separate provider-specific files and tests while reusing provider-agnostic interfaces.
- Preserve untracked files and unrelated research.
- Do not claim current repository readiness without a fresh branch and code audit.
- Do not claim empirical superiority, novelty, or generalization before the relevant evidence exists.

## 20. Open decisions before preregistration

1. Which benchmark/task distribution is the primary target population?
2. Which task-success definition and evaluator are sufficiently reliable?
3. Which fixed architecture baselines are actually implemented and feasible?
4. Is B7 the first candidate adaptive policy, or should B6 be the initial confirmatory treatment?
5. Which task-start selector defines the strongest fair B4 baseline?
6. What is the minimum practically meaningful success-rate difference?
7. What non-inferiority margin, if any, is acceptable for quality?
8. What cost boundary and cost-effectiveness estimand are primary?
9. What baseline success rate and paired discordance estimates support power analysis?
10. How many independent tasks and repetitions are feasible?
11. Which task strata and interactions are confirmatory?
12. Which action types can be safely enabled in the first controlled pilot?
13. Is eligible-decision randomization feasible for the local value of switching?
14. Which failures count as operational outcomes versus externally invalidated runs?
15. What provider/model drift controls are available?
16. Which benchmark sources and task licenses permit reproducible evaluation?
17. What stopping thresholds are justified by risk analysis?
18. Which external validation environment is required before claiming deployment relevance?

These decisions must be resolved and documented before confirmatory data collection. The protocol must not fill evidence gaps with arbitrary thresholds.

## 21. Phase conclusion

Phase 78J defines the evaluation framework required to test RAS rigorously. It separates mechanism correctness, control-loop reliability, and adaptive-policy effectiveness; establishes a policy comparison centered on runtime adaptation versus a strong task-start selector; defines benchmark, assignment, metrics, estimands, statistical analysis, power planning, ablations, causal identification, leakage prevention, reproducibility, and staged authorization.

The central empirical claim remains open. RAS should be considered successful only if a frozen adaptive policy demonstrates a practically meaningful improvement in reliability or quality, or a defensible cost-effectiveness benefit, against strong baselines under matched conditions, with transition correctness and safety independently established.

No sample size, threshold, experiment result, or superiority claim is asserted in this specification.

**Phase status:** Evaluation protocol specified; no source code, tests, pilots, or experiments were run.

**Next:** Phase 78K — RAS Prototype Readiness Audit, Implementation Scope, and Evidence-Gated Development Plan.
