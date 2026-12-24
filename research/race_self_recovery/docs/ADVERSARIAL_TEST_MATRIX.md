# RACE Adversarial Test Matrix

## Purpose

This matrix records implementation-level adversarial checks for the task-19
cancellation reconciliation path. These checks validate fail-closed behavior
and evidence handling; they are not confirmatory benchmark trials and do not
establish task-success superiority over the C3 verify-before-retry baseline.

## Covered offline cases

| Threat / condition | Expected behavior | Test coverage |
|---|---|---|
| Missing pre-mutation baseline | INCONCLUSIVE; never claim cancellation verified | `test_cancel_reservation_fails_closed_without_pre_mutation_baseline` |
| Baseline omits status | INCONCLUSIVE | `test_cancel_reservation_rejects_baseline_without_status_as_inconclusive` |
| Baseline already says cancelled | NOT_VERIFIED; it cannot establish a new transition | `test_cancel_reservation_rejects_already_cancelled_baseline`; `test_baseline_capture_rejects_already_cancelled_reservation` |
| Malformed or non-positive original payment | INCONCLUSIVE | `test_cancel_reservation_rejects_non_positive_baseline_payment` |
| Replayed cancellation with a balanced net ledger | NOT_VERIFIED; exact single-transition history is required | `test_cancel_reservation_rejects_replayed_mutation_even_when_ledger_balances` |
| Concurrent/additional payment-history entry | NOT_VERIFIED | `test_cancel_reservation_rejects_concurrent_payment_history_change` |
| Wrong reservation identity | NOT_VERIFIED | `test_cancel_reservation_rejects_wrong_reservation_id` |
| Read-only observer semantics unavailable | Block before observer call | `test_baseline_capture_blocks_when_read_only_semantics_are_not_confirmed` |
| Baseline tool-call budget exhausted | Block before observer call | `test_baseline_capture_budget_exhaustion_blocks_before_read` |
| Baseline consumes final available call | Block mutation before dispatch | `test_cancel_mutation_is_blocked_when_baseline_consumes_remaining_budget` |
| Baseline supplied without dispatch identity | Reject before post-observation | `test_reconciliation_rejects_baseline_without_dispatch_identity_before_read` |
| Baseline snapshot modified after capture | Reject digest mismatch before post-observation | `test_reconciliation_rejects_mutated_baseline_snapshot_before_read` |
| Duplicate/conflicting records for one dispatch | STOP rather than trust last record | `test_duplicate_dispatch_reconciliation_records_fail_closed` |
| Missing or unrecognized verification status in matching record | STOP; malformed evidence cannot authorize continuation | `test_malformed_dispatch_reconciliation_evidence_fails_closed` |
| Observer outcome unknown | INCONCLUSIVE | `test_reconciliation_observer_returns_inconclusive_on_unknown_read_outcome` |
| Baseline snapshot aliases mutable environment state | Baseline remains detached | `test_cancellation_baseline_is_detached_and_bound_to_dispatch` |
| Missing or mismatched dispatch evidence | STOP; do not reuse another dispatch's evidence | Adapter/policy regression tests |
| Missing status or unknown status in matching dispatch record | STOP; malformed evidence cannot authorize continuation | `test_malformed_dispatch_reconciliation_evidence_fails_closed` |

## Current automated validation

- Branch: `research/race-self-recovery`
- Latest local validation commit: `b4c0535cbffb9fef968779693a906880eac4284f`
- Offline suite: **143 passed** (user-reported local run, 2026-12-24)
- Offline validation marker: `OFFLINE_VALIDATION_OK`
- Offline validator explicitly asserts that a tool-execution timeout without dispatch-matched reconciliation evidence yields `STOP` (not generic `REASSIGN / CONTINUE`).
- Model calls: 0
- Confirmatory benchmark trials: 0

GitHub Actions run `51537424257` completed successfully for the lifecycle-smoke implementation commit. The 143-test count above is the subsequent local run reported by the user; it is not being attributed to that earlier CI run.

## Native smoke validation

The user reran the complete Task-19 scripted native lifecycle against the pinned
τ-bench checkout and reported:

- `TAU2_TASK19_SCRIPTED_LIFECYCLE_SMOKE_OK`
- `evaluator_reward: 1.0` on reward basis `DB + COMMUNICATE`
- native tool order: `get_user_details`, `get_reservation_details`,
  `cancel_reservation`
- exactly one cancellation dispatch and one pre-mutation baseline dispatch
- tool budget: 4 dispatched calls / 6 maximum / 2 remaining
- zero Qwen calls, zero hosted model calls, and zero confirmatory trials

The separate mutation-boundary scripts previously produced:

- `TAU2_TASK19_AMBIGUOUS_OUTCOME_SMOKE_OK`
- `TAU2_TASK19_C3_C4_COMPARISON_SMOKE_OK`

All of these are deterministic scripted implementation/feasibility checks.
They are not Qwen inference, stochastic agent evaluations, or confirmatory
benchmark trials. The full lifecycle smoke validates a scripted policy-compliant
prefix; it does not establish that a model-driven agent will elicit the same
facts or reach the cancellation boundary reliably.

Detailed lifecycle evidence and limitations are recorded in
`TASK19_SCRIPTED_LIFECYCLE_VALIDATION.md`.

## Interpretation and limits

The verifier checks that the observed reservation state matches exactly one
cancellation transition from a detached, dispatch-bound pre-mutation snapshot.
The snapshot's canonical SHA-256 digest is rechecked before the post-outcome
read, so accidental or adversarial mutation of the in-memory baseline is
rejected rather than silently changing the evidence used for verification.
It rejects replayed or divergent payment histories even where the net ledger
balance is zero.

The baseline is not an atomic compare-and-set precondition. Another actor can
still modify the reservation between the read and the mutation dispatch. The
postcondition can detect many resulting divergences and fail closed, but it
cannot eliminate the read-then-write race or make the native mutation
idempotent. A VERIFIED result is scoped to the observed τ-bench reservation
state and its payment-history representation; it is not proof of external
payment-network settlement.

The native τ-bench cancellation log also states that seat release is not
implemented. The lifecycle smoke therefore does not establish seat-inventory
release or completeness of all cancellation side effects.

No confirmatory model experiments should begin until the protocol is frozen
and explicitly approved. All planned confirmatory model runs remain constrained
to the verified local Qwen/Ollama setup; do not substitute hosted APIs.
