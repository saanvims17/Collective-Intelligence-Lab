"""F6-F7 regression tests for explicit missing-outcome marginalization."""
from datetime import datetime, timezone
import math

import pytest

from race.v2.missingness_likelihood import (
    MissingnessParameters,
    evaluate_missingness_transition_likelihood,
)
from race.v2.observed_likelihood import LikelihoodConfigurationError, RecomputeParameters
from race.v2.trace_schema import (
    ArtifactObservation,
    ContextObservationMode,
    EpisodeMetadata,
    IntegrityLabelSource,
    MissingnessMechanism,
    OperationalTrace,
    RecoveryActionRecord,
)
from race.v2.transition_engine import RecoveryAction


def _artifact(
    artifact_id, *, action=RecoveryAction.PRESERVE, missingness=MissingnessMechanism.NONE,
    observed_outcome=None, eligible=False, attempted=False, completed=False,
    eligibility_evaluated=True,
):
    observed = observed_outcome is not None
    return ArtifactObservation(
        artifact_id=artifact_id,
        initial_verification=True,
        verification_source=IntegrityLabelSource.STANDARD_VERIFIER,
        action=action,
        action_assigned=True,
        action_assignment_probability=0.5,
        eligibility_evaluated=eligibility_evaluated,
        eligible=eligible,
        attempted=attempted,
        completed=completed,
        recompute_outcome=observed_outcome,
        outcome_observed=observed,
        missingness_mechanism=missingness,
    )


def _trace(a, b=None, c=None):
    return OperationalTrace(
        metadata=EpisodeMetadata(
            episode_id="missing-e1", group_id="missing-g1",
            timestamp=datetime(2026, 12, 10, tzinfo=timezone.utc),
            graph_id="A_to_B_to_C", graph_version="1",
            observation_schema_version="1.0", policy_version="policy-v1",
            missingness_config_id="missingness-test-v1",
        ),
        telemetry={}, telemetry_observed=False,
        context_observation_mode=ContextObservationMode.DIRECT,
        observed_context_label="H",
        artifacts=(a, b or _artifact("B"), c or _artifact("C")),
        action_policy=RecoveryActionRecord(
            policy_id="policy-v1", assignment_probabilities_recorded=True,
        ),
    )


def _recompute_parameters():
    return RecomputeParameters({
        "A": {"H": 0.8, "D": 0.4},
        "B": {"H": 0.3, "D": 0.7},
        "C": {"H": 0.6, "D": 0.5},
    })


def test_f6_mcar_sums_over_unobserved_outcome_instead_of_treating_it_as_failure():
    trace = _trace(_artifact(
        "A", action=RecoveryAction.RECOMPUTE, missingness=MissingnessMechanism.MCAR,
        eligible=True, attempted=True, completed=True,
    ))
    result = evaluate_missingness_transition_likelihood(
        trace, _recompute_parameters(),
        MissingnessParameters(mcar_probability_missing=0.25),
        exact_initial_state=(True, True, True), context_name="H",
    )
    # Conditional on the known initial state/context: sum_r P(R=r)P(M=0)=0.25.
    assert result.probability == pytest.approx(0.25)
    assert result.branch_count == 2
    assert math.fsum(weight for _, weight in result.final_state_weights) == pytest.approx(0.25)
    assert {state[0] for state, _ in result.final_state_weights} == {False, True}


def test_f7_mnar_uses_outcome_dependent_missingness_probabilities():
    trace = _trace(_artifact(
        "A", action=RecoveryAction.RECOMPUTE, missingness=MissingnessMechanism.MNAR,
        eligible=True, attempted=True, completed=True,
    ))
    result = evaluate_missingness_transition_likelihood(
        trace, _recompute_parameters(),
        MissingnessParameters(mnar_probabilities_missing={
            "A": {False: 0.8, True: 0.2},
        }),
        exact_initial_state=(True, True, True), context_name="H",
    )
    # 0.2 * P(M=0|R=0) + 0.8 * P(M=0|R=1) = 0.32.
    assert result.probability == pytest.approx(0.32)
    assert result.branch_count == 2


