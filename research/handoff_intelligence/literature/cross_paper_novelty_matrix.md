# Cross-Paper Novelty Matrix — Handoff Intelligence

## Status and interpretation

This document contains an initial seven-paper synthesis and a superseding reassessment based on thirteen completed literature audits.

It is not a systematic-review completeness claim. Six additional papers have since been audited and incorporated in the updated reassessment below. Further relevant work, including Cleaning an Agent's History Hurts When the World Still Holds the Error, remains to be audited.

No novelty claim is approved until the remaining relevant literature has been reviewed.

Legend:
- YES: directly studied in the audited paper.
- PARTIAL: related element studied, but not the complete proposed comparison.
- NO: not identified in the audited paper's examined design.
- VERIFY: insufficient evidence or pending full-paper audit.

## 1. Completed-paper coverage

| Research element | SAS/MAS Cascade (2025) | What Do Agents Communicate? (2026) | Upstream Override (2026) | Handoff Tax (2026) | Handoff Debt (2026) | Preregistered Handoffs (2026) | Query-Aware Reuse (2026) |
|---|---|---|---|---|---|---|---|
| Single-agent to multi-agent cascade | YES | NO | PARTIAL | PARTIAL | NO | NO | NO |
| Failure/quality-triggered escalation | YES | NO | PARTIAL | NO: fixed switch points | PARTIAL: interruption points | NO | NO |
| Full trajectory handoff | VERIFY | YES: communication traces | YES: upstream messages | YES | YES | PARTIAL | NO |
| Summary/compaction handoff | VERIFY | PARTIAL | PARTIAL | YES | YES | YES | YES |
| Structured handoff state | VERIFY | PARTIAL | PARTIAL | PARTIAL: compaction | YES | YES | NO |
| Trajectory removal/restart | PARTIAL | PARTIAL | YES: message removal and receiver replacement | YES | PARTIAL: repository-only | PARTIAL: single-context baseline | NO |
| Same-checkpoint comparisons | NO | PARTIAL | PARTIAL | YES | YES | NO | YES: same source paper |
| Matched post-switch compute budget | NO | NO | NO | NO | NO | NO | NO |
| Full end-to-end cost accounting | YES: cascade cost | PARTIAL | PARTIAL | YES | PARTIAL | YES: whole-workflow tokens | PARTIAL |
| First-stage correctness strata | NO | PARTIAL | YES: independently solvable cases | NO | PARTIAL: handoff-state labels | NO | NO |
| Wrong-to-right/right-to-wrong transitions | NO | YES | YES | PARTIAL | PARTIAL | PARTIAL | NO |
| Multi-agent recovery successor | YES | YES | YES: two-agent receiver | NO: model switching | YES: successor agent | YES: parallel subagents | NO |
| Fresh restart as explicit baseline | NO | NO | PARTIAL | YES | NO | PARTIAL | NO |
| Query-aware versus generic summary | NO | PARTIAL | PARTIAL | PARTIAL | PARTIAL | YES: brief/full request | YES |
| Held-out information reuse | NO | NO | NO | PARTIAL: progressive tasks | NO | PARTIAL | YES |

Caution: "NO" means not identified in the audited experimental design, not proof that no related discussion or supplementary experiment exists.

## 2. What is already established

The following are not defensible as standalone novelty claims:

1. Single-agent-to-multi-agent cascade architecture.
2. Escalation after an unsatisfactory first attempt.
3. Passing predecessor state or trajectory to a successor.
4. Comparing full context, summaries, compacted context, and context removal.
5. Comparing continuation with restart.
6. Measuring accuracy and cost separately.
7. Accounting for sunk first-stage cost.
8. Studying information loss, overload, anchoring, and harmful upstream messages.
9. Same-checkpoint comparisons of alternative handoff representations.
10. Correctness transitions and recovery after predecessor errors.
11. Structured handoff records and successor takeover.
12. Query-aware versus generic summaries and held-out information reuse.
13. Triggering escalation from partial execution evidence.
14. Preregistered evaluation and whole-workflow token accounting.

These elements may still be useful components of a study, but they cannot be presented as novel by themselves.

## 3. Original research questions: reassessment

### Original RQ1

After a single-agent first attempt, does handing over state beat a fresh restart at matched post-switch budget?

