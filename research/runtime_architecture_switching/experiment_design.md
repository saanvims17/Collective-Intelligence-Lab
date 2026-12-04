# Initial Experimental Design

**Status:** Conceptual design. Do not run until unresolved controls are specified.

## Architecture definitions

- **C1:** one generalist LLM executor operating sequentially.
- **C2:** three parallel agents followed by a centralized aggregator.

The initial study should keep the underlying model family/version the same across C1, C2 agents, and aggregator where feasible. C2 agents may have role-specific prompts; those prompts must be frozen and documented.

## Checkpoint branching

A C1 execution reaches a predefined eligible checkpoint. The system freezes the standardized observable state S and assigns the execution to one of three conditions:

| Arm | Treatment | Purpose |
|---|---|---|
| A | Continue original C1 executor | Continuation reference |
| B | Fresh C1 executor receives same standardized state | Executor-replacement/state-restoration control |
| C | Three parallel C2 agents plus centralized aggregator receive same standardized state | Architecture-switch condition |

The exact relationship between A's retained executor context and the serialized state supplied to B/C must be specified. If A has hidden state unavailable to B/C, report this as a design limitation or redesign the executor protocol to make the state fully explicit.

## Information controls

- Same task objective and evidence across arms.
- Same checkpoint information permitted across arms.
- No access to gold answer, supporting-fact labels, or evaluator rationale.
- No additional retrieval or external evidence in one arm unless explicitly part of a separate treatment.
- Record exact prompts and context supplied to each call.

For the primary comparison, do not distribute different evidence subsets to C2 agents while giving C1 all evidence. That would confound architecture with information allocation. Specialized evidence allocation may be studied later.

## Resource controls

Two complementary comparisons are planned:

1. **Equal total resource budget:** C1 and C2 receive comparable total token/compute budgets. Candidate primary efficiency-aware comparison.
2. **Equal per-agent budget:** each C2 agent receives the same individual budget as C1; C2 may use more total resources. Secondary capability comparison.

Record actual input/output tokens, latency, model usage, retries, and monetary cost. Define how parallel wall-clock latency and total compute are both reported. Do not equate token count with compute across different model families.

## Candidate metrics

Primary candidate:
- final answer correctness, scored with the official benchmark evaluator or a prespecified normalized exact-match/F1 protocol.

Secondary:
- supporting-fact precision/recall/F1;
- evidence coverage;
- unsupported claims;
- contradiction handling;
- completion/abstention;
- latency;
- input/output tokens;
- monetary cost.

The exact primary outcome and scoring procedure must be frozen before the main study.

## Mechanism measurements

Candidate measurements:
- pairwise and joint agent error dependence;
- overlap/diversity in evidence cited;
- propagation of incorrect claims between agents;
- aggregator selection/omission errors;
- state-capsule fidelity and information loss;
- resource/latency overhead.

Do not infer causal mediation from correlations alone. Mechanism claims require controlled ablations or interventions where feasible.

## Pilot sequence

1. Inspect and validate a sample of actual MuSiQue dev records.
2. Select a small, predeclared pilot sample across hop counts/difficulty.
3. Freeze model, prompt, decoding and resource settings for the pilot.
4. Implement C1 only and verify logging/checkpoint capture.
5. Test state restoration in a fresh C1 executor.
6. Implement C2 with the same information boundary.
7. Run all three arms with repeated stochastic runs.
8. Check execution failures, scoring, ceiling/floor effects, cost, and state fidelity.
9. Revise protocol and document every change before the main experiment.

The pilot is for feasibility and variance estimation, not strong confirmatory claims.

## Statistical considerations

- Define the target population of eligible checkpoint states.
- Randomize at a clearly specified unit.
- Treat task as the sampling unit and account for repeated runs/branches within task.
- Use task-clustered uncertainty intervals or task-level bootstrap where sample size permits.
- Estimate sample size from pilot variance, desired precision/power, and a predefined minimum effect of interest.
- Report per-task results and denominators, not only pooled averages.
- Prespecify handling of API errors, malformed outputs, timeouts, and missing arms.

## Threats to validity

- Checkpoint timing may select unusually difficult or easy states.
- Fresh executor and original executor may not have equivalent internal context.
- C2 receives more aggregate compute unless explicitly controlled.
- Same-model calls may still have correlated errors.
- Benchmark artifacts may not generalize to other task domains.
- LLM-as-judge metrics may introduce evaluator bias.
- Repeated seeds do not create new independent tasks.

## Not included in the initial study

- Learned adaptive switching policy.
- Different model families across C2 agents.
- Tool-using or retrieval-augmented agents unless required.
- New benchmark construction.
- Claims about universal superiority of multi-agent systems.