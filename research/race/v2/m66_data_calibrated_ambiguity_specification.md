# M6.6 Data-Calibrated Ambiguity Sets — Formal Research Specification

**Project:** RACE — Reliability-Aware Recovery and Coordination in Multi-Agent Systems  
**Milestone:** M6.6-A.1/A.2  
**Status:** Research design; observed-data likelihood and estimator implementation are pending  
**Branch:** `research/race-v2-stochastic-simulator`  
**Baseline:** M6.5 robust parameter optimizer and audited synthetic factorial experiment

## 1. Research question

Can ambiguity sets for the initial-integrity, shared-context, and action-conditioned recomputation parameters of RACE be constructed from execution traces so that their statistical coverage and their effect on recovery reliability and conservatism can be measured out of sample?

M6.5 supplied a robust parameter optimizer and used manually selected rectangular radii. Those radii were sensitivity parameters, not confidence intervals. M6.6 must estimate model parameters from observations and construct uncertainty sets using a declared statistical procedure.

The research question has two separate parts:

1. **Statistical construction:** what uncertainty set is supported by the observed trace data, under which sampling and model assumptions?
2. **Decision impact:** how does that set change recovery feasibility, false-feasible decisions, false-infeasible decisions, and recovery cost when plans are evaluated under a common reference model?

A valid statistical coverage statement does not by itself establish real-world recovery reliability. A robust-planning guarantee remains conditional on both parameter-set coverage and correctness of the transition model.

## 2. Scope and staged plan

M6.6-A formalizes the data and statistical model before implementation.

- **M6.6-A.1:** joint episode likelihood and parameter identifiability.
- **M6.6-A.2:** latent execution process, observation process, trace schema, action assignment, missingness, and synthetic benchmark regimes.
- **M6.6-A.3:** derive the observed-data likelihood by marginalizing hidden states and context; identify estimable and non-identifiable regimes.
- **M6.6-B:** implement controlled synthetic trace generation and parameter estimation.
- **M6.6-C:** construct and calibrate uncertainty sets using independent calibration data.
- **M6.6-D:** evaluate coverage and recovery decisions on held-out groups.
- **M6.6-E:** compare calibrated robust planning with nominal and existing baselines.

No estimator, generator, or M6.5 optimizer behavior is changed by this design document. The M6.5 implementation remains the compatibility baseline.

## 3. Compatibility model inherited from M6.5

The first controlled study retains three artifacts with the semantic dependency chain:

`A -> B -> C`

Each initial integrity state `S_i` is binary, with 1 denoting valid.

The M6.5 controlled model fixes:

```text
P(S_A=1) = P(S_B=1) = P(S_C=1) = 0.9
q = P(S_A=1, S_B=1), 0.8 <= q <= 0.9
C is initially independent of (A,B)
(S_A,S_B,S_C) is independent of U
```

The A/B joint mass is:

```text
P(1,1) = q
P(1,0) = 0.9 - q
P(0,1) = 0.9 - q
P(0,0) = q - 0.8
```

The shared execution context is `U in {H,D}`, with `P(U=H)=mu`. For an eligible recomputation of artifact `i`:

```text
P(R_i=1 | U=u, prerequisites valid) = rho_i,u
```

The same context is shared by all recomputations in one episode. Recompute outcomes are conditionally independent given context and valid post-action prerequisites. A child recomputation is blocked when its required post-action parent is invalid.

The eight-dimensional M6.5 parameter vector is:

```text
theta = (q, mu,
         rho_A,H, rho_A,D,
         rho_B,H, rho_B,D,
         rho_C,H, rho_C,D)
```

These assumptions are inherited for controlled comparability, not asserted as empirically established facts.

### 3.1 Required extension beyond the fixed-marginal pilot

The M6.5 parameterization fixes all three initial marginals and estimates only A/B dependence through q. That is insufficient for a general data-calibrated system if initial validity rates vary across tasks or environments.

