# M6.6-A.3 — Observed-Data Likelihood Derivation

**Project:** RACE — Reliability-Aware Recovery and Coordination in Multi-Agent Systems  
**Milestone:** M6.6-A.3  
**Status:** Mathematical derivation for independent review; not implemented or empirically validated  
**Branch:** `research/race-v2-stochastic-simulator`  
**Parent specification:** `m66_data_calibrated_ambiguity_specification.md`

## 1. Objective and scope

This document derives an episode-level observed-data likelihood for the three-artifact compatibility model A -> B -> C. It makes explicit which variables are latent, which observations contribute likelihood factors, how dependency gating changes the support of the outcome process, and when action assignment may be conditioned upon.

The derivation is conditional on the generative assumptions in the parent specification. It is not evidence that those assumptions describe real agentic systems. The unrestricted seven-degree-of-freedom initial-integrity model is not silently substituted for the M6.5 compatibility model.

The primary estimand is the compatibility parameter vector

```text
theta = (q, mu,
         rho_A,H, rho_A,D,
         rho_B,H, rho_B,D,
         rho_C,H, rho_C,D)
```

Nuisance parameters may include verifier error rates, telemetry error rates, and missingness parameters. They must be declared as known, externally calibrated, or estimated jointly. Treating unknown nuisance parameters as known can create artificial identifiability.

## 2. Latent state distribution

Let the initial state be s=(s_A,s_B,s_C) in {0,1}^3 and shared context u in {H,D}. Under the compatibility model:

```text
pi_q(s_A,s_B) =
    q       if (s_A,s_B)=(1,1)
    0.9-q   if (s_A,s_B)=(1,0) or (0,1)
    q-0.8   if (s_A,s_B)=(0,0)

P(S_C=s_C) = 0.9^s_C * 0.1^(1-s_C)
P(U=H) = mu; P(U=D) = 1-mu
```

The episode prior is:

```text
p_theta(s,u) = pi_q(s_A,s_B) * pi_C(s_C) * pi_mu(u)
```

This factorization encodes both C independent of (A,B) and the initial state independent of U. Those are compatibility assumptions, not consequences of the trace data. A later expanded model must replace this prior explicitly and account for its additional degrees of freedom.

## 3. Initial-verification and context-observation factors

For artifact i, let v_i be its ordinary binary verifier label. With false-acceptance alpha_i and false-rejection beta_i:

```text
p(v_i | s_i) =
    (1-beta_i)^v_i * beta_i^(1-v_i), if s_i=1
    alpha_i^v_i * (1-alpha_i)^(1-v_i), if s_i=0
```

If ordinary verifier errors are conditionally independent across artifacts given the true initial state, the joint factor is the product over observed artifact labels. This conditional-independence assumption must be tested in misspecification experiments; correlated verifier errors require a joint measurement model.

For a selected gold-standard audit with adjudicated label g_i, the baseline assumes a perfect audit:

```text
p(g_i | s_i, audit_selected=1) = 1[g_i=s_i]
```

An audit not selected contributes no gold-label factor. Audit selection may be conditioned upon only when its design is ignorable given recorded variables. If selection depends on unrecorded integrity evidence, the selection mechanism must be modeled or the audit subset may be biased.

For binary telemetry x with sensitivity tau_1 and false-positive rate tau_0:

```text
p(x | u=H) = tau_1^x * (1-tau_1)^(1-x)
p(x | u=D) = tau_0^x * (1-tau_0)^(1-x)
```

If a direct context label l is observed, the baseline treats it as an error-free label and contributes 1[l=u]. A noisy context label requires its own measurement-error matrix. If telemetry and direct labels are both present, conditional independence given U is an explicit assumption.

## 4. Sequential dependency-gated transition kernel

Let a=(a_A,a_B,a_C) be the assigned actions, where each a_i is PRESERVE or RECOMPUTE. Define post-action states in topological order.

For A:
- PRESERVE: s'_A=s_A; no recomputation attempt.
- RECOMPUTE: A is eligible and attempted; r_A is drawn from Bernoulli(rho_A,u), and s'_A=r_A.

For B:
- PRESERVE: s'_B=s_B; no recomputation attempt.
- RECOMPUTE with s'_A=1: B is eligible and attempted; r_B is drawn from Bernoulli(rho_B,u), and s'_B=r_B.
- RECOMPUTE with s'_A=0: B is blocked, not attempted, and s'_B=0 under the declared blocked-transition semantics.

For C:
- PRESERVE: s'_C=s_C; no recomputation attempt.
- RECOMPUTE with s'_B=1: C is eligible and attempted; r_C is drawn from Bernoulli(rho_C,u), and s'_C=r_C.
- RECOMPUTE with s'_B=0: C is blocked, not attempted, and s'_C=0.

For a complete latent recomputation-outcome vector r, define the transition kernel:

