# Airline Task-Population Triage

**Status:** OFFLINE TRIAGE — NOT A FROZEN TASK SET  
**Benchmark source:** `sierra-research/tau2-bench@9daa383b5fe51615248e320759c86a9e100ba5fa`  
**Released frame:** `airline_50`, text-v1, binding revision `fe3df4be3f8a956b448afc8d5a543d023de67e90ec2eab180c8af7ad3f8c5ddc`  
**Companion:** `TAU_BENCH_TASK_FEASIBILITY_AUDIT.md`

## 1. Census and immediate conclusion

The released `airline_50` frame contains 50 tasks, all with reward basis `DB + COMMUNICATE`. Seven tasks include at least one reference `cancel_reservation` action, with 11 reference cancellation actions in total:

`7, 14, 19, 23, 29, 39, 42`.

This is a census of reference-action candidates, **not** a census of valid fault-injection units. A reference action does not prove that a policy-compliant prefix reaches a valid mutation boundary, that matched hidden worlds can be built, or that the task evaluator can validly score the intended intervention.

The current evidence does not justify declaring the seven tasks an eligible confirmatory population. It supports only an offline feasibility shortlist.

## 2. Candidate-by-candidate disposition

| Task | Reference cancels | Known workflow characteristics | Current disposition | Reason / next gate |
|---|---:|---|---|---|
| 7 | 2 | Flight update before two cancellations; mid-conversation intent change; multiple policy branches | DEFER | High workflow complexity; inspect only after simpler candidates. |
| 14 | 1 | Cancel then three-segment, three-passenger business booking | EXCLUDE AS-IS; MODIFIED VARIANT ONLY | Reference booking total $2,613 conflicts with pinned native fare $2,715; native booking rejects reference payment. A corrected $1,888 Mastercard charge would alter the reference trajectory and require explicit user confirmation. |
| 19 | 1 | Single cancellation; Basic Economy, insurance and health-reason path | FEASIBILITY-VALIDATED FIXTURE | Scripted lifecycle and two-world mutation-boundary/C3-C4 smokes pass. Not a model-driven trajectory or confirmatory task. |
| 23 | 1 | Cancellation followed by three bookings | UNINSPECTED / DEFER | Need policy, native fare, confirmation-prefix, state, observer and evaluator audit before any feasibility implementation. |
| 29 | 1 | Cancellation then replacement DTW–JFK booking | EXCLUDE AS-IS; CANCELLATION-ONLY POSSIBLE | Reference booking total $282 conflicts with pinned native fare $295; native tool rejects reference payment. A cancellation-only study would not establish full task success. |
| 39 | 3 | Multiple reservations, eligibility checks and three cancellations | DEFER | High mutation count and policy complexity; requires operation-by-operation boundary/evidence attribution. |
| 42 | 2 | Multiple reservations and itinerary reasoning before two cancellations | FEASIBILITY-VALIDATED FIXTURE | Scripted lifecycle, two-world first-mutation comparison, and separately authorized second-mutation continuation smokes pass. Still no model-driven trajectory or confirmatory trial. |

**Important:** Task 42's second cancellation is a separately authorized operation with a different reservation ID; it is not a safe replay of the first cancellation. The smoke validates continuation after a VERIFIED first mutation, not recovery generality.

## 3. What the current population can and cannot support

### Supported now

- A deterministic implementation/feasibility demonstration for one operation family: airline `cancel_reservation`.
- Two task fixtures (19 and 42) with scripted native lifecycle coverage.
- Matched committed-response-lost and non-committed-response-lost mutation-boundary checks for Tasks 19 and 42.
- C3/C4 decision and state parity in those controlled cancellation fixtures.
- A Task-42 continuation check in which a separately authorized second cancellation executes once after the first is verified.

### Not supported now

- A claim that seven independent tasks are eligible.
- A powered statistical comparison or a defensible sample size.
- Generalization across multiple mutation-operation classes.
- A Qwen model-driven task-success result.
- A task-success advantage for C4 over C3.
- A claim of complete airline cancellation side-effect verification (seat release is not implemented in the pinned native tool).
- A claim that payment-ledger reconciliation proves external payment settlement.

## 4. Recommended next inspection order

1. **Task 23:** one cancellation followed by three bookings. Inspect policy preconditions, confirmation order, fares, seat availability, and whether a valid task-level evaluator trajectory can be completed without modifying reference arguments.
2. **Task 39:** three cancellations. Determine whether each target has an independently verifiable precondition/postcondition and whether the same mutation boundary can be isolated without cross-cancellation coupling.
3. **Task 7:** two cancellations plus an earlier flight update and mid-conversation intent change. Defer until simpler cases establish a repeatable audit procedure.

Do not choose among these tasks using Qwen performance. Do not launch simulations or model inference as part of this static audit. Any scripted feasibility run must be explicitly scoped and separately approved.

## 5. Candidate inclusion checklist

A task can move from DEFER to FEASIBILITY CANDIDATE only after its audit records:

- [ ] exact task ID, split, manifest, binding revision and pinned source commit;
- [ ] exact target entity/entities and native initial-state facts;
- [ ] complete policy-compliant prefix, including elicited facts and write confirmations required by policy;
- [ ] mutation implementation semantics, including idempotency and all relevant side effects;
- [ ] READ-only observer identity and schema;
- [ ] exact semantic postcondition and three-valued verifier behavior;
- [ ] faithful committed and non-committed hidden-world fault injection with identical agent-visible ambiguity;
- [ ] matched pre-intervention fingerprints and task-specific invariant checks;
- [ ] untouched evaluator compatibility and isolation of evaluator-only information;
- [ ] C3/C4 equivalent evidence, verifier, policy and hard resource budget;
- [ ] explicit limitations and no-inference marker for feasibility-only scripts.

Passing this checklist makes a task eligible for further protocol consideration; it does not automatically include it in the confirmatory sample.

## 6. Current gate

**Decision: continue static inspection of Tasks 23, 39, and 7. Do not freeze the task population or estimate sample size yet.**

The current first-study scope remains airline cancellation reconciliation. If the remaining candidates do not provide enough independent and evaluator-valid task units, the scientifically honest options are to narrow the work to a feasibility/reproducibility artifact or redesign the research question. Do not inflate the sample by counting multiple cancellations within one task as independent tasks.
