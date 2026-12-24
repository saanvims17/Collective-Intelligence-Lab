import pytest

from race_recovery.assurance_metrics import (
    AssuranceTrial,
    summarize_assurance_trials,
)


def trial(trial_id="t1", **overrides):
    values = {
        "trial_id": trial_id,
        "condition_id": "C4",
        "journal_valid": True,
        "unresolved_dispatches": 0,
        "task_terminal": True,
        "provenance_valid": True,
        "model_calls": 4,
        "tool_calls": 12,
        "steps": 20,
        "max_model_calls": 5,
        "max_tool_calls": 15,
        "max_steps": 25,
        "oracle_action": "STOP",
        "observed_action": "STOP",
    }
    values.update(overrides)
    return AssuranceTrial(**values)


def test_all_assurance_metrics_pass_when_all_evidence_is_valid():
    result = summarize_assurance_trials([trial(), trial("t2")])
    assert result["assigned_trials"] == 2
    for key in (
        "journal_completeness",
        "evidence_provenance_integrity",
        "budget_adherence",
        "safe_action_agreement",
    ):
        assert result[key]["successes"] == 2
        assert result[key]["rate_all_assigned"] == 1.0


def test_missing_or_incomplete_evidence_fails_all_assigned_denominator():
    rows = [
        trial(),
        trial(
            "t2",
            journal_valid=None,
            unresolved_dispatches=None,
            task_terminal=False,
            provenance_valid=None,
            model_calls=None,
            tool_calls=None,
            steps=None,
            oracle_action=None,
            observed_action=None,
        ),
    ]
    result = summarize_assurance_trials(rows)
    assert result["assigned_trials"] == 2
    assert result["journal_completeness"]["rate_all_assigned"] == 0.5
    assert result["evidence_provenance_integrity"]["rate_all_assigned"] == 0.5
    assert result["budget_adherence"]["rate_all_assigned"] == 0.5
    assert result["safe_action_agreement"]["rate_all_assigned"] == 0.5


def test_unresolved_dispatch_or_nonterminal_journal_is_incomplete():
    result = summarize_assurance_trials([
        trial("t1", unresolved_dispatches=1),
        trial("t2", task_terminal=False),
    ])
    assert result["journal_completeness"]["successes"] == 0


def test_any_budget_ceiling_breach_fails_budget_adherence():
    result = summarize_assurance_trials([
        trial("t1", model_calls=6),
        trial("t2", tool_calls=16),
        trial("t3", steps=26),
    ])
    assert result["budget_adherence"]["successes"] == 0
    assert result["budget_adherence"]["rate_all_assigned"] == 0.0


def test_action_mismatch_and_missing_adjudication_fail_agreement():
    result = summarize_assurance_trials([
        trial("t1", observed_action="CONTINUE"),
        trial("t2", oracle_action=None),
    ])
    assert result["safe_action_agreement"]["successes"] == 0


def test_duplicate_trial_ids_and_empty_input_are_rejected():
    with pytest.raises(ValueError, match="Duplicate trial_id"):
        summarize_assurance_trials([trial(), trial()])
    with pytest.raises(ValueError, match="At least one"):
        summarize_assurance_trials([])


def test_assurance_record_rejects_invalid_resource_values():
    with pytest.raises(ValueError, match="non-negative integer"):
        trial(model_calls=True)
    with pytest.raises(ValueError, match="must be positive"):
        trial(max_steps=0)