Assessment:
- The restart-versus-continuation comparison already exists in Handoff Tax.
- Same-checkpoint takeover comparisons exist in Handoff Debt.
- Cascade comparisons exist in the 2025 SAS/MAS paper.
- The precise combination of a completed failed SAS attempt, a multi-agent successor, a fresh restart, and matched post-switch budgets has not been established by the seven audits.
- SWE-Router and Do Not Restart are pending and may further narrow this distinction.

Status: CANDIDATE, NOT VERIFIED.

### Original RQ2

How much should be disclosed: nothing, answer only, summary, or full trace?

Assessment:
- Handoff Tax compares raw, compacted, and removed trajectories.
- Handoff Debt compares repository-only, raw trace, summary, and structured notes.
- What Do Agents Communicate studies message categories and ablations.
- Upstream Override manipulates message content and visibility.
- Query-Aware Reuse studies query-conditioned information loss.

Status: DROP AS A STANDALONE NOVELTY CLAIM. Retain only if a new, theoretically justified state representation is identified and shown to differ from existing representations.

### Original RQ3

Does the best handoff depend on trigger quality: oracle, confidence, self-consistency?

Assessment:
- SWE-Router uses partial trajectories to inform escalation decisions.
- Handoff Tax explicitly separates fixed switch points from adaptive trigger policy.
- Trigger-quality comparisons remain insufficiently audited.
- Oracle versus confidence versus self-consistency may be a useful controlled factor, but is not yet a verified gap.

Status: SECONDARY CANDIDATE; AUDIT SWE-ROUTER FIRST.

## 4. Hypothesis reassessment

### H1 — Reuse

Original: More state reduces wasted work and improves accuracy.

Assessment: Too broad. Existing handoff studies demonstrate that inherited context can improve efficiency, but can also harm escalation quality.

Revision needed: Define which independently verifiable state is useful to which successor, and under what failure condition.

### H2 — Anchoring

Original: Full-trace disclosure can reduce diversity and propagate errors, so partial disclosure may win.

Assessment: Broad anchoring and harmful-message propagation are already studied.

Revision needed: Avoid claiming generic anchoring novelty. Identify a measurable mechanism not covered by upstream-message and trajectory-handoff studies.

### H3 — Trigger-dependent handoff

Original: Best handoff depends on trigger quality.

Assessment: Potentially useful, but SWE-Router and adaptive escalation literature must be examined before retention.

## 5. Candidate research directions

These are research hypotheses to investigate, not approved contributions.

### Candidate A — Recovery under matched post-switch compute

Compare a fresh restart and a multi-agent recovery successor after the same completed first-stage attempt.

Required controls:
- Same first-stage checkpoint.
- Same task and initial attempt across counterfactual arms.
- Matched post-switch compute budget.
- Full end-to-end cost, including first-stage sunk cost.
- Explicit distinction between first-stage correct, incorrect, and uncertain outcomes.
- Exact scoring and paired statistical analysis.

Risk: Handoff Tax, Handoff Debt, Do Not Restart, and other takeover work may already cover substantial parts.

### Candidate B — Verified-state versus unverified-state transfer

Distinguish:
- Observed facts.
- Verified intermediate results.
- Unverified hypotheses.
- Failed actions and their evidence.
- Accepted commitments.
- Unfinished obligations.

Measure whether preserving provenance and verification status improves recovery without propagating incorrect conclusions.

Risk: Do Not Restart's commitment-frontier residual completion and Handoff Debt's structured continuation records may overlap directly.

### Candidate C — Recovery policy under uncertainty

Study when to restart, continue, or delegate based on calibrated evidence of first-stage failure and remaining recoverable state.

Potential comparisons:
- Oracle trigger.
- Calibrated confidence trigger.
- Self-consistency trigger.
- Fixed-cost or fixed-step trigger.

Risk: SWE-Router and adaptive routing literature may already cover much of the decision policy.

## 6. Mandatory pending audits

