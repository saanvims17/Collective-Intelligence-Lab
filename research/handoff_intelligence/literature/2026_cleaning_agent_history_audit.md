# Literature Audit — Cleaning an Agent's History Hurts When the World Still Holds the Error

## 1. Paper identity

- Title: Cleaning an Agent's History Hurts When the World Still Holds the Error
- Authors: Egor Pakhomov, Anurag Koul, Hongjun Liu, Bo Pang, Shafiq Joty, Erik Nijkamp
- Version audited: arXiv:2611.14654v1
- Submitted: 10 November 2026
- Primary source: https://arxiv.org/html/2611.14654
- Length: 23 pages, 6 figures (arXiv record)
- Scope of this audit: full HTML paper, including methods, results, limitations, and appendices as available in the source.

## 2. Research problem

The paper studies tool-using language-model agents whose history and executable environment can disagree.

It distinguishes:
- Record (R): what the agent is shown, including task, actions, tool receipts, and reasoning.
- World (W): executable state produced by those actions, including database rows, committed values, and files.
- A frozen state: a restorable pair (R, W).
- An edit: a change to R while W remains fixed.
- A continuation: restore the edited record and world, then let a receiver model continue.

The central question is whether the effect of a history edit depends on how the record describes the world and whether the world actually contains the described effect.

The paper does not estimate how frequently record–world disagreement occurs in general use. It selects states and interventions to measure their effects once disagreement exists.

## 3. Experimental design

### 3.1 AgentCE-Bench

- 319 frozen states after a wrong value was committed to persistent state.
- States were taken approximately two-thirds through a task.
- The source trajectories came from Gemini 3.7 Flash or GPT-5.6 Luna.
- Receivers: GPT-5.5 and Claude Sonnet 5.
- Four arms:
  - O: original record, padded for length.
  - F: falsified record in which the agent's own completed action claims the correct value was set, although the world still contains the wrong value.
  - T: truthful note identifying the mistaken action, the correct value, and the still-wrong world state.
  - N: content-free neutral note matched to T in role, placement, turn count, and token count.
- Same world state across all arms.
- Same correct value disclosed by T and F.
- 24-step continuation budget.
- 638 complete four-arm blocks and 2,552 continuations.
- Recovery endpoint: share of remaining look-ahead targets holding the correct value.

Important qualification: T and F differ in channel, apparent author, placement, visibility of the wrong value, statement of remaining work, and truth. The contrast is not a fully crossed factorial design.

### 3.2 AppWorld

- Source agent: GPT-5.5.
- Frozen after a successful database-changing API call while the task remained unfinished.
- 65 task families passed the eligibility frame.
- Record factor: success receipt or failure receipt.
- World factor: database effect absent (pre-write state) or present (post-write state).
- Four cells: success/pre, failure/pre, success/post, failure/post.
- Receivers: GPT-5.5 and Claude Sonnet 5 in the primary design; six additional receivers in the expansion.
- 1,040 continuations in the primary two-receiver collection.
- 30-step continuation budget.
- Endpoint: AppWorld whole-task success.

Important qualification: the success and failure receipts differ in content as well as truth. The failure receipt explicitly says that no data changed.

## 4. Main findings

### 4.1 AgentCE-Bench

- Truthful note versus neutral note: +15.20 percentage points in recovery.
- Falsified completed action versus original record: -6.43 percentage points.
- Primary difference between the two edit effects: +21.63 percentage points.
- Neutral note versus original record: +0.44 points, unresolved.
- Most of the truthful-note gain occurred at the slot named in the note.
- On 47 states where the committed error was outside the look-ahead targets, the pooled truthful-note contrast was unresolved.

The correct value's mere presence did not explain the outcome. How the record represented the action and remaining work mattered.

The authors discuss two possible interpretations:
- A repair interpretation: the receiver notices the wrong value and fixes it.
- A map-of-remaining-work interpretation: the receiver uses the record to decide which work remains.

The targeted control rules out the strong version of the claim that the receiver was simply handed the correct answer for unnamed slots. The weaker interpretation, that the record directs attention to remaining work, remains open.

### 4.2 AppWorld

- With the database effect absent, a success receipt reduced whole-task success by 16.92 percentage points relative to a failure receipt.
- With the effect present, a success receipt increased whole-task success by 10.38 points.
- Record-by-world interaction: +27.31 points.
- The interaction was positive in all eight receivers at the reported direction; six of eight resolved positive at 97.5%, and seven at 95%.
- The authors report that a receiver may repeat a database operation when its receipt falsely says that the operation failed.

The result supports the importance of consistency between a tool receipt and the external effect. The authors do not establish a general mediation mechanism for the interaction.