```text
K_theta(s', t, r | s,u,a)
```

where t_i is the attempt indicator. K is the product of Bernoulli recomputation probabilities for attempted artifacts and deterministic indicators for preserve/blocked transitions. It is zero for any record inconsistent with the sequential rules. Crucially, the same u is used in every attempted artifact's Bernoulli factor.

For an attempted artifact:
```text
p(r_i | u, eligible_i=1) =
    rho_i,u^r_i * (1-rho_i,u)^(1-r_i)
```

For a blocked artifact, t_i=0 and no stochastic r_i is generated. Do not encode a blocked action as r_i=0: that would incorrectly treat structural non-exposure as a failed attempt.

The observed trace may record eligibility, attempt, completion, and verification flags. Under this baseline, eligibility and attempt are deterministic functions of (s,u,a,r) and the transition sequence. Their recorded values contribute support indicators: inconsistent event records have likelihood zero. If completion or verification can fail independently of recomputation integrity, those events need additional stochastic parameters and are outside this baseline.

## 5. Outcome observation and missingness

For each attempted artifact, let m_i=1 indicate that its recomputation outcome is observed and y_i its recorded binary outcome when observed. The observation factor is:

```text
D_i(y_i,m_i | r_i, w_i; eta) =
    p_eta(m_i=1 | r_i,w_i) * 1[y_i=r_i], if m_i=1
    p_eta(m_i=0 | r_i,w_i),              if m_i=0
```

Here w_i contains declared observed predictors, such as telemetry and assigned action. The missingness parameter eta is distinct from theta.

- MCAR: p(m_i | r_i,w_i)=p(m_i); no dependence on latent or observed execution variables.
- MAR: p(m_i | r_i,w_i)=p(m_i | w_i), with w_i fully observed.
- MNAR: p(m_i | r_i,w_i) depends on unobserved r_i (or other hidden variables).

For an observed outcome, the likelihood includes the outcome probability and the probability that it was observed. For a missing outcome, r_i must be summed out jointly with the missingness factor. Under MNAR this summation is essential: the missingness probability depends on the unobserved outcome.

For a blocked or unattempted artifact, there is no recomputation outcome and no outcome-missingness factor. Its trace must instead agree with the deterministic event semantics. A logger that fails to record whether an operation was attempted creates a different observation model and is not covered by treating its outcome as merely missing.

## 6. Episode observed-data likelihood

Let O_e denote all estimator-visible observations for episode e: ordinary verification labels, selected audit labels, telemetry/context labels, assigned actions and their recorded policy metadata, event indicators, and observed/missing recomputation outcomes.

Let h_e denote the recorded pre-action information available to the action policy. Let g_phi(a | h_e) be an explicitly modeled action-assignment mechanism when required.

The general episode likelihood is:

```text
L_e(theta, eta, phi) =
  sum_{s in {0,1}^3} sum_{u in {H,D}}
  sum_{r in R_missing(e)}
    p_theta(s,u)
    * V_e(s)
    * G_e(u)
    * K_theta(s',t,r | s,u,a_e)
    * D_e(r_obs,m_e | r,w_e; eta)
    * A_phi(a_e | h_e)
    * I_e
```

Definitions:

- V_e(s) is the product of ordinary-verifier factors and selected gold-audit factors.
- G_e(u) is the telemetry and optional direct-context-label factor.
- K_theta is the sequential transition kernel from Section 4.
- D_e is the product of attempted-outcome observation/missingness factors from Section 5.
- A_phi is the action-assignment factor, included when the assignment process is modeled.
- I_e is the indicator that every recorded eligibility, attempt, completion, and observation event is consistent with the latent trajectory.
- R_missing(e) indexes latent recomputation outcomes not observed in the trace. Outcomes observed in the trace are fixed to their recorded values; outcomes for blocked/unattempted artifacts do not exist and are not summed.

The notation s' and t inside K is generated by the sequential transition from (s,u,a,r); they are not separately free latent variables. Equivalently, one may sum over all complete latent trajectories and use K as their probability mass. This latter implementation is often less error-prone.

The observed-data likelihood is therefore a finite sum over at most eight initial states, two contexts, and the latent outcomes of attempted-but-unobserved recomputations. It is tractable by exact enumeration for this three-artifact model. The implementation should favor explicit trajectory enumeration over opaque marginal approximations.

### 6.1 Conditioning on assigned actions

The action factor A_phi may be omitted and the likelihood conditioned on the observed action vector only if all of the following hold:

1. assignment is ignorable for the target parameters conditional on the recorded pre-action information h_e;
2. h_e contains every variable used by the assignment policy that is also associated with latent integrity/context or outcomes;
3. the assignment mechanism has no shared unknown parameter with the integrity/recovery model, or its estimation is otherwise correctly handled;
4. the intended estimand is conditional on the observed action policy and the required action support exists.

