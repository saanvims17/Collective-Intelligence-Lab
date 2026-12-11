"""Tests for conservative M6.6 primary-likelihood eligibility."""
from datetime import datetime, timezone

from race.v2.primary_likelihood import assess_primary_likelihood_eligibility
from race.v2.trace_schema import (
    ArtifactObservation,
    ContextObservationMode,
    EpisodeMetadata,
    IntegrityLabelSource,
    MissingnessMechanism,
    OperationalTrace,
    RecoveryActionRecord,
)
from race.v2.transition_engine import RecoveryAction


def _trace(*artifacts):
    return OperationalTrace(
        metadata=EpisodeMetadata(
            episode_id="e1",
            group_id="g1",
            timestamp=datetime(2026, 12, 10, tzinfo=timezone.utc),
            graph_id="A_to_B_to_C",
            graph_version="1",
            observation_schema_version="1.0",
            policy_version="policy-v1",
            missingness_config_id="none",
        ),
        telemetry={},
        telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=tuple(artifacts),
        action_policy=RecoveryActionRecord(
            policy_id="policy-v1",
            assignment_probabilities_recorded=True,
        ),
    )


def _artifact(artifact_id, **changes):
    values = dict(
        artifact_id=artifact_id,
        initial_verification=True,
        verification_source=IntegrityLabelSource.STANDARD_VERIFIER,
        action=RecoveryAction.PRESERVE,
        action_assigned=True,
        action_assignment_probability=0.5,
    )
    values.update(changes)
    return ArtifactObservation(**values)


def _complete_recompute(artifact_id, **changes):
    values = dict(
        action=RecoveryAction.RECOMPUTE,
        eligible=True,
        attempted=True,
        completed=True,
        recompute_outcome=True,
        outcome_observed=True,
    )
    values.update(changes)
    return _artifact(artifact_id, **values)


def test_preserve_only_episode_is_primary_eligible():
    result = assess_primary_likelihood_eligibility(
        _trace(_artifact("A"), _artifact("B"), _artifact("C"))
    )
    assert result.eligible
    assert result.exclusion_reasons == ()
    assert result.artifact_exclusion_reasons == ()


def test_unassigned_action_is_excluded_not_coerced_to_preserve():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _artifact("A", action=None, action_assigned=False,
                      action_assignment_probability=None),
            _artifact("B"),
            _artifact("C"),
        )
    )
    assert not result.eligible
    assert result.exclusion_reasons == ("UNASSIGNED_ACTION",)
    assert result.artifact_exclusion_reasons == (("A", "UNASSIGNED_ACTION"),)


def test_attempted_but_incomplete_is_excluded_as_interruption():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _artifact("A", action=RecoveryAction.RECOMPUTE, eligible=True,
                      attempted=True, completed=False),
            _artifact("B"),
            _artifact("C"),
        )
    )
    assert "ATTEMPTED_INCOMPLETE" in result.exclusion_reasons


def test_unknown_missingness_is_excluded_not_mapped_to_mcar():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _complete_recompute(
                "A", completed=True, outcome_observed=False,
                recompute_outcome=None,
                missingness_mechanism=MissingnessMechanism.UNKNOWN,
            ),
            _artifact("B"),
            _artifact("C"),
        ),
        configured_missingness_mechanisms=(
            MissingnessMechanism.NONE,
            MissingnessMechanism.MCAR,
        ),
    )
    assert result.exclusion_reasons == ("UNKNOWN_OUTCOME_MISSINGNESS",)


def test_configured_missingness_mechanism_can_enter_primary_support():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _complete_recompute(
                "A", outcome_observed=False, recompute_outcome=None,
                missingness_mechanism=MissingnessMechanism.MCAR,
            ),
            _artifact("B"),
            _artifact("C"),
        ),
        configured_missingness_mechanisms=(
            MissingnessMechanism.NONE,
            MissingnessMechanism.MCAR,
        ),
    )
    assert result.eligible


def test_missingness_model_must_be_declared_to_assessment():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _complete_recompute(
                "A", outcome_observed=False, recompute_outcome=None,
                missingness_mechanism=MissingnessMechanism.MCAR,
            ),
            _artifact("B"),
            _artifact("C"),
        )
    )
    assert result.exclusion_reasons == ("MISSINGNESS_MODEL_NOT_CONFIGURED",)


