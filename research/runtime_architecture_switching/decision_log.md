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
| D-016 | The three-task technical pilot uses local Ollama/Qwen with no OpenAI token charge; electricity, hardware depreciation, and operational costs are not monetized | Approved for Protocol 1.2 technical pilot | Separates local-runtime resource accounting from the legacy OpenAI budget |
| D-017 | Protocol 1.2 adds a 15,000-byte calibrated early-rejection threshold while retaining the 16,384-byte hard request ceiling and 3,072/512 actual-token ceilings | Approved for bounded technical pilot | Empirical guard based on the first v1.1 task's 14,581-byte/2,935-token checkpoint and 15,852-byte/3,229-token A continuation; it is not a tokenizer or byte-to-token mapping |
| D-018 | Failed-run usage is reconciled from generation-attempt records, including over-limit returned responses, separately from per-call compliance and experiment completion | Approved for bounded technical pilot | Prevents actual dispatched usage from disappearing from failed-run totals or being confused with compliant usage |
| D-019 | Condition A must retain the original executor and its full conversation history; no reset, truncation, or compaction is permitted to evade a request ceiling | Locked for approved Protocol 1.2 pilot | Preserves the continue-condition treatment semantics; an over-threshold request must stop before dispatch |
| D-021 | Freeze the C1/D-agent prompt, aggregator prompt, and both static base schemas using recorded SHA-256 hashes | Locked for the three-task Protocol 1.2 technical feasibility pilot; prompt/schema approval only | Makes prompt and output-contract versions auditable; task-specific aggregator evidence-ID schema specialization remains separately recorded per task |
| D-020 | Live approval flags must be bound to `approval_protocol_version: "1.2"` in addition to all seven true approval flags | Approved and recorded in the Protocol 1.2 configuration | Prevents any v1.1 approval state from being carried forward by changing only the protocol version |
| D-022 | Execute exactly one three-task Protocol 1.2 technical feasibility pilot with 33 local Qwen generation calls, the existing manifest only, Ollama 0.40.26, and no retries | Approved 2026-12-30 | Explicit user authorization after scope review; does not authorize the methodological pilot or confirmatory experiments |
| D-023 | Record the Protocol 1.2 halt and consumed authorization; consider a separate Protocol 1.3 resource amendment without changing Condition A's full-history semantics | Halt recorded; Protocol 1.3 proposal only | The 15,852-byte Condition A request was rejected before dispatch; the candidate 3,456-input/16,000-byte settings are not runtime-validated and are not approved |
| D-024 | Implement an isolated, version-aware Protocol 1.3 proposal path while permanently blocking reuse of the consumed Protocol 1.2 inference authorization | Implemented for offline review; Protocol 1.3 remains unapproved | Immutable resource limits now drive config validation, request auditing, C/D pool reconciliation, and failure accounting; all seven Protocol 1.3 approvals remain false and no inference is authorized |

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
3. What is the sampling and stratification procedure?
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
- Historical note: Protocol 1.2 was proposed after the v1.1 failure and the prior CI run recorded 353 offline tests passing. That historical test count predates the 2026-12-30 runtime/configuration amendments.
- On 2026-12-30, the user explicitly approved the complete three-task Protocol 1.2 technical pilot and exactly 33 local generation calls. The tracked configuration now records `status: approved`, `approval_protocol_version: "1.2"`, the existing manifest SHA-256, Ollama 0.40.26, and all seven approval flags as true.
- The local manifest and raw dataset remain outside Git. The manifest must be reused byte-for-byte; no regeneration, task substitution, or retry is permitted. The methodological pilot and confirmatory study remain separate and are not authorized by this approval.
- The confirmatory sample size, number of repetitions, and stopping rules remain unfrozen pending the SAP process.

