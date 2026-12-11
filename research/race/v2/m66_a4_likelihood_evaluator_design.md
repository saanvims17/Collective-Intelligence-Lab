# M6.6-A.4 — Exact-Enumeration Likelihood Evaluator Design

**Branch:** `research/race-v2-stochastic-simulator`  
**Status:** Implemented and regression-tested single-episode evaluator; no estimator or parameter fitting is claimed  
**Depends on:** M6.6 observed-data likelihood, schema alignment contract, and F1–F10 hand-computable fixtures

## 1. Objective and boundary

Implement a deterministic, single-episode observed-data likelihood evaluator for the frozen three-artifact chain A -> B -> C. The first implementation is an auditable finite sum over the eight initial integrity states and the two shared execution contexts, with additional summation over completed-but-unobserved recomputation outcomes.

This is a likelihood evaluator, not an optimizer, estimator, identifiability test, or simulation engine. It must not fit parameters or infer that the model is empirically valid. Dataset-level likelihood is the sum of episode log-likelihoods only after the single-episode evaluator is independently verified.

The first supported graph is exactly A -> B -> C. General DAG support is deferred; the trace schema's arbitrary artifact IDs must not be mistaken for a general likelihood implementation.

## 2. Public API proposal

Add `race.v2.observed_likelihood` with immutable, validated configuration records:

- `InitialStateParameters(q, p_c_valid)`: compatibility prior for A/B and independent C. Validate q in [0.8, 0.9] and p_c_valid in [0, 1].
- `ContextParameters(mu, context_names=("H", "D"))`: one episode-level context prior, P(H)=mu and P(D)=1-mu.
- `RecomputeParameters(probabilities)`: artifact/context success probabilities for A, B and C.
- `VerifierParameters(error_rates)`: per-artifact false-acceptance alpha and false-rejection beta.
- `TelemetryParameters(binary_sensor_models)`: explicit mapping from observed telemetry fields/values to P(x | context); no inference from arbitrary metadata.
- `MissingnessParameters(probabilities)`: explicit P(outcome_observed=False | outcome, artifact, observed covariates) values. The initial evaluator supports MCAR and MNAR fixture forms. MAR is rejected until a concrete observed-covariate parameterization is frozen.
- `LikelihoodConfiguration(...)`: bundles the above, the required artifact order, and an explicit action-likelihood mode.

Expose:

- `evaluate_episode_likelihood(trace, configuration, *, exact_initial_state=None, include_action_assignment=False, action_assignment_factorization_supported=False, gold_audit_selection_supported=False)`
- a result record containing probability, log_probability (negative infinity at zero), event-support diagnostics, and the number of latent branches evaluated.

All probabilities and nuisance parameters must be finite and in [0,1]. Missing required parameter keys must raise a clear configuration error; no defaults may silently fill missing model parameters.

## 3. Exact-state fixture input and leakage boundary

The operational trace schema intentionally has no field for evaluator-only true initial states. F1–F3 and F5–F9 include S0 oracle subcases with exact initial states, while F4 marginalizes hidden states.

Therefore `exact_initial_state` is a separate explicit evaluator argument, not a field on `OperationalTrace` or `CalibrationTrace`. It represents a fixture/controlled-design conditioning input and must be documented as unavailable to ordinary estimator-facing evaluation. Production observed-data evaluation omits it and sums over all eight states. Tests must prove that serializing or validating a trace does not acquire hidden state from this argument.

F5 uses exact initial state A=1 and a selected gold label A=0; the perfect-audit measurement factor is zero. This is a deliberate oracle contradiction test, not a claim that the estimator observes both facts independently in a production dataset.

## 4. Initial-state prior

For state (a,b,c):

- P(A=1,B=1)=q
- P(A=1,B=0)=P(A=0,B=1)=0.9-q
- P(A=0,B=0)=q-0.8
- P(C=1)=p_c_valid, independent of (A,B)
- P(U=H)=mu; initial states are independent of U

The evaluator must enumerate the joint A/B prior directly. It must not replace it with independent Bernoulli(0.9) marginals. The eight-state prior must sum to one within the documented numerical tolerance.

## 5. Per-branch factorization and order

For each initial state and each single episode context:

1. Multiply the initial-state/context prior.
2. Apply initial ordinary-verifier factors using the latent initial state.
3. Apply selected perfect gold-audit indicator factors using the latent initial state.
4. Apply the context observation factor exactly once: direct-label indicator, noisy telemetry likelihood, no factor for latent context, or partial-label indicator only when a label is present.
5. Process A, B, C in dependency order, branching only over an eligible attempted recomputation outcome that is unobserved.

The shared context is selected once per episode. Do not multiply independent per-artifact context mixtures.

### Recovery transition semantics

- PRESERVE: post-action state equals pre-action state; no recomputation Bernoulli factor.
- RECOMPUTE with all prerequisites valid: the artifact must be eligible and attempted for a completed terminal outcome in the primary model. An observed outcome contributes its Bernoulli probability. A completed unobserved outcome is summed over r in {0,1}, multiplying P(r | context) by its configured missingness probability.
- RECOMPUTE with any prerequisite invalid: the action is blocked, must be ineligible and unattempted, has no Bernoulli outcome and no missingness factor, and its post-action state is invalid under the frozen fixture semantics.
- A record that claims an attempted child recomputation after a failed prerequisite has zero event support. Return zero with a stable diagnostic; do not multiply by the child's recomputation probability.
- Attempted-but-incomplete operations remain outside the primary likelihood and must be excluded by the eligibility assessment.

