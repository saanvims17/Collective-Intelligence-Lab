"""Integrated episode-likelihood contract tests (M6.6-A.4.6).

Expected values are independently hand-derived in m66_a3_hand_computable_fixtures.md.
"""
from datetime import datetime, timezone
import math

import pytest

from race.v2.context_likelihood import TelemetryParameters
from race.v2.missingness_likelihood import MissingnessParameters
from race.v2.observed_likelihood import (
    ContextParameters,
    InitialStateParameters,
    LikelihoodConfigurationError,
    RecomputeParameters,
    VerifierParameters,
)
from race.v2.episode_likelihood import (
    LikelihoodConfiguration,
    evaluate_episode_likelihood,
)
from race.v2.trace_schema import (
    ActionAssignmentRegime,
    ArtifactObservation,
    ContextObservationMode,
    EpisodeMetadata,
    IntegrityLabelSource,
    MissingnessMechanism,
    OperationalTrace,
    RecoveryActionRecord,
)
from race.v2.transition_engine import RecoveryAction


def _artifact(artifact_id, *, action=RecoveryAction.PRESERVE,
              initial_verification=None, gold_label=None,
              gold_audit_selected=False, outcome=None,
              eligible=False, attempted=False, completed=False,
              missingness=MissingnessMechanism.NONE,
              action_assignment_probability=None):
    return ArtifactObservation(
        artifact_id=artifact_id,
        initial_verification=initial_verification,
        verification_source=IntegrityLabelSource.STANDARD_VERIFIER,
        gold_label=gold_label,
        gold_audit_selected=gold_audit_selected,
        gold_audit_protocol_id="audit-v1" if gold_audit_selected else None,
        action=action,
        action_assigned=True,
        action_assignment_probability=action_assignment_probability,
        eligibility_evaluated=True,
        eligible=eligible,
        attempted=attempted,
        completed=completed,
        recompute_outcome=outcome,
        outcome_observed=outcome is not None,
        missingness_mechanism=missingness,
    )


def _trace(artifacts, *, mode=ContextObservationMode.DIRECT,
           label="H", telemetry=None, telemetry_observed=False,
           assignment_recorded=False,
           assignment_regime=ActionAssignmentRegime.HISTORICAL_POLICY):
    return OperationalTrace(
        metadata=EpisodeMetadata(
            episode_id="integrated-e1", group_id="integrated-g1",
            timestamp=datetime(2026, 12, 10, tzinfo=timezone.utc),
            graph_id="A_to_B_to_C", graph_version="1",
            observation_schema_version="1.0", policy_version="policy-v1",
            missingness_config_id="missingness-test-v1",
        ),
        telemetry=telemetry or {},
        telemetry_observed=telemetry_observed,
        context_observation_mode=mode,
        observed_context_label=label,
        artifacts=tuple(artifacts),
        action_policy=RecoveryActionRecord(
            policy_id="policy-v1",
            assignment_probabilities_recorded=assignment_recorded,
            assignment_regime=assignment_regime,
        ),
    )


def _parameters(*, telemetry=None, missingness=None):
    return LikelihoodConfiguration(
        initial_state=InitialStateParameters(q=0.85, p_c_valid=0.9),
        context=ContextParameters(mu=0.6),
        recompute=RecomputeParameters({
            "A": {"H": 0.8, "D": 0.4},
            "B": {"H": 0.3, "D": 0.7},
            "C": {"H": 0.6, "D": 0.5},
        }),
        verifier=VerifierParameters({
            "A": {"false_acceptance": 0.1, "false_rejection": 0.2},
            "B": {"false_acceptance": 0.15, "false_rejection": 0.25},
            "C": {"false_acceptance": 0.1, "false_rejection": 0.2},
        }),
        telemetry=telemetry,
        missingness=missingness,
    )


