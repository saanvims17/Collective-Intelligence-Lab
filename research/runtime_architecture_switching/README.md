# Runtime Architecture Switching Research

**Working title:** Causal and Mechanism-Aware Evaluation of Runtime Architecture Switching in Multi-Agent LLM Systems

**Status:** Research design / Phase 3.1. No benchmark runs or empirical results are claimed.

## Purpose

This folder contains only the research materials for studying whether switching an ongoing single-agent LLM execution to a parallel multi-agent architecture changes task reliability, beyond the effects of continuing the original executor or restarting a fresh single-agent executor from the same captured state.

This is a separate research track from `research/agent_reliability_v1/`. Do not mix its task sets, prompts, labels, experimental results, or claims with the earlier error-dependence and collective-reliability work.

## Central research question

When an ongoing single-agent LLM execution is switched to a parallel multi-agent architecture, does the change produce an independent improvement in task reliability, and what mechanisms explain the resulting improvements or failures?

## Current three-condition design

At a predefined checkpoint, freeze an observable execution state and compare:

- **A — Continue:** continue the original C1 executor from the checkpoint.
- **B — Restart:** initialize a fresh C1 executor using the same captured state.
- **C — Switch:** initialize C2, consisting provisionally of three parallel agents and a centralized aggregator, using the same captured state.

The main contrast is C versus A (total effect of switching relative to continuation). C versus B helps distinguish architecture change from executor replacement. B versus A estimates the effect associated with restarting/replacing the executor under the specified state-restoration protocol.

## Research status and guardrails

- Runtime architecture adaptation, causal intervention evaluation, counterfactual orchestration optimization, handoff/state preservation, and multi-agent error propagation already have related prior work.
- The precise combination and experimental design remain a **candidate gap**, not a verified field-wide novelty claim.
- No empirical result is claimed.
- Do not implement the experiment until the benchmark, checkpoint, treatment protocol, resource controls, and evaluation plan are sufficiently specified.
- Distinguish observations, hypotheses, design choices, and verified findings.
- Treat repeated stochastic runs on one task as repeated measurements, not independent tasks.
- Do not pass gold answers or evaluator-only annotations to agents.
- Keep downloaded benchmark data and raw outputs out of Git unless licensing and repository policy have been checked.

## Roadmap

1. Problem and scope — provisionally established.
2. Literature and novelty audit — initial audit completed; novelty not verified.
3. Formalize contribution — in progress.
4. Causal methodology.
5. Experimental design.
6. Build experimental environment.
7. Pilot experiments.
8. Main experiments and analysis.
9. Optional adaptive switching policy.
10. Publication.

## Folder map

- `research_problem.md`: problem statement, research questions, hypotheses.
- `literature_review.md`: related-work map and novelty cautions.
- `methodology.md`: causal estimands and identification considerations.
- `architectures/c1_spec.md`: single-agent baseline specification.
- `benchmark/benchmark_plan.md`: benchmark selection and MuSiQue inspection plan.
- `experiment_design.md`: three-arm design and controls.
- `decision_log.md`: decisions, unresolved issues, and change history.
- `references.md`: papers and dataset references to verify and cite.
- `configs/`: frozen configurations after design decisions are approved.
- `data/:` local benchmark data; ignored by Git.
- `src/:` implementation, to be added only after design approval.
- `tests/:` tests, to be added with implementation.
- `results/:` experiment outputs and analysis artifacts.

## Immediate next step

Complete Phase 3.1: specify C1 precisely, including the pinned model/version, prompt, context and memory, tools, execution loop, stopping criteria, checkpoint trigger, and observable state capsule. These remain partly unresolved.