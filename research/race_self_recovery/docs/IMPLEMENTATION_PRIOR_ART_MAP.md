# RACE Implementation-to-Prior-Art Map

**Reviewed branch:** `research/race-self-recovery`  
**Reviewed head:** `183b0e3fb6004b6f1c10bff31207e537a54f3943`  
**Status:** Source audit; not a novelty claim, protocol freeze, or experiment authorization.

## Executive finding

The repository contains a useful safety-oriented implementation scaffold and a working, narrowly scoped native τ-bench integration. It does **not yet implement or validate the full general multi-agent recovery framework described in the working title and research design**.

The strongest demonstrated runtime behavior is:

1. journal a native τ-bench tool dispatch and its result/unknown outcome;
2. detect a lost/error response for two specifically handled cancellation tools;
3. issue one registered read-only state observation;
4. verify a tool-specific postcondition with a three-valued result;
5. expose the evidence to a deterministic recovery-plan selector; and
6. continue only after verification, otherwise stop.

The current integration does not automatically execute a general recovery plan, does not restore arbitrary mid-workflow checkpoints, and does not cover arbitrary tool operations. The three native fault-injection scenarios (airline verified, airline inconclusive, retail verified) are integration smokes, not confirmatory benchmark trials.

The closest prior work already covers the broad idea of ambiguous tool outcomes, read-only reconciliation, verify-before-retry, safe continuation, and evidence-aware recovery. The current code therefore cannot claim novelty on those ideas alone.

## 1. Implemented capability map

| Capability | Concrete implementation | Current scope / evidence | Audit status |
|---|---|---|---|
| Observable execution records | `models.py`: `AgentEvent`, `ExecutionState`, `FailureSignal`, `FailureDiagnosis`, `RecoveryPlan` | Typed, immutable Pydantic records; event metadata and evidence IDs are observable fields | Implemented as data model |
| Deterministic failure detection | `detector.py` | Tool status, schema/handoff/aggregation validation, invalid evidence IDs, repeated outputs, conflicting structured claims | Implemented baseline; not benchmark-validated |
| Deterministic diagnosis | `diagnosis.py` | Category-to-safe-action mapping | Implemented baseline; not benchmark-validated |
| Recovery policy | `policy.py` | Deterministic action selection; resource-exhaustion and critical-severity stop; reconciliation status constrains ambiguous tool recovery | Implemented selector; not a learned/adaptive policy |
| Generic recovery execution interface | `recovery.py` | Adapter protocol for retry, rollback, reassignment, replanning, architecture switch, reaggregation and verification | Interface exists; general τ-bench adapters for these actions are not implemented |
| Model-call write-ahead journal | `journal.py`, `ollama.py`, `orchestrator.py` | Append-only JSONL, exclusive creation, per-record flush/fsync, unresolved model dispatch inspection | Implemented for local model-call lifecycle |
| Native τ-bench tool journal | `tau_bench_adapter.py` | Before/after DB fingerprints, argument/response hashes, tool metadata, dispatch/outcome events | Implemented at native tool boundary |
| Semantic postcondition verification | `tau_bench_reconciliation.py` | Airline cancellation and retail cancellation/refund ledger only | Implemented for two specific operations |
| Read-only reconciliation | `TauBenchReconciliationObserver` | Confirms tool metadata is READ and non-mutating; one observation; shared benchmark tool budget; no observation retry | Implemented for two specific observations |
| Recovery-plan evidence binding | `build_recovery_plan(...)` in `tau_bench_adapter.py` and `policy.py` | Matching dispatch's reconciliation result is passed into selector; verified -> CONTINUE; otherwise fail closed to STOP | Implemented selector path; caller-driven |
| Native τ-bench lifecycle | `tau_bench_runner.py` | Calls native `Orchestrator.run()`, strips evaluator criteria from agent-visible task, evaluates afterward | Lifecycle bridge implemented; real smoke is not a benchmark result |
| Fresh environment reconstruction | `tau_bench_environment.py` | New environment per replicate, strict task initial-state replay, agent/user DB fingerprints | Initial-state reconstruction only |
| Confirmatory experiment runner/protocol | `EXPERIMENT_PROTOCOL_DRAFT.md`, CLI and adapters | Protocol explicitly remains draft; no sample size/frozen benchmark and live inference is gated | Not ready / not authorized |

