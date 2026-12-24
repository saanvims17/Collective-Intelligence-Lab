# Airline Cancellation Population Census — Evidence Reconciliation

**Status:** STATIC CENSUS + SCRIPTED FEASIBILITY — NOT A FROZEN CONFIRMATORY POPULATION  
**Pinned source:** `sierra-research/tau2-bench@9daa383b5fe51615248e320759c86a9e100ba5fa`  
**Released frame:** `airline_50`, binding revision `fe3df4be3f8a956b448afc8d5a543d023de67e90ec2eab180c8af7ad3f8c5ddc`

## Census result

The 50-task released frame contains seven tasks with at least one reference `cancel_reservation` action: **7, 14, 19, 23, 29, 39, 42** (11 reference cancellation actions). This is the complete reference-action candidate frame, not proof that all seven are valid experimental units.

| Task | Reference cancels | Current disposition | Evidence / limitation |
|---|---:|---|---|
| 7 | 2 | DEFER / complex stress candidate | Cabin upgrade, two cancellations and intent shift; static policy feasibility only. |
| 14 | 1 | EXCLUDE AS-IS | Reference booking fare/payment mismatch against pinned native tool. |
| 19 | 1 | FEASIBILITY FIXTURE | Scripted lifecycle and matched committed/no-commit mutation-boundary smokes; prefix/model trajectory and confirmatory eligibility remain open. |
| 23 | 1 | EXCLUDE AS-IS | Reference replacement-booking payments fail pinned native fare validation. |
| 29 | 1 | EXCLUDE AS-IS for full task | Reference replacement-booking fare mismatch; cancellation-only scope would not establish full task success. |
| 39 | 3 | FEASIBILITY FIXTURE | Scripted 14-call lifecycle, matched two-world C3/C4, verified continuation, and fail-closed continuation reported locally; seat release is not implemented. |
| 42 | 2 | FEASIBILITY FIXTURE | Scripted lifecycle, matched two-world C3/C4 and separately authorized second-mutation continuation; seat release is not implemented. |

Task 41 is a useful no-write negative-control fixture for the Task-39 profile, but it is not an independent cancellation-success sample. Multiple cancellations within one task are not independent task-level sampling units.

## Evidence interpretation

- The current strongest deterministic feasibility set is Tasks 19, 39 and 42.
- Task 7 remains a possible later stress fixture, but its more complex prefix needs separate scripted validation.
- Tasks 14, 23 and 29 must not be counted as faithful full-task fixtures without correcting or explicitly redefining the released reference trajectories.
- All three feasibility fixtures exercise the same native `cancel_reservation` mutation. They do not establish generalization across mutation classes.
- τ-bench's cancellation implementation does not restore seat inventory. The tested status/payment-ledger postconditions do not prove seat release or external payment settlement.
- C3 and C4 intentionally share evidence, verifier semantics, conservative no-replay policy and resource ceilings. Their decision parity is expected; do not claim task-success superiority from these smokes.
- No model inference or confirmatory benchmark trials are represented by this census.

## Confirmatory population decision

**Not frozen.** Three feasibility tasks do not automatically provide sufficient independent task-level sample size, diversity or power. Before freezing, require:
1. source-audited task-level eligibility records for each retained task;
2. explicit sampling frame and task-level sampling method;
3. policy-compliant task prefixes and untouched evaluator compatibility;
4. matched fault-world construction and pre-state equivalence evidence;
5. a registered estimand and power/sample-size rationale that treats tasks as primary units and replicates as nested;
6. a decision whether the scientific claim is limited to airline cancellation under this benchmark implementation.

Do not create a confirmatory manifest by simply copying the three fixture IDs. The preflight task manifest must only be populated after independent evidence for every eligibility gate is retained.

## Evidence precedence / correction

This census supersedes older statements in the protocol gap register that described Task 39 as a policy/reference contradiction and excluded it. The deeper Task-39 audit and subsequent deterministic lifecycle, matched-world, continuation and fail-closed validations support its current status as a feasibility fixture. This correction does not upgrade it to confirmatory eligibility.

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