def test_integrated_f1_includes_joint_initial_prior_direct_context_and_transitions():
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
        _artifact("B", action=RecoveryAction.RECOMPUTE, outcome=False,
                  eligible=True, attempted=True, completed=True),
        _artifact("C"),
    ))
    result = evaluate_episode_likelihood(
        trace, _parameters(), exact_initial_state=(True, True, True),
    )
    assert result.probability == pytest.approx(0.25704)
    assert result.log_probability == pytest.approx(math.log(0.25704))


def test_integrated_f2_marginalizes_one_shared_context_after_transition_branches():
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
        _artifact("B", action=RecoveryAction.RECOMPUTE, outcome=False,
                  eligible=True, attempted=True, completed=True),
        _artifact("C"),
    ), mode=ContextObservationMode.LATENT, label=None)
    result = evaluate_episode_likelihood(
        trace, _parameters(), exact_initial_state=(True, True, True),
    )
    assert result.probability == pytest.approx(0.29376)


def test_integrated_f4_marginalizes_all_initial_states_with_verifier_observations():
    trace = _trace((
        _artifact("A", initial_verification=True),
        _artifact("B", initial_verification=False),
        _artifact("C", initial_verification=True),
    ), mode=ContextObservationMode.LATENT, label=None)
    result = evaluate_episode_likelihood(trace, _parameters())
    assert result.probability == pytest.approx(0.152935)


def test_integrated_f8_telemetry_and_transition_share_the_same_context_branch():
    trace = _trace((
        _artifact("A"), _artifact("B"), _artifact("C"),
    ), mode=ContextObservationMode.NOISY_TELEMETRY, label=None,
       telemetry={"sensor": True}, telemetry_observed=True)
    telemetry = TelemetryParameters({
        "sensor": {
            "H": 0.9,
            "D": 0.2,
        },
    })
    result = evaluate_episode_likelihood(
        trace, _parameters(telemetry=telemetry),
        exact_initial_state=(True, True, True),
    )
    assert result.probability == pytest.approx(0.4743)


def test_integrated_f10_impossible_child_attempt_has_zero_probability_and_log():
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE, outcome=False,
                  eligible=True, attempted=True, completed=True),
        _artifact("B", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
        _artifact("C"),
    ), mode=ContextObservationMode.DIRECT, label="H")
    result = evaluate_episode_likelihood(
        trace, _parameters(), exact_initial_state=(True, True, True),
    )
    assert result.probability == 0.0
    assert result.log_probability == float("-inf")
    assert "IMPOSSIBLE_ATTEMPT_AFTER_INVALID_PREREQUISITE:B" in result.diagnostics


def test_episode_evaluator_rejects_missing_parameter_configuration():
    trace = _trace((_artifact("A"), _artifact("B"), _artifact("C")),
                   mode=ContextObservationMode.LATENT, label=None)
    with pytest.raises(LikelihoodConfigurationError):
        evaluate_episode_likelihood(trace, object())


def test_integrated_f5_perfect_gold_audit_contradiction_has_zero_support():
    trace = _trace((
        _artifact("A", gold_label=False, gold_audit_selected=True),
        _artifact("B"), _artifact("C"),
    ))
    result = evaluate_episode_likelihood(
        trace, _parameters(), exact_initial_state=(True, True, True),
        gold_audit_selection_supported=True,
    )
    assert result.probability == 0.0
    assert result.log_probability == float("-inf")


@pytest.mark.parametrize(
    ("mechanism", "parameters", "expected"),
    [
        (
            MissingnessMechanism.MCAR,
            MissingnessParameters(mcar_probability_missing=0.25),
            0.11475,
        ),
        (
            MissingnessMechanism.MNAR,
            MissingnessParameters(mnar_probabilities_missing={
                "A": {False: 0.8, True: 0.2},
            }),
            0.14688,
        ),
    ],
)
def test_integrated_f6_f7_marginalizes_missing_outcome_with_initial_and_context_prior(
    mechanism, parameters, expected
):
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE,
                  eligible=True, attempted=True, completed=True,
                  missingness=mechanism),
        _artifact("B"), _artifact("C"),
    ))
    result = evaluate_episode_likelihood(
        trace, _parameters(missingness=parameters),
        exact_initial_state=(True, True, True),
    )
    assert result.probability == pytest.approx(expected)