## 2. Important implementation boundaries

### 2.1 General multi-agent framework versus native τ-bench path

The generic RACE runner/orchestrator is a sequential Qwen agent-and-aggregator pipeline. The τ-bench bridge is a separate native half-duplex agent/user/tool lifecycle. The repository has not yet shown that the generic detector → diagnosis → policy → recovery executor is integrated end-to-end across arbitrary multi-agent τ-bench workflows.

The native τ-bench integration currently obtains recovery evidence and exposes a plan selector. It does not automatically run retry, rollback, reassignment, replanning, architecture switching, or reaggregation. In the cancellation path it deliberately avoids replaying the mutation.

### 2.2 Tool coverage is operation-specific

Automatic semantic reconciliation is wired only for agent-issued:
- airline `cancel_reservation` using read-only `get_reservation_details`;
- retail `cancel_pending_order` using read-only `get_order_details`.

Other tools receive generic outcome classification and database fingerprints, but not a verified semantic postcondition or an automatically attached reconciliation result. Successful cancellation responses are not reconciled by this special path. User-issued cancellation calls are also outside this automatic cancellation reconciliation branch.

### 2.3 Hashes are not semantic proof

The code correctly treats DB hashes as transition evidence, not proof of task completion or retry safety. WRITE and GENERIC operations require tool-specific postcondition verification even if the DB hash is unchanged. The retail verifier proves the benchmark payment-ledger record, not external card-network settlement.

### 2.4 Journal analysis is not yet a general tool-recovery mechanism

The append-only journal records native tool dispatch/outcome events. However, `analyze_journal()` currently pairs the model-request event names `request_dispatching`, `request_response_received`, and `request_outcome_unknown` by `call_id`. It does not yet reconstruct unresolved native τ-bench tool dispatches by `dispatch_id`, decide whether a tool effect occurred, or resume/recover a task after restart.

### 2.5 Restore is not arbitrary checkpoint rollback

The τ-bench environment factory's `restore()` creates a fresh environment and reapplies the task's initial state. It does not restore a selected mid-task event boundary or roll back a partially completed workflow. The generic checkpoint records are not evidence that arbitrary native environment state can be restored safely.

### 2.6 Smoke evidence is deliberately narrow

The validated cancellation scenarios demonstrate controlled fault injection and no-blind-retry behavior. They do not measure model-policy performance, comparative task success, generalization across tool types, or statistically supported reliability improvement. The scripted smoke participants are not Qwen benchmark trials.

## 3. Mapping to the closest prior work

The following is a claim-boundary map based on the literature comparison already recorded in `LITERATURE_COMPARISON.md`. It is not an exhaustive literature review.

| Prior work | Overlap with RACE's implemented/proposed ideas | Consequence for claims |
|---|---|---|
| Mansoor, Phadke & Rana, *Verified Tool Calls Improve LLM Agent Reliability Under Non-Atomic Failures* (2026) | Ambiguous tool outcomes; read-only verification; postcondition checks; verify-before-retry; TRUE/FALSE/UNKNOWN-style evidence; duplicate-effect concerns | Do not claim first verification-before-retry, first read-only reconciliation, or first recovery from non-atomic tool failures |
| Sun, *Did It Happen? Counterfactual Evaluation of LLM Agent Recovery from Ambiguous Tool Outcomes* (2026) | Paired hidden commit-state worlds, timeout ambiguity, status-query reconciliation, idempotency comparison, state-based evaluation | Do not claim first benchmark/evaluation of ambiguous outcomes or first comparison of status reconciliation against prompt-only recovery |
| Zhu et al., *Evidence-Guided Recovery for AI Agents with Ambiguous Tool Outcomes and Partial Execution* (2026) | Workflow obligations, dependency state, evidence acquisition, continuation, retry/compensation/handoff decisions, partial execution | Do not claim novelty merely from extending reconciliation to multi-step workflows or adding evidence-aware recovery planning |
| Wang, *Safe Continuation in LLM Agents: Runtime and Tool-Contract Boundaries* (2026) | Runtime/tool-contract boundaries, indistinguishable histories, safe continuation, append-only traces, matched interventions and negative controls | Do not claim first runtime-level framing of safe continuation or first matched-state intervention design |
| Im, *When Evaluators of AI Agents Disagree: An Empirical Study of Native Scoring, LLM Judges, and Commit-Boundary Checks on tau2-bench* (2026) | Same τ-bench domains; per-episode write traces; commit-boundary evaluator; pre-commit verification/correction/safe-termination gates; evaluator validity | Do not claim novelty for τ-bench write tracing, commit-boundary observation, or generic runtime gates; distinguish RACE's post-dispatch ambiguous-outcome reconciliation from pre-commit gating |

