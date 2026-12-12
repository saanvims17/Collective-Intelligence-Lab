# Research Scope

## Working Title

Which Recovery Action? A Causal Comparison of Continue, Rollback, and Architecture Switch for Stalled Tool-Using Agents

## Research Domain

Stateful Agent Recovery: the study of how tool-using agents recover from stalled or failed executions, and how recovery architecture, checkpoint restoration, and environment side effects affect task success, reliability, and cost.

This is an independent research track within the CIL repository. It is not an extension or sub-experiment of RACE.

## Research Objective

Determine whether changing the execution architecture from a single agent to a coordinated multi-agent team is an effective recovery action after a stalled or failed tool-using execution.

The study will compare four recovery actions from a common, frozen failure checkpoint:

1. Continue with the same agent.
2. Roll back to an earlier checkpoint and retry.
3. Initialize a fresh single agent from the failure checkpoint.
4. Initialize a three-agent team and aggregator from the same failure checkpoint.

The primary causal comparison is between fresh single-agent recovery and multi-agent recovery. Continue and rollback provide additional recovery baselines.

A secondary experimental factor will examine whether environment side effects from the failed execution are retained or reset.

## Core Research Questions

- RQ1 — Recovery action: How do continuing, rollback, fresh single-agent recovery, and multi-agent architecture-switch recovery compare in their ability to complete stalled or failed stateful tasks?
- RQ2 — Architecture switch: Does a three-agent team with an aggregator outperform a fresh single agent when both recover from the same failure checkpoint under matched recovery budgets?
- RQ3 — Environment side effects: Does retaining versus resetting environment side effects change the relative effectiveness, reliability, or cost of each recovery action?
- RQ4 — Recovery trade-offs: How do recovery actions differ in collateral damage, duplicate operations, preservation of valid progress, and total end-to-end cost?

## Experimental Conditions

All conditions originate from the same first-stage single-agent execution and its recorded failure checkpoint. Each recovery condition must run in an isolated environment clone.

### A — Continue with the Same Agent

The original agent execution continues from its failure checkpoint, retaining its ongoing context and the defined environment state.

### B — Roll Back and Retry

The agent's execution state is restored to a preregistered earlier checkpoint, and the agent retries from that point.

The rollback checkpoint must be defined before execution. The experiment must record which agent-state and environment-state components are restored. Rollback must not be treated as synonymous with resetting the entire environment.

### C — Fresh Single-Agent Recovery

A new single-agent instance resumes from the canonical failure checkpoint. It receives the preregistered recovery information and the corresponding environment state, without inheriting an unrecorded live session.

This is the primary single-agent control.

### D — Multi-Agent Architecture-Switch Recovery

A three-agent team and an aggregator resume from the same canonical failure checkpoint used by Condition C.

The three agents must have preregistered roles, access to a controlled representation of the checkpoint, and a defined coordination and aggregation protocol.

This is the primary treatment.

## Secondary Factor — Environment Side Effects

The study will investigate two environment-state policies:

- Retain: preserve the actual environment side effects present at the designated recovery checkpoint.
- Reset: restore the environment to a defined earlier snapshot, with the reset boundary and retained task information explicitly documented.

The side-effect policy must be operationally defined for every recovery condition. Agent context, execution history, environment state, and external side effects must be logged separately.

For rollback, the agent-state rollback point and environment-state policy must be specified independently. Any resulting mismatch between the agent's knowledge and the actual environment must be recorded and treated as an experimental condition, not silently corrected.

The feasibility of applying both side-effect policies consistently across all four recovery actions must be established before preregistration.

## Primary Hypotheses

### H1 — Architecture-Switch Recovery

Under matched recovery budgets and equivalent checkpointed environment state, multi-agent recovery will achieve a higher task-success rate than fresh single-agent recovery.

### H2 — Recovery-Action Differences

Continue, rollback, fresh single-agent recovery, and multi-agent recovery will exhibit different success, cost, and collateral-damage profiles.

### H3 — Side-Effect Sensitivity

The relative effectiveness of recovery actions will depend on whether environment side effects from the failed execution are retained or reset.

### H4 — Recovery Reliability

Recovery actions will differ in their rates of unintended state changes, duplicate operations, and regressions from initially correct to incorrect task states.

