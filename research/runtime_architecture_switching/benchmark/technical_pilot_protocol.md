# Technical Feasibility Pilot Protocol

**Status:** Proposed protocol for review. Not yet approved for execution. The ID-only sample manifest has been generated offline (seed 42); this is recorded as a draft artifact, not approval to execute.
**Purpose:** Verify end-to-end technical feasibility and resource accounting before a larger methodological pilot.
**Authorization:** This document does not authorize live API calls. Explicit user approval is required before any live execution.

## 1. Scope

This is a small engineering/feasibility pilot, not an efficacy study and not a powered methodological pilot. It will not estimate the causal effect of D versus C, test a research hypothesis, or support claims that one architecture is more accurate.

The pilot uses MuSiQue-Ans dev only. The official test split remains untouched.

## 2. Task sample

Select exactly one task randomly from each observed decomposition-length stratum:

| Stratum | Dev population | Pilot tasks |
|---|---:|---:|
| 2 hops | 1,252 | 1 |
| 3 hops | 760 | 1 |
| 4 hops | 405 | 1 |
| **Total** | **2,417** | **3** |

Use the existing deterministic stratified sampler with an explicit seed. Record the seed, selected task IDs, source line numbers, hop counts, dataset SHA-256, and manifest SHA-256. The manifest must contain IDs and metadata only.

Hop count is used only for outcome-independent sampling. The question decomposition, gold answer, aliases, support labels, and any gold rationale must never be passed to agents or included in checkpoints.

An ID-only manifest is now present at `artifacts/technical_pilot_manifest.json` with seed 42 and one task per hop stratum. Its offline existence does not imply that this proposed protocol was approved or that live execution is authorized. Before any live call, the user must review/approve the protocol and explicitly confirm that this manifest, dataset checksum, selected task IDs, and seed are the intended sample. If the protocol or sample changes, create a new versioned manifest rather than silently replacing this one.

## 3. Checkpoint and execution design

For each of the three tasks:

1. Run the fixed initial C1 procedure for exactly one step and capture one immutable checkpoint. Checkpoint timing is independent of the model's answer, confidence, or self-reported completion.
2. Verify checkpoint schema and hash before running any branch.
3. Run A, B, C, and D once from the same task/checkpoint under the current four-condition runner.
4. Preserve all branch isolation and evidence restrictions.

For this pilot, the configured post-checkpoint step count is s = 1:

- A: one continuation call using the original C1 response chain.
- B: one fresh restart call from the original task and evidence.
- C: four sequential calls from the checkpoint in one fresh executor.
- D: three isolated agents, one call each from identical checkpoint copies, followed by one centralized aggregation call.

Thus C and D each receive four post-checkpoint generation-call opportunities and the same aggregate input/output token ceilings. D's agents do not communicate before aggregation. A and B are diagnostic baselines, not part of the primary matched C/D comparison.

The pilot has one checkpoint per task and one execution per architecture. There are no repeated stochastic replicates in this technical feasibility phase.

## 4. Call-count and reservation estimate

Per task:

| Stage | Generation calls |
|---|---:|
| Initial C1 checkpoint generation | 1 |
| A continuation | 1 |
| B restart | 1 |
| C resume | 4 |
| D1, D2, D3 | 3 |
| D aggregator | 1 |
| **Total per task** | **11** |

For three tasks: **33 generation calls**.

The revised draft per-call reservation settings are 20,000 input tokens and 2,000 output tokens. GPT-6 Luna reasoning effort is explicitly set to `medium`. Responses `output_tokens` includes reasoning tokens, so reasoning tokens consume the same 2,000-token output allowance. The standard input rate is $0.10 per 1M tokens and the output rate is $0.50 per 1M tokens. For the application reservation, all input tokens are conservatively priced at the $0.125 per 1M cache-write rate rather than assuming standard input pricing. The configured rates are recorded in `configs/budget.json`.