def test_blocked_recomputation_has_no_outcome_or_missingness_factor():
    trace = _trace(
        _artifact("A"),
        _artifact("B", action=RecoveryAction.RECOMPUTE,
                  missingness=MissingnessMechanism.MCAR),
    )
    result = evaluate_missingness_transition_likelihood(
        trace, _recompute_parameters(),
        MissingnessParameters(mcar_probability_missing=0.25),
        exact_initial_state=(False, True, True), context_name="H",
    )
    assert result.probability == pytest.approx(1.0)
    assert result.branch_count == 1
    assert result.diagnostics == ("BLOCKED_BY_INVALID_PREREQUISITE:B",) or (
        "BLOCKED_BY_INVALID_PREREQUISITE:B" in result.diagnostics
    )


def test_c_recompute_requires_only_its_direct_parent_b():
    trace = _trace(
        _artifact("A"),
        _artifact("B"),
        _artifact("C", action=RecoveryAction.RECOMPUTE, observed_outcome=True,
                  eligible=True, attempted=True, completed=True),
    )
    result = evaluate_missingness_transition_likelihood(
        trace, _recompute_parameters(),
        MissingnessParameters(mcar_probability_missing=0.25),
        exact_initial_state=(False, True, True), context_name="H",
    )
    # C's direct prerequisite B is valid; invalid A is not a second C prerequisite.
    assert result.probability == pytest.approx(0.6)
    assert "IMPOSSIBLE_ATTEMPT_AFTER_INVALID_PREREQUISITE:C" not in result.diagnostics


def test_attempted_child_after_failed_parent_has_zero_support():
    trace = _trace(
        _artifact("A", action=RecoveryAction.RECOMPUTE, observed_outcome=False,
                  eligible=True, attempted=True, completed=True),
        _artifact("B", action=RecoveryAction.RECOMPUTE, observed_outcome=True,
                  eligible=True, attempted=True, completed=True),
    )
    result = evaluate_missingness_transition_likelihood(
        trace, _recompute_parameters(),
        MissingnessParameters(mcar_probability_missing=0.25),
        exact_initial_state=(True, True, True), context_name="H",
    )
    assert result.probability == 0.0
    assert result.branch_count == 0
    assert "IMPOSSIBLE_ATTEMPT_AFTER_INVALID_PREREQUISITE:B" in result.diagnostics


def test_unknown_and_mar_are_not_silently_mapped_to_supported_models():
    trace = _trace(_artifact(
        "A", action=RecoveryAction.RECOMPUTE, missingness=MissingnessMechanism.UNKNOWN,
        eligible=True, attempted=True, completed=True,
    ))
    with pytest.raises(LikelihoodConfigurationError, match="UNKNOWN_OUTCOME_MISSINGNESS"):
        evaluate_missingness_transition_likelihood(
            trace, _recompute_parameters(),
            MissingnessParameters(mcar_probability_missing=0.25),
            exact_initial_state=(True, True, True), context_name="H",
        )
    with pytest.raises(LikelihoodConfigurationError, match="at least one explicit"):
        MissingnessParameters()


def test_mnar_parameters_require_both_binary_outcome_probabilities():
    with pytest.raises(LikelihoodConfigurationError, match="exactly False and True"):
        MissingnessParameters(mnar_probabilities_missing={"A": {True: 0.2}})

def test_missingness_transition_log_likelihood_survives_underflowed_outcome_product():
    trace = _trace(
        _artifact("A", action=RecoveryAction.RECOMPUTE, observed_outcome=True,
                  eligible=True, attempted=True, completed=True),
        _artifact("B", action=RecoveryAction.RECOMPUTE, observed_outcome=True,
                  eligible=True, attempted=True, completed=True),
        _artifact("C", action=RecoveryAction.RECOMPUTE, observed_outcome=True,
                  eligible=True, attempted=True, completed=True),
    )
    parameters = RecomputeParameters({
        artifact: {"H": 1e-200, "D": 0.5}
        for artifact in ("A", "B", "C")
    })
    result = evaluate_missingness_transition_likelihood(
        trace, parameters, MissingnessParameters(mcar_probability_missing=0.25),
        exact_initial_state=(True, True, True), context_name="H",
    )

    assert result.probability == 0.0
    assert math.isfinite(result.log_probability)
    assert result.log_probability == pytest.approx(3 * math.log(1e-200))



def test_missingness_evaluator_rejects_preserve_action_marked_eligible_at_primary_fit_boundary():
    trace = _trace(
        _artifact("A", eligible=True),
        _artifact("B"),
        _artifact("C"),
    )

    with pytest.raises(
        LikelihoodConfigurationError,
        match="PRESERVE_ACTION_MARKED_ELIGIBLE",
    ):
        evaluate_missingness_transition_likelihood(
            trace, _recompute_parameters(),
            MissingnessParameters(mcar_probability_missing=0.25),
            exact_initial_state=(True, True, True), context_name="H",
        )



