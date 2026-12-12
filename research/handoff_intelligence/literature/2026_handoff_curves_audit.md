# Literature Audit: Handoff Curves — Initial Selection, Later Handoff, and Supervision Targets in Multi-turn LLM Routing

## 1. Bibliographic record

- **Title:** Handoff Curves: Initial Selection, Later Handoff, and Supervision Targets in Multi-turn LLM Routing
- **Authors:** Daniel Matos, Lu Liu, Yanfeng Zhang
- **arXiv:** 2610.15993v1
- **Date:** 11 October 2026
- **Primary source:** https://arxiv.org/html/2610.15993
- **Audit basis:** Primary paper, including methodology, results, discussion, and appendices.

## 2. Research problem

The paper studies model routing in multi-turn tasks. Initial model selection chooses a model at the beginning and keeps it for the whole task. Later handoff allows a model to start the task and transfer control to another model at a subsequent step.

The authors ask whether allowing a later handoff improves the success-cost trade-off over initial selection, and whether different supervision targets improve routing decisions.

They introduce handoff curves: measured task success and billed cost as a function of the handoff step.

This is a routing and model-handoff study, not a study of alternative multi-agent recovery architectures.

## 3. Methodology

### 3.1 Handoff curve

For task x, starting model a, receiving model b, and handoff step k:
- Model a executes the first k steps.
- Model b executes all remaining steps.
- No further handoff occurs.

The paper measures expected binary task success and billed execution cost for each handoff policy.

A solo execution of b supplies the k=0 outcome. A solo execution of a is a separate action.

### 3.2 Full-episode execution

The authors execute each handoff policy directly rather than estimating outcomes only from logged trajectories.

Each task-policy cell contains two separately collected end-to-end executions. Each execution includes:
- The first k steps by the starting model.
- The handoff.
- The receiver's continuation.
- The complete episode cost.

The mean of the two executions supplies the cell's success label.

This means the measured handoff cost includes the starting model's prefix and the receiving model's continuation.

### 3.3 Supervision targets

The paper compares:
- Raw labels: measured success probability for each task and handoff step.
- Projected labels: success curves made monotone using isotonic regression.

For upward handoffs, projected success is constrained to be nonincreasing with later handoff. For downward handoffs, it is constrained to be nondecreasing.

The authors explicitly state that this is a modelling choice for training targets, not a claim that true success curves must be monotone.

For TwinRouterBench, which lacks measured permanent-handoff curves, they construct forward targets: the strongest model tier needed from a given step through the remainder of the task.

### 3.4 Router policies

The main comparison uses:
- Initial selection: choose a model at the first step and keep it.
- Later handoff: make the same initial choice, then hand off at a later step if another model has strictly greater predicted utility than staying.

Both policies use the same fitted predictor, opening, cost forecasts, and tie rule.

Once a later handoff occurs, the receiving model finishes the task.

## 4. Datasets and models

### 4.1 Main handoff-curve dataset

The dataset contains 34,204 complete executions across:
- BFCL multi-turn tool-use tasks.
- MultiWOZ 2.4 dialogue-state tracking.
- Tau-retail agent tasks.

The dataset includes 17,102 task-policy cells, each with two executions.

The model pool comprises:
- Qwen3 8B.
- Qwen3.5 35B-A3B.
- Qwen3.5 397B-A17B.

The experiments consider both upward handoffs to stronger models and downward handoffs to smaller models.

### 4.2 Evaluation populations

The evaluation task counts by starting model are:
- BFCL: 102 tasks per starting model.
- MultiWOZ: 117 tasks per starting model.
- Tau-retail: 41 tasks for the 8B start and 17 tasks for each of the 35B and 397B starts.

The collected task populations are selected after solo screening to identify tasks on which models differ. The authors warn that these populations are enriched for routing opportunities and are not representative samples of the full benchmarks.

### 4.3 TwinRouterBench

The paper also evaluates supervision targets on TwinRouterBench:
- Full static bank: 520 instances and 970 labelled steps.
- SWE subset: 40 SWE-bench Verified instances.

This track evaluates tier substitutions under the benchmark's search procedure. Its step labels do not measure the outcome of a permanent handoff.

## 5. Metrics and statistical design

The paper evaluates:
- Mean task success.
- Mean billed execution cost.
- Cost-weighted utility.
- Success at the same cost.
- TwinRouterBench row pass, exact tier match, trajectory pass, cost saving, and combined score.

The utility is defined as task success minus a cost penalty.

The primary comparisons are the direct router at the 35B start on BFCL and MultiWOZ. The paper uses paired task resampling with 10,000 resamples and simultaneous 95% bands for the primary comparisons.

Router computation is excluded from the reported routing utility cost.

The authors distinguish established differences from intervals that contain zero. They explicitly caution that an interval containing zero does not establish equivalence.

## 6. Main findings

### 6.1 Later handoff does not establish a primary utility advantage

At the 35B starting model:
- Later handoff adds no established benefit over initial selection on BFCL or MultiWOZ.
- On BFCL, later handoff increases cost across the primary comparison.
- The result is dependent on the model pool and cost structure.

The authors report that the routers' results are therefore decided mostly by the model selected at the first step.

### 6.2 Projected supervision targets improve routing

Replacing raw success labels with monotone projected labels improves success at the same cost by 0.2 to 4.1 percentage points across the reported primary operating points.

The paper reports no established utility decrease at the tested cost weights for the projected-label comparison.

However, the authors do not claim that true handoff success curves are inherently monotone. The projection is a training-target choice.

### 6.3 Forward targets improve TwinRouterBench routing

