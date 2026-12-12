# Literature Audit: SWE-Router — Routing in Multi-turn Agentic Software Engineering Tasks

## 1. Bibliographic record

- **Title:** SWE-Router: Routing in Multi-turn Agentic Software Engineering Tasks
- **Authors:** Seongho Son, Sangwoong Yoon, Jiahua Tang, Shuhan Wang, Lorenz Wolf, Ilija Bogunovic
- **arXiv:** 2607.00053v1
- **Date:** 30 June 2026
- **Primary source:** https://arxiv.org/html/2607.00053
- **Audit basis:** Primary paper, including method, theory, experiments, and appendices.

## 2. Research problem

The paper argues that conventional model routers generally make decisions from the initial task description. In multi-turn agentic software engineering, the initial prompt may not reveal the actual difficulty: early exploration can expose repository structure, failed tests, stack traces, and other information that changes the estimated probability of success.

SWE-Router therefore lets a cheaper model perform a short exploratory phase. A learned value function reads the partial trajectory and estimates whether the weak model will eventually solve the task. The system either continues with that model or escalates to a stronger model.

This is trajectory-informed model routing, not a handoff-payload study.

## 3. Method and architecture

### 3.1 Partial-trajectory observation

The weak model runs for K turns and produces a partial trajectory containing:
- Original task description.
- Intermediate reasoning.
- Actions.
- Environment observations.

The value function predicts the weak model's eventual binary task reward from this incomplete trajectory.

### 3.2 Routing decision

The paper compares the estimated cost-adjusted utility of continuing with the weak model against using the stronger model.

The reported implementation simplifies the decision into a threshold over the weak model's predicted success probability. The experiments use one-sided routing.

### 3.3 Escalation behavior

A critical architectural detail:

**When escalation occurs, the stronger model restarts from the original task prompt.**

The stronger model is not given the weak model's reasoning trajectory as continuation context. The partial trajectory is used by the router to decide whether to escalate, rather than being transferred as the successor's handoff payload.

The authors motivate this choice partly by noting that conditioning the stronger model on the weak model's reasoning can bias it toward the weak model's mistakes.

### 3.4 Cost accounting

The weak model's K exploratory turns are paid up-front and included in the cost of an escalated run.

Thus, charging the initial attempt's cost when escalation follows is already present in this work.

## 4. Theoretical contribution

The paper gives a Bayes-optimality result: conditioning a routing decision on a more informative partial trajectory cannot reduce optimal expected utility relative to conditioning only on the original task prompt.

The improvement is strict when the additional trajectory information changes the conditional cost-adjusted comparison between the available models.

This is a result about information available to a router. It does not establish that transferring the trajectory to a successor model improves recovery.

## 5. Experimental design

### 5.1 Tasks and datasets

- SWE-Smith.
- SWE-Bench Verified.
- Repository-disjoint SWE-Smith train, validation, and test partitions.
- Cross-distribution evaluation on SWE-Bench Verified.

The paper reports 500 SWE-Bench Verified instances for each collected model trajectory. Under its described split construction, the genuinely held-out SWE-Bench Verified slice is 100 instances.

### 5.2 Model configurations

Two weak/strong pairs are evaluated:
- GPT-5-mini → Gemini-3-pro-preview.
- DeepSeek-V3.2 → Gemini-3-pro-preview.

The learned value head uses Qwen2.5-Coder-7B-Instruct with a classification head fine-tuned using LoRA.

### 5.3 Baselines

- Logistic regression over task-description embeddings.
- k-nearest neighbors over task-description embeddings.
- XGBoost over task-description embeddings.
- A non-temporal version of SWE-Router that conditions only on the original prompt.
- SWE-Router with fixed exploration budgets K = 1, 2, 3, and 4.

### 5.4 Metrics

- AUROC for the value head's ability to discriminate eventual weak-model success.
- Route-AUC for cost-versus-resolution routing performance.
- Cost-resolution routing curves.

The evaluation focuses on routing efficiency and the cost-quality trade-off.

### 5.5 Main reported results

On the SWE-Bench Verified test split:
- The DeepSeek-V3.2-based SWE-Router with K = 2 reports Route-AUC 0.780.
- This is a 15.3 percentage-point improvement over its non-temporal K = 0 routing baseline.
- The GPT-5-mini-based configuration reports a 12 percentage-point improvement over its strongest baseline.

The authors also report that the router can exceed the all-strong endpoint in parts of the routing curve because the weak and strong models solve partially different subsets of tasks.

### 5.6 Important qualification

The paper reports distribution-shift concerns between repository-disjoint SWE-Smith validation and test splits. In some settings, improvements are not consistent across those splits.

