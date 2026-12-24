import pytest

from race_recovery.condition_controllers import (
    IndependentVerificationController,
    RaceRuntimeAssuranceController,
)
from race_recovery.models import (
    ExecutionState,
    FailureCategory,
    FailureDiagnosis,
    RecoveryAction,
)
from race_recovery.paired_decision_harness import run_paired_decision_scenario


class Sink:
    def __init__(self):
        self.records = []

    def append(self, event_type, payload):
        self.records.append((event_type, payload))


def make_inputs():
    diagnosis = FailureDiagnosis(
        failure_id="ambiguous-mutation",
        category=FailureCategory.TOOL_EXECUTION,
        severity="high",
        rationale="Synthetic mutation response was lost.",
        safe_actions=(RecoveryAction.CONTINUE, RecoveryAction.STOP),
    )
    state = ExecutionState(
        task_id="synthetic-task",
        run_id="synthetic-run",
        resource_tokens_remaining=100,
        resource_calls_remaining=10,
    )
    return diagnosis, state


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("verified", RecoveryAction.CONTINUE),
        ("not_verified", RecoveryAction.STOP),
        ("inconclusive", RecoveryAction.STOP),
    ],
)
def test_paired_harness_dispatches_once_observes_once_and_shares_evidence(status, expected):
    diagnosis, state = make_inputs()
    counts = {"dispatch": 0, "observe": 0}
    observed_dispatch_ids = []

    def dispatch():
        counts["dispatch"] += 1
        return "synthetic-dispatch-1"

    def observe(dispatch_id):
        counts["observe"] += 1
        observed_dispatch_ids.append(dispatch_id)
        return "synthetic-observation-1", status

    c3_sink, c4_sink = Sink(), Sink()
    result = run_paired_decision_scenario(
        diagnosis=diagnosis,
        state=state,
        mutation_dispatcher=dispatch,
        read_only_observer=observe,
        c3_controller=IndependentVerificationController(c3_sink),
        c4_controller=RaceRuntimeAssuranceController(c4_sink),
    )

    assert counts == {"dispatch": 1, "observe": 1}
    assert observed_dispatch_ids == ["synthetic-dispatch-1"]
    assert result.mutation_dispatch_count == result.observation_count == 1
    assert result.inference_authorized is False
    assert result.execution_scope == "SYNTHETIC_CONTROLLER_PARITY_ONLY"
    assert result.c3.actions == result.c4.actions == (expected,)
    assert result.c3.dispatch_id == result.c4.dispatch_id == "synthetic-dispatch-1"
    assert result.c3.observation_id == result.c4.observation_id == "synthetic-observation-1"


def test_paired_harness_does_not_redispatch_when_observation_is_unverified():
    diagnosis, state = make_inputs()
    dispatch_count = 0

    def dispatch():
        nonlocal dispatch_count
        dispatch_count += 1
        return "dispatch-ambiguous"

    result = run_paired_decision_scenario(
        diagnosis=diagnosis,
        state=state,
        mutation_dispatcher=dispatch,
        read_only_observer=lambda dispatch_id: ("observation-1", "not_verified"),
        c3_controller=IndependentVerificationController(Sink()),
        c4_controller=RaceRuntimeAssuranceController(Sink()),
    )

    assert dispatch_count == 1
    assert result.c3.actions == result.c4.actions == (RecoveryAction.STOP,)


def test_paired_harness_rejects_invalid_observer_result_after_single_dispatch():
    diagnosis, state = make_inputs()
    dispatch_count = 0

    def dispatch():
        nonlocal dispatch_count
        dispatch_count += 1
        return "dispatch-1"

    with pytest.raises(ValueError, match="Observer must return"):
        run_paired_decision_scenario(
            diagnosis=diagnosis,
            state=state,
            mutation_dispatcher=dispatch,
            read_only_observer=lambda dispatch_id: "malformed",
            c3_controller=IndependentVerificationController(Sink()),
            c4_controller=RaceRuntimeAssuranceController(Sink()),
        )
    assert dispatch_count == 1


def test_paired_harness_rejects_empty_dispatch_id_without_observing():
    diagnosis, state = make_inputs()
    observed = []

    with pytest.raises(ValueError, match="non-empty dispatch ID"):
        run_paired_decision_scenario(
            diagnosis=diagnosis,
            state=state,
            mutation_dispatcher=lambda: "",
            read_only_observer=lambda dispatch_id: observed.append(dispatch_id),
            c3_controller=IndependentVerificationController(Sink()),
            c4_controller=RaceRuntimeAssuranceController(Sink()),
        )
    assert observed == []
