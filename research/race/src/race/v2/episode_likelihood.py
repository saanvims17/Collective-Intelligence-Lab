"""Unified exact observed-data likelihood for one RACE v2 episode.

This evaluator enumerates initial integrity states and one shared execution
context, then evaluates the sequential A -> B -> C transition path within each
latent branch. It is a finite-sum evaluator, not an estimator or optimizer.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Mapping

from race.v2.context_likelihood import (
    TelemetryParameters,
    evaluate_context_observation_likelihood,
)
from race.v2.missingness_likelihood import (
    MissingnessParameters,
    evaluate_missingness_transition_likelihood,
)
from race.v2.observed_likelihood import (
    ARTIFACT_ORDER,
    ContextParameters,
    InitialStateParameters,
    LikelihoodConfigurationError,
    RecomputeParameters,
    VerifierParameters,
    _probability,
)
from race.v2.primary_likelihood import assess_primary_likelihood_eligibility
from race.v2.trace_schema import (
    CalibrationTrace,
    IntegrityLabelSource,
    MissingnessMechanism,
    OperationalTrace,
    validate_calibration_trace,
    validate_operational_trace,
)
from race.v2.transition_engine import RecoveryAction
from race.v2.observed_likelihood import evaluate_transition_likelihood


@dataclass(frozen=True, slots=True)
class LikelihoodConfiguration:
    """All explicit parameters required by the first unified likelihood."""

    initial_state: InitialStateParameters
    context: ContextParameters
    recompute: RecomputeParameters
    verifier: VerifierParameters
    telemetry: TelemetryParameters | None = None
    missingness: MissingnessParameters | None = None
    assume_conditional_independence_with_direct_label: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.initial_state, InitialStateParameters):
            raise LikelihoodConfigurationError("initial_state must be InitialStateParameters")
        if not isinstance(self.context, ContextParameters):
            raise LikelihoodConfigurationError("context must be ContextParameters")
        if not isinstance(self.recompute, RecomputeParameters):
            raise LikelihoodConfigurationError("recompute must be RecomputeParameters")
        if not isinstance(self.verifier, VerifierParameters):
            raise LikelihoodConfigurationError("verifier must be VerifierParameters")
        if self.telemetry is not None and not isinstance(self.telemetry, TelemetryParameters):
            raise LikelihoodConfigurationError("telemetry must be TelemetryParameters or None")
        if self.missingness is not None and not isinstance(self.missingness, MissingnessParameters):
            raise LikelihoodConfigurationError("missingness must be MissingnessParameters or None")
        if type(self.assume_conditional_independence_with_direct_label) is not bool:
            raise LikelihoodConfigurationError(
                "assume_conditional_independence_with_direct_label must be bool"
            )
        self.recompute.validate_complete(context_names=self.context.context_names)
        self.verifier.validate_complete()


@dataclass(frozen=True, slots=True)
class EpisodeLikelihoodEvaluation:
    """Episode likelihood with conditional and optional joint-action quantities."""

    probability: float
    log_probability: float
    conditional_probability: float
    action_assignment_probability: float
    branch_count: int
    diagnostics: tuple[str, ...] = ()


def _validate_exact_state(
    state: tuple[bool, bool, bool] | None,
) -> tuple[bool, bool, bool] | None:
    if state is None:
        return None
    if (
        not isinstance(state, tuple)
        or len(state) != 3
        or any(type(value) is not bool for value in state)
    ):
        raise LikelihoodConfigurationError(
            "exact_initial_state must be a three-element tuple of bool values (A, B, C)"
        )
    return state


def _initial_observation_log_factor(
    trace: OperationalTrace | CalibrationTrace,
    state: tuple[bool, bool, bool],
    verifier: VerifierParameters,
) -> float:
    """Return the initial-observation factor in log space."""
    by_id = {item.artifact_id: item for item in trace.artifacts}
    log_factors: list[float] = []
    for index, artifact_id in enumerate(ARTIFACT_ORDER):
        observation = by_id[artifact_id]
        latent_valid = state[index]
        if observation.initial_verification is not None:
            if observation.verification_source is not IntegrityLabelSource.STANDARD_VERIFIER:
                raise LikelihoodConfigurationError(
                    f"{artifact_id}: only STANDARD_VERIFIER initial observations are supported"
                )
            factor = verifier.observation_probability(
                artifact_id, latent_valid=latent_valid,
                observed_valid=observation.initial_verification,
            )
            if factor == 0.0:
                return float("-inf")
            log_factors.append(math.log(factor))
        if observation.gold_audit_selected:
            if observation.gold_label is not latent_valid:
                return float("-inf")
    return math.fsum(log_factors)


def _logsumexp(values: list[float]) -> float:
    """Stable log(sum(exp(values))); returns -inf for an empty/zero sum."""
    finite = [value for value in values if value != float("-inf")]
    if not finite:
        return float("-inf")
    maximum = max(finite)
    return maximum + math.log(math.fsum(math.exp(value - maximum) for value in finite))


def _action_assignment_log_factor(
    trace: OperationalTrace | CalibrationTrace,
) -> float:
    """Return the randomized action-assignment factor in log space."""
    if not trace.action_policy.assignment_probabilities_recorded:
        raise LikelihoodConfigurationError(
            "ACTION_ASSIGNMENT_PROBABILITIES_NOT_RECORDED"
        )
    if trace.action_policy.assignment_regime.value != "randomized":
        raise LikelihoodConfigurationError(
            "ACTION_ASSIGNMENT_REGIME_NOT_SUPPORTED_FOR_JOINT_FACTOR"
        )
    log_probabilities: list[float] = []
    for item in trace.artifacts:
        if not item.action_assigned or item.action is None:
            raise LikelihoodConfigurationError(
                "PARTIAL_ACTION_ASSIGNMENT_NOT_SUPPORTED"
            )
        if item.action_assignment_probability is None:
            raise LikelihoodConfigurationError(
                f"{item.artifact_id}: action assignment probability is missing"
            )
        probability = _probability(
            item.action_assignment_probability,
            f"action_assignment_probability[{item.artifact_id}]",
        )
        if probability == 0.0:
            return float("-inf")
        log_probabilities.append(math.log(probability))
    return math.fsum(log_probabilities)


def _ordinary_probability_from_log(log_probability: float) -> float:
    """Project a log probability to float without corrupting its log value."""
    if log_probability == float("-inf"):
        return 0.0
    minimum_subnormal_log = math.log(float.fromhex("0x0.0000000000001p-1022"))
    if log_probability < minimum_subnormal_log:
        return 0.0
    return math.exp(log_probability)


def evaluate_episode_likelihood(
    trace: object,
    configuration: LikelihoodConfiguration,
    *,
    exact_initial_state: tuple[bool, bool, bool] | None = None,
    include_action_assignment: bool = False,
    action_assignment_factorization_supported: bool = False,
    gold_audit_selection_supported: bool = False,
) -> EpisodeLikelihoodEvaluation:
    """Evaluate one episode by exact finite summation over hidden states/context.

    exact_initial_state is an evaluator-only controlled-fixture restriction. Its
    prior mass is retained; it is never read from or written into the trace.
    With None, all eight initial states are marginalized. The shared context is
    marginalized only after each context-specific transition likelihood has
    been multiplied into that same branch. The optional product of marginal
    action propensities is permitted only when the caller attests that the
    randomized artifact assignments factorize jointly; randomized assignment
    alone does not establish this independence. The gold-audit support flag is
    only an eligibility attestation; this evaluator does not model audit
    selection probabilities or correct informative audit sampling.
    """
    if not isinstance(trace, (OperationalTrace, CalibrationTrace)):
        raise LikelihoodConfigurationError(
            "trace must be OperationalTrace or CalibrationTrace"
        )
    if not isinstance(configuration, LikelihoodConfiguration):
        raise LikelihoodConfigurationError(
            "configuration must be LikelihoodConfiguration"
        )
    exact_state = _validate_exact_state(exact_initial_state)
    if type(include_action_assignment) is not bool:
        raise LikelihoodConfigurationError("include_action_assignment must be bool")
    if type(action_assignment_factorization_supported) is not bool:
        raise LikelihoodConfigurationError(
            "action_assignment_factorization_supported must be bool"
        )
    if type(gold_audit_selection_supported) is not bool:
        raise LikelihoodConfigurationError("gold_audit_selection_supported must be bool")

    if isinstance(trace, OperationalTrace):
        validate_operational_trace(trace)
    else:
        validate_calibration_trace(trace)

    configured_missingness = [MissingnessMechanism.NONE]
    if configuration.missingness is not None:
        if configuration.missingness.mcar_probability_missing is not None:
            configured_missingness.append(MissingnessMechanism.MCAR)
        if configuration.missingness.mnar_probabilities_missing is not None:
            configured_missingness.append(MissingnessMechanism.MNAR)
    assessment = assess_primary_likelihood_eligibility(
        trace,
        configured_missingness_mechanisms=configured_missingness,
        gold_audit_selection_supported=gold_audit_selection_supported,
    )
    if not assessment.eligible:
        raise LikelihoodConfigurationError(
            "trace is outside primary likelihood support: "
            + ",".join(assessment.exclusion_reasons)
        )

    by_id = {item.artifact_id: item for item in trace.artifacts}
    if set(by_id) != set(ARTIFACT_ORDER):
        raise LikelihoodConfigurationError(
            "episode evaluator requires exactly artifacts A, B, and C"
        )
    if configuration.missingness is None:
        for item in trace.artifacts:
            if item.attempted and item.completed and (
                item.missingness_mechanism in (
                    MissingnessMechanism.MCAR, MissingnessMechanism.MNAR
                )
            ):
                raise LikelihoodConfigurationError(
                    "RECORDED_MISSINGNESS_MECHANISM_REQUIRES_CONFIGURED_MODEL"
                )

    context_result = evaluate_context_observation_likelihood(
        trace, configuration.context, configuration.telemetry,
        assume_conditional_independence_with_direct_label=(
            configuration.assume_conditional_independence_with_direct_label
        ),
    )

    initial_states = configuration.initial_state.enumerate_states()
    if exact_state is not None:
        initial_states = tuple(
            (state, probability)
            for state, probability in initial_states if state == exact_state
        )

    branch_log_terms: list[float] = []
    diagnostics: list[str] = []
    zero_support_diagnostics: list[str] = []
    branch_count = 0
    for state, state_prior in initial_states:
        observation_log_factor = _initial_observation_log_factor(
            trace, state, configuration.verifier
        )
        if observation_log_factor == float("-inf"):
            # The state is still an evaluated latent branch; it contributes zero.
            branch_count += len(context_result.context_weights)
            continue
        for context_name, context_log_weight in context_result.context_log_weights:
            if context_log_weight == float("-inf"):
                branch_count += 1
                continue
            if configuration.missingness is None:
                transition = evaluate_transition_likelihood(
                    trace, configuration.recompute,
                    exact_initial_state=state, context_name=context_name,
                )
            else:
                transition = evaluate_missingness_transition_likelihood(
                    trace, configuration.recompute, configuration.missingness,
                    exact_initial_state=state, context_name=context_name,
                )
            branch_count += max(transition.branch_count, 1)
            transition_log_probability = getattr(
                transition, "log_probability",
                math.log(transition.probability)
                if transition.probability > 0.0 else float("-inf"),
            )
            if transition_log_probability == float("-inf"):
                zero_support_diagnostics.extend(transition.diagnostics)
            else:
                diagnostics.extend(transition.diagnostics)
            if state_prior == 0.0 or transition_log_probability == float("-inf"):
                branch_log_terms.append(float("-inf"))
            else:
                branch_log_terms.append(
                    math.log(state_prior)
                    + observation_log_factor
                    + context_log_weight
                    + transition_log_probability
                )

    log_conditional_probability = _logsumexp(branch_log_terms)
    conditional_probability = _ordinary_probability_from_log(
        log_conditional_probability
    )
    if log_conditional_probability != float("-inf"):
        diagnostics.extend(
            f"ZERO_SUPPORT_LATENT_BRANCH:{item}"
            for item in zero_support_diagnostics
        )
    else:
        # If every supported latent branch has zero mass, retain the original
        # diagnostic so callers can identify the episode-level support failure.
        diagnostics.extend(zero_support_diagnostics)

    action_log_probability = (
        _action_assignment_log_factor(trace)
        if include_action_assignment else 0.0
    )
    if include_action_assignment and not action_assignment_factorization_supported:
        raise LikelihoodConfigurationError(
            "ACTION_ASSIGNMENT_FACTORIZATION_NOT_ATTESTED"
        )
    action_probability = _ordinary_probability_from_log(action_log_probability)
    log_probability = (
        log_conditional_probability + action_log_probability
        if log_conditional_probability != float("-inf")
        and action_log_probability != float("-inf")
        else float("-inf")
    )
    probability = _ordinary_probability_from_log(log_probability)
    return EpisodeLikelihoodEvaluation(
        probability=probability,
        log_probability=log_probability,
        conditional_probability=conditional_probability,
        action_assignment_probability=action_probability,
        branch_count=branch_count,
        diagnostics=tuple(dict.fromkeys(diagnostics)),
    )
