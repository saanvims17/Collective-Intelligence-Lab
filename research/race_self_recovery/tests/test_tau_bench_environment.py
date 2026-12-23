from types import SimpleNamespace

import pytest

from race_recovery.tau_bench_environment import (
    TauBenchFreshEnvironmentFactory,
    TauBenchStateError,
    verify_tau2_environment_unchanged,
)


class FakeEnvironment:
    def __init__(self, solo_mode=False, **kwargs):
        self.solo_mode = solo_mode
        self.kwargs = kwargs
        self.agent_state = {}
        self.user_state = {}
        self.set_state_calls = []

    def set_state(self, **kwargs):
        self.set_state_calls.append(kwargs)
        data = kwargs.get("initialization_data")
        if data:
            self.agent_state.update(getattr(data, "agent_data", None) or {})
            self.user_state.update(getattr(data, "user_data", None) or {})
        self.agent_state["initialization_actions"] = len(
            kwargs.get("initialization_actions") or []
        )
        self.agent_state["history_messages"] = len(kwargs.get("message_history") or [])

    def get_db_hash(self):
        return repr(sorted(self.agent_state.items()))

    def get_user_db_hash(self):
        return repr(sorted(self.user_state.items()))


def _task():
    initial_state = SimpleNamespace(
        initialization_data=SimpleNamespace(
            agent_data={"balance": 100},
            user_data={"name": "Customer"},
        ),
        initialization_actions=[{"name": "seed"}],
        message_history=[{"role": "user", "content": "hello"}],
    )
    return SimpleNamespace(id="task-1", initial_state=initial_state)


def test_factory_constructs_and_initializes_fresh_instance_per_replicate():
    constructed = []

    def constructor(**kwargs):
        env = FakeEnvironment(**kwargs)
        constructed.append(env)
        return env

    factory = TauBenchFreshEnvironmentFactory(
        constructor,
        domain="airline",
        env_kwargs={"fixture": "frozen"},
        solo_mode=False,
    )
    first = factory.create(_task(), replicate=0)
    second = factory.create(_task(), replicate=1)

    assert first.environment is not second.environment
    assert len(constructed) == 2
    assert first.environment.kwargs == {"fixture": "frozen"}
    assert first.environment.set_state_calls[0]["strict"] is True
    assert first.environment.agent_state["balance"] == 100
    assert first.environment.user_state["name"] == "Customer"
    assert first.verify_initial_state()
    assert second.verify_initial_state()


def test_restore_creates_new_environment_and_leaves_old_instance_untouched():
    constructed = []

    def constructor(**kwargs):
        env = FakeEnvironment(**kwargs)
        constructed.append(env)
        return env

    factory = TauBenchFreshEnvironmentFactory(constructor, domain="airline")
    first = factory.create(_task(), replicate=0)
    first.environment.agent_state["balance"] = -1

    restored = factory.restore(_task(), replicate=0)

    assert restored.environment is not first.environment
    assert restored.environment.agent_state["balance"] == 100
    assert first.environment.agent_state["balance"] == -1
    assert len(constructed) == 2


def test_state_verification_detects_mutation():
    factory = TauBenchFreshEnvironmentFactory(
        lambda **kwargs: FakeEnvironment(**kwargs),
        domain="airline",
    )
    instance = factory.create(_task(), replicate=0)
    assert verify_tau2_environment_unchanged(instance)
    instance.environment.agent_state["balance"] = 0
    assert not verify_tau2_environment_unchanged(instance)


def test_factory_rejects_constructor_that_reuses_environment_object():
    shared = FakeEnvironment()
    factory = TauBenchFreshEnvironmentFactory(
        lambda **kwargs: shared,
        domain="airline",
    )
    factory.create(_task(), replicate=0)

    with pytest.raises(TauBenchStateError, match="reused an object"):
        factory.create(_task(), replicate=1)


def test_factory_journals_initialization_failure_without_swallowing():
    events = []

    class Journal:
        def append(self, event_type, payload):
            events.append((event_type, payload))

    class BrokenEnvironment(FakeEnvironment):
        def set_state(self, **kwargs):
            raise RuntimeError("cannot replay initial state")

    factory = TauBenchFreshEnvironmentFactory(
        lambda **kwargs: BrokenEnvironment(**kwargs),
        domain="airline",
        journal=Journal(),
    )

    with pytest.raises(RuntimeError, match="cannot replay"):
        factory.create(_task(), replicate=0)

    assert [event for event, _ in events] == [
        "benchmark_environment_initialization_started",
        "benchmark_environment_initialization_failed",
    ]