M6.6 must therefore distinguish:

- **Compatibility parameterization:** retain fixed 0.90 marginals and estimate q, so results can be compared directly with M6.5.
- **Expanded initial-integrity model:** estimate the initial joint distribution over (S_A,S_B,S_C), or a clearly justified lower-dimensional parameterization of it.

An unrestricted binary three-artifact joint distribution has seven free parameters. It must not be silently reduced to the M6.5 one-parameter A/B family. The expanded model should be a later, separately identified configuration, not a retroactive change to M6.5.

## 4. Latent execution process

For episode `e`, define the latent initial state and context:

```text
Z_e = (S_A,e, S_B,e, S_C,e, U_e)
```

The initial state distribution follows Section 3 in the compatibility experiment. The context is drawn once per episode:

```text
P(U_e=H) = mu
P(U_e=D) = 1-mu
```

The baseline independence assumption is:

```text
(S_A,e, S_B,e, S_C,e) independent of U_e
```

This is an explicit factorization assumption. M6.6 should include a later sensitivity experiment in which initial integrity and context are dependent, because task difficulty or infrastructure conditions may affect both.

For each artifact, the recovery action is either PRESERVE or RECOMPUTE. Actions are assigned before the corresponding action outcome is observed. Execution is processed in topological order.

- PRESERVE: `S'_i = S_i`.
- Eligible RECOMPUTE: sample `R_i ~ Bernoulli(rho_i,U)`, then `S'_i=R_i`.
- Ineligible RECOMPUTE: no attempt occurs; the child is not assigned a fabricated failure outcome. Its post-action validity follows the declared blocked-transition semantics (invalid when a required parent is invalid).

For the chain A -> B -> C:

```text
eligible_A = 1[A is assigned RECOMPUTE]
eligible_B = 1[B is assigned RECOMPUTE and S'_A=1]
eligible_C = 1[C is assigned RECOMPUTE and S'_B=1]
```

Eligibility and actual attempt status must be recorded separately. A child that was not attempted because its prerequisite was invalid is not a failed stochastic recomputation.

## 5. Observation process

The estimator receives an observed trace, not the hidden execution state.

For episode `e`, define:

```text
O_e = (X_e, V_e, S_tilde_e, U_tilde_e,
       A_e, p(A_e | H_e), E_e, R_obs_e, M_e)
```

where:

- `X_e`: observed telemetry;
- `V_e`: verification metadata and evidence;
- `S_tilde_e`: ordinary initial-integrity verification labels;
- `U_tilde_e`: optional observed context label;
- `A_e`: assigned recovery actions;
- `p(A_e | H_e)`: action-assignment probability, when available;
- `E_e`: eligibility and attempt indicators;
- `R_obs_e`: recorded recomputation outcomes;
- `M_e`: outcome-observation indicators.

The hidden values `S_e`, `U_e`, true recomputation outcomes when unobserved, and true final states belong in a separate benchmark-only ground-truth record. They must never be passed to the estimator.

## 6. Noisy integrity verification

For artifact `i`, let `S_i` be true initial integrity and `S_tilde_i` the ordinary verifier label. Define:

```text
alpha_i = P(S_tilde_i=1 | S_i=0)  # false acceptance
beta_i  = P(S_tilde_i=0 | S_i=1)  # false rejection
```

Therefore:

```text
P(S_tilde_i=1 | S_i=1) = 1-beta_i
P(S_tilde_i=1 | S_i=0) = alpha_i
```

A gold-standard audit label, when available, is a separately recorded adjudication of true integrity under a declared protocol. The synthetic generator knows the hidden state, but the estimator may only receive the gold-standard label for episodes/artifacts explicitly assigned to the audit subset.

**Identifiability warning:** a single unvalidated noisy verifier generally does not identify both true integrity prevalence and its false-acceptance/false-rejection rates. A high acceptance rate can arise from high true validity or a verifier with a high false-acceptance rate. The design therefore includes a gold-standard subset or externally validated verifier error rates. If neither is available, the estimator must report the corresponding non-identifiability or sensitivity assumptions.

