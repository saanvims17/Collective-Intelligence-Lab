# Literature Audit: AgentBaton — Efficient Model Collaboration in Agentic Tasks

## 1. Bibliographic record

- **Title:** AgentBaton: Efficient Model Collaboration in Agentic Tasks
- **Authors:** Junlong Li, Jindong Jiang, Yonggan Fu, Jiarui Yao, Hanrong Ye, Wonmin Byeon, Peter Belcak, Hao Zhang, Pavlo Molchanov
- **arXiv:** 2610.35959v1
- **Date:** 25 October 2026
- **Primary source:** https://arxiv.org/html/2610.35959
- **Audit basis:** Full primary paper, including experimental design, appendices, and handoff annotation protocol.

## 2. Research problem

The paper studies whether capable and efficient models can collaborate within a single long-horizon agentic task.

The central motivation is that:
- Capable models can solve difficult tasks but may be expensive.
- Efficient models are cheaper but may fail when used independently.
- Task requirements and the work remaining evolve during execution.
- A model selected only from the initial task description may not be the most economical choice for every subsequent stage.

The paper investigates one-time model handoffs, focusing on:
1. Handoff direction.
2. Handoff timing.
3. Context transfer.
4. Learned detection of suitable handoff points.

## 3. Handoff architecture

### 3.1 One-time handoff

An initial model starts the task and transfers control to a receiving model after a selected number of turns.

The receiving model continues until termination. There is no switching back to the source model.

The total handoff-run cost is the sum of:
- Source-model cost before handoff.
- Receiving-model cost after handoff.

### 3.2 Shared workspace

The receiving model inherits the workspace state, including:
- File modifications.
- Artifacts.
- Other persistent changes produced by the source model.

This is important: the receiving model does not restart from the original repository state.

### 3.3 Context-transfer methods

The paper compares two methods.

**In-context transfer**
- Includes the pre-handoff conversation in the receiving model's context.
- Preserves message roles, assistant responses, tool calls, and tool outputs.
- Converts visible text and tool interactions into the receiving model's chat format.
- Does not reconstruct unavailable private reasoning traces.

**Logfile transfer**
- Writes the source history to a JSONL file in the task environment.
- Stores one chronological record per source-model turn.
- Includes the original response, actions, commands, tool outputs, return codes, standard output, and standard error.
- Starts the receiver in a new agent session with the original task instruction and logfile path.
- Directs the receiver to inspect recent records first.

Both approaches inherit the predecessor's workspace.

## 4. Experimental design

### 4.1 Benchmarks

The paper evaluates:
- DeepSWE v1.1.
- Terminal-Bench 2.1.

DeepSWE focuses on long-horizon software engineering tasks in active repositories.

Terminal-Bench covers terminal-based workflows, including software engineering, scientific computing, and system administration.

### 4.2 Models

The initial analysis uses:
- GPT-5.6 Sol.
- Kimi K3.
- GLM-5.3.
- Qwen 3.8 27B as the efficient receiving model.

The expanded AgentBaton evaluation also includes:
- Claude Opus 5.
- Gemini 3.8 Flash.
- GPT-5.6 Luna.

### 4.3 Execution settings

- mini-SWE-agent v2.4.0.
- Two-hour execution timeout per task.
- Up to 16K newly generated tokens per turn.
- Provider-reported token usage and official pricing for cloud-model cost.
- Locally deployable models are assigned zero cost under the paper's accounting convention.

### 4.4 Checkpoint selection

The initial controlled handoff experiments replay recorded source-model actions to restore the workspace at selected checkpoints.

The first comparisons use:
- 30% of the source model's completed baseline trajectory.
- 75% of the source model's completed baseline trajectory.

The paper then studies handoff progress at:
- 15%.
- 30%.
- 45%.
- 60%.
- 75%.
- 90%.

These percentages are relative to the source model's completed baseline trajectory.

Both capable-to-efficient and efficient-to-capable directions are examined.

## 5. Main findings

### 5.1 Handoff direction is asymmetric

Efficient-to-capable handoffs generally underperform capable-only execution, sometimes even at higher cost.

Capable-to-efficient handoffs can approach capable-only accuracy while substantially reducing cost when the source model has established sufficient progress.

The paper's interpretation is that a capable model can establish an implementation and gather useful feedback, leaving localized repair, validation, or finalization for the efficient model.

### 5.2 Handoff timing matters

The paper identifies three recurring signs of handoff readiness:

1. A substantive implementation, runnable prototype, or task-required artifact exists.
2. Actual execution, testing, or inspection has produced task-relevant feedback.
3. The remaining work has become more focused, often involving localized diagnosis, repair, validation, or final-output preparation.

