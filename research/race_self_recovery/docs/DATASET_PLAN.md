# Dataset Plan

**Status:** Candidate selection only; no benchmark data is bundled.

## Primary candidate: τ-bench 2.0
Intended use: stateful multi-turn tool-use tasks where environment state and tool outcomes can be checked.

Before adoption, verify the exact release, license, task domains, environment setup, evaluator and whether deterministic reset/forking is possible. Select a narrow domain for the first pilot rather than downloading and running the entire benchmark.

Official repository: https://github.com/sierra-research/tau2-bench

Feasibility findings and integration gates: [TAU_BENCH_FEASIBILITY.md](TAU_BENCH_FEASIBILITY.md). Current conclusion: promising benchmark, but not a drop-in adapter for the existing RACE runner. The local-only user simulator, tool-call bridge, evaluator boundary, reset semantics and expanded resource budget must be implemented and tested before protocol approval.

## Secondary candidate: MuSiQue-Ans
Intended use: evidence-grounded multi-hop reasoning, handoff integrity and aggregation/evidence errors.

MuSiQue is not a general stateful tool-use benchmark. Use it only for the reasoning/evidence portion of the study.

Official repository: https://github.com/StonyBrookNLP/musique

## Optional later candidate: AgentBench
Use only if a second interactive environment is needed for generalization.

Official repository: https://github.com/THUDM/AgentBench

## Derived failure traces
Create controlled, reproducible failure traces from selected benchmark tasks. Keep:
- agent-visible task records separate from evaluator-only labels;
- normal traces separate from injected-failure traces;
- injection scenario and exact event position;
- task/environment reset state;
- ground-truth failure labels and independent evaluation outcomes.

Synthetic fixtures in this repository validate software plumbing only. They are not benchmark examples and must not be counted as research observations.

## Sampling principles
Tasks are the primary sampling units. Replicates are repeated measurements nested within tasks. Split train/development/test by task identity, not by replicate. Never expose answer keys, expected failure labels or evaluator annotations to agents.
