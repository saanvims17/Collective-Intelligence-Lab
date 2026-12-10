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

    Each sensor field explicitly supplies sensitivity and false-positive rate
    for every context. The field is interpreted as a binary sensor output.
    """

    binary_sensor_models: Mapping[str, Mapping[str, Mapping[str, float]]]

    def __post_init__(self) -> None:
        if not isinstance(self.binary_sensor_models, Mapping) or not self.binary_sensor_models:
            raise LikelihoodConfigurationError(
                "binary_sensor_models must be a non-empty mapping"
            )
        normalized: dict[str, Mapping[str, Mapping[str, float]]] = {}
        for field_name, context_models in self.binary_sensor_models.items():
            field = _name(field_name, "telemetry field")
            if not isinstance(context_models, Mapping) or not context_models:
                raise LikelihoodConfigurationError(
                    f"telemetry models for {field} must be a non-empty mapping"
                )
            contexts: dict[str, Mapping[str, float]] = {}
            for context_name, rates in context_models.items():
                context = _name(context_name, "telemetry context")
                if not isinstance(rates, Mapping) or set(rates) != {
                    "sensitivity", "false_positive"
                }:
                    raise LikelihoodConfigurationError(
                        f"telemetry model {field}/{context} must contain exactly "
                        "sensitivity and false_positive"
                    )
                contexts[context] = MappingProxyType({
                    "sensitivity": _probability(
                        rates["sensitivity"], f"sensitivity[{field},{context}]"
                    ),
                    "false_positive": _probability(
                        rates["false_positive"], f"false_positive[{field},{context}]"
                    ),
                })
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
        *, context_names: tuple[str, str] = DEFAULT_CONTEXT_NAMES,
    ) -> float:
        try:
            rates = self.binary_sensor_models[field][context_name]
        except KeyError as exc:
            raise LikelihoodConfigurationError(
                f"missing telemetry sensor model for {field}/{context_name}"
            ) from exc
        if type(observed_value) is not bool:
            raise LikelihoodConfigurationError(
                f"telemetry observation {field} must be bool"
            )
        p_one = (
            rates["sensitivity"] if context_name == context_names[0]
            else rates["false_positive"]
        )
        return p_one if observed_value else 1.0 - p_one


@dataclass(frozen=True, slots=True)
class ContextObservationEvaluation:
    """Context-prior-weighted measurement contribution, retaining context branches."""

    probability: float
    context_weights: tuple[tuple[str, float], ...]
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
    for context_name in contexts:
        context_prior = probabilities[context_name]
        if mode in (ContextObservationMode.DIRECT, ContextObservationMode.PARTIAL_LABELS):
            label_factor = 1.0 if label is None or label == context_name else 0.0
        else:
            label_factor = 1.0

        telemetry_factor = 1.0
        if has_telemetry:
            telemetry_factor = math.prod(
                telemetry_parameters.observation_probability(
                    field, context_name, value, context_names=contexts
                )
                for field, value in telemetry.items()
            )
        weighted.append((
            context_name,
            context_prior * label_factor * telemetry_factor,
        ))

    return ContextObservationEvaluation(
        probability=math.fsum(value for _, value in weighted),
        context_weights=tuple(weighted),
        branch_count=len(weighted),
        diagnostics=(),
    )
