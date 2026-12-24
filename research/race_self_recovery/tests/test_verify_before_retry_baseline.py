from types import SimpleNamespace

import pytest

from race_recovery.verify_before_retry_baseline import (
    BaselineRecoveryAction,
    BaselineToolBudget,
    VerifyBeforeRetryBaseline,
)
from race_recovery.tau_bench_reconciliation import PostconditionStatus


class FakeTools:
    def __init__(self, *, observer_type="read", observer_mutates=False):
        self.observer_type = observer_type
        self.observer_mutates = observer_mutates

    def tool_type(self, name):
        assert name == "get_reservation_details"
        return self.observer_type

    def tool_mutates_state(self, name):
        assert name == "get_reservation_details"
        return self.observer_mutates


class FakeEnvironment:
    def __init__(self, reservation, *, read_error=None, tools=None):
        self.reservation = reservation
        self.read_error = read_error
        self.tools = tools or FakeTools()
        self.calls = []

    def use_tool(self, name, **kwargs):
        self.calls.append((name, kwargs))
        if self.read_error:
            raise self.read_error
        return self.reservation


def reservation(status, history=None):
    return {
        "reservation_id": "Z7GOZK",
        "status": status,
        "payment_history": history if history is not None else [
            {"payment_id": "gift_card_2200803", "amount": 169}
        ],
    }


def test_c3_verified_postcondition_continues_without_mutation_replay():
    environment = FakeEnvironment(reservation(
        "cancelled",
        [
            {"payment_id": "gift_card_2200803", "amount": 169},
            {"payment_id": "gift_card_2200803", "amount": -169},
        ],
    ))
    budget = BaselineToolBudget(max_calls=3)
    baseline = VerifyBeforeRetryBaseline(environment=environment, budget=budget)

    pre_mutation = baseline.capture_cancel_reservation_baseline(reservation_id="Z7GOZK")
    environment.reservation = reservation(
        "cancelled",
        [
            {"payment_id": "gift_card_2200803", "amount": 169},
            {"payment_id": "gift_card_2200803", "amount": -169},
        ],
    )
    decision = baseline.reconcile_cancel_reservation(
        reservation_id="Z7GOZK", pre_mutation_reservation=pre_mutation
    )

    assert decision.verification.status is PostconditionStatus.VERIFIED
    assert decision.action is BaselineRecoveryAction.CONTINUE
    assert decision.observation_received is True
    assert environment.calls == [
        ("get_reservation_details", {"reservation_id": "Z7GOZK"}),
        ("get_reservation_details", {"reservation_id": "Z7GOZK"}),
    ]
    assert budget.snapshot() == {
        "max_calls": 3, "dispatched_calls": 2, "remaining_calls": 1
    }


def test_c3_not_verified_stops_and_does_not_replay_mutation():
    environment = FakeEnvironment(reservation(None))
    budget = BaselineToolBudget(max_calls=3)
    baseline = VerifyBeforeRetryBaseline(environment=environment, budget=budget)

    pre_mutation = baseline.capture_cancel_reservation_baseline(reservation_id="Z7GOZK")
    decision = baseline.reconcile_cancel_reservation(
        reservation_id="Z7GOZK", pre_mutation_reservation=pre_mutation
    )

    assert decision.verification.status is PostconditionStatus.NOT_VERIFIED
    assert decision.action is BaselineRecoveryAction.STOP
    assert len(environment.calls) == 1
    assert budget.dispatched_calls == 1


def test_c3_inconclusive_observation_stops_without_second_read():
    environment = FakeEnvironment(
        reservation("cancelled"), read_error=TimeoutError("read timeout")
    )
    baseline = VerifyBeforeRetryBaseline(
        environment=environment, budget=BaselineToolBudget(max_calls=3)
    )

    pre_mutation = baseline.capture_cancel_reservation_baseline(reservation_id="Z7GOZK")
    environment.read_error = TimeoutError("post-outcome read timeout")
    decision = baseline.reconcile_cancel_reservation(
        reservation_id="Z7GOZK", pre_mutation_reservation=pre_mutation
    )

    assert decision.verification.status is PostconditionStatus.INCONCLUSIVE
    assert decision.action is BaselineRecoveryAction.STOP
    assert decision.observation_received is False
    assert len(environment.calls) == 1


@pytest.mark.parametrize(
    "tools",
    [
        FakeTools(observer_type="write", observer_mutates=False),
        FakeTools(observer_type="read", observer_mutates=True),
    ],
)
def test_c3_refuses_observer_not_proven_read_only(tools):
    environment = FakeEnvironment(reservation("cancelled"), tools=tools)
    baseline = VerifyBeforeRetryBaseline(
        environment=environment, budget=BaselineToolBudget(max_calls=3)
    )

    decision = baseline.reconcile_cancel_reservation(reservation_id="Z7GOZK")

    assert decision.verification.status is PostconditionStatus.INCONCLUSIVE
    assert decision.action is BaselineRecoveryAction.STOP
    assert environment.calls == []


def test_c3_budget_exhaustion_fails_closed_before_observation():
    environment = FakeEnvironment(reservation("cancelled"))
    budget = BaselineToolBudget(max_calls=1, dispatched_calls=1)
    baseline = VerifyBeforeRetryBaseline(environment=environment, budget=budget)

    decision = baseline.reconcile_cancel_reservation(reservation_id="Z7GOZK")

    assert decision.verification.status is PostconditionStatus.INCONCLUSIVE
    assert decision.action is BaselineRecoveryAction.STOP
    assert environment.calls == []
