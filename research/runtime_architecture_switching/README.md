# Runtime Architecture Switching Research

**Working title:** Beyond Restarting: A Causal Evaluation of Runtime Architecture Switching in LLM Agents

**Status (2026-12-31): No complete live pilot or confirmatory experiment has been completed.** Two bounded technical-feasibility attempts were started and halted incomplete. Protocol 1.2 completed 1 of 33 planned generations (the initial checkpoint); Condition A was blocked before dispatch at 15,852 bytes against a 15,000-byte preflight threshold. Protocol 1.3 was explicitly approved for one three-task attempt and completed 4 of 33 planned generations; a subsequent Condition C request was blocked before dispatch at 16,241 bytes against a 16,000-byte threshold. Both authorizations are consumed. Their original run artifacts must remain immutable. No complete task-level outcomes, official benchmark evaluation, methodological-pilot data, confirmatory inference, or C-versus-D effect estimate exists. Protocol 1.3's historical approval is preserved but cannot be reused; the Protocol 1.4 foundation branch adds a fail-closed guard and corrected historical record.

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
- The `research/protocol-1.3-proposal` branch preserves the Protocol 1.3 approval record. The draft [Protocol 1.4 foundation PR](https://github.com/saanvims17/Collective-Intelligence-Lab/pull/1) records the halted Protocol 1.3 attempt and blocks reuse of its consumed authorization in both the technical-pilot launcher and direct four-condition runner. The historical Protocol 1.2 and 1.3 configurations are not new execution permissions.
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
- `benchmark/technical_pilot_protocol.md`: Protocol 1.2 technical-pilot protocol and historical execution record.
- `benchmark/technical_pilot_protocol_v1.3_proposal.md`: historical record of the explicitly approved but halted-incomplete Protocol 1.3 technical pilot.
- `benchmark/protocol_1_4_proposal.md`: proposed offline repair and technical-pilot design; not approved and not an execution authorization.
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

## Current next steps

1. **Protocol 1.3 closure:** historical approval and failure are documented; a consumed-authorization guard has been added to the launcher and direct runner on the Protocol 1.4 foundation branch. The draft PR still needs offline test execution and review.
2. **Protocol 1.4 design:** the proposed technical-feasibility protocol is documented in `benchmark/protocol_1_4_proposal.md`. It retains the original model, task manifest, and candidate resource ceilings while proposing stateless observable-state reconstruction for C and deterministic condition-order randomization. These are design proposals, not validated implementation.
3. **Offline implementation and validation:** integrate the state-capsule request path, full-request preflight checks for all conditions (including D aggregation), condition-order randomization, complete attempt accounting, and one-time authorization consumption. Run the full mock/regression suite and local no-generation preflight checks.
4. **Fresh technical-pilot authorization:** after the implementation and exact Protocol 1.4 configuration are reviewed, obtain explicit approval for one three-task, 33-generation feasibility attempt. No old approval may be reused.
5. **Methodological pilot:** only after the technical pilot passes, prepare and separately approve a 24-task development-split calibration pilot. The proposal uses proportional hop strata (12 two-hop, 8 three-hop, 4 four-hop) and two independent C/D executions per task; this is not yet a frozen or authorized sample.
6. **Confirmatory design:** use methodological-pilot nuisance estimates to choose the minimum effect of interest, independent task count, repetitions, analysis simulation, and compute budget. Keep the held-out test split untouched until the confirmatory protocol is frozen.
7. **Confirmatory experiment and paper:** run only after fresh explicit authorization. Until then, the paper must report design and engineering limitations, not efficacy findings.

The official evaluator's synthetic oracle round-trip and the dataset structural audit are completed offline checks. They validate data/evaluator plumbing only, not model performance. The one-request local Qwen smoke validation is also separate from the three-task four-condition pilot. None of these is a completed research pilot or a C-versus-D experiment.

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
