# Stateful Agent Recovery — Research Roadmap

## Phase 0 — Research Foundation
Status: In progress

- Maintain the independent research track under `research/handoff_intelligence/`.
- Establish the revised working title and research objective.
- Define the four recovery actions:
  - A — Continue with the same agent.
  - B — Roll back to an earlier checkpoint and retry.
  - C — Fresh single-agent recovery.
  - D — Three-agent team plus aggregator.
- Establish D versus C as the primary causal comparison.
- Define environment side effects as a secondary experimental factor.
- Maintain research independence from RACE.
- Preserve all unrelated uncommitted work.

Exit criteria:
- Scope, research questions, hypotheses, and roadmap agree.
- Research boundaries and approval restrictions are documented.
- No unresolved conflict between the foundational documents.

## Phase 1 — Recovery-Specific Literature Audit
Status: In progress

### 1.1 Existing literature reassessment

Reassess the existing literature against the revised research question.

Priority areas:
- Single-agent to multi-agent escalation.
- Same-agent continuation and reflection.
- Rollback and checkpoint restoration.
- Fresh-agent recovery from a shared checkpoint.
- Stateful tool-use recovery.
- Multi-agent collaboration after execution failure.
- Environment side effects and record-world consistency.
- Recovery budgets and compute matching.
- Collateral damage and duplicate operations.

### 1.2 Additional recovery-paper audits

Audit recovery-specific papers separately, including:
- AgentRewind.
- SecondChance.
- Other relevant rollback and checkpoint-recovery systems.
- Multi-agent failure recovery and architecture-switch systems.
- Stateful agent recovery benchmarks.

For every paper, record:
- Exact research question and contribution.
- Recovery actions and system architecture.
- Whether recovery uses the same agent, a new single agent, or multiple agents.
- Agent-state and environment-state checkpoint semantics.
- Whether environment side effects are retained, reset, or rolled back.
- Whether compared conditions start from identical checkpoints.
- Recovery-stage and end-to-end budget accounting.
- Whether compute is actually matched.
- Benchmark, sample size, and evaluation procedure.
- Task success, collateral damage, and recovery metrics.
- Author-stated limitations.
- Audit observations and unresolved distinctions.

### 1.3 Novelty assessment

Determine whether prior work has already compared:
- Continue versus rollback versus fresh single-agent recovery versus multi-agent recovery.
- A fresh single agent versus a three-agent team from the same stateful failure checkpoint.
- Architecture switching under matched aggregate recovery budgets.
- Recovery architecture under retained versus reset environment side effects.

Exit criteria:
- Full-text audits of the highest-priority overlapping papers.
- Evidence-backed comparison matrix.
- Explicit distinction between verified overlap, candidate novelty, and unresolved claims.
- No claim of verified novelty without sufficient literature coverage.

## Phase 2 — Benchmark and Environment Feasibility
Status: Pending

### 2.1 Benchmark candidates

Investigate AppWorld first.

Consider alternatives only where they provide a meaningful stateful recovery evaluation, including:
- SWE-bench Verified.
- Other tool-use benchmarks with restorable state and objective evaluators.

Do not select a benchmark solely because it is popular or easy to access.

### 2.2 Feasibility checks

Verify:
- Access, license, and setup requirements.
- Availability of state snapshots and restoration.
- Ability to clone one failure checkpoint into isolated recovery conditions.
- Ability to reproduce natural or controlled first-stage failures.
- Availability of independent state-based task evaluation.
- Ability to detect collateral damage and duplicate operations.
- Ability to retain and reset environment side effects consistently.
- Compatibility with all four recovery actions.
- Model and tool compatibility.
- Runtime, compute, and API requirements.

### 2.3 Local inspection

- Inspect benchmark code and state-management interfaces.
- Use local and offline checks wherever possible.
- Verify reset and cloning behavior using non-paid test fixtures.
- Do not conduct live LLM experiments during feasibility inspection.

Exit criteria:
- A selected benchmark or a documented reason to reject all candidates.
- Demonstrated checkpoint and environment isolation feasibility.
- Defined state-based evaluation procedure.
- Preliminary resource and cost estimate.

