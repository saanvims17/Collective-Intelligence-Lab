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

## Open questions — checkpoint and execution

1. Which exact model ID and pinned version are available through the OpenAI API?
2. What decoding and reasoning settings will be frozen?
3. What are the final C1, D-agent, and aggregator prompts?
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

- The three-task technical engineering pilot is proposed, not approved.
- No pilot manifest has been generated.
- No live API calls or experiment execution are authorized by this decision log.
- The technical engineering pilot, later methodological pilot, and confirmatory study are separate stages.
- The confirmatory sample size, number of repetitions, sampling seed, manifest, and stopping rules remain unfrozen pending the SAP process.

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
