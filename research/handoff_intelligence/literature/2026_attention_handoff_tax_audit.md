# Literature Audit: Attention Tax, Handoff Tax — A Stylised Model of When Multi-Agent LLM Systems Help

## 1. Bibliographic record

- **Title:** Attention Tax, Handoff Tax: A Stylised Model of When Multi-Agent LLM Systems Help
- **Authors:** Akshit Anchan and Nayonika Sen
- **arXiv:** 2610.06069v1
- **Date:** 5 October 2026
- **Primary source:** https://arxiv.org/html/2610.06069
- **Code and data:** https://github.com/akshitanchan/attention-handoff-tax
- **Audit basis:** Full primary paper, including theoretical model, proofs, pilot, ledger experiment, scope, and conclusion.

## 2. Research problem

The paper addresses apparently conflicting results about whether single-agent or multi-agent LLM systems are preferable.

The authors argue that the disagreement can be understood through two distinct costs:

1. **Attention tax:** a single agent's per-step reliability may deteriorate as its context grows.
2. **Handoff tax:** a new agent receiving a compressed summary may lose information that would have been available in the full upstream history.

Decomposition resets context and can reduce attention degradation, but it incurs information-transfer loss at every boundary.

The paper also models parallel redundancy, correlated failures, verification, and reasoning-budget allocation.

Its central question is when the reliability benefit of context decomposition exceeds the cost of handing information between agents.

## 3. What is proved, assumed, measured, and interpreted

The authors explicitly distinguish four kinds of claims.

### 3.1 Proved within the model

- Theorems 1–6.
- Corollaries 1–4.
- Proposition 2.
- Proposition 1 is a derived approximation that is numerically checked.

These are mathematical results conditional on the paper's assumptions. They are not unconditional empirical claims about all LLM agents.

### 3.2 Assumed

The main assumptions include:
- Product-form task success from per-step success probabilities.
- Monotone context-degradation curves.
- Linear growth of accumulated context in the basic model.
- Nonnegative handoff tax, with a monotonicity condition on summary length.
- A latent-rate mixture model for dependent parallel samples.
- A common-shock model as a worked example.

The authors explicitly identify these assumptions before presenting the results.

### 3.3 Measured

The empirical measurements cover:
- A padded-context pilot for one model.
- An in-task context-degradation curve.
- Handoff tax at three summary lengths.
- Single-agent and decomposed-system outcomes at three task depths.
- One model on two task families.

### 3.4 Interpreted

The crossover placements of published systems, some illustrative crossover depths, and the proposed mechanism behind instruction-compliance degradation are interpretations of the model and measurements.

Do not present every theoretical result as an empirically validated universal property.

## 4. The theoretical model

### 4.1 Task and context growth

A task is represented as a chain of L steps.

Each step:
- Consumes the task statement and accumulated material.
- Adds context from tool output, observations, or retained reasoning.
- Receives a thinking budget b.
- Has a failure probability dependent on context load and thinking budget.

The per-step failure probability is:

\[
\varepsilon(c,b)
\]

The paper uses the log-loss:

\[
g(c,b)=-\log(1-\varepsilon(c,b))
\]

Under the product-form assumption, task success is the product of per-step success probabilities, and total log-loss is the sum of per-step log-losses.

### 4.2 Single-agent execution

The single agent carries its growing trajectory:

\[
c_t=c_0+kt
\]

The paper assumes that per-step failure probability is nondecreasing in context load and nonincreasing in thinking budget.

### 4.3 Decomposed execution

A decomposed system gives each agent up to m consecutive steps in a fresh context.

- The first agent starts from the task statement.
- Each later agent starts from a summary written by its predecessor.
- The receiving agent continues the next chunk.
- Every boundary incurs a handoff tax.

The model compares single-agent and decomposed execution using the same thinking budget per step.

### 4.4 Handoff tax

The paper defines handoff tax as the part of the summary's effect on downstream log-loss that remains after accounting for the context-load advantage of starting from a shorter summary.

It compares:
- A chunk started from a summary M.
- The same chunk started from the full upstream workspace H.

The context-degradation curve is used to account for the difference in attention load.

The remaining difference is the handoff tax h.

This distinction matters: raw performance differences between a summary and a full trajectory combine two effects:
1. Reduced attention burden from a shorter context.
2. Information lost because the summary is not the full history.

The paper attempts to separate those effects.

### 4.5 Summary-writing overhead

The model also accounts for the tokens spent writing a summary.

The effective handoff cost is:

\[
h_{\mathrm{eff}}=h+\Delta_o
\]

