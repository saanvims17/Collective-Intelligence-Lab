"""Parameter primitives and staged exact-likelihood components for RACE M6.6.

The module currently implements the frozen initial-state prior, shared context
and recomputation parameters, conditional observed transitions, and initial
integrity verifier/perfect-audit factors. It is not yet a unified episode
likelihood, estimator, or parameter-fitting implementation.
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
    log_probability: float = float("-inf")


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
    log_probability_factors: list[float] = []
    diagnostics: list[str] = []

    for index, artifact_id in enumerate(ARTIFACT_ORDER):
        observation = by_id[artifact_id]
        action = observation.action

        if action is RecoveryAction.PRESERVE:
            if observation.eligible:
                diagnostic = f"PRESERVE_ACTION_MARKED_ELIGIBLE:{artifact_id}"
                return TransitionEvaluation(
                    probability=0.0,
                    final_state=tuple(state),
                    diagnostics=(diagnostic,),
                    branch_count=1,
                    log_probability=float("-inf"),
                )
            if observation.attempted:
                raise LikelihoodConfigurationError(
                    f"{artifact_id}: PRESERVE cannot have an attempted outcome"
                )
            continue

        if action is not RecoveryAction.RECOMPUTE:
            raise LikelihoodConfigurationError(
                f"{artifact_id}: unsupported or unassigned recovery action"
            )

        if not observation.eligibility_evaluated:
            diagnostic = f"RECOMPUTE_ELIGIBILITY_NOT_EVALUATED:{artifact_id}"
            return TransitionEvaluation(
                probability=0.0,
                final_state=tuple(state),
                diagnostics=(diagnostic,),
                branch_count=1,
                log_probability=float("-inf"),
            )

        # The declared A -> B -> C chain uses immediate-parent gating:
        # A has no prerequisite, B requires post-action A, and C requires
        # post-action B. Earlier ancestors are not additional direct parents.
        prerequisites_valid = index == 0 or state[index - 1]
        if not prerequisites_valid:
            if observation.eligible or observation.attempted or observation.completed:
                diagnostic = f"IMPOSSIBLE_ATTEMPT_AFTER_INVALID_PREREQUISITE:{artifact_id}"
                return TransitionEvaluation(
                    probability=0.0,
                    final_state=tuple(state),
                    diagnostics=(diagnostic,),
                    branch_count=1,
                    log_probability=float("-inf"),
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
        outcome_probability = rho if outcome else 1.0 - rho
        log_probability_factors.append(
            math.log(outcome_probability) if outcome_probability > 0.0
            else float("-inf")
        )
        state[index] = outcome

    log_probability = (
        float("-inf")
        if any(value == float("-inf") for value in log_probability_factors)
        else math.fsum(log_probability_factors)
    )
    minimum_log = math.log(float.fromhex("0x0.0000000000001p-1022"))
    probability = (
        math.exp(log_probability)
        if log_probability >= minimum_log else 0.0
    )
    return TransitionEvaluation(
        probability=probability,
        final_state=tuple(state),
        diagnostics=tuple(diagnostics),
        branch_count=1,
        log_probability=log_probability,
    )

@dataclass(frozen=True, slots=True)
class VerifierParameters:
    """Artifact-specific ordinary-verifier false-acceptance/rejection rates."""
    error_rates: Mapping[str, Mapping[str, float]]

    def __post_init__(self) -> None:
        if not isinstance(self.error_rates, Mapping) or not self.error_rates:
            raise LikelihoodConfigurationError("verifier error_rates must be a non-empty mapping")
        normalized: dict[str, Mapping[str, float]] = {}
        for artifact_id, rates in self.error_rates.items():
            artifact = _name(artifact_id, "verifier artifact ID")
            if not isinstance(rates, Mapping):
                raise LikelihoodConfigurationError(f"verifier rates for {artifact} must be a mapping")
            if set(rates) != {"false_acceptance", "false_rejection"}:
                raise LikelihoodConfigurationError(
                    f"verifier rates for {artifact} must contain exactly false_acceptance and false_rejection"
                )
            normalized[artifact] = MappingProxyType({
                "false_acceptance": _probability(rates["false_acceptance"], f"alpha[{artifact}]"),
                "false_rejection": _probability(rates["false_rejection"], f"beta[{artifact}]"),
            })
        object.__setattr__(self, "error_rates", MappingProxyType(normalized))

    def validate_complete(self, *, artifact_ids: tuple[str, ...] = ARTIFACT_ORDER) -> None:
        expected, supplied = set(artifact_ids), set(self.error_rates)
        if supplied != expected:
            raise LikelihoodConfigurationError(
                "verifier artifact keys mismatch; "
                f"missing={sorted(expected - supplied)}, extra={sorted(supplied - expected)}"
            )

    def observation_probability(
        self, artifact_id: str, *, latent_valid: bool, observed_valid: bool
    ) -> float:
        try:
            rates = self.error_rates[artifact_id]
        except KeyError as exc:
            raise LikelihoodConfigurationError(
                f"missing verifier error rates for {artifact_id}"
            ) from exc
        alpha, beta = rates["false_acceptance"], rates["false_rejection"]
        if latent_valid:
            return 1.0 - beta if observed_valid else beta
        return alpha if observed_valid else 1.0 - alpha


@dataclass(frozen=True, slots=True)
class IntegrityObservationEvaluation:
    """Exact likelihood contribution from initial verifier and selected gold labels."""
    probability: float
    branch_count: int
    compatible_state_count: int
    diagnostics: tuple[str, ...] = ()
    log_probability: float = float("-inf")


def evaluate_integrity_observation_likelihood(
    trace: object,
    initial_state_parameters: InitialStateParameters,
    verifier_parameters: VerifierParameters,
    *,
    known_initial_states: Mapping[str, bool] | None = None,
    gold_audit_selection_supported: bool = False,
) -> IntegrityObservationEvaluation:
    """Marginalize initial integrity states against verifier and perfect gold labels.

    known_initial_states is an explicit evaluator-side conditioning input for
    controlled fixtures. It is never read from estimator-visible trace records.
    Gold-audit labels are accepted only when the caller explicitly attests that
    the selection design has been validated; selection probabilities are not
    modeled by this component.
    """
    from race.v2.primary_likelihood import assess_primary_likelihood_eligibility
    from race.v2.trace_schema import (
        CalibrationTrace, IntegrityLabelSource, OperationalTrace,
        validate_calibration_trace, validate_operational_trace,
    )

    if not isinstance(trace, (OperationalTrace, CalibrationTrace)):
        raise LikelihoodConfigurationError("trace must be OperationalTrace or CalibrationTrace")
    if not isinstance(initial_state_parameters, InitialStateParameters):
        raise LikelihoodConfigurationError("initial_state_parameters must be InitialStateParameters")
    if not isinstance(verifier_parameters, VerifierParameters):
        raise LikelihoodConfigurationError("verifier_parameters must be VerifierParameters")
    verifier_parameters.validate_complete()

    if known_initial_states is None:
        known: dict[str, bool] = {}
    else:
        if not isinstance(known_initial_states, Mapping):
            raise LikelihoodConfigurationError("known_initial_states must be a mapping")
        known = {}
        for artifact_id, value in known_initial_states.items():
            artifact = _name(artifact_id, "known initial-state artifact ID")
            if artifact not in ARTIFACT_ORDER:
                raise LikelihoodConfigurationError(f"unknown artifact in known_initial_states: {artifact}")
            if type(value) is not bool:
                raise LikelihoodConfigurationError(f"known initial state for {artifact} must be bool")
            known[artifact] = value

    if isinstance(trace, OperationalTrace):
        validate_operational_trace(trace)
    else:
        validate_calibration_trace(trace)

    assessment = assess_primary_likelihood_eligibility(
        trace, gold_audit_selection_supported=gold_audit_selection_supported
    )
    if not assessment.eligible:
        raise LikelihoodConfigurationError(
            "trace is outside primary likelihood support: " + ",".join(assessment.exclusion_reasons)
        )

    by_id = {item.artifact_id: item for item in trace.artifacts}
    if set(by_id) != set(ARTIFACT_ORDER):
        raise LikelihoodConfigurationError(
            "integrity observation evaluator requires exactly artifacts A, B, and C"
        )

    branch_log_probabilities: list[float] = []
    compatible_states = 0
    for state, prior_probability in initial_state_parameters.enumerate_states():
        state_by_id = dict(zip(ARTIFACT_ORDER, state))
        if any(state_by_id[artifact] is not value for artifact, value in known.items()):
            continue
        compatible_states += 1
        log_factors: list[float] = (
            [math.log(prior_probability)] if prior_probability > 0.0
            else [float("-inf")]
        )
        for artifact_id in ARTIFACT_ORDER:
            observation = by_id[artifact_id]
            latent_valid = state_by_id[artifact_id]
            if observation.initial_verification is not None:
                if observation.verification_source is not IntegrityLabelSource.STANDARD_VERIFIER:
                    raise LikelihoodConfigurationError(
                        f"{artifact_id}: only STANDARD_VERIFIER observations are supported"
                    )
                factor = verifier_parameters.observation_probability(
                    artifact_id, latent_valid=latent_valid,
                    observed_valid=observation.initial_verification,
                )
                log_factors.append(
                    math.log(factor) if factor > 0.0 else float("-inf")
                )
            if observation.gold_audit_selected and observation.gold_label is not latent_valid:
                log_factors.append(float("-inf"))
        branch_log_probabilities.append(
            float("-inf")
            if any(value == float("-inf") for value in log_factors)
            else math.fsum(log_factors)
        )

    finite_logs = [
        value for value in branch_log_probabilities
        if value != float("-inf")
    ]
    if not finite_logs:
        log_probability = float("-inf")
    else:
        maximum = max(finite_logs)
        log_probability = maximum + math.log(
            math.fsum(math.exp(value - maximum) for value in finite_logs)
        )
    minimum_log = math.log(float.fromhex("0x0.0000000000001p-1022"))
    probability = (
        math.exp(log_probability)
        if log_probability >= minimum_log else 0.0
    )

    return IntegrityObservationEvaluation(
        probability=probability,
        branch_count=len(branch_log_probabilities),
        compatible_state_count=compatible_states,
        diagnostics=(),
        log_probability=log_probability,
    )