| Priority | Paper | Why it matters | Status |
|---|---|---|---|
| 1 | Do Not Restart: Residual Completion for Stateful Agent Handoffs | Direct overlap with stateful residual recovery and cost-efficient continuation | NOT AUDITED |
| 2 | SWE-Router: Routing in Multi-turn Agentic Software Engineering Tasks | Direct overlap with trajectory-aware escalation triggers | NOT AUDITED |
| 3 | Benchmarking Task Takeover Across Agent Handoffs | Direct overlap with structured handoff-state evaluation | NOT AUDITED |
| 4 | Attention Tax, Handoff Tax: A Stylised Model of When Multi-Agent LLM Systems Help | May formalize cost/attention trade-offs and architecture selection | NOT AUDITED |
| 5 | Handoff Curves: Initial Selection, Later Handoff, and Supervision Targets in Multi-turn LLM Routing | May overlap trigger and handoff policy | NOT AUDITED |
| 6 | AgentBaton: Efficient Model Collaboration in Agentic Tasks | May overlap multi-agent collaboration and transfer policy | NOT AUDITED |
| 7 | Cleaning an Agent's History Hurts When the World Still Holds the Error | May challenge restart and context-removal assumptions | NOT AUDITED |

## 7. Experimental-design constraints retained

- Paired counterfactuals from the same first-stage checkpoint.
- Matched post-switch compute budgets.
- Include first-stage sunk cost in end-to-end cost.
- Report accuracy and cost separately.
- Analyze wrong-to-right and right-to-wrong transitions.
- Distinguish first-stage correct, incorrect, and uncertain cases.
- Preregister hypotheses, exclusions, metrics, and analysis.
- Use exact scoring where possible.
- Include a strong single-agent baseline.
- Replicate on fresh task groups.
- Report uncertainty and null results.
- Preserve seeds, prompts, model versions, token counts, and execution ledger.
- Do not use live paid API calls before explicit Gate 2 approval.
- Retain the ₹1,500 ceiling unless a revised budget is approved.
- Do not modify RACE files.

## 8. Current novelty verdict

No verified novelty claim yet.

The original broad handoff-content study is substantially pre-empted by prior work. A potentially defensible direction may concern the decision and reliability of recovery from a completed failed attempt, but this remains unverified.

Do not start the paid main experiment or describe the contribution as novel in a paper, proposal, or presentation until the mandatory audits are complete.

## 9. Sources audited

1. Single-agent or Multi-agent Systems? Why Not Both? — arXiv:2505.18286.
2. What Do Agents Communicate? Characterizing Information Exchange in Multi-Agent Systems — arXiv:2605.20548.
3. When Upstream Messages Override Correct Answers — arXiv:2609.36855.
4. The Handoff Tax: Continuing Non-Native Trajectories in LLM Agents — arXiv:2608.24358.
5. Handoff Debt: The Rediscovery Cost When Coding Agents Take Over Interrupted Tasks — arXiv:2606.02875.
6. What Survives Preregistered Testing in Multi-Agent Handoffs? — arXiv:2612.04274.
7. What Gets Lost in a Handoff? Query Awareness and Information Reuse Across Questions — arXiv:2612.16320.

## 10. Audit status

This matrix is a synthesis of the seven completed audits. It is not a systematic review of all relevant work.

The next action is to audit Do Not Restart in full, then SWE-Router, then HSC-Bench. Update this matrix only after each full-paper audit is completed.


---

# Updated reassessment — thirteen completed audits

## 11. Updated audit coverage

The initial matrix above records the first seven audits. The following six audits have since been completed:

8. Do Not Restart: Residual Completion for Stateful Agent Handoffs — arXiv:2609.13800.
9. SWE-Router: Routing in Multi-turn Agentic Software Engineering Tasks — arXiv:2607.00053.
10. Benchmarking Task Takeover Across Agent Handoffs (HSC-Bench) — arXiv:2610.36523.
11. Handoff Curves: Initial Selection, Later Handoff, and Supervision Targets in Multi-turn LLM Routing — arXiv:2610.15993.
12. AgentBaton: Efficient Model Collaboration in Agentic Tasks — arXiv:2610.35959.
13. Attention Tax, Handoff Tax: A Stylised Model of When Multi-Agent LLM Systems Help — arXiv:2610.06069.

The original table and RQ assessments should now be read together with the updated coverage and verdict below. Where the updated assessment is more restrictive, it supersedes the earlier provisional conclusion.

## 12. Expanded cross-paper coverage