where \(\Delta_o\) represents the reliability penalty from the writer's reduced generation budget when summary-writing tokens are reserved within the same per-step budget.

The theoretical model can therefore represent both information loss and summary-generation overhead.

## 5. Main theoretical results

### 5.1 Single-step decomposition crossover

For one-step agents, the paper derives a crossover condition.

If the asymptotic attention tax exceeds the effective handoff tax, there is a unique depth after which decomposition wins.

If the asymptotic attention tax does not exceed the handoff tax, single-agent execution weakly dominates decomposition at every depth in the model.

### 5.2 Arbitrary chunk sizes

The paper extends the analysis to chunks containing multiple steps.

The relevant quantity becomes the total attention tax avoided over the chunk, rather than only the difference at the first step.

A longer chunk can be worthwhile even when one-step-per-agent decomposition is not.

### 5.3 Linear context-degradation regime

For a linear context-degradation curve, the paper derives a closed-form crossover depth:

\[
L^*=
\max\left\{
2,\left\lfloor
\frac{2(h+\lambda s)}{\lambda k}
\right\rfloor+1
\right\}
\]

Here:
- h is the handoff tax.
- s is summary length.
- \(\lambda\) is the slope of the log-loss curve.
- k is context growth per step.

The expression shows that:
- Higher handoff cost delays decomposition.
- Longer summaries can increase the fresh agent's own context burden.
- Faster context growth makes decomposition beneficial earlier.

### 5.4 Optimal chunk size

The paper derives a continuous approximation for optimal chunk size in the linear regime:

\[
m^* \approx \sqrt{\frac{2h}{\lambda k}}
\]

The result balances the number of handoffs against accumulated context degradation.

This is a chunk-size result for the model's decomposition architecture, not a theorem about how many specialized agents a failed task should invoke.

### 5.5 Summary length

The paper derives an interior summary-length condition:

\[
-h'(s^*)=\lambda
\]

The optimal summary length occurs where the marginal reduction in handoff loss equals the marginal attention cost of a longer summary.

### 5.6 Redundancy and verification

The model additionally studies:
- Parallel samples with correlated failures.
- Shared-failure floors.
- Majority voting and selection.
- Verifier recall.
- Correlation between generator and verifier failures.
- Retry costs within the total reasoning budget.

These results broaden the paper beyond context decomposition alone.

## 6. Empirical pilot: padded context

### 6.1 Setup

- Model: gpt-oss-20b.
- Serving: Ollama 0.30.8.
- Hardware: one RTX 3090.
- Reasoning level: low.
- Output budget: 1,024 tokens including reasoning.
- 100 arithmetic problems.
- Five context loads.
- Two samples per problem and load.
- 1,000 calls total.

The context was padded with digit-free prose. This measures degradation from added session context, not the exact distribution of a real agent trajectory.

### 6.2 Failure definitions

The paper separates:
- Arithmetic failure: incorrect final integer.
- Format failure: missing required answer line.
- Strict failure: either arithmetic or format failure.

This separation is important because the apparent context-degradation curve depends on what counts as failure.

### 6.3 Results

Arithmetic failure rates across the five context loads were:

- 5.5%.
- 5.0%.
- 5.5%.
- 3.5%.
- 6.0%.

The arithmetic curve is approximately flat within the pilot's measurement resolution.

Strict failure rates were:

- 5.5%.
- 5.5%.
- 10.0%.
- 10.0%.
- 29.5%.

The strict failure increase was largely caused by missing the requested answer format, not incorrect arithmetic.

The authors interpret this as decay in instruction compliance when an instruction is far from the point of use.

### 6.4 Qualification

The pilot demonstrates that the measured curve depends on the failure definition.

The authors do not claim that every kind of reasoning accuracy necessarily declines with context length.

## 7. Main empirical experiment: ledger reconciliation

### 7.1 Task

The experiment uses a ledger with:
- Deposits.
- Withdrawals.
- Percentage fees.
- Holds.
- Releases.
- Reversals.

Releases and reversals require long-range dependencies because they refer to earlier transactions.

The same 100 generated ledgers are used for both systems at each depth.

### 7.2 Compared systems

**Single agent**
- One growing conversation.
- One call per transaction.
- Context accumulates throughout the task.

**Decomposed system**
- Each agent handles five consecutive transactions.
- Each agent starts in a fresh conversation.
- The outgoing agent writes a handoff note of approximately 300 tokens.
- The note carries the running balance, open holds, and identifiers and amounts of recent transactions.
- The incoming agent continues from the note.

The model is gpt-oss-20b in both systems.

### 7.3 Budget and cost qualification

