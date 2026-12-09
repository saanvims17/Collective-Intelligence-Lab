import pytest

from race.evaluation.statistics import (
    PairedMetricObservation,
    paired_group_bootstrap,
)


def test_bootstrap_uses_groups_not_rows_as_independent_units():
    rows = [
        PairedMetricObservation("g1", 1.0, 2.0),
        PairedMetricObservation("g1", 1.0, 4.0),
        PairedMetricObservation("g2", 2.0, 4.0),
        PairedMetricObservation("g3", 3.0, 6.0),
    ]
    result = paired_group_bootstrap(rows, bootstrap_replicates=500, seed=7)
    assert result.group_count == 3
    assert result.observation_count == 4
    assert result.mean_difference == pytest.approx(7.0 / 3.0)


def test_bootstrap_is_deterministic_and_reports_interval():
    rows = [
        PairedMetricObservation(f"g{i}", float(i), float(i + 2))
        for i in range(8)
    ]
    first = paired_group_bootstrap(rows, bootstrap_replicates=1000, seed=42)
    second = paired_group_bootstrap(rows, bootstrap_replicates=1000, seed=42)
    assert first == second
    assert first.lower_bound == pytest.approx(2.0)
    assert first.upper_bound == pytest.approx(2.0)
    assert first.interval_excludes_zero


def test_lower_is_better_direction_is_supported():
    rows = [
        PairedMetricObservation(f"g{i}", 10.0, 5.0)
        for i in range(5)
    ]
    result = paired_group_bootstrap(
        rows, bootstrap_replicates=500, higher_is_better=False
    )
    assert result.probability_candidate_better == 1.0


@pytest.mark.parametrize(
    "rows, kwargs",
    [
        ([], {}),
        ([PairedMetricObservation("g1", 1.0, 2.0)], {}),
        ([PairedMetricObservation("", 1.0, 2.0), PairedMetricObservation("g2", 1.0, 2.0)], {}),
        ([PairedMetricObservation("g1", float("nan"), 2.0), PairedMetricObservation("g2", 1.0, 2.0)], {}),
        ([PairedMetricObservation("g1", 1.0, 2.0), PairedMetricObservation("g2", 1.0, 2.0)], {"confidence_level": 1.0}),
        ([PairedMetricObservation("g1", 1.0, 2.0), PairedMetricObservation("g2", 1.0, 2.0)], {"bootstrap_replicates": 99}),
    ],
)
def test_invalid_bootstrap_inputs_are_rejected(rows, kwargs):
    with pytest.raises(ValueError):
        paired_group_bootstrap(rows, **kwargs)
