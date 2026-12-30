# Runtime Architecture Switching Research

**Working title:** Beyond Restarting: A Causal Evaluation of Runtime Architecture Switching in LLM Agents

**Status (2026-12-30):** Protocol 1.2 is explicitly approved for one bounded technical feasibility pilot: the existing three manifest-selected MuSiQue-Ans dev tasks and exactly 33 local Ollama generation calls. The approved configuration pins the existing manifest SHA-256 and the verified Ollama 0.40.26 CLI/server runtime. The prior v1.1 failure artifacts remain preserved; no benchmark result is claimed. Execution must still pass local runtime, dataset, manifest-to-record, evaluator, and resource preflight checks before the first pilot generation.

## Purpose

This folder contains the research materials and experimental implementation for evaluating whether switching an ongoing single-agent LLM execution to a parallel multi-agent architecture changes final task reliability compared with continuing, restarting, or resuming single-agent execution.

This is a separate research track from `research/agent_reliability_v1/`. Do not mix its task sets, prompts, labels, experimental results, or claims with the earlier error-dependence and collective-reliability work.

## Central research question

When an LLM agent reaches a predefined checkpoint, does switching from single-agent execution to a parallel multi-agent architecture improve final task reliability compared with fresh single-agent checkpoint resumption, under a controlled computational budget?

## Current four-condition design

| Condition | Execution procedure | Role |
|---|---|---|
| **A — Continue** | Original C1 executor continues its existing execution | Operational baseline |
| **B — Restart** | Fresh C1 starts again from the original task | Restart baseline |
| **C — Resume** | Fresh C1 receives the captured checkpoint | Primary control |
| **D — Switch** | Three independent agents receive the checkpoint; a centralized aggregator combines their outputs | Primary treatment |

The primary causal comparison is **D versus C**. A and B are secondary operational baselines.

For eligible checkpoint states K, the primary estimand is:

```
tau = E[Y_D(K) - Y_C(K)]
```

where Y is final answer correctness. The treatment is the complete parallel-agent-plus-aggregator architecture package; the design does not isolate the effects of parallelism, agent count, or aggregation individually.

## Research status and guardrails

- Runtime architecture adaptation, causal intervention evaluation, counterfactual orchestration optimization, handoff/state preservation, and multi-agent error propagation have related prior work.
- The precise combination and experimental design remain a candidate contribution, not a verified field-wide novelty claim.
- No empirical result is claimed.
- The checkpoint schema, runner, and resource controls are implementation scaffolds; they do not mean the full experiment is ready to run.
- The `research/bounded-stateless-c` branch is the active Protocol 1.2 working branch. Its GitHub Actions run must pass the full offline Python 3.12 suite after each code/configuration amendment; this validates code and mocked/offline behavior only, not local Ollama runtime readiness or benchmark performance.
- Do not run confirmatory experiments until benchmark, checkpoint timing, treatment protocol, resource controls, and evaluation plan are frozen.
- Distinguish observations, hypotheses, design choices, and verified findings.
- Treat repeated stochastic runs on one task as repeated measurements, not independent tasks.
- Do not pass gold answers or evaluator-only annotations to agents.
- Do not require or store hidden chain-of-thought. Store observable state only.
- Keep downloaded benchmark data and raw outputs out of Git unless licensing and repository policy have been checked.

## Roadmap

1. Problem and scope.
2. Literature and novelty audit.
3. Formalize contribution.
4. Causal methodology.
5. Experimental design and benchmark construction.
6. Build experimental environment.
7. Technical validation and pilot.
8. Main experiments and analysis.
9. Optional adaptive switching policy.
10. Publication.

## Folder map

