"""Tests for the M6.6-B.2 finite-frame estimator comparisons."""
import math

import pytest

from race.v2.audit_selection_methods import compare_audit_validity_estimators
from race.v2.audit_selection_simulator import (
    AuditSelectionSimulationConfig,
    generate_audit_selection_dataset,
)
from race.v2.trace_schema import (
    AuditArtifactRecord,
    AuditSelectionRegime,
    IntegrityAuditTrace,
    IntegrityLabelSource,
    StatisticalValidationError,
)


def _gold_audits(simulation):
    truth = {
        (row.episode_id, row.artifact_id): row.true_validity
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
                        ],
                        verifier_source=IntegrityLabelSource.GOLD_STANDARD_AUDIT,
                        audit_selected=True,
                    )
                    for record in selected
                ),
                audit_protocol_id="synthetic_gold_v1",
            )
        )
    return tuple(audits)


def test_probability_one_makes_all_point_estimators_exact():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=8101,
            group_count=25,
            episodes_per_group=1,
            artifact_ids=("A", "B"),
            uniform_inclusion_probability=1.0,
        )
    )
    result = compare_audit_validity_estimators(
        simulation.traces, simulation.manifest, _gold_audits(simulation)
    )
    truth = {
        artifact: [
            row.true_validity
            for row in simulation.truth.records
            if row.artifact_id == artifact
        ]
        for artifact in ("A", "B")
    }

    for estimate in result.estimates:
        expected = sum(truth[estimate.artifact_id]) / len(
            truth[estimate.artifact_id]
        )
        assert estimate.unweighted.point_estimate == pytest.approx(expected)
        assert estimate.horvitz_thompson.point_estimate == pytest.approx(expected)
        assert estimate.hajek.point_estimate == pytest.approx(expected)
        assert estimate.horvitz_thompson.standard_error == pytest.approx(0.0)
        assert estimate.hajek.standard_error == pytest.approx(0.0)
        assert estimate.horvitz_thompson.interval_95 == pytest.approx(
            (expected, expected)
        )
        assert estimate.hajek.interval_95 == pytest.approx((expected, expected))
        assert estimate.model_assisted is not None
        assert estimate.model_assisted.point_estimate == pytest.approx(expected)
        assert estimate.model_assisted.standard_error == pytest.approx(0.0)
        assert estimate.model_assisted.interval_95 == pytest.approx((expected, expected))


def test_weighted_estimators_match_hand_computed_bernoulli_formulas():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=8102,
            group_count=100,
            episodes_per_group=1,
            artifact_ids=("A",),
            selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
            selection_intercept=-0.5,
            selection_risk_coefficient=1.5,
        )
    )
    result = compare_audit_validity_estimators(
        simulation.traces, simulation.manifest, _gold_audits(simulation)
    )
    estimate = result.estimates[0]

    selected = []
    frame_count = 0
    for trace in simulation.traces:
        record = trace.records[0]
        frame_count += 1
        if record.audit_selected:
            label = next(
                row.true_validity
                for row in simulation.truth.records
                if row.episode_id == trace.metadata.episode_id
                and row.artifact_id == "A"
            )
            selected.append((record.inclusion_probability, float(label)))

    weights = [1.0 / probability for probability, _ in selected]
    outcomes = [label for _, label in selected]
    weight_sum = math.fsum(weights)
    weighted_sum = math.fsum(w * y for w, y in zip(weights, outcomes))
    ht = weighted_sum / frame_count
    ht_var = math.fsum(
        (1.0 - p) * y * y / (p * p)
        for (p, _), y in zip(selected, outcomes)
    ) / (frame_count * frame_count)
    hajek = weighted_sum / weight_sum
    hajek_var = math.fsum(
        (1.0 - p) * (y - hajek) ** 2 / (p * p)
        for (p, _), y in zip(selected, outcomes)
    ) / (weight_sum * weight_sum)

    assert estimate.horvitz_thompson.point_estimate == pytest.approx(ht)
    assert estimate.horvitz_thompson.standard_error == pytest.approx(
        math.sqrt(ht_var)
    )
    assert estimate.hajek.point_estimate == pytest.approx(hajek)
    assert estimate.hajek.standard_error == pytest.approx(math.sqrt(hajek_var))
    assert estimate.unweighted.standard_error is None
    assert estimate.unweighted.interval_95 is None
    assert estimate.audited_units == len(selected)
    assert estimate.frame_units == frame_count
    assert 0.0 < estimate.effective_sample_size <= len(selected) + 1e-12
    assert estimate.model_assisted is not None
    assert estimate.model_assisted.method == "cross_fitted_model_assisted"
    assert estimate.model_assisted.standard_error is not None
    assert estimate.model_assisted.interval_95 is not None


