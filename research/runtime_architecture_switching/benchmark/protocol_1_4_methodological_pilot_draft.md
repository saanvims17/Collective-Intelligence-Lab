# Protocol 1.4 — Methodological Pilot Draft

**Status: DRAFT / NOT APPROVED / NOT AN EXECUTION AUTHORIZATION**

This draft proposes a replacement for the halted Protocol 1.3 technical attempt. It does not authorize task selection, manifest generation, model inference, retries, or compute spending. A separate explicit approval must be tied to a frozen revision before any live execution.

## 1. Purpose

The methodological pilot is intended to determine whether the revised four-condition implementation can complete end to end and to estimate nuisance quantities for a later confirmatory study. It is not a confirmatory test of the primary hypothesis.

The primary contrast remains D versus C:
- C: a fresh single-agent executor using only the immutable observable checkpoint as carried state.
- D: three independent, identically configured parallel C1 replicas receiving the same checkpoint, followed by centralized aggregation.

A and B remain diagnostic operational baselines.

## 2. Execution semantics

**A — Continue.** Continue the exact original C1 executor instance that generated the checkpoint. Preserve its full existing conversation/response history. Do not reset, truncate, summarize, compact, or reconstruct it to fit a request limit.

**B — Restart.** Create a fresh C1 executor from the original task and fixed evidence. It receives no checkpoint state or previous conversational history.

**C — Resume.** Create a fresh C1 executor and reconstruct every request from the original task plus the latest validated observable ExecutionState. Do not retain prior assistant-message transcripts between calls. The state returned from one validated call becomes the complete observable state supplied to the next call.

**D — Switch.** Create three independent, identically configured C1 replicas. Each request is reconstructed from the original task and the latest validated state for that replica. The replicas do not exchange intermediate outputs. After all three complete, one centralized aggregator receives their structured observable states and permitted task/checkpoint context and produces the final state. The three replicas and aggregator form one indivisible D execution block.

D agents are parallel replicas, not role-specialized agents. Disagreement and evidence diversity are measured outcomes, not design guarantees.

## 3. Candidate resource policy

These values are candidates carried forward for engineering review, not proven safe:

| Setting | Candidate |
|---|---:|
| Provider/runtime | Local Ollama; re-verify before approval |
| Model | qwen3.5:9b; re-verify exact digest before approval |
| Context | 4,096 |
| Per-call reserved input allowance | 3,456 tokens |
| Per-call output ceiling | 512 tokens |
| Calibrated serialized-request preflight threshold | 16,000 UTF-8 bytes |
| Hard serialized-request ceiling | 16,384 UTF-8 bytes |
| Temperature | 0 |
| Thinking | Disabled |
| Retries | None |
| Timeout | 120 seconds |
| Keep alive | 5 minutes |
| Arithmetic context headroom | 128 tokens; unvalidated |

The 16,000-byte preflight check is not a tokenizer. The input allowance is reserved before dispatch and reconciled against Ollama's actual prompt_eval_count after the response. A post-response overrun cannot prevent tokens already generated. The pinned Ollama-compatible tokenizer/accounting approach must be reviewed before approval; if no trustworthy pre-dispatch token measurement is available, this limitation remains explicit.

The stateless same-checkpoint prototype measured 14,999 bytes for one reconstructed request. This single offline observation does not establish a safe margin for every request. Keep the byte guard fail-closed. Never reduce or omit benchmark evidence solely to make a request fit without treating that as a protocol change.

## 4. Candidate sample and repetitions

The existing planning documents use a **24-task methodological pilot** as a candidate, not an approved sample. The candidate proportional hop-stratum allocation based on the currently inspected MuSiQue-Ans dev population is:

| Decomposition length | Candidate tasks |
|---|---:|
| 2-hop | 12 |
| 3-hop | 8 |
| 4-hop | 4 |
| **Total** | **24** |

This allocation is illustrative and must be recalculated from the verified dataset population at protocol freeze. The sampling seed, task IDs, manifest path, and manifest hash remain unset until separately reviewed and approved. Do not generate a manifest under this draft.

**Candidate repetitions:** two independent executions per task for each primary arm C and D (r=2), so within-checkpoint execution variability can be observed rather than conflated entirely with between-task variation. A and B may be run once per task as diagnostic baselines.

For one post-checkpoint step per D replica:
- checkpoint generation: 1 call/task;
- A and B: 1 call each/task;
- each C replicate: 4 sequential calls;
- each D replicate: 3 replica calls plus 1 aggregator call = 4 calls;
- two C and two D replicates: 16 primary-arm calls/task;
- candidate total: 19 calls/task, or **456 calls for 24 tasks**.

This is a planning count, not an authorization or guarantee that the current runner supports this repetition design. The current four-condition runner handles one C and one D execution per checkpoint. A repeat-aware primary-pair execution and persistence layer must be implemented and tested before approval. A and B must not be rerun in a way that changes A's original-executor semantics.

