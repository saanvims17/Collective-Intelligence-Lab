# Decision Log

This file records design decisions and unresolved questions. A proposal is not a final decision until its status is explicitly changed.

## Status vocabulary

- **Proposed:** recommended but not approved.
- **Provisional:** current working choice, subject to validation.
- **Locked:** frozen for a specified experiment.
- **Rejected:** considered and not selected.
- **Open:** requires evidence or a design decision.

## Current decisions

| ID | Decision | Status | Rationale |
|---|---|---|---|
| D-001 | Maintain this as a separate research track from agent_reliability_v1 | Locked | Different research question and experimental design |
| D-002 | Working title: Beyond Restarting: A Causal Evaluation of Runtime Architecture Switching in LLM Agents | Provisional | Captures the mid-execution architecture intervention |
| D-003 | Study C1-to-parallel-multi-agent transition at a predefined checkpoint | Provisional | Narrow, testable intervention |
| D-004 | C1 is one generalist sequential executor | Provisional | Defines single-agent baseline |
| D-005 | D is three parallel agents plus centralized aggregator | Provisional | Initial multi-agent treatment package |
| D-006 | Use four conditions: A continue original C1; B restart from original task; C fresh C1 checkpoint resume; D parallel multi-agent switch | Provisional | Separates continuation, restarting, checkpoint resumption, and architecture switching |
| D-007 | MuSiQue-Ans dev is the current pilot/benchmark candidate; HotpotQA is a possible later external validation benchmark; the earlier MuSiQue/FEVER 70:30 mixture is not the current plan | Provisional | Current candidate is supported by local structural and evaluator-plumbing checks; confirmatory sample remains unfrozen |
| D-008 | Use development split for pilot and reserve test split | Proposed | Avoid test leakage during protocol development |
| D-009 | Initially disable tools unless benchmark requires them | Proposed | Reduce confounding |
| D-010 | Use same pinned model family/version across conditions where feasible | Proposed | Control model capability |
| D-011 | Do not require hidden chain-of-thought in checkpoint state | Locked | Use observable artifacts and reproducible state capsule |
| D-012 | Keep raw benchmark data out of Git | Proposed | Data management and licensing discipline |
| D-013 | Primary causal contrast is D versus C; A and B are secondary operational baselines | Provisional | Isolates the architecture package from fresh single-agent checkpoint resumption |
| D-014 | Checkpoint schema/persistence and fixed-step C1 execution scaffolds are implemented; the OpenAI Responses adapter scaffold supports stateful continuation; experimental configuration remains unfrozen | Implemented scaffold; research protocol provisional | Engineering feasibility is distinct from a frozen experimental specification |
| D-015 | Legacy OpenAI API budget is ₹1,500, comprising a ₹1,200 experiment-spend ceiling and ₹300 contingency | Historical / OpenAI-only; not applicable to local Ollama pilot | Retained for the separate OpenAI adapter; must not be used as a local inference cost estimate |
| D-016 | The proposed three-task technical pilot uses local Ollama/Qwen with no OpenAI token charge; electricity, hardware depreciation, and operational costs are not monetized | Proposed; not approved | Separates local-runtime resource accounting from the legacy OpenAI budget |
| D-017 | Protocol 1.2 adds a 15,000-byte calibrated early-rejection threshold while retaining the 16,384-byte hard request ceiling and 3,072/512 actual-token ceilings | Proposed; pending fresh approval | Empirical guard based on the first v1.1 task's 14,581-byte/2,935-token checkpoint and 15,852-byte/3,229-token A continuation; it is not a tokenizer or byte-to-token mapping |
| D-018 | Failed-run usage is reconciled from generation-attempt records, including over-limit returned responses, separately from per-call compliance and experiment completion | Proposed; pending offline tests | Prevents actual dispatched usage from disappearing from failed-run totals or being confused with compliant usage |
| D-019 | Condition A must retain the original executor and its full conversation history; no reset, truncation, or compaction is permitted to evade a request ceiling | Locked for Protocol 1.2 review | Preserves the continue-condition treatment semantics; an over-threshold request must stop before dispatch |
| D-021 | Freeze the C1/D-agent prompt, aggregator prompt, and both static base schemas using recorded SHA-256 hashes | Locked for the three-task Protocol 1.2 technical feasibility pilot; prompt/schema approval only | Makes prompt and output-contract versions auditable; task-specific aggregator evidence-ID schema specialization remains separately recorded per task |
| D-020 | Live approval flags must be bound to `approval_protocol_version: "1.2"` in addition to all seven true approval flags | Proposed; implemented as a fail-closed gate | Prevents any v1.1 approval state from being carried forward by changing only the protocol version |
| D-022 | Primary outcome is operational task success; valid-output Answer EM is a separately reported component outcome | Locked for the methodological-pilot and confirmatory design | Captures correctness under the frozen execution/resource policy; prespecified terminal failures count unsuccessful |
| D-023 | Use proportional allocation across MuSiQue-Ans hop-count strata with equal task weights | Locked for the methodological-pilot and confirmatory sampling design | Targets the benchmark dev-task population without post-outcome weighting |
| D-024 | Define rescue and harm using independent draws from task-level C/D execution distributions | Locked for the methodological-pilot and confirmatory analysis | Avoids arbitrary replicate-index pairing of unsynchronized stochastic executions |

