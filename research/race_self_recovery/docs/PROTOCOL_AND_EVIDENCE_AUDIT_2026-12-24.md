# RACE Protocol and Evidence Audit — 2026-12-24

**Status:** AUDIT SNAPSHOT — NOT FROZEN; NO LIVE INFERENCE AUTHORIZATION  
**Branch:** `research/race-self-recovery`  
**Audited branch head:** `ecae3ef34cc51593c8ec9fb7de4fdd987935c2ca`  
**Scope:** Offline repository/documentation audit after the Task 19 no-replay evaluator and C4 trace-normalization regression fix.

## 1. Decision

**NO-GO for Qwen pilot and confirmatory benchmark generation.**

The local full test suite was reported by the experiment operator as **310 passed** after pulling the audited branch. This establishes software regression coverage for the current repository state; it does not establish model-driven benchmark performance, statistical power, protocol freeze, or permission to run inference.

## 2. Evidence established

- The Task 19 evaluator now has a dedicated snapshot-based path. It compares the live environment with an isolated gold environment and does not replay the mutating trajectory against the live trial environment.
- The native Task 19 C3/C4 scripted lifecycle smoke asserts the no-replay metadata and isolated gold-environment property.
- The C4 normalizer now handles both a lone applied decision event without rationale and the current paired proposed/applied emission pattern.
- The exactly-one-applied-decision invariant remains enforced for ambiguous dispatches.
- The operator-reported local validation is 310 passing tests, including 12 normalized-trace tests and 8 assurance-artifact tests.

These are implementation and deterministic-fixture results. They are not Qwen trials.

## 3. Research-design findings

### 3.1 Comparison estimand must prioritize assurance

On the current airline cancellation operation, C3 and C4 intentionally share the same authoritative observation, semantic verifier, and safe action rule. Both continue only on VERIFIED and stop on NOT_VERIFIED or INCONCLUSIVE because the native cancellation operation has no proven race-safe retry contract.

Therefore, task-success superiority is not an expected consequence of the current controller comparison. The protocol must make its primary claim about a measurable runtime-assurance property (for example, dispatch/evidence provenance integrity or trial-level unsafe-side-effect risk), with task success reported separately as a correctness/non-inferiority outcome only if its margin and power are justified.

Do not infer an assurance benefit merely from the existence of a journal. Define the trial-level event, denominator, adjudication process, and measurable contrast before choosing the primary estimand.

### 3.2 Eligible task population is unresolved

The static airline cancellation census identifies Tasks 19, 39 and 42 as feasibility-supported fixtures, but explicitly does not designate any as confirmatory-eligible. These tasks share the airline cancellation operation family and benchmark domain. Multiple cancellation actions within one task and repeated seeds are nested observations, not independent task units.

The census also identifies limitations in the broader population:
- Task 7 is a later stress case with multiple mutation types and an intent shift.
- Tasks 14, 23 and 29 have released reference booking/payment mismatches that prevent faithful full-trajectory reproduction.
- Retail has a small clean test candidate set and native duplicate guards; it is not presently a strong confirmatory transfer population.

The study must either justify a bounded airline cancellation evaluation with a defensible sampling/power plan or continue task-population audit. Do not inflate the sample by counting actions or replicates as independent tasks.

### 3.3 Full model-driven condition runner is not yet a frozen system

The source audit states that core pieces exist but there is no single frozen C0–C5 condition runner that constructs every retained condition, proves parity, and emits a uniform trial artifact. C0/C1/C2/C5 readiness remains incomplete or unresolved; C3/C4 full model-driven parity is not yet established.

The next engineering target should be a scoped, auditable condition-runner harness for the conditions actually retained by the final estimand—not an assumed implementation of all C0–C5. It must preserve identical task-visible evidence, prompts/model, tool budgets, and fault semantics across C3/C4.

### 3.4 Outcome adjudication remains external

The artifact pipeline deliberately leaves unsafe-side-effect labels, provenance adjudication, and oracle-action fields unset until an independent review process supplies them. This is correct fail-closed behavior, but the rubric, reviewer blinding, disagreement resolution, and adjudication artifact format must be finalized and exercised before model-driven collection.

### 3.5 Model/runtime freeze is pending

The protocol requires re-verification on the actual experiment host of the exact local Qwen tag and digest, Ollama version/configuration, hardware, decoding parameters, prompt hashes, tool schemas, and resource ceilings. Prior observed values are not a freeze record. Hosted fallback remains prohibited. Exact input-token preflight must not be claimed until a matching tokenizer is validated.

### 3.6 Statistical plan is not frozen

No eligible population, smallest effect of practical interest, replicate count, seed plan, paired estimator, uncertainty method, multiplicity procedure, missing-run treatment, or stopping rule is frozen. These must be determined before confirmatory runs; repeated runs on the same task cannot substitute for task diversity.

## 4. Required gates before any pilot proposal

1. Select and define the primary assurance estimand and trial-level unsafe-event taxonomy.
2. Decide whether the study is a bounded airline-cancellation evaluation or whether further task-population audit is required.
3. Freeze the eligible task IDs, split/manifest, task sampling unit, matched hidden-world protocol, and task-specific invariants.
4. Complete the retained-condition runner and prove C3/C4 evidence, prompt, tool, fault, and budget parity end to end.
5. Finalize independent blinded adjudication and test it against deterministic positive/negative fixtures.
6. Freeze statistical analysis and a separate non-confirmatory pilot policy; pilot runs must be excluded from confirmation.
7. Re-verify and record local Qwen/Ollama/runtime identity and all model-backed component settings on the experiment host.
8. Run the complete offline safety/regression suite on the intended freeze commit and archive the reproducibility package.
9. Obtain explicit user approval before any model-driven pilot; obtain separate protocol approval before confirmatory benchmark generation.

## 5. Immediate next work

Continue offline work only. The recommended next implementation/research task is to translate the proposed primary assurance outcome and adjudication rubric into a machine-checkable trial-level schema and deterministic fixture tests. In parallel, scope the minimum retained comparison to C3 versus C4 rather than implementing unused C0–C5 conditions by default.

**Current conclusion:** software regression suite passes locally as reported; research protocol remains draft; no Qwen pilot or confirmatory trial is authorized.