Known randomized assignment probabilities should be retained in the data and used to audit overlap. A product of per-artifact marginal assignment probabilities is a valid joint factor only when the randomized assignments are mutually independent under the declared design (or when an equivalent factorization is otherwise established). Randomization alone does not imply independence. The implementation therefore requires an explicit caller attestation before multiplying these marginals; this attestation is a design assertion, not a property inferred from the trace. A future general action model should accept the actual joint propensity or sequential conditional propensities when assignments are dependent. If action probabilities depend on unobserved S or U, conditioning on actions can induce selection bias. For historical policies with unmeasured confounding, neither conditioning nor inverse-propensity weighting alone identifies causal action effects.

The initial likelihood implementation should support two explicit modes: (a) conditional-on-actions under a declared ignorable design, and (b) joint action-model likelihood with a separately specified g_phi. It must reject a request for causal interpretation when the design assumptions are not supported.

## 7. Important special cases and checks

### 7.1 S0: complete-data oracle

With true initial states and context observed, perfect verification, no missingness, and observed attempted outcomes, the likelihood reduces to:

```text
L_e =
  p_theta(s_e,u_e)
  * product_{i: t_i=1}
      rho_i,u_e^r_i * (1-rho_i,u_e)^(1-r_i)
  * I_e
```

This is the direct complete-data baseline. The prior factor is retained when estimating q and mu; it may be omitted only when those distribution parameters are not being estimated.

### 7.2 Latent shared context

When U is unobserved, its contribution is a single episode-level sum:

```text
mu * product_{i: t_i=1} Bernoulli(r_i; rho_i,H)
+ (1-mu) * product_{i: t_i=1} Bernoulli(r_i; rho_i,D)
```

This expression applies conditional on a fixed initial state and the resulting eligible-attempt set. It is not equal in general to a product of per-artifact mixtures. Independently mixing each artifact would erase the shared-context dependence.

If the eligible-attempt set itself depends on earlier recomputation outcomes, the full sequential trajectory sum must be used; the compact product expression is conditional on the realized trajectory's attempt set and does not replace the transition kernel.

### 7.3 Noisy initial labels

With hidden initial states and no gold audits, multiply the prior by verifier factors and sum over all eight initial states. The likelihood may be non-identifiable if verifier error rates and true prevalences are all unknown. A gold-standard subset or external verifier validation is required for the intended separate estimation.

### 7.4 Missing attempted outcomes

For an attempted artifact with a missing outcome, sum its latent r_i over {0,1}, including p_eta(m_i=0 | r_i,w_i). Under MCAR/MAR with ignorable missingness, this may simplify after summation. Under MNAR it generally does not reduce to an ignorable constant and must be modeled or sensitivity-analyzed.

### 7.5 Structural gating

For the declared chain A -> B -> C, gating uses the immediate parent only: A has no prerequisite, B requires post-action A to be valid, and C requires post-action B to be valid. Thus C is not additionally gated on A once B's post-action state is valid. The likelihood must sum over latent states/outcomes that determine each immediate-parent eligibility event. A blocked child has no recomputation Bernoulli outcome and no outcome-missingness factor; it is not coded as a failed recomputation.

## 8. Regime-by-regime estimability boundary

This table is a design-level boundary, not a promise that every finite sample will yield stable estimates.

| Regime | What the likelihood can use | Principal identification boundary |
|---|---|---|
| S0 | True initial states/context and observed attempted outcomes | Identifies compatibility parameters under exposure of each artifact in both contexts; no measurement-error estimation is needed |
| S1 | True initial states, latent context, observed outcomes | Context mixture requires informative repeated outcomes, class separation, and label-order convention; weak/degenerate mixtures are not reliably identified |
| S2 | Noisy initial labels plus gold subset; context observed | Verifier rates and initial dependence require adequate gold-audit coverage across relevant states; sparse/selected audits weaken identification |
| S3 | S2 plus latent context and noisy telemetry | Requires both audit support and identifiable context mixture/telemetry; confounding between context prevalence and telemetry error must be addressed |
| S4 | S3 plus MCAR outcome missingness | Recovery parameters require sufficient observed attempted outcomes; missingness rate is estimable when missingness indicators are recorded |
| S5 | S3 plus MAR missingness on recorded covariates | Requires covariate overlap and correctly specified/recorded missingness predictors; unobserved predictors invalidate the MAR claim |
| S6 | S3 plus MNAR outcome missingness | Outcome and missingness parameters are generally not separately identified from observed traces alone; external validation or sensitivity restrictions are required |
| S7 | Shifted or mixed regimes | Pooled fixed-parameter likelihood is misspecified if parameters vary; identify regimes or model hierarchical/time-varying parameters and evaluate held-out shift |