## 4. Candidate differentiators that remain unproven

The code audit suggests the following engineering properties may be worth preserving, but none is yet a defensible research novelty claim:

- Durable per-event journaling at both model and native benchmark tool boundaries.
- Conservative treatment of GENERIC tool semantics rather than equating database mutability with idempotency.
- A shared task-level tool-call ceiling that includes read-only reconciliation observations.
- Domain-specific postconditions that inspect complete benchmark-ledger relationships rather than relying on a status string alone.
- Explicit separation of agent-visible task data from evaluator-only criteria in the native τ-bench lifecycle.
- A local-only Qwen execution path with pinned model identity and no hosted fallback.

These properties need direct comparison against prior implementations and controlled empirical evidence. Local model execution, journaling, budgets, and a native adapter are not by themselves scientific novelty.

## 5. Gaps to resolve before choosing the paper's contribution

1. **Define the unit of recovery.** Is the study about a single tool invocation, a business workflow, or a multi-agent execution with handoffs? The present native evidence is primarily at the tool-invocation/business-operation level.
2. **Choose one primary contribution type.** Mechanism, benchmark/evaluation, or empirical transfer/replication. Do not present all three as novel.
3. **Specify a fair strongest baseline.** Include verify-before-retry with three-valued outcomes and a stable-idempotency positive control where the environment supports it.
4. **Make matched pre-intervention forks real.** The current draft proposes them; the current integration smoke does not implement a matched-condition experiment.
5. **Generalize beyond two hard-coded cancellations or narrow the claim.** If generality is the intended contribution, define and test tool-contract/postcondition adapters across multiple operation classes.
6. **Complete crash recovery semantics.** Parse tool dispatch IDs, reconcile unresolved tool dispatches after restart, and specify what state can be safely resumed versus stopped.
7. **Distinguish policy benefit from runtime guarantees.** A runtime can guarantee no automatic duplicate dispatch while a policy may still fail task completion. Measure both separately.
8. **Freeze and approve a real protocol.** Dataset/split, task IDs, fault points, trial count, Qwen tag/digest, decoding, budgets, evaluation, statistical plan and artifact retention must be fixed before live inference.

## 6. Recommended next research decision

Do not add more recovery features yet. First decide whether RACE will be:

- a narrow empirical study of local-Qwen recovery behavior on native stateful tool tasks, explicitly framed as transfer/replication and benchmark adaptation; or
- a new mechanism study, which requires identifying a concrete state/evidence representation or recovery decision not already covered by the closest prior work.

The current source supports the former as a plausible path to investigate. It does not yet establish a new mechanism. A novelty claim should be written only after the chosen gap is demonstrated against the strongest relevant baseline.

## Source files inspected

- `README.md`
- `docs/RESEARCH_DESIGN.md`
- `docs/FAILURE_TAXONOMY.md`
- `docs/EXPERIMENT_PROTOCOL_DRAFT.md`
- `docs/TAU_BENCH_FEASIBILITY.md`
- `src/race_recovery/models.py`
- `src/race_recovery/detector.py`
- `src/race_recovery/diagnosis.py`
- `src/race_recovery/policy.py`
- `src/race_recovery/recovery.py`
- `src/race_recovery/journal.py`
- `src/race_recovery/tau_bench_safety.py`
- `src/race_recovery/tau_bench_reconciliation.py`
- `src/race_recovery/tau_bench_adapter.py`
- `src/race_recovery/tau_bench_runner.py`
- `src/race_recovery/tau_bench_environment.py`
- `src/race_recovery/runner.py`

## References

- Mansoor et al. (2026): https://arxiv.org/abs/2608.02645
- Sun (2026): https://doi.org/10.21203/rs.3.rs-10730245/v1
- Zhu et al. (2026): https://arxiv.org/abs/2610.41453
- Wang (2026): https://arxiv.org/abs/2612.02524
- Im (2026): https://arxiv.org/abs/2611.14581