The evaluator must check trace eligibility before summing. It must not coerce unknown missingness, unassigned actions, or unsupported audit selection into a supported mechanism.

## 6. Observation factors

### Ordinary verifier

For latent initial state s and observed verifier value v:

- P(v=1 | s=1)=1-beta
- P(v=0 | s=1)=beta
- P(v=1 | s=0)=alpha
- P(v=0 | s=0)=1-alpha

Apply only when an ordinary verifier observation is present. Do not apply this factor to gold labels.

### Gold audit

A selected gold label contributes the perfect indicator 1[label = latent state]. Selection-design support is an independent eligibility/provenance gate. Do not treat gold labels as noisy ordinary verifier observations.

### Context telemetry

Use exactly one declared measurement model for the trace's context-observation mode. Direct labels are exact indicators. Noisy telemetry uses the configured sensor likelihood. Latent context has no measurement factor. Partial labels use an exact indicator only on labeled episodes. Direct label plus telemetry is unsupported in this first implementation unless a future version explicitly freezes a joint sensor model.

### Missing outcomes

For an attempted, completed, unobserved recomputation, sum the latent terminal outcome jointly with the missingness probability:

`sum_r P(r | artifact, context) P(M=0 | r, artifact, observed covariates)`.

MCAR must be independent of r. MNAR may depend on r. MAR is not implemented until the observed covariates and conditional model are explicitly represented. UNKNOWN is never mapped to another mechanism. No missingness factor exists for blocked or unattempted actions.

### Action assignment

The default likelihood is conditional on the recorded action vector. The optional
joint-action factor is restricted to randomized, fully assigned action vectors
with recorded, known, parameter-independent assignment probabilities.

The evaluator multiplies per-artifact assignment probabilities only when the
caller explicitly attests that the assignments factorize jointly. Randomization
alone does not establish this independence, and the evaluator does not infer
the factorization from marginal propensities. This attestation is an external
design assertion.

Historical-policy joint-action factors, partially assigned vectors, and
dependent joint or sequential assignment mechanisms are unsupported. A future
extension must accept the actual joint propensity or sequential conditional
propensities. Assignment probabilities must never be folded into recomputation
reliability or silently included in the default conditional likelihood.

## 7. F1–F10 implementation mapping

| Fixture | Required evaluator path                                                                                                                          |
| ------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| F1      | Exact initial state, direct H context, two observed recomputation outcomes                                                                       |
| F2      | Exact initial state, latent context, one shared context mixture                                                                                  |
| F3      | Exact initial state, failed A, blocked B with no B outcome factor                                                                                |
| F4      | Hidden initial state, latent context, ordinary verifier factors, all eight states                                                                |
| F5      | Exact initial A=1 plus contradictory selected perfect gold label A=0; likelihood zero                                                            |
| F6      | Exact initial state, direct H, MCAR missing A outcome integrated over r                                                                          |
| F7      | Exact initial state, direct H, MNAR missing A outcome integrated over r                                                                          |
| F8      | Exact initial state, latent telemetry and direct-context-plus-telemetry comparison only if schema/config supports the declared direct joint mode |
| F9      | F1 conditional likelihood plus a separate joint-action factor, with recorded randomized assignment probabilities and explicit joint-factorization attestation |
| F10     | Exact initial state, failed A followed by impossible attempted B; zero with event-support diagnostic                                             |

F8's direct-context-plus-telemetry subcase is a known schema/design tension: the current `DIRECT` trace validator permits telemetry fields, but the alignment contract requires an explicit joint measurement model. The evaluator must reject that combination unless the configuration declares the joint model. The latent-telemetry case remains supported.

## 8. Numerical and diagnostic requirements

- Use ordinary double precision for the initial implementation; use `math.fsum` for branch accumulation.
- Reject NaN, infinity, negative probabilities, and invalid parameter domains.
- Preserve exact zero likelihood and return `log_probability=-inf`.
- Do not clip probabilities to hide invalid input.
- Return stable diagnostics for invalid event support and eligibility exclusions.
- Keep conditional-on-actions likelihood and joint action likelihood separately visible in the result.
- Do not expose latent branch details as estimator-visible trace data.
- Tests must compare against F1–F10 values stated independently in the frozen fixture document, never by calling the evaluator to generate expected values.

## 9. Implementation sequence

1. Implement validated parameter/configuration records and prior enumeration; test prior normalization and A/B dependence.
2. Implement deterministic branch transition logic for observed outcomes and blocked actions; pass F1–F3 and F10.
3. Add ordinary verifier and perfect gold-audit factors; pass F4–F5.
4. Add MCAR/MNAR missing-outcome integration; pass F6–F7.
5. Add context telemetry modes and explicit joint-mode guard; pass F8.
6. Add optional joint-action factor with explicit factorization attestation; pass F9.
7. Add API exports, full regression suite, and a reproducibility note.

Do not begin optimization, fitting, asymptotic inference, or identifiability claims until all ten fixture tests pass and the implementation has independent review.

## 10. Explicit non-goals

This first evaluator does not implement MAR, UNKNOWN missingness, incomplete-execution censoring, informative audit selection, arbitrary DAGs, a historical-policy action model, joint estimation of nuisance parameters, parameter optimization, confidence intervals, or a simulation benchmark. Those require separately versioned assumptions and tests.