Legend:
- YES: directly evaluated or established in the paper.
- PARTIAL: a related component is evaluated, but not the complete proposed comparison.
- NO: not directly evaluated in the examined design.
- CONDITIONAL: established only under the paper's stated assumptions or scope.

| Research element | Do Agents Communicate? | Upstream Override | Handoff Tax | Handoff Debt | Preregistered Handoffs | Query-Aware Reuse | Do Not Restart | SWE-Router | HSC-Bench | Handoff Curves | AgentBaton | Attention Tax |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Single-agent to multi-agent cascade | NO | PARTIAL | NO | NO | PARTIAL | NO | NO | NO | NO | NO | NO | NO |
| Failure/quality-triggered escalation | NO | PARTIAL | FIXED SWITCH | INTERRUPTION | NO | NO | PARTIAL | YES: learned routing | NO | PARTIAL: learned routing | YES: readiness detector | NO |
| Full trajectory or history transfer | YES | YES | YES | YES | PARTIAL | NO | PARTIAL | NO: used for routing | PARTIAL | NO | YES | PARTIAL |
| Summary/compaction handoff | PARTIAL | PARTIAL | YES | YES | YES | YES | PARTIAL | NO | YES | NO | YES | YES |
| Structured state or residual contract | PARTIAL | PARTIAL | PARTIAL | YES | YES | NO | YES | NO | YES | NO | YES: logfile | PARTIAL |
| Explicit restart or context-removal comparison | PARTIAL | YES: message removal | YES | PARTIAL | PARTIAL | NO | NO | YES: stronger-model restart | NO | PARTIAL: initial selection | PARTIAL: model-only baselines | PARTIAL |
| Shared checkpoint or source history | PARTIAL | PARTIAL | YES | YES | YES | YES | YES | PARTIAL | YES | PARTIAL | YES | YES |
| Matched post-switch compute budget | NO | NO | NO | NO | NO | NO | NO | NO | NO | NO | NO | NO |
| Full end-to-end cost accounting | PARTIAL | PARTIAL | YES | PARTIAL | YES | PARTIAL | YES | YES | NO | YES | PARTIAL | PARTIAL |
| First-stage correctness stratification | PARTIAL | YES: independently solvable cases | NO | PARTIAL | NO | NO | NO | PARTIAL: predicted success | NO | NO | NO | NO |
| Wrong-to-right/right-to-wrong outcomes | YES | YES | PARTIAL | PARTIAL | PARTIAL | NO | NO | PARTIAL | PARTIAL | PARTIAL | PARTIAL | PARTIAL |
| Multi-agent successor recovery after failure | PARTIAL | PARTIAL: two-agent receiver | NO | PARTIAL | PARTIAL | NO | NO | NO | NO | NO | NO | NO |
| Single-model successor takeover | YES | YES | YES | YES | YES | NO | YES | YES | YES | YES | YES | YES |
| Handoff readiness or routing model | NO | PARTIAL | NO: fixed switch | NO: fixed interruption | NO | NO | NO: fixed frontier | YES | NO | YES | YES | NO |
| Context degradation versus information-transfer loss | NO | PARTIAL | PARTIAL | PARTIAL | PARTIAL | YES: information retention | PARTIAL | NO | PARTIAL | PARTIAL | PARTIAL | YES |
| Query-aware versus generic summary | PARTIAL | PARTIAL | PARTIAL | PARTIAL | PARTIAL | YES | NO | NO | PARTIAL | NO | NO | NO |
| Multiple specialized successor agents | PARTIAL | NO | NO | NO | PARTIAL | NO | NO | NO | NO | NO | NO | NO |

Important interpretation:
- "Matched post-switch compute budget: NO" means none of these audited designs directly establishes the exact proposed matched-budget comparison between fresh restart and multi-agent recovery from the same first-stage checkpoint.
- Several papers compare matched token lengths, per-step budgets, fixed checkpoints, or full-episode costs. These are not equivalent to matching the available post-switch compute across the proposed counterfactual recovery arms.
- A paper can establish a component without establishing the complete proposed experimental design.
- The table is an audit synthesis, not a claim that every supplementary experiment or appendix has been exhaustively re-coded.

## 13. Updated list of pre-empted standalone claims

The following claims are not defensible as standalone novelty claims after thirteen audits:

1. Single-agent-to-multi-agent cascade architecture.
2. Escalation after an unsatisfactory first attempt.
3. Generic transfer of predecessor state, trajectory, messages, or execution history.
4. Full-history, raw-trace, summary, compacted-context, structured-record, or context-removal comparisons.
5. Generic comparison of continuation and restart.
6. Accuracy-cost trade-offs for cascades, handoffs, or model routing.
7. Accounting for the initial model's sunk or exploratory cost.
8. Information loss, context overload, attention degradation, and harmful upstream-message propagation.
9. Same-history or same-checkpoint comparisons of handoff representations.
10. Correct-to-wrong and wrong-to-correct transitions as general evaluation concepts.
11. Structured handoff records, residual obligations, and evidence-backed continuation.
12. Query-aware versus generic summaries and held-out information reuse.
13. Trajectory-informed escalation and learned weak-model success prediction.
14. Progress-based handoff readiness detection.
15. Fixed or learned handoff timing and handoff curves.
16. One-time capable-to-efficient or efficient-to-capable model handoff.
17. Shared-workspace continuation after a model handoff.
18. Generic context-decomposition benefits from resetting context.
19. Handoff information-loss costs and context-degradation crossover analysis.
20. Summary-length and chunk-size trade-offs in decomposed execution.
21. Preregistered evaluation, paired task comparisons, and whole-workflow token accounting as general methodological contributions.

These methods may still be used in a new study. Their presence must be justified by the new research question rather than presented as novel contributions.

## 14. Updated original research-question assessment

### Original RQ1

After a single-agent first attempt, does handing over state beat a fresh restart at matched post-switch budget?

Assessment:
- Handoff Tax compares trajectory continuation and restart baselines, with sunk-prefix accounting.
- Handoff Debt evaluates successor takeover from shared checkpoints and compares multiple handoff views.
- Do Not Restart studies residual completion, preserved progress, and evidence-backed successor execution.
- HSC-Bench compares receiving models and handoff representations from shared source histories.
- AgentBaton studies one-time handoff with shared workspace and transferred execution history.
- Attention Tax compares single-agent and decomposed execution using per-step budget controls.
- SWE-Router uses trajectory-informed routing but restarts the stronger model from the original task prompt.
- Handoff Curves evaluates full-episode handoff costs and later model switching.

The complete proposed comparison remains distinct only if it tests all of the following together:
1. A completed first-stage attempt and a frozen common checkpoint.
2. A fresh-restart counterfactual.
3. A single-model successor-recovery counterfactual.
4. A multi-agent successor-recovery counterfactual.
5. Matched post-switch compute budgets.
6. Full end-to-end cost including the first-stage attempt.
7. First-stage correctness strata.
8. Recovery and regression transitions.

Status: CANDIDATE, NOT VERIFIED. The combination is not established by the thirteen examined designs, but this is not proof of novelty across the literature.

### Original RQ2

How much should be disclosed: nothing, answer only, summary, or full trace?

Assessment:
- Handoff Tax, Handoff Debt, HSC-Bench, AgentBaton, and Attention Tax all study aspects of transferred context or state.
- What Do Agents Communicate and Upstream Override study communication content, information categories, and harmful messages.
- Query-Aware Reuse studies summary relevance and information retention.
- Do Not Restart studies residual contracts, accepted progress, and open obligations.

Status: DROP AS A STANDALONE NOVELTY CLAIM.

Retain handoff representation only as a controlled factor within a distinct recovery-architecture study. Do not make a generic payload taxonomy the central contribution.

### Original RQ3

Does the best handoff depend on trigger quality: oracle, confidence, self-consistency?

Assessment:
- SWE-Router studies learned trajectory-informed weak-model success prediction.
- AgentBaton studies learned handoff-readiness detection from execution progress and evidence.
- Handoff Curves studies handoff timing and supervision targets.
- Handoff Tax isolates fixed switch points from adaptive trigger policy.
- Do Not Restart uses a supported-frontier trigger but does not optimize general routing.
- The remaining untested distinction may be the interaction between trigger quality and the choice of restart, single-model recovery, or multi-agent recovery.

Status: SECONDARY CANDIDATE, NOT VERIFIED.

