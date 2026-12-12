# Research Hypotheses

## Research Context

This research investigates how the information transferred from a first-stage single-agent attempt affects the performance of a multi-agent system after escalation.

The hypotheses are intentionally competing. The experiment must be capable of supporting either explanation, both under different conditions, or neither.

## H1 — Information Reuse Hypothesis

Transferring more information from the initial single-agent attempt improves downstream performance.

### Rationale

- The multi-agent system can reuse prior reasoning.
- Repeated work may be reduced.
- Intermediate findings may help agents decompose complex questions.
- Preserving useful state may improve answer accuracy under limited budgets.

### Prediction

Full-trace or summary handoffs will outperform a fresh restart and answer-only handoffs on at least some evaluation conditions.

## H2 — Anchoring and Error Propagation Hypothesis

Transferring excessive information from the initial attempt can negatively affect downstream reasoning.

### Rationale

- Incorrect intermediate conclusions may be inherited.
- Agents may anchor on the first attempt's answer.
- Shared reasoning may reduce independent exploration.
- A plausible but incorrect trace may propagate errors across agents.

### Prediction

Answer-only or summary handoffs may outperform full-trace handoffs, particularly when the first-stage attempt is incorrect.

## H3 — Trigger-Dependent Handoff Hypothesis (Secondary)

The best handoff strategy depends on the quality of the escalation trigger and the state of the first-stage attempt.

### Prediction

The relative performance of handoff strategies will vary across oracle, confidence-based, and self-consistency escalation conditions.

## Null Hypothesis

There is no meaningful difference in downstream performance between the handoff strategies under the preregistered experimental conditions.

## Analysis Commitments

1. Evaluate all four handoff conditions.
2. Separate cases where the first-stage answer is correct from cases where it is incorrect.
3. Report wrong-to-right and right-to-wrong transitions.
4. Report accuracy and cost separately.
5. Include first-stage sunk cost in total-cost comparisons.
6. Distinguish confirmatory analyses from exploratory subgroup analyses.
7. Report null, mixed, and negative findings without selectively changing hypotheses.

## Important Constraint

These are research hypotheses, not established findings. They must be evaluated against the literature and tested empirically.
