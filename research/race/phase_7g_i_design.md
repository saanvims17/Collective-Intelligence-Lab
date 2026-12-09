# Phase 7G-I — Objective-Scope Comparison

**Status:** Runner and regression tests committed; experiment execution pending.

## Research question

How does the scope of the optimization objective affect recovery actions, canonical task success, complete artifact restoration, and synthetic recovery cost when the benchmark and policy assumptions remain fixed?

## Conditions

The experiment compares three predeclared objective scopes:

- `TASK_ONLY`: `final_result`.
- `CRITICAL_SCOPE`: requirements, retrieved evidence, plan, schema, backend code, test suite, verification report, and final result.
- `FULL_RESTORATION`: all critical-scope artifacts plus tool output and execution state.

The artifact sets are defined in `src/race/experiments/objective_scope.py` and must not be changed after inspecting held-out outcomes.

## Invariant task-success definition

All conditions use the same `RecoveryRun.required_artifact_ids=("final_result",)`. Task success is always the validity of the required final result. The objective artifact set changes the optimizer's constraint; it does not redefine the evaluator's task-success event.

Report these metrics separately:

1. Canonical task-success rate.
2. Declared objective-scope success rate.
3. All-artifact restoration rate.
4. Mean total synthetic cost and latency.
5. Predicted objective reliability and reliability margin.

Objective success rates are not directly comparable across scopes because their artifact sets differ. Canonical task success and all-artifact restoration retain the same definitions across conditions.

## Matched experimental design

- Generate one benchmark dataset and run the benchmark integrity audit.
- Use the same held-out scenario objects in all three conditions.
- Preserve scenario ordering, group IDs, posterior assumptions, model parameters, action costs, and reliability target.
- Use the unique scenario ID plus replicate ID as the paired execution key.
- Use workflow-seed group ID as the independent bootstrap unit.
- Compare TASK_ONLY against CRITICAL_SCOPE and CRITICAL_SCOPE against FULL_RESTORATION.
- Use paired group bootstrap intervals; do not treat scenarios from the same workflow-seed group as independent.
- Do not compare objective-success rates as if they represented the same event.

## Outputs

The runner writes a unique, non-overwriting directory under `research/race/outputs/` containing:

- `benchmark_integrity.json`
- `experiment_manifest.json`
- `objective_scope_summaries.json`
- `paired_scope_comparisons.json`
- `raw_objective_scope_executions.json`

The raw execution file is evaluator-side data and must not be passed to the agent policy.

## Reproduction

From the repository root, with the project environment active:

```bash
python -m pytest research/race/tests/test_objective_scope.py -v
python research/race/scripts/run_phase_7g_i_objective_comparison.py
```

## Interpretation limits

This is a controlled synthetic benchmark with hand-authored posterior assumptions and deterministic synthetic recovery transitions. A lower cost or higher success rate is evidence only under these assumptions. It does not establish real-world calibration, reliability, generalization, or research novelty. The experiment tests objective-scope sensitivity; it does not by itself test heterogeneous architecture orchestration.
