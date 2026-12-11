# M6.6-A.3 — Likelihood/Trace Schema Alignment Contract

**Branch:** `research/race-v2-stochastic-simulator`  
**Status:** Frozen implementation contract; primary eligibility gate and regression coverage validated  
**Depends on:** `m66_observed_data_likelihood.md`, `m66_a3_independent_review.md`, and `trace_schema.py`

This contract resolves review gates R1–R5 for the first likelihood implementation. It deliberately defines a conservative primary analysis subset. Records outside that subset must be reported, not silently coerced into the primary model.

## 1. R1 — Missingness mechanism

### Primary likelihood
- `NONE` is valid only when no attempted outcome is missing. It contributes no outcome-missingness factor.
- `MCAR` is implemented when its missing-outcome probability is explicitly configured.
- `MNAR` is implemented only as an explicitly configured artifact- and outcome-specific sensitivity model with outcome-dependent observation probabilities.
- `MAR` is part of the broader research specification, but is **not implemented** in the M6.6-A.4 likelihood. The unified evaluator must exclude MAR records from its primary likelihood until an observed-covariate model is implemented and tested. Supplying a MAR label or covariates alone does not make the current likelihood support MAR. Attempted, unobserved MAR outcomes are rejected with `MAR_MISSINGNESS_NOT_SUPPORTED`.
- `UNKNOWN` is excluded from the primary likelihood fit with `UNKNOWN_OUTCOME_MISSINGNESS`. It is not mapped to MCAR, MAR, or MNAR.

### Required accounting
Report UNKNOWN attempted-outcome counts by artifact, dataset split, and independent group. Report excluded episode/group counts. Do not report primary-fit estimates as representative of excluded UNKNOWN records without an explicit selection/generalization assumption.

An attempted but unobserved outcome with mechanism NONE is invalid. An unattempted or blocked artifact has no outcome-missingness event; its mechanism value must not be interpreted as an outcome missingness indicator.

## 2. R2 — Execution event support

The baseline distinguishes:
- `attempted`: the operation was actually started;
- `completed`: the operation reached a terminal execution state;
- `recompute_outcome`: the terminal binary integrity result of the attempted recomputation;
- `outcome_observed`: the terminal integrity result is present in the estimator-visible trace;
- `outcome_verified`: the result passed the declared verification process;
- `independently_verified`: verification used an independent verification source.

### Primary likelihood support
- An observed binary recomputation outcome requires `attempted=True` and `completed=True`.
- An attempted but incomplete operation has no terminal binary recomputation outcome in the primary model. Its `recompute_outcome` must be None and `outcome_observed=False`. It is an execution interruption/censoring event, not an observed Bernoulli failure.
- A completed operation may have an unobserved outcome. That is an attempted outcome subject to the declared missingness mechanism.
- `outcome_verified=True` requires `completed=True` and `outcome_observed=True` in the primary model.
- `independently_verified=True` requires `outcome_verified=True`.
- A completed operation whose outcome is observed but not verified still contributes the observed Bernoulli outcome factor; verification status is recorded as provenance/quality metadata, not a second integrity outcome.
- A completed operation with an unobserved outcome contributes the missingness factor and sums over the latent Bernoulli result.
- An attempted but incomplete operation is excluded from the primary recomputation-outcome likelihood. Its count must be reported separately. A later extension may model completion/interruption jointly.

This is a conservative primary-model restriction. It does not claim that real execution systems cannot expose useful intermediate failure evidence.

## 3. R3 — Unassigned actions

The first conditional-on-actions likelihood accepts only episodes in which the action for every required artifact is assigned and observed.

- If any required artifact has `action_assigned=False` or `action=None`, exclude that episode from the primary conditional-on-actions likelihood.
- Never coerce an unassigned action to PRESERVE.
- Report excluded episodes and groups, stratified by artifact and policy version.

A later joint action model may include partially observed action vectors, but it must define the policy's probability over partial assignments and marginalize the unobserved action. The current trace schema does not by itself specify that model.

## 4. R4 — Gold-audit selection

The primary verifier-calibration analysis accepts gold audits only under one of these declared designs:

1. **Known randomized audit sampling:** the selection probability is recorded, is strictly between zero and one in target strata, and the audit-selection design is retained in diagnostics. If audit selection is parameter-independent by design, inference may condition on the realized selection indicators while preserving the known probabilities for design audit and any required weighting/design-based analysis.
2. **Conditionally ignorable audit sampling:** the complete selection conditioning set is recorded and the assumption is declared in the dataset protocol. The likelihood conditions on that recorded set.

If audit selection may depend on unobserved integrity or unrecorded evidence, the selected audit subset is not treated as representative. Either model the selection mechanism with defensible data or restrict the estimand to the selected-audit population and label it accordingly.

The optional `IntegrityAuditTrace.audit_selection_probability` must be validated and retained. For operational/calibration records, the per-artifact `gold_audit_selected`, `gold_label`, and protocol ID are authoritative for which labels are present; the dataset provenance must separately state the selection design and its probabilities/conditioning variables. A missing selection design is not assumed ignorable.