def test_integrated_f9_optional_action_assignment_factor_is_separate():
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True,
                  action_assignment_probability=0.7),
        _artifact("B", action=RecoveryAction.RECOMPUTE, outcome=False,
                  eligible=True, attempted=True, completed=True,
                  action_assignment_probability=0.4),
        _artifact("C", action_assignment_probability=1.0),
    ), assignment_recorded=True,
       assignment_regime=ActionAssignmentRegime.RANDOMIZED)
    result = evaluate_episode_likelihood(
        trace, _parameters(), exact_initial_state=(True, True, True),
        include_action_assignment=True,
        action_assignment_factorization_supported=True,
    )
    assert result.conditional_probability == pytest.approx(0.25704)
    assert result.action_assignment_probability == pytest.approx(0.28)
    assert result.probability == pytest.approx(0.0719712)



def test_joint_action_factor_requires_factorized_randomization_attestation():
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True,
                  action_assignment_probability=0.7),
        _artifact("B", action=RecoveryAction.RECOMPUTE, outcome=False,
                  eligible=True, attempted=True, completed=True,
                  action_assignment_probability=0.4),
        _artifact("C", action_assignment_probability=1.0),
    ), assignment_recorded=True,
       assignment_regime=ActionAssignmentRegime.RANDOMIZED)

    # Randomization and marginal propensities alone do not establish that the
    # three artifact assignments are mutually independent.
    with pytest.raises(
        LikelihoodConfigurationError,
        match="ACTION_ASSIGNMENT_FACTORIZATION_NOT_ATTESTED",
    ):
        evaluate_episode_likelihood(
            trace, _parameters(), exact_initial_state=(True, True, True),
            include_action_assignment=True,
        )


def test_integrated_c_recompute_requires_only_its_direct_parent_b():
    trace = _trace((
        _artifact("A"),
        _artifact("B"),
        _artifact("C", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
    ))
    result = evaluate_episode_likelihood(
        trace, _parameters(), exact_initial_state=(False, True, True),
    )
    # Initial mass .05 * P(C valid)=.9, context H=.6, and rho_C,H=.6.
    # A is not C's direct prerequisite; B is valid and preserved.
    assert result.probability == pytest.approx(0.045 * 0.6 * 0.6)
    assert "IMPOSSIBLE_ATTEMPT_AFTER_INVALID_PREREQUISITE:C" not in result.diagnostics


def test_integrated_f3_blocked_child_has_no_recompute_outcome_factor():
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE, outcome=False,
                  eligible=True, attempted=True, completed=True),
        _artifact("B", action=RecoveryAction.RECOMPUTE),
        _artifact("C"),
    ))
    result = evaluate_episode_likelihood(
        trace, _parameters(), exact_initial_state=(True, True, True),
    )
    assert result.probability == pytest.approx(0.0918)
    assert "BLOCKED_BY_INVALID_PREREQUISITE:B" in result.diagnostics



@pytest.mark.parametrize(
    ("mechanism", "expected_reason"),
    [
        (
            MissingnessMechanism.UNKNOWN,
            "UNKNOWN_OUTCOME_MISSINGNESS",
        ),
        (
            MissingnessMechanism.MAR,
            "MAR_MISSINGNESS_NOT_SUPPORTED",
        ),
    ],
)
def test_episode_evaluator_excludes_unknown_and_unsupported_mar_missingness(
    mechanism, expected_reason
):
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE,
                  eligible=True, attempted=True, completed=True,
                  missingness=mechanism),
        _artifact("B"), _artifact("C"),
    ))
    with pytest.raises(
        LikelihoodConfigurationError,
        match=expected_reason,
    ):
        evaluate_episode_likelihood(trace, _parameters())


