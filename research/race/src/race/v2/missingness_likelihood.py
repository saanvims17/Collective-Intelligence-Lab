"""Conditional recomputation likelihood with completed-but-unobserved outcomes.

This staged M6.6 component marginalizes attempted outcome values under explicit
MCAR or MNAR observation models. It does not include initial-state priors,
verifier/audit factors, context likelihood, or action-assignment likelihood.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Mapping

from race.v2.observed_likelihood import (
    ARTIFACT_ORDER,
    LikelihoodConfigurationError,
    RecomputeParameters,
    _name,
    _probability,
)
from race.v2.primary_likelihood import assess_primary_likelihood_eligibility
from race.v2.trace_schema import (
    CalibrationTrace,
    MissingnessMechanism,
    OperationalTrace,
    validate_calibration_trace,
    validate_operational_trace,
)
from race.v2.transition_engine import RecoveryAction


@dataclass(frozen=True, slots=True)
class MissingnessParameters:
    """Explicit probabilities for MCAR and/or artifact-specific MNAR outcomes.

    MCAR stores P(M=0), independent of the latent recomputation outcome.
    MNAR stores P(M=0 | R=r) separately for each artifact and Boolean r.
    MAR is deliberately not represented until observed covariates and their
    conditional observation model are specified.
    """

    mcar_probability_missing: float | None = None
    mnar_probabilities_missing: Mapping[str, Mapping[bool, float]] | None = None

    def __post_init__(self) -> None:
        if self.mcar_probability_missing is not None:
            object.__setattr__(
                self,
                "mcar_probability_missing",
                _probability(self.mcar_probability_missing, "mcar_probability_missing"),
            )
        if self.mnar_probabilities_missing is None:
            frozen = None
        else:
            if not isinstance(self.mnar_probabilities_missing, Mapping) or not self.mnar_probabilities_missing:
                raise LikelihoodConfigurationError(
                    "MNAR probabilities must be a non-empty artifact mapping"
                )
            normalized: dict[str, Mapping[bool, float]] = {}
            for artifact_id, values in self.mnar_probabilities_missing.items():
                artifact = _name(artifact_id, "MNAR artifact ID")
                if not isinstance(values, Mapping) or set(values) != {False, True}:
                    raise LikelihoodConfigurationError(
                        f"MNAR probabilities for {artifact} must define exactly False and True outcomes"
                    )
                normalized[artifact] = MappingProxyType({
                    False: _probability(values[False], f"P(M=0|{artifact},R=0)"),
                    True: _probability(values[True], f"P(M=0|{artifact},R=1)"),
                })
            frozen = MappingProxyType(normalized)
        object.__setattr__(self, "mnar_probabilities_missing", frozen)
        if self.mcar_probability_missing is None and frozen is None:
            raise LikelihoodConfigurationError(
                "at least one explicit MCAR or MNAR missingness model is required"
            )

    def supports(self, mechanism: MissingnessMechanism) -> bool:
        if mechanism is MissingnessMechanism.MCAR:
            return self.mcar_probability_missing is not None
        if mechanism is MissingnessMechanism.MNAR:
            return self.mnar_probabilities_missing is not None
        return mechanism is MissingnessMechanism.NONE

    def probability_missing(
        self, artifact_id: str, mechanism: MissingnessMechanism, outcome: bool
    ) -> float:
        if mechanism is MissingnessMechanism.MCAR:
            if self.mcar_probability_missing is None:
                raise LikelihoodConfigurationError("MCAR model parameters are not configured")
            return self.mcar_probability_missing
        if mechanism is MissingnessMechanism.MNAR:
            if self.mnar_probabilities_missing is None:
                raise LikelihoodConfigurationError("MNAR model parameters are not configured")
            try:
                return self.mnar_probabilities_missing[artifact_id][outcome]
            except KeyError as exc:
                raise LikelihoodConfigurationError(
                    f"missing MNAR probability for {artifact_id}/outcome={outcome}"
                ) from exc
        raise LikelihoodConfigurationError(
            f"no missingness probability is defined for mechanism {mechanism.value}"
        )


@dataclass(frozen=True, slots=True)
class MissingnessTransitionEvaluation:
    """Conditional likelihood and unnormalized final-state branch weights.

    Log-space fields preserve likelihood information when ordinary floating
    point probabilities underflow to zero.
    """

    probability: float
    branch_count: int
    final_state_weights: tuple[tuple[tuple[bool, bool, bool], float], ...]
    diagnostics: tuple[str, ...] = ()
    log_probability: float = float("-inf")
    final_state_log_weights: tuple[
        tuple[tuple[bool, bool, bool], float], ...
    ] = ()


def _log_factor(probability: float) -> float:
    return math.log(probability) if probability > 0.0 else float("-inf")


def _logsumexp(values: list[float]) -> float:
    if not values:
        return float("-inf")
    maximum = max(values)
    if maximum == float("-inf"):
        return maximum
    return maximum + math.log(math.fsum(math.exp(value - maximum) for value in values))


def _ordinary_probability(log_probability: float) -> float:
    if log_probability == float("-inf"):
        return 0.0
    minimum_subnormal_log = math.log(float.fromhex("0x0.0000000000001p-1022"))
    if log_probability < minimum_subnormal_log:
        return 0.0
    return math.exp(log_probability)


def evaluate_missingness_transition_likelihood(
    trace: object,
    recompute_parameters: RecomputeParameters,
    missingness_parameters: MissingnessParameters,
    *,
    exact_initial_state: tuple[bool, bool, bool],
    context_name: str,
) -> MissingnessTransitionEvaluation:
    """Evaluate A -> B -> C transitions, summing missing attempted outcomes.

    Only completed attempted recomputations are assigned Bernoulli outcomes.
    For an unobserved completed outcome r, the branch contributes
    P(R=r | artifact, context) * P(M=0 | artifact, r). For an observed outcome,
    the Bernoulli factor is multiplied by P(M=1 | artifact, r) when an explicit
    MCAR/MNAR mechanism is recorded. Blocked and unattempted operations receive
    neither an outcome nor a missingness factor.

    Branch masses are propagated in log space; ordinary probabilities and
    final-state weights are retained as convenience projections.
    """
    if not isinstance(trace, (OperationalTrace, CalibrationTrace)):
        raise LikelihoodConfigurationError(
            "trace must be OperationalTrace or CalibrationTrace"
        )
    if not isinstance(recompute_parameters, RecomputeParameters):
        raise LikelihoodConfigurationError("recompute_parameters must be RecomputeParameters")
    if not isinstance(missingness_parameters, MissingnessParameters):
        raise LikelihoodConfigurationError("missingness_parameters must be MissingnessParameters")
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

    configured = [MissingnessMechanism.NONE]
    if missingness_parameters.mcar_probability_missing is not None:
        configured.append(MissingnessMechanism.MCAR)
    if missingness_parameters.mnar_probabilities_missing is not None:
        configured.append(MissingnessMechanism.MNAR)
    assessment = assess_primary_likelihood_eligibility(
        trace, configured_missingness_mechanisms=configured
    )
    if not assessment.eligible:
        raise LikelihoodConfigurationError(
            "trace is outside primary likelihood support: "
            + ",".join(assessment.exclusion_reasons)
        )

    by_id = {item.artifact_id: item for item in trace.artifacts}
    if set(by_id) != set(ARTIFACT_ORDER):
        raise LikelihoodConfigurationError(
            "missingness evaluator requires exactly artifacts A, B, and C"
        )

    # Each branch carries a latent post-action state and its log likelihood.
    branches: list[tuple[tuple[bool, bool, bool], float]] = [
        (exact_initial_state, 0.0)
    ]
    diagnostics: list[str] = []

    for index, artifact_id in enumerate(ARTIFACT_ORDER):
        observation = by_id[artifact_id]
        next_branches: list[tuple[tuple[bool, bool, bool], float]] = []
        for state, branch_log_weight in branches:
            mutable_state = list(state)
            action = observation.action

            if action is RecoveryAction.PRESERVE:
                if observation.eligible:
                    diagnostic = f"PRESERVE_ACTION_MARKED_ELIGIBLE:{artifact_id}"
                    return MissingnessTransitionEvaluation(
                        probability=0.0,
                        branch_count=0,
                        final_state_weights=(),
                        diagnostics=(diagnostic,),
                        log_probability=float("-inf"),
                        final_state_log_weights=(),
                    )
                if observation.attempted:
                    raise LikelihoodConfigurationError(
                        f"{artifact_id}: PRESERVE cannot have an attempted outcome"
                    )
                next_branches.append((state, branch_log_weight))
                continue
            if action is not RecoveryAction.RECOMPUTE:
                raise LikelihoodConfigurationError(
                    f"{artifact_id}: unsupported or unassigned recovery action"
                )

            if not observation.eligibility_evaluated:
                diagnostic = f"RECOMPUTE_ELIGIBILITY_NOT_EVALUATED:{artifact_id}"
                return MissingnessTransitionEvaluation(
                    probability=0.0,
                    branch_count=0,
                    final_state_weights=(),
                    diagnostics=(diagnostic,),
                    log_probability=float("-inf"),
                    final_state_log_weights=(),
                )

            # The declared A -> B -> C chain uses immediate-parent gating:
            # A has no prerequisite, B requires post-action A, and C requires
            # post-action B. Earlier ancestors are not additional direct parents.
            prerequisites_valid = index == 0 or state[index - 1]
            if not prerequisites_valid:
                if observation.eligible or observation.attempted or observation.completed:
                    diagnostics.append(
                        f"IMPOSSIBLE_ATTEMPT_AFTER_INVALID_PREREQUISITE:{artifact_id}"
                    )
                    continue
                if observation.outcome_observed or observation.recompute_outcome is not None:
                    diagnostics.append(f"BLOCKED_ACTION_HAS_OUTCOME:{artifact_id}")
                    continue
                diagnostics.append(f"BLOCKED_BY_INVALID_PREREQUISITE:{artifact_id}")
                mutable_state[index] = False
                next_branches.append((tuple(mutable_state), branch_log_weight))
                continue

            if not (
                observation.eligible
                and observation.attempted
                and observation.completed
            ):
                raise LikelihoodConfigurationError(
                    f"{artifact_id}: eligible recomputation must be attempted and completed"
                )

            mechanism = observation.missingness_mechanism
            rho = recompute_parameters.success_probability(artifact_id, context_name)
            if observation.outcome_observed:
                outcome = observation.recompute_outcome
                if outcome is None:
                    raise LikelihoodConfigurationError(
                        f"{artifact_id}: observed outcome is missing its Boolean value"
                    )
                outcome_probability = rho if outcome else 1.0 - rho
                outcome_log_factor = _log_factor(outcome_probability)
                if mechanism in (MissingnessMechanism.MCAR, MissingnessMechanism.MNAR):
                    p_missing = missingness_parameters.probability_missing(
                        artifact_id, mechanism, outcome
                    )
                    outcome_log_factor += _log_factor(1.0 - p_missing)
                elif mechanism is not MissingnessMechanism.NONE:
                    raise LikelihoodConfigurationError(
                        f"{artifact_id}: unsupported missingness mechanism {mechanism.value}"
                    )
                mutable_state[index] = outcome
                next_branches.append((
                    tuple(mutable_state), branch_log_weight + outcome_log_factor
                ))
            else:
                if mechanism not in (MissingnessMechanism.MCAR, MissingnessMechanism.MNAR):
                    raise LikelihoodConfigurationError(
                        f"{artifact_id}: missing completed outcome requires MCAR or MNAR"
                    )
                for outcome in (False, True):
                    p_missing = missingness_parameters.probability_missing(
                        artifact_id, mechanism, outcome
                    )
                    outcome_probability = rho if outcome else 1.0 - rho
                    outcome_log_factor = (
                        _log_factor(outcome_probability) + _log_factor(p_missing)
                    )
                    outcome_state = list(mutable_state)
                    outcome_state[index] = outcome
                    next_branches.append((
                        tuple(outcome_state), branch_log_weight + outcome_log_factor
                    ))

        branches = next_branches
        if not branches:
            return MissingnessTransitionEvaluation(
                probability=0.0,
                branch_count=0,
                final_state_weights=(),
                diagnostics=tuple(dict.fromkeys(diagnostics)),
                log_probability=float("-inf"),
                final_state_log_weights=(),
            )

    final_state_log_weights = tuple(branches)
    log_probability = _logsumexp([weight for _, weight in branches])
    final_state_weights = tuple(
        (state, _ordinary_probability(weight)) for state, weight in branches
    )
    return MissingnessTransitionEvaluation(
        probability=_ordinary_probability(log_probability),
        branch_count=len(branches),
        final_state_weights=final_state_weights,
        diagnostics=tuple(dict.fromkeys(diagnostics)),
        log_probability=log_probability,
        final_state_log_weights=final_state_log_weights,
    )
