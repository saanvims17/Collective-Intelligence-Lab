# Phase 7G-I — Objective-Scope Comparison

**Status:** Runner, regression tests, and evaluator-side raw-execution audit committed. The held-out synthetic comparison has been executed; action-plan and per-artifact breakdown should be generated with the audit script below.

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

An audit utility, `scripts/audit_phase_7g_i_executions.py`, reads this raw file and reports:
- final-validity rates for each artifact in each scope;
- action counts overall and by artifact;
- recomputed task, objective, and all-artifact success rates;
- paired equality/difference of complete action plans across scopes.

Run it against a specific experiment directory:

```bash
python research/race/scripts/audit_phase_7g_i_executions.py \
  research/race/outputs/<run-directory>/raw_objective_scope_executions.json \
  --output research/race/outputs/<run-directory>/execution_audit.json
```

The audit validates the nested record structure written by the experiment runner. In particular, the outer record uses `scope_id`; the execution payload is nested under `execution`, with decisions under `execution.decisions` and artifact outcomes under `execution.run.artifact_outcomes`.

## Reproduction

From the repository root, with the project environment active:

```bash
python -m pytest research/race/tests/test_objective_scope.py -v
python research/race/scripts/run_phase_7g_i_objective_comparison.py
```

## Interpretation limits

This is a controlled synthetic benchmark with hand-authored posterior assumptions and deterministic synthetic recovery transitions. A lower cost or higher success rate is evidence only under these assumptions. It does not establish real-world calibration, reliability, generalization, or research novelty. The experiment tests objective-scope sensitivity; it does not by itself test heterogeneous architecture orchestration.


## Observed held-out synthetic run

One recorded execution used dataset `race-536f8e4d796f6116`, with 1,591 held-out scenarios across 43 workflow-seed groups. The observed summaries were:

| Objective scope | Task success | Declared objective success | All-artifact success | Mean synthetic cost |
|---|---:|---:|---:|---:|
| `TASK_ONLY` | 1.0000 | 1.0000 | 0.0541 | 7.1892 |
| `CRITICAL_SCOPE` | 1.0000 | 1.0000 | 0.0541 | 7.1892 |
| `FULL_RESTORATION` | 1.0000 | 1.0000 | 1.0000 | 8.3514 |

Interpretation:
- `TASK_ONLY` objective success means the `final_result` artifact is valid in every run.
- `CRITICAL_SCOPE` objective success means all eight declared critical artifacts are valid in every run. Its 5.41% all-artifact rate indicates that at least one artifact outside that eight-artifact objective set remains invalid in most runs; the per-artifact audit identifies which artifact(s).
- `FULL_RESTORATION` achieves validity across all ten tracked artifacts in this run.
- Full restoration's mean synthetic cost is 1.1622 units (approximately 16.17%) higher than critical scope.
- `TASK_ONLY` and `CRITICAL_SCOPE` have equal aggregate cost and all-artifact success in this run. Equal aggregate metrics do **not** establish that they selected identical actions. Use the paired action-plan audit before drawing that conclusion.

The paired bootstrap intervals for the reported differences were zero-width in this run because the observed paired differences were constant across the resampled workflow-seed groups. This is a property of this deterministic synthetic setup, not evidence of universal certainty.

These are observed results from one controlled synthetic benchmark configuration. They do not establish real-world recovery reliability, calibration, generalization, or novelty. The action-level explanation and identification of the noncritical artifact failures should be taken from the raw-execution audit, not inferred from aggregate metrics alone.


## Phase 7G-II-A — Declared dependency-closure audit

**Status:** Dependency-closure utility, audit script, and regression tests committed. Local execution and full-suite validation remain pending.

### Question

Is the predeclared CRITICAL_SCOPE exactly the set of declared semantic prerequisites needed by `final_result`?

### Method

Treat each semantic dependency pair as a directed edge from prerequisite to dependent. Starting from `final_result`, traverse incoming edges transitively to compute its backward dependency closure. Compare this closure with every predeclared objective scope. This is a graph-structure audit only; it does not infer dependencies from held-out outcomes.

### Repository-level finding

The declared graph is:

- requirements -> plan
- retrieved_evidence -> plan
- plan -> schema
- plan -> backend_code
- schema -> backend_code
- backend_code -> tool_output
- backend_code -> test_suite
- test_suite -> verification_report
- verification_report -> final_result

The backward closure of `final_result` is exactly:

`requirements`, `retrieved_evidence`, `plan`, `schema`, `backend_code`, `test_suite`, `verification_report`, and `final_result`.