The SWE-Bench Verified held-out slice is also smaller than the full 500-instance trajectory collection. These details matter when interpreting generalization.

## 6. What this paper has already established

The following claims cannot be presented as novel without a substantially narrower distinction:

1. A cheap agent can explore before a routing decision is made.
2. Partial agent trajectories can provide useful information for escalation decisions.
3. A learned value estimator can predict whether a weak agent will eventually solve a task.
4. Routing can use a cost-adjusted threshold to choose between continuing cheaply and escalating.
5. The initial weak-model exploration cost can be included in the cost of an escalated run.
6. A stronger model can be invoked after weak-model exploration.
7. A stronger model can restart from the original prompt after escalation.
8. Trajectory-informed routing can improve cost-resolution trade-offs over prompt-only routing baselines.

## 7. What this paper does not directly evaluate

The following distinctions are observations about the experimental design, not claims that the authors explicitly identify these as limitations.

The paper does not directly compare:
- Fresh restart against a multi-agent successor that receives transferred state.
- Answer-only, summary, structured-state, and full-trace handoff payloads.
- Alternative handoff payloads from the same first-stage checkpoint.
- Successor recovery under matched post-switch compute budgets.
- A single stronger successor against multiple specialized successor agents.
- Recovery quality stratified by whether the first-stage attempt was correct, incorrect, or uncertain.
- Wrong-to-right and right-to-wrong transitions across alternative successor handoff conditions.

The partial trajectory is used for routing, not as a set of alternative successor handoff representations.

The paper predicts the weak model's eventual success. It does not conduct the proposed controlled study of how the correctness state of a completed first attempt interacts with the content transferred to a multi-agent successor.

## 8. Novelty implications for Handoff Intelligence

### 8.1 Claims that must be dropped

Do not claim novelty for:
- Trajectory-informed escalation.
- Learning from partial trajectories to decide whether to escalate.
- Cost-aware weak-to-strong routing.
- Charging the exploratory attempt when escalation occurs.
- Restarting a stronger model from the original task prompt after escalation.

### 8.2 Original RQ3 assessment

The original secondary question asked whether the best handoff depends on trigger quality, including oracle, confidence, and self-consistency signals.

SWE-Router directly studies a learned trajectory-based estimate of weak-model success as an escalation signal. Therefore, generic claims about using partial-trajectory confidence or predicted success to trigger escalation are pre-empted.

A narrower interaction between trigger quality and the value of different multi-agent handoff payloads is not directly tested here. It remains only a candidate question and requires further literature review.

### 8.3 Remaining candidate distinction

A possible remaining experimental distinction is:

- Begin from the same first-stage checkpoint.
- Compare a fresh restart with recovery by one or more specialized successor agents.
- Hold the post-switch compute budget constant.
- Account for the full cost of the first-stage attempt and successor.
- Stratify results by first-stage correctness.
- Measure both recovery and regression, rather than only final aggregate accuracy.
- Separate the value of transferred state from the value of choosing a different successor architecture.

This is a provisional gap, not a verified novelty claim. Handoff Tax, Handoff Debt, Do Not Restart, and other pending work already cover several adjacent components.

## 9. Implications for experimental design

If this candidate direction survives the remaining audits:

1. Use a frozen first-stage checkpoint for all counterfactual branches.
2. Include a fresh-restart branch.
3. Include a multi-agent successor branch.
4. Match post-switch compute budgets rather than merely comparing observed total costs.
5. Include sunk first-stage cost in end-to-end cost reporting.
6. Report first-stage correctness strata.
7. Report wrong-to-right and right-to-wrong transitions.
8. Keep accuracy and cost as separate outcomes.
9. Distinguish the routing signal from the successor's received handoff payload.
10. Avoid claiming novelty for trajectory-informed escalation itself.

## 10. Audit verdict

**Verdict: Major overlap with the original trigger-policy question; no direct resolution of the narrower multi-agent handoff comparison.**

SWE-Router establishes that partial trajectories can improve weak-to-strong routing and that escalation can restart a stronger model from the original prompt while charging the weak exploration cost.

It does not directly test whether transferring state to a multi-agent successor is better than restarting, under matched post-switch budgets and from the same first-stage checkpoint.

The possible multi-agent recovery comparison remains a candidate research direction only. It must survive the remaining literature audits before any novelty claim is approved.

## 11. Source

Son, S., Yoon, S., Tang, J., Wang, S., Wolf, L., and Bogunovic, I. (2026). *SWE-Router: Routing in Multi-turn Agentic Software Engineering Tasks*. arXiv:2607.00053v1.

Primary source: https://arxiv.org/html/2607.00053