M6.6 must not treat ordinary verification labels as ground truth by default.

## 7. Context telemetry and context labels

The true context `U_e` may be directly observed, partially labelled, or latent.

For a first binary telemetry baseline, let `X_e in {0,1}` and specify:

```text
P(X_e=1 | U_e=H) = sensitivity_X
P(X_e=1 | U_e=D) = false_positive_X
```

Telemetry is evidence about context, not an automatic ground-truth context label.

The benchmark must support four regimes:

1. context directly observed;
2. context latent with noisy telemetry;
3. context latent without telemetry;
4. context labels observed for only a subset of episodes.

The latent-context likelihood must marginalize the shared context once per episode. It must not independently marginalize U for A, B, and C, because that would remove the common-cause dependence the model is intended to represent.

A two-class latent-context model can have label-switching symmetry. If labels are not directly observed, impose and test an explicit convention such as `rho_i,H > rho_i,D` for the relevant artifacts. This ordering is a substantive assumption and must not be forced when the data contradict it. Degenerate mixtures and weakly separated classes must be diagnosed.

## 8. Action assignment and selection

Let `H_e` denote all information legitimately available to the recovery policy before action assignment. The action mechanism is:

```text
P(A_e | H_e)
```

Two data regimes are required.

### 8.1 Controlled randomized assignment

Use a declared policy with known action probabilities. For example:

```text
P(A_i=RECOMPUTE | H_e) = p_i(H_e)
```

Where safe and semantically eligible, both action choices should have nonzero probability in relevant strata. This supports action overlap and reduces policy-induced selection.

### 8.2 Historical policy assignment

When using traces from an existing policy, record the policy version, decision inputs, selected action, and assignment probability if available. Historical assignment may depend on unobserved factors; adjustment methods do not automatically eliminate unobserved confounding.

The generator and estimator must respect the information boundary: the action policy may use observed labels and telemetry, but it must not access hidden true integrity or hidden context unless that variable is explicitly observable in the relevant regime.

For any inverse-propensity or policy-adjustment analysis, require recorded assignment probabilities, adequate overlap/positivity, and a justified no-unmeasured-confounding assumption. Do not claim that weighting alone repairs arbitrary selection bias.

## 9. Dependency gating and outcome semantics

Record these events distinctly:

- action assigned;
- prerequisite eligibility evaluated;
- operation attempted;
- operation completed;
- operation outcome verified;
- outcome record observed by the logging system.

For artifact `i`, define eligibility `G_i` and attempt indicator `T_i`. A recomputation outcome is generated only if action is RECOMPUTE and prerequisites are valid. A blocked action has `T_i=0`, not `R_i=0`.

If an operation was attempted but its result was not observed, record an unknown outcome with a missingness indicator. Do not recode it as failure or success.

This event distinction is mandatory for correct likelihood construction and auditability.

## 10. Missingness model

For an attempted outcome, define:

```text
M_i = 1 if the outcome is observed
M_i = 0 if the outcome is missing
```

The benchmark includes three mechanisms:

- **MCAR:** observation is independent of latent and observed execution variables.
- **MAR:** observation may depend on recorded variables, such as telemetry, action, or known logging conditions.
- **MNAR:** observation depends on the unobserved outcome or hidden state.

Illustrative mechanisms:

```text
MCAR:
P(M_i=1) = 1 - m

MAR:
P(M_i=1 | X, A) =
    sigmoid(gamma_0 + gamma_1*X + gamma_2*1[A_i=RECOMPUTE])

MNAR:
P(M_i=1 | X, A, R_i) =
    sigmoid(gamma_0 + gamma_1*X + gamma_2*R_i)
```

These are benchmark families, not a claim that a logistic model is universally appropriate.