## 5. What this paper pre-empts

The following cannot be claimed as standalone novelty:

1. Restoring a frozen agent history and executable environment before receiver continuation.
2. Studying whether history accurately represents persistent world state.
3. Testing how false success claims and incorrect receipts affect downstream continuation.
4. Comparing truthful and misleading history edits.
5. Measuring recovery after a predecessor has committed an incorrect persistent value.
6. Evaluating history edits using actual task outcomes rather than text-only quality.
7. Treating a history as both evidence about the past and a representation of remaining work.
8. Studying the effect of a successor receiving an inaccurate account of completed work.

The paper also explicitly positions itself relative to Handoff Debt and Do Not Restart. It is not defensible to present generic stateful handoff, restoration, or continuation as novel.

## 6. What the paper does not establish in its examined design

The paper does not directly compare:

1. Fresh restart against a successor inheriting the same failed checkpoint.
2. Single-model continuation against a multi-agent recovery team.
3. Restart, single-model recovery, and multi-agent recovery under matched post-switch compute budgets.
4. Recovery architectures stratified by first-stage correct, incorrect, and uncertain outcomes.
5. Whether multiple specialized agents detect and repair record–world inconsistencies more reliably than one successor.
6. Whether multi-agent coordination improves wrong-to-right recovery without increasing right-to-wrong regression, relative to a matched single-agent successor.
7. Whether the proposed recovery architecture changes total end-to-end cost relative to fresh restart.

These are absences in the examined design, not proof that no other publication has studied them.

## 7. Author-stated limitations

The paper identifies the following limitations:

- Truth and channel are not crossed in the AgentCE-Bench design.
- AppWorld receipts differ in content as well as truth.
- The AgentCE-Bench continuation budget binds unevenly across arms.
- The primary result relies on two receivers at different operating points.
- Most continuations inherit another model's trajectory.
- The selected edits and states are limited; the paper does not test a deployed compaction or handoff policy.
- The AgentCE-Bench gain is local, and the error-outside-look-ahead subset is unresolved.
- The AgentCE-Bench generator has not been independently audited for score-inflating regularities.
- The preregistered AppWorld analysis script did not run; the reported figures come from a reimplementation checked against a second implementation.
- The targeted control is incomplete and its primary specificity result is unresolved against its prewritten margin.

These are author-stated limitations, not inferred weaknesses.

## 8. Relationship to the Handoff Intelligence research

Direct overlap:
- Frozen checkpoint restoration.
- Receiver continuation from a predecessor's history.
- Persistent external state after an incorrect action.
- Correctness of the predecessor's account of completed work.
- Recovery measured by downstream task outcomes.

Important distinction:
- This paper manipulates the relationship between the record and the world.
- It does not compare a fresh restart, a single-model successor, and a multi-agent successor from the same failed checkpoint.
- It does not match post-switch compute across those recovery architectures.
- It does not study whether the number or specialization of successor agents changes recovery reliability.

The paper therefore substantially narrows any proposed contribution about reliable state transfer, but does not by itself settle the proposed architecture-comparison question.

## 9. Implications for the proposed research

Any future design must:
- Preserve a frozen, auditable environment state.
- Distinguish verified world effects from claims in the predecessor's history.
- Avoid treating a success receipt as proof that the external operation succeeded.
- Score actual environment state and task completion.
- Track duplicate or repeated operations.
- Separate state correctness from history wording.
- Include a single-model successor baseline if multi-agent recovery is being evaluated.
- Include a fresh-restart baseline and matched post-switch budgets.
- Include full end-to-end cost, including the initial attempt.
- Avoid claiming novelty for generic record–world consistency or history repair.

Potential future hypothesis, not an approved novelty claim:
Multi-agent recovery may improve reliability when it independently checks predecessor claims against persistent state, but its benefit must be measured against a single-model successor and fresh restart under equal post-switch compute.

## 10. Novelty verdict

This paper directly pre-empts generic claims about record–world consistency, truthful versus misleading history edits, frozen-state continuation, and downstream recovery from predecessor errors.

It does not directly establish the proposed three-way comparison among fresh restart, single-model successor recovery, and multi-agent successor recovery under matched post-switch compute budgets with first-stage correctness strata.

That remaining distinction is a candidate research gap, not verified novelty. Further literature review and feasibility analysis are required.

## 11. Source and audit notes

Primary source:
https://arxiv.org/html/2611.14654

arXiv identifier:
2611.14654v1

The audit distinguishes the paper's reported results, author-stated limitations, and observations about what its experimental design does not compare. No external summary is treated as a substitute for the primary paper.
