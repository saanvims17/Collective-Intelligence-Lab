# Experiment Protocol — Draft

**Status: NOT FROZEN. NO LIVE INFERENCE AUTHORIZATION.**

## Proposed conditions
- C0: Normal multi-agent execution, no injected failure.
- C1: Failure-injected execution without adaptive recovery.
- C2: Failure-injected execution with fixed retry/rollback rules.
- C3: Failure-injected execution with state-aware RACE recovery.

The final design may use matched execution-state forks so conditions share the same pre-intervention state. This must be implemented and validated before confirmatory experiments.

## Dataset candidates
Primary candidate: τ-bench 2.0 for stateful tool-use tasks.
Secondary candidate: MuSiQue-Ans for evidence-grounded multi-hop reasoning.
Optional later generalization: AgentBench.
Verify exact release, license, task split, evaluator, environment setup and suitability before freezing.

## Failure injection
Start with deterministic injection points: tool timeout/error; malformed tool response; missing handoff field; invalid evidence reference; contradictory structured claims; repeated no-progress state; aggregation schema/evidence violation.

Distinguish simulated failures from natural failures. Do not simulate irreversible external side effects unless the environment provides a safe sandbox/reset.

## Controls
Same local Qwen model tag and digest; same task and initial environment state; same prompts and tool permissions except where intervention explicitly changes them; fixed decoding; explicit per-task and per-condition resource budgets; evaluator labels isolated from agent inputs; preserve raw traces and failed runs.

## Baselines
No recovery; fixed retry/fallback; fixed rollback or restart where semantically safe; proposed state-aware recovery. Compare with published recovery systems when implementations and evaluation contracts are available and fair to reproduce.

## Metrics
Primary: task success after intervention.
Secondary: detection precision/recall/F1, diagnosis accuracy, recovery success, recovery-induced harm, detection latency, recovery latency, token/call overhead, evidence validity and unsupported-claim rate.

## Statistical plan
Tasks are primary sampling units. Repeated stochastic trials are nested within tasks. Use paired comparisons where the same task and pre-intervention state are forked across conditions. Report per-task results, denominators, uncertainty intervals and suitable paired tests. Determine sample size before confirmatory execution.

## Safety
No automatic retry after ambiguous post-dispatch failures. No blind retry of non-idempotent operations. Check external state before retrying uncertain tool actions. Stop when safe recovery cannot be established. Never overwrite checkpoints or raw run artifacts.

## Resource reservation semantics
The CLI preflights and reserves a worst-case budget for exactly one call per agent plus one aggregator call. The per-task ceilings must cover the sum of the configured per-call ceilings before any task request is dispatched. Every attempted HTTP generation consumes one call reservation, including an ambiguous transport failure. Output is bounded by Ollama's `num_predict`; actual input/output usage is checked against per-call and task ceilings after each response.

The current implementation does not have a verified tokenizer matching the pinned Qwen model, so exact input-token counts cannot be guaranteed before dispatch. The HTTP request-byte limit is a separate pre-dispatch guard and must not be presented as a token limit. A tokenizer-matched preflight remains a freeze requirement if exact input-token enforcement is required by the final protocol.

## Freeze requirements
Before live inference, freeze dataset release/split, sample size/seed/replicates, injection definitions, prompts, model digest/runtime, recovery policy, resource limits, stop rules, evaluators, statistical analysis and artifact retention.

A separate explicit user approval is required before benchmark generation.
