# M6.6-A.3 — Independent Mathematical and Schema Review

**Branch:** `research/race-v2-stochastic-simulator`  
**Review scope:** observed-data likelihood derivation and correspondence with the M6.6 trace schema  
**Status:** first-pass review; implementation gates remain open

## 1. Overall assessment

The core probability construction in `m66_observed_data_likelihood.md` is algebraically coherent under its stated compatibility-model assumptions:

- The A/B joint mass function is consistent with fixed marginals of 0.9 and q in [0.8, 0.9].
- The initial C state and episode context are factorized exactly as declared in the parent specification.
- A single episode-level context is marginalized once, rather than independently per artifact.
- Attempted-but-unobserved recomputation outcomes are summed over with their missingness probabilities.
- Blocked child actions are represented as deterministic transitions, not as Bernoulli failures.
- The action-assignment factor is separated from the recovery transition model.

No algebraic contradiction was found in these core pieces during this first-pass review. This is not a proof of global identifiability, a validation against real traces, or an independent numerical implementation.

## 2. Required schema-alignment decisions

### R1 — UNKNOWN missingness mechanism

The trace schema permits `MissingnessMechanism.UNKNOWN`, while the likelihood defines MCAR, MAR and MNAR only.

Required behavior:
- Do not silently map UNKNOWN to MCAR, MAR, or MAR-ignorable.
- Either reject UNKNOWN records from the primary likelihood fit, or place them in a separately declared sensitivity model.
- Report their count by artifact and episode group.
- Keep UNKNOWN distinct from NONE: NONE is valid for records without an attempted outcome; UNKNOWN describes an attempted outcome whose observation mechanism is not characterized.

### R2 — Event-state support

The schema stores `attempted`, `completed`, `outcome_verified`, `outcome_observed`, and `independently_verified` separately. The baseline likelihood says completion and verification are deterministic/support indicators unless extended stochastic event models are introduced, but it does not yet give the exact accepted event-state support.

Before implementation, specify:
- Whether an observed recomputation outcome requires `completed=True`.
- Whether an attempted but incomplete operation can have a meaningful observed binary outcome (for example, a recorded failure result).
- Whether `outcome_verified=True` requires an observed outcome, or whether verification can be recorded through a separate evidence path.
- Which event combinations are structurally invalid, which are valid but outside the baseline likelihood, and which receive probability zero.

Do not silently interpret `outcome_observed`, `outcome_verified`, and `independently_verified` as equivalent.

### R3 — Unassigned actions

The schema permits `action_assigned=False` with `action=None`. The likelihood currently writes the action vector as though the assigned action for each artifact is known.

Before implementation, define one explicit policy:
- Exclude unassigned-action episodes from the conditional-on-actions baseline; or
- Include an explicit action-missingness/assignment model and marginalize the unobserved action.

Do not treat an unassigned action as PRESERVE. If a joint policy model is used, define its support over partially assigned action vectors and its conditioning information.

### R4 — Gold-audit selection probability

The schema's `IntegrityAuditTrace` records an optional `audit_selection_probability`; the operational artifact records audit selection and gold labels. The likelihood states that audit selection may be conditioned upon only when ignorable, but does not operationalize the recorded probability.

Before fitting verifier error rates:
- State whether audit selection is randomized with known probability, ignorable conditional on recorded variables, or potentially informative.
- If selection is randomized, retain and audit the selection probabilities and positivity.
- If selection depends on observed variables, specify the conditioning set.
- If selection can depend on unobserved integrity or unrecorded evidence, model the selection process or restrict the estimand; a selected gold subset must not automatically be treated as representative.

### R5 — Context observation modes

The trace schema supports DIRECT, NOISY_TELEMETRY, LATENT and PARTIAL_LABELS. The likelihood gives the relevant factors, but the implementation contract should explicitly map each mode to:
- required observed variables;
- variables omitted from the likelihood;
- whether the context label is exact or noisy;
- the allowed combination of direct labels and telemetry.

For PARTIAL_LABELS, a missing label is not a missing telemetry value unless telemetry is separately observed. Do not conflate context-label sampling with outcome missingness.

## 3. Mathematical implementation invariants

The likelihood engine should enforce these invariants:

1. Sum over all eight initial integrity states unless a state is observed exactly under the selected regime.
2. Sum over the two shared contexts exactly once per episode unless context is observed exactly.
3. Use the same context for every recomputation outcome in an episode.
4. Generate a Bernoulli recomputation outcome only for an attempted, eligible recomputation.
5. For an attempted outcome that is missing, sum over both possible latent outcomes and include the declared missingness factor.
6. For blocked or unattempted artifacts, generate no recomputation outcome and no outcome-missingness factor.
7. Apply observed ordinary-verifier and selected gold-audit factors to the corresponding latent initial states.
8. Reject or assign zero probability to latent trajectories inconsistent with recorded event semantics.
9. Keep action assignment and audit selection mechanisms distinct from the integrity transition kernel.
10. Keep estimator-visible trace data separate from hidden benchmark ground truth.

## 4. Review disposition

**Disposition: conditionally coherent; not yet implementation-ready.**

The core latent-state, shared-context, transition, and outcome-missingness factorization is suitable to proceed to hand-computable fixture design. The five schema-alignment decisions above must be frozen in the fixture contract before the likelihood engine is implemented.

Recommended order:
1. Resolve R1–R5 in a short implementation contract.
2. Define exact expected values for F1–F10 independently by hand.
3. Implement a transparent exhaustive trajectory enumerator.
4. Compare the implementation with the hand-derived fixtures.
5. Only then add parameter fitting and identifiability diagnostics.

This review is a first-pass internal consistency audit, not a claim of external peer review or empirical validation.