Do not reuse the one previously attempted Protocol 1.3 task in the methodological-pilot sample. The exclusion rule must be applied before the new manifest is generated.

## 5. Execution-order randomization

Use an execution-order seed independent of the task-sampling seed. The preparation branch implements deterministic per-task SHA-256 ranking of condition labels using the UTF-8 string:

race-execution-order-v1|{seed}|{task_id}|{condition}

Rank A, B, C, and D in ascending digest order, with condition label as tie-breaker. The schedule and actual order are persisted in run records. D's three parallel agents followed by aggregation remain one indivisible block.

For a repeated design, the repeat-aware runner must preregister and persist the order of each replicate block. Each D replicate (three concurrent agents followed by aggregation) remains atomic. Current integration coverage validates one execution per condition; it does not validate the proposed repeated schedule.

Freeze the execution-order seed and algorithm version before task execution. Do not reuse the sampling seed implicitly.

## 6. Failure, missingness, and stopping

- No automatic or manual retries.
- Never substitute a task after observing an outcome.
- A pre-dispatch request rejection is a technical execution failure; record exact diagnostics and confirm that no model call was sent.
- An ambiguous post-dispatch timeout retains the reservation and is not retried.
- Preserve successful partial outputs and the exact stage at which each arm stopped.
- Do not silently turn missing conditions into complete cases.
- An assigned arm that fails due to its own request/resource ceiling is counted as incorrect for the operational primary outcome and separately flagged as a technical/resource failure, consistent with the SAP.
- A verified platform-wide outage may be flagged under a prespecified condition-blind rule; it is not grounds for silent task deletion.
- The current runner aborts remaining condition blocks when a condition raises. Before approval, either implement and test safe arm-level failure capture/continuation or explicitly retain whole-task incomplete status and ensure downstream analysis follows the prespecified assignment/failure policy. Do not claim failure handling is complete until resolved.

## 7. Measures

For every task, checkpoint, execution, condition, agent, and model call, preserve:
- checkpoint hash and provenance;
- scheduled and actual execution order;
- model tag, digest, runtime/client/server versions, prompt version, and decoding parameters;
- request bytes, preflight outcome, reserved and actual input/output tokens;
- generation HTTP latency, model-evaluation latency where exposed, and branch wall-clock latency;
- condition budget snapshots and retained reservations;
- raw structured observable outputs and parser/evidence-validation outcomes;
- Answer EM (primary), Answer F1 and supporting-evidence F1 (secondary);
- per-agent D outcomes, pairwise error dependence, evidence overlap, disagreement, aggregation changes, and minority-correct preservation.

Serialized bytes are not a substitute for measured tokens.

## 8. Methodological-pilot analysis

The primary estimand remains the task-average risk difference: the mean over tasks of (mean D correctness across repetitions minus mean C correctness across repetitions).

Report task-level differences, arm accuracies, denominators, rescue/harm, execution variability, technical failure rates, and resource distributions. Use tasks—not repeated executions—as independent sampling units. Keep all repetitions nested within task in uncertainty calculations.

Use the methodological pilot to estimate task-level heterogeneity, within-checkpoint execution variation, within-task outcome discordance, technical failure rates by condition, request-size distributions and hard-limit exceedance, latency and actual token distributions, and practical compute constraints.

The pilot is for calibration. Do not treat its estimates as confirmatory evidence or silently pool pilot observations into confirmatory analysis after protocol tuning.

## 9. Confirmatory readiness gates

Before the methodological pilot is approved:
1. Complete the repeat-aware C/D runner and persistence implementation.
2. Make failure capture consistent with the assignment/missingness rules.
3. Validate stateless C/D construction and the A history invariant with integration tests.
4. Verify request accounting and matched condition budgets, including aggregator input.
5. Validate checkpoint integrity and no-overwrite behavior.
6. Implement and test repeated block-order scheduling and persistence.
7. Reconcile the SAP and methodology on randomization, repetitions, and rescue/harm.
8. Obtain a successful complete offline suite and CI on the exact proposed commit.
9. Re-verify runtime/model/dataset identity at the time of eventual approval.
10. Freeze the new sample manifest only after protocol, seed, and sampling rules are explicitly approved.

Before confirmatory execution, use methodological-pilot estimates and a prespecified minimum effect of interest to simulate power and confidence-interval precision. Freeze task count, repetitions, analysis code, stopping rules, and separate execution/sampling seeds. No numerical confirmatory sample size can be calculated honestly from the halted Protocol 1.3 attempt.

## 10. Authorization

**Not approved. No live inference is authorized by this document.** Protocol 1.3's one-time approval is consumed. This draft does not revive it, enlarge it, or authorize a new manifest, task selection, methodological pilot, or confirmatory run. Fresh explicit approval must reference a specific reviewed revision after the readiness gates above are met.
