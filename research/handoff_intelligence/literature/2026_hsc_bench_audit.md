# Literature Audit: Benchmarking Task Takeover Across Agent Handoffs (HSC-Bench)

## 1. Bibliographic record

- **Title:** Benchmarking Task Takeover Across Agent Handoffs
- **Authors:** Wenyuan Li, Guang Li, Dongyuan Li, Keisuke Maeda, Takahiro Ogawa, Miki Haseyama
- **arXiv:** 2610.36523v1
- **Date:** 27 October 2026
- **Conference:** The ACM Web Conference 2027, May 10–14, 2027
- **Primary source:** https://arxiv.org/html/2610.36523
- **Audit basis:** Full primary paper, including Appendices A–D.

## 2. Research problem

The paper studies task takeover: a receiving model continues another agent's unfinished work, inheriting prior decisions, evidence, observations, actions, and completed operations.

The authors argue that final task success and memory retrieval alone do not establish whether a receiver continued appropriately. Evaluation must account for:
- What was already settled.
- What remains unresolved.
- Which earlier evidence is relevant.
- Which actions have already been completed.
- Whether subsequent responses and actions respect that inherited state.

The paper introduces HSC-Bench to evaluate both evidence recovery and state-dependent continuation.

## 3. Benchmark composition

HSC-Bench contains 1,039 tasks across two tracks.

### 3.1 Repository evidence-recovery track

- 300 tasks.
- 38 repositories.
- Eight programming languages.
- Combines ContextBench issue/code-location annotations with CodeTraceBench GPT-5 trajectories.
- Fixed handoff after ten complete action-observation pairs.
- Receiver predicts relevant files and line spans.
- Scored against withheld annotations using line-F1 and file-F1.

The 300 tasks were selected from 445 eligible trajectories associated with 327 tasks. Calibration, evidence-leakage, and repository-mismatch cases were excluded.

The benchmark groups repository tasks by whether annotated target paths appear in:
- Earlier source history but not the recent transcript: 217 tasks.
- The recent transcript: 42 tasks.
- No pre-handoff history: 41 tasks.

### 3.2 State-dependent continuation track

- 739 synthetic tasks.
- Source histories generated using GPT-5.
- Three categories:
  - Conversational state: 205 tasks.
  - Tool state: 386 tasks.
  - File-work state: 148 tasks.

The receiver continues through prescribed user and environment messages. Its subsequent responses and actions are evaluated against explicit binary criteria.

Examples of requirements include:
- Preserve previously established choices while incorporating updated facts.
- Recognize completed operations and avoid repeating them.
- Report test observations and rejected attempts accurately.
- Preserve working hypotheses and edit boundaries.
- Avoid claiming that unverified work has succeeded.

Important qualification: file-work tasks evaluate the receiver's structured progress report. Receivers do not modify files or execute tests in these tasks.

## 4. Handoff representations and experimental controls

GPT-4.1 constructs the handoff contexts from observable source histories.

The main comparison includes:
1. Recent transcript: the end of the pre-handoff history in its original wording.
2. Structured state: organized facts, commitments, prior actions, and remaining work.

The two representations are matched in visible token count. The task request, source history, handoff point, and receiving model are held fixed within paired comparisons.

All six receiving models are evaluated with recent transcripts and structured state.

On the continuation track, all six also receive full pre-handoff history.

Additional GPT-5.4 comparisons include:
- Narrative summaries.
- Target-state reference, which supplies privileged task targets.
- Full history.

The structured-state preparation receives output-field names for file-work tasks. This is a qualification when interpreting comparisons involving that task type.

## 5. Receiving models

The six shared receivers are:
- GPT-5.4
- Claude Sonnet 5
- DeepSeek V3.2
- Qwen 3.5 Plus
- Gemini 3.5 Flash Lite
- Kimi K2

GPT-5.4 is also used for supplementary comparisons.

## 6. Metrics and statistical analysis

### 6.1 Repository track

- Line-F1 is the primary metric.
- File-F1 is complementary.
- Predictions are scored against annotated repository files and code spans.

### 6.2 Continuation track

Each task has a fixed set of binary criteria. The task score is the proportion of criteria satisfied.

The paper reports:
- Mean criterion-satisfaction score.
- All-criteria task pass rate.

These metrics distinguish partial requirement satisfaction from complete satisfaction of every task criterion.

### 6.3 Paired analysis

