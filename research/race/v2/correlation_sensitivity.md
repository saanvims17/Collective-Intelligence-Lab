# RACE v2 Correlation Sensitivity Experiment v0.1

## Research question

Under what combinations of initial artifact-state dependence and all-artifact
completeness requirements does retaining the joint integrity distribution
change recovery decisions relative to a product-of-marginals approximation?

## Controlled scenario

Two artifacts, A and B, have fixed marginal validity:

\[
P(A=1)=P(B=1)=0.90.
\]

The joint valid probability is varied:

\[
q=P(A=1,B=1), \qquad 0.80\le q\le0.90.
\]

The complete joint distribution is therefore:

\[
\begin{aligned}
P(1,1)&=q,\\
P(1,0)&=0.90-q,\\
P(0,1)&=0.90-q,\\
P(0,0)&=q-0.80.
\end{aligned}
\]

The independent approximation has the same marginals but fixes
\(P(A=1,B=1)=0.81\), regardless of the original q.

Each artifact can be preserved at direct cost 0 or recomputed at direct cost 1.
Each recomputation succeeds with probability 0.99. There are no dependency edges
and one normal execution context. The sole reliability constraint is:

\[
P(A'=1,B'=1)\ge\gamma,
\]

where \(\gamma\) ranges from 0.80 to 0.95.

## Compared methods

1. Joint Stochastic RACE optimizes using the original joint distribution.
2. Independent Integrity optimizes using the product-of-marginals approximation.

Both selected plans are evaluated against the original joint distribution.
The reference distribution is never supplied to the independent planner as an
input beyond the shared marginals.

## Exact analytical decision boundaries

With both artifacts preserved, all-artifact reliability is q.

With exactly one artifact recomputed, all-artifact reliability is
\(0.99\times0.90=0.891\).

With both artifacts recomputed, all-artifact reliability is
\(0.99^2=0.9801\).

Thus the joint-belief planner's minimum-cost policy is:

- Preserve both when \(\gamma\le q\).
- Recompute one when \(q<\gamma\le0.891\).
- Recompute both when \(0.891<\gamma\le0.9801\).
- Return INFEASIBLE when \(\gamma>0.9801\).

The factorized planner follows the same thresholds but substitutes 0.81 for q.
This yields two key failure/inefficiency regions:

- If \(0.81<\gamma\le q\), where q is above 0.81, the independent planner
  recomputes unnecessarily while the joint planner can preserve both.
- If \(q<\gamma\le0.81\), where q is below 0.81, the independent planner
  may select Preserve All even though that plan fails the true evaluator target.

These boundaries are analytical expectations for this deliberately controlled
two-artifact model, not empirical findings about deployed agents.

## Grid and outputs

Default grid: q = 0.80, 0.81, ..., 0.90; gamma = 0.80, 0.81, ..., 0.95
(176 scenarios). The runner uses exact enumeration; no Monte Carlo sampling.

For each grid point, record selected actions, planner status, direct cost,
all-artifact reliability under the original joint belief, true feasibility,
decision disagreement, and false-feasible / false-infeasible baseline outcomes.

## Limitations

- Synthetic probabilities and costs.
- Two artifacts only.
- No semantic dependencies or shared execution failures in this experiment.
- Direct action cost only; no stochastic failure, interaction, or external
  side-effect costs.
- This isolates initial-state correlation and should not be generalized to
  every source of dependence in agent workflows.

Implementation:
- `src/race/v2/correlation_sensitivity.py`
- `scripts/run_race_v2_correlation_sensitivity.py`
- `tests/v2/test_correlation_sensitivity.py`