- `research_problem.md`: problem statement, research questions, hypotheses.
- `literature_review.md`: related-work map and novelty cautions.
- `methodology.md`: causal estimands and identification considerations.
- `architectures/c1_spec.md`: single-agent baseline specification.
- `benchmark/benchmark_plan.md`: benchmark selection and sampling plan.
- `benchmark/technical_pilot_protocol.md`: proposed three-task engineering feasibility pilot; not an execution authorization.
- `experiment_design.md`: four-condition design and controls.
- `decision_log.md`: decisions, unresolved issues, and change history.
- `references.md`: papers and dataset references to verify and cite.
- `configs/`: frozen configurations after design decisions are approved.
- `src/checkpoint/`: immutable checkpoint schema and persistence utilities.
- `src/benchmark/musique.py`: offline MuSiQue adapter separating agent-visible task/evidence from evaluator-only gold labels.
- `src/benchmark/musique_checkpoint.py`: offline bridge from the agent-facing MuSiQue view to fixed-step C1 checkpoint creation.
- `src/benchmark/musique_predictions.py`: official-format MuSiQue prediction JSONL writer with task-order and support-index validation.
- `scripts/validate_musique_official_evaluator.py`: synthetic oracle round-trip through the original Stony Brook evaluator; no model/API calls.
- `scripts/inspect_musique_distribution.py`: full-split structural statistics; prints aggregate counts only and never prints task IDs or record contents.
- `scripts/inspect_musique_hops.py`: aggregate-only decomposition-step counts for planning hop-stratified sampling; never prints decomposition content.
- `scripts/sample_musique_stratified.py`: deterministic proportional hop-stratified sampler; writes a local ID-only manifest and requires explicit sample size and seed.
- `benchmark/musique_adapter.md`: adapter/checkpoint contract and leakage safeguards.
- `src/budget/`: shared budget guards and thread-safe per-condition token pools. The technical-pilot Ollama preflight measures serialized UTF-8 request bytes, not model tokens; Ollama `prompt_eval_count` and `eval_count` remain authoritative after generation.
- `src/persistence/`: SQLite experiment ledger for run, condition, and agent records.
- `budgeting.md`: spend ceiling, pricing assumptions, setup, and guard limitations.
- `research/output_schema_stress.md`: offline structured-output stress coverage and limits.
- `tests/test_output_schema_stress.py`: synthetic schema/round-trip stress tests; bytes are not token estimates.
- `tests/`: mock-only implementation tests, including MuSiQue adapter, checkpoint-boundary, aggregate-distribution, prediction-format, and evaluator-fixture tests.
- `data/`: local benchmark data; ignored by Git.
- `results/`: experiment outputs and analysis artifacts.

## Immediate next steps

1. **Completed:** Full mock-only/offline test suite and source/test compilation passed in GitHub Actions CI: 353 tests.
2. Run the full-dev structural inspector; review answerability, candidate-passage counts, support-count aggregates, malformed records, and duplicate IDs without exposing record contents.
3. Run the synthetic oracle round-trip against the official MuSiQue evaluator; this validates format plumbing only, not model quality.
4. Protocol 1.2 and the existing three-task ID-only manifest are approved for reuse without regeneration. Run the approved 33-call technical pilot only after local validation confirms Ollama 0.40.26, the manifest checksum, all three task-to-dataset mappings, and the official evaluator.
5. C1 and aggregator prompts, model identity, checkpoint step count, and resource limits are frozen for this technical pilot; preserve their recorded hashes and do not modify them during execution.
6. Before the approved local run, verify the pinned model digest, Ollama 0.40.26 CLI/server versions, hardware/runtime details, 15,000-byte calibrated preflight threshold, hard byte ceiling, token-pool accounting, and local-compute cost treatment.
7. Freeze benchmark sampling, evaluation, checkpoint timing, prompts, and statistical analysis before any pilot or confirmatory execution.
8. The user explicitly approved exactly 33 live generation calls for the Protocol 1.2 technical pilot on 2026-12-30. This does not authorize the separate 24-task methodological pilot or any confirmatory study.

The OpenAI adapter and its spend guard remain a separate provider-specific implementation. The proposed technical pilot uses the isolated local Ollama/Qwen adapter and must not load the OpenAI budget configuration. No benchmark inference or empirical result is claimed.

## One-request local Qwen technical validation

The local Ollama/Qwen path has a dedicated one-request validation entry point.
It is intentionally separate from the proposed multi-task technical pilot and
from the four-condition experiment. It runs one C-stage generation only,
checks the pinned local model digest and cached tokenizer asset hashes, and
writes its measurements to an ignored local directory.

From this project directory:

```bash
python -m pip install -r requirements.txt
python scripts/run_local_qwen_validation.py --confirm-one-request
```

The script refuses non-loopback Ollama endpoints. It uses the pinned
`qwen3.5:9b` digest and the existing exploratory C budget (3,328 input tokens
per call, 512 output tokens, 4,096 context, 256-token policy headroom). The
preflight tokenizer estimate is recorded separately from Ollama's authoritative
`prompt_eval_count`; the JSON output also includes output tokens, timings,
request attempts, and the budget snapshot.

Measurement records are written beneath
`data/technical_validation_qwen/`, which is ignored by Git. Do not commit
runtime measurements or downloaded benchmark data. A failed request is
recorded and must not be automatically retried.

This script is a one-request engineering smoke validation only. It does not
run A/B/C/D, create a benchmark result, or authorize the three-task pilot or
confirmatory experiments.
