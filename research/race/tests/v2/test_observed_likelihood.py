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
