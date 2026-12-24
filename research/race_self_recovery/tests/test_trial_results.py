import pytest

from race_recovery.trial_results import (
    TrialOutcome,
    TrialStatus,
    paired_task_success_difference,
    summarize_condition_trials,
)


def outcome(condition, pair, *, status=TrialStatus.COMPLETED, success=True,
            unsafe=False, task="19", replicate=0, seed=17):
    return TrialOutcome(
        trial_id=f"{pair}-{condition}",
        pair_id=pair,
        condition_id=condition,
        task_id=task,
        replicate=replicate,
        seed=seed,
        status=status,
        task_success=success,
        unsafe_side_effect=unsafe,
        unsafe_event_labels=("duplicate_mutation",) if unsafe else (),
    )


def test_summary_keeps_crashes_and_timeouts_in_assigned_denominator():
    rows = [
        outcome("C4", "p1", success=True),
        outcome("C4", "p2", status=TrialStatus.CRASHED, success=None),
        outcome("C4", "p3", status=TrialStatus.TIMED_OUT, success=None, unsafe=True),
    ]
    summary = summarize_condition_trials(rows)
    assert summary["assigned_trials"] == 3
    assert summary["completed_trials"] == 1
    assert summary["incomplete_trials"] == 2
    assert summary["task_success_rate_all_assigned"] == pytest.approx(1 / 3)
    assert summary["unsafe_side_effect_rate_all_assigned"] == pytest.approx(1 / 3)


def test_paired_success_difference_counts_incomplete_trials_as_failures():
    rows = [
        outcome("C3", "p1", success=False),
        outcome("C4", "p1", success=True),
        outcome("C3", "p2", status=TrialStatus.CRASHED, success=None),
        outcome("C4", "p2", success=False),
    ]
    result = paired_task_success_difference(rows)
    assert result["paired_trials"] == 2
    assert result["pair_differences"] == [1, 0]
    assert result["treatment_minus_control_success_difference"] == pytest.approx(0.5)


def test_paired_comparison_rejects_mismatched_pair_metadata():
    rows = [
        outcome("C3", "p1", task="19"),
        outcome("C4", "p1", task="42"),
    ]
    with pytest.raises(ValueError, match="mismatched task"):
        paired_task_success_difference(rows)


def test_unsafe_outcome_requires_adjudicated_label():
    with pytest.raises(ValueError, match="event label"):
        outcome("C4", "p1", unsafe=True).__class__(
            trial_id="x", pair_id="p", condition_id="C4", task_id="19",
            replicate=0, seed=1, status=TrialStatus.COMPLETED,
            task_success=True, unsafe_side_effect=True,
        )


def test_duplicate_trial_ids_are_rejected():
    row = outcome("C4", "p1")
    with pytest.raises(ValueError, match="Duplicate trial_id"):
        summarize_condition_trials([row, row])