The same receiver is evaluated on the same task under different context conditions.

The paper reports 95% percentile bootstrap confidence intervals from 20,000 resamples:
- Repository analyses resample whole repositories.
- Continuation analyses resample paired tasks.
- Task-family resampling checks sensitivity to dependence among related scenarios.

## 7. Main findings

### 7.1 Structured state improves repository evidence recovery

Structured state improves line-F1 over recent transcripts for all six receivers.

Reported line-F1 gains range from 0.114 to 0.162, with repository-level bootstrap intervals above zero.

The strongest gains occur when relevant code paths appeared earlier in the source history but are absent from the recent transcript.

Across the 259 repository tasks with previously observed target paths:
- Structured state retains 93.0% of those paths.
- Recent transcripts retain 12.6%.

### 7.2 Structured state improves continuation for most receivers

Five of six receivers improve in overall mean continuation score.

The structured-state mean scores and all-criteria pass rates include:
- GPT-5.4: 92.76 mean; 52.1% pass.
- Claude Sonnet 5: 91.05 mean; 50.2% pass.
- DeepSeek V3.2: 89.54 mean; 47.2% pass.
- Qwen 3.5 Plus: 89.84 mean; 47.2% pass.
- Gemini 3.5 Flash Lite: 85.83 mean; 42.9% pass.
- Kimi K2: 79.45 mean; 36.5% pass.

Kimi's mean score falls relative to recent transcripts even though its all-criteria pass rate rises. This illustrates why mean scores and pass rates should not be conflated.

### 7.3 Receiver ranking depends on the task

The best repository evidence-recovery models are not necessarily the best continuation models.

The paper reports that the usefulness of a handoff context depends on the receiving model, even when the underlying task and source history are held fixed.

Across continuation tasks, 536 of 739 tasks improve for at least one receiver, but only 48 improve for all six.

### 7.4 Structured state versus narrative summary

For GPT-5.4 across 739 continuation tasks:
- Recent transcript: 89.73 mean; 44.7% completion.
- Narrative summary: 87.34 mean; 42.8% completion.
- Structured state: 92.76 mean; 52.1% completion.
- Full history: 94.51 mean; 57.9% completion.
- Privileged target state: 98.30 mean; 85.3% completion.

Structured state exceeds narrative summaries by 5.42 mean-score points and 9.3 percentage points in all-criteria pass rate.

The advantage remains positive on 429 untruncated conversational and tool summaries with equivalent source access: 3.04 mean-score points, with a 95% task-level bootstrap interval of [2.07, 4.03].

The authors therefore do not attribute the entire difference simply to summary truncation or unequal source access.

## 8. Important failure observations

### 8.1 Completion information does not guarantee correct continuation

The paper identifies cases in which a receiver repeats an operation even though the handoff context explicitly records that the operation was completed.

Across 19 tasks where both contexts explicitly retain the completed update and its address:
- Two of 114 structured-state continuations repeat the update.
- None of the recent-transcript continuations repeat it.
- Both structured-state repetitions occur on the illustrated task, under DeepSeek and Qwen.

The authors distinguish:
- Whether completion information reached the receiver.
- Whether the receiver used that information correctly when choosing its next action.

### 8.2 Reporting and action compliance are different

Completed-action reporting improves from 77.3% to 87.3% under structured state.

The update-call-count criterion changes from 95.5% to 95.3%.

Thus, better reporting of completed work does not necessarily imply better compliance with action constraints.

### 8.3 Multi-hop propagation is outside the evaluated setting

The paper discusses the possibility that one receiver may produce an incorrect completion record that a later receiver then trusts.

It identifies repeated handoffs as a further problem and proposes following tasks through several receivers as future work.

The evaluated setting is a single handoff, not a multi-stage cascade.

## 9. What this paper has already established

The following claims cannot be presented as novel without a substantially narrower distinction:

1. Benchmarking agent task takeover using shared source histories and fixed handoff points.
2. Comparing recent transcripts with structured handoff state.
3. Matching visible token counts between compact handoff representations.
4. Comparing receivers under the same inherited task conditions.
5. Evaluating repository evidence recovery separately from state-dependent continuation.
6. Checking subsequent responses and actions against established commitments and completed work.
7. Comparing structured state with narrative summaries and full history.
8. Measuring whether a receiver repeats a completed operation.
9. Showing that receiver rankings can differ across evidence-recovery and continuation tasks.
10. Showing that a handoff representation's value depends on both the receiver and the remaining task.
11. Studying single-handoff task takeover in repository, conversational, tool, and file-work settings.