On the full TwinRouterBench bank, forward targets improve:
- RowPass from 95.1 to 99.3.
- TrajPass from 90.3 to 98.1.
- CostSave from 54.3 to 60.6.

On the SWE subset, the forward-target router fails one instance instead of ten, although the reported confidence interval for the trajectory-pass difference includes zero.

The comparison changes three training targets together, so the result cannot be attributed to only one changed label.

### 6.4 Live evaluation

A router trained with the forward targets resolves 79 of 100 live TwinRouterBench instances at a router cost of $0.59 per instance.

## 7. Important qualifications

1. The evaluation populations are enriched by solo screening and are not representative samples of the full benchmarks.
2. The main model experiments use Qwen models and do not test transfer across model families.
3. The two executions per task-policy cell provide limited replication for stochastic outcomes.
4. Some comparisons are explicitly descriptive rather than primary inferential tests.
5. The router uses a canonical observed trajectory to make decisions, while selected outcomes are drawn from separately collected executions. The authors assess sensitivity to this assumption by restricting evaluation to identical prefixes.
6. The MultiWOZ task measures dialogue-state tracking, not general dialogue completion.
7. Tau-retail training and evaluation coverage differs across handoff directions.
8. Provider prompt-cache discounts affect the cost comparison; a handoff to another model starts without the same cache.

## 8. What this paper has already established

The following claims cannot be presented as novel without a substantially narrower distinction:

1. Measuring task success and cost as a function of handoff step.
2. Comparing initial model selection against later handoff.
3. Comparing upward and downward model handoffs.
4. Executing full handoff episodes rather than relying only on logged trajectory substitution.
5. Including the starting-model prefix in the measured cost of a handoff execution.
6. Using repeated executions to estimate stochastic handoff outcomes.
7. Training routers from measured handoff curves.
8. Comparing raw and monotone-projected handoff supervision targets.
9. Using remaining-task capability targets to inform later routing.
10. Evaluating routing under multiple cost weights.
11. Reporting cases where later handoff does not improve utility over initial model selection.

## 9. What this paper does not directly evaluate

These are observations about the experimental design, not author-stated limitations.

The paper does not directly compare:
- Fresh restart against a multi-agent successor inheriting the same first-stage checkpoint.
- A single stronger successor against multiple specialized successor agents.
- Different handoff payload representations such as answer-only, summary, structured state, and full trace.
- Alternative successor architectures under matched post-switch compute budgets.
- Recovery from an initially incorrect completed attempt as a distinct primary evaluation stratum.
- Wrong-to-right and right-to-wrong transitions under restart-versus-multi-agent recovery.
- The effect of transferring state to a multi-agent successor rather than using state only to choose a receiving model.

The receiving model takes over the remaining task in a one-permanent-handoff routing setup. The paper is not a controlled study of multi-agent recovery after a failed first attempt.

## 10. Novelty implications for Handoff Intelligence

### 10.1 Claims that must be dropped

Do not claim novelty for:
- Handoff timing as a general research question.
- Comparing initial model selection with later handoff.
- Handoff curves of success and cost.
- Full-episode handoff cost measurement.
- Repeated execution of alternative handoff policies.
- Cost-weighted routing.
- Learned supervision targets for routing.
- Generic upward or downward model handoff.

### 10.2 Implications for the original trigger question

The original secondary RQ3 considered whether the best handoff depends on trigger quality.

Handoff Curves directly studies the timing and utility of later handoffs using a learned router, including different supervision targets.

Therefore, a generic question about whether a later handoff or a better handoff trigger improves routing is not defensible as standalone novelty.

A narrower interaction between trigger quality and multi-agent recovery policy could remain a candidate, but it must be justified by a different recovery setting and counterfactual design.

### 10.3 Remaining candidate distinction

A possible remaining distinction is a controlled recovery comparison:
- Fresh restart.
- Single-model successor recovery.
- Multi-agent successor recovery.

All branches would begin from the same first-stage checkpoint and receive matched post-switch compute budgets.

The evaluation would:
- Include the sunk first-stage attempt in end-to-end cost.
- Stratify by first-stage correctness.
- Measure recovery and regression transitions.
- Separate the routing decision from the successor's architecture and transferred state.
- Report accuracy and cost independently.

This is a provisional candidate only. It must survive the remaining literature audits, especially AgentBaton and Attention Tax.

## 11. Methodological lessons

If the candidate direction survives further audits:

1. Execute counterfactual branches from a common frozen checkpoint.
2. Match the post-switch compute budget.
3. Include the first-stage prefix in total cost.
4. Use repeated runs to estimate stochastic outcomes.
5. Separate the routing policy from the successor's recovery architecture.
6. Avoid treating a nonsignificant difference as proof of equivalence.
7. Report benchmark selection and screening effects.
8. Keep cost and success as separate outcomes.
9. Report uncertainty and task-level paired differences.
10. Preserve null results.

## 12. Audit verdict

**Verdict: Major overlap with handoff timing, full-episode cost measurement, learned routing, and cost-quality evaluation. No direct test of multi-agent recovery versus fresh restart under matched post-switch compute budgets.**

Handoff Curves rules out generic novelty claims about when to switch models, whether later handoff helps, and how to train a router from handoff outcomes.

The remaining candidate must be framed as a recovery-architecture comparison rather than a generic routing or handoff-timing study.

No novelty claim is approved at this stage.

## 13. Source

Matos, D., Liu, L., and Zhang, Y. (2026). *Handoff Curves: Initial Selection, Later Handoff, and Supervision Targets in Multi-turn LLM Routing*. arXiv:2610.15993v1.

Primary source: https://arxiv.org/html/2610.15993
