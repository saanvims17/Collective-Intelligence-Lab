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
| D-007 | MuSiQue and FEVER are candidate benchmark datasets; proposed 70:30 composition is not yet frozen | Provisional | Covers multi-hop evidence integration and evidence-based verification |
| D-008 | Use development split for pilot and reserve test split | Proposed | Avoid test leakage during protocol development |
| D-009 | Initially disable tools unless benchmark requires them | Proposed | Reduce confounding |
| D-010 | Use same pinned model family/version across conditions where feasible | Proposed | Control model capability |
| D-011 | Do not require hidden chain-of-thought in checkpoint state | Locked | Use observable artifacts and reproducible state capsule |
| D-012 | Keep raw benchmark data out of Git | Proposed | Data management and licensing discipline |
| D-013 | Primary causal contrast is D versus C; A and B are secondary operational baselines | Provisional | Isolates the architecture package from fresh single-agent checkpoint resumption |
| D-014 | Checkpoint schema and persistence utilities use Pydantic, JSON, and SHA-256 integrity verification | Implemented scaffold; tests pending local execution | Provides a validated, immutable observable state capsule |
| D-015 | Maximum research API budget is ₹1,500; spending increases only when justified by pilot evidence | Provisional | Budget-constrained, staged experimental design |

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
2. Is the proposed MuSiQue/FEVER mixture suitable after dataset inspection?
3. What is the sampling and stratification procedure?
4. What is the final randomization unit?
5. How many independent tasks and repeated runs are needed?
6. What answer and evidence scoring procedures will be used?
7. Which mechanism measurements can be validated objectively?
8. Which controlled ablations are needed to support mechanism claims?
9. Which additional benchmark should be used for external validation?

## Change history

### 2026-12-05
- Created the isolated research track and initial research documentation.
- Preserved the earlier agent reliability track unchanged.
- Updated the working protocol to four conditions: continue, restart, resume, and switch.
- Set D versus C as the primary causal comparison.
- Added the initial checkpoint schema, persistence manager, and tests.
- No benchmark runs or empirical results are claimed.