def test_episode_evaluator_excludes_unassigned_action_instead_of_coercing_to_preserve():
    unassigned_a = ArtifactObservation(
        artifact_id="A",
        initial_verification=None,
        verification_source=IntegrityLabelSource.STANDARD_VERIFIER,
        action=None,
        action_assigned=False,
        eligibility_evaluated=True,
    )
    trace = _trace((unassigned_a, _artifact("B"), _artifact("C")))
    with pytest.raises(LikelihoodConfigurationError, match="UNASSIGNED_ACTION"):
        evaluate_episode_likelihood(trace, _parameters())


def test_episode_evaluator_rejects_gold_audit_without_selection_design_support():
    trace = _trace((
        _artifact("A", gold_label=True, gold_audit_selected=True),
        _artifact("B"), _artifact("C"),
    ))
    with pytest.raises(
        LikelihoodConfigurationError,
        match="GOLD_AUDIT_SELECTION_DESIGN_UNSUPPORTED",
    ):
        evaluate_episode_likelihood(trace, _parameters())


def test_integrated_direct_context_plus_telemetry_requires_explicit_joint_assumption():
    trace = _trace((
        _artifact("A"), _artifact("B"), _artifact("C"),
    ), mode=ContextObservationMode.DIRECT, label="H",
       telemetry={"sensor": True}, telemetry_observed=True)
    telemetry = TelemetryParameters({
        "sensor": {
            "H": 0.9,
            "D": 0.2,
        },
    })
    with pytest.raises(LikelihoodConfigurationError):
        evaluate_episode_likelihood(
            trace, _parameters(telemetry=telemetry),
            exact_initial_state=(True, True, True),
        )

    configuration = LikelihoodConfiguration(
        initial_state=InitialStateParameters(q=0.85, p_c_valid=0.9),
        context=ContextParameters(mu=0.6),
        recompute=RecomputeParameters({
            "A": {"H": 0.8, "D": 0.4},
            "B": {"H": 0.3, "D": 0.7},
            "C": {"H": 0.6, "D": 0.5},
        }),
        verifier=VerifierParameters({
            "A": {"false_acceptance": 0.1, "false_rejection": 0.2},
            "B": {"false_acceptance": 0.15, "false_rejection": 0.25},
            "C": {"false_acceptance": 0.1, "false_rejection": 0.2},
        }),
        telemetry=telemetry,
        assume_conditional_independence_with_direct_label=True,
    )
    result = evaluate_episode_likelihood(
        trace, configuration, exact_initial_state=(True, True, True),
    )
    assert result.probability == pytest.approx(0.4131)


def test_episode_evaluator_rejects_joint_action_factor_without_randomized_propensities():
    trace = _trace((_artifact("A"), _artifact("B"), _artifact("C")))
    with pytest.raises(
        LikelihoodConfigurationError,
        match="ACTION_ASSIGNMENT_PROBABILITIES_NOT_RECORDED",
    ):
        evaluate_episode_likelihood(
            trace, _parameters(), include_action_assignment=True,
        )