These are hypotheses to test, not expected findings. Null results and contradictory findings will be reported.

## Experimental Principles

1. Paired counterfactual comparisons from a common first-stage execution.
2. Identical task, first-stage checkpoint, and benchmark instance across paired recovery conditions.
3. Isolated environment clones to prevent cross-condition contamination.
4. Explicit separation of agent state, execution history, environment state, and side effects.
5. Matched aggregate post-checkpoint inference budgets for the primary C-versus-D comparison.
6. The multi-agent team's shared budget includes all three agents and the aggregator.
7. Equalized tool-action limits and documented termination rules.
8. First-stage execution cost included in total end-to-end cost for every condition.
9. Recovery-stage cost reported separately from total cost.
10. Independent state-based task evaluation.
11. Measurement of collateral damage and duplicate or repeated side effects.
12. Wrong-to-right and right-to-wrong transition analysis, based on independent pre-recovery labels.
13. Preregistered primary outcomes, hypotheses, comparisons, and statistical tests.
14. Reproducible configurations, model versions, seeds, environment snapshots, and experiment ledgers.

Token matching alone must not be described as exact compute matching. If provider FLOPs or equivalent compute measurements are unavailable, the study must disclose the compute proxy and its limitations.

## Primary Metrics

- State-based task success.
- Collateral damage: unintended changes to protected or unrelated environment state.
- Total end-to-end cost, including the failed first attempt.
- Recovery-stage cost.
- Wrong-to-right transitions.
- Right-to-wrong transitions.

## Secondary Metrics

- Valid progress preserved.
- Duplicate or repeated side effects.
- Tool-action efficiency.
- Recovery latency and wall-clock time.
- Multi-agent coordination and aggregation overhead.
- Recovery success relative to additional recovery cost.

## Dataset and Benchmark Direction

AppWorld is the leading candidate for the initial feasibility investigation because the study requires stateful tool interactions and programmatic evaluation of environment state.

SWE-bench Verified and multi-hop QA benchmarks may be considered as alternatives or secondary evaluations, but they must not be selected merely because they are familiar or readily available.

Before selecting a benchmark, verify:

- Availability and licensing.
- Ability to snapshot and restore environment state.
- Ability to clone a common failure checkpoint into isolated conditions.
- Availability of objectively scored task outcomes.
- Ability to detect collateral and duplicate side effects.
- Natural or reproducible first-stage failures.
- Compatibility with the four recovery actions.
- Compute, API, and setup requirements within the approved budget.

No benchmark is considered selected until this feasibility review is complete.

## Budget Constraint

Maximum initial experiment budget: INR 1,500.

A small pilot must establish actual token consumption, recovery budgets, environment costs, and expected sample size before the main experiment is proposed.

No budget increase is assumed.

## Execution Restrictions and Approval Gates

- No live LLM API calls or paid experiment execution before explicit Gate 2 approval.
- Gate 2 requires review of the finalized methodology, benchmark, model choices, budget, and pilot plan.
- Main-run execution requires a separate Gate 3 approval after pilot results and actual costs are reviewed.
- Until those approvals, work is limited to literature review, design, benchmark inspection, offline analysis, and mock or local feasibility checks.

## Independence Requirements

- Maintain separate research questions, hypotheses, literature review, methodology, datasets, experiment records, analysis, and paper.
- Do not present RACE findings as evidence for this study.
- Generic CIL infrastructure may be reused where appropriate, with dependencies documented.
- Do not modify RACE files or unrelated uncommitted RACE work.

## Novelty Status

The candidate contribution is a controlled causal comparison of recovery actions, particularly fresh single-agent recovery versus three-agent architecture-switch recovery, from a shared stateful failure checkpoint under matched recovery budgets and controlled environment-side-effect conditions.

Prior work already studies continuation, rollback, restart, stateful handoff, SAS-to-MAS escalation, and recovery from shared checkpoints individually or in overlapping combinations.

The novelty of the proposed intersection is not yet verified. A broader recovery-specific literature audit and benchmark feasibility review are required before claiming a confirmed research gap.

## Current Status

Research design revision following the initial handoff-intelligence literature review.

No experimental results have been generated. No paid experiments have been run.