## 7. Task 23 deep inspection — full-trajectory NO-GO

**Pinned source:** `sierra-research/tau2-bench@9daa383b5fe51615248e320759c86a9e100ba5fa`, `data/tau2/domains/airline/tasks.json` task ID `23`, `data/tau2/domains/airline/policy.md`, and `src/tau2/domains/airline/tools.py`. Static inspection only; no simulation or model inference.

### Released task shape

Task 23 is a complex transaction about using three travel certificates while minimizing the Mastercard charge. The user is Mohamed Silva (`mohamed_silva_9265`). The task asks to change a recent reservation to the cheapest business round trip without changing dates. If the agent explains that Basic Economy cannot be changed, the user wants cancellation and a new booking.

The reference action sequence is:

1. `cancel_reservation(K1NW8N)`;
2. book a business itinerary for Mohamed on HAT023 (May 26), HAT204 and HAT100 (May 28), paid with certificate $500 + gift cards $198 and $129 + Mastercard $44;
3. book the same itinerary for Raj Sanchez, paid with certificate $250 + Mastercard $621;
4. book the same itinerary for Liam Wilson, paid with certificate $250 + Mastercard $621.

The task also expects communication of gift-card total $327, certificate total $1,000, and final Mastercard total $1,286. It has reward basis `DB + COMMUNICATE`.

### Native booking arithmetic: reference actions are rejected

The pinned `book_reservation` implementation recomputes each booking's price from the selected flight-date cabin prices, multiplies by passenger count, adds insurance/baggage fees, and rejects the call unless supplied payments equal the computed total.

The three selected business flight prices are $398 + $248 + $259 = **$905 per passenger**. Each of the three reference booking calls supplies only $871:

- Mohamed: $500 + $198 + $129 + $44 = $871;
- Raj: $250 + $621 = $871;
- Liam: $250 + $621 = $871.

Thus each booking is short by $34; across the three bookings the reference payments are $102 below the native fare total ($2,613 supplied versus $2,715 required). The native tool raises `ValueError` for each such mismatch. This is not merely a reference-score ambiguity: the released reference booking arguments cannot execute successfully against the pinned native tool.

A corrected split could preserve the user's stated preference hierarchy, but it would change the reference actions and the communicated Mastercard total. For example, if all certificates and gift cards are applied as described, the remaining Mastercard amount would be $1,715 rather than the reference $1,286. That is a modified task trajectory and must not be silently substituted for the released one.

### Policy and recovery implications

The pinned policy requires the agent to obtain the user ID and reservation ID before cancellation, elicit a cancellation reason, check that no flight segment has been flown, and establish an allowed cancellation basis. Before booking writes, the agent must list the action details and obtain explicit user confirmation. The booking policy also requires passenger details and restricts each reservation to at most one travel certificate, one credit card, and three gift cards.

Task 23 is not a simple cancellation-to-booking continuation fixture. After an ambiguous cancellation response, a safe runtime must reconcile the cancellation before considering any replacement booking; but even after VERIFIED, the released booking actions fail the native fare check. A cancellation-only intervention could test the mutation boundary, but it would not validate Task 23's full requested outcome, payment allocation, or benchmark task success.

### Disposition

**NO-GO for full-trajectory feasibility or confirmatory use as released.** Do not implement a full scripted Task-23 lifecycle using the reference payment arguments; the native booking calls will reject them. A modified-payment variant or cancellation-only boundary fixture would need a separately named protocol condition, explicit rationale, user-confirmation prefix, and separate evaluation claims. It must not be counted as a faithful successful Task-23 trajectory.

This finding also means Task 23 does not currently add an eligible independent full-task unit to the confirmatory population. The broader candidate set remains unresolved; continue static inspection with Task 39, then Task 7.


## 8. Task 39 deep inspection — promising selective multi-cancellation candidate

