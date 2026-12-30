# Initial Experimental Design

**Status:** Provisional design. Do not run confirmatory experiments until unresolved controls are specified and the protocol is frozen.

## Architecture definitions

- **C1:** one generalist LLM executor operating sequentially.
- **D / parallel-replica architecture:** three independent, identically configured C1 replicas followed by a centralized aggregator. The replicas are not role-specialized; disagreement and evidence diversity are measured outcomes, not guarantees.

The same pinned model family/version should be used across C1, all D agents, and the aggregator where feasible. Model ID, prompts, decoding parameters, and reasoning settings must be recorded and frozen for confirmatory execution.

## Four experimental conditions

| Arm | Treatment | Purpose |
|---|---|---|
| **A — Continue** | Original C1 executor continues its existing execution | Operational continuation baseline |
| **B — Restart** | Fresh C1 starts from the original task and fixed evidence | Restart baseline |
| **C — Resume** | Fresh C1 receives the captured checkpoint | Primary control |
| **D — Switch** | Three identically configured parallel C1 replicas receive identical checkpoint copies; centralized aggregator combines their structured outputs | Primary treatment |

**Primary contrast: D versus C.** A and B are secondary operational baselines.

The D treatment is an architecture package. The primary comparison does not isolate the effects of parallelism, agent count, or aggregation individually.

## Checkpoint branching

1. Load a benchmark task and fixed evidence package.
2. Execute the predefined initial C1 procedure.
3. Pause at a predetermined intervention point.
4. Capture and validate the observable checkpoint.
5. Store the checkpoint immutably and record its SHA-256 hash.
6. Create isolated execution branches.
7. Run A, B, C, and D according to their definitions.

C and all three D agents must receive identical checkpoint information. A continues the original executor; B restarts from the original task. Do not redefine A or B as checkpoint-resumption conditions.

## Randomization and execution isolation

- Create and hash-verify the initial checkpoint before assigning execution order.
- Randomize A, B, C, and D condition blocks independently within each task using an execution-order seed separate from the task-sampling seed.
- Use the deterministic sha256_rank_v1 ranking rule specified in methodology.md; record the algorithm version, seed, scheduled order, and actual order on successful and failed runs.
- Treat D's three parallel replicas followed by aggregation as one indivisible condition block.
- Preserve A's original executor and complete history. B receives the original task. C and D receive the same immutable checkpoint.
- In the proposed Protocol 1.4 mode, C/D requests are rebuilt from the task and latest validated observable state; A retains its original stateful history. This distinction is part of the treatment definition and must be validated before execution.

## Information controls

- Same task objective and fixed evidence package across conditions.
- No gold answers, supporting-fact labels, or evaluator rationale in agent contexts.
- No additional retrieval or external evidence in one arm unless explicitly introduced as a separate treatment.
- Record exact prompts, checkpoint serialization, and context supplied to each call.
- Keep D agents' contexts isolated; do not allow agent-to-agent communication before aggregation.
- Preserve all three raw agent responses for mechanism analysis.

The aggregator receives the original task, permitted checkpoint, and structured outputs from all three agents. Its procedure and prompt must be fixed before confirmatory execution. It must assess evidence rather than blindly selecting a majority answer.

## Resource controls

Primary regime:
- C receives one continuing executor and a serial allowance of **3s + 1 calls**, where s is the fixed number of steps allocated to each D agent.
- D receives three independent agents with s calls each, followed by one aggregator call: **3s + 1 calls in total**.
- C and D have identical aggregate input-token and output-token ceilings, and the same model and per-call input/output caps.
- The initial C1 call that creates the checkpoint is pre-treatment: it is excluded from both post-checkpoint pools but remains in the global API spend ledger. A/B diagnostic calls are also outside the matched C/D pools but remain in the global spend ledger.
- The D input/output pool is shared atomically by D1, D2, D3, and the aggregator. C has a separate pool with the same ceilings.
- Count the checkpoint separately each time it is supplied to a D agent. Count aggregator input, including all agent responses.
- For the local Ollama pilot, enforce the serialized-request byte ceiling before dispatch, reserve the configured maximum input/output tokens in the condition pool, and reconcile against Ollama-reported `prompt_eval_count` and `eval_count`. Do not use the OpenAI Responses input-token-count endpoint for local inference.
- The local Ollama path does not use a separate Responses input-token-count preflight request. Record local request-byte checks, generation latency, and end-to-end condition timings separately.
- Include actual input/output tokens, calls, retries, local-compute cost treatment, and wall-clock latency in the ledger. Reasoning-token usage should be recorded only if the local runtime exposes a trustworthy measure.

