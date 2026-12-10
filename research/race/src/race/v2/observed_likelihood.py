"""Validated parameter primitives for the RACE M6.6 likelihood evaluator.

This module begins the exact-enumeration implementation with the frozen
three-artifact compatibility prior and one shared episode-level context.
It does not evaluate observed-data likelihoods or fit parameters.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from itertools import product
from types import MappingProxyType
from typing import Mapping


ARTIFACT_ORDER = ("A", "B", "C")
DEFAULT_CONTEXT_NAMES = ("H", "D")


class LikelihoodConfigurationError(ValueError):
    """A likelihood parameter record is incomplete or invalid."""


def _probability(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise LikelihoodConfigurationError(f"{name} must be a numeric probability")
    result = float(value)
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise LikelihoodConfigurationError(
            f"{name} must be finite and between 0 and 1"
        )
    return result


def _name(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LikelihoodConfigurationError(
            f"{field_name} must be a non-empty string"
        )
    return value


@dataclass(frozen=True, slots=True)
class InitialStateParameters:
    """M6.5-compatible joint prior for A/B and independent validity of C."""

    q: float
    p_c_valid: float = 0.9

    def __post_init__(self) -> None:
        q = _probability(self.q, "q")
        if not 0.8 <= q <= 0.9:
            raise LikelihoodConfigurationError("q must be in the interval [0.8, 0.9]")
        object.__setattr__(self, "q", q)
        object.__setattr__(
            self, "p_c_valid", _probability(self.p_c_valid, "p_c_valid")
        )

    def state_probability(self, state: tuple[bool, bool, bool]) -> float:
        """Return P(S_A=a, S_B=b, S_C=c) for one Boolean state tuple."""
        if (
            not isinstance(state, tuple)
            or len(state) != 3
            or any(type(value) is not bool for value in state)
        ):
            raise LikelihoodConfigurationError(
                "state must be a three-element tuple of bool values (A, B, C)"
            )
        a, b, c = state
        if a and b:
            ab_probability = self.q
        elif a or b:
            ab_probability = 0.9 - self.q
        else:
            ab_probability = self.q - 0.8
        c_probability = self.p_c_valid if c else 1.0 - self.p_c_valid
        return ab_probability * c_probability

    def enumerate_states(self) -> tuple[tuple[tuple[bool, bool, bool], float], ...]:
        """Enumerate all eight initial states in deterministic Boolean order."""
        states = tuple(
            (state, self.state_probability(state))
            for state in product((False, True), repeat=3)
        )
        total = math.fsum(probability for _, probability in states)
        if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=1e-12):
            raise LikelihoodConfigurationError(
                f"initial-state prior is not normalized (sum={total!r})"
            )
        return states


@dataclass(frozen=True, slots=True)
class ContextParameters:
    """One shared execution context drawn once for an entire episode."""

    mu: float
    context_names: tuple[str, str] = DEFAULT_CONTEXT_NAMES

    def __post_init__(self) -> None:
        object.__setattr__(self, "mu", _probability(self.mu, "mu"))
        names = tuple(self.context_names)
        if len(names) != 2:
            raise LikelihoodConfigurationError(
                "context_names must contain exactly two names"
            )
        normalized = tuple(_name(value, "context name") for value in names)
        if len(set(normalized)) != 2:
            raise LikelihoodConfigurationError(
                "context_names must contain two distinct names"
            )
        object.__setattr__(self, "context_names", normalized)

    def probabilities(self) -> tuple[tuple[str, float], tuple[str, float]]:
        """Return (H-like context, degraded context) probabilities in order."""
        first, second = self.context_names
        return ((first, self.mu), (second, 1.0 - self.mu))


@dataclass(frozen=True, slots=True)
class RecomputeParameters:
    """Artifact-by-context recomputation success probabilities."""

    probabilities: Mapping[str, Mapping[str, float]]

    def __post_init__(self) -> None:
        if not isinstance(self.probabilities, Mapping) or not self.probabilities:
            raise LikelihoodConfigurationError(
                "recompute probabilities must be a non-empty mapping"
            )
        normalized: dict[str, Mapping[str, float]] = {}
        for artifact_id, context_table in self.probabilities.items():
            artifact = _name(artifact_id, "artifact ID")
            if not isinstance(context_table, Mapping) or not context_table:
                raise LikelihoodConfigurationError(
                    f"recompute probabilities for {artifact} must be a non-empty mapping"
                )
            values: dict[str, float] = {}
            for context_name, probability in context_table.items():
                context = _name(context_name, "context name")
                if context in values:
                    raise LikelihoodConfigurationError(
                        f"duplicate context {context!r} for artifact {artifact}"
                    )
                values[context] = _probability(
                    probability, f"rho[{artifact},{context}]"
                )
            normalized[artifact] = MappingProxyType(values)
        object.__setattr__(self, "probabilities", MappingProxyType(normalized))

    def success_probability(self, artifact_id: str, context_name: str) -> float:
        """Return rho for an artifact/context pair; never invent a default."""
        try:
            return self.probabilities[artifact_id][context_name]
        except KeyError as exc:
            raise LikelihoodConfigurationError(
                f"missing recompute probability for {artifact_id}/{context_name}"
            ) from exc

    def validate_complete(
        self,
        *,
        artifact_ids: tuple[str, ...] = ARTIFACT_ORDER,
        context_names: tuple[str, str] = DEFAULT_CONTEXT_NAMES,
    ) -> None:
        """Require an explicit probability for every required pair."""
        expected_artifacts = set(artifact_ids)
        supplied_artifacts = set(self.probabilities)
        if supplied_artifacts != expected_artifacts:
            missing = sorted(expected_artifacts - supplied_artifacts)
            extra = sorted(supplied_artifacts - expected_artifacts)
            raise LikelihoodConfigurationError(
                f"recompute artifact keys mismatch; missing={missing}, extra={extra}"
            )
        expected_contexts = set(context_names)
        for artifact_id in artifact_ids:
            supplied_contexts = set(self.probabilities[artifact_id])
            if supplied_contexts != expected_contexts:
                missing = sorted(expected_contexts - supplied_contexts)
                extra = sorted(supplied_contexts - expected_contexts)
                raise LikelihoodConfigurationError(
                    f"recompute context keys mismatch for {artifact_id}; "
                    f"missing={missing}, extra={extra}"
                )

@dataclass(frozen=True, slots=True)
class TransitionEvaluation:
    """Conditional transition likelihood for one fully observed episode path."""

    probability: float
    final_state: tuple[bool, bool, bool]
    diagnostics: tuple[str, ...] = ()
    branch_count: int = 1


def evaluate_transition_likelihood(
    trace: object,
    recompute_parameters: RecomputeParameters,
    *,
    exact_initial_state: tuple[bool, bool, bool],
    context_name: str,
) -> TransitionEvaluation:
    """Evaluate observed A -> B -> C transitions conditional on initial state/context.

    This first transition-only evaluator supports completed, observed recompute
    outcomes and deterministic prerequisite blocking. It deliberately excludes
    verifier, context-observation, missingness, audit, and action-assignment
    factors. Exact initial state is an evaluator-only fixture input and must
    never be added to estimator-visible trace records.
    """
    from race.v2.primary_likelihood import assess_primary_likelihood_eligibility
    from race.v2.trace_schema import (
        CalibrationTrace,
        OperationalTrace,
        validate_calibration_trace,
        validate_operational_trace,
    )
    from race.v2.transition_engine import RecoveryAction

    if not isinstance(trace, (OperationalTrace, CalibrationTrace)):
        raise LikelihoodConfigurationError(
            "trace must be OperationalTrace or CalibrationTrace"
        )
    if (
        not isinstance(exact_initial_state, tuple)
        or len(exact_initial_state) != 3
        or any(type(value) is not bool for value in exact_initial_state)
    ):
        raise LikelihoodConfigurationError(
            "exact_initial_state must be a three-element tuple of bool values (A, B, C)"
        )
    _name(context_name, "context_name")
    recompute_parameters.validate_complete()

    if isinstance(trace, OperationalTrace):
        validate_operational_trace(trace)
    else:
        validate_calibration_trace(trace)

    assessment = assess_primary_likelihood_eligibility(trace)
    if not assessment.eligible:
        raise LikelihoodConfigurationError(
            "trace is outside primary likelihood support: "
            + ",".join(assessment.exclusion_reasons)
        )

    by_id = {item.artifact_id: item for item in trace.artifacts}
    if set(by_id) != set(ARTIFACT_ORDER):
        raise LikelihoodConfigurationError(
            "transition evaluator requires exactly artifacts A, B, and C"
        )

    state = list(exact_initial_state)
    probability_factors: list[float] = []
    diagnostics: list[str] = []

    for index, artifact_id in enumerate(ARTIFACT_ORDER):
        observation = by_id[artifact_id]
        action = observation.action

        if action is RecoveryAction.PRESERVE:
            if observation.attempted:
                raise LikelihoodConfigurationError(
                    f"{artifact_id}: PRESERVE cannot have an attempted outcome"
                )
            continue

        if action is not RecoveryAction.RECOMPUTE:
            raise LikelihoodConfigurationError(
                f"{artifact_id}: unsupported or unassigned recovery action"
            )

        prerequisites_valid = all(state[:index])
        if not prerequisites_valid:
            if observation.eligible or observation.attempted or observation.completed:
                diagnostic = f"IMPOSSIBLE_ATTEMPT_AFTER_INVALID_PREREQUISITE:{artifact_id}"
                return TransitionEvaluation(
                    probability=0.0,
                    final_state=tuple(state),
                    diagnostics=(diagnostic,),
                    branch_count=1,
                )
            if observation.outcome_observed or observation.recompute_outcome is not None:
                diagnostic = f"BLOCKED_ACTION_HAS_OUTCOME:{artifact_id}"
                return TransitionEvaluation(
                    probability=0.0,
                    final_state=tuple(state),
                    diagnostics=(diagnostic,),
                    branch_count=1,
                )
            state[index] = False
            diagnostics.append(f"BLOCKED_BY_INVALID_PREREQUISITE:{artifact_id}")
            continue

        if not (
            observation.eligible
            and observation.attempted
            and observation.completed
            and observation.outcome_observed
            and observation.recompute_outcome is not None
        ):
            raise LikelihoodConfigurationError(
                f"{artifact_id}: eligible recomputation requires an attempted, "
                "completed, observed outcome in this transition-only milestone"
            )

        rho = recompute_parameters.success_probability(artifact_id, context_name)
        outcome = observation.recompute_outcome
        probability_factors.append(rho if outcome else 1.0 - rho)
        state[index] = outcome

    probability = math.prod(probability_factors)
    return TransitionEvaluation(
        probability=probability,
        final_state=tuple(state),
        diagnostics=tuple(diagnostics),
        branch_count=1,
    )

