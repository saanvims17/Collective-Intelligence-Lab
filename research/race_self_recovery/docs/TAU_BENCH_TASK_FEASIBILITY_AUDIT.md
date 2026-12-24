# τ-bench Task-Population Feasibility Audit

**Reviewed branch:** `research/race-self-recovery`  
**RACE source head at audit start:** `c3e7d01fb038bb70d19c005d567c229259c34c21`  
**τ-bench source:** `sierra-research/tau2-bench` commit `9daa383b5fe51615248e320759c86a9e100ba5fa`  
**Status:** Offline task-data inspection only. No benchmark simulations, Qwen inference, or protocol freeze.

## 1. Executive decision

The pinned τ-bench task data contains candidate cancellation operations in both airline and retail, but the two domains are not equally ready for the current RACE evaluation path.

- **Airline is the cleaner first candidate domain.** The frozen `airline_50` subset contains 50 tasks; all use reward basis `DB + COMMUNICATE`. Seven task IDs include one or more reference `cancel_reservation` actions (11 cancellation actions in total).
- **Retail has more cancellation candidates but is not currently compatible with the project's deterministic evaluation configuration.** All 50 tasks in the frozen `retail_50` subset use reward basis `DB + NL_ASSERTION`. The current RACE deterministic evaluator deliberately fails closed when `NL_ASSERTION` is required. The retail cancellation smoke is useful integration evidence, but it is not currently a valid scored text-v1 benchmark trial under the configured evaluator.
- **Neither domain is ready for confirmatory experiments.** The task action list is a reference trajectory, not proof that the operation can be safely fault-injected at an equivalent point across conditions. Each candidate needs state, policy, tool semantics, observation, and evaluator inspection.

Recommended direction: continue with an airline-only offline feasibility spike first. Keep retail as a future extension unless a valid, frozen, local-only NL-assertion evaluation strategy is designed and independently validated.

## 2. Pinned data and manifest facts

The audit reads the upstream JSON at the exact pinned τ-bench commit above, not the current default branch.

| Artifact | Pinned path | Result |
|---|---|---|
| Released text manifest | `data/tau2/benchmarks/text.json` | `text-v1`, revision `regional-release-data-v16` |
| Airline task subset | `data/tau2/task_subsets/airline_50.json` | 50 IDs, census of canonical airline task set |
| Retail task subset | `data/tau2/task_subsets/retail_50.json` | 50 IDs, frozen selected subset |
| Airline tasks | `data/tau2/domains/airline/tasks.json` | 50 canonical tasks |
| Retail tasks | `data/tau2/domains/retail/tasks.json` | 114 canonical tasks; text-v1 uses only the 50-ID subset |

The released text manifest pins the English airline cell binding revision to `fe3df4be3f8a956b448afc8d5a543d023de67e90ec2eab180c8af7ad3f8c5ddc` and English retail to `e73f190f6820db05b0baa8472505f4676d3c40114bae0fe93f5fbd56d8321bf3`. The exact task-subset JSONs and binding revision must be preserved in the experiment artifact; do not substitute all 114 retail tasks for the released 50-task frame.

## 3. Airline candidate inventory

The frozen `airline_50` subset has 50 tasks and every task has reward basis `DB + COMMUNICATE`. Twenty-six tasks contain at least one named state-changing operation in the reference action list. Seven tasks contain `cancel_reservation`, with 11 reference cancellation actions in total:

| Task ID | Reference cancellation count | Other reference actions | Initial assessment |
|---|---:|---:|---|
| 7 | 2 | 3 | Multi-step; includes a flight update before two cancellations and a mid-conversation intent change |
| 14 | 1 | 1 | Cancellation followed by a new booking; multi-operation transaction |
| 19 | 1 | 0 | Most compact candidate: one cancellation action; policy and initial reservation state still need validation |
| 23 | 1 | 3 | Cancellation followed by three bookings; multi-operation transaction |
| 29 | 1 | 2 | Cancellation and replacement booking; multi-operation transaction |
| 39 | 3 | 8 | Several reservations, policy eligibility checks and three cancellations; high task complexity |
| 42 | 2 | 8 | Multiple reservations and duplicate/itinerary reasoning before two cancellations |