Each step call receives the same 512-token allowance in both systems.

Handoff notes are separate calls with a 600-token allowance. In the experiment, summary writing is therefore overhead on top of the matched step-call budgets, rather than a reduction in the writer's step budget.

The systems do not use equal total generated tokens at every depth.

Reported generation totals include:
- Single agent: 806, 2,873, and 10,046 tokens at depths 20, 50, and 100.
- Decomposed system: 1,611, 4,797, and 10,195 tokens, including notes.

The single agent also processes substantially more prompt tokens because it repeatedly reads its growing context.

Consequently, this experiment matches per-step generation allowances, but it should not be described as a complete equal-total-token experiment.

### 7.4 Handoff-tax measurement

The handoff tax is measured on a separate pool of 100 ledgers.

The authors compare continuation from full history with continuation from summaries of different lengths.

Produced note lengths:
- 137 tokens.
- 183 tokens.
- 255 tokens.

The raw comparison can favour the summary because the full history has a much larger context load.

The authors use the independently measured context-degradation curve to account for that load difference.

The resulting estimated total reference-chunk handoff taxes are:
- 0.077 nats.
- 0.036 nats.
- 0.015 nats.

The 300-token setting has a bootstrap interval for total handoff tax of approximately [-0.10, 0.18] nats.

The authors project negative increment-tax estimates to zero under their nonnegative-handoff assumption while retaining the balance-preservation cost.

### 7.5 Context-degradation curve

The main in-task curve is estimated from 17,000 single-agent steps.

Per-step failure rises with context load:
- Approximately 2.7% below 2k tokens.
- Approximately 71% above 36k tokens.

The authors also examine token-budget truncation and fee-step dependence.

Fee steps are excluded from the primary curve because a wrong inherited balance can make later fee calculations wrong even when the local arithmetic is correct.

This distinction separates local step errors from errors inherited through task state.

### 7.6 Predicted crossover and observed outcomes

The model predicts a crossover at depth 10.

The experiment tests depths 20, 50, and 100, all beyond that predicted crossover.

The decomposed system wins at all three tested depths on the reported stationary and final-balance outcomes.

Observed final-balance success:

| Depth | Single agent | Decomposed system |
|---|---:|---:|
| 20 | 0.49 | 0.64 |
| 50 | 0.04 | 0.18 |
| 100 | 0.00 | 0.10 |

The paper reports paired tests and bootstrap uncertainty.

The prediction is within nine percentage points of the observed decomposed-system success at each tested depth.

### 7.7 Qualification

The experiment tests depths beyond the predicted crossover. It does not directly test the predicted crossing at depth 10 or establish the result across many models and task families.

The authors explicitly identify measurements on both sides of the crossover as a natural next step.

## 8. What this paper has already established

The following claims cannot be presented as novel without a substantially narrower distinction:

1. A formal trade-off between context degradation and information lost at a handoff boundary.
2. Separating attention cost from information-transfer loss.
3. Measuring handoff tax through full-history and summary-start comparisons.
4. Measuring context-degradation curves.
5. Deriving crossover conditions for single-agent versus decomposed execution.
6. Deriving chunk-size trade-offs.
7. Studying summary length as a handoff-cost parameter.
8. Matching per-step thinking budgets in single-agent and decomposed systems.
9. Accounting for summary-writing overhead in the theoretical model.
10. Measuring paired single-agent and decomposed-system outcomes on shared task instances.
11. Measuring long-range state dependencies in a task with repeated handoffs.
12. Studying the effect of failure definitions on measured context degradation.
13. Studying correlated failures in parallel-agent redundancy.
14. Incorporating verification and retry budgets into a reliability model.
15. Reporting a null or weak decomposition result when the measured context curve is flat.

## 9. What this paper does not directly evaluate

These are observations about the experimental design, not author-stated limitations.

The paper does not directly compare:
- A failed completed single-agent attempt against a fresh restart.
- A single-model recovery successor against multiple specialized successor agents.
- A multi-agent recovery architecture that independently diagnoses, verifies, and repairs an initial failed attempt.
- Alternative recovery policies from the same failed first-stage checkpoint.
- Oracle versus learned trigger quality for deciding whether a failed attempt should be escalated.
- First-stage correctness strata as the basis for recovery comparisons.
- Wrong-to-right and right-to-wrong transitions after an initially completed attempt.
- Restart and multi-agent recovery under matched post-switch compute budgets.
- The effect of preserving a failed attempt's partial work versus discarding it during restart.

The main decomposition experiment uses successive agents of the same model, with fixed chunk size and a prescribed summary handoff.