MAR is not automatically ignorable in every likelihood: ignorability depends on the missingness mechanism and parameter distinctness assumptions. MNAR generally requires an explicit joint missingness model or sensitivity analysis; dropping missing rows does not solve it.

The data schema must distinguish:
- not eligible;
- eligible but not assigned RECOMPUTE;
- assigned but not attempted;
- attempted and observed;
- attempted but outcome missing;
- attempted and independently verified failed/succeeded.

## 11. Joint likelihood and identifiability — current derivation boundary

When initial integrity and context are directly observed, the ideal complete-data likelihood has episode contribution:

```text
pi_q(S_A,S_B) * pi_C(S_C) * pi_U(U)
* product over eligible i of
    rho_i,U ^ R_i * (1-rho_i,U) ^ (1-R_i)
```

where `pi_q`, `pi_C`, and `pi_U` are the distributions specified in Section 3. This is the complete-data baseline under the conditional-independence assumptions.

When context is latent but recomputation outcomes are observed, the context contribution must be marginalized once per episode:

```text
mu * product_i Bernoulli(R_i; rho_i,H)
+ (1-mu) * product_i Bernoulli(R_i; rho_i,D)
```

The initial-integrity contribution is also marginalized over hidden states when only noisy labels are observed.

**The complete observed-data likelihood is not yet frozen in this milestone.** M6.6-A.3 must derive it for the joint observation process, including noisy integrity labels, optional gold labels, latent context and telemetry, action assignment, dependency eligibility, and MCAR/MAR/MNAR missing outcomes. The likelihood must avoid double-counting action probabilities when inference conditions on the assigned actions under a justified ignorable assignment mechanism.

### 11.1 Identifiability requirements

- `q` requires paired initial A/B information. Separate marginal labels alone do not identify their joint dependence.
- The expanded initial joint distribution requires enough joint-state observations or a justified structural model; the M6.5 fixed-marginal family is only a restricted compatibility case.
- `mu` and context-specific `rho` values require observed context labels or sufficiently informative repeated outcome patterns and identifiable latent-class assumptions.
- Each `rho_i,u` requires eligible attempted recomputations with outcome information in context u, or a justified latent-context equivalent.
- Parent gating can create structural missingness for B and C; lack of eligible exposure is not ordinary random missingness.
- No estimator may report an empirically identified parameter when its required exposure or labels are absent.

Required diagnostics include observation counts, context-specific exposure, action overlap, gold-label counts, likelihood/Hessian rank, Hessian condition number, profile likelihood, boundary estimates, parameter correlations, and bootstrap convergence. Numerical optimizer convergence alone is not an identifiability test.

## 12. Synthetic benchmark regimes

Use independent execution groups as sampling units. The initial staged regimes are:

| Regime | Integrity labels | Context | Missingness | Primary purpose |
|---|---|---|---|---|
| S0 | Perfect | Observed | None | Validate complete-data likelihood |
| S1 | Perfect | Latent | None | Validate shared latent-context likelihood |
| S2 | Noisy + gold subset | Observed | None | Validate measurement-error handling |
| S3 | Noisy + gold subset | Latent + telemetry | None | Validate joint observation model |
| S4 | Noisy + gold subset | Latent + telemetry | MCAR | Validate incomplete traces |
| S5 | Noisy + gold subset | Latent + telemetry | MAR | Test conditional missingness |
| S6 | Noisy + gold subset | Latent + telemetry | MNAR | Quantify sensitivity to unobserved selection |
| S7 | As above | Varying | Varying | Test distribution shift |

Start with S0 and add one observation complication at a time. S6 is a sensitivity-analysis regime; do not imply MNAR parameters are identified without additional assumptions or validation data.

The synthetic ground-truth parameter vector must be fixed in each experiment manifest. Parameter estimation and ambiguity-set construction receive only observed traces. Hidden truth is used only for post-hoc estimation-error, coverage, and decision evaluation.

## 13. Trace schema

