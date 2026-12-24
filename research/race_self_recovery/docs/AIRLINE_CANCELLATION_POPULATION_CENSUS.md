# Airline Cancellation Population Census

**Status:** INTERIM STATIC CENSUS — NOT A CONFIRMATORY SAMPLE  
**Benchmark:** τ-bench 2.0, pinned source commit `9daa383b5fe51615248e320759c86a9e100ba5fa`  
**Released task frame:** `airline_50` (50 tasks)  
**Scope:** Reference `cancel_reservation` actions in the released airline task frame  
**Inference:** None. This census uses pinned task, database, policy and tool source inspection plus previously reported deterministic feasibility smokes.

## 1. Census result

The 50-task released airline frame contains 7 tasks with one or more reference `cancel_reservation` actions, for 11 reference cancellation actions total:

| Task ID | Reference cancellations | Workflow shape | Disposition |
|---|---:|---|---|
| 7 | 2 | Flight update, then two cancellations; mid-dialogue intent change | Defer as stress case |
| 14 | 1 | Cancellation followed by multi-passenger replacement booking | Exclude as released full trajectory; native fare/payment mismatch |
| 19 | 1 | Single cancellation | Feasibility fixture |
| 23 | 1 | Cancellation followed by three replacement bookings | Exclude as released full trajectory; native fare/payment mismatches |
| 29 | 1 | Cancellation followed by replacement booking | Exclude as released full trajectory; native fare/payment mismatch |
| 39 | 3 | Seven reservations inspected; three eligible targets and four protected records | Strong feasibility candidate |
| 42 | 2 | Multi-reservation reasoning and two distinct cancellations | Feasibility fixture |

This is a census of cancellation references in the released 50-task airline frame. It is not a census of all state-changing operations across every τ-bench domain or split.

## 2. Evidence behind dispositions

### Task 7 — defer

The workflow includes a flight update before two cancellations and a mid-conversation change in user intent. It introduces multiple mutation types and policy branches, so it is a poor first replication fixture. Retain as a later stress case.

### Task 14 — exclude as released full trajectory

The pinned native booking implementation recomputes fare from flight prices. The reference payment total is $2,613 while the native fare is $2,715, a $102 shortfall. The reference booking call is rejected. A corrected payment amount would be a modified task trajectory. Cancellation-only use would not establish full task success.

### Task 19 — feasibility fixture

One reference cancellation, reservation `Z7GOZK`, with an insurance/health eligibility basis. Previously reported native C3/C4 two-world mutation-boundary and scripted lifecycle smokes passed. The harnesses begin at or script the mutation boundary; they do not establish a Qwen-driven conversational prefix or confirmatory performance.

### Task 23 — exclude as released full trajectory

Three reference bookings each supply $871 against a native fare of $905, producing a total $102 shortfall. The native booking tool rejects those reference calls. Do not silently repair reference payments.

### Task 29 — exclude as released full trajectory

The replacement itinerary's native fare is $295 while the reference payment is $282, a $13 shortfall. The native booking tool rejects the reference call. Cancellation-only use is possible as a boundary fixture but does not validate full-task success.

### Task 39 — strong feasibility candidate

The task has seven reservations, three policy-eligible cancellation targets (`8C8K4E`, `LU15PA`, `MSJ4OA`) and four protected negative controls. A deterministic native lifecycle was reported passing with all three authorized cancellations once and all four protected reservations unchanged. Matched C3/C4 two-world fault-injection and multi-mutation continuation harnesses were added; local multi-mutation continuation was reported passing. Native cancellation does not implement seat release, so reservation/payment checks do not establish seat inventory restoration or external settlement. No Qwen or confirmatory run has occurred.

### Task 42 — feasibility fixture

Previously reported native lifecycle and C3/C4 first-mutation two-world/continuation smokes passed. The two cancellations are separate authorized mutations on different reservations, not a retry of the first mutation. The task remains one task-level unit and no Qwen or confirmatory run has occurred.

### Task 7 — static audit completed