def test_unweighted_and_weighted_estimators_are_distinguished_under_unequal_selection():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=8103,
            group_count=160,
            episodes_per_group=1,
            artifact_ids=("A",),
            selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
            selection_intercept=-1.0,
            selection_risk_coefficient=3.5,
        )
    )
    result = compare_audit_validity_estimators(
        simulation.traces, simulation.manifest, _gold_audits(simulation)
    )
    estimate = result.estimates[0]

    assert estimate.unweighted.method == "unweighted"
    assert estimate.horvitz_thompson.method == "horvitz_thompson"
    assert estimate.hajek.method == "hajek"
    assert estimate.horvitz_thompson.point_estimate != pytest.approx(
        estimate.unweighted.point_estimate, abs=1e-8
    )
    assert estimate.hajek.point_estimate != pytest.approx(
        estimate.unweighted.point_estimate, abs=1e-8
    )


def test_comparison_reuses_b1_linkage_validation():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=8104,
            group_count=20,
            episodes_per_group=1,
            artifact_ids=("A",),
            uniform_inclusion_probability=1.0,
        )
    )
    with pytest.raises(StatisticalValidationError, match="missing its gold-audit label"):
        compare_audit_validity_estimators(
            simulation.traces,
            simulation.manifest,
            _gold_audits(simulation)[:-1],
        )



def test_model_assisted_reports_unavailable_when_group_cross_fitting_is_impossible():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=8105,
            group_count=1,
            episodes_per_group=2,
            artifact_ids=("A",),
            uniform_inclusion_probability=1.0,
        )
    )
    result = compare_audit_validity_estimators(
        simulation.traces, simulation.manifest, _gold_audits(simulation)
    )
    estimate = result.estimates[0]

    assert estimate.model_assisted is None
    assert estimate.model_assisted_unavailable_reason == (
        "cross-fitting requires at least two independent groups"
    )


def test_covariate_model_assisted_fit_failure_is_explicit_not_silently_downgraded():
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=8106,
            group_count=2,
            episodes_per_group=1,
            artifact_ids=("A",),
            selection_regime=AuditSelectionRegime.COVARIATE_DEPENDENT,
            selection_intercept=5.0,
            selection_risk_coefficient=0.0,
        )
    )
    result = compare_audit_validity_estimators(
        simulation.traces, simulation.manifest, _gold_audits(simulation)
    )
    estimate = result.estimates[0]

    assert estimate.model_assisted is None
    assert estimate.model_assisted_unavailable_reason is not None
    assert (
        "fewer than two selected rows" in estimate.model_assisted_unavailable_reason
        or "no selected gold audits" in estimate.model_assisted_unavailable_reason
    )


@pytest.mark.parametrize(
    ("regime", "config_kwargs"),
    [
        (
            AuditSelectionRegime.UNIFORM_RANDOM,
            {"uniform_inclusion_probability": 0.65},
        ),
        (
            AuditSelectionRegime.COVARIATE_DEPENDENT,
            {
                "selection_intercept": -0.2,
                "selection_risk_coefficient": 1.0,
            },
        ),
    ],
)
def test_model_assisted_successfully_fits_supported_selection_regimes(
    regime, config_kwargs
):
    simulation = generate_audit_selection_dataset(
        AuditSelectionSimulationConfig(
            master_seed=8110,
            group_count=80,
            episodes_per_group=1,
            artifact_ids=("A",),
            selection_regime=regime,
            **config_kwargs,
        )
    )
    result = compare_audit_validity_estimators(
        simulation.traces, simulation.manifest, _gold_audits(simulation)
    )
    estimate = result.estimates[0].model_assisted

    assert estimate is not None
    assert estimate.method == "cross_fitted_model_assisted"
    assert math.isfinite(estimate.point_estimate)
    assert estimate.standard_error is not None
    assert math.isfinite(estimate.standard_error)
    assert estimate.standard_error >= 0.0
    assert estimate.interval_95 is not None
    assert len(estimate.interval_95) == 2
    assert 0.0 <= estimate.interval_95[0] <= estimate.interval_95[1] <= 1.0

