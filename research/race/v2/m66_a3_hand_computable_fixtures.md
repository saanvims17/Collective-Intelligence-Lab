# M6.6-A.3 — Hand-Computable Likelihood Fixtures F1–F10

**Branch:** `research/race-v2-stochastic-simulator`  
**Status:** Frozen numerical fixture specification; implementation pending  
**Purpose:** Independent arithmetic oracle for the first exact-enumeration likelihood implementation.

These fixtures are deliberately small and use the M6.5 compatibility initial-state family. All likelihood values below are episode probabilities under the stated observed record and parameters. The action likelihood is omitted unless explicitly included (conditional-on-actions mode). Values are hand-derived and are not output from a likelihood implementation.

## Common model conventions

Artifact order is A -> B -> C. Initial states are (S_i\in\{0,1\}), with 1 meaning valid. The compatibility prior is:

- (P(S_A=1,S_B=1)=q);
- (P(S_A=1,S_B=0)=P(S_A=0,S_B=1)=0.9-q);
- (P(S_A=0,S_B=0)=q-0.8);
- (P(S_C=1)=0.9), independent of (S_A,S_B);
- (P(U=H)=\mu), with initial states independent of U.

A recomputation attempted on a valid prerequisite succeeds with probability \(\rho_{i,u}\). A failed A recomputation blocks a recompute action on B; a failed B recomputation blocks a recompute action on C. A blocked action creates no Bernoulli outcome and no outcome-missingness factor.

Unless a fixture says otherwise, the likelihood is conditional on the recorded action vector, verifier/audit/telemetry nuisance parameters are fixed as stated, and there is no action-assignment factor.

### Shared parameter values

| Parameter | Value |
|---|---:|
| q | 0.85 |
| mu | 0.60 |
| rho_A,H | 0.80 |
| rho_A,D | 0.40 |
| rho_B,H | 0.30 |
| rho_B,D | 0.70 |
| rho_C,H | 0.60 |
| rho_C,D | 0.50 |

Thus, when (S_A=S_B=S_C=1) and (U=H), the initial-state/context prior mass is:

\[
0.85\times0.9\times0.60=0.459.
\]

When U is latent but all three initial states are known valid, the initial-state prior mass is:

\[
0.85\times0.9=0.765.
\]

## F1 — S0 single episode: complete-data probability

**Observed record**
- Exact initial state: (A,B,C)=(1,1,1).
- Exact context: U=H.
- Actions: A=RECOMPUTE, B=RECOMPUTE, C=PRESERVE.
- A was attempted and completed with outcome 1.
- B was attempted and completed with outcome 0.
- C was preserved.

**Hand derivation**

\[
L_{F1}=q\cdot0.9\cdot\mu\cdot\rho_{A,H}\cdot(1-\rho_{B,H})
\]

\[
=0.85\cdot0.9\cdot0.60\cdot0.80\cdot0.70
=\boxed{0.25704}.
\]

**Assertions:** likelihood equals 0.25704; exactly two Bernoulli transition factors appear; C contributes no recomputation factor.

## F2 — Shared-context mixture versus independent per-artifact mixtures

**Observed record**
- Exact initial state: (1,1,1).
- Context U is latent.
- Actions and outcomes: A=RECOMPUTE with outcome 1; B=RECOMPUTE with outcome 0; C=PRESERVE.
- Both A and B were attempted and completed.

**Hand derivation with one shared episode context**

\[
\begin{aligned}
L_{F2}
&=0.765\left[
0.60(0.80)(1-0.30)
+0.40(0.40)(1-0.70)
\right]\\
&=0.765(0.336+0.048)\\
&=\boxed{0.29376}.
\end{aligned}
\]

The incorrect independent-per-artifact mixture would be:

\[
0.765[0.60(0.80)+0.40(0.40)]
[0.60(0.70)+0.40(0.30)]
=0.765(0.64)(0.54)
=0.264384.
\]

**Assertions:** exact shared-context likelihood equals 0.29376 and is not equal to 0.264384. Context is marginalized once per episode, not once per artifact.

## F3 — Dependency gating: failed A blocks B

