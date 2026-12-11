"""F8 tests for explicit context-label and telemetry likelihood factors."""
from datetime import datetime, timezone
import math

import pytest

from race.v2.context_likelihood import (
    TelemetryParameters,
    evaluate_context_observation_likelihood,
)
from race.v2.observed_likelihood import ContextParameters, LikelihoodConfigurationError
from race.v2.trace_schema import (
    ActionAssignmentRegime,
    ArtifactObservation,
    ContextObservationMode,
    EpisodeMetadata,
    IntegrityLabelSource,
    OperationalTrace,
    RecoveryActionRecord,
)


def _trace(mode, *, label=None, telemetry=None, telemetry_observed=False):
    artifacts = tuple(
        ArtifactObservation(
            artifact_id=artifact_id,
            initial_verification=None,
            verification_source=IntegrityLabelSource.STANDARD_VERIFIER,
        )
        for artifact_id in ("A", "B", "C")
    )
    return OperationalTrace(
        metadata=EpisodeMetadata(
            episode_id="context-e1", group_id="context-g1",
            timestamp=datetime(2026, 12, 10, tzinfo=timezone.utc),
            graph_id="A_to_B_to_C", graph_version="1",
            observation_schema_version="1.0", policy_version="policy-v1",
            missingness_config_id="none",
        ),
        telemetry=telemetry or {},
        telemetry_observed=telemetry_observed,
        context_observation_mode=mode,
        observed_context_label=label,
        artifacts=artifacts,
        action_policy=RecoveryActionRecord(
            policy_id="policy-v1", assignment_probabilities_recorded=False,
            assignment_regime=ActionAssignmentRegime.HISTORICAL_POLICY,
        ),
    )


def _telemetry_parameters():
    return TelemetryParameters({
        "sensor": {
            "H": 0.9,
            "D": 0.2,
        },
    })


def test_f8_latent_context_marginalizes_one_shared_context_with_telemetry():
    trace = _trace(
        ContextObservationMode.NOISY_TELEMETRY,
        telemetry={"sensor": True},
        telemetry_observed=True,
    )
    result = evaluate_context_observation_likelihood(
        trace, ContextParameters(mu=0.6), _telemetry_parameters(),
    )
    assert result.probability == pytest.approx(0.62)
    assert result.context_weights == (("H", pytest.approx(0.54)),
                                      ("D", pytest.approx(0.08)))
    assert result.branch_count == 2


def test_context_probability_projection_preserves_smallest_subnormal_boundary():
    minimum_subnormal = math.ulp(0.0)
    trace = _trace(ContextObservationMode.DIRECT, label="H")

    result = evaluate_context_observation_likelihood(
        trace, ContextParameters(mu=minimum_subnormal), None,
    )

    assert result.probability == minimum_subnormal
    assert result.context_weights[0] == ("H", minimum_subnormal)
    assert result.log_probability == math.log(minimum_subnormal)


def test_direct_context_and_telemetry_require_explicit_joint_independence_assumption():
    trace = _trace(
        ContextObservationMode.DIRECT, label="H",
        telemetry={"sensor": True}, telemetry_observed=True,
    )
    with pytest.raises(LikelihoodConfigurationError,
                       match="DIRECT_TELEMETRY_JOINT_MODEL_UNDECLARED"):
        evaluate_context_observation_likelihood(
            trace, ContextParameters(mu=0.6), _telemetry_parameters(),
        )

    result = evaluate_context_observation_likelihood(
        trace, ContextParameters(mu=0.6), _telemetry_parameters(),
        assume_conditional_independence_with_direct_label=True,
    )
    assert result.probability == pytest.approx(0.54)
    assert result.context_weights == (("H", pytest.approx(0.54)),
                                      ("D", pytest.approx(0.0)))


def test_direct_context_without_telemetry_is_an_exact_indicator():
    trace = _trace(ContextObservationMode.DIRECT, label="H")
    result = evaluate_context_observation_likelihood(
        trace, ContextParameters(mu=0.6), None,
    )
    assert result.probability == pytest.approx(0.6)
    assert result.context_weights == (("H", pytest.approx(0.6)),
                                      ("D", pytest.approx(0.0)))