A generic trigger-quality comparison is too broad. Retain this only if it is explicitly conditional on recovery architecture and first-stage correctness.

## 15. Updated hypothesis assessment

### H1 — Reuse

Original: More state reduces wasted work and improves accuracy.

Updated assessment:
- Too broad.
- Existing work demonstrates benefits and harms from inherited state.
- Structured state, residual contracts, execution logs, and summaries have already been studied.
- The relevant unresolved question is whether transferred state changes the relative recovery value of restart, single-model continuation, and multi-agent recovery.

Revised candidate:
The value of reusing a first-stage checkpoint depends on whether the checkpoint contains correct, recoverable work and on the architecture of the successor.

This is a hypothesis to test, not an established contribution.

### H2 — Anchoring

Original: Full-trace disclosure can reduce diversity and propagate errors, so partial disclosure may win.

Updated assessment:
- Generic anchoring and harmful-message propagation are already studied.
- Removing or exposing upstream messages, answer substitution, structured state, and trajectory transfer have been evaluated.
- A new study must not relabel generic message anchoring as novel.

Revised candidate:
Test whether the successor architecture changes the probability that an incorrect first-stage conclusion is preserved, corrected, or propagated.

This must be operationalized separately from generic message visibility or summary ablation.

### H3 — Trigger-dependent handoff

Original: Best handoff depends on trigger quality.

Updated assessment:
- Generic trajectory-based escalation and readiness detection are pre-empted.
- Trigger quality may remain relevant only as an interaction with recovery architecture and first-stage correctness.

Revised candidate:
Evaluate whether trigger uncertainty changes the relative utility of restarting, using one successor, or invoking multiple specialized successors.

This remains secondary and unverified.

## 16. Narrowest remaining candidate research design

The most defensible candidate to investigate is:

**Does multi-agent successor recovery provide a reliability advantage over fresh restart and single-model successor recovery when all approaches begin from the same failed first-stage checkpoint and receive matched post-switch compute?**

### Required counterfactual arms

A. Fresh restart:
- Discard the first-stage trajectory and workspace changes according to a precisely specified reset policy.
- Start again from the original task.
- Charge the first-stage attempt in end-to-end cost.

B. Single-model successor:
- Receive the frozen first-stage checkpoint and a specified state representation.
- Continue or repair the task.
- Receive the same post-switch compute budget as the other arms.

C. Multi-agent successor:
- Receive the same frozen first-stage checkpoint.
- Use explicitly defined specialized roles and coordination rules.
- Share the same post-switch compute budget.

### Required strata

- First-stage correct.
- First-stage incorrect.
- First-stage uncertain or unresolved.

The scoring protocol must establish these labels independently of the recovery-arm outcomes.

### Primary outcomes

- Final task success.
- Paired success difference between recovery arms.
- Wrong-to-right recovery rate.
- Right-to-wrong regression rate.
- Total end-to-end cost.
- Post-switch compute consumption.

### Secondary outcomes

- Duplicate work.
- Incorrectly preserved intermediate conclusions.
- Verified progress retained.
- Unresolved obligations completed.
- Coordination and orchestration overhead.
- Sensitivity to trigger quality.

### Essential controls

- Same task and first-stage execution across all branches.
- Frozen checkpoint and environment snapshot.
- Matched post-switch compute budgets.
- Identical scoring and termination rules.
- Full cost accounting, including first-stage cost.
- Multiple independent task groups.
- Multiple model configurations where feasible.
- Preregistered hypotheses and exclusions.
- Paired uncertainty estimates and null-result reporting.

This design is a candidate protocol, not an approved novelty claim. Its feasibility, benchmark validity, statistical power, and literature distinctiveness still need to be established.

## 17. Remaining literature audits

| Priority | Paper or research area | Reason | Status |
|---|---|---|---|
| Completed | Cleaning an Agent's History Hurts When the World Still Holds the Error | Record–world consistency, misleading receipts, and successor recovery | AUDITED |
| 2 | Further work on multi-agent recovery after incorrect intermediate execution | Could directly pre-empt recovery architecture comparison | NOT AUDITED |
| 3 | Relevant work on agent handoff and checkpoint recovery published after the current audits | Recency and completeness | NOT AUDITED |

The fourteen completed audits are a substantial literature review, but not a systematic-review completeness claim.

