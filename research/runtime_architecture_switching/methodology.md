# Causal Methodology

## Target intervention

The target is a switch at a predefined eligible checkpoint in an ongoing C1 execution. The intervention is not simply assigning a new architecture to a fresh task at time zero.

Let S denote the captured pre-randomization checkpoint state. Let Y denote a prespecified final task outcome.

## Three conditions

- A: continue the original C1 executor from S.
- B: restart with a fresh C1 executor initialized from the standardized state derived from S.
- C: switch to C2, provisionally three parallel agents plus a centralized aggregator, initialized from the same permitted task information and state.

The exact state-restoration protocol is a design-critical unresolved issue. The protocol must define what “same state” means for the original continuing executor and for fresh executors. Hidden model state or inaccessible internal reasoning must not be assumed to be transferable.

## Candidate estimands

For eligible checkpoint states in the target population:

```
tau_total = E[Y(C) - Y(A) | S in eligible states]
tau_architecture = E[Y(C) - Y(B) | S in eligible states]
tau_restart = E[Y(B) - Y(A) | S in eligible states]
```

Interpretation:
- tau_total: effect of switching to C2 versus continuing the original C1 executor.
- tau_architecture: effect of C2 versus a fresh C1 executor under the specified state restoration protocol.
- tau_restart: effect associated with restarting C1 versus continuing the original executor.

These are intention-to-treat contrasts under randomized assignment, subject to a precisely defined treatment and outcome.

## Randomization unit and design

The checkpoint state/task execution is the natural randomization unit. If multiple stochastic replicates are generated from the same task, they must be clustered by task in analysis. The study must decide whether it randomizes each captured prefix, task, or task-replicate; do not silently treat correlated branches as independent.

A randomized parallel-arm design is preferred for the first study. If a single captured state is forked into all conditions, the branches share the same pre-treatment state; stochastic decoding and model nondeterminism still mean that observed branch outcomes are not literal individual potential outcomes. Use repeated, randomized runs and a prespecified analysis.

## State definition

The state S should contain an auditable, standardized representation of observable execution information:
- task objective and constraints;
- partial answer or current output;
- evidence available to the executor, with provenance;
- current progress;
- assumptions explicitly stated by the executor;
- unresolved questions;
- remaining requirements;
- relevant observable messages/actions and execution metadata.

Do not require or attempt to transfer hidden chain-of-thought. The experiment should use observable artifacts and a reproducible state capsule.

## Identification risks and controls

1. **Model variation:** use the same pinned model family/version across C1 and C2 where feasible.
2. **Prompt variation:** freeze C1 instructions; specify C2 role prompts and aggregator prompt.
3. **Information asymmetry:** all arms must receive the same task evidence and permitted checkpoint information.
4. **Executor replacement:** retain B as a fresh-C1 control.
5. **Compute asymmetry:** report actual input/output tokens, latency, and monetary cost; include an equal-total-resource primary comparison if feasible.
6. **Sampling variability:** use repeated stochastic runs and task-level clustering.
7. **Checkpoint selection:** define checkpoint eligibility and timing before outcomes are observed; avoid selecting checkpoints because C1 is visibly failing unless that is an explicit target population.
8. **Treatment fidelity:** log actual architecture, messages, state supplied, model/version, decoding parameters, and failures.
9. **Outcome leakage:** keep gold answers and annotations evaluator-only.
10. **Missingness and execution failure:** prespecify how API failures, malformed outputs, and timeouts are handled.

## Mechanism analysis

Candidate mechanisms:
- dependence/correlation among agent errors;
- information propagation between agents;
- diversity and coverage of evidence;
- aggregation quality;
- state-transfer loss or bias;
- coordination overhead and compute cost.

Observational correlations between a mechanism metric and outcome do not prove mediation. Mechanism claims require carefully designed ablations or interventions where feasible.

## State-dependent effects

A conditional effect may be studied as:

```
tau(S) = E[Y(C) - Y(A) | S]
```

Potential predictors include observable progress, evidence coverage, unresolved requirements, uncertainty indicators, and contradiction indicators. These features must be defined without using post-treatment information. A predictive policy is a later extension, not part of the initial causal identification.

## Outcome hierarchy

Primary candidate outcome: final answer correctness under a prespecified scoring procedure.

Secondary outcomes:
- supporting-evidence precision/recall or F1 where benchmark annotations support it;
- unsupported claim rate;
- completion/abstention;
- contradiction handling;
- latency;
- input/output tokens and cost.

The final primary outcome and analysis plan must be preregistered or frozen before the main experiment.