**Observed record**
- Exact initial state: (1,1,1).
- Exact context: U=H.
- Actions: A=RECOMPUTE, B=RECOMPUTE, C=PRESERVE.
- A was attempted and completed with outcome 0.
- B was not eligible and was not attempted because post-action A is invalid.
- C was preserved.

**Hand derivation**

\[
L_{F3}=0.85\cdot0.9\cdot0.60\cdot(1-0.80)
=\boxed{0.0918}.
\]

There is no \(\rho_{B,H}\) factor: B is blocked and has no recomputation outcome.

**Assertions:** likelihood equals 0.0918; no B Bernoulli factor or B outcome-missingness factor is present.

## F4 — Hidden initial state: verifier-weighted sum over all eight states

**Observed record**
- Initial states are hidden; no gold audit.
- Context is LATENT and no telemetry is observed.
- Actions: PRESERVE for A, B and C, so no recomputation transitions occur.
- Ordinary verifier observations: v_A=1, v_B=0, v_C=1.
- Verifier error rates are fixed:
  - A: false acceptance \(\alpha_A=0.10\), false rejection \(\beta_A=0.20\).
  - B: false acceptance \(\alpha_B=0.15\), false rejection \(\beta_B=0.25\).
  - C: false acceptance \(\alpha_C=0.10\), false rejection \(\beta_C=0.20\).

**Hand derivation**

For A and B, the four joint-state contributions are:

| (S_A,S_B) | Prior mass | P(v_A=1 | S_A) | P(v_B=0 | S_B) | Contribution |
|---|---:|---:|---:|---:|
| (1,1) | 0.85 | 0.80 | 0.25 | 0.17000 |
| (1,0) | 0.05 | 0.80 | 0.85 | 0.03400 |
| (0,1) | 0.05 | 0.10 | 0.25 | 0.00125 |
| (0,0) | 0.05 | 0.10 | 0.85 | 0.00425 |
| **Sum** | | | | **0.20950** |

For C:

\[
P(v_C=1)=0.90(0.80)+0.10(0.10)=0.73.
\]

The latent context prior sums to one. Therefore:

\[
L_{F4}=0.2095\cdot0.73=\boxed{0.152935}.
\]

**Assertions:** exact enumeration over all eight initial states gives 0.152935. Do not replace the A/B joint prior with independent marginals.

## F5 — Perfect gold audit: contradictory known state has zero support

**Observed record**
- S0 oracle subcase: exact initial state has S_A=1.
- A selected perfect gold-standard audit reports g_A=0.
- The audit-selection event is treated as fixed/conditioned upon in this fixture; only the perfect-audit measurement factor is tested.

**Hand derivation**

\[
P(g_A=0\mid S_A=1,\text{selected})=
\mathbf{1}[0=1]=\boxed{0}.
\]

Thus the complete-data likelihood is zero, regardless of the other finite likelihood factors.

**Assertions:** contradictory gold label contributes exactly zero; it must not be treated as a noisy ordinary-verifier label.

## F6 — MCAR missing outcome: integration removes the recovery probability

**Observed record**
- Exact initial state: (1,1,1).
- Exact context: U=H.
- Actions: A=RECOMPUTE, B=C=PRESERVE.
- A was attempted and completed, but its outcome is unobserved.
- MCAR observation model: \(P(M_A=0\mid r_A)=0.25\), independent of outcome.

**Hand derivation**

\[
\begin{aligned}
L_{F6}
&=0.459\sum_{r_A\in\{0,1\}}
P(r_A\mid U=H)P(M_A=0)\\
&=0.459(0.25)[(0.80)+(0.20)]\\
&=\boxed{0.11475}.
\end{aligned}
\]

**Assertions:** likelihood equals 0.11475; summing over the missing outcome removes \(\rho_{A,H}\) from this MCAR contribution.

## F7 — MNAR missing outcome: missingness remains outcome-dependent

**Observed record**
- Same initial state, context and actions as F6.
- A was attempted and completed, but its outcome is unobserved.
- MNAR observation model:
  - \(P(M_A=0\mid r_A=1)=0.20\);
  - \(P(M_A=0\mid r_A=0)=0.80\).

**Hand derivation**

