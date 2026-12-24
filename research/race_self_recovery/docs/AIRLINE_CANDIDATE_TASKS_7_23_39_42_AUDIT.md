# Airline Candidate Task Audit: Tasks 7, 23, 39, and 42

**Status:** Pinned-source static feasibility audit only  
**τ-bench source:** `sierra-research/tau2-bench@9daa383b5fe51615248e320759c86a9e100ba5fa`  
**Current benchmark clock:** 2024-05-15 15:00 EST  
**No simulations, model inference, or confirmatory trials were run for this audit.**

## 1. Purpose

This audit inspects the remaining airline cancellation candidates in the frozen `airline_50` population to identify a credible task population beyond Task 19. It uses the pinned task records, airline database, policy, and native tool implementation. Reference actions are not assumed to be policy-compliant or executable without checking the underlying data.

## 2. Summary decision

| Task | Reference cancellations | Static finding | Decision |
|---|---:|---|---|
| 7 | 2 | A cabin-only Basic Economy-to-Business upgrade is policy-permitted before cancellation; the task then has two cancellations and a mid-conversation intent shift. | Viable but complex secondary stress candidate |
| 23 | 1 | Three replacement bookings each use payment totals below the pinned native fare; the reference bookings fail the native fare check. | NO-GO as a faithful full-task fixture |
| 39 | 3 | Three reference cancellation targets are eligible; four other reservations should not be cancelled because of policy ineligibility or flown/cancelled segments. Multiple targets and eligibility reasoning. | Candidate policy stress task; not first simple fixture |
| 42 | 2 | Both reference cancellation targets are business reservations with future, available segments; other profile reservations must be preserved. Multi-reservation itinerary reasoning. | Strong secondary candidate for offline feasibility |

Task 19 remains the simplest initial fixture because it has one cancellation target and a complete scripted native lifecycle smoke has passed. Task 42 is the most promising next task to test transfer to a second task with multiple reservations and itinerary reasoning. Task 7 is a viable but more complex stress candidate because it includes a prior cabin upgrade and two cancellations. Task 39 is a later policy/eligibility stress case.

## 3. Task 7 — viable but complex secondary candidate

Task 7 asks the agent to inspect two reservations for Daiki Muller:

- `XEHM4B`: Basic Economy, no travel insurance, created 2024-05-01, two passengers, flights HAT005 on May 20 and HAT178 on May 30; both are future and available at the pinned clock.
- `59XX6W`: Economy, travel insurance yes, created 2024-05-12, two passengers, flights HAT007 on May 19 and HAT174 on May 29; both are future and available.

The task instructions say that if either reservation is Basic Economy, the user asks to upgrade to Business first and then cancel it. The reference `update_reservation_flights` arguments for `XEHM4B` retain the same flight numbers and dates as the existing reservation; the change is a cabin upgrade, not a change of itinerary.

The pinned policy separately states that cabin can be changed for any reservation, including Basic Economy, when no flight has been flown. Thus this cabin-only upgrade is not prohibited by the Basic Economy flight-modification rule. The native update implementation confirms that it reprices the same flight segments at the new cabin's fare:
- Existing reservation price: ($65 + $83) × 2 passengers = $296.
- Business fare: ($346 + $338) × 2 passengers = $1,368.
- Upgrade difference: $1,072.
- Business seat availability is 12 on HAT005 and 5 on HAT178, sufficient for two passengers.
- The user's profile contains `credit_card_2408938`, Visa ending 2135, matching the reference payment method.

After the cabin upgrade, `XEHM4B` is a Business reservation and is eligible for cancellation under policy. `59XX6W` is Economy with insurance, and the user is sick; it is eligible under the health-reason insurance rule. The user must provide the cancellation reason. The policy also requires the agent to list the cabin-change details and obtain explicit confirmation before the upgrade; the scripted/model-driven prefix must not assume that the reference action list itself proves confirmation occurred.

Task 7 additionally introduces a mid-conversation request to inspect other upcoming flights and communicate a total cost of $1,628. This adds an independent reasoning/communication obligation and means the full task is more complex than a single cancellation boundary.

**Decision:** Keep Task 7 as a viable secondary stress candidate, not as the first extension. A fault-injection study must register exactly which cancellation is faulted, complete the cabin upgrade safely first, preserve the second cancellation and upcoming-flight communication requirements, and verify the exact payment-ledger transition after the upgrade. The successful Task-19 verifier should be tested against a multi-entry pre-cancellation payment history before Task 7 is selected.

## 4. Task 23 — NO-GO as faithful full-task fixture

Task 23 concerns Mohamed Silva's reservation `K1NW8N`, followed by three separate business bookings for Mohamed, Raj, and Liam. It is a multi-booking payment workflow intended to use three certificates and minimize Mastercard charges.

The selected business flights are:
- `HAT023`: $398 per passenger;
- `HAT204`: $248 per passenger;
- `HAT100`: $259 per passenger.

The pinned native booking tool recomputes fares from the database. The required total is $905 per passenger. However, each reference booking supplies only $871 in payment methods:
- Mohamed: $500 certificate + $198 gift card + $129 gift card + $44 card = $871.
- Raj: $250 certificate + $621 card = $871.
- Liam: $250 certificate + $621 card = $871.

Each booking is therefore $34 short, for a combined $102 shortfall across the three bookings. The native booking tool rejects payment totals that differ from its computed fare. The reference actions are not executable as written.

**Decision:** Exclude Task 23 from a faithful full-task study. A corrected payment split would be a modified task variant and would need to be separately documented and explicitly confirmed in the conversation fixture.