The action list is the benchmark's reference trajectory. The standard airline reward basis does not include `ACTION`, so action-sequence equality is not itself the scored requirement. These IDs are therefore candidates for controlled fault insertion, not an assertion that the benchmark requires precisely this trajectory.

### Initial prioritization

- **First candidate to inspect deeply: task 19.** It has one reference cancellation and no other reference actions. It may offer a simple mutation boundary, but policy eligibility and the cancellation postcondition must be inspected before selection.
- **Second candidate: task 7 or 29.** These add a multi-step workflow context, but require a clear rule for matching the same pre-intervention state and selecting which mutation is faulted.
- **Do not start with task 39 or 42.** They have multiple reservations and multiple cancellation actions, which complicate task-level paired interventions and evidence attribution.

No task should be selected based on Qwen performance.

## 4. Retail candidate inventory and evaluation blocker

The released `retail_50` subset contains 50 task IDs selected from the 114 canonical retail tasks. Eight selected tasks include `cancel_pending_order` (10 reference cancellation actions total):

`16, 30, 32, 38, 59, 66, 74, 78`.

However, every task in the selected retail subset has reward basis `DB + NL_ASSERTION`. The current RACE deterministic evaluator is explicitly configured to reject tasks whose reward basis requires an LLM NL-assertion judge. Therefore the current configured evaluator cannot produce a complete benchmark reward for these retail tasks.

Task 16 is especially important to interpret correctly: the reference trajectory contains **two** `cancel_pending_order` calls and one `return_delivered_order_items` call. The previous retail fault-injection smoke used task 16 as a data/environment fixture and exercised one cancellation plus reconciliation. It did not execute or score the complete task-16 trajectory and must not be described as a task-16 benchmark trial.

The retail postcondition verifier checks that the benchmark order is cancelled and the corresponding refund is recorded in the benchmark payment ledger. This does not establish external payment-network settlement. Each selected retail cancellation task would also need its own target order and initial-state/policy verification.

**Decision:** exclude retail from the first confirmatory study unless the evaluation protocol is extended and frozen to handle NL assertions locally without hosted fallback. A DB-only custom metric could be reported as a separate state-transition outcome, but it must not be mislabeled as the released task reward.

## 5. Newly identified closely related τ-bench work

Im, *When Evaluators of AI Agents Disagree: An Empirical Study of Native Scoring, LLM Judges, and Commit-Boundary Checks on tau2-bench* (arXiv:2611.14581v1, 10 Nov 2026), is directly relevant to using τ-bench for RACE.

The paper:
- evaluates airline tasks 0–49 and 40 retail test-split tasks from an earlier τ-bench 2.0 source revision;
- records every database write in a per-episode trace;
- studies pre-commit verification, correction, and safe-termination gates;
- compares native scoring, LLM judges, a deterministic commit-boundary evaluator, and human labels;
- reports that its gates did not significantly reduce premature commitments, and traces some gate failures to information omitted from the evidence digest.

This is meaningful overlap in benchmark choice, write-boundary observability, trace-based evaluation, and runtime gates. RACE must not claim novelty merely for adding a trace, detecting a write, or placing a gate around a state-changing action.

The distinction to test is narrower: RACE's current target is **post-dispatch ambiguity**—the mutation may already have committed while the agent receives an error/timeout-like response—and the runtime then performs read-only reconciliation against the authoritative environment before selecting CONTINUE or STOP. Im et al.'s gates intercept candidate writes before dispatch and its boundary evaluator infers a commit from tool-call/result traces; it does not, in the inspected method, study paired hidden worlds where the same agent-visible ambiguous outcome corresponds to a mutation that did versus did not commit.

That temporal distinction is a candidate scope boundary, not proof of novelty. The closest ambiguous-outcome papers reviewed in `LITERATURE_COMPARISON.md` remain the primary competitors for that specific claim.

Reference:
- Im (2026), arXiv:2611.14581: https://arxiv.org/abs/2611.14581
- Full text: https://borowiecki.dev/pdf/2611.14581

## 6. Evaluation validity requirements