It is a long-horizon context-management experiment, not a failure-triggered single-agent-to-multi-agent recovery experiment.

## 10. Novelty implications for Handoff Intelligence

### 10.1 Claims that must be dropped

Do not claim novelty for:
- The general idea that multi-agent decomposition can reduce context burden.
- The existence of a handoff information-loss cost.
- Measuring context degradation as a function of accumulated context.
- Measuring summary-versus-full-history handoff loss.
- Crossover analysis for single-agent versus decomposed execution.
- Chunk-size optimisation.
- Summary-length optimisation.
- Matching per-step budgets.
- Paired comparisons on the same task instances.
- Accounting for summary overhead.
- Using long-range dependencies to test handoff quality.
- The general observation that decomposition can outperform a single growing-context agent on long tasks.

### 10.2 Implications for the original RQ1

The original RQ1 compared state handoff against fresh restart under matched post-switch budgets.

This paper already compares a single growing-context agent against a decomposed system with fresh contexts and summary handoffs, using matched per-step thinking budgets and shared task instances.

Therefore, the remaining research question cannot simply be whether a fresh-context successor is better than a continuing agent.

The candidate distinction must be tied to a failed first-stage attempt and compare restart, single-model recovery, and multi-agent recovery from a common checkpoint.

### 10.3 Implications for the original RQ2

The paper directly measures the cost of transferring a summary rather than full history.

Combined with Handoff Tax, Handoff Debt, HSC-Bench, and AgentBaton, this makes generic summary-versus-full-history comparisons an indefensible standalone novelty claim.

A new payload comparison would need to be justified by a distinct recovery mechanism or experimental setting, not just a different list of handoff formats.

### 10.4 Implications for the theoretical contribution

The attention-tax/handoff-tax decomposition is already formalized.

A new paper should not simply introduce two costs with similar interpretations and claim that decomposition has a cost-quality crossover.

A defensible theoretical contribution would need to formalize a genuinely different decision problem, such as:
- Whether to discard or reuse a failed attempt.
- Whether to use one successor or multiple specialized successors.
- How first-stage correctness changes the value of transferred evidence.
- How a recovery architecture changes the probability of correcting versus propagating an existing error.

These are candidate directions, not established gaps.

## 11. Remaining candidate research distinction

A possible candidate study is:

1. Run a first-stage agent to a frozen checkpoint.
2. Establish whether its result is correct, incorrect, or uncertain.
3. Compare fresh restart, single-model successor recovery, and multi-agent successor recovery.
4. Match post-switch compute budgets.
5. Include the full first-stage cost in end-to-end cost.
6. Measure wrong-to-right recovery and right-to-wrong regression.
7. Separate the effects of transferred state, context length, and successor architecture.
8. Report accuracy and cost independently.
9. Evaluate across more than one model and task family.

The study would need to show that it addresses a different question from context decomposition and handoff-tax measurement.

This remains a provisional candidate, not a verified novelty claim.

## 12. Methodological lessons

If the candidate survives the remaining literature audits:

1. Define the first-stage checkpoint precisely.
2. Keep all counterfactual branches paired on the same task and checkpoint.
3. Distinguish per-step budget matching from total-budget matching.
4. Account for summary-generation and orchestration overhead.
5. Measure the context-load effect separately from information-transfer loss.
6. Define task failure and step failure separately.
7. Separate inherited-state errors from local successor errors.
8. Measure whether a successor preserves correct prior state or propagates incorrect state.
9. Test both sides of any predicted crossover.
10. Use multiple models and task families before making general claims.
11. Report uncertainty and null results.
12. Do not interpret theoretical results as empirical guarantees.

## 13. Audit verdict

**Verdict: Major theoretical and empirical overlap with context decomposition, handoff information loss, context degradation, matched per-step budgets, chunk-size trade-offs, and paired single-agent/decomposed evaluation. No direct test of failure-triggered multi-agent successor recovery versus fresh restart.**

This paper substantially narrows the defensible research space. A generic theory of handoff cost, context reset, summary loss, or decomposition crossover would overlap with its contributions.

The remaining candidate is a distinct recovery problem: whether a multi-agent successor can recover from an initially failed attempt better than a fresh restart or a single-model successor, under matched post-switch budgets and full end-to-end cost accounting.

No novelty claim is approved at this stage.

## 14. Source

Anchan, A., and Sen, N. (2026). *Attention Tax, Handoff Tax: A Stylised Model of When Multi-Agent LLM Systems Help*. arXiv:2610.06069v1.

Primary source: https://arxiv.org/html/2610.06069