## Phase 3 — Causal Experimental Design
Status: Pending

### 3.1 Freeze experimental conditions

Define:
- Common first-stage execution.
- Failure checkpoint construction.
- A — Continue.
- B — Rollback and retry.
- C — Fresh single-agent recovery.
- D — Three-agent team plus aggregator.
- Retain versus reset environment side-effect policies.

### 3.2 State semantics

Specify separately:
- Agent context and memory.
- Execution and tool-call history.
- Environment snapshot.
- Persistent side effects.
- Checkpoint packet supplied to recovery agents.
- Rollback boundary.
- Reset boundary.

Ensure that no condition silently receives additional state or privileged information.

### 3.3 Budget matching

- Define the aggregate post-checkpoint inference budget.
- Include all three agents, coordination, and aggregation in D.
- Define equal tool-action limits.
- Record input and output tokens by model and agent.
- Include orchestration overhead.
- Distinguish exact compute matching from token-based compute proxies.
- Charge the first-stage cost to all applicable conditions.
- Report recovery-stage and end-to-end costs separately.

### 3.4 Outcomes and analysis

Freeze:
- Primary outcome: independent state-based task success.
- Primary contrast: D versus C.
- Secondary contrasts: A versus B, and D versus A and B.
- Collateral damage.
- Duplicate side effects.
- Wrong-to-right and right-to-wrong transitions.
- Valid progress preservation.
- Recovery-stage and total cost.
- Statistical tests, uncertainty intervals, exclusions, and stopping rules.

### 3.5 Preregistration

- Freeze hypotheses and primary comparisons.
- Define benchmark sampling and checkpoint selection.
- Define model versions, seeds, and configurations.
- Define sample-size and power assumptions.
- Record planned sensitivity and subgroup analyses.
- Preserve the preregistered protocol and its version identifier.

Exit criteria:
- Complete causal design.
- Benchmark and state semantics verified.
- Reviewable preregistration.
- No unresolved budget-matching ambiguity.

## Phase 4 — Offline Implementation and Testing
Status: Pending

Implement only after Phases 1–3 have passed review.

Components:
- Checkpoint capture and restoration.
- Isolated environment cloning.
- Continue recovery runner.
- Rollback recovery runner.
- Fresh single-agent recovery runner.
- Three-agent recovery runner.
- Aggregator.
- Environment side-effect retain/reset controls.
- Shared budget enforcement.
- Tool-action limits.
- State-based evaluator integration.
- Collateral-damage and duplicate-operation detection.
- Cost accounting.
- Experiment ledger and reproducibility controls.

Restrictions:
- Use mocks, deterministic fixtures, and dry runs only.
- No paid API calls.
- Do not alter the frozen protocol silently.
- Test state isolation and budget enforcement before any pilot.

Exit criteria:
- Offline tests pass.
- All four conditions execute on controlled fixtures.
- Checkpoint and environment-state equivalence are verified.
- Budget enforcement and logging are tested.
- Gate 2 methodology and budget approval is explicitly granted.

## Phase 5 — Pilot
Status: Pending

- Run a small, disjoint pilot only after Gate 2 approval.
- Measure actual token consumption and recovery-stage cost.
- Verify total cost accounting.
- Measure execution time and orchestration overhead.
- Check whether the benchmark produces enough recoverable failures.
- Check evaluator reliability.
- Check for ceiling and floor effects.
- Check for collateral-damage measurement sensitivity.
- Estimate sample-size requirements using pilot evidence.
- Assess whether the INR 1,500 budget remains feasible.

Exit criteria:
- Pilot results and limitations reviewed.
- Main experiment sample size and budget revised.
- Main-run protocol frozen.
- Explicit Gate 3 approval granted.

## Phase 6 — Main Experiment
Status: Pending

- Execute the approved preregistered protocol.
- Use paired task instances and isolated checkpoint clones.
- Preserve all configurations, environment snapshots, and outputs.
- Record model versions, seeds, token usage, tool calls, latency, and cost.
- Monitor condition-specific failures and missing data.
- Avoid unregistered changes.
- Document deviations and operational incidents.