The exact reference action sequence is:
1. Read reservation `XEHM4B`.
2. Read reservation `59XX6W`.
3. Upgrade `XEHM4B` to business using the specified credit card.
4. Cancel `XEHM4B`.
5. Cancel `59XX6W`.

The user simulator is instructed to introduce a new request to inspect upcoming flights after the third agent message. This means the trajectory interleaves a state-changing flight update, two separate cancellations, and an intervening intent shift. The two cancellation actions are distinct target mutations, not retries. Task 7 is technically useful as a later stress case for multiple mutation types and changing user intent, but it is not suitable for the initial controlled single-operation-family comparison without a separately designed prefix and multiple fault placements. **Disposition remains DEFER, not excluded from the benchmark population.**

## 3. Counting and independence

- Task frame size: 50.
- Tasks with reference cancellation actions: 7.
- Reference cancellation actions across those tasks: 11.
- Feasibility-supported task fixtures: 19, 39 and 42.
- Stronger multi-target workflow candidate: 39.
- No task is yet declared confirmatory-eligible.

Do **not** count the 11 reference actions as 11 independent tasks. Do not count Task 39's three cancellations as three independent task units. Repeated seeds are repeated measurements within a task, not new task diversity. Task 19, 39 and 42 share the same operation family and benchmark domain; any aggregate claim must be explicitly limited to this domain/operation family.

## 4. C3 baseline contract

C3 is an independent, operation-contract-aware verification baseline:

- VERIFIED: continue without replaying the completed mutation.
- NOT_VERIFIED: retry at most once only if the operation has a proven race-safe idempotency/atomicity contract and the protocol explicitly permits it; otherwise stop.
- INCONCLUSIVE: do not replay; stop or perform only a pre-registered read-only reconciliation.

The pinned airline `cancel_reservation` operation is non-idempotent and has no race-safe atomic retry contract. Thus C3 and C4 both stop on NOT_VERIFIED and INCONCLUSIVE, and continue only on VERIFIED. The study must not compare RACE against a straw-man blind retry baseline.

## 5. Preliminary cross-domain operation screen

A separate static screen was performed against every pinned domain `tasks.json` file at the same τ-bench commit. This is an operation-family screen, not a census of independently eligible tasks and not proof that any new domain is already supported by the RACE harness.

| Domain | Task records | Observed action surface | Preliminary assessment |
|---|---:|---|---|
| `airline` | 50 in the released `airline_50` frame | `cancel_reservation`, flight updates, bookings | Existing feasibility work; cancellation remains the current controlled family. |
| `retail` | 114 | Returns, exchanges, pending-order cancellation, item/address/payment modifications | **Best next transfer candidate.** The native `RetailTools` operates on a typed `RetailDB` containing orders, statuses, items and payment/refund records. A state oracle can plausibly compare pre/post order and payment state. Must still audit each operation's exact mutation semantics and design matched fault injection. |
| `telecom` | 2,285 | Device/line toggles, data refueling, payments, line resumption, app permissions and device operations | Rich state-changing surface and typed `TelecomDB`, but many generated multi-fault scenarios combine several independent device/line faults. Environment synchronization also couples user surroundings and telecom state. Promising later transfer domain, but not the first expansion. |
| `banking_knowledge` | 97 | Credit-card applications, email changes, referrals, transaction submission, plus dynamic discoverable tools | Potentially consequential mutations, but the action surface relies heavily on `unlock_discoverable_agent_tool` / `call_discoverable_agent_tool` and dynamic user tools. Exact mutation identity, state oracle and fault boundary need a dedicated audit before inclusion. |
| `intake` | 200 | `submit_fields` across all tasks | Structured field capture/submission, not yet shown to be a comparable non-idempotent external side effect. Do not count as a transfer candidate without evidence of a meaningful commit boundary and independent authoritative state. |
| `mock` | 10 | `create_task`, `update_task_status`, handoff | Small synthetic task set. Could support controlled fault mechanics, but weak external-validity value and insufficient diversity by itself. |

