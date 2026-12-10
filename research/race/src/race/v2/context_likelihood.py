"""Explicit context observation and telemetry likelihood factors for RACE M6.6."""
from __future__ import annotations

from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Mapping

from race.v2.observed_likelihood import (
    DEFAULT_CONTEXT_NAMES,
    ContextParameters,
    LikelihoodConfigurationError,
    _name,
    _probability,
)
from race.v2.trace_schema import (
    CalibrationTrace,
    ContextObservationMode,
    OperationalTrace,
)


@dataclass(frozen=True, slots=True)
class TelemetryParameters:
    """Binary sensor models: P(x=1|H-like context) and P(x=1|D-like context).

    Each sensor field explicitly supplies P(observed=1 | context) for every
    context. For the standard H/D interpretation these are the sensitivity
    under H and false-positive rate under D, respectively.
    """

    binary_sensor_models: Mapping[str, Mapping[str, float]]

    def __post_init__(self) -> None:
        if not isinstance(self.binary_sensor_models, Mapping) or not self.binary_sensor_models:
            raise LikelihoodConfigurationError(
                "binary_sensor_models must be a non-empty mapping"
            )
        normalized: dict[str, Mapping[str, float]] = {}
        for field_name, context_models in self.binary_sensor_models.items():
            field = _name(field_name, "telemetry field")
            if not isinstance(context_models, Mapping) or not context_models:
                raise LikelihoodConfigurationError(
                    f"telemetry models for {field} must be a non-empty mapping"
                )
            contexts: dict[str, float] = {}
            for context_name, probability in context_models.items():
                context = _name(context_name, "telemetry context")
                contexts[context] = _probability(
                    probability, f"P(telemetry=1|{field},{context})"
                )
            normalized[field] = MappingProxyType(contexts)
        object.__setattr__(self, "binary_sensor_models", MappingProxyType(normalized))

    def validate_complete(
        self, *, context_names: tuple[str, str] = DEFAULT_CONTEXT_NAMES
    ) -> None:
        expected = set(context_names)
        for field, contexts in self.binary_sensor_models.items():
            if set(contexts) != expected:
                raise LikelihoodConfigurationError(
                    f"telemetry context keys mismatch for {field}; "
                    f"missing={sorted(expected - set(contexts))}, "
                    f"extra={sorted(set(contexts) - expected)}"
                )

    def observation_probability(
        self, field: str, context_name: str, observed_value: bool,
    ) -> float:
        try:
            p_one = self.binary_sensor_models[field][context_name]
        except KeyError as exc:
            raise LikelihoodConfigurationError(
                f"missing telemetry sensor model for {field}/{context_name}"
            ) from exc
        if type(observed_value) is not bool:
            raise LikelihoodConfigurationError(
                f"telemetry observation {field} must be bool"
            )
        return p_one if observed_value else 1.0 - p_one


@dataclass(frozen=True, slots=True)
class ContextObservationEvaluation:
    """Context-prior-weighted measurement contribution, retaining context branches."""

    probability: float
    log_probability: float
    context_weights: tuple[tuple[str, float], ...]
    context_log_weights: tuple[tuple[str, float], ...]
    branch_count: int
    diagnostics: tuple[str, ...] = ()


