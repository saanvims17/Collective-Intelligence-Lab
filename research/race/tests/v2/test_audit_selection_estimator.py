"""Tests for design-based gold-audit validity estimation."""
from dataclasses import replace

import pytest

from race.v2.audit_selection_estimator import estimate_audit_validity_probabilities
from race.v2.audit_selection_simulator import (
    AuditSelectionSimulationConfig,
    generate_audit_selection_dataset,
)
from race.v2.trace_schema import (
    AuditArtifactRecord,
    AuditSamplingDesign,
    AuditSelectionRegime,
    IntegrityAuditTrace,
    IntegrityLabelSource,
    StatisticalValidationError,
)


def _gold_audits(simulation):
    truth = {
        (row.episode_id, row.artifact_id): row
        for row in simulation.truth.records
    }
    audits = []
    for trace in simulation.traces:
        selected = [
            record for record in trace.records if record.audit_selected
        ]
        if not selected:
            continue
        audits.append(
            IntegrityAuditTrace(
                metadata=trace.metadata,
                records=tuple(
                    AuditArtifactRecord(
                        artifact_id=record.artifact_id,
                        ordinary_label=None,
                        gold_label=truth[
                            (trace.metadata.episode_id, record.artifact_id)
                        ].true_validity,
                        verifier_source=IntegrityLabelSource.GOLD_STANDARD_AUDIT,
                        audit_selected=True,
                    )
                    for record in selected
                ),
                audit_protocol_id="synthetic_gold_v1",
            )
        )
    return tuple(audits)


def test_probability_one_recovers_exact_artifact_validity_rates():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=701,
            group_count=24,
            episodes_per_group=1,
            uniform_inclusion_probability=1.0,
        )
    )
    result = estimate_audit_validity_probabilities(
        simulation.traces, simulation.manifest, _gold_audits(simulation)
    )
    truth = {
        artifact: [
            row.true_validity
            for row in simulation.truth.records
            if row.artifact_id == artifact
        ]
        for artifact in simulation.manifest.required_artifact_ids
    }

    assert result.total_frame_units == 24 * 3
    assert result.independent_group_count == 24
    assert result.audit_protocol_ids == ("synthetic_gold_v1",)
    for estimate in result.estimates:
        expected = sum(truth[estimate.artifact_id]) / len(
            truth[estimate.artifact_id]
        )
        assert estimate.audited_units == 24
        assert estimate.observed_selection_rate == 1.0
        assert estimate.mean_recorded_inclusion_probability == 1.0
        assert estimate.selection_rate_residual == 0.0
        assert estimate.ipw_hajek_validity_probability == pytest.approx(expected)
        assert estimate.unweighted_audit_validity_rate == pytest.approx(expected)
        assert estimate.effective_sample_size == pytest.approx(24.0)
        assert estimate.cluster_robust_standard_error is not None
        assert estimate.approximate_95_percent_interval is not None


def test_covariate_dependent_estimator_uses_recorded_unit_propensities():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=702,
            group_count=120,
            episodes_per_group=1,
            selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
            selection_intercept=-0.3,
            selection_risk_coefficient=1.0,
        )
    )
    result = estimate_audit_validity_probabilities(
        simulation.traces, simulation.manifest, _gold_audits(simulation)
    )

    for estimate in result.estimates:
        rows = [
            (record, trace.metadata.group_id)
            for trace in simulation.traces
            for record in trace.records
            if record.artifact_id == estimate.artifact_id
        ]
        selected = [record for record, _ in rows if record.audit_selected]
        labels = {
            (row.episode_id, row.artifact_id): row.true_validity
            for row in simulation.truth.records
        }
        weights = [1.0 / record.inclusion_probability for record in selected]
        weighted_labels = [
            weight * float(labels[(trace.metadata.episode_id, record.artifact_id)])
            for trace in simulation.traces
            for record in trace.records
            if record.artifact_id == estimate.artifact_id and record.audit_selected
            for weight in [1.0 / record.inclusion_probability]
        ]
        expected = sum(weighted_labels) / sum(weights)
        expected_selection_rate = len(selected) / len(rows)
        expected_mean_pi = sum(record.inclusion_probability for record, _ in rows) / len(rows)

        assert estimate.ipw_hajek_validity_probability == pytest.approx(expected)
        assert estimate.observed_selection_rate == pytest.approx(expected_selection_rate)
        assert estimate.mean_recorded_inclusion_probability == pytest.approx(expected_mean_pi)
        assert 0.0 <= estimate.ipw_hajek_validity_probability <= 1.0
        assert estimate.effective_sample_size <= estimate.audited_units + 1e-12


def test_missing_gold_label_for_selected_unit_is_rejected():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=703,
            group_count=30,
            episodes_per_group=1,
            uniform_inclusion_probability=1.0,
        )
    )
    audits = _gold_audits(simulation)
    with pytest.raises(StatisticalValidationError, match="missing its gold-audit label"):
        estimate_audit_validity_probabilities(
            simulation.traces, simulation.manifest, audits[:-1]
        )


def test_dependent_sampling_design_is_not_silently_accepted():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=704,
            group_count=12,
            episodes_per_group=1,
            uniform_inclusion_probability=1.0,
        )
    )
    unsupported_manifest = replace(
        simulation.manifest,
        audit_sampling_design=AuditSamplingDesign.FIXED_SIZE_WITHOUT_REPLACEMENT,
    )
    with pytest.raises(StatisticalValidationError, match="independent Bernoulli"):
        estimate_audit_validity_probabilities(
            simulation.traces, unsupported_manifest, _gold_audits(simulation)
        )


def test_estimator_rejects_wrong_dataset_role():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=705,
            group_count=8,
            episodes_per_group=1,
            uniform_inclusion_probability=1.0,
        )
    )
    wrong_manifest = replace(
        simulation.manifest,
        role="operational",
        audit_selection_regime=None,
        audit_selection_unit=None,
        audit_sampling_design=None,
        sampling_frame_id=None,
        selection_rule_id=None,
        selection_rule_version=None,
        source_dataset_id=None,
    )
    with pytest.raises(TypeError, match="AUDIT_SELECTION"):
        estimate_audit_validity_probabilities(
            simulation.traces, wrong_manifest, _gold_audits(simulation)
        )


def test_incomplete_episode_sampling_frame_is_rejected():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=706,
            group_count=8,
            episodes_per_group=1,
            uniform_inclusion_probability=1.0,
        )
    )
    incomplete = list(simulation.traces)
    incomplete[0] = replace(
        incomplete[0],
        records=incomplete[0].records[:-1],
    )
    with pytest.raises(StatisticalValidationError, match="complete"):
        estimate_audit_validity_probabilities(
            tuple(incomplete), simulation.manifest, _gold_audits(simulation)
        )