### 2026-12-30 — Protocol 1.2 pilot halted after Condition A preflight rejection
- The authorized run completed exactly one checkpoint generation: 2,935 input tokens and 135 output tokens. Its usage was recorded and reconciled.
- The first task's Condition A continuation request measured 15,852 serialized UTF-8 bytes and was rejected by the calibrated 15,000-byte early-rejection threshold before generation dispatch.
- No Condition A generation was dispatched. Conditions B, C, and D were not run. No retries occurred. Exactly one of 33 planned generations was completed.
- The run is classified as a halted technical-feasibility attempt. No task-level condition comparison, benchmark result, or empirical efficacy evidence exists.
- Condition A's original executor and complete message history remain unchanged as a treatment invariant. No truncation, compaction, reset, or reconstruction is permitted to evade the guard.
- Preserve the run directory `data/technical_pilot_qwen_1_2_20261230T085210_781688Z_45e55b14/` and all associated checkpoint, SQLite, provenance, and failure evidence. Do not overwrite or delete it.
- The 2026-12-30 authorization is consumed by this attempt. It does not authorize retries, another or revised Protocol 1.2 execution, the separate 24-task methodological pilot, or confirmatory inference. Any future live inference requires a documented protocol amendment and fresh explicit authorization.

### Protocol 1.3 resource amendment — proposal only
- A separate proposal is recorded in `benchmark/technical_pilot_protocol_v1.3_proposal.md`; Protocol 1.2 configuration, runner constants, and historical run artifacts remain unchanged.
- Candidate settings for review are a 3,456-token per-call input cap and a 16,000-byte early-rejection threshold, retaining the 4,096 context, 512 output cap, and 16,384-byte hard ceiling. The corresponding C/D input pools would be 13,824 tokens each.
- The 3,456-token candidate is above the historical 3,229-token observation by 227 tokens, but the available records do not prove that the 15,852-byte requests from the two dates had identical message content or prompt hashes. Byte length is not a token estimate.
- The proposed 3,456 + 512 allowance leaves only 128 tokens of context headroom. This has not been runtime-validated and is a material risk, not a demonstrated safe configuration.
- No Protocol 1.3 executable config or runner support is approved by this entry. Any implementation must keep all seven approval flags false and `approval_protocol_version: null` until a fresh explicit approval is obtained.
- No further inference, manifest regeneration, task substitution, or retry is authorized. Condition A's original executor and full history remain mandatory; if the unmodified request fails preflight, execution must stop rather than compact or reconstruct the history.

### 2026-12-24 — Prompt/schema definitions frozen
- User explicitly approved the exact C1/D-agent prompt, D aggregator prompt, and their static base schemas for the three-task Protocol 1.2 technical feasibility pilot.
- Recorded SHA-256 hashes and canonicalization rules in Protocol 1.2 section 8A. The C1/D-agent and aggregator base schemas have the same hash; the aggregator's task-specific evidence-ID constraint is a runtime specialization and is not represented by that base-schema hash.
- This entry records the prompt/schema freeze only as of 2026-12-24. The later 2026-12-30 authorization below supersedes its statement that full-protocol and live-inference approval remained outstanding.

### 2026-12-30 — Protocol 1.2 full technical-pilot authorization
- User explicitly approved exactly the three tasks in the existing seed-20261223 MuSiQue-Ans dev manifest and exactly 33 local Qwen generation calls.
- Approval covers reuse of the existing manifest without regeneration or task substitution; the pinned qwen3.5:9b digest; Ollama CLI/server 0.40.26; the 4,096 context and per-call input/output caps; 15,000-byte calibrated preflight threshold; 16,384-byte hard request ceiling; matched C/D token pools and four call opportunities each; no retries and halt-on-ambiguous-failure behavior; and local provider-token-charge treatment.
- Existing manifest SHA-256: `470a6bc7298ecbc63c4e2d8402cbe0735ddbac252c5da1134de2d75b749389b0`. The manifest and raw dataset remain local-only and are not committed to Git.
- The approved config records all seven approval flags as true and binds them to `approval_protocol_version: "1.2"`.
- This authorization excludes the separate 24-task methodological pilot and all confirmatory experiments. No benchmark result is claimed until the 33-call technical pilot completes and its evidence is audited.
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