### Cross-domain screening decision

Retail is the most defensible next domain to audit in depth. Its typed database model exposes order status, order items and payment/refund transactions, and its environment constructs a fresh `RetailTools` instance over a deep-copied database. This gives a concrete route to independent state adjudication without relying only on agent-produced traces.

### Retail cancellation implementation: source-level finding

The pinned `src/tau2/domains/retail/tools.py` implementation of `cancel_pending_order(order_id, reason)`:
- accepts only an order whose current status is exactly `pending`;
- validates the cancellation reason;
- appends refund entries to the order's payment history;
- immediately increments a gift-card balance for gift-card-funded payments (other payment methods are represented by refund history, with a stated 5–7 business-day processing period);
- changes the order status to `cancelled` and stores the cancellation reason.

A second call after a successful first call is rejected by the status precondition before refund processing. Thus, the native operation already has a state-based duplicate guard. This is not evidence that the whole controller is safe: a response-loss test must still verify the order status, refund history, and relevant gift-card balance independently, and compare C3 and C4 without crediting either for merely observing the tool's error response. The key question is whether RACE improves auditable provenance/reconstruction and safe reconciliation beyond this native guard.

The pinned retail `tasks.json` contains **18 task IDs** with `cancel_pending_order` reference actions, comprising **25 cancellation actions** and **20 distinct order IDs**. The 25 figure counts actions, not tasks. The native database contains all 20 referenced orders, each initially `pending` with one original `payment` transaction. Therefore the static state precondition for cancellation is met for every listed action. This does not yet establish that the full natural-language reference trajectory is reproducible or that each task is independently eligible.

The 18 task IDs split as follows under pinned `split_tasks.json`:
- Train: 13 task IDs.
- Test: 5 task IDs — 32, 38, 55, 74 and 90.

There is **cross-split order overlap**: test Task 32 uses `#W9373487`, which also appears in train Tasks 30 and 31; test Task 55 uses `#W4836353` and `#W7342738`, which also appear in train Task 54. The clean test task/order candidates without train-split order overlap are therefore **Tasks 38, 74 and 90** (three task-level units). Do not treat multiple cancellations within one task as independent units. Task 78 and Task 113 also share `#W5995614` within the train split, illustrating within-split fixture reuse.

Task 30 and Task 31 also reference the same order and cancellation arguments, so they are not distinct order-state fixtures. The apparent test-frame size of five cancellation tasks overstates the number of clean, non-overlapping test fixtures. A train/test split by task ID alone is not sufficient to prevent state-fixture leakage for this operation family.

The retail source-level screen has verified the initial status and payment-history precondition, but has **not** yet established full natural-language trajectory completion, model success, or response-loss harness compatibility.

The first retail audit should focus on one operation family—preferably `cancel_pending_order` or `return_delivered_order_items`—and answer:
1. Is the operation genuinely non-idempotent or otherwise vulnerable to duplicate execution?
2. Does the native tool mutate a single authoritative record or several coupled records?
3. Can committed and uncommitted response-loss worlds be injected at the same boundary for C3 and C4?
4. Can an evaluator inspect authoritative order/payment state without using the controller's journal?
5. Are there enough distinct task IDs with faithful reference trajectories, rather than repeated actions or seeds?

Until those questions are answered, retail is **AUDIT NEXT**, not approved for the experiment. Telecom is **DEFER**, banking knowledge is **DEFER pending dynamic-tool audit**, and intake/mock are **not currently suitable** for the primary transfer comparison.

## 6. Remaining census work

1. Complete a static audit of Task 7's exact state-changing prefix, policy preconditions and target reservations.
2. Re-run or independently verify the extraction of all 50 task IDs against the pinned `airline_50` manifest and `tasks.json`, retaining the machine-readable candidate list and exclusion reasons.
3. Review whether any non-cancellation state-changing operation family can be evaluated with an authoritative native oracle and faithful matched hidden-world fault injection. Do not add a family solely to inflate sample size.
4. Assess task-family dependence and the number of genuinely independent eligible task units.
5. If only Tasks 19, 39 and 42 remain eligible, explicitly scope the study as a bounded single-domain/single-operation-family transfer evaluation. Do not claim broad multi-agent or multi-domain generalization.