Each episode has a stable `episode_id` and an independent `group_id`. A normalized logical record includes:

- episode/group identifiers and timestamp;
- graph identifier and graph version;
- observed telemetry and telemetry-observed flag;
- per-artifact ordinary verification label and source;
- gold-standard audit label and audit-selection indicator, if applicable;
- assigned action and action-assignment probability;
- prerequisite eligibility, attempt status and completion status;
- observed recomputation outcome and outcome-observed flag;
- missingness mechanism/configuration identifier;
- policy version and observation-schema version.

A compact illustrative JSON record:

```json
{
  "episode_id": "episode_000001",
  "group_id": "independent_group_001",
  "graph_id": "A_to_B_to_C",
  "telemetry": {
    "health_signal": 1,
    "telemetry_observed": true
  },
  "artifacts": {
    "A": {
      "initial_verification": 1,
      "verification_source": "standard_verifier",
      "gold_label": null,
      "gold_audit_selected": false,
      "action": "PRESERVE",
      "eligible": true,
      "attempted": false,
      "recompute_outcome": null,
      "outcome_observed": true
    }
  },
  "action_policy": {
    "policy_id": "randomized_v1",
    "assignment_probability_recorded": true
  }
}
```

The example shows one artifact only for brevity. A valid episode record contains A, B, and C. Hidden ground truth is stored in a separate file keyed by episode ID and excluded from estimator input.

## 14. Data partitioning and leakage prevention

Partition at the independent group level, not at artifact-row level. Episodes from the same dependent task, repository, session, or execution group must not be split across training, calibration, and test sets.

- **Training:** estimate model parameters and fit any data-dependent estimator.
- **Calibration:** calibrate the uncertainty-set score/threshold after the estimator is frozen.
- **Test:** evaluate parameter coverage and recovery decisions once, without tuning on test results.

For time-dependent traces, use a time-aware or group-aware design that reflects the intended deployment setting. Random shuffling does not establish exchangeability.

If split conformal is evaluated, state its exchangeability unit and guarantee precisely. Standard split-conformal marginal coverage does not automatically apply to temporally dependent or clustered records. A conformal set for a future episode-level parameter is not automatically a confidence region for one fixed global parameter vector.

## 15. Candidate ambiguity-set methods

M6.6 should compare methods rather than assume one method is novel or universally superior.

1. **Fixed-radius baseline:** retain M6.5 radii as a non-statistical sensitivity baseline only.
2. **Joint parametric confidence region:** estimate the joint likelihood and construct a likelihood-based region; evaluate finite-sample behavior with a cluster-level parametric bootstrap. Bootstrap coverage is approximate and model-dependent unless a separate theorem establishes otherwise.
3. **Episode-level conformal comparator:** use only when the prediction target, exchangeability unit, and calibration protocol are well-defined. Distinguish prediction-set coverage for episode-varying parameters from confidence-set coverage for a fixed parameter.
4. **Decision-aware set comparator:** investigate only after a valid coverage procedure is established. Any data-dependent set shaping must be followed by independent recalibration. Decision-aware conformal robust optimization already exists in the literature; applying it alone is not a RACE novelty claim.

The primary initial candidate is the joint parametric confidence region for a fixed shared parameter model. Conformal methods remain comparators until the statistical target and sampling assumptions are resolved.

## 16. Coverage and decision evaluation

For a nominal confidence level `1-alpha`, define parameter-set coverage on independent test replicates as:

```text
coverage = 1[theta_true is in Theta_hat]
```

Report empirical coverage with an uncertainty interval and the number of independent test groups. Do not interpret a nominal 95% target as established by a small calibration/test sample.

For every test scenario, evaluate the selected plan under the same ground-truth reference model and report separately:

- parameter-set coverage;
- robust lower-bound reliability;
- true/reference reliability;
- reference feasibility;
- false-feasible and false-infeasible decisions;
- recovery cost and regret;
- ambiguity-set width/volume or another declared geometry measure;
- optimizer infeasibility;
- estimation error and identifiability diagnostics.