### 2026-12-30 — Protocol 1.3 offline implementation (proposal only)
- Added immutable versioned resource policies for Protocol 1.2 and the proposed Protocol 1.3 candidate.
- Added explicit launcher configuration selection; Protocol 1.3 must be selected by its separate proposal config and cannot be silently selected by default.
- Updated request and successful-run validators to consume the selected policy rather than Protocol 1.2 literals.
- Updated failed-run accounting so missing/invalid Protocol 1.3 limits are reported as unverifiable rather than silently defaulting to Protocol 1.2 limits.
- Added a runner-level block against reuse of the consumed Protocol 1.2 approval. This protects direct runner invocation as well as the launcher.
- Added an unapproved Protocol 1.3 config with all seven approval flags false and null approval version.
- Added offline regression tests. The latest successful GitHub Actions run predates the final consumed-authorization guard changes; the current branch head still needs a complete test run.
- No model generation, manifest regeneration, task substitution, or inference was performed. Condition A's full-history invariant remains unchanged.

| D-025 | Version-bind MuSiQue sampling to Protocol 1.3; require fresh approval before selection/publication; validation-only must not sample; manifests are no-overwrite | Implemented offline; approval pending | Separates the new sampling configuration from historical Protocol 1.2 manifest provenance; the new sample size, seed, and destination remain unset while Protocol 1.3 is unapproved |

### 2026-12-30 — Protocol 1.3 sampling infrastructure (offline proposal)
- Replaced the legacy hardcoded Protocol 1.1 sampler authorization checks with an explicit Protocol 1.3 sampling schema.
- Preserved the historical pilot manifest metadata in the existing \`pilot\` section; the sampler now reads a separate top-level \`sampling\` section.
- Recorded the verified dataset digest, 2,417-record population, and hop strata, while leaving new sample size, seed, destination, and manifest digest null.
- Required fresh version-bound approval plus separate protocol, sample-size, sampling-seed, manifest, runtime, resource, and cost approval flags before any task selection.
- Added a validation-only path that checks configuration and dataset identity without task selection or manifest creation.
- Retained deterministic proportional allocation and privacy-preserving ID-only manifest contents; publication is atomic and refuses to overwrite an existing destination.
- Added regression tests for approval blocking, validation-only non-selection, explicit sample-size/seed requirements, protocol mismatch, deterministic allocation, dataset identity, and no-overwrite behavior.
- Local execution of the updated tests is pending. This is offline implementation only: no manifest was generated, no task IDs were selected, and no model inference was run or authorized.



### Protocol 1.3 sampling approval refinement
- Added a distinct \`sample_size_approved\` flag. Sample size and random seed are separate prespecified design choices and must not be treated as one combined approval.
- The Protocol 1.3 proposal now has eight explicit boolean approval flags (seven design/runtime approvals plus the separate live-inference flag); all remain false.
- No sampling values were approved or populated by this implementation change.


### 2026-12-31 — Protocol 1.3 attempt closed; Protocol 1.4 foundation

- Correction to the earlier Protocol 1.3 proposal-only entries: the user explicitly approved exactly one three-task Protocol 1.3 live technical-feasibility attempt on 2026-12-30. The approval record remains preserved as a historical fact.
- That attempt completed 4 of 33 planned generation calls and halted before the fifth generation dispatch. The next Condition C request was 16,241 serialized bytes against a 16,000-byte preflight threshold (below the 16,384-byte hard ceiling but above the binding preflight threshold). No retry or official evaluator run occurred; no complete task outcomes or C-versus-D estimate exist.
- The Protocol 1.3 authorization is consumed. The Protocol 1.4 foundation branch adds a launcher-level and direct-runner guard against reuse, records the incomplete outcome, and corrects the stale Protocol 1.3 historical protocol document.
- A direct-runner regression test was added so bypassing the technical-pilot launcher cannot reuse the consumed Protocol 1.3 approval.
- The Protocol 1.4 proposal retains Condition A's original full-history invariant, proposes bounded observable-state reconstruction for C, requires offline size checks for the complete C sequence and D aggregation, and proposes deterministic randomization of A/B/C/D condition blocks. None of these proposed changes has yet passed offline CI or received live-inference authorization.
- No live model generation, task sampling, manifest creation, methodological pilot, or confirmatory experiment was performed as part of this Protocol 1.4 foundation work.
