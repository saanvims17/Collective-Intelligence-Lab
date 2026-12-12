# Handoff Intelligence

## What Should an Escalation Carry? Handoff Content in Single-to-Multi-Agent Cascades

Handoff Intelligence is an independent research domain within the Collective Intelligence Lab (CIL).

It investigates how information transferred from an initial single-agent attempt affects the performance of a multi-agent system after escalation.

## Research Focus

The project studies four handoff strategies:

1. Restart — provide no first-stage state.
2. Answer-only — transfer the first-stage answer.
3. Summary — transfer a structured summary of the first-stage attempt.
4. Full trace — transfer the complete first-stage execution trace.

The central objective is to determine when preserving prior work helps, when it creates anchoring, and how these effects influence accuracy and cost.

## Research Questions

See [research_scope.md](research_scope.md).

## Repository Structure

- `literature/` — literature review and research gap analysis.
- `methodology/` — experimental protocol and preregistration.
- `src/` — implementation.
- `datasets/` — dataset documentation and sampling manifests.
- `experiments/` — configurations, execution records, and ledgers.
- `analysis/` — statistical analysis and visualizations.
- `tests/` — unit and integration tests.
- `paper/` — manuscript and supplementary material.

## Research Independence

This project is separate from RACE and other CIL research tracks. Generic infrastructure may be reused when documented. Research-specific evidence and results must remain independently attributable.

## Execution Policy

No live API calls or paid experiment runs before explicit Gate 2 approval of the methodology and budget.

## Current Status

Phase 0: Research scope and repository setup.
