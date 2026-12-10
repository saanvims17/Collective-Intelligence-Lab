"""Tests for M6.5 robust parameter and ambiguity-set construction."""

import math

import pytest

from race.v2.robust_parameters import (
    PARAMETER_NAMES,
    ParameterInterval,
    RectangularAmbiguitySet,
    RobustParameterPoint,
    build_ambiguity_set,
)


@pytest.fixture
def reference_parameters():
    return RobustParameterPoint(
        q=0.85,
        mu=0.90,
        rho_a_healthy=0.99,
        rho_a_degraded=0.20,
        rho_b_healthy=0.99,
        rho_b_degraded=0.20,
        rho_c_healthy=0.99,
        rho_c_degraded=0.20,
    )


def test_reference_parameter_point_is_valid(reference_parameters):
    assert len(reference_parameters.as_mapping()) == 8
    assert tuple(reference_parameters.as_mapping()) == PARAMETER_NAMES


@pytest.mark.parametrize(
    ("parameter", "value"),
    [
        ("q", 0.79),
        ("q", 0.91),
        ("mu", -0.01),
        ("mu", 1.01),
        ("rho_a_healthy", -0.01),
        ("rho_c_degraded", 1.01),
    ],
)
def test_out_of_domain_parameters_are_rejected(
    reference_parameters, parameter, value
):
    values = reference_parameters.as_mapping()
    values[parameter] = value
    with pytest.raises(ValueError):
        RobustParameterPoint.from_mapping(values)


@pytest.mark.parametrize("value", [True, False])
def test_boolean_parameters_are_rejected(value):
    with pytest.raises(TypeError):
        RobustParameterPoint(
            q=0.85,
            mu=value,
            rho_a_healthy=0.99,
            rho_a_degraded=0.20,
            rho_b_healthy=0.99,
            rho_b_degraded=0.20,
            rho_c_healthy=0.99,
            rho_c_degraded=0.20,
        )


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_non_finite_parameters_are_rejected(value):
    with pytest.raises(ValueError):
        RobustParameterPoint(
            q=0.85,
            mu=0.90,
            rho_a_healthy=value,
            rho_a_degraded=0.20,
            rho_b_healthy=0.99,
            rho_b_degraded=0.20,
            rho_c_healthy=0.99,
            rho_c_degraded=0.20,
        )


def test_mapping_requires_exact_parameter_names(reference_parameters):
    values = reference_parameters.as_mapping()
    with pytest.raises(ValueError):
        RobustParameterPoint.from_mapping(
            {key: value for key, value in values.items() if key != "q"}
        )

    values["unexpected"] = 0.5
    with pytest.raises(ValueError):
        RobustParameterPoint.from_mapping(values)


def test_default_ambiguity_set_has_256_vertices(reference_parameters):
    ambiguity = build_ambiguity_set(reference_parameters)
    assert ambiguity.vertex_count == 256
    assert len(ambiguity.vertices()) == 256
    assert len(set(ambiguity.vertices())) == 256


def test_default_intervals_match_specification(reference_parameters):
    ambiguity = build_ambiguity_set(
        reference_parameters,
        width_multiplier=1.0,
    )

    assert ambiguity.interval("q").lower == pytest.approx(0.83)
    assert ambiguity.interval("q").upper == pytest.approx(0.87)
    assert ambiguity.interval("mu").lower == pytest.approx(0.87)
    assert ambiguity.interval("mu").upper == pytest.approx(0.93)
    assert ambiguity.interval("rho_a_healthy").lower == pytest.approx(0.98)
    assert ambiguity.interval("rho_a_healthy").upper == pytest.approx(1.0)
    assert ambiguity.interval("rho_a_degraded").lower == pytest.approx(0.15)
    assert ambiguity.interval("rho_a_degraded").upper == pytest.approx(0.25)


def test_width_multiplier_scales_intervals(reference_parameters):
    narrow = build_ambiguity_set(
        reference_parameters,
        width_multiplier=0.5,
    )
    wide = build_ambiguity_set(
        reference_parameters,
        width_multiplier=1.5,
    )

    assert narrow.interval("q").lower == pytest.approx(0.84)
    assert narrow.interval("q").upper == pytest.approx(0.86)
    assert wide.interval("q").lower == pytest.approx(0.82)
    assert wide.interval("q").upper == pytest.approx(0.88)

    assert (
        wide.interval("rho_a_degraded").upper
        - wide.interval("rho_a_degraded").lower
    ) > (
        narrow.interval("rho_a_degraded").upper
        - narrow.interval("rho_a_degraded").lower
    )


def test_intervals_are_clipped_to_parameter_domains(reference_parameters):
    ambiguity = build_ambiguity_set(
        reference_parameters,
        width_multiplier=1.5,
    )

    assert ambiguity.interval("rho_a_healthy").upper == 1.0
    assert ambiguity.interval("rho_a_degraded").lower >= 0.0
    assert ambiguity.interval("q").lower >= 0.80
    assert ambiguity.interval("q").upper <= 0.90


def test_vertices_are_inside_every_parameter_interval(reference_parameters):
    ambiguity = build_ambiguity_set(reference_parameters)
    for vertex in ambiguity.vertices():
        for name in PARAMETER_NAMES:
            interval = ambiguity.interval(name)
            value = getattr(vertex, name)
            assert interval.lower <= value <= interval.upper


def test_degenerate_intervals_produce_unique_vertices():
    point = RobustParameterPoint(
        q=0.85,
        mu=0.90,
        rho_a_healthy=0.99,
        rho_a_degraded=0.20,
        rho_b_healthy=0.99,
        rho_b_degraded=0.20,
        rho_c_healthy=0.99,
        rho_c_degraded=0.20,
    )
    intervals = tuple(
        ParameterInterval(value, value)
        for value in point.as_mapping().values()
    )
    ambiguity = RectangularAmbiguitySet(intervals)
    assert ambiguity.vertex_count == 1
    assert ambiguity.vertices() == (point,)


@pytest.mark.parametrize(
    "width",
    [0.0, -0.5, math.nan, math.inf, True],
)
def test_invalid_width_multipliers_are_rejected(
    reference_parameters, width
):
    with pytest.raises((TypeError, ValueError)):
        build_ambiguity_set(
            reference_parameters,
            width_multiplier=width,
        )


def test_invalid_interval_is_rejected():
    with pytest.raises(ValueError):
        ParameterInterval(0.9, 0.8)


def test_unknown_parameter_name_is_rejected(reference_parameters):
    ambiguity = build_ambiguity_set(reference_parameters)
    with pytest.raises(KeyError):
        ambiguity.interval("unknown_parameter")
