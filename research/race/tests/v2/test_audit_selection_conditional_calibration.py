"""Tests for fixed-frame conditional audit-selection calibration."""

from dataclasses import replace

import pytest

from race.v2.audit_selection_calibration import (
    AuditSelectionCalibrationScenario,
)
from race.v2.audit_selection_conditional_calibration import (
    ConditionalCalibrationConfig,
    _as_production_config,
    _frozen_frame_seed,
    _resample_selection,
    run_conditional_audit_selection_calibration,
)
from race.v2.audit_selection_simulator import (
    generate_audit_selection_dataset,
)
from race.v2.audit_selection_calibration import (
    _scenario_simulation_config,
)
from race.v2.trace_schema import AuditSelectionRegime


def _config():
    return ConditionalCalibrationConfig(
        master_seed=72031,
        replications_per_scenario=2,
        group_count=10,
        episodes_per_group=2,
        artifact_ids=("A", "B", "C"),
    )


def _scenario():
    return AuditSelectionCalibrationScenario(
        scenario_id="TEST_U25",
        regime=AuditSelectionRegime.UNIFORM_RANDOM,
        uniform_probability=0.25,
    )


def _simulation(config=None, scenario=None):
    config = config or _config()
    scenario = scenario or _scenario()

    frame_seed = _frozen_frame_seed(
        config.master_seed,
        scenario.scenario_id,
    )

    simulation_config = _scenario_simulation_config(
        _as_production_config(config),
        scenario,
        frame_seed,
    )

    return generate_audit_selection_dataset(simulation_config)


def test_resampling_changes_only_audit_selected():
    simulation = _simulation()

    resampled = _resample_selection(
        simulation,
        replication_seed=123456,
    )

    assert len(resampled) == len(simulation.traces)

    for original_trace, resampled_trace in zip(
        simulation.traces,
        resampled,
    ):
        assert resampled_trace.metadata == original_trace.metadata
        assert resampled_trace.sampling_frame_id == original_trace.sampling_frame_id

        assert len(resampled_trace.records) == len(original_trace.records)

        for original_record, resampled_record in zip(
            original_trace.records,
            resampled_trace.records,
        ):
            expected = replace(
                original_record,
                audit_selected=resampled_record.audit_selected,
            )
            assert resampled_record == expected


def test_probability_one_units_remain_selected_after_resampling():
    config = _config()
    scenario = AuditSelectionCalibrationScenario(
        scenario_id="TEST_U100",
        regime=AuditSelectionRegime.UNIFORM_RANDOM,
        uniform_probability=1.0,
    )
    simulation = _simulation(config, scenario)

    resampled = _resample_selection(
        simulation,
        replication_seed=987654,
    )

    for trace in resampled:
        for record in trace.records:
            assert record.inclusion_probability == 1.0
            assert record.audit_selected is True


def test_resampling_is_reproducible_for_the_same_seed():
    simulation = _simulation()

    first = _resample_selection(
        simulation,
        replication_seed=123456,
    )
    second = _resample_selection(
        simulation,
        replication_seed=123456,
    )

    assert first == second


def test_resampling_does_not_modify_original_simulation():
    simulation = _simulation()

    original_manifest = simulation.manifest
    original_traces = simulation.traces
    original_truth = simulation.truth

    _resample_selection(
        simulation,
        replication_seed=456789,
    )

    assert simulation.manifest is original_manifest
    assert simulation.traces is original_traces
    assert simulation.truth is original_truth


def test_conditional_runner_retains_all_requested_replications():
    config = _config()
    scenario = _scenario()

    result = run_conditional_audit_selection_calibration(
        config,
        (scenario,),
    )

    assert len(result.scenario_results) == 1

    scenario_result = result.scenario_results[0]

    assert scenario_result.scenario_id == scenario.scenario_id
    assert scenario_result.frame_episode_count == 20
    assert scenario_result.frame_group_count == 10
    assert scenario_result.artifact_ids == ("A", "B", "C")
    assert scenario_result.sampling_frame_id
    assert len(scenario_result.replications) == 2

    assert [
        row.replication_index
        for row in scenario_result.replications
    ] == [0, 1]

    assert all(
        row.replication_seed != scenario_result.frame_seed
        for row in scenario_result.replications
    )


def test_conditional_runner_is_reproducible():
    config = _config()
    scenario = _scenario()

    first = run_conditional_audit_selection_calibration(
        config,
        (scenario,),
    )
    second = run_conditional_audit_selection_calibration(
        config,
        (scenario,),
    )

    assert first == second


def test_duplicate_scenario_ids_are_rejected():
    scenario = _scenario()

    with pytest.raises(ValueError, match="unique"):
        run_conditional_audit_selection_calibration(
            _config(),
            (scenario, scenario),
        )