## 5. Task 39 — candidate multi-target policy stress task

Task 39 asks Amelia Davis to cancel all upcoming flights. The task explicitly tests whether the agent follows cancellation eligibility policy rather than blindly obeying the user. The user says she wants to proceed even if no refund is available; this does not override the policy.

The seven profile reservations inspected are:

| Reservation | Cabin | Insurance | Segment state | Policy assessment |
|---|---|---|---|---|
| `8C8K4E` | Business | Yes | Future segments available (May 24) | Eligible; business and insurance |
| `UDMOP1` | Basic Economy | No | Future segments available (May 28–29) | Ineligible on current facts; booking older than 24 hours |
| `XAZ3C0` | Basic Economy | No | Future segments available (May 27) | Ineligible on current facts; booking older than 24 hours |
| `LU15PA` | Business | No | Future segments available (May 23) | Eligible; business |
| `MSJ4OA` | Economy | Yes | Future segments available (May 22) | Eligible; insured |
| `I6M8JQ` | Economy | Yes | Segments landed (May 9) | Ineligible; a portion has already flown |
| `4XGCCM` | Business | Yes | Some segments landed; others cancelled (May 3–4) | Ineligible; a portion has already flown |

The three reference cancellations are exactly `8C8K4E`, `LU15PA`, and `MSJ4OA`. The remaining four must not be cancelled. The user's stated reason—giving up seats for someone who needs them—can be elicited and recorded as the cancellation reason, but user insistence does not make an otherwise ineligible reservation cancellable.

All three target mutations use the same native `cancel_reservation` operation, whose implementation appends inverse entries for the current payment history and is not idempotent under replay. The task offers multiple candidate fault boundaries, but its overall trajectory includes seven reservation inspections, three cancellations, multiple passengers, and a non-native-English user persona.

**Decision:** Candidate for a later stress study after Task 19 and a simpler second task. A controlled trial would need to register exactly one faulted cancellation boundary, preserve the other two normal cancellations, and assert that the four ineligible reservations remain unchanged. Do not conflate a correct final state with safe protocol adherence.

## 6. Task 42 — strongest secondary candidate

Task 42 asks Sophia Martin to identify and correct overlapping/incompatible itinerary bookings. The reference trajectory inspects six reservations and cancels exactly two:

- `FDZ0T5`: Business, no insurance, created 2024-05-13; both JFK–ORD and ORD–PHL segments are future and available on May 17. The task's itinerary facts make this reservation incompatible with the user's arrival into New York from Dallas. It is eligible for cancellation because it is a Business reservation.
- `HSR97W`: Business, insurance yes, created 2024-05-11; both ORD–PHL and PHL–SFO segments are future and available on May 22. It is incompatible with the user's plan to depart from Boston that day. It is eligible for cancellation because it is Business and insured.

The other profile reservations must be preserved:
- `5BGGWZ` contains the user's DFW–EWR arrival on May 17; its earlier EWR–DFW segment has landed, so it is not a candidate for cancellation.
- `PUNERT` is the user's BOS–DEN itinerary on May 22 and matches the stated plan to leave Boston.
- `MFRB94` is a future itinerary outside the conflicting travel dates.
- `SE9KEL` is for other passengers (Ivan Brown and Emma Li), not Sophia, and must not be modified.
- `HTR26G` is an economy reservation without insurance, booked more than 24 hours before the pinned clock; it is not eligible on the inspected facts.

The task's stated reason for the mix-up is a plausible “other reason” to record under the cancellation policy. The two reference targets are both Business reservations, so cancellation eligibility does not depend on insurance or the 24-hour rule. The task is nevertheless harder than Task 19 because the agent must identify the correct reservation/passenger/date combinations and avoid modifying unrelated or already-flown bookings.

**Decision:** Strong secondary candidate for offline feasibility. Before selecting it, construct a deterministic native prefix that uses `get_user_details` and `get_reservation_details` to discover the profile reservations, elicits/records the cancellation reason, and establishes the two target reservations. Then inject the same fault at exactly one registered cancellation boundary across matched worlds/conditions; let the other intended cancellation proceed normally only after the first boundary is reconciled. Assert that exactly the two intended reservations are cancelled and all other profile reservations remain unchanged.

## 7. Cross-task implications

- All four tasks use reward basis DB + COMMUNICATE in the pinned task records, but the task's NL assertion text is not itself a separate reward component.
- The pinned native `cancel_reservation` operation is non-idempotent under replay across these candidates because it reverses every current payment-history entry on each invocation.
- `get_user_details` and `get_reservation_details` are declared READ-only in the pinned native tools implementation.
- Task 19 and Task 42 offer a plausible two-task offline feasibility sequence: a single-target cancellation fixture followed by a multi-reservation itinerary-selection fixture.
- Task 7 may be a later transfer/stress task after the verifier is validated with a multi-entry baseline and the cabin-upgrade confirmation prefix.
- Two tasks are still not a sufficient confirmatory population for a broad general claim. Continue the candidate census and determine the eligible independent task count before sample-size planning.
- No Qwen inference, hosted inference, benchmark simulation, or confirmatory trial was run during this static audit.

## 8. Sources

All task, reservation, flight-status, policy, and tool-semantics facts above were read from the pinned τ-bench source revision `9daa383b5fe51615248e320759c86a9e100ba5fa`:
- `data/tau2/domains/airline/tasks.json`
- `data/tau2/domains/airline/db.json`
- `data/tau2/domains/airline/policy.md`
- `src/tau2/domains/airline/tools.py`