A failed execution can still provide useful feedback if it narrows the unresolved problem.

Elapsed turns alone are not treated as sufficient evidence of readiness.

### 5.3 Context-transfer results depend on direction and model pair

For efficient-to-capable handoffs, logfile transfer generally matches or exceeds in-context accuracy while reducing cost in many cases.

For capable-to-efficient handoffs, the preferred method depends on the source model and checkpoint.

The paper therefore does not establish a universally superior context-transfer format.

### 5.4 Example handoff results

On DeepSWE v1.1:

- Kimi K3 alone: 73.5% accuracy at $4.73.
- Kimi K3 to Qwen 3.8 27B: 72.6% accuracy at $1.28.
- Kimi K3 to GPT-5.6 Luna: 77.0% accuracy at $1.58.
- Claude Opus 5 alone: 67.3% accuracy at $9.91.
- Claude Opus 5 to GPT-5.6 Luna: 76.1% accuracy at $2.92.

These are particular configurations, not universal guarantees.

### 5.5 AgentBaton detector

The authors identify recurring readiness patterns and train a lightweight detector.

Training data:
- 2,000 randomly sampled SWE-rebench V2 tasks.
- Two distinct capable models per task.
- Five-model source pool.
- 4,000 trajectories.

A Codex-based annotation process retrospectively identifies the earliest suitable handoff point.

The readiness criteria require:
- A substantive artifact.
- Real task-relevant feedback.
- Localized remaining work.

Trajectories without a qualifying point receive a no-clear-handoff label.

The detector is initialized from Qwen 3.5 2B. A Qwen 3.5 9B variant is also trained, with no clear improvement reported.

At inference time:
1. The capable model starts the task.
2. AgentBaton reads the updated trajectory after each turn.
3. It predicts HANDOFF_NOT_READY or HANDOFF_READY.
4. The first HANDOFF_READY transfers control to the efficient model.
5. The efficient model inherits the workspace and continues until termination.

### 5.6 Reported AgentBaton performance

The abstract reports:
- 11 model pairs.
- Two representative benchmarks.
- 65.9% average API-cost reduction.
- Accuracy gains of up to 8.8 percentage points over capable-only execution.

The detailed results show that accuracy preservation varies across model pairs and benchmarks.

In 12 of 22 model-pair/benchmark settings, accuracy either improves or incurs less than a 5% relative loss.

The paper also reports configurations that extend the empirical accuracy-cost Pareto frontier.

## 6. Important qualifications

1. The study uses one-time handoffs. The receiver does not hand control back to the source model.
2. The receiving model inherits the workspace and execution history.
3. Context-transfer preferences vary across source models and checkpoints.
4. The handoff detector is trained using retrospective trajectory annotations.
5. The annotation protocol uses observable task and tool evidence, not private reasoning or final verifier outcomes.
6. The evaluation is limited to software-engineering and terminal-task benchmarks.
7. Local-model serving cost is assigned zero under the reported cost convention.
8. The reported API-cost savings should not be interpreted as equivalent reductions in total infrastructure cost.
9. The paper's main contribution is cost-efficient model collaboration, not recovery from a completed incorrect attempt.
10. The study does not evaluate multiple specialized successor agents collaborating after a handoff.

## 7. What this paper has already established

The following claims cannot be presented as novel without a substantially narrower distinction:

1. One-time model-to-model handoff within a long-horizon agentic task.
2. Capable-to-efficient and efficient-to-capable handoff comparisons.
3. Handoff timing as a factor in accuracy-cost trade-offs.
4. In-context transfer of prior interaction history.
5. Structured JSONL logfile transfer of execution history.
6. Inheriting the predecessor's workspace and persistent file modifications.
7. Measuring total source-prefix plus receiver-continuation cost.
8. Comparing context-transfer methods at selected checkpoints.
9. Identifying task progress and execution feedback as handoff-readiness signals.
10. Learning a handoff-readiness detector from annotated execution trajectories.
11. Online handoff detection after each complete agent turn.
12. Evaluating handoffs across multiple model pairs and agentic benchmarks.
13. Comparing learned handoff timing with fixed-progress, fixed-turn, and per-turn routing baselines.
14. Evaluating accuracy-cost Pareto improvements from model collaboration.

## 8. What this paper does not directly evaluate

These are observations about the experimental design, not author-stated limitations.

The paper does not directly compare:
- Fresh restart against recovery by a multi-agent successor.
- A single receiving model against multiple specialized successor agents.
- Multiple successor agents that independently inspect, verify, and repair the same failed attempt.
- Alternative recovery architectures from the same first-stage checkpoint.
- Matched post-switch compute budgets across restart and multi-agent recovery.
- First-stage correctness strata as the primary basis for evaluating recovery.
- Wrong-to-right and right-to-wrong transitions under restart-versus-multi-agent recovery.
- Recovery after a completed but incorrect first attempt as a distinct experimental condition.
- Whether a multi-agent successor can recover more reliably than a single receiver given the same post-switch compute.

