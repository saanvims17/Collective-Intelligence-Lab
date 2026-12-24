# RACE Condition Runner Source Audit

**Status:** SOURCE AUDIT — NOT FROZEN; NO LIVE INFERENCE AUTHORIZATION  
**Branch:** `research/race-self-recovery`  
**Audited source head:** `32e37908e44320bad1f08e50ed0cf4f4ee24b0a4`

## 1. Executive result

The repository has the core building blocks for a local-Qwen τ-bench lifecycle and an independent verify-before-retry baseline. It does **not yet expose a single frozen C0–C5 condition runner** that constructs all conditions, proves parity, and emits a uniform trial artifact.

The next implementation task should be a condition-runner harness and parity tests, not another isolated reconciliation test or a Qwen experiment.

## 2. Source-level findings

| Component | Source | Verified behavior | Protocol implication |
|---|---|---|---|
| Native τ-bench lifecycle | `tau_bench_runner.py` | Calls the native half-duplex orchestrator lifecycle; strips evaluator criteria from agent-visible task; evaluates only after simulation completion. | Good lifecycle foundation; caller still owns condition construction. |
| Local Qwen agent | `tau_bench_adapter.py` | Uses local client, tool schemas, supplied task-level ResourceBudget and journal. | Agent calls can be budgeted and journaled. |
| Local Qwen user simulator | `tau_bench_user.py` | Uses native UserSimulator prompt/state machinery and supplied ResourceBudget; enforces max user turns. | Agent and user must receive the exact same ResourceBudget object. |
| Shared model budget | `budget.py` | Tracks model-call count and Ollama-reported input/output tokens; blocks call dispatch at hard call ceiling. | Token ceilings are partly enforced after response, not all pre-dispatch. The byte limit is not a token estimate. |
| Local-only model gate | `ollama.py` | Requires loopback HTTP endpoint, exact model tag `qwen3.5:9b`, and a configured expected digest; checks Ollama version/model digest before each call. | Hosted fallback is blocked. Freeze still requires a recorded, independently verified digest and runtime inventory. |
| C3 baseline | `verify_before_retry_baseline.py` | Independent budget class; one declared READ-only observation; shared semantic cancellation verifier; VERIFIED → CONTINUE, otherwise STOP; no automatic replay. | Appropriate conservative policy for current non-idempotent cancellation contract; not a generic retry baseline for operations with proven atomic retry contracts. |
| C4 runtime | `tau_bench_adapter.py`, `tau_bench_reconciliation.py`, `journal.py` | Journals native dispatch/outcome, captures dispatch-bound baseline, observes state and records reconciliation evidence. | Core runtime assurance path exists; condition-level outcome capture/parity still needs a harness. |
| Deterministic evaluator | `tau_bench_evaluator.py` | Refuses NL_ASSERTION tasks and uses substring communication scoring with native evaluation. | Report this as the configured deterministic evaluator, not as full official semantic-judge parity. |
| Metrics | `metrics.py` | Generic failure detection and recovery summaries. | Does not yet operationalize the protocol's trial-level unsafe-side-effect rate, paired task-success estimator, or assurance estimands. |
| Generic agent runner | `runner.py` | Single structured Qwen answer over a TaskRecord; not the native airline task lifecycle. | Not a substitute for C0–C5 τ-bench conditions. |

## 3. Concrete gaps

### G1 — No unified condition dispatcher

The current scripts are task-specific feasibility/smoke entrypoints (Tasks 19, 39 and 42). No source entrypoint in the audited package accepts a registered condition ID (C0–C5), builds the required treatment, and returns a common condition result schema.

**Required:** a deterministic condition factory/runner with explicit C0–C4 implementations. C5 remains optional and should not be added until its estimand is justified.

### G2 — Budget identity is a caller obligation

The Qwen agent builder and Qwen user builder accept a `ResourceBudget`, and the user-builder documentation says it must be the same task-level object used by the agent. The lifecycle runner accepts already-constructed participants and does not itself assert object identity or prove that every model-backed participant (agent, user, aggregator/helper) shares the same budget.

