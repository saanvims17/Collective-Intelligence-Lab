# Research Questions and Hypotheses

## Research Focus

This study investigates which recovery action is most effective when a tool-using single-agent execution stalls or fails after interacting with a stateful environment.

The four recovery actions are evaluated from a common, frozen first-stage failure checkpoint:

- A — Continue with the same agent.
- B — Roll back to an earlier checkpoint and retry.
- C — Start a fresh single agent from the failure checkpoint.
- D — Switch to a three-agent team with an aggregator, initialized from the same failure checkpoint.

The primary comparison is D versus C. Conditions A and B provide additional recovery baselines.

A secondary factor examines whether environment side effects from the failed execution are retained or reset.

## RQ1 — Which Recovery Action Is Most Effective?

How do continuing, rollback, fresh single-agent recovery, and multi-agent architecture-switch recovery compare in state-based task success after a stalled or failed execution?

Primary comparisons:
- D versus C: multi-agent architecture switch versus fresh single-agent recovery.
- B versus A: rollback and retry versus continuing.
- D versus A and D versus B: multi-agent recovery versus the two same-agent recovery baselines.

## RQ2 — Does Architecture Switching Improve Recovery?

Does a three-agent team with an aggregator outperform a fresh single agent when both receive the same canonical failure checkpoint and operate under matched aggregate post-checkpoint inference budgets?

The multi-agent team's total budget includes all specialist agents, coordination calls, and aggregation.

## RQ3 — How Do Environment Side Effects Affect Recovery?

Does retaining versus resetting environment side effects change the relative effectiveness of the four recovery actions?

The study will distinguish:
- Agent context and execution history.
- Checkpointed environment state.
- Persistent side effects of earlier tool actions.
- The recovery information made available to each agent or team.

## RQ4 — What Are the Reliability and Cost Trade-offs?

How do recovery actions differ in:
- Collateral damage and unintended state changes?
- Duplicate or repeated side effects?
- Preservation of valid progress?
- Wrong-to-right recovery?
- Right-to-wrong regression?
- Recovery-stage and total end-to-end cost?

## Experimental Conditions

### A — Continue with the Same Agent

Continue the original agent execution from the designated failure checkpoint, retaining its ongoing context and the specified environment state.

### B — Roll Back and Retry

Restore the agent execution to a preregistered earlier checkpoint and retry.

Record separately which agent-state and environment-state components are restored. The rollback point must be fixed before observing recovery outcomes.

### C — Fresh Single-Agent Recovery

Initialize a new single-agent instance from the canonical failure checkpoint.

The agent receives the preregistered checkpoint representation and the specified environment state. It does not inherit an unrecorded live execution session.

### D — Multi-Agent Architecture-Switch Recovery

Initialize three specialized agents and an aggregator from the same canonical failure checkpoint used by Condition C.

The roles, checkpoint visibility, coordination protocol, aggregation procedure, tool permissions, and total shared recovery budget must be preregistered.

## Secondary Factor — Environment Side Effects

Two environment-state policies will be investigated:

- Retain: preserve the actual environment side effects present at the designated checkpoint.
- Reset: restore the environment to a defined earlier snapshot.

The reset boundary must be explicit. Agent-state rollback and environment-state reset are separate interventions.

The feasibility of crossing both side-effect policies with all four recovery actions must be established before preregistration.

## Hypotheses

### H1 — Architecture-Switch Recovery

Under matched recovery budgets and equivalent checkpointed environment state, Condition D will achieve a higher state-based task-success rate than Condition C.

### H2 — Recovery-Action Differences

The four recovery actions will exhibit different task-success, collateral-damage, and cost profiles.

### H3 — Side-Effect Sensitivity

The relative effectiveness of recovery actions will vary depending on whether environment side effects are retained or reset.

### H4 — Recovery Reliability

The recovery actions will differ in their rates of duplicate operations, unintended state changes, and regressions from initially correct to incorrect task states.

These hypotheses are falsifiable. No outcome is assumed in advance.

## Primary Outcome

State-based task success, determined by an independent benchmark evaluator after the recovery action terminates.

The primary treatment contrast is the paired difference in success between D and C.

## Secondary Outcomes

1. Collateral damage: unintended changes to protected or unrelated environment state.
2. Wrong-to-right transitions: initially incorrect task states that become correct.
3. Right-to-wrong transitions: initially correct task states that become incorrect.
4. Recovery-stage cost.
5. Total end-to-end cost, including the failed first attempt.
6. Duplicate or repeated side effects.
7. Valid progress preserved.
8. Tool-action efficiency.
9. Wall-clock completion time.
10. Multi-agent coordination and aggregation overhead.

## Analysis Principles

- Use paired comparisons wherever conditions originate from the same first-stage execution.
- Independently label the pre-recovery checkpoint state.
- Analyze initially incorrect and initially correct checkpoints separately where applicable.
- Report recovery and regression rates separately.
- Analyze environment-side-effect policy as an explicit experimental factor.
- Report effect sizes and uncertainty intervals, not only statistical significance.
- Report recovery-stage and end-to-end costs separately.
- Do not claim exact compute matching if only token-based estimates are available.
- Preregister primary contrasts, exclusions, sample size, and statistical tests.
- Report null, negative, and heterogeneous findings.

## Null Hypotheses

- H0-1: There is no statistically meaningful difference in task success between D and C under the preregistered matched-budget conditions.
- H0-2: There are no statistically meaningful differences in task success among the four recovery actions.
- H0-3: Environment side-effect policy does not interact with recovery action.
- H0-4: There are no statistically meaningful differences in collateral damage, regression, or cost among recovery actions.

A null result will be reported without reframing it as evidence of improvement.

## Scope Boundaries

This study is about recovery architecture in stateful tool-using agents.

It is not primarily:
- A taxonomy or ablation of handoff message content.
- A general comparison of single-agent and multi-agent task solving from the beginning of a task.
- A study of escalation-trigger optimization.
- A study of model-size routing.
- A RACE experiment.

Handoff representation, trigger quality, and specialist-role design may be investigated in later controlled extensions, but they must not confound the primary recovery-action comparison.
