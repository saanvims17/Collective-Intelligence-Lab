# Runtime Architecture Switching Research

**Working title:** Beyond Restarting: A Causal Evaluation of Runtime Architecture Switching in LLM Agents

**Current authoritative status (2026-12-31):** The one-time Protocol 1.3 three-task local-Qwen technical feasibility attempt **HALTED INCOMPLETE** on its first task after four successful generation calls (checkpoint, A, B, and one C call). The next C request measured 16,241 serialized UTF-8 bytes and was rejected before dispatch by the 16,000-byte calibrated preflight threshold; no retry occurred. D did not run, no complete A/B/C/D task was produced, and no official evaluator or efficacy result exists. The authorization is consumed and recorded in configs/authorization_receipts/protocol_1_3_consumed.json. See results/protocol_1_3_closeout.md and RESEARCH_STATUS.md. The 24-task methodological pilot and confirmatory experiment have not been run. No further live inference is authorized.

**Historical Protocol 1.2 attempt:** A separate earlier attempt halted after one successful checkpoint generation when the next A request exceeded the 15,000-byte early-rejection threshold. Its evidence remains preserved in data/technical_pilot_qwen_1_2_20261230T085210_781688Z_45e55b14/. This older attempt is not the Protocol 1.3 run described above.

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
- The isolated `research/protocol-1.4-preparation` branch contains the consumed-authorization guard, stateless C/D execution option, deterministic condition scheduling, Protocol 1.3 closeout, Protocol 1.4 draft, and working manuscript. Protocol 1.3's approved configuration remains historical provenance; its one-time approval is consumed. Protocol 1.4 is not approved and is not a live-execution authorization.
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

- `RESEARCH_STATUS.md`: authoritative evidence ledger, authorization state, and open blockers.
- `manuscript/main.md`: working paper draft with explicit evidence limitations.
- `manuscript/references.bib`: working bibliography requiring final verification.
- `results/protocol_1_3_closeout.md`: factual closeout of the halted technical feasibility attempt.
- `benchmark/protocol_1_4_methodological_pilot_draft.md`: proposed, unapproved methodological-pilot protocol.
- `configs/protocol_1_4_methodological_pilot_draft.json`: draft-only configuration with approval fields false.
- `research_problem.md`: problem statement, research questions, hypotheses.
- `literature_review.md`: related-work map and novelty cautions.
- `methodology.md`: causal estimands and identification considerations.
- `architectures/c1_spec.md`: single-agent baseline specification.
- `benchmark/benchmark_plan.md`: benchmark selection and sampling plan.
- `benchmark/technical_pilot_protocol.md`: Protocol 1.2 technical-pilot protocol and historical execution record.
- `benchmark/technical_pilot_protocol_v1.3_proposal.md`: proposed resource-policy amendment for review only; not approved and not an execution authorization.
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

1. **Historical CI evidence only:** 353 offline tests passed before the latest 2026-12-30 runtime/configuration amendments. This is not a current CI result.
2. **Completed:** Full-dev structural audit of 2,417 records found no blank, malformed, schema-invalid, or duplicate-ID records; all records were answerable. Candidate-passage and support-passage counts were reviewed in aggregate only.
3. **Completed:** Synthetic oracle round-trip through the official MuSiQue evaluator returned answer EM 1.0, answer F1 1.0, and support F1 1.0 across the dev split. This validates evaluator plumbing only; it is not model performance.
4. **Completed and halted:** The Protocol 1.2 technical pilot completed one checkpoint generation (2,935 input / 135 output tokens) and stopped when Condition A's 15,852-byte request exceeded the 15,000-byte preflight threshold. No Condition A generation was dispatched; B/C/D were not run; no retries occurred.
5. **Preserve evidence:** Keep the halted run directory, checkpoint, SQLite ledger, provenance, and failure artifact unchanged. Preserve Condition A's full-history invariant; do not truncate, compact, reset, or reconstruct it.
6. **Implemented for offline review only:** A separate Protocol 1.3 proposal config and version-aware limits/validation path now exist on `research/protocol-1.3-proposal`. All seven approval flags are false, `approval_protocol_version` is null, and Protocol 1.2 inference is explicitly blocked because its authorization was consumed.
7. **Validation pending:** The latest GitHub Actions success was run against an earlier intermediate commit, before the final consumed-authorization guard changes. Do not treat it as validation of the current branch head. Run the complete offline suite after pulling the latest commit and review the exact diff.
8. **Authorization boundary:** No model generation, manifest regeneration, task substitution, retry, Protocol 1.3 pilot, 24-task methodological pilot, or confirmatory inference is authorized. Any future inference requires a documented amendment and fresh explicit authorization.

The OpenAI adapter and its spend guard remain a separate provider-specific implementation. The halted Protocol 1.2 attempt used the isolated local Ollama/Qwen adapter and did not load the OpenAI budget configuration. One checkpoint generation completed before the pilot halted at Condition A preflight. No condition comparison, benchmark result, or empirical efficacy claim is available.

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