Exit criteria:
- All planned runs completed or documented under the stopping rule.
- Experiment ledger reconciled.
- Raw outputs and evaluator results preserved.

## Phase 7 — Statistical Analysis
Status: Pending

- Evaluate the primary D-versus-C contrast.
- Analyze all four recovery actions.
- Analyze retained versus reset side-effect conditions.
- Evaluate interaction effects.
- Analyze wrong-to-right and right-to-wrong transitions.
- Compare collateral damage and duplicate operations.
- Compare recovery-stage and total end-to-end cost.
- Report effect sizes and uncertainty intervals.
- Conduct preregistered robustness and sensitivity analyses.
- Label exploratory analyses separately.
- Report null, negative, and heterogeneous findings.

Exit criteria:
- Reproducible analysis.
- Results traceable to raw experiment records.
- Claims supported by the reported evidence.

## Phase 8 — Research Paper
Status: Pending

Prepare:
- Abstract and introduction.
- Related work.
- Research questions and hypotheses.
- Benchmark and checkpoint methodology.
- Recovery architecture descriptions.
- Budget-matching methodology.
- Experimental protocol.
- Results.
- Statistical analysis.
- Discussion.
- Threats to validity.
- Limitations and future work.

The paper must distinguish:
- Architecture-switch recovery from generic SAS-to-MAS escalation.
- Environment rollback from agent-context rollback.
- Recovery-stage cost from total end-to-end cost.
- Token matching from exact compute matching.
- Confirmed results from exploratory observations.

## Phase 9 — Reproducibility and Submission
Status: Pending

- Audit source code and experiment artifacts.
- Prepare reproduction instructions.
- Document benchmark versions and licenses.
- Document model versions and configurations.
- Prepare sanitized experiment ledgers where permitted.
- Conduct independent reproduction checks where feasible.
- Obtain advisor or research-review feedback.
- Verify venue requirements and submission deadlines.
- Prepare preprint and submission materials.

## Budget

Maximum initial experiment budget: INR 1,500.

Provisional allocation:
- Pilot: INR 150.
- Main experiment: INR 1,000.
- Reserve: INR 350.

These are planning limits, not authorization to spend.

Actual allocations must be revised using measured pilot costs. If the required sample size or benchmark setup cannot fit the budget, reduce scope transparently or seek explicit approval for a revised budget.

## Approval Gates

### Gate 1 — Research and Design Review

Required before offline implementation:
- Literature audit reviewed.
- Benchmark feasibility established.
- Causal design and checkpoint semantics reviewed.
- Budget and sample-size feasibility estimated.

### Gate 2 — Pilot Authorization

Required before any live LLM API calls or paid pilot execution:
- Offline implementation tested.
- Methodology reviewed.
- Model and benchmark choices documented.
- Pilot plan and maximum spend approved explicitly.

### Gate 3 — Main Experiment Authorization

Required before main-run execution:
- Pilot results reviewed.
- Actual token usage and cost measured.
- Sample-size and statistical plan finalized.
- Main-run budget explicitly approved.

## Non-Negotiable Research Rules

1. This research track remains independent of RACE.
2. Do not modify existing uncommitted RACE files.
3. Do not stage or commit unrelated RACE work.
4. Do not conduct paid experiments before Gate 2 approval.
5. Do not start the main experiment before Gate 3 approval.
6. Do not change preregistered hypotheses after observing results without documenting the deviation.
7. Preserve paired checkpoint and environment-state evidence.
8. Do not claim exact compute matching when using token-based proxies.
9. Report null, negative, and heterogeneous findings honestly.
10. Do not claim novelty beyond what the audited literature supports.

## Current Status

Phase 0 — Research foundation and design revision.

The research scope and research questions have been revised for stateful recovery architecture.

Recovery-specific literature verification and benchmark feasibility remain in progress.

No experimental results have been generated. No paid experiments have been run.
