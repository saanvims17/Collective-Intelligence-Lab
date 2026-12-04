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
| D-002 | Working title: Causal and Mechanism-Aware Evaluation of Runtime Architecture Switching in Multi-Agent LLM Systems | Provisional | Captures causal and explanatory focus |
| D-003 | Study C1-to-C2 mid-execution transition | Provisional | Narrow, testable intervention |
| D-004 | C1 is one generalist sequential executor | Provisional | Defines single-agent baseline |
| D-005 | C2 is three parallel agents plus centralized aggregator | Provisional | Initial multi-agent treatment |
| D-006 | Compare continue C1, restart C1 from same state, and switch to C2 | Provisional | Separates continuation, executor replacement, and architecture change |
| D-007 | MuSiQue-Ans is the first benchmark candidate | Provisional | Multi-hop evidence synthesis with answer/support annotations |
| D-008 | Use development split for pilot and reserve test split | Proposed | Avoid test leakage during protocol development |
| D-009 | Initially disable tools unless benchmark requires them | Proposed | Reduce confounding |
| D-010 | Use same pinned model family/version across conditions where feasible | Proposed | Control model capability |
| D-011 | Do not require hidden chain-of-thought in checkpoint state | Locked | Use observable artifacts and reproducible state capsule |
| D-012 | Keep raw benchmark data out of Git | Proposed | Data management and licensing discipline |

## Open questions — Phase 3.1

1. Which model and exact pinned version?
2. What decoding parameters?
3. What is the C1 system prompt?
4. What exactly is included in the context and execution history?
5. Does the selected benchmark require tools or retrieval?
6. What are the maximum iterations and token/resource limits?
7. What checkpoint trigger is justified?
8. How can A, B, and C receive equivalent permitted state despite executor continuity differences?
9. What precise C2 role prompts and aggregation procedure are used?
10. What is the primary resource-matching regime?
11. What is the primary outcome and scoring procedure?

## Open questions — later phases

- What is the randomization unit: task, task-replicate, or captured execution prefix?
- How many independent tasks and repeated runs are needed?
- How should failed API calls and incomplete branches be handled?
- Which mechanism measurements can be validated objectively?
- Which controlled ablations are needed to support mechanism claims?
- Which additional benchmark should be used for external validation?

## Change history

### 2026-12-05
- Created isolated research track and documentation scaffold.
- Preserved the earlier agent reliability track unchanged.
- Recorded the current candidate problem, three-arm design, MuSiQue candidate, and initial C1 specification.
- No implementation or empirical results added.