Mean regret must be accompanied by false-feasible and false-infeasible counts. Regret conditional on feasible selected plans can hide unsafe or infeasible decisions.

A robust feasibility statement is conditional: if the true parameter lies in the ambiguity set and the transition model is correctly specified, then a plan satisfying the worst-case constraint satisfies it at the true parameter. Empirical coverage estimates how often the first condition holds under the test sampling regime; it does not validate the transition model.

## 17. Hypotheses to test

These are falsifiable hypotheses, not established findings.

- **H1:** Jointly calibrated parameter sets provide better reliability protection than independently calibrated marginal intervals at comparable joint coverage.
- **H2:** Calibrated robust planning reduces false-feasible decisions relative to nominal planning.
- **H3:** Data-calibrated sets can reduce unnecessary conservatism relative to fixed radii while maintaining their declared coverage.
- **H4:** Distribution shift degrades coverage and recovery reliability unless an appropriate shift-aware procedure or recalibration is used.
- **H5:** Parameter identifiability and calibration sample size materially affect the reliability-cost trade-off.

## 18. Literature and novelty boundary

Conformal uncertainty sets for robust optimization, finite-sample uncertainty-set construction, and decision-aware conformal robust optimization are existing research directions. M6.6 must not claim novelty for simply applying conformal prediction, learning a tighter set, using a likelihood confidence region, or recalibrating on held-out data.

The RACE-specific question to investigate is the construction and evaluation of calibrated uncertainty sets for the coupled initial-integrity dependence, shared execution-context mixture, and prerequisite-gated action-conditioned recomputation parameters of a dependency-aware recovery model.

The novelty of that combination is not established by this specification. A targeted full-paper review and reproducible literature search/screening protocol remain necessary before making a novelty claim.

## 19. Acceptance criteria before estimator implementation

- [ ] A.1 joint episode likelihood and identifiability analysis reviewed.
- [ ] A.2 latent execution and observation process frozen.
- [ ] Observed-data likelihood from A.3 derived and independently checked.
- [ ] Fixed-marginal compatibility model separated from expanded initial-state model.
- [ ] Gold-standard label and context-observation regimes defined.
- [ ] Action assignment and dependency-gating semantics recorded.
- [ ] MCAR, MAR and MNAR handling and limitations explicit.
- [ ] Group-level train/calibration/test partition protocol specified.
- [ ] Synthetic ground truth separated from estimator-visible traces.
- [ ] Parameter-identifiability diagnostics specified.
- [ ] Statistical coverage target and sampling unit justified.

## 20. Interpretation limits

- The M6.5 three-artifact graph is a controlled pilot, not a general multi-agent system model.
- The initial context is shared and binary; real systems may require richer or time-varying contexts.
- Binary artifact integrity is a simplification.
- The fixed 0.90 initial marginals are retained only for compatibility experiments.
- The independence of initial integrity and context is an assumption to test, not a fact.
- Conditional independence of recomputation outcomes given context and valid prerequisites is an assumption to test, not a fact.
- Verifier error rates, telemetry error rates, and missingness mechanisms may be unknown.
- MNAR mechanisms are generally not identified from observed data alone.
- Historical action assignment may be confounded.
- Cluster bootstrap and conformal coverage require correctly specified sampling units and assumptions.
- Synthetic coverage does not establish real-world coverage or deployment reliability.
- No estimator or experiment is claimed implemented or locally tested by this document.

## 21. Immediate next milestone

**M6.6-A.3 — Observed-data likelihood.**

Derive the likelihood for each observation regime, explicitly marginalizing hidden initial integrity and shared context, incorporating verifier noise and telemetry, conditioning on or modeling action assignment, applying dependency eligibility, and handling missing outcomes. Establish which parameter combinations are identifiable in S0–S7. Only then implement the synthetic generator and estimator.