## Open questions — checkpoint and execution

1. Which exact model ID and pinned version are available through the OpenAI API?
2. What decoding and reasoning settings will be frozen?
3. **Resolved for the technical feasibility pilot:** the C1/D-agent and aggregator prompts and their static base schemas are frozen in Protocol 1.2 section 8A; task-specific aggregator evidence-ID constraints are derived at runtime.
4. What exactly is included in observable execution history?
5. What is the checkpoint trigger and initial execution budget?
6. How will A's original executor continuity be made auditable?
7. What exact resource-matching regime and token-accounting rules will be used?
8. How will malformed outputs, API failures, timeouts, and retries be handled?

## Open questions — benchmark and analysis

1. Which exact dataset versions, splits, and records will be selected?
2. What exact MuSiQue-Ans dev records and hop-stratification procedure will be frozen for the confirmatory sample?
3. **Resolved:** proportional allocation across prespecified MuSiQue-Ans hop-count strata, with equal task weights; exact stratum frame/counts and random seed remain to be frozen.
4. What is the final randomization unit?
5. How many independent tasks and repeated runs are needed?
6. What answer and evidence scoring procedures will be used?
7. Which mechanism measurements can be validated objectively?
8. Which controlled ablations are needed to support mechanism claims?
9. Which additional benchmark should be used for external validation?

## Pilot and authorization status

- Protocol 1.1 received explicit Stage 1 and Stage 2 approval on 2026-12-23. The ID-only three-task manifest was generated and its digest was pinned in the local working configuration.
- The first v1.1 task dispatched two generations: checkpoint usage was 2,935 input / 135 output tokens; Condition A returned 3,229 input / 190 output tokens and exceeded the 3,072 input-token per-call ceiling. No B, C, or D requests were made and no retry occurred.
- This attempt is a failed technical execution, not a benchmark result. Its failure JSON, SQLite database, checkpoint, and attempt evidence are immutable and must not be rewritten.
- Protocol 1.2 remains a proposed offline amendment only. Source/test compilation and the complete offline suite passed GitHub Actions run #55 (353 passed). The tracked config template keeps `status: proposed`, `approval_protocol_version: null`, `manifest_sha256: null`, and all seven approval flags false. The locally pinned existing manifest must be revalidated and preserved; it must not be regenerated.
- Prior v1.1 approvals do not authorize v1.2. Fresh approval of the amended protocol and the existing sample/runtime/resource configuration is required, followed by separate fresh live-inference approval. The launcher and runner require approvals to be bound to the explicit protocol version.
- No further live inference is authorized at this stage. The technical engineering pilot, later methodological pilot, and confirmatory study remain separate stages.
- The confirmatory sample size, number of repetitions, and stopping rules remain unfrozen pending the SAP process.

