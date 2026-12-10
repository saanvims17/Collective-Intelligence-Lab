"""Tests for M6.6 exact-enumeration parameter primitives."""
import math

import pytest

from race.v2.observed_likelihood import (
    ContextParameters,
    InitialStateParameters,
    LikelihoodConfigurationError,
    RecomputeParameters,
)


def test_initial_state_prior_enumerates_eight_states_and_normalizes():
    parameters = InitialStateParameters(q=0.85, p_c_valid=0.9)

    states = parameters.enumerate_states()

    assert len(states) == 8
    assert math.fsum(probability for _, probability in states) == pytest.approx(1.0)
    assert parameters.state_probability((True, True, True)) == pytest.approx(0.765)
    assert parameters.state_probability((True, False, True)) == pytest.approx(0.045)
    assert parameters.state_probability((False, False, True)) == pytest.approx(0.045)


def test_initial_state_prior_preserves_ab_dependence():
    parameters = InitialStateParameters(q=0.85)

    p_ab_11 = parameters.state_probability((True, True, True)) / 0.9
    p_a1_b0 = parameters.state_probability((True, False, True)) / 0.9
    p_a0_b1 = parameters.state_probability((False, True, True)) / 0.9
    p_a0_b0 = parameters.state_probability((False, False, True)) / 0.9

    assert (p_ab_11, p_a1_b0, p_a0_b1, p_a0_b0) == pytest.approx(
        (0.85, 0.05, 0.05, 0.05)
    )
    assert p_ab_11 != pytest.approx(0.9 * 0.9)


@pytest.mark.parametrize("q", [0.79, 0.91, float("nan"), float("inf")])
def test_initial_state_parameters_reject_invalid_q(q):
    with pytest.raises(LikelihoodConfigurationError):
        InitialStateParameters(q=q)


def test_context_parameters_represent_one_shared_episode_context():
    parameters = ContextParameters(mu=0.6)

    assert parameters.probabilities() == (("H", 0.6), ("D", 0.4))


def test_context_parameters_validate_names_and_probability():
    with pytest.raises(LikelihoodConfigurationError):
        ContextParameters(mu=0.6, context_names=("H", "H"))
    with pytest.raises(LikelihoodConfigurationError):
        ContextParameters(mu=1.1)


def test_recompute_parameters_are_immutable_and_explicit():
    parameters = RecomputeParameters(
        {
            "A": {"H": 0.8, "D": 0.4},
            "B": {"H": 0.3, "D": 0.7},
            "C": {"H": 0.6, "D": 0.5},
        }
    )

    parameters.validate_complete()
    assert parameters.success_probability("B", "D") == pytest.approx(0.7)
    with pytest.raises(TypeError):
        parameters.probabilities["A"]["H"] = 0.1


def test_recompute_parameters_do_not_fill_missing_keys():
    parameters = RecomputeParameters({"A": {"H": 0.8, "D": 0.4}})

    with pytest.raises(LikelihoodConfigurationError, match="missing recompute probability"):
        parameters.success_probability("B", "H")
    with pytest.raises(LikelihoodConfigurationError, match="artifact keys mismatch"):
        parameters.validate_complete()


def test_recompute_parameters_reject_invalid_probabilities():
    with pytest.raises(LikelihoodConfigurationError):
        RecomputeParameters({"A": {"H": float("nan")}})


from datetime import datetime, timezone

from race.v2.observed_likelihood import (
    TransitionEvaluation,
    evaluate_transition_likelihood,
)
from race.v2.trace_schema import (
    ArtifactObservation,
    ContextObservationMode,
    EpisodeMetadata,
    IntegrityLabelSource,
    OperationalTrace,
    RecoveryActionRecord,
)
from race.v2.transition_engine import RecoveryAction