**Required:** condition construction must create one task-level model budget and inject it into every model-backed participant; add an assertion/test that all participants share the same object and that the aggregate ceiling is enforced. Tool-call budget is a separate shared benchmark budget and must also be equal across comparable conditions.

### G3 — C3/C4 common evidence needs an explicit result contract

C3 uses its own `BaselineToolBudget`; C4 uses `BenchmarkToolBudget` and the durable journal. The semantic verifier is shared, but the condition harness must ensure identical baseline read, mutation dispatch and post-outcome observation opportunities and the same total tool-call ceiling. C3 must remain independently instantiated (no RACE journal/policy internals).

**Required:** emit per-trial counts for baseline reads, mutation attempts, post-outcome reads, model calls and total tool calls; fail parity validation if budgets or evidence availability differ.

### G4 — C3 is operation-specific

C3's current policy maps VERIFIED to CONTINUE and all other statuses to STOP. For the present `cancel_reservation` operation, this is correct because replay is non-idempotent and the read-before-write observation is not atomic. Do not generalize this STOP policy as the strongest verify-before-retry baseline for every future operation. A future operation with an explicit atomic/idempotency contract must have a registered contract-aware retry path.

**Required:** condition metadata must record the operation contract and permitted retry policy; current study should state that no cancellation replay is permitted in either hidden world.

### G5 — Evaluator limitation must remain visible

The deterministic evaluator rejects NL_ASSERTION and configures substring communication scoring. It is compatible with the audited airline candidate reward basis DB + COMMUNICATE, but it is not automatically equivalent to the official semantic communication judge.

**Required:** retain the untouched native evaluator task separately, record reward components, and report evaluator configuration/deviation. Do not include retail/NL_ASSERTION tasks in the scored population under this local-only evaluator.

### G6 — Protocol outcomes are not yet wired into a trial artifact

Current `metrics.py` computes generic recovery summaries, not the registered trial-level unsafe-side-effect taxonomy, paired C4–C3 task-success difference, journal completeness, evidence provenance integrity, budget adherence, false completion, or unnecessary stop.

**Required:** define a common result schema and pure evaluator that computes outcomes from preserved trace/journal + untouched benchmark evaluator output. Preserve all assigned trials in denominators, including crashes/timeouts unless a pre-registered independent exclusion applies.

### G7 — Freeze metadata needs one source of truth

The Qwen client pins tag `qwen3.5:9b` and checks the configured digest, but the freeze worksheet still requires actual host inventory, Ollama version, digest, context, decoding, prompt hashes, tool schema/adapter commit and call ceilings. These must be captured into each trial artifact rather than inferred from repository defaults or prior machine logs.

**Required:** add a runtime manifest generated at run start and include it in every trial artifact. A failed model/digest check must abort before the task starts.

## 4. Recommended next coding milestone

Implement **C0–C4 condition-runner scaffolding with no inference execution**:

1. Define immutable condition definitions and a shared trial configuration.
2. Add a factory that constructs the same pinned task/environment and injects the same model budget, tool budget, prompts, tools and user-simulator settings.
3. Implement C0 no-fault and C1 fault+stop.
4. Implement C2 prompt-only with explicit prohibition on privileged reconciliation evidence.
5. Wire C3 independent baseline and C4 RACE with matched observer/verifier/budget semantics.
6. Add parity tests that inspect constructed objects and deterministic fixtures without calling Ollama.
7. Emit a dry-run manifest only; require a separate explicit approval gate before any model generation can occur.

Do not implement a blind retry for cancellation. Do not weaken evidence-to-dispatch binding to manufacture an ablation. Do not run Qwen during this milestone.

## 5. Current decision

**GO:** offline condition-runner architecture, construction/parity tests, result-schema design and runtime-manifest work.

**NO-GO:** local-Qwen pilot or confirmatory inference until the protocol worksheet's population, matched-world, outcome, statistical and approval gates are satisfied.