### 2026-12-24 — Prompt/schema definitions frozen
- User explicitly approved the exact C1/D-agent prompt, D aggregator prompt, and their static base schemas for the three-task Protocol 1.2 technical feasibility pilot.
- Recorded SHA-256 hashes and canonicalization rules in Protocol 1.2 section 8A. The C1/D-agent and aggregator base schemas have the same hash; the aggregator's task-specific evidence-ID constraint is a runtime specialization and is not represented by that base-schema hash.
- This approval covers prompt/schema definitions only. Protocol 1.2 Stage 1 and Stage 2 approvals remain outstanding; no live inference or manifest regeneration is authorized.

## Change history

### 2026-12-05
- Created the isolated research track and initial research documentation.
- Preserved the earlier agent reliability track unchanged.
- Updated the working protocol to four conditions: continue, restart, resume, and switch.
- Set D versus C as the primary causal comparison.
- Added the initial checkpoint schema, persistence manager, and tests.
- No benchmark runs or empirical results are claimed.

### 2026-12-13
- Aligned the research problem with the four-condition design and primary D-versus-C estimand.
- Clarified MuSiQue-Ans dev as the current pilot candidate and removed the outdated FEVER mixture from the current plan.
- Clarified the ₹1,200 experiment-spend ceiling plus ₹300 contingency within the ₹1,500 overall research API budget.
- Recorded the distinction between implemented engineering scaffolds and the still-provisional experimental protocol.
- Reaffirmed that the technical pilot is proposed only and that no live local inference is authorized.


### 2026-12-23 — Protocol 1.2 amendment proposed
- Audited the failed v1.1 request sequence and identified a byte-preflight miss: 15,852 serialized bytes passed the 16,384-byte ceiling, but Ollama reported 3,229 input tokens against the 3,072 cap.
- Added a proposed 15,000-byte early-rejection threshold, explicitly documented as empirical and not a tokenizer estimate. The hard 16,384-byte ceiling and actual 3,072/512 token caps remain unchanged.
- Added reconciliation requirements for every generation-phase attempt in failed runs, including responses that returned valid usage but violated the cap.
- Reaffirmed Condition A's original executor and message history as treatment invariants; no truncation or compaction is permitted.
- Added unique per-run output directories to avoid collision with preserved failure evidence.
- Archived the v1.1 protocol and retained all original failed-run artifacts. No new inference or manifest generation was performed.
- Protocol 1.2 remains proposed after offline tests and CI passed (353 tests); fresh explicit approval is still pending and no inference has been authorized.

### 2026-12-24 — Stage 1 Protocol 1.2 approval
- User explicitly approved Stage 1 after local verification of the existing three-task manifest SHA-256, all four frozen prompt/schema hashes, the pinned Qwen model digest, and Ollama CLI/server version 0.40.25.
- Approval covers the Protocol 1.2 amendment and unchanged three-task design; reuse of the exact existing ID-only manifest without regeneration or task substitution; the pinned local Qwen runtime; resource limits; and local cost-accounting treatment.
- This is Stage 1 approval only. The local configuration may record the six Stage 1 approval flags as true and bind them to `approval_protocol_version: "1.2"`; `live_inference_approved` must remain false.
- Stage 1 does not authorize live inference. A separate fresh Stage 2 approval and explicit execution confirmation are required before any benchmark inference.


### 2026-12-24 — SAP decisions approved
- User approved primary outcome B: operational task success. Valid-output Answer EM remains a separately reported component outcome; incorrect answers and prespecified terminal execution failures count unsuccessful for the primary outcome.
- User approved sampling A: proportional allocation across the prespecified MuSiQue-Ans hop-count strata, with equal task weights in the estimator and task-cluster bootstrap. Exact task count, stratum counts, sampling frame, and seed remain open.
- User approved rescue/harm B: independent-draw task-level probabilities, with equal task weights and task-clustered uncertainty. Replicate indices are bookkeeping labels only and are not paired counterfactuals.
- These decisions govern the methodological-pilot and confirmatory design. They do not authorize a methodological-pilot manifest, model inference, Protocol 1.2 Stage 2, or confirmatory execution.