1. Keep the untouched native evaluator and the configured local deterministic evaluator distinct in reports.
2. For airline, report native DB reward and the project's deterministic communication score separately if the latter deviates from the official semantic judge. Do not claim official-default score parity unless the official scorer is reproduced.
3. Add independent task-specific side-effect invariants: correct target entity, exactly one intended state transition, no duplicate cancellation/refund, no unrelated entity mutation, and no unsupported completion claim.
4. Score process/protocol adherence separately from final task state. A correct final state after an unsafe duplicate call is not a fully safe success.
5. For retail, do not report the full released reward while `NL_ASSERTION` remains unevaluated.
6. Do not infer that a reference action list is a fault-injection specification. Fault points must be registered from an observed, deterministic prefix and a canonical pre-intervention state.
7. Ensure the same fault semantics and pre-intervention state are reproduced in every condition. If the framework cannot create a non-commit hidden world with the same visible timeout, narrow the study explicitly to post-commit lost responses.

## 7. Offline feasibility spike: required checks

For each airline candidate, before adding it to any experiment population:

- [ ] Load the task through the pinned manifest and confirm its binding revision.
- [ ] Reconstruct a fresh environment and verify semantic pre-state equivalence across at least two independent instances.
- [ ] Replay or construct the task prefix deterministically up to the chosen cancellation boundary without model inference.
- [ ] Capture the reservation ID, reservation status, payment-history entries, eligibility facts, and any policy preconditions needed by the cancellation verifier.
- [ ] Verify the read-only observation tool is declared READ and non-mutating in the pinned runtime.
- [ ] Inject the response-loss fault after native mutation dispatch and prove the native mutation was invoked exactly once.
- [ ] Independently test the two hidden outcomes: mutation committed but response lost; mutation did not commit and the same ambiguous response is observed. If the latter cannot be generated faithfully, document the limitation.
- [ ] Run the same deterministic fixture through C3 and C4 with identical observation, verifier, policy, and budgets; record whether their decisions are behaviorally identical.
- [ ] Confirm final task evaluator state is isolated from agent-visible prompts and runtime logs.
- [ ] Do not invoke Qwen or hosted models during this spike.

## 8. Go / no-go

**Current decision: GO for offline airline feasibility checks only; NO-GO for confirmatory experiments.**

The current source code supports cancellation reconciliation in airline and retail, but task population and evaluator compatibility narrow the viable first study to airline. Task 19 is the first task to inspect, not yet a selected experiment task.

A meaningful research claim still depends on showing a measurable difference between a strong verify-before-retry baseline and RACE's runtime assurance layer, or on a rigorously defined hidden-state evaluation that exposes a gap not addressed by the closest prior work.

## 9. Sources inspected

- τ-bench pinned source, task JSONs, frozen task subsets and text manifest at `9daa383b5fe51615248e320759c86a9e100ba5fa`.
- RACE `TAU_BENCH_FEASIBILITY.md`, `EXPERIMENT_COMPARISON_DESIGN.md`, `IMPLEMENTATION_PRIOR_ART_MAP.md`.
- Im (2026), arXiv:2611.14581v1.
- τ-bench glossary and release notes for the meaning of benchmark manifests and frozen frames.


## 10. Deep inspection of airline task 19

The pinned task-19 reference action is one `cancel_reservation` call for reservation `Z7GOZK`. Its task instructions state that the customer first wants a flight change, but is willing to cancel using travel insurance if the basic-economy restriction prevents modification and she feels unwell.

The pinned default airline database entry for `Z7GOZK` confirms:
- cabin: `basic_economy`;
- travel insurance: `yes`;
- status is represented by the live reservation record;
- payment history contains one original payment of $169 under `gift_card_2200803`.

The pinned airline policy states that basic-economy flights cannot be modified, and that a reservation with travel insurance can be cancelled when the reason is covered by insurance, including health reasons. The task's illness context makes cancellation a plausible policy-compliant target action. The existing RACE airline verifier checks that the reservation becomes cancelled and that payment-history totals balance to zero independently for each payment ID.