def test_impossible_transition_in_one_latent_branch_is_not_reported_as_episode_impossible():
    # B can run when preserved A was initially valid. The same observed action
    # is impossible only in latent branches where A was initially invalid.
    trace = _trace((
        _artifact("A"),
        _artifact("B", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
        _artifact("C"),
    ))
    result = evaluate_episode_likelihood(trace, _parameters())

    # P(A initially valid) * P(context=H) * P(B recompute succeeds | H)
    assert result.probability == pytest.approx(0.9 * 0.6 * 0.3)
    assert result.log_probability == pytest.approx(math.log(0.162))
    assert "IMPOSSIBLE_ATTEMPT_AFTER_INVALID_PREREQUISITE:B" not in result.diagnostics
    assert (
        "ZERO_SUPPORT_LATENT_BRANCH:IMPOSSIBLE_ATTEMPT_AFTER_INVALID_PREREQUISITE:B"
        in result.diagnostics
    )


def test_log_likelihood_remains_finite_when_probability_underflows_float_range():
    trace = _trace((
        _artifact("A", initial_verification=False),
        _artifact("B", initial_verification=False),
        _artifact("C", initial_verification=False),
    ))
    base = _parameters()
    configuration = LikelihoodConfiguration(
        initial_state=base.initial_state,
        context=base.context,
        recompute=base.recompute,
        verifier=VerifierParameters({
            "A": {"false_acceptance": 0.1, "false_rejection": 1e-200},
            "B": {"false_acceptance": 0.1, "false_rejection": 1e-200},
            "C": {"false_acceptance": 0.1, "false_rejection": 1e-200},
        }),
    )

    result = evaluate_episode_likelihood(
        trace, configuration, exact_initial_state=(True, True, True),
    )

    expected_log_probability = math.log(0.85 * 0.9 * 0.6) + 3 * math.log(1e-200)
    assert result.probability == 0.0
    assert math.isfinite(result.log_probability)
    assert result.log_probability == pytest.approx(expected_log_probability)

def test_episode_log_likelihood_preserves_underflowed_transition_branch():
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
        _artifact("B", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
        _artifact("C", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
    ), mode=ContextObservationMode.DIRECT, label="H")
    base = _parameters()
    configuration = LikelihoodConfiguration(
        initial_state=base.initial_state,
        context=base.context,
        recompute=RecomputeParameters({
            artifact: {"H": 1e-200, "D": 0.5}
            for artifact in ("A", "B", "C")
        }),
        verifier=base.verifier,
    )

    result = evaluate_episode_likelihood(
        trace, configuration, exact_initial_state=(True, True, True),
    )

    expected_log_probability = math.log(0.85 * 0.9 * 0.6) + 3 * math.log(1e-200)
    assert result.probability == 0.0
    assert math.isfinite(result.log_probability)
    assert result.log_probability == pytest.approx(expected_log_probability)

def test_episode_log_likelihood_preserves_underflowed_missingness_transition():
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
        _artifact("B", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
        _artifact("C", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True),
    ), mode=ContextObservationMode.DIRECT, label="H")
    base = _parameters()
    configuration = LikelihoodConfiguration(
        initial_state=base.initial_state,
        context=base.context,
        recompute=RecomputeParameters({
            artifact: {"H": 1e-200, "D": 0.5}
            for artifact in ("A", "B", "C")
        }),
        verifier=base.verifier,
        missingness=MissingnessParameters(mcar_probability_missing=0.25),
    )

    result = evaluate_episode_likelihood(
        trace, configuration, exact_initial_state=(True, True, True),
    )

    expected_log_probability = math.log(0.85 * 0.9 * 0.6) + 3 * math.log(1e-200)
    assert result.probability == 0.0
    assert math.isfinite(result.log_probability)
    assert result.log_probability == pytest.approx(expected_log_probability)

def test_log_probability_projection_preserves_smallest_subnormal_boundary():
    from race.v2.episode_likelihood import _ordinary_probability_from_log

    minimum_subnormal = math.ulp(0.0)

    assert _ordinary_probability_from_log(math.log(minimum_subnormal)) == minimum_subnormal


def test_action_assignment_log_likelihood_survives_underflowed_propensity_product():
    trace = _trace((
        _artifact("A", action=RecoveryAction.RECOMPUTE, outcome=True,
                  eligible=True, attempted=True, completed=True,
                  action_assignment_probability=1e-200),
        _artifact("B", action=RecoveryAction.RECOMPUTE, outcome=False,
                  eligible=True, attempted=True, completed=True,
                  action_assignment_probability=1e-200),
        _artifact("C", action_assignment_probability=1e-200),
    ), assignment_recorded=True,
       assignment_regime=ActionAssignmentRegime.RANDOMIZED)

    result = evaluate_episode_likelihood(
        trace, _parameters(), exact_initial_state=(True, True, True),
        include_action_assignment=True,
        action_assignment_factorization_supported=True,
    )

    assert result.conditional_probability == pytest.approx(0.25704)
    assert result.action_assignment_probability == 0.0
    assert result.probability == 0.0
    assert math.isfinite(result.log_probability)
    assert result.log_probability == pytest.approx(
        math.log(0.25704) + 3 * math.log(1e-200)
    )