def test_partial_labels_apply_exact_indicator_only_when_label_is_present():
    labelled = _trace(ContextObservationMode.PARTIAL_LABELS, label="D")
    unlabelled = _trace(ContextObservationMode.PARTIAL_LABELS)
    labelled_result = evaluate_context_observation_likelihood(
        labelled, ContextParameters(mu=0.6), None,
    )
    unlabelled_result = evaluate_context_observation_likelihood(
        unlabelled, ContextParameters(mu=0.6), None,
    )
    assert labelled_result.probability == pytest.approx(0.4)
    assert unlabelled_result.probability == pytest.approx(1.0)
    assert unlabelled_result.context_weights == (("H", pytest.approx(0.6)),
                                                  ("D", pytest.approx(0.4)))


def test_latent_mode_has_no_measurement_factor_and_rejects_telemetry_parameters():
    trace = _trace(ContextObservationMode.LATENT)
    result = evaluate_context_observation_likelihood(
        trace, ContextParameters(mu=0.6), None,
    )
    assert result.probability == pytest.approx(1.0)
    assert result.context_weights == (("H", pytest.approx(0.6)),
                                      ("D", pytest.approx(0.4)))


def test_noisy_telemetry_requires_exact_sensor_fields_and_boolean_observations():
    trace = _trace(
        ContextObservationMode.NOISY_TELEMETRY,
        telemetry={"sensor": "true"},
        telemetry_observed=True,
    )
    with pytest.raises(LikelihoodConfigurationError, match="must be bool"):
        evaluate_context_observation_likelihood(
            trace, ContextParameters(mu=0.6), _telemetry_parameters(),
        )



def test_telemetry_probabilities_are_explicit_for_each_named_context():
    trace = _trace(
        ContextObservationMode.NOISY_TELEMETRY,
        telemetry={"sensor": True},
        telemetry_observed=True,
    )
    result = evaluate_context_observation_likelihood(
        trace,
        ContextParameters(mu=0.7, context_names=("healthy", "degraded")),
        TelemetryParameters({"sensor": {"healthy": 0.8, "degraded": 0.1}}),
    )
    assert result.context_weights == (
        ("healthy", pytest.approx(0.56)),
        ("degraded", pytest.approx(0.03)),
    )
    assert result.probability == pytest.approx(0.59)


def test_telemetry_log_likelihood_remains_finite_when_sensor_product_underflows():
    trace = _trace(
        ContextObservationMode.NOISY_TELEMETRY,
        telemetry={f"sensor_{index}": True for index in range(4)},
        telemetry_observed=True,
    )
    telemetry = TelemetryParameters({
        f"sensor_{index}": {"H": 1e-200, "D": 0.5}
        for index in range(4)
    })
    result = evaluate_context_observation_likelihood(
        trace, ContextParameters(mu=1.0), telemetry,
    )
    assert result.probability == 0.0
    assert math.isfinite(result.log_probability)
    assert result.log_probability == pytest.approx(4 * math.log(1e-200))

def test_correlated_sensor_reference_exposes_independent_model_limitation():
    """Document likelihood bias when the true sensors are conditionally correlated."""
    trace = _trace(
        ContextObservationMode.NOISY_TELEMETRY,
        telemetry={"sensor_1": True, "sensor_2": True},
        telemetry_observed=True,
    )

    # The production evaluator assumes conditional independence.
    independent_model = TelemetryParameters({
        "sensor_1": {"H": 0.9, "D": 0.2},
        "sensor_2": {"H": 0.9, "D": 0.2},
    })

    result = evaluate_context_observation_likelihood(
        trace,
        ContextParameters(mu=0.6),
        independent_model,
    )

    # Hypothetical correlated data-generating process:
    # P(X1=1, X2=1 | H) = 0.80
    # P(X1=1, X2=1 | D) = 0.10
    correlated_reference = 0.6 * 0.80 + 0.4 * 0.10

    assert result.probability == pytest.approx(0.502)
    assert correlated_reference == pytest.approx(0.52)
    assert abs(result.probability - correlated_reference) == pytest.approx(0.018)