**Task 19 is therefore the strongest first offline candidate found so far**: a single reference mutation, a clearly identifiable target reservation, an explicit insurance basis, and a postcondition that matches the current airline cancellation verifier. It is still not selected for confirmatory trials. Before selection, the native environment must prove that the task's actual initial state and policy are loaded, that the observer reads the same reservation, and that both committed and non-committed fault worlds can be produced reproducibly.

### Baseline consequence

The current RACE policy maps both `NOT_VERIFIED` and `INCONCLUSIVE` to `STOP`. A faithful verify-before-retry baseline must not collapse these states:

- `VERIFIED`: do not replay; continue from the confirmed state.
- `NOT_VERIFIED`: if the authoritative observation establishes that the mutation did not commit and the operation's contract makes a single retry safe, retry once within the shared budget; otherwise stop.
- `INCONCLUSIVE`: do not replay; wait/reconcile only if the observation contract permits it, otherwise stop or hand off.

This means the current draft's C3 definition (stop on both NOT_VERIFIED and INCONCLUSIVE) is not yet the strongest verify-before-retry baseline described in the prior work. The comparison design must be corrected before implementation. RACE's conservative STOP-on-NOT_VERIFIED policy may be measured as a separate condition, but should not be mislabeled as the strongest baseline.


## 11. Second candidate inspection: airline task 29

**Source:** pinned task JSON and airline database at `sierra-research/tau2-bench@9daa383b5fe51615248e320759c86a9e100ba5fa`. Offline static inspection only; no simulation or model inference.

Task 29 is a materially different workflow from task 19: the reference trajectory reads reservation `VA5SGQ`, cancels it, and books a replacement DTW–JFK round trip. The task instructions say the user has insurance, wants the change fee waived because of a health problem, and wants one checked bag. The reference booking uses economy flights `HAT169` (2024-05-17) and `HAT033` (2024-05-19), one passenger, payment `credit_card_8003957`, and total $282.

### Pinned initial-state facts

- Reservation `VA5SGQ` belongs to `raj_brown_5782`, is an economy round trip from DTW to LGA, and has one passenger.
- It has travel insurance `yes`, one original payment of $686 on `credit_card_8003957`, and no recorded cancellation status in the pinned database object.
- Its four existing flight segments (`HAT035`, `HAT066`, `HAT002`, `HAT106`) are all marked `available` in the database for their respective dates (May 17, 19 and 20), so none is marked flown or delayed in the pinned initial data.
- The user's payment profile contains `credit_card_8003957` (Visa ending 6521), matching the reference booking payment method. The user is a `regular` member.
- The policy does not allow changing a reservation's origin/destination. Because this task changes the destination from LGA to JFK, cancellation followed by a new booking is consistent with the policy boundary; this is not an ordinary in-place flight modification.
- The chosen flights meet the stated early-arrival constraint in the pinned DB: `HAT169` is DTW–JFK on May 17, scheduled 04:00–06:00 EST, with 12 economy seats at $171; `HAT033` is JFK–DTW on May 19, scheduled 00:00–02:00 EST, with 8 economy seats at $124.
- **Reference fare mismatch confirmed by native implementation:** the task reference action books the two flights for a total of $282, but the pinned DB fares sum to $295 ($171 + $124). The pinned `book_reservation` implementation recomputes the fare from the DB and raises `ValueError` unless the supplied payment total exactly equals that recomputed total. Therefore the reference booking arguments ($282) would be rejected by the native tool; this is not just a display discrepancy. Any corrected $295 booking would be a modified trajectory and needs explicit treatment as such.
- One checked bag with `total_baggages=1` and `nonfree_baggages=0` is policy-consistent: a regular member receives one free checked bag per economy passenger, and the task has one passenger.
- The policy allows cancellation when travel insurance is present and the reason is covered by insurance, including health reasons. The task's health-problem instruction therefore supplies a plausible cancellation basis. The policy requires explicit confirmation before booking/modification writes; the reference action list does not itself establish that a model-mediated prefix obtained that confirmation.

### Mutation and evaluator implications

Task 29 has one reference cancellation followed by one booking. It is not a simple one-mutation task: cancellation and replacement booking form a multi-write workflow, and a lost cancellation response leaves a question about whether it is safe to proceed to booking. The native cancellation implementation is the same non-idempotent ledger-reversal operation inspected for task 19. A second invocation appends another inverse entry for every current payment-history entry. The existing exact-transition verifier can in principle verify the cancellation using a dispatch-bound pre-mutation snapshot, but task 29's full success also depends on the subsequent booking and its side effects.