\[
\begin{aligned}
L_{F7}
&=0.459[
P(r_A=1)P(M_A=0\mid r_A=1)\\
&\qquad+P(r_A=0)P(M_A=0\mid r_A=0)]\\
&=0.459[(0.80)(0.20)+(0.20)(0.80)]\\
&=0.459(0.32)\\
&=\boxed{0.14688}.
\end{aligned}
\]

**Assertions:** likelihood equals 0.14688. (The value is not 0.17442; the correct weighted missingness sum is 0.32.) Changing the outcome-specific missingness probabilities must change the likelihood.

## F8 — Context telemetry: direct versus marginalized context

**Observed record**
- Exact initial state: (1,1,1).
- All actions PRESERVE; no recovery outcomes.
- Binary telemetry x=1 is observed.
- Telemetry model: sensitivity \(\tau_1=P(x=1\mid U=H)=0.90\); false-positive rate \(\tau_0=P(x=1\mid U=D)=0.20\).

**Latent-context telemetry likelihood**

\[
P(x=1)=0.60(0.90)+0.40(0.20)=0.62.
\]

Including the initial-state prior:

\[
L_{F8,latent}=0.765(0.62)=\boxed{0.4743}.
\]

**Direct-context plus telemetry comparison**

If the exact observed context is U=H as well as x=1:

\[
L_{F8,direct}=0.765(0.60)(0.90)=\boxed{0.4131}.
\]

**Assertions:** latent telemetry mode gives 0.4743; direct H plus telemetry gives 0.4131. The context prior is included once, and telemetry uses the context-specific measurement probability.

## F9 — Joint versus conditional action likelihood

**Observed record**
- Same complete-data record as F1.
- Action assignment is randomized independently of latent state/context, with known probability:
  \(P(a_A=R,a_B=R,a_C=P)=0.70\cdot0.40\cdot1.00=0.28\).
- The assignment mechanism is parameter-independent.

**Hand derivation**

Conditional-on-actions likelihood from F1:

\[
L_{conditional}=0.25704.
\]

Joint likelihood including action assignment:

\[
L_{joint}=0.28\cdot0.25704=\boxed{0.0719712}.
\]

**Assertions:** \(L_{joint}=P(a)L_{conditional}\); after dividing by the known assignment probability, the conditional likelihood is 0.25704.

## F10 — Invalid event trajectory: child attempted after failed prerequisite

**Observed record**
- Exact initial state: (1,1,1).
- Exact context: U=H.
- Actions: A=RECOMPUTE, B=RECOMPUTE, C=PRESERVE.
- A was attempted and completed with outcome 0.
- B is nevertheless recorded as eligible, attempted and completed with observed outcome 1.

**Hand derivation**

The A outcome 0 makes post-action A invalid. Under the frozen A -> B dependency, B must be blocked and cannot be attempted. Therefore the event-support indicator is zero for every latent trajectory compatible with the observed exact state/context:

\[
I_e=0\quad\Longrightarrow\quad L_{F10}=\boxed{0}.
\]

**Assertions:** the likelihood evaluator rejects the trace or returns exact zero with a specific event-support diagnostic. It must not multiply by \(\rho_{B,H}\) for this impossible attempt.

## Fixture acceptance criteria

The likelihood implementation is not ready for parameter fitting until:

1. F1–F10 all match the hand-derived values above within a documented floating-point tolerance.
2. F2 explicitly detects the incorrect independent-per-artifact context mixture.
3. F3 and F10 distinguish blocked actions from attempted Bernoulli failures.
4. F4 enumerates all eight initial states and preserves the A/B dependence parameter q.
5. F5 applies the perfect-audit indicator to the latent initial state.
6. F6 and F7 integrate missing outcomes jointly with the correct observation model.
7. F8 uses the selected context-observation mode's exact factor.
8. F9 keeps the action-assignment factor separate from the recovery transition kernel.
9. Each fixture has a trace-level record and an independently stated expected value; no expected value may be generated by calling the likelihood implementation itself.

**Scope boundary:** these are unit-level arithmetic fixtures, not a simulation study, parameter-identifiability result, external validation, or evidence of real-world performance.