Across all regimes:
- q requires paired information about initial A and B, not only separate marginal verification rates.
- rho_i,u requires eligible attempted exposure for artifact i in context u, or a justified latent-context equivalent.
- rho_B,u and rho_C,u can be weakly identified when upstream failures block most child attempts.
- No observed exposure in a context/artifact cell means that cell's recomputation rate is not empirically identified by that dataset.
- The unrestricted initial-state model requires joint-state information sufficient for seven free probabilities; the compatibility model must not be used to disguise lack of support for that larger model.

## 9. Identifiability and numerical diagnostics

Every fit must report, at minimum:

1. Counts of episodes, independent groups, verifier labels, gold audits, context labels, telemetry observations, eligible actions, attempted outcomes, observed outcomes, and missing outcomes, stratified by artifact and observed/true context where legitimately available.
2. Action assignment probabilities and overlap summaries in the relevant observed-history strata.
3. Counts of B and C blocked by prerequisite state, separately from attempted outcomes.
4. Parameter estimates, boundary hits, standard errors where defensible, and parameter correlations.
5. Observed-information/Hessian rank, singular values, and condition number at the fitted solution.
6. Profile likelihood or another targeted likelihood-based check for q, mu, and context-specific rho values.
7. Multiple-start convergence and bootstrap convergence/failure rates.
8. Sensitivity ranges for verifier error, telemetry error, and MNAR parameters when not externally identified.

A converged optimizer is not proof of identifiability. A full-rank numerical Hessian at one solution is not proof of global identifiability. Report weak identification and flat/ridged profiles rather than returning falsely precise intervals.

## 10. Required likelihood fixtures before estimator implementation

Implement hand-computable fixtures before fitting any parameter:

- **F1 — S0 single episode:** verify the complete-data probability against a manually calculated prior-times-transition value.
- **F2 — shared-context mixture:** two attempted artifacts with outcomes chosen so the episode mixture differs from the product of per-artifact mixtures.
- **F3 — gating:** a failed post-action A blocks B; assert no B Bernoulli outcome factor is introduced.
- **F4 — hidden initial state:** sum verifier-weighted contributions over all eight initial states and compare with direct enumeration.
- **F5 — gold audit:** inconsistent gold label has zero likelihood under the perfect-audit baseline.
- **F6 — MCAR missing outcome:** sum over both latent outcomes and verify the expected simplification.
- **F7 — MNAR missing outcome:** verify that the sum depends on the outcome-specific missingness parameters.
- **F8 — context telemetry:** compare direct-context likelihood with the correctly marginalized noisy-telemetry likelihood.
- **F9 — action conditioning:** verify equivalence between joint and conditional likelihood under a known ignorable assignment mechanism, up to the action-probability factor.
- **F10 — invalid event trace:** an observed outcome without an attempt, or a child attempt without valid prerequisites, has zero likelihood / is rejected structurally.

Every fixture must have a hand-derived expected value, not merely a second call to the same implementation.

## 11. Assumptions and interpretation limits

The derivation assumes:
- binary integrity and a three-node chain;
- the M6.5 compatibility initial-state family;
- initial state independent of shared context;
- conditional independence of attempted recomputation outcomes given shared context and valid post-action prerequisites;
- verifier labels conditionally independent given initial states unless a joint verifier model is substituted;
- telemetry conditionally independent given context unless a joint sensor model is substituted;
- perfect gold audits in the baseline;
- declared missingness and action-assignment mechanisms;
- deterministic prerequisite gating and blocked-state semantics as defined in the parent specification.

Violations require model extensions or sensitivity analyses. In particular, MNAR and unmeasured action selection cannot be repaired by numerical optimization alone.

The derivation does not establish novelty, real-world validity, finite-sample coverage, or empirical performance. Those require literature review, implementation, simulation audits, and held-out evaluation.

## 12. A.3 completion checklist

- [x] Complete-data likelihood stated for the compatibility model.
- [x] Hidden initial integrity marginalization specified.
- [x] Shared context marginalized once per episode.
- [x] Noisy verification and gold-audit factors specified.
- [x] Telemetry and optional context-label factors specified.
- [x] Dependency-gated transition support specified.
- [x] MCAR/MAR/MNAR outcome-observation factors specified.
- [x] Action-conditioning assumptions and joint-policy alternative specified.
- [x] S0-S7 estimability boundaries recorded.
- [x] Hand-computable likelihood fixtures enumerated.
- [ ] Independent mathematical review of the derivation.
- [ ] Implement F1-F10 as likelihood unit tests.
- [ ] Validate likelihood numerically against exhaustive latent-trajectory enumeration.

**Exit decision:** A.3 is ready for independent review, not yet ready for estimator implementation. Proceed to protocol freeze only after the derivation and its assumptions have been reviewed; implement likelihood fixtures before the estimator.
