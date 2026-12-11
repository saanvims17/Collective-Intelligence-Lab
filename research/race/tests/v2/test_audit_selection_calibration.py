"""Tests for the M6.6-B.2 repeated audit-selection calibration runner."""
import math

import pytest

from race.v2.audit_selection_calibration import (
    AuditSelectionCalibrationConfig,
    AuditSelectionCalibrationScenario,
    default_audit_selection_calibration_scenarios,
    run_audit_selection_calibration,
)
from race.v2.trace_schema import AuditSelectionRegime


def _small_config():
    # The frozen test minimum is 20 replications and 30 independent groups.
    return AuditSelectionCalibrationConfig(
        master_seed=72031,
        replications_per_scenario=20,
        group_count=30,
        episodes_per_group=2,
        artifact_ids=("A",),
    )


def test_default_scenario_matrix_matches_frozen_seven_conditions():
    scenarios = default_audit_selection_calibration_scenarios()

    assert [scenario.scenario_id for scenario in scenarios] == [
        "U10", "U25", "U50", "COV1", "COV2", "POS1", "POS2"
    ]
    assert [scenario.regime for scenario in scenarios[:3]] == [
        AuditSelectionRegime.UNIFORM_RANDOM
    ] * 3
    assert [scenario.uniform_probability for scenario in scenarios[:3]] == [
        0.10, 0.25, 0.50
    ]
    assert [
        (scenario.selection_intercept, scenario.selection_slope)
        for scenario in scenarios[3:]
    ] == [(-0.3, 1.0), (-1.5, 3.0), (-4.0, 8.0), (-5.0, 10.0)]


@pytest.mark.parametrize(
    "kwargs",
    [
        {
            "scenario_id": "BAD_U",
            "regime": AuditSelectionRegime.UNIFORM_RANDOM,
            "uniform_probability": 0.0,
        },
        {
            "scenario_id": "BAD_COV",
            "regime": AuditSelectionRegime.COVARIATE_DEPENDENT,
            "selection_intercept": -1.0,
        },
    ],
)
def test_invalid_calibration_scenario_parameters_are_rejected(kwargs):
    with pytest.raises(ValueError):
        AuditSelectionCalibrationScenario(**kwargs)
