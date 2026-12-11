"""Tests for the reproducible M6.6 audit-selection simulator."""
from datetime import datetime, timezone
import math

import pytest

from race.v2.audit_selection_simulator import (
    AuditSelectionSimulationConfig,
    generate_audit_selection_dataset,
)
from race.v2.trace_schema import AuditSelectionRegime


def _unit_key(episode_id, artifact_id):
    return episode_id, artifact_id


def test_uniform_generator_emits_complete_sampling_frames_and_separate_truth():
    result = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=731,
            group_count=30,
            episodes_per_group=2,
            uniform_inclusion_probability=0.30,
        )
    )

    assert len(result.traces) == 60
    assert result.manifest.episode_count == 60
    assert result.manifest.independent_group_count == 30
    assert result.manifest.contains_hidden_ground_truth is False
    assert len(result.truth.records) == 60 * 3

    observed_units = []
    for trace in result.traces:
        assert {record.artifact_id for record in trace.records} == {"A", "B", "C"}
        assert {record.inclusion_probability for record in trace.records} == {0.30}
        observed_units.extend(record for record in trace.records)

    assert any(record.audit_selected for record in observed_units)
    assert any(not record.audit_selected for record in observed_units)
    assert all(not hasattr(record, "true_validity") for record in observed_units)
    assert all(not record.selection_covariates for record in observed_units)


def test_generator_is_deterministic_for_fixed_configuration():
    config = AuditSelectionSimulationConfig(
        master_seed=991,
        group_count=8,
        episodes_per_group=2,
        selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
    )

    first = generate_audit_selection_dataset(config)
    second = generate_audit_selection_dataset(config)

    assert first.manifest == second.manifest
    assert first.traces == second.traces
    assert first.truth == second.truth


def test_covariate_dependent_selection_records_pre_audit_provenance():
    result = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=812,
            group_count=5,
            episodes_per_group=2,
            selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
        )
    )

    for trace in result.traces:
        for record in trace.records:
            assert set(record.selection_covariates) == {"risk_score"}
            assert 0.0 <= record.selection_covariates["risk_score"] <= 1.0
            assert record.covariates_pre_audit is True
            assert record.covariate_observation_stage == "pre_audit"
            assert record.covariates_observed_at == trace.metadata.timestamp
            assert record.covariates_observed_at < record.selection_timestamp
            expected = 1.0 / (
                1.0
                + math.exp(
                    -(
                        result_config.selection_intercept
                        + result_config.selection_risk_coefficient
                        * record.selection_covariates["risk_score"]
                    )
                )
            )
            assert record.inclusion_probability == pytest.approx(expected)


result_config = AuditSelectionSimulationConfig(
    master_seed=812,
    group_count=5,
    episodes_per_group=2,
    selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
)


def test_truth_is_aligned_one_to_one_with_observable_episode_artifact_units():
    result = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=44,
            group_count=4,
            episodes_per_group=3,
        )
    )
    truth_by_key = {
        _unit_key(item.episode_id, item.artifact_id): item
        for item in result.truth.records
    }
    assert len(truth_by_key) == sum(len(trace.records) for trace in result.traces)

    for trace in result.traces:
        for record in trace.records:
            truth = truth_by_key[(trace.metadata.episode_id, record.artifact_id)]
            assert truth.group_id == trace.metadata.group_id
            assert truth.selection_probability == record.inclusion_probability
            assert isinstance(truth.true_validity, bool)
            assert 0.0 < truth.true_validity_probability < 1.0


def test_probability_one_selects_every_unit():
    result = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=12,
            group_count=2,
            episodes_per_group=1,
            uniform_inclusion_probability=1.0,
        )
    )
    assert all(
        record.audit_selected
        for trace in result.traces
        for record in trace.records
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"group_count": 0},
        {"episodes_per_group": 0},
        {"artifact_ids": ()},
        {"artifact_ids": ("A", "A")},
        {"uniform_inclusion_probability": 0.0},
        {"uniform_inclusion_probability": 1.1},
        {"group_validity_sd": -0.1},
        {"start_timestamp": datetime(2026, 1, 1)},
    ],
)
def test_invalid_simulation_configuration_is_rejected(changes):
    with pytest.raises(ValueError):
        AuditSelectionSimulationConfig(**changes)


def test_initial_simulator_rejects_outcome_dependent_selection():
    with pytest.raises(ValueError, match="supports uniform_random"):
        AuditSelectionSimulationConfig(
            selection_regime=AuditSelectionRegime.OUTCOME_DEPENDENT
        )