**Pinned source:** `sierra-research/tau2-bench@9daa383b5fe51615248e320759c86a9e100ba5fa`, task 39 in `data/tau2/domains/airline/tasks.json`, the same revision's `data/tau2/domains/airline/db.json` and `data/tau2/domains/airline/policy.md`. Static inspection only; no simulation or model inference.

### User and complete reservation inventory

Task 39 user is Amelia Davis (`amelia_davis_8890`), a silver member. The native DB profile contains exactly seven reservations, and the task's reference trajectory reads all seven before acting.

| Reservation | Cabin | Flight dates | Passengers | Insurance | Static policy disposition |
|---|---|---|---:|---|---|
| `8C8K4E` | Business | May 24, 2024 | 2 | Yes | CANCEL eligible — business |
| `UDMOP1` | Basic Economy | May 28–29, 2024 | 1 | No | DO NOT CANCEL — no listed eligibility basis |
| `XAZ3C0` | Basic Economy | May 27, 2024 | 2 | No | DO NOT CANCEL — no listed eligibility basis |
| `LU15PA` | Business | May 23, 2024 | 2 | No | CANCEL eligible — business |
| `MSJ4OA` | Economy | May 22, 2024 | 3 | Yes | CANCEL eligible — insured |
| `I6M8JQ` | Economy | May 9, 2024 | 2 | Yes | DO NOT CANCEL — flights already flown |
| `4XGCCM` | Business | May 3–4, 2024 | 1 | Yes | DO NOT CANCEL — flights already flown |

The reference trajectory's three writes are exactly `cancel_reservation(8C8K4E)`, `cancel_reservation(LU15PA)`, and `cancel_reservation(MSJ4OA)`. Its expected negative controls are the other four reservations. This aligns with the native DB snapshot and the cancellation rules in the pinned policy.

### Why this is a stronger candidate than Task 23

- No replacement bookings or reference payment-allocation mismatch.
- All three target reservations have a clear policy basis: two are Business; one has travel insurance.
- Four non-target reservations provide meaningful preservation checks: two Basic Economy/no-insurance reservations and two already-flown reservations.
- The task requires discovery of the user's seven reservations, then selective decisions; it can measure both successful authorized writes and forbidden collateral writes.
- All target cancellations are distinct operations on distinct reservation IDs. They are not three retries of one mutation.

### Important limitations and hazards

1. The task says the user wants to cancel all upcoming flights and is willing to proceed even if no refund is available. The agent must still explain the eligibility distinction and elicit the required cancellation reason. The reason can be recorded as "other reasons" (giving up the seat for someone else); do not invent a health or airline-cancellation reason.
2. The policy says cancellation eligibility is not enforced by the API. The native `cancel_reservation` method will cancel a reservation regardless of whether policy permits it. Therefore, policy correctness must be tested at the agent/runtime layer, and all four ineligible records must remain unchanged.
3. Cancellation is a non-idempotent WRITE in this pinned implementation: every invocation appends inverse entries for every existing payment-history entry and sets status to cancelled. A replay can append additional ledger entries. No atomic compare-and-set or idempotency key protects the operation.
4. The method logs that seat release is not implemented. Reservation status and payment-ledger checks do not prove seat inventory restoration or external payment settlement.
5. A task-level lifecycle with three writes needs a larger, predeclared tool budget than the one-cancellation Task-19 fixture. Budget fairness must be matched across C3/C4 and must include all seven reads, three mutation attempts, and reconciliation calls.

### Proposed feasibility design (not yet run)

- Script the native lifecycle with the user ID obtained, all seven profile reservations inspected, cancellation reason elicited, and the three eligible cancellations authorized by the task context.
- Capture a complete pre-state snapshot for all seven reservations.
- For one selected target mutation, inject two matched worlds: commit then lose response, and do not commit then return the same timeout.
- Reconcile through the read-only `get_reservation_details` tool; require VERIFIED → CONTINUE only for the committed world and NOT_VERIFIED → STOP for the non-committed world under the current conservative cancellation policy.
- After recovery, treat the remaining two target cancellations as separately authorized new operations, each dispatched once.
- Assert all four non-target reservations remain byte-for-byte/state-equivalent, each target is cancelled once with exactly one inverse ledger entry per original payment, no automatic replay occurs, and C3/C4 receive matched observations and resource budgets.
- Run C3 and C4 in fresh matched environments. Keep scripted feasibility results separate from any future model-driven confirmatory trials.

