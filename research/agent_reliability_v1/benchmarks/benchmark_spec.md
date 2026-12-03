# CIL-RB-v1: Agent Reliability Benchmark

## Purpose
Create a new, independently versioned benchmark to study multi-agent error dependence and collective reliability. Earlier experiments motivated the question but used different tasks and conditions.

## Design principles
1. Evidence-grounded: every answer must be supported by supplied evidence.
2. Realistic but controlled: use realistic operational artifacts while retaining a defensible gold answer.
3. No answer leakage: task files contain no gold label or evaluator rationale.
4. Competing hypotheses: include plausible alternatives; the gold answer should require combining evidence, respecting scope, or recognizing uncertainty.
5. Auditable provenance: evidence items have IDs, source types, timestamps/reporting windows when relevant, and scope.
6. Balanced labels: avoid answer-position and wording patterns that permit guessing.
7. Separate dimensions: domain and reasoning failure mode are distinct axes.
8. Versioned labels: task/evidence/gold changes require a benchmark version increment and change note.

## Domains
Software engineering and incident diagnosis; supply chain and operations; scientific evidence synthesis; cybersecurity and alert triage; product experimentation and statistics; financial reporting and risk; temporal operational reasoning; data quality and measurement.

## Challenge mechanisms for expansion
- Conflicting sources with different authority
- Missing decisive evidence and justified abstention
- Temporal ordering and stale evidence
- Scope or denominator mismatch
- Aggregation reversal and subgroup effects
- Causal inference versus correlation
- Multiple weak sources versus one authoritative source
- Evidence dependencies spread across artifacts
- Near-miss distractors and plausible but unsupported explanations
- Uncertainty that should remain unresolved

Build a cross-domain matrix rather than treating domains and failure types as interchangeable. Give each task a primary and optional secondary mechanism.

## Gold-label annotation standard
For every task, identify required evidence IDs; explain why the strongest competing option is not justified; mark the support level; independently check arithmetic, chronology, and scope; ensure no unstated domain assumption is required. If two options remain defensible, revise or remove the task instead of forcing a label.

## Expansion plan
After pilot audit, expand toward approximately 100 distinct tasks, distributed across domains and challenge mechanisms. Keep a held-out test partition not used for prompt development. Consider real operational/public datasets only where ground truth and provenance are reliable. Determine replication count and sample size from pilot variance and the precision/power required for the primary metrics.

## Statistical caution
Repeated runs on one task are repeated measurements, not new independent task instances. Use task-clustered uncertainty intervals or task-level bootstrap when the benchmark is large enough. The 8-task pilot is too small for strong inferential claims.

## Change log

### CIL-RB-v1-pilot-r2 — 2026-12-03
- OPS-001: replaced the reference to an inspection-hold ledger with the actual quality-disposition and receiving records supplied in the evidence.
- FIN-001: narrowed the question from accounting revenue recognition to whether milestone 3 was complete under the supplied contract, avoiding unstated accounting-policy assumptions.
- TEMP-001: clarified that the target is the first logged successful authentication; the answer is the 06:09 confirmation, not the 06:07 credential publication.
- Updated corresponding gold rationales and required evidence IDs. No evidence artifacts were added or removed.