AgentBaton's handoff is principally a capable-to-efficient cost-saving transition after useful progress has been established. It does not directly study a failed completed attempt that requires recovery by multiple specialized agents.

## 9. Novelty implications for Handoff Intelligence

### 9.1 Claims that must be dropped

Do not claim novelty for:
- Generic model-to-model handoffs.
- One-time handoff within a long-horizon task.
- Shared-workspace continuation.
- In-context versus logfile context transfer.
- Handoff timing and readiness detection.
- Learned detection of suitable handoff points.
- Cost accounting that includes the source model's prefix.
- Accuracy-cost evaluation of handoff policies.
- The general claim that a capable model can prepare work for an efficient model to finish.

### 9.2 Implications for the original RQ1

The original RQ1 compares state handoff against fresh restart under matched post-switch budget.

AgentBaton provides:
- A capable-only baseline.
- A receiving-model-only baseline.
- Handoff executions from restored source checkpoints.
- Shared workspace and transferred context.

Therefore, the mere presence of a restart-like baseline or a shared checkpoint is not enough to distinguish the proposed study.

The remaining distinction must be the controlled recovery comparison itself: multi-agent successor recovery versus fresh restart and single-model successor recovery, with matched post-switch budgets and first-stage correctness strata.

### 9.3 Implications for the original RQ2

The original RQ2 compares no handoff, answer-only, summary, and full trace.

AgentBaton already compares:
- Full in-context interaction history.
- Structured execution history in a logfile.

Together with HSC-Bench, Handoff Tax, and Handoff Debt, this makes a generic context-transfer ablation indefensible as standalone novelty.

### 9.4 Implications for the original RQ3

The original secondary RQ3 asks whether handoff quality depends on trigger quality.

AgentBaton directly studies learned handoff readiness using task progress, artifacts, and execution feedback.

Therefore, generic learned readiness detection or progress-based handoff triggering is not novel.

A possible remaining question is whether trigger quality interacts with the choice between restart, single-model recovery, and multi-agent recovery. This remains provisional.

## 10. Remaining candidate research distinction

A possible candidate comparison is:

1. Fresh restart from the original task.
2. Single-model successor inheriting the first-stage checkpoint.
3. Multi-agent successor recovery inheriting the same checkpoint.

The branches should:
- Start from the same frozen first-stage checkpoint.
- Receive matched post-switch compute budgets.
- Include the first-stage attempt in end-to-end cost.
- Be stratified by first-stage correctness.
- Measure wrong-to-right recovery.
- Measure right-to-wrong regression.
- Separate the value of transferred state from the value of successor architecture.
- Report accuracy and cost independently.

This is a provisional candidate, not a verified novelty claim.

The study must also distinguish recovery from cost-efficient task completion. AgentBaton's capable-to-efficient handoff is not equivalent to a multi-agent recovery process after failure.

## 11. Methodological lessons

If the candidate survives the remaining audits:

1. Freeze a common first-stage checkpoint for all counterfactual branches.
2. Separate the handoff trigger from the successor architecture.
3. Compare restart, single-model continuation, and multi-agent recovery.
4. Match post-switch compute budgets.
5. Include sunk first-stage cost in end-to-end accounting.
6. Distinguish local-model inference cost from API cost.
7. Record the actual transferred workspace and context.
8. Measure both recovery and regression.
9. Report model-pair and task heterogeneity.
10. Avoid interpreting cost savings as quality improvements.
11. Preserve negative and null results.

## 12. Audit verdict

**Verdict: Major overlap with one-time model handoff, context transfer, shared-workspace continuation, learned readiness detection, and cost-efficient model collaboration. No direct evaluation of multi-agent successor recovery versus fresh restart under matched post-switch compute budgets.**

AgentBaton substantially narrows the research space. Generic claims about model handoff, context transfer, progress-based triggering, or cost-aware continuation are already established.

The remaining candidate must be framed as a controlled recovery-architecture comparison, not a generic handoff or routing method.

No novelty claim is approved at this stage.

## 13. Source

Li, J., Jiang, J., Fu, Y., Yao, J., Ye, H., Byeon, W., Belcak, P., Zhang, H., and Molchanov, P. (2026). *AgentBaton: Efficient Model Collaboration in Agentic Tasks*. arXiv:2610.35959v1.

Primary source: https://arxiv.org/html/2610.35959
