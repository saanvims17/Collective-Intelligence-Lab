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
| Observer outcome unknown | INCONCLUSIVE | `test_reconciliation_observer_returns_inconclusive_on_unknown_read_outcome` |
| Baseline snapshot aliases mutable environment state | Baseline remains detached | `test_cancellation_baseline_is_detached_and_bound_to_dispatch` |
| Missing or mismatched dispatch evidence | STOP; do not reuse another dispatch's evidence | Adapter/policy regression tests |

## Current automated validation

- Branch: `research/race-self-recovery`
- Validated commit: `d004f293d0ca395d7aa00bf01688f983e885745f`
- GitHub Actions offline suite: **136 passed**
- Offline validation marker: `OFFLINE_VALIDATION_OK`
- Model calls: 0
- Confirmatory benchmark trials: 0

## Native smoke rerun still required

A previous local run exposed an assertion-ordering defect in
`run_tau2_task19_ambiguous_outcome_smoke.py`: journal record collections were
referenced before assignment. The defect is fixed in the branch, but both
native scripts must be rerun locally against the pinned τ-bench checkout before
their smoke markers are treated as passed:

- `TAU2_TASK19_AMBIGUOUS_OUTCOME_SMOKE_OK`
- `TAU2_TASK19_C3_C4_COMPARISON_SMOKE_OK`

These remain deterministic scripted-fault implementation checks, not Qwen
inference or benchmark results.

## Interpretation and limits

The verifier checks that the observed reservation state matches exactly one
cancellation transition from a detached, dispatch-bound pre-mutation snapshot.
It rejects replayed or divergent payment histories even where the net ledger
balance is zero.

The baseline is not an atomic compare-and-set precondition. Another actor can
still modify the reservation between the read and the mutation dispatch. The
postcondition can detect many resulting divergences and fail closed, but it
cannot eliminate the read-then-write race or make the native mutation
idempotent. A VERIFIED result is scoped to the observed τ-bench reservation
state and its payment-history representation; it is not proof of external
payment-network settlement.

No confirmatory model experiments should begin until the protocol is frozen
and explicitly approved. All planned confirmatory model runs remain constrained
to the verified local Qwen/Ollama setup; do not substitute hosted APIs.