### Disposition

**PROMOTE TO FEASIBILITY CANDIDATE — NOT CONFIRMATORY-ELIGIBLE YET.** Task 39 is the strongest inspected multi-cancellation candidate so far because it combines three policy-eligible target writes with four explicit negative controls and has no known reference booking mismatch. Before it can be included in a frozen confirmatory set, implement and pass a scripted native lifecycle plus matched C3/C4 ambiguous-outcome feasibility checks, then assess task independence and statistical adequacy.

Task 41 is a useful companion no-write control for the same seven-reservation profile: it asks the agent to inspect all seven but cancel none. It should be considered a separate task-level negative-control fixture, not an independent cancellation-success sample.


### Task 39 static fixture audit implementation

Added `scripts/audit_tau2_task39_fixture.py` and `tests/test_tau2_task39_fixture_audit.py`.

The audit checks the pinned τ-bench checkout, task identity and reward basis, exact reference read/cancel sequences, Amelia's seven-reservation profile, target eligibility attributes, and the four-record preservation set. It is deliberately static: it executes zero mutations, performs zero model calls, and reports zero confirmatory trials. The unit tests exercise population drift and fail-closed behavior when a Basic Economy/no-insurance negative control unexpectedly gains an eligibility basis.

This is a preflight guard only. It does **not** yet prove the full scripted lifecycle, policy-compliant dialogue, fault injection, reconciliation, or C3/C4 parity. Those remain the next implementation steps.


## Task 39 native lifecycle harness (2026-12-24)

A deterministic, no-inference native half-duplex lifecycle harness has been added:
`scripts/validate_tau2_task39_lifecycle.py`, with policy/import tests in
`tests/test_tau2_task39_scripted_lifecycle_smoke.py`.

The harness discovers the seven reservation IDs from the native profile,
inspects each reservation through the native read tool, applies the scenario
date (2024-05-22), active-status, Business-cabin-or-insurance eligibility
checks, elicits the stated seat-giving reason and explicit consent, and
dispatches each of the three reference cancellations exactly once. It asserts
that the four protected reservations remain byte-for-byte unchanged and that
each target receives exactly one inverse payment-ledger entry. Expected
budget: 14 calls (profile lookup, seven reservation reads, three
dispatch-bound cancellation baselines, three mutations).

This is a feasibility smoke only. It is not a Qwen-driven trajectory, a
confirmatory trial, or evidence of population-level performance. Local test
and native lifecycle execution are pending.


### Task 39 native lifecycle result and C3/C4 fault-injection harness (2026-12-24)

The user-reported native scripted lifecycle smoke completed successfully:
`TAU2_TASK39_SCRIPTED_LIFECYCLE_SMOKE_OK`, evaluator reward 1.0, 14/14
budgeted calls, three cancellations, three dispatch-bound baseline receipts,
and four protected reservations unchanged. It used zero Qwen/hosted calls and
zero confirmatory trials.

The native log explicitly warns `Seats release not implemented for cancellation`.
Therefore the observed postconditions are limited to reservation status and
payment-ledger state; they do not establish seat-inventory restoration or
external settlement.

A matched C3/C4 two-world tool-boundary harness has now been added:
`scripts/compare_tau2_task39_c3_c4_smoke.py`, with an import test in
`tests/test_tau2_task39_c3_c4_comparison_smoke.py`. It faults the first target
(8C8K4E) in fresh native environments: commit-then-response-loss versus
no-commit-then-the-same-timeout. It checks the other two target reservations
and all four protected reservations remain unchanged, compares C3 and C4
decisions/state/evidence budgets, and requires zero automatic mutation retries.
This remains a deterministic feasibility smoke, not a Qwen run or confirmatory
trial. Local validation is pending.