def evaluate_context_observation_likelihood(
    trace: object,
    context_parameters: ContextParameters,
    telemetry_parameters: TelemetryParameters | None,
    *,
    assume_conditional_independence_with_direct_label: bool = False,
) -> ContextObservationEvaluation:
    """Evaluate the declared context observation mode without collapsing branches.

    Returns prior-weighted context branch contributions. A later episode
    evaluator must multiply each branch by that context's transition likelihood
    before summing; multiplying this marginal by a separately marginalized
    transition likelihood would incorrectly break the shared-context model.

    DIRECT plus telemetry, and labelled PARTIAL_LABELS plus telemetry, require
    the caller to explicitly attest conditional independence of the sensor
    measurement and direct label given context. No such assumption is implicit.
    """
    from race.v2.trace_schema import validate_calibration_trace, validate_operational_trace

    if not isinstance(trace, (OperationalTrace, CalibrationTrace)):
        raise LikelihoodConfigurationError(
            "trace must be OperationalTrace or CalibrationTrace"
        )
    if not isinstance(context_parameters, ContextParameters):
        raise LikelihoodConfigurationError("context_parameters must be ContextParameters")
    contexts = context_parameters.context_names
    if telemetry_parameters is not None:
        if not isinstance(telemetry_parameters, TelemetryParameters):
            raise LikelihoodConfigurationError(
                "telemetry_parameters must be TelemetryParameters or None"
            )
        telemetry_parameters.validate_complete(context_names=contexts)

    if isinstance(trace, OperationalTrace):
        validate_operational_trace(trace)
    else:
        validate_calibration_trace(trace)

    mode = trace.context_observation_mode
    telemetry = trace.telemetry
    telemetry_observed = trace.telemetry_observed
    has_telemetry = telemetry_observed

    if mode is ContextObservationMode.LATENT:
        if has_telemetry or telemetry_parameters is not None:
            raise LikelihoodConfigurationError(
                "LATENT_CONTEXT_MUST_NOT_HAVE_TELEMETRY_MODEL"
            )
    elif mode is ContextObservationMode.NOISY_TELEMETRY:
        if telemetry_parameters is None:
            raise LikelihoodConfigurationError("NOISY_TELEMETRY_MODEL_REQUIRED")
    elif mode is ContextObservationMode.DIRECT:
        if has_telemetry and not assume_conditional_independence_with_direct_label:
            raise LikelihoodConfigurationError(
                "DIRECT_TELEMETRY_JOINT_MODEL_UNDECLARED"
            )
        if has_telemetry and telemetry_parameters is None:
            raise LikelihoodConfigurationError("DIRECT_TELEMETRY_MODEL_REQUIRED")
        if not has_telemetry and telemetry_parameters is not None:
            raise LikelihoodConfigurationError(
                "UNUSED_TELEMETRY_PARAMETERS_FOR_DIRECT_MODE"
            )
    elif mode is ContextObservationMode.PARTIAL_LABELS:
        if has_telemetry and telemetry_parameters is None:
            raise LikelihoodConfigurationError(
                "PARTIAL_LABEL_TELEMETRY_MODEL_REQUIRED"
            )
        if not has_telemetry and telemetry_parameters is not None:
            raise LikelihoodConfigurationError(
                "UNUSED_TELEMETRY_PARAMETERS_FOR_PARTIAL_LABELS"
            )
        if trace.observed_context_label is not None and has_telemetry:
            if not assume_conditional_independence_with_direct_label:
                raise LikelihoodConfigurationError(
                    "PARTIAL_LABEL_TELEMETRY_JOINT_MODEL_UNDECLARED"
                )
    else:
        raise LikelihoodConfigurationError(f"unsupported context observation mode: {mode}")

    if has_telemetry:
        observed_fields = set(telemetry)
        modeled_fields = set(telemetry_parameters.binary_sensor_models)
        if observed_fields != modeled_fields:
            raise LikelihoodConfigurationError(
                "telemetry field keys mismatch; "
                f"missing_models={sorted(observed_fields - modeled_fields)}, "
                f"unused_models={sorted(modeled_fields - observed_fields)}"
            )
        if any(type(value) is not bool for value in telemetry.values()):
            raise LikelihoodConfigurationError("all telemetry observations must be bool")

    probabilities = dict(context_parameters.probabilities())
    label = trace.observed_context_label
    weighted: list[tuple[str, float]] = []
    log_weighted: list[tuple[str, float]] = []
    for context_name in contexts:
        context_prior = probabilities[context_name]
        if mode in (ContextObservationMode.DIRECT, ContextObservationMode.PARTIAL_LABELS):
            label_factor = 1.0 if label is None or label == context_name else 0.0
        else:
            label_factor = 1.0

        log_telemetry_factor = 0.0
        if has_telemetry:
            for field, value in telemetry.items():
                factor = telemetry_parameters.observation_probability(
                    field, context_name, value
                )
                if factor == 0.0:
                    log_telemetry_factor = float("-inf")
                    break
                log_telemetry_factor += math.log(factor)
        log_weight = (
            math.log(context_prior) + log_telemetry_factor
            if context_prior > 0.0 and label_factor > 0.0
            else float("-inf")
        )
        log_weighted.append((context_name, log_weight))
        minimum_subnormal_log = math.log(float.fromhex("0x0.0000000000001p-1022"))
        weight = (
            math.exp(log_weight)
            if log_weight >= minimum_subnormal_log
            else 0.0
        )
        weighted.append((context_name, weight))

    log_probability = _logsumexp([value for _, value in log_weighted])
    minimum_subnormal_log = math.log(float.fromhex("0x0.0000000000001p-1022"))
    probability = (
        math.exp(log_probability)
        if log_probability >= minimum_subnormal_log
        else 0.0
    )
    return ContextObservationEvaluation(
        probability=probability,
        log_probability=log_probability,
        context_weights=tuple(weighted),
        context_log_weights=tuple(log_weighted),
        branch_count=len(weighted),
        diagnostics=(),
    )


def _logsumexp(values: list[float]) -> float:
    """Stable log(sum(exp(values))); returns -inf for a zero or empty sum."""
    finite = [value for value in values if value != float("-inf")]
    if not finite:
        return float("-inf")
    maximum = max(finite)
    return maximum + math.log(math.fsum(math.exp(value - maximum) for value in finite))