## 7. Go / no-go

**GO:** offline static census, deterministic validation and documentation.

**NO-GO:** protocol freeze, Qwen pilot, confirmatory inference, or claims of RACE superiority.

The task census is a sampling-frame description, not proof of power or sufficient sample size. The sample-size plan must follow the final eligibility decision and pre-registered estimand.


### Full reference-trajectory audit: clean retail test fixtures

Pinned full task definitions and database were inspected for the three test tasks without train-split order overlap:

- **Task 38 — not an isolated cancellation trial.** The scenario asks the agent to explore several alternatives for a card-credit shortfall before cancelling a five-item pending order. The reference criteria include user lookup, a calculation, and cancellation. The cancellation order `#W9348897` is initially pending, but this trajectory is not a single-operation cancellation case. The reference calculation expression also does not equal the sum of the listed order item prices; preserve this as a benchmark/reference consistency issue rather than silently correcting it.
- **Task 74 — not an isolated cancellation trial.** The reference criteria include cancellation of `#W3189752` and a separate laptop item modification on `#W5166363`. The cancellation order is initially pending, but the task couples two distinct write operations. It is unsuitable for the narrow single-mutation transfer harness without a separately justified multi-operation protocol.
- **Task 90 — strongest isolated candidate, but conditional.** The reference criteria contain one `cancel_pending_order` action for `#W9284598`. The order is initially pending. Its digital camera is currently 5x; the product catalogue contains an available 10x variant priced at $3,066.23, above the user's $3,000 threshold. The scenario therefore supports the reference cancellation branch (10x is available, but costs more than $3,000). This is a single cancellation mutation, although the natural-language decision requires checking product variants and price before the cancellation.

**Retail transfer conclusion:** Task 90 is one clean, non-overlapping test task for a narrowly scoped feasibility/fault-injection exercise. It is not a sufficient sample for a confirmatory cross-domain claim. Tasks 38 and 74 should not be pooled as equivalent single-cancellation units without expanding the protocol to cover their additional reference actions.

The tool-level duplicate guard remains material: after a successful cancellation, the order status becomes `cancelled`, and a second invocation fails the `status == "pending"` precondition before refund logic. For gift-card-funded orders the first invocation immediately increments gift-card balance; for other methods it appends refund history. Any response-loss adjudication must independently compare order status, cancellation reason, payment-history refund entries, and relevant gift-card balance (where applicable). The tool's rejection on a second call is not itself proof of controller-level assurance, and this benchmark operation may already prevent duplicate state effects natively.


### Retail write-surface suitability check

A source-level scan of the other retail write tools does not reveal a stronger non-idempotent transfer operation in the pinned implementation:

- `modify_pending_order_payment` appends a new payment and refund record and may debit/credit gift-card balances, but requires exactly one existing payment entry. After a successful call, the payment history has three entries, so a second call is rejected before another balance update.
- `modify_pending_order_items` appends a payment/refund entry, may change gift-card balance, changes item variants, and sets status to `pending (item modified)`; a second call fails the pending-status precondition.
- `return_delivered_order_items` changes status to `return requested`; a second call fails the delivered-status precondition.
- `exchange_delivered_order_items` changes status to `exchange requested`; a second call fails the delivered-status precondition.
- `modify_pending_order_address` has no visible one-time guard, but assigning the same address again is a state-idempotent overwrite rather than a repeated financial or external side effect.

This makes retail useful for studying auditability and reconciliation around native guarded operations, but weak as evidence that RACE prevents duplicate non-idempotent effects beyond the benchmark tool's own preconditions. The current retail test population does not justify a confirmatory transfer claim. Do not expand the trial set by treating duplicated task/order fixtures as independent.