## 5. R5 — Context observation modes

| Schema mode | Likelihood factor | Required interpretation |
|---|---|---|
| DIRECT | Exact indicator `1[u = observed_context_label]` | Context label is exact. Telemetry may be included only if the dataset protocol explicitly says it is also observed and conditionally modeled. |
| NOISY_TELEMETRY | Telemetry measurement model `p(x | u)` | No direct context label is exposed. Telemetry values and their observation flag are required. |
| LATENT | No context measurement factor | Neither direct label nor observed telemetry is available. Sum over the shared episode context. |
| PARTIAL_LABELS | Exact context indicator for labelled episodes; no direct-label factor for unlabelled episodes | A missing direct label is not outcome missingness. Telemetry, if present, must be separately declared and modeled; the current schema validator's PARTIAL_LABELS mode permits labels but does not itself define telemetry semantics. |

A direct label and noisy telemetry may both be used only under an explicit joint measurement model and a declared conditional-independence assumption (or a joint sensor model). Do not multiply independent measurement factors by default merely because both fields exist.

## 6. Episode eligibility for the first likelihood implementation

An episode is eligible for the primary conditional-on-actions likelihood only if:
1. all required artifact IDs are present exactly once;
2. all required actions are assigned and observed;
3. every completed attempted operation with an unobserved terminal outcome has a declared supported missingness mechanism;
4. no attempted-but-incomplete operation is present;
5. all event flags satisfy the primary support in Section 2;
6. context observation fields are valid for the declared context mode;
7. gold-audit selection follows a declared supported design whenever gold labels are used.
8. every assigned `RECOMPUTE` action has `eligibility_evaluated=True`.
9. no assigned `PRESERVE` action is marked `eligible=True`; such a trace is excluded with `PRESERVE_ACTION_MARKED_ELIGIBLE`.

An episode failing one of these conditions is excluded from the primary fit with a machine-readable exclusion reason. Structural contradictions remain hard validation errors, not exclusions.

## 7. Executable eligibility boundary

The first implementation keeps general trace validity separate from primary-fit
eligibility:

- `race.v2.trace_schema` validates record structure and event consistency.
- `race.v2.primary_likelihood.assess_primary_likelihood_eligibility` returns a
  `PrimaryLikelihoodAssessment` with stable exclusion codes and artifact-level
  attribution. It does not mutate, discard, or coerce the trace.
- An attempted but incomplete operation is represented with
  `attempted=True`, `completed=False`, no terminal outcome, and
  `MissingnessMechanism.NONE`. It is an interruption, not an outcome-missingness
  event. The generic schema therefore requires a missingness mechanism only
  for a completed attempted operation whose outcome is unobserved.
- The caller may pass a non-NONE mechanism as configured only when the
  corresponding likelihood parameters/covariates or explicit sensitivity
  model are actually supplied to the fitting procedure.
- Gold-audit labels remain excluded unless the caller has independently
  validated the audit-selection design against the dataset protocol.
- An assigned `RECOMPUTE` action with `eligibility_evaluated=False` is excluded
  with the stable reason `RECOMPUTE_ELIGIBILITY_NOT_EVALUATED`, attributed to
  the affected artifact. This is a primary-fit support exclusion, even when
  the action would be blocked by an invalid immediate prerequisite. The
  transition evaluators therefore reject such a trace at the eligibility
  boundary rather than interpreting it as an ordinary blocked no-op.
- An assigned `PRESERVE` action marked `eligible=True` is excluded with the
  stable reason `PRESERVE_ACTION_MARKED_ELIGIBLE`, attributed to the affected
  artifact. Eligibility is meaningful only for a recomputation decision;
  the transition and missingness-aware evaluators reject this contradictory
  trace at the primary-fit boundary rather than assigning it a zero transition
  probability. Regression tests cover the assessor and both evaluator paths.

The assessment is an eligibility gate, not a likelihood evaluator. It does not
establish statistical identifiability, fit a missingness model, or prove that
audit selection is ignorable.

## 8. Required reporting

Every fit must publish:
- total episodes/groups and primary-fit episodes/groups;
- exclusions by reason, artifact, policy version, and split;
- UNKNOWN missingness counts;
- attempted-but-incomplete counts;
- unassigned-action counts;
- gold-audit counts and selection-design metadata;
- context-mode counts and telemetry/direct-label availability;
- blocked counts separately from attempted counts.

## 9. Freeze status and non-goals

This contract freezes a conservative support definition for the first hand-computable likelihood fixtures. It does not implement a stochastic completion model, partial-action policy model, informative audit-selection model, telemetry-plus-direct-label joint model, or a general missingness model for unknown mechanisms.

Before estimator implementation, encode the event support in schema tests and define hand-derived expected values for F1–F10. The eligibility gate for unevaluated recompute actions and the exclusion of preserve actions incorrectly marked eligible are covered by primary-assessor and transition/missingness-evaluator regressions. The complete RACE v2 suite passed 327 tests on 2026-12-11. If subsequent evidence requires changing this contract, version the protocol and regenerate affected fixtures; do not silently change the meaning of existing trace data.
