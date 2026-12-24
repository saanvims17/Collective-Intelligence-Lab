import pytest

from race_recovery.condition_controllers import (
    DispatchVerification,
    IndependentVerificationController,
    RaceRuntimeAssuranceController,
)
from race_recovery.condition_runner import ConditionId
from race_recovery.models import (
    ExecutionState,
    FailureCategory,
    FailureDiagnosis,
    RecoveryAction,
)


class Sink:
    def __init__(self):
        self.records = []

    def append(self, event_type, payload):
        self.records.append((event_type, payload))


def make_inputs(*, severity="high", tokens=100, calls=10):
    diagnosis = FailureDiagnosis(
        failure_id="failure-1",
        category=FailureCategory.TOOL_EXECUTION,
        severity=severity,
        rationale="Mutation response was ambiguous.",
        safe_actions=(RecoveryAction.CONTINUE, RecoveryAction.STOP),
    )
    state = ExecutionState(
        task_id="task-19",
        run_id="run-1",
        resource_tokens_remaining=tokens,
        resource_calls_remaining=calls,
    )
    evidence = DispatchVerification(
        dispatch_id="dispatch-1",
        observation_id="observation-1",
        status="verified",
    )
    return diagnosis, state, evidence


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("verified", RecoveryAction.CONTINUE),
        ("not_verified", RecoveryAction.STOP),
        ("inconclusive", RecoveryAction.STOP),
    ],
)
def test_c3_and_c4_make_same_safe_decision_for_same_evidence(status, expected):
    diagnosis, state, evidence = make_inputs()
    evidence = DispatchVerification(
        dispatch_id=evidence.dispatch_id,
        observation_id=evidence.observation_id,
        status=status,
    )
    c3_sink, c4_sink = Sink(), Sink()
    c3 = IndependentVerificationController(c3_sink)
    c4 = RaceRuntimeAssuranceController(c4_sink)

    d3 = c3.decide(diagnosis, state, evidence)
    d4 = c4.decide(diagnosis, state, evidence)

    assert d3.condition_id is ConditionId.C3
    assert d4.condition_id is ConditionId.C4
    assert d3.actions == d4.actions == (expected,)
    assert RecoveryAction.RETRY not in d3.actions
    assert RecoveryAction.RETRY not in d4.actions
    assert c3_sink.records[0][0] == "c3_independent_verification_decision"
    assert c4_sink.records[0][0] == "c4_runtime_assurance_decision"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"severity": "critical"},
        {"tokens": 0},
        {"calls": 0},
    ],
)
def test_verified_evidence_cannot_override_critical_or_exhausted_state(kwargs):
    diagnosis, state, evidence = make_inputs(**kwargs)
    c3 = IndependentVerificationController(Sink())
    c4 = RaceRuntimeAssuranceController(Sink())

    assert c3.decide(diagnosis, state, evidence).actions == (RecoveryAction.STOP,)
    assert c4.decide(diagnosis, state, evidence).actions == (RecoveryAction.STOP,)


def test_missing_or_mismatched_verification_fails_closed():
    diagnosis, state, _ = make_inputs()
    c3 = IndependentVerificationController(Sink())
    c4 = RaceRuntimeAssuranceController(Sink())

    for controller in (c3, c4):
        assert controller.decide(diagnosis, state, None).actions == (RecoveryAction.STOP,)
        inconclusive = DispatchVerification("dispatch-2", "obs-2", "inconclusive")
        assert controller.decide(diagnosis, state, inconclusive).actions == (RecoveryAction.STOP,)


def test_unknown_verification_status_is_rejected():
    with pytest.raises(ValueError, match="Unknown verification status"):
        DispatchVerification("dispatch-1", "observation-1", "maybe")


def test_controllers_reject_non_tool_execution_diagnoses():
    diagnosis, state, evidence = make_inputs()
    diagnosis = diagnosis.model_copy(update={"category": FailureCategory.REASONING})
    with pytest.raises(ValueError, match="only handle tool-execution"):
        IndependentVerificationController(Sink()).decide(diagnosis, state, evidence)
    with pytest.raises(ValueError, match="only handle tool-execution"):
        RaceRuntimeAssuranceController(Sink()).decide(diagnosis, state, evidence)