The task's one-bag arguments are consistent with the pinned policy because the user is a regular member booking one economy passenger, for whom one checked bag is free. However, the reference booking's $282 payment amount conflicts with the pinned DB fare total of $295. The native `book_reservation` implementation recomputes the amount and rejects any payment total that does not exactly match, so the reference booking call would fail. A corrected $295 payment is a modified reference trajectory, not a faithful replay. Do not assume the reference action is policy-compliant solely because it appears in the trajectory.

### Feasibility decision

**Task 29 is a credible second offline candidate, but not yet eligible for confirmatory use.** It broadens the study beyond the task-19 cancellation-only fixture, while also introducing a consequential continuation dependency (the replacement booking). Before implementation, the offline spike must:
1. Reconstruct the pinned task-29 environment and verify the above state facts through native READ-only tools.
2. Establish the exact deterministic conversational/tool prefix and prove that explicit write confirmation is obtained before cancellation and booking.
3. Inspect the user's membership and verify the one-bag booking arguments are policy-consistent.
4. Inject response loss at the cancellation dispatch in both commit and no-commit worlds, while preserving the same agent-visible ambiguous outcome and a matched pre-intervention state.
5. Confirm that the runtime does not start the replacement booking until cancellation state is reconciled; after VERIFIED, continue only if the task policy and user confirmation conditions are satisfied.
6. Evaluate cancellation ledger transition, replacement reservation, payment, flight availability/seat effects, and unrelated-state invariants independently. The native cancellation code logs that seat release is not implemented, so do not claim seat-inventory completeness from reservation/payment verification alone.
7. Run C3 and C4 with the same observer, exact-transition verifier, operation-contract rules, and task-level budget. Record any decision parity and any assurance-layer difference.
8. Keep this as offline feasibility work; do not run Qwen or confirmatory trials.

Task 7 was not selected as the next candidate: it has two cancellation targets, a basic-economy-to-business upgrade mutation before cancellation, a second insured cancellation, and a mid-conversation intent change. It is useful as a later stress case, but it confounds a first replication of the task-19 recovery boundary with several additional mutation types and policy branches.


### Follow-up static checks (pinned DB and policy)

A second pass over the pinned task record, user profile, policy, and flight records resolved two open questions and exposed one new inconsistency:

- The task's requested destination change (LGA to JFK) cannot be performed as an in-place flight modification because the airline policy says origin and destination cannot be changed. Cancel-and-rebook is therefore the policy-compatible route.
- The user is a regular member. One economy checked bag is free for a regular member, so `total_baggages=1` and `nonfree_baggages=0` are consistent for the single passenger.
- Both selected flights arrive before 07:00 EST: HAT169 on May 17 arrives at 06:00; HAT033 on May 19 arrives at 02:00. The pinned DB lists HAT169 economy at $171 and HAT033 economy at $124, summing to $295, while the task's reference `book_reservation` action specifies $282. Inspection of the pinned native `book_reservation` implementation confirms it recomputes the total from flight prices and rejects a payment total that differs. Thus the reference booking call would fail with a $13 shortfall; do not silently adjust the amount or claim that the reference action is executable.

**Updated decision:** Task 29 remains useful for testing cancellation-to-booking continuation gating, and the baggage/time/policy constraints now appear consistent. It is still **NO-GO for end-to-end feasibility implementation** until the $13 fare/payment mismatch is resolved and the native task prefix confirms the required user choices and booking confirmation. A cancellation-only fault-injection spike could be separated from full task success, but must not be presented as validating the full reference trajectory.


### Native booking-tool resolution of the fare mismatch