def test_blocked_missingness_recompute_requires_recorded_eligibility_evaluation():
    trace = _trace(
        _artifact("A"),
        _artifact(
            "B", action=RecoveryAction.RECOMPUTE,
            missingness=MissingnessMechanism.MCAR,
            eligibility_evaluated=False,
        ),
    )

    with pytest.raises(
        LikelihoodConfigurationError,
        match="RECOMPUTE_ELIGIBILITY_NOT_EVALUATED",
    ):
        evaluate_missingness_transition_likelihood(
            trace, _recompute_parameters(),
            MissingnessParameters(mcar_probability_missing=0.25),
            exact_initial_state=(False, True, True), context_name="H",
        )
@pytest.mark.parametrize(
    ("mechanism", "outcome", "missingness_parameters", "expected"),
    [
        (
            MissingnessMechanism.MCAR,
            True,
            MissingnessParameters(mcar_probability_missing=0.25),
            0.8 * 0.75,
        ),
        (
            MissingnessMechanism.MCAR,
            False,
            MissingnessParameters(mcar_probability_missing=0.25),
            0.2 * 0.75,
        ),
        (
            MissingnessMechanism.MNAR,
            True,
            MissingnessParameters(
                mnar_probabilities_missing={"A": {False: 0.8, True: 0.2}}
            ),
            0.8 * 0.8,
        ),
        (
            MissingnessMechanism.MNAR,
            False,
            MissingnessParameters(
                mnar_probabilities_missing={"A": {False: 0.8, True: 0.2}}
            ),
            0.2 * 0.2,
        ),
    ],
)
def test_observed_outcome_includes_probability_of_being_observed(
    mechanism, outcome, missingness_parameters, expected
):
    trace = _trace(_artifact(
        "A",
        action=RecoveryAction.RECOMPUTE,
        missingness=mechanism,
        observed_outcome=outcome,
        eligible=True,
        attempted=True,
        completed=True,
    ))

    result = evaluate_missingness_transition_likelihood(
        trace,
        _recompute_parameters(),
        missingness_parameters,
        exact_initial_state=(True, True, True),
        context_name="H",
    )

    assert result.probability == pytest.approx(expected)
    assert result.branch_count == 1

@pytest.mark.parametrize(
    ("mechanism", "parameters", "expected_observed_true",
     "expected_observed_false", "expected_missing"),
    [
        (
            MissingnessMechanism.MCAR,
            MissingnessParameters(mcar_probability_missing=0.25),
            0.60, 0.15, 0.25,
        ),
        (
            MissingnessMechanism.MNAR,
            MissingnessParameters(
                mnar_probabilities_missing={"A": {False: 0.8, True: 0.2}}
            ),
            0.64, 0.04, 0.32,
        ),
    ],
)
def test_missingness_likelihood_observation_branches_normalize(
    mechanism, parameters, expected_observed_true,
    expected_observed_false, expected_missing,
):
    def evaluate(outcome_marker):
        trace = _trace(_artifact(
            "A",
            action=RecoveryAction.RECOMPUTE,
            missingness=mechanism,
            observed_outcome=outcome_marker,
            eligible=True,
            attempted=True,
            completed=True,
        ))
        return evaluate_missingness_transition_likelihood(
            trace,
            _recompute_parameters(),
            parameters,
            exact_initial_state=(True, True, True),
            context_name="H",
        ).probability

    observed_true = evaluate(True)
    observed_false = evaluate(False)

    missing_trace = _trace(_artifact(
        "A",
        action=RecoveryAction.RECOMPUTE,
        missingness=mechanism,
        eligible=True,
        attempted=True,
        completed=True,
    ))
    missing = evaluate_missingness_transition_likelihood(
        missing_trace,
        _recompute_parameters(),
        parameters,
        exact_initial_state=(True, True, True),
        context_name="H",
    ).probability

    assert observed_true == pytest.approx(expected_observed_true)
    assert observed_false == pytest.approx(expected_observed_false)
    assert missing == pytest.approx(expected_missing)
    assert observed_true + observed_false + missing == pytest.approx(1.0)