## 18. Experimental and project constraints retained

- Paired counterfactuals from the same first-stage checkpoint.
- Matched post-switch compute budgets.
- Include first-stage sunk cost in end-to-end cost.
- Report accuracy and cost separately.
- Analyze wrong-to-right and right-to-wrong transitions.
- Distinguish first-stage correct, incorrect, and uncertain cases.
- Preregister hypotheses, exclusions, metrics, and analysis.
- Use exact scoring where possible.
- Include a strong single-agent baseline.
- Replicate on fresh task groups.
- Report uncertainty and null results.
- Preserve seeds, prompts, model versions, token counts, and execution ledger.
- Do not use live paid API calls before explicit Gate 2 approval.
- Retain the ₹1,500 ceiling unless a revised budget is approved.
- Do not modify RACE files.
- Do not claim novelty before the remaining audits and a documented novelty review.

## 19. Updated novelty verdict

**No verified novelty claim yet.**

The original broad handoff-content study is substantially pre-empted. The expanded literature also pre-empts generic claims about residual completion, learned escalation, handoff readiness, shared-workspace continuation, context-degradation trade-offs, and handoff timing.

The narrowest remaining candidate is a controlled comparison of fresh restart, single-model successor recovery, and multi-agent successor recovery from the same first-stage checkpoint, under matched post-switch compute budgets and full end-to-end cost accounting, with first-stage correctness strata and recovery/regression analysis.

This combination has not been established by the fourteen audited experimental designs. That observation is not proof that the contribution is novel. The remaining literature must be reviewed, and the proposed design must be tested for feasibility and statistical power.

Do not start paid main experiments or describe the work as novel in a paper, proposal, or presentation until those gates are satisfied.

## 20. Updated audit status

- Initial audits: 7 completed.
- Additional audits: 6 completed.
- Total completed audits represented in this matrix: 14.
- Known remaining audit: none from the currently identified priority list; further relevant work may still be undiscovered.
- Other relevant work may remain undiscovered.
- Novelty status: NOT VERIFIED.
- Paid experiment status: NOT APPROVED.
- RACE modification status: PROHIBITED under the current project scope.


## 21. Fourteenth-paper addendum: record–world consistency

**Paper:** Cleaning an Agent's History Hurts When the World Still Holds the Error  
**arXiv:** 2611.14654v1  
**Audit record:** `literature/2026_cleaning_agent_history_audit.md`

### Directly pre-empted elements

- Frozen history and executable-world checkpoint restoration.
- Receiver continuation after predecessor errors.
- Truthful versus misleading descriptions of completed actions.
- Record–world consistency as a determinant of recovery.
- Incorrect success receipts and their effect on downstream actions.
- Recovery evaluation using actual task outcomes.

### Evidence-backed distinction

The paper manipulates the predecessor's record while controlling the executable world, and in AppWorld varies whether the described database effect actually exists.

Its central result is that the same type of record can help or harm depending on whether it agrees with the external state. A success receipt can be harmful when the operation did not persist and useful when it did.

The AgentCE-Bench truthful-note versus neutral-note contrast and falsified-action versus original-record contrast further show that the way remaining work is represented affects receiver continuation.

### What it does not directly compare

- Fresh restart versus single-model successor recovery versus multi-agent successor recovery.
- Those three recovery architectures from the same frozen first-stage checkpoint.
- Matched post-switch compute across all three architectures.
- First-stage correctness-stratified architecture comparisons.
- Whether multi-agent coordination improves detection and repair of record–world inconsistencies relative to a single successor.

These are observations about this paper's examined design, not proof of novelty across all literature.

### Updated implication

Any proposed recovery experiment must distinguish:
1. The actual persistent environment state.
2. The predecessor's claims about completed actions.
3. Independently verified progress.
4. Unverified conclusions and unresolved obligations.

A success receipt must not be treated as proof that an external effect occurred. Evaluation should inspect the actual environment and detect duplicate or repeated operations.

Generic record–world consistency and truthful-versus-misleading history edits are no longer defensible novelty claims.

### Status

The fourteenth audit strengthens the case for testing recovery architecture under controlled, frozen state. It does not establish that multi-agent recovery is superior to single-model recovery or fresh restart.

Novelty remains NOT VERIFIED.