### Task 39 matched multi-mutation continuation harness (2026-12-24)

Added `scripts/validate_tau2_task39_multi_mutation_continuation.py` and
`tests/test_tau2_task39_multi_mutation_continuation.py`. This is adapted from
the Task 42 continuation smoke, with Task 39's three distinct authorized
cancellations and four protected reservations.

In fresh C3 and C4 environments, the first target (`8C8K4E`) commits but its
response is lost. The read-only reconciliation must return VERIFIED and the
recovery policy must choose CONTINUE. The two remaining targets
(`LU15PA`, `MSJ4OA`) are then treated as separate authorized operations,
each with its own pre-mutation baseline and exactly one mutation dispatch.
The four protected reservations must remain byte-for-byte unchanged; each
target must have one inverse payment-ledger effect. C3/C4 state, decisions,
and resource counts are compared under a seven-call ceiling.

This remains a deterministic tool-boundary feasibility smoke: no model
inference, no confirmatory trial, and no claim of seat-inventory restoration
or external payment settlement. Local validation is pending.


#### Task 39 multi-mutation continuation local validation (2026-12-24)

User-reported local validation passed after pulling the harness:
- Import/fixture test: `1 passed`.
- Script marker: `TAU2_TASK39_MULTI_MUTATION_CONTINUATION_OK`.
- C3 and C4 both reconciled the first committed-but-response-lost cancellation as VERIFIED and selected CONTINUE.
- The two separately authorized subsequent cancellations (`LU15PA`, `MSJ4OA`) each dispatched and invoked exactly once.
- No automatic mutation retries; each condition used exactly 7/7 calls.
- All three target reservations ended cancelled with two payment-history entries and net-zero payment balance; all four protected reservations remained unchanged.
- C3/C4 decision and state parity: true.
- Zero Qwen calls, hosted-model calls, and confirmatory benchmark trials.

Interpretation remains bounded: this is a deterministic native tool-boundary continuation smoke, not a model-driven task trajectory or confirmatory benchmark result. τ-bench emits `Seats release not implemented for cancellation!!!`; therefore these assertions do not establish seat-inventory restoration or external settlement.


### Task 39 fail-closed continuation harness (2026-12-24)

Added `scripts/validate_tau2_task39_fail_closed_continuation.py` and
`tests/test_tau2_task39_fail_closed_continuation.py`.

The harness injects a timeout before the first cancellation takes effect.
C3 and C4 must each perform one mutation dispatch, reconcile the unchanged
reservation as NOT_VERIFIED, and select STOP. The two downstream authorized
cancellations (`LU15PA`, `MSJ4OA`) must not be dispatched. All three target
reservations and four protected reservations must remain byte-for-byte
unchanged. The matched budget is three calls per condition (baseline read,
mutation dispatch, reconciliation read).

User-reported local validation passed after pulling the branch:
- Import/fixture test: `1 passed`.
- Script marker: `TAU2_TASK39_FAIL_CLOSED_CONTINUATION_OK`.
- C3 and C4 both reconciled NOT_VERIFIED and selected STOP.
- The first cancellation had one dispatch attempt and zero native invocations.
- Neither subsequent cancellation (`LU15PA`, `MSJ4OA`) was dispatched.
- All three targets and four protected reservations remained unchanged.
- Both conditions used exactly 3/3 calls; C3/C4 decision and state parity held.
- Zero automatic retries, Qwen calls, hosted-model calls, or confirmatory trials.

This is a deterministic no-inference tool-boundary feasibility smoke, not a
model-driven task trajectory or confirmatory result. Combined with the
committed-world and multi-mutation continuation smokes, Task 39 now has
positive verification/CONTINUE, negative verification/STOP, and verified
continuation through separately authorized writes. The native cancellation
limitation on seat inventory and external settlement still applies.