This exactly matches `CRITICAL_SCOPE`. `tool_output` and `execution_state` are outside the declared ancestor closure. In particular, `execution_state` has no edge in the current semantic dependency graph.

### Interpretation of the 7G-I identical plans

The graph explains why CRITICAL_SCOPE is a natural dependency-closed scope, but graph equality alone does not explain identical optimizer decisions.

The 7G-I summaries report mean predicted objective reliability of approximately 0.9991765 for TASK_ONLY and 0.9991638 for CRITICAL_SCOPE, both above the shared 0.90 target. This is consistent with the additional CRITICAL_SCOPE reliability constraint being non-binding for the selected minimum-cost plan under this benchmark configuration. The paired audit confirms identical action plans in all 1,591 matched executions.

This explanation is a supported interpretation of the observed predictions and optimizer formulation, not a universal claim. A sensitivity experiment must lower or vary the reliability target and/or change evidence and recovery uncertainty to test when the additional objective constraint changes the selected plan.

### Reproduction

From the repository root:

```bash
python research/race/scripts/audit_phase_7g_ii_dependency_closure.py \
  --output research/race/outputs/phase_7g_ii_dependency_closure.json

python -m pytest research/race/tests/test_dependency_closure.py -v
python -m pytest research/race/tests/ -v
```

### Limits

- The dependency graph is hand-declared synthetic task metadata, not learned or inferred from execution traces.
- A graph ancestor is a declared semantic prerequisite; it is not proof that recomputation is operationally necessary in every run.
- The graph omits execution_state as a prerequisite of final_result. That may be an intentional optional artifact, or a modeling omission; the current experiment cannot distinguish these interpretations.
- This audit does not establish real-world recovery reliability, calibration, generalization, or novelty.

### Next experiment

Proceed to Phase 7G-II-B only after this audit and tests pass. The next experiment should vary reliability targets and posterior/recomputation assumptions to find the boundary at which TASK_ONLY and dependency-closed CRITICAL_SCOPE choose different plans. Keep the benchmark scenarios paired and report feasibility, predicted reliability, action-plan changes, realized artifact validity, and cost.


## Phase 7G-II-B — Reliability-target sensitivity

**Status:** Sensitivity module, runner, and unit tests committed. Local execution and full-suite validation remain pending.

### Question

At what reliability-target levels do the predeclared TASK_ONLY and CRITICAL_SCOPE conditions begin to select different recovery plans, or become infeasible, under the same synthetic posterior assumptions?

### Method

The new module `src/race/experiments/objective_scope_sensitivity.py` evaluates the unchanged three objective scopes at the predeclared target grid:

`0.90, 0.95, 0.975, 0.99, 0.995, 0.999, 0.9995, 0.9999`.

For every target and scope, it runs each identical held-out scenario independently. Infeasibility is caught and recorded at the scenario-condition level, rather than aborting the complete condition. The output retains all attempted scenario rows.

The summary reports:
- scenario count, feasible count, infeasible count, and feasibility rate;
- mean predicted objective, task, and all-artifact reliability among feasible executions;
- realized task, scope-specific objective, and all-artifact success rates;
- mean synthetic cost and recomputation count;
- number of distinct action plans.

A separate paired action-plan comparison reports changes between TASK_ONLY and CRITICAL_SCOPE only on scenarios feasible in both conditions. It also reports unmatched feasible scenarios, so a plan-change rate cannot conceal differential infeasibility.

### Reproduction

From the repository root:

```bash
python -m pytest research/race/tests/test_objective_scope_sensitivity.py -v
python research/race/scripts/run_phase_7g_ii_b_reliability_sensitivity.py
python -m pytest research/race/tests/ -v
```

The runner writes a unique directory containing benchmark integrity, manifest, sensitivity summaries, paired plan comparisons, and raw evaluator-side executions.

### Interpretation limits

- This is a target-sensitivity analysis over the existing hand-authored synthetic posterior and deterministic transition model.
- Predicted reliability is not calibrated merely because the optimizer enforces a numerical target.
- Realized outcomes are produced by the synthetic executor, not real external tools or repository operations.
- Objective-success rates are scope-specific and must not be compared as if they were the same event.
- Feasibility is part of the result. Do not remove infeasible scenarios from the raw output or describe conditional-on-feasible success as unconditional success.
- The target grid is a predeclared diagnostic sweep, not evidence that the highest target is practically attainable.
- The experiment does not establish real-world generalization or research novelty.