- Input reservation per call: 20,000 × $0.125 / 1,000,000 × ₹100 = ₹0.25.
- Output reservation per call: 2,000 × $0.50 / 1,000,000 × ₹100 = ₹0.10.
- Maximum generation reservation per call: ₹0.35.
- Maximum generation reservation for 33 calls: **₹11.55**.

This is a conservative reservation estimate under the stated price assumptions, not a guaranteed final bill or a guaranteed live quote. The Responses API input-token-count preflight endpoint has been verified as non-billable and does not consume normal inference quota; generation requests remain subject to normal token-based billing. The estimate excludes retries, taxes, foreign-exchange changes, provider-side charges not represented by the configured token rates, and any price/model mismatch. If model pricing or model identity cannot be verified at execution time, do not run.

The application's budget guard is not a provider-enforced hard cap. Retain the ₹300 contingency and ₹1,200 experiment-spend ceiling; configure provider-side spending controls separately.

## 5. Technical success criteria

The pilot is technically successful only if all are satisfied or explicitly documented as blockers:

- All three tasks are sampled reproducibly from the three hop strata.
- Checkpoint creation is independent of intermediate correctness and produces a valid, hash-verifiable checkpoint.
- No gold-side field or decomposition content leaks into task prompts, checkpoints, or agent-visible logs.
- A, B, C, and D complete or fail under the frozen retry/failure policy, with every attempt recorded.
- C and D each receive four post-checkpoint generation calls, with equal aggregate input and output token ceilings.
- D agents receive identical checkpoint/task content and remain isolated until aggregation.
- Structured outputs parse and validate; evidence IDs are valid.
- Official MuSiQue prediction writing and evaluation work on the resulting predictions.
- Provider usage, served model, spend reservations, actual cost, token-pool snapshots, and latency are recorded and reconcile without unexplained discrepancies.
- Any truncation, incomplete response, refusal, timeout, budget halt, or technical failure is retained and reported.

A technical failure is useful pilot evidence; do not silently replace a task or discard a failed execution.

## 6. Stop conditions

Stop the pilot without further calls if any of the following occurs:

- Model identity or current pricing cannot be verified.
- The shared spend guard, C/D token pools, or provider usage reconciliation fails.
- Any gold-side leakage is detected.
- C/D resource ceilings differ or call counts do not match the protocol.
- Checkpoint integrity fails.
- A provider response cannot be reconciled with the configured model pricing.
- The experiment-spend ceiling is reached or an ambiguous request outcome causes a safety halt.

Do not automatically retry ambiguous transport failures. Apply only the SAP's explicit transient-error retry rule.

## 7. Outputs

For each task, retain:
- ID-only sampling manifest entry and dataset checksum;
- checkpoint hash and observable checkpoint metadata;
- final predictions and official evaluator output;
- per-condition generation call counts, token usage, cost, latency, and failures;
- C/D condition-token-budget snapshots;
- protocol deviations and stop decisions.

Do not put raw gold answers, aliases, support labels, or decomposition contents into agent-facing artifacts.

## 8. Interpretation and next stage

Report this phase as a technical feasibility pilot only. Three tasks and one execution per arm cannot estimate task-level heterogeneity, rescue/harm rates, or the D-versus-C treatment effect with useful precision.

After technical validation, design a separate methodological pilot with repeated independent C and D executions over a larger task sample. Use that pilot to estimate nuisance quantities and plan confirmatory N and r under the Statistical Analysis Plan. Do not pool this technical pilot into a later confirmatory analysis after protocol tuning.

## 9. Approval gate

Before generating the manifest or making any API call, obtain explicit approval for:
- this three-task technical pilot design;
- the random seed and local manifest destination;
- current model identifier and verified pricing;
- provider-side spend limit and the ₹1,200 application experiment ceiling;
- live API execution.

**An ID-only sampling manifest has been generated offline and is stored at `artifacts/technical_pilot_manifest.json` (seed 42). This does not authorize live API calls. No live model-generation calls are authorized by this document; explicit user approval remains required.**