This call-allocation rule gives C the same total number of model-call opportunities as D, but serially rather than in parallel. Equal token ceilings and call opportunities do not imply identical internal computation. Report actual usage and latency; do not claim equal FLOPs or equal computational effort. A cost-matched sensitivity analysis is secondary if budget permits.

## Candidate metrics

**Primary**
- Final answer correctness using the benchmark's official evaluator or a prespecified normalized scoring procedure.

**Secondary**
- evidence coverage and grounding;
- supporting-evidence precision/recall/F1 where annotations support it;
- unsupported claims;
- abstention and answerability handling;
- latency;
- input/output/reasoning tokens;
- monetary cost.

## Mechanism measurements

- individual accuracy of each D agent;
- pairwise and joint agent error dependence;
- evidence overlap and diversity;
- propagation of incorrect claims;
- correct minority opinion preservation;
- aggregator selection, omission, and answer-change errors;
- checkpoint/state-capsule fidelity;
- resource and latency overhead.

Do not infer causal mediation from mechanism correlations alone. Mechanism claims require controlled ablations or interventions where feasible.

## Pilot sequence

1. Inspect and validate actual benchmark records and licenses.
2. Freeze a small pilot sample using a documented random seed and sampling rules.
3. Freeze model, prompt, decoding, and resource settings for the pilot.
4. Implement C1 and verify checkpoint capture.
5. Validate fresh C resumption from the checkpoint.
6. Implement D and validate independent agent contexts and aggregation.
7. Implement A and B as secondary baselines.
8. Run technical validation, then the methodological pilot.
9. Estimate rescue, harm, discordance, execution variance, task clustering, failure rates, and actual cost.
10. Calculate confirmatory sample size before releasing the confirmatory budget.

The pilot is for feasibility and calibration, not strong confirmatory claims. Pilot observations must not be silently pooled into confirmatory analysis after protocol tuning.

## Statistical considerations

- Define the target population of eligible checkpoints.
- Treat the benchmark task as the independent sampling unit; checkpoints and repeated executions are nested within tasks.
- Randomize condition-block order independently within each task using a preregistered execution-order seed, distinct from the task-sampling seed.
- Record the schedule derivation version, seed, scheduled order, and actual order, including failures.
- Use task-clustered uncertainty intervals or task-level bootstrap where appropriate.
- Estimate sample size using pilot discordance, variance, desired power/precision, and a prespecified minimum effect of interest.
- Report per-task results and denominators, not only pooled averages.
- Prespecify handling of API errors, malformed outputs, timeouts, missing arms, and retries.
- Use blinded evaluation and human adjudication for ambiguous cases.

## Threats to validity

- Checkpoint timing and eligibility may select particular states.
- Original executor continuity differs from fresh state restoration.
- D's repeated checkpoint inputs and aggregator context affect resource usage.
- Same-model agents can have correlated errors.
- Aggregation can discard correct minority conclusions.
- Benchmark results may not generalize to other domains.
- LLM-as-judge scoring may introduce evaluator bias.
- Repeated runs do not create new independent benchmark tasks.

## Not included in the initial study

- Learned adaptive switching policy.
- Heterogeneous model families across D agents.
- Different evidence subsets or role-personality prompts for D agents.
- Tool-using or retrieval-augmented agents unless required by the benchmark.
- Claims about universal superiority of multi-agent systems.