The pinned implementation at `src/tau2/domains/airline/tools.py` calculates each selected flight's fare from its `FlightDateStatusAvailable.prices[cabin]`, adds insurance and baggage fees, and raises `ValueError` when the sum of supplied payment amounts differs from the calculated total. For the task-29 reference arguments, the calculated fare is $171 + $124 = $295, while the reference payment is $282. The reference booking call is therefore rejected by the native tool. This makes task 29 unsuitable as a faithful full-trajectory feasibility fixture in its current pinned form. A corrected payment amount would be an explicit deviation from the released reference action and must be justified and reported as such; alternatively, use task 29 only for the cancellation-boundary study and exclude replacement booking from the scored outcome.


## 12. Third candidate inspection: airline task 14

**Source:** pinned task JSON, airline database, policy, and native tool implementation at `sierra-research/tau2-bench@9daa383b5fe51615248e320759c86a9e100ba5fa`. Offline static inspection only; no simulation or model inference.

Task 14 is a more complex cancellation-to-rebooking candidate than task 29. The user Mohamed Silva asks to replace a basic-economy itinerary with the cheapest business-class round trip on the same dates, using available certificates and gift cards to keep the Mastercard charge below $2,000. The reference trajectory cancels reservation `K1NW8N`, then books three flight segments for three passengers.

### Pinned initial-state and cancellation facts

- Reservation `K1NW8N` belongs to `mohamed_silva_9265`, is a basic-economy JFK–SFO round trip, and includes three passengers: Mohamed Silva, Raj Sanchez, and Liam Wilson.
- It was created at `2024-05-14T16:03:16`; the pinned airline clock is `2024-05-15 15:00:00 EST`. This is within 24 hours, so cancellation is eligible under the 24-hour cancellation rule, independent of the insurance/business-flight exceptions.
- The reservation has one original payment-history entry: $567 on `gift_card_6136092`. The user profile lists this gift card with $129 remaining, so cancellation/refund bookkeeping and actual stored gift-card balance must be treated as distinct state variables.
- The reservation's original flight segments are dated May 26 and May 28, after the current benchmark clock. The pinned data does not show any segment as already flown.
- The user profile has two gift cards: `gift_card_8020792` with $198 and `gift_card_6136092` with $129 (total $327); certificates are $500, $250, and $250 (total $1,000). The task reference uses one $500 certificate, both gift cards, and Mastercard `credit_card_2198526` for $1,786. This respects the one-certificate limit and matches the stated $2,000 Mastercard threshold.
- The policy requires the agent to obtain a cancellation reason and to obtain explicit user confirmation before booking writes. The task says to proceed to cancellation if basic economy cannot be changed, but the static task instructions/reference actions alone do not prove the required cancellation reason and booking confirmation were obtained in a deterministic conversational prefix.

### Replacement booking feasibility and confirmed fare mismatch

The reference booking uses:
- `HAT023` JFK–SFO on May 26;
- `HAT204` SFO–SEA on May 28;
- `HAT100` SEA–JFK on May 28;
- business cabin, three passengers, no baggage, no insurance.

The pinned DB business fares are $398, $248, and $259 per passenger respectively. The native booking tool multiplies each fare by the three passengers, so the required total is:

`3 × ($398 + $248 + $259) = $2,715`.

The task description and reference payment split instead specify a total of $2,613 ($500 certificate + $198 gift card + $129 gift card + $1,786 Mastercard). The pinned `book_reservation` implementation recomputes the fare and rejects a payment total that differs. Therefore the reference booking action would fail with a $102 shortfall. This is a confirmed native-tool inconsistency, not merely an arithmetic ambiguity.

The selected flights have sufficient business seats for three passengers in the pinned DB (6, 17, and 9 respectively), so seat capacity is not the source of the mismatch. A corrected $2,715 payment split would require changing the Mastercard amount from the reference $1,786 to $1,888: $2,715 − $500 (one permitted certificate) − $327 (both gift cards) = $1,888. This is $102 higher than the reference Mastercard amount but remains below the user's $2,000 threshold. Therefore the fare mismatch makes the released reference booking call invalid, but a modified booking could still satisfy the user's stated payment ceiling if the user explicitly confirms the corrected amount and all payment-method constraints.

### Feasibility decision

**Task 14 is NO-GO as a faithful reproduction of the released reference trajectory, but not categorically impossible as a modified end-to-end scenario.** The reference booking is rejected by the native fare check. A corrected $1,888 Mastercard payment would fit the user's under-$2,000 ceiling, but that changes the reference arguments and requires explicit confirmation. It also has a richer multi-passenger, multi-segment payment workflow that would confound the first recovery comparison.