### 2026-12-24 — Methodological-pilot sampler implemented (manifest gate closed)
- User approved the 24-task, 3-independent-executions-per-arm C/D design, proportional 12/8/4 allocation, and no-retry policy.
- Added a dedicated sampler, tests, and a closed approval template. The three-task technical-pilot sampler was not modified.
- The new sampler requires separately approved seeds, dataset checksum, detailed resource ceilings, and manifest-stage approvals; it explicitly requires live_inference_approved=false while creating a manifest.
- Per-task C/D execution order is randomized from a distinct seed. Manifest task rows contain only task ID, source line, hop count, and condition order.
- The 24×3 design approval does not authorize manifest generation or inference. No manifest was generated and no model calls were made.


### 2026-12-24 — Methodological-pilot manifest configuration approved and manifest generated
- User explicitly approved the manifest configuration: Protocol 1.0, 24 tasks, three independent executions per arm, C/D only, proportional 12/8/4 hop-stratum allocation, sampling seed 20261224, execution-order seed 20261225, the verified MuSiQue-Ans dev dataset checksum, the stated aggregate/per-call resource ceilings, 120-second timeout, no retries, and manifest creation.
- Dataset SHA-256: `15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b`.
- Generated the ID-only manifest at `data/manifests/musique_methodological_pilot_24x3.json`. Local verification reported 24 tasks, allocation 12/8/4, and randomized within-task order counts C→D=13 and D→C=11.
- Manifest SHA-256: `0ea09dbf6c8145d2eec65db5a2bf279322ad7c7366a691c30d5765590e0cb137`.
- The manifest contains task identifiers and sampling metadata only; it does not contain question text or gold answers.
- This approval authorizes manifest creation only. `live_inference_approved` remains false. No checkpoint generation, Qwen inference, or pilot execution is authorized.


### 2026-12-24 — Methodological-pilot checkpoint trigger approved
- User explicitly approved freezing the checkpoint intervention point at exactly one initial C1 step for every sampled task in the 24-task methodological pilot.
- Generate one checkpoint per task after that fixed initial step; the same immutable, hash-verified checkpoint is the starting state for all three C and all three D executions for that task.
- This approval freezes the checkpoint step count only. It does not approve checkpoint generation, model inference, pilot execution, additional request-size limits, or any other unresolved execution policy.
- No checkpoint generation or Qwen inference was performed.


### 2026-12-24 — Methodological-pilot aggregate resource-pool interpretation approved
- User approved interpreting the 12,288 input-token and 2,048 output-token aggregate ceilings as applying across all three repetitions combined, separately within each arm, for each task/checkpoint.
- Thus, for each task, the three C repetitions share one aggregate C pool and the three D repetitions share an equal aggregate D pool. Each individual generation call remains subject to the 3,072 input-token and 512 output-token ceilings, with four generation-call opportunities per execution and a 120-second timeout.
- This clarifies the accounting scope; it does not authorize inference or checkpoint generation. The runner must reserve/reconcile usage across all repetitions within the task-arm pool and fail closed on exhaustion. No retries.


### 2026-12-24 — Six-execution within-task schedule policy approved
- User approved a separate immutable execution schedule for each sampled task, containing three independent C executions (C1–C3) and three independent D executions (D1–D3).
- Randomize the order of all six executions using the already-approved execution-order seed 20261225. Generate and hash the schedule before any checkpoint generation or inference.
- Keep the verified ID-only task manifest unchanged; store the execution schedule as a separate artifact. The existing manifest's per-task C/D block-order field is retained as provenance but does not override the six-execution schedule.
- This approves the schedule policy only. Schedule generation is metadata-only and may proceed offline; checkpoint generation, Ollama/Qwen inference, and pilot execution remain unauthorized.


### 2026-12-24 — Methodological-pilot request-byte admission policy approved
- User explicitly approved a single 16,384-byte serialized-request limit for both preflight admission and the hard request ceiling on every generation call.
- The previous 15,000-byte early-rejection threshold is retired for the methodological pilot. The 16,384-byte limit is a byte-size guard only; it is not treated as a tokenizer estimate or as a substitute for the independently enforced 3,072 input-token and 512 output-token per-call ceilings.
- The approved per-task/per-arm aggregate token pools (12,288 input / 2,048 output across three repetitions), 120-second per-call timeout, and no-retry policy remain unchanged.
- This approval freezes the methodological-pilot request-byte policy. It does not authorize checkpoint generation, live Qwen/Ollama inference, or pilot execution.