def test_gold_audit_support_flag_only_overrides_eligibility_gate():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _artifact("A", gold_label=True, gold_audit_selected=True,
                      gold_audit_protocol_id="audit-v1"),
            _artifact("B"),
            _artifact("C"),
        ),
        gold_audit_selection_supported=True,
    )
    assert result.eligible is True
    assert result.exclusion_reasons == ()


def test_gold_audit_requires_explicitly_supported_selection_design():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _artifact("A", gold_label=True, gold_audit_selected=True,
                      gold_audit_protocol_id="audit-v1"),
            _artifact("B"),
            _artifact("C"),
        )
    )
    assert result.exclusion_reasons == (
        "GOLD_AUDIT_SELECTION_DESIGN_UNSUPPORTED",
    )


def test_required_artifact_set_mismatch_is_excluded():
    result = assess_primary_likelihood_eligibility(
        _trace(_artifact("A"), _artifact("B"))
    )
    assert result.exclusion_reasons == ("REQUIRED_ARTIFACT_SET_MISMATCH",)


def test_multiple_exclusions_are_deterministic_and_artifact_attributed():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _artifact("A", action=None, action_assigned=False,
                      action_assignment_probability=None),
            _artifact("B", action=RecoveryAction.RECOMPUTE, eligible=True,
                      attempted=True, completed=False),
            _artifact("C"),
        )
    )
    assert result.exclusion_reasons == (
        "UNASSIGNED_ACTION",
        "ATTEMPTED_INCOMPLETE",
    )
    assert result.artifact_exclusion_reasons == (
        ("A", "UNASSIGNED_ACTION"),
        ("B", "ATTEMPTED_INCOMPLETE"),
    )

def test_external_validation_label_is_excluded_from_primary_likelihood():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _artifact(
                "A",
                verification_source=IntegrityLabelSource.EXTERNAL_VALIDATION,
            ),
            _artifact("B"),
            _artifact("C"),
        )
    )
    assert not result.eligible
    assert result.exclusion_reasons == (
        "UNSUPPORTED_INITIAL_VERIFICATION_SOURCE",
    )
    assert result.artifact_exclusion_reasons == (
        ("A", "UNSUPPORTED_INITIAL_VERIFICATION_SOURCE"),
    )

def test_preserve_action_marked_eligible_is_excluded():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _artifact("A", eligible=True),
            _artifact("B"),
            _artifact("C"),
        )
    )
    assert not result.eligible
    assert result.exclusion_reasons == ("PRESERVE_ACTION_MARKED_ELIGIBLE",)
    assert result.artifact_exclusion_reasons == (
        ("A", "PRESERVE_ACTION_MARKED_ELIGIBLE"),
    )


def test_recompute_without_eligibility_evaluation_is_excluded():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _artifact(
                "A",
                action=RecoveryAction.RECOMPUTE,
                eligibility_evaluated=False,
                eligible=False,
            ),
            _artifact("B"),
            _artifact("C"),
        )
    )
    assert not result.eligible
    assert result.exclusion_reasons == (
        "RECOMPUTE_ELIGIBILITY_NOT_EVALUATED",
    )
    assert result.artifact_exclusion_reasons == (
        ("A", "RECOMPUTE_ELIGIBILITY_NOT_EVALUATED"),
    )

def test_mar_missingness_is_excluded_even_when_declared_configured():
    result = assess_primary_likelihood_eligibility(
        _trace(
            _complete_recompute(
                "A",
                outcome_observed=False,
                recompute_outcome=None,
                missingness_mechanism=MissingnessMechanism.MAR,
            ),
            _artifact("B"),
            _artifact("C"),
        ),
        configured_missingness_mechanisms=(
            MissingnessMechanism.NONE,
            MissingnessMechanism.MAR,
        ),
    )

    assert not result.eligible
    assert result.exclusion_reasons == (
        "MAR_MISSINGNESS_NOT_SUPPORTED",
    )
    assert result.artifact_exclusion_reasons == (
        ("A", "MAR_MISSINGNESS_NOT_SUPPORTED"),
    )
