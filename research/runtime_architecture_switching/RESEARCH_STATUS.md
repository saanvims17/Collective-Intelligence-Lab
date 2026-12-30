# Research Status and Evidence Ledger

**Last updated:** 2026-12-31  
**Working title:** Beyond Restarting: A Causal Evaluation of Runtime Architecture Switching in LLM Agents

## Current status

The study has a formal research question, four-condition architecture, checkpoint schema, execution runner, MuSiQue adapter/scoring pathway, and detailed statistical analysis plan. The Protocol 1.3 three-task technical feasibility attempt was halted incomplete after four successful generation calls. No complete condition comparison or empirical efficacy result exists.

The current preparation branch is research/protocol-1.4-preparation. It is separate from the historical research/protocol-1.3-proposal branch so the consumed authorization and historical evidence remain intact.

## Evidence ledger

| Item | Verified status | What it supports |
|---|---|---|
| MuSiQue-Ans dev structural audit | 2,417 valid records; no blank, malformed, schema-invalid, or duplicate-ID records; all records in the inspected split were answerable | Dataset adapter/split inspection, not model performance |
| Synthetic official-evaluator round trip | Oracle-format predictions produced EM/F1/support F1 of 1.0 across 2,417 records | Evaluator plumbing only, not model performance |
| Local synthetic Qwen smoke request | Structured output and Ollama token accounting worked for a synthetic evidence case | Adapter engineering only |
| Protocol 1.3 technical attempt | Four successful generations, then a 16,241-byte C request rejected by the 16,000-byte preflight guard before dispatch | A bounded feasibility failure; no D-vs-C comparison |
| Same-checkpoint stateless request reconstruction | 14,999 serialized bytes versus 16,241 for the failed stateful request; offline and one request only | Motivation for stateless C/D request mode; not runtime safety proof |
| Offline runner changes on preparation branch | Stateless observable-state option for C/D; original A history retained; deterministic per-task SHA-256 block ordering and persistence | Implementation capability, pending current-branch CI confirmation |
| 24-task methodological pilot | Not run | No nuisance estimates |
| Confirmatory experiment | Not run | No effect estimate or efficacy conclusion |

## Authorization state

- Protocol 1.2 live execution authorization: consumed by its historical halted attempt.
- Protocol 1.3 live execution authorization: consumed by the one-time three-task attempt on 2026-12-30; recorded in configs/authorization_receipts/protocol_1_3_consumed.json.
- Protocol 1.4: draft only; all live-execution approval flags must remain false until a separately reviewed revision is explicitly approved.
- No new model inference, manifest regeneration, task substitution, or confirmatory execution is authorized by this status file.

## Research decisions carried forward

1. **Primary contrast:** D versus C.
2. **Primary estimand:** task-average marginal risk difference in final Answer EM.
3. **D architecture:** three identically configured parallel C1 replicas followed by centralized aggregation. No role-specialization claim.
4. **A invariant:** preserve the original executor instance and complete history.
5. **C/D state transfer:** proposed stateless reconstruction from the original task and latest validated observable state. This is explicit protocol semantics, not raw transcript continuation.
6. **Resource interpretation:** equal aggregate input/output ceilings and call opportunities do not imply equal FLOPs, wall time, energy, or hidden computation.
7. **Sampling unit:** benchmark task; repeats/checkpoints nested within task.
8. **Data:** MuSiQue-Ans dev is a pilot candidate and is answerable-only. Its official test split must remain untouched until the confirmatory protocol is frozen.

## Open blockers

- Repeat-aware C/D execution and persistence for the proposed methodological pilot.
- Safe failure capture/continuation consistent with assigned-arm missingness.
- Complete validation of stateless C/D request construction over all calls and aggregator inputs.
- Current preparation-branch CI must pass on the exact head.
- Full-paper related-work audit and bibliographic version verification.
- Methodological pilot has not run; no nuisance parameters are available.
- Minimum effect of interest and confirmatory sample size remain unspecified and cannot be calculated from the halted attempt.
