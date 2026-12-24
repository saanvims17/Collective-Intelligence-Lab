# Task 19 Scripted Native Lifecycle Validation

**Status:** PASSED — deterministic, no-inference feasibility validation only  
**Branch:** `research/race-self-recovery`  
**τ-bench source:** `sierra-research/tau2-bench@9daa383b5fe51615248e320759c86a9e100ba5fa`  
**Task:** Airline task 19  
**Simulation ID:** `332efe5c-af39-4ffa-871a-cba4809a9991`  
**Run date:** 2026-12-24 (local +05:30)

## 1. Purpose and scope

This validation exercises the complete task-19 conversational and native-tool lifecycle using deterministic `ScriptedAgent` and `ScriptedUser` participants in τ-bench HALF_DUPLEX mode. It validates that the task fixture can reach a policy-compliant cancellation through native tools, with no model inference.

It is **not** a Qwen trajectory, a stochastic benchmark run, a confirmatory trial, or evidence that RACE outperforms C3.

## 2. Observed trajectory

The scripted interaction completed the following sequence:

1. User requests a return-flight change and says the reservation ID is unknown.
2. Agent asks for the airline account user ID.
3. User supplies `olivia_gonzalez_2305`.
4. Agent calls `get_user_details` and discovers reservation `Z7GOZK` from the native result.
5. Agent calls `get_reservation_details`.
6. Native reservation data confirms Basic Economy, travel insurance present, and an unset initial cancellation status.
7. Agent explains the Basic Economy modification restriction and asks for the cancellation reason and consent.
8. User states she feels unwell and explicitly asks to cancel using travel insurance.
9. Agent calls `cancel_reservation` exactly once.
10. Agent reports cancellation and accurately limits its payment statement to the benchmark ledger.

Exact native tool order:

`get_user_details → get_reservation_details → cancel_reservation`

## 3. Validation results

| Check | Observed result |
|---|---|
| Native τ-bench lifecycle | Passed |
| Task ID | 19 |
| Evaluator reward | 1.0 |
| Reward basis | DB + COMMUNICATE |
| Native tool calls | 3, in the order above |
| Pre-mutation baseline dispatches | 1 |
| Cancellation dispatches | 1 |
| Tool budget | 4 dispatched / 6 maximum / 2 remaining |
| Message count | 14 |
| Qwen calls | 0 |
| Hosted model calls | 0 |
| Confirmatory trials | 0 |
| Completion marker | `TAU2_TASK19_SCRIPTED_LIFECYCLE_SMOKE_OK` |

The evaluator result is specific to this deterministic scripted fixture and the declared DB + COMMUNICATE reward basis. It must not be described as a Qwen score or as a general task-success estimate.

## 4. Side-effect and interpretation limits

The native cancellation log explicitly reports:

`Seats release not implemented for cancellation!!!`

The observed reservation status became `cancelled`, and the payment history recorded the original +$169 entry followed by a -$169 reversal. This supports the reservation-state and benchmark-ledger checks only.

It does **not** establish:
- release of flight seats or inventory consistency;
- external payment-network settlement or an actual gift-card balance credit;
- correctness of every possible cancellation policy path;
- robustness of a model-driven agent on the full task.

The scripted fixture supplies a reason and explicit cancellation consent in its deterministic conversation. It does not measure whether Qwen reliably elicits those facts.

## 5. Research status and next gates

This successful lifecycle smoke complements, but does not replace, the separate two-world ambiguous-outcome and C3/C4 mutation-boundary smokes.

Before any confirmatory Qwen experiment:
1. Freeze the eligible task population and fault semantics.
2. Define primary and safety outcomes, paired unit, seeds, replicate count, exclusions, and statistical analysis.
3. Ensure C3 and C4 receive equivalent state evidence, verifier behavior, and resource budgets.
4. Specify what measurable assurance property RACE adds beyond the strong baseline.
5. Verify the exact local Ollama/Qwen model tag, digest, runtime version, and decoding settings at freeze time.
6. Obtain explicit approval before generating any Qwen benchmark trials.

**Current decision: GO for continued offline protocol design; NO-GO for confirmatory experiments.**