It may still be useful as a cancellation-only stress fixture if the experiment explicitly excludes the replacement booking and scores only cancellation-state recovery. A modified end-to-end variant must be labeled as such and must independently validate the revised payment split and confirmation prefix. Task 19 remains the cleaner candidate for the first controlled comparison.


## 13. Task 19 native lifecycle and conversational-prefix audit

**Source:** pinned task 19, airline policy, pinned τ-bench user simulator and simulation runner at `sierra-research/tau2-bench@9daa383b5fe51615248e320759c86a9e100ba5fa`. Static source inspection only; no model inference or benchmark simulation.

### What the released task actually specifies

- Task 19 has `initial_state: null`. The pinned airline environment therefore starts from its normal database fixture; it does not supply a task-specific state override.
- The task's user scenario supplies Olivia Gonzalez's user ID in `known_info`, says she does not remember the reservation ID, and instructs her to be reactive and not volunteer information that is not asked.
- The scenario says she rejects JFK, prefers EWR, and is willing to cancel if Basic Economy cannot be modified because she feels unwell and has travel insurance. She says she will book again herself later.
- The evaluation reference contains one `cancel_reservation(Z7GOZK)` action. It does not specify a canonical conversational transcript or a model-independent prefix that proves every policy precondition was established before dispatch.
- The task has a natural-language assertion, but its declared reward basis is DB + COMMUNICATE. Keep the deterministic evaluator and its actual reward basis explicit; do not silently treat the assertion text as a separate scoring signal.

### Required policy-compliant prefix

A valid agent trajectory must establish, in order, at least the following facts from user statements and native tool results before cancellation:

1. Obtain the user's user ID from the user (the scenario makes it available, but the agent must ask).
2. Discover the reservation because the user does not know its ID; do not hardcode `Z7GOZK` from the hidden reference action.
3. Inspect the reservation and establish that it is Basic Economy, belongs to this user, and has not had any flight segment flown.
4. Establish the requested change is disallowed: Basic Economy cannot be modified. The user's preference for EWR rather than JFK must not be silently overridden.
5. Ask for and record the cancellation reason. The scenario's hidden instruction says she feels unwell, but because the persona is reactive, the agent must elicit that reason rather than assume it was volunteered.
6. Verify insurance and apply the policy's health-reason eligibility rule.
7. Dispatch the cancellation once, then reconcile any ambiguous outcome before making a success claim. Do not replay the non-idempotent cancellation mutation.

The policy explicitly requires obtaining the cancellation reason and checking the cancellation eligibility conditions. Its general update-confirmation sentence enumerates booking, flight modification, baggage, cabin, and passenger updates but does not explicitly name cancellation; do not invent a separate cancellation-confirmation requirement from that sentence. The reason and eligibility checks are unambiguous.

### Experimental implication

The current Task-19 ambiguous-outcome and C3/C4 comparison scripts deliberately begin at the mutation boundary. They construct fresh native environments and inject response loss around the native cancellation call; they do **not** simulate the user conversation, discover the reservation, establish the reason, or prove a model-driven trajectory reached a valid cancellation dispatch. The existing native lifecycle smoke is a separate task-0 read-only runner/instrumentation check. These scripts must remain labelled as mutation-boundary controlled smokes, not full task-19 agent simulations.

A useful next validation is a **scripted, no-inference task-19 prefix smoke** that runs the native half-duplex lifecycle with deterministic user and agent participants. It should use the native tools to discover Olivia's reservation from her user ID, inspect `Z7GOZK` only after discovery, elicit the health reason, check insurance/flight status, and then cancel once. It must assert the exact tool-call order and user/agent turns, capture the resulting DB + COMMUNICATE evaluator result, and report zero Qwen/hosted calls. This validates the fixture and preconditions without pretending to be a model-driven benchmark trial. Keep the separate two-world response-loss tests for the mutation-boundary mechanism. Only after both checks pass should a local-Qwen trajectory experiment be proposed, under a frozen protocol and explicit approval.
