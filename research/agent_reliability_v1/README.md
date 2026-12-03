# Agent Reliability Research v1

This is a clean, isolated research track for measuring error dependence and collective reliability in multi-agent systems.

## Separation from earlier work
Experiments 1.x–3.x remain unchanged. Their observations are historical motivation only. Their task sets, prompts, labels, and aggregate scores are not reused as the baseline for this track.

The new benchmark is independently versioned. Agent-visible inputs and evaluator-only gold labels are stored separately.

## Research question
When multiple agents independently answer the same evidence-grounded task, how often do they fail on the same task, how much does joint failure exceed the independence expectation from marginal error rates, and when does aggregation improve or harm reliability?

Measure this before proposing a reliability estimator or changing agent behavior.

## Initial protocol
- Use the new cross-domain pilot benchmark in `benchmarks/tasks.jsonl`.
- Keep answer keys in `benchmarks/gold_labels.jsonl`; never pass this file to agents.
- Give every agent the same complete task and evidence.
- Keep model, system prompt, decoding settings, and tool access fixed.
- Use independent calls, but do not assume calls are statistically independent.
- Record task_id, replicate_id, agent_id, answer, confidence, model/config metadata, latency, and token/cost metadata when available.
- Score only after all outputs for a replicate have been collected.
- Treat the task as the primary sampling unit. Repeated calls on one task do not create new independent tasks.

The pilot has 8 deliberately varied tasks. It validates the protocol and evaluator discipline; it is not a statistically powered benchmark.

## Layout
- `benchmarks/tasks.jsonl`: agent-visible tasks, options, and evidence.
- `benchmarks/gold_labels.jsonl`: evaluator-only answer key and rationale.
- `benchmarks/benchmark_spec.md`: design, annotation rules, expansion plan.
- `configs/identical_evidence_baseline.json`: frozen initial condition.
- `src/metrics.py`: individual, pairwise error-dependence, and collective metrics.
- `src/analyze_runs.py`: offline scorer for JSONL predictions.
- `tests/test_metrics.py`: unit tests.

## Run analysis
From this directory:
```bash
python -m src.analyze_runs --predictions path/to/predictions.jsonl --gold benchmarks/gold_labels.jsonl
```

Prediction JSONL example:
```json
{"task_id":"CILR1-SWE-001","replicate_id":"r01","agent_id":"agent_1","predicted_answer":"B","confidence":0.78}
```

## Interpretation guardrails
- Pairwise answer disagreement is not pairwise error dependence.
- Excess joint failure = observed joint failure minus the product of marginal error rates.
- Phi correlation is undefined when either error variable has zero variance; report null, not zero.
- Strict-majority accuracy and coverage are separate. Ties and incomplete groups are not silently resolved.
- Report denominators and task-level results alongside pooled summaries.
- Do not treat repeated replicates as independent benchmark tasks.
- Synthetic benchmark performance is evidence about this benchmark, not proof of real-world reliability.

## Status
Scaffold and pilot benchmark created. Next: manually audit every task and gold rationale, then run a frozen baseline. No results are claimed yet.