def _transition_trace(*artifacts):
    return OperationalTrace(
        metadata=EpisodeMetadata(
            episode_id="transition-e1",
            group_id="transition-g1",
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


def _transition_artifact(artifact_id, *, action=RecoveryAction.PRESERVE,
                         outcome=None, eligible=False, attempted=False,
                         completed=False):
    observed = outcome is not None
    return ArtifactObservation(
        artifact_id=artifact_id,
        initial_verification=True,
        verification_source=IntegrityLabelSource.STANDARD_VERIFIER,
        action=action,
        action_assigned=True,
        action_assignment_probability=0.5,
        eligible=eligible,
        attempted=attempted,
        completed=completed,
        recompute_outcome=outcome,
        outcome_observed=observed,
    )


def _transition_parameters():
    return RecomputeParameters({
        "A": {"H": 0.8, "D": 0.4},
        "B": {"H": 0.3, "D": 0.7},
        "C": {"H": 0.6, "D": 0.5},
    })


def test_transition_f1_observed_success_then_failure():
    trace = _transition_trace(
        _transition_artifact("A", action=RecoveryAction.RECOMPUTE,
                             outcome=True, eligible=True, attempted=True, completed=True),
        _transition_artifact("B", action=RecoveryAction.RECOMPUTE,
                             outcome=False, eligible=True, attempted=True, completed=True),
        _transition_artifact("C"),
    )

    result = evaluate_transition_likelihood(
        trace, _transition_parameters(),
        exact_initial_state=(True, True, True), context_name="H",
    )

    assert isinstance(result, TransitionEvaluation)
    assert result.probability == pytest.approx(0.8 * (1.0 - 0.3))
    assert result.final_state == (True, False, True)
    assert result.diagnostics == ()
    assert result.branch_count == 1


def test_transition_f2_uses_one_context_conditionally():
    trace = _transition_trace(
        _transition_artifact("A", action=RecoveryAction.RECOMPUTE,
                             outcome=True, eligible=True, attempted=True, completed=True),
        _transition_artifact("B", action=RecoveryAction.RECOMPUTE,
                             outcome=False, eligible=True, attempted=True, completed=True),
        _transition_artifact("C"),
    )

    result = evaluate_transition_likelihood(
        trace, _transition_parameters(),
        exact_initial_state=(True, True, True), context_name="D",
    )

    assert result.probability == pytest.approx(0.4 * (1.0 - 0.7))


def test_transition_f3_blocked_child_has_no_bernoulli_factor():
    trace = _transition_trace(
        _transition_artifact("A", action=RecoveryAction.RECOMPUTE,
                             outcome=False, eligible=True, attempted=True, completed=True),
        _transition_artifact("B", action=RecoveryAction.RECOMPUTE),
        _transition_artifact("C"),
    )

    result = evaluate_transition_likelihood(
        trace, _transition_parameters(),
        exact_initial_state=(True, True, True), context_name="H",
    )

    assert result.probability == pytest.approx(1.0 - 0.8)
    assert result.final_state == (False, False, True)
    assert result.diagnostics == ("BLOCKED_BY_INVALID_PREREQUISITE:B",)


def test_transition_f10_impossible_child_attempt_has_zero_support():
    trace = _transition_trace(
        _transition_artifact("A", action=RecoveryAction.RECOMPUTE,
                             outcome=False, eligible=True, attempted=True, completed=True),
        _transition_artifact("B", action=RecoveryAction.RECOMPUTE,
                             outcome=True, eligible=True, attempted=True, completed=True),
        _transition_artifact("C"),
    )

    result = evaluate_transition_likelihood(
        trace, _transition_parameters(),
        exact_initial_state=(True, True, True), context_name="H",
    )

    assert result.probability == 0.0
    assert result.diagnostics == (
        "IMPOSSIBLE_ATTEMPT_AFTER_INVALID_PREREQUISITE:B",
    )


@pytest.mark.parametrize("initial_state", [
    (True, True), (True, True, 1), [True, True, True],
])
def test_transition_rejects_invalid_exact_initial_state(initial_state):
    trace = _transition_trace(
        _transition_artifact("A"),
        _transition_artifact("B"),
        _transition_artifact("C"),
    )
    with pytest.raises(LikelihoodConfigurationError, match="exact_initial_state"):
        evaluate_transition_likelihood(
            trace, _transition_parameters(),
            exact_initial_state=initial_state, context_name="H",
        )