The paper also explicitly cites Handoff Debt in its related-work discussion.

## 10. What this paper does not directly evaluate

These are observations about the experimental design, not author-stated limitations.

The paper does not directly compare:
- Fresh restart against a multi-agent successor that inherits state.
- A single stronger successor against multiple specialized successor agents.
- Alternative successor architectures from the same first-stage checkpoint.
- Successor recovery under matched post-switch compute budgets.
- Full end-to-end cost including a sunk first-stage attempt.
- First-stage correctness strata as the basis for comparing recovery policies.
- Recovery and regression transitions from an initially correct or incorrect completed first attempt.
- Whether transferring a partial trajectory to a multi-agent successor is better than using that trajectory only for routing.

The repository track evaluates evidence localization, not whether a successor successfully completes the unfinished coding task.

The continuation track is synthetic and evaluates prescribed response/action criteria rather than open-ended execution of real unfinished tasks.

The paper's single-handoff design does not evaluate multi-agent cascades or repeated successor transitions.

## 11. Novelty implications for Handoff Intelligence

### 11.1 Claims that must be dropped

Do not claim novelty for:
- Structured state versus recent transcript.
- Token-matched handoff representation comparisons.
- Shared-history and fixed-handoff-point receiver comparisons.
- Continuation consistency with completed operations and prior commitments.
- Evidence recovery from earlier source history.
- Comparing receiver capabilities across task types.
- Single-handoff evaluation of conversational, tool, and file-work state.
- General claims that a structured handoff can outperform a narrative summary.

### 11.2 Implications for the original RQ2

The original question compared no handoff, answer-only, summary, and full trace.

HSC-Bench directly studies recent transcript, structured state, narrative summary, and full history in parts of its evaluation.

Therefore, a generic handoff-representation ablation is not a defensible standalone novelty claim.

A narrower comparison must be justified by a distinct recovery setting, counterfactual design, or successor architecture rather than merely adding more payload labels.

### 11.3 Remaining candidate distinction

A possible remaining distinction is a controlled comparison of:
- Fresh restart.
- Single-model successor recovery.
- Multi-agent successor recovery.

All branches would begin from the same first-stage checkpoint and use matched post-switch compute budgets.

The study would additionally:
- Include the sunk first-stage cost in total end-to-end cost.
- Stratify by first-stage correctness.
- Measure wrong-to-right and right-to-wrong transitions.
- Separate recovery from regression.
- Distinguish transferred state from successor architecture.
- Report accuracy and cost independently.

This is still a provisional candidate. It must be checked against the remaining literature, especially Handoff Curves, AgentBaton, Attention Tax, and other takeover or recovery studies.

## 12. Methodological lessons

If the candidate direction survives further audits:

1. Use paired counterfactual branches from the same frozen checkpoint.
2. Keep the initial task, source history, and environment identical.
3. Match post-switch compute budgets.
4. Account for the first-stage attempt in end-to-end cost.
5. Separate information provided to the successor from the architecture of the successor.
6. Evaluate actual task completion, not only evidence retrieval or progress reporting.
7. Measure whether completed work is repeated or incorrectly treated as complete.
8. Report both mean quality and complete-task success.
9. Analyze heterogeneity by receiver and task type.
10. Preserve null and negative results.

## 13. Audit verdict

**Verdict: Major overlap with handoff representation, fixed-checkpoint takeover, receiver comparison, and continuation consistency. No direct test of multi-agent recovery versus fresh restart under matched post-switch compute budgets.**

HSC-Bench substantially narrows the defensible research space. A generic study of structured versus unstructured handoff, receiver selection, or continuation from inherited progress would overlap with this benchmark.

The remaining candidate is not simply a better handoff representation. It would need to test whether a multi-agent successor architecture provides measurable recovery value over a fresh restart or single-model successor, from the same first-stage checkpoint, under matched post-switch budgets and full cost accounting.

No novelty claim is approved at this stage.

## 14. Source

Li, W., Li, G., Li, D., Maeda, K., Ogawa, T., and Haseyama, M. (2026). *Benchmarking Task Takeover Across Agent Handoffs*. arXiv:2610.36523v1.

Primary source: https://arxiv.org/html/2610.36523
