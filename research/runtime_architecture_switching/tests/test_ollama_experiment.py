"""Safety-gate tests for the Ollama feasibility orchestrator."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from benchmark.ollama_experiment import run_ollama_task  # noqa: E402


def test_orchestrator_refuses_execution_without_config_approval(tmp_path):
    config = {
        "runtime": {
            "provider": "Ollama",
            "local_only": True,
            "cloud_features_disabled": True,
        },
        "model": {"provider": "Ollama", "model_id": "qwen3.5:9b"},
        "execution": {
            "post_checkpoint_steps": 1,
            "generation_calls_per_task": 11,
        },
        "live_execution": {"approved": False},
    }

    def must_not_run(*args, **kwargs):
        raise AssertionError("An executor must not be invoked before approval.")

    with pytest.raises(PermissionError, match="execution is blocked"):
        run_ollama_task(
            example=object(),
            config=config,
            initial_executor=must_not_run,
            executor_factory=must_not_run,
            aggregator=must_not_run,
            ledger=object(),
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_BLOCKED",
        )


def test_orchestrator_requires_explicit_call_site_approval(tmp_path):
    config = {
        "runtime": {
            "provider": "Ollama",
            "local_only": True,
            "cloud_features_disabled": True,
        },
        "model": {"provider": "Ollama", "model_id": "qwen3.5:9b"},
        "execution": {
            "post_checkpoint_steps": 1,
            "generation_calls_per_task": 11,
        },
        "live_execution": {"approved": True},
    }

    def must_not_run(*args, **kwargs):
        raise AssertionError("The call-site approval gate must block execution.")

    with pytest.raises(PermissionError, match="execution is blocked"):
        run_ollama_task(
            example=object(),
            config=config,
            initial_executor=must_not_run,
            executor_factory=must_not_run,
            aggregator=must_not_run,
            ledger=object(),
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_BLOCKED",
        )

from agent.c1 import StepExecution  # noqa: E402
from checkpoint.schema import CheckpointStatus, ExecutionState  # noqa: E402
from benchmark.ollama_experiment import _ObservedStepExecutor  # noqa: E402


def test_observed_executor_records_success_and_runner_stage_assignment():
    events = []
    state = ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=("Read evidence.",),
    )

    class FakeExecutor:
        def __call__(self, task, previous_state, step_number):
            return StepExecution(
                state=state,
                input_tokens=25,
                output_tokens=8,
            )

    observed = _ObservedStepExecutor(FakeExecutor(), "CHECKPOINT", events)
    observed.budget_stage = "D2"
    result = observed(object(), ExecutionState(status=CheckpointStatus.INCOMPLETE), 1)

    assert result.input_tokens == 25
    assert events[0]["stage"] == "D2"
    assert events[0]["status"] == "succeeded"
    assert events[0]["validation_status"] == "passed"
    assert events[0]["state"]["completed_steps"] == ["Read evidence."]


def test_observed_executor_retains_previous_state_on_failure():
    events = []
    previous = ExecutionState(
        status=CheckpointStatus.INCOMPLETE,
        completed_steps=("Prior valid step.",),
    )

    class FailingExecutor:
        request_attempts = []

        def __call__(self, task, previous_state, step_number):
            raise ValueError("invalid structured output")

    observed = _ObservedStepExecutor(FailingExecutor(), "C", events)

    with pytest.raises(ValueError, match="invalid structured output"):
        observed(object(), previous, 2)

    assert events[0]["status"] == "failed"
    assert events[0]["validation_status"] == "not_reached"
    assert events[0]["state"]["completed_steps"] == ["Prior valid step."]
    assert events[0]["error_type"] == "ValueError"


@pytest.mark.parametrize(
    ("model", "base_url", "message"),
    [
        ("another-model:latest", "http://127.0.0.1:11434", "model"),
        ("qwen3.5:9b", "http://localhost:11434", "base_url"),
        ("qwen3.5:9b", "https://127.0.0.1:11434", "HTTP loopback"),
        ("qwen3.5:9b", "http://192.168.1.20:11434", "HTTP loopback"),
    ],
)
def test_adapter_configuration_rejects_mismatched_or_nonlocal_settings(
    model, base_url, message
):
    from benchmark.ollama_experiment import _validate_adapter_configuration

    class FakeAdapter:
        pass

    adapter = FakeAdapter()
    adapter.model = model
    adapter.base_url = base_url

    with pytest.raises(ValueError, match=message):
        _validate_adapter_configuration(
            adapter,
            expected_model="qwen3.5:9b",
            expected_endpoint="http://127.0.0.1:11434",
            adapter_name="Test adapter",
        )


def test_adapter_configuration_rejects_missing_attributes():
    from benchmark.ollama_experiment import _validate_adapter_configuration

    with pytest.raises(ValueError, match="expose verifiable"):
        _validate_adapter_configuration(
            object(),
            expected_model="qwen3.5:9b",
            expected_endpoint="http://127.0.0.1:11434",
            adapter_name="Test adapter",
        )


def test_validated_factory_checks_every_created_executor():
    from benchmark.ollama_experiment import _validated_executor_factory

    class FakeAdapter:
        model = "qwen3.5:9b"
        base_url = "http://127.0.0.1:11434"

    produced = [FakeAdapter(), FakeAdapter()]
    calls = []

    def factory():
        adapter = produced[len(calls)]
        calls.append(adapter)
        return adapter

    validated = _validated_executor_factory(
        factory,
        expected_model="qwen3.5:9b",
        expected_endpoint="http://127.0.0.1:11434",
    )
    assert validated() is produced[0]
    assert validated() is produced[1]
    assert len(calls) == 2


def test_validated_factory_rejects_invalid_executor_before_returning():
    from benchmark.ollama_experiment import _validated_executor_factory

    class FakeAdapter:
        model = "qwen3.5:9b"
        base_url = "http://192.168.1.20:11434"

    validated = _validated_executor_factory(
        FakeAdapter,
        expected_model="qwen3.5:9b",
        expected_endpoint="http://127.0.0.1:11434",
    )
    with pytest.raises(ValueError, match="HTTP loopback"):
        validated()


def test_observed_executor_persists_known_usage_when_validation_fails():
    events = []
    previous = ExecutionState(status=CheckpointStatus.INCOMPLETE)

    class FailingExecutor:
        request_attempts = []
        last_response_usage = {"input_tokens": 120, "output_tokens": 45}

        def __call__(self, task, previous_state, step_number):
            from agent.request_metrics import RequestAttempt

            self.request_attempts.append(
                RequestAttempt(phase="generation", status="succeeded", latency_ms=2.0)
            )
            raise RuntimeError("invalid structured output")

    observed = _ObservedStepExecutor(FailingExecutor(), "C", events)
    with pytest.raises(RuntimeError, match="invalid structured output"):
        observed(object(), previous, 1)

    assert events[0]["status"] == "failed"
    assert events[0]["input_tokens"] == 120
    assert events[0]["output_tokens"] == 45
    assert events[0]["details"]["usage_accounting"] == "validated_response_usage"


def test_observed_executor_omits_unavailable_usage_on_transport_failure():
    events = []
    previous = ExecutionState(status=CheckpointStatus.INCOMPLETE)

    class FailingExecutor:
        request_attempts = []
        last_response_usage = None

        def __call__(self, task, previous_state, step_number):
            raise TimeoutError("offline")

    observed = _ObservedStepExecutor(FailingExecutor(), "C", events)
    with pytest.raises(TimeoutError):
        observed(object(), previous, 1)

    assert "input_tokens" not in events[0]
    assert "output_tokens" not in events[0]
    assert events[0]["details"]["usage_accounting"] == "unavailable_or_unvalidated"


def test_observed_aggregator_persists_known_usage_when_validation_fails():
    from benchmark.ollama_experiment import _ObservedAggregator
    from agent.request_metrics import RequestAttempt

    events = []

    class FailingAggregator:
        request_attempts = []
        last_response_usage = {"input_tokens": 180, "output_tokens": 55}

        def __call__(self, checkpoint, agent_states):
            self.request_attempts.append(
                RequestAttempt(phase="generation", status="succeeded", latency_ms=3.0)
            )
            raise RuntimeError("invalid structured aggregation output")

    observed = _ObservedAggregator(FailingAggregator(), events)
    with pytest.raises(RuntimeError, match="invalid structured aggregation output"):
        observed(object(), ())

    assert events[0]["status"] == "failed"
    assert events[0]["input_tokens"] == 180
    assert events[0]["output_tokens"] == 55
    assert events[0]["details"]["usage_accounting"] == "validated_response_usage"


def test_orchestrator_preserves_execution_error_and_notes_event_persistence_failure(
    tmp_path, monkeypatch
):
    import benchmark.ollama_experiment as orchestrator

    checkpoint = object()
    checkpoint_path = tmp_path / "checkpoint.json"

    monkeypatch.setattr(
        orchestrator,
        "_validate_execution_gate",
        lambda config, *, allow_live_execution: (
            {"model_id": "qwen3.5:9b", "model_digest": "sha256:test"},
            {"post_checkpoint_steps": 1},
        ),
    )
    monkeypatch.setattr(
        orchestrator, "_validate_adapter_configuration", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(orchestrator, "C1Agent", lambda **kwargs: object())
    monkeypatch.setattr(orchestrator, "load_checkpoint", lambda path: checkpoint)
    monkeypatch.setattr(orchestrator, "calculate_checkpoint_hash", lambda value: "same")
    monkeypatch.setattr(orchestrator, "runtime_slots", lambda config: 2)

    def create_checkpoint(example, *, step_executor, **kwargs):
        state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
        step_executor(object(), state, 1)
        return checkpoint, checkpoint_path

    monkeypatch.setattr(
        orchestrator, "run_musique_example_to_checkpoint", create_checkpoint
    )

    class FailingRunner:
        def __init__(self, **kwargs):
            pass

        def run_and_persist(self, **kwargs):
            raise ValueError("original branch failure")

    monkeypatch.setattr(orchestrator, "FourConditionRunner", FailingRunner)

    class FailingEventLedger:
        calls = 0

        def save_execution_events(self, run_id, events, *, allow_pre_run=False):
            self.calls += 1
            assert run_id == "RUN_EVENT_FAILURE"
            assert len(events) == 1
            raise OSError("event database unavailable")

    ledger = FailingEventLedger()

    def initial_executor(task, previous_state, step_number):
        return StepExecution(
            state=previous_state,
            input_tokens=10,
            output_tokens=5,
        )

    with pytest.raises(ValueError, match="original branch failure") as captured:
        run_ollama_task(
            example=object(),
            config={"runtime": {"endpoint": "http://127.0.0.1:11434"}},
            initial_executor=initial_executor,
            executor_factory=lambda: object(),
            aggregator=object(),
            ledger=ledger,
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_EVENT_FAILURE",
            allow_live_execution=True,
            run_id="RUN_EVENT_FAILURE",
        )

    assert ledger.calls == 1
    assert any(
        "execution events could not be persisted" in note
        and "event database unavailable" in note
        for note in captured.value.__notes__
    )


def test_orchestrator_persists_checkpoint_event_when_checkpoint_creation_fails(
    tmp_path, monkeypatch
):
    import benchmark.ollama_experiment as orchestrator

    monkeypatch.setattr(
        orchestrator,
        "_validate_execution_gate",
        lambda config, *, allow_live_execution: (
            {"model_id": "qwen3.5:9b", "model_digest": "sha256:test"},
            {"post_checkpoint_steps": 1},
        ),
    )
    monkeypatch.setattr(
        orchestrator, "_validate_adapter_configuration", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(orchestrator, "C1Agent", lambda **kwargs: object())

    def fail_during_checkpoint(example, *, step_executor, **kwargs):
        state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
        step_executor(object(), state, 1)
        raise ValueError("checkpoint construction failed")

    monkeypatch.setattr(
        orchestrator, "run_musique_example_to_checkpoint", fail_during_checkpoint
    )

    class RecordingLedger:
        def __init__(self):
            self.calls = []

        def save_execution_events(self, run_id, events, *, allow_pre_run=False):
            self.calls.append((run_id, list(events)))

    ledger = RecordingLedger()

    def initial_executor(task, previous_state, step_number):
        return StepExecution(
            state=previous_state,
            input_tokens=10,
            output_tokens=5,
        )

    with pytest.raises(ValueError, match="checkpoint construction failed"):
        run_ollama_task(
            example=object(),
            config={"runtime": {"endpoint": "http://127.0.0.1:11434"}},
            initial_executor=initial_executor,
            executor_factory=lambda: object(),
            aggregator=object(),
            ledger=ledger,
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_CHECKPOINT_FAILURE",
            allow_live_execution=True,
            run_id="RUN_CHECKPOINT_FAILURE",
        )

    assert len(ledger.calls) == 1
    saved_run_id, saved_events = ledger.calls[0]
    assert saved_run_id == "RUN_CHECKPOINT_FAILURE"
    assert len(saved_events) == 1
    assert saved_events[0]["stage"] == "CHECKPOINT"
    assert saved_events[0]["status"] == "succeeded"


def test_orchestrator_persists_checkpoint_event_when_hash_verification_fails(
    tmp_path, monkeypatch
):
    import benchmark.ollama_experiment as orchestrator

    checkpoint = object()
    verified_checkpoint = object()
    checkpoint_path = tmp_path / "checkpoint.json"

    monkeypatch.setattr(
        orchestrator,
        "_validate_execution_gate",
        lambda config, *, allow_live_execution: (
            {"model_id": "qwen3.5:9b", "model_digest": "sha256:test"},
            {"post_checkpoint_steps": 1},
        ),
    )
    monkeypatch.setattr(
        orchestrator, "_validate_adapter_configuration", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(orchestrator, "C1Agent", lambda **kwargs: object())
    monkeypatch.setattr(
        orchestrator, "load_checkpoint", lambda path: verified_checkpoint
    )
    monkeypatch.setattr(
        orchestrator,
        "calculate_checkpoint_hash",
        lambda value: "verified" if value is verified_checkpoint else "captured",
    )

    def create_checkpoint(example, *, step_executor, **kwargs):
        state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
        step_executor(object(), state, 1)
        return checkpoint, checkpoint_path

    monkeypatch.setattr(
        orchestrator, "run_musique_example_to_checkpoint", create_checkpoint
    )

    class RecordingLedger:
        def __init__(self):
            self.calls = []

        def save_execution_events(self, run_id, events, *, allow_pre_run=False):
            self.calls.append((run_id, list(events)))

    ledger = RecordingLedger()

    def initial_executor(task, previous_state, step_number):
        return StepExecution(
            state=previous_state,
            input_tokens=10,
            output_tokens=5,
        )

    with pytest.raises(RuntimeError, match="Persisted checkpoint hash does not match"):
        run_ollama_task(
            example=object(),
            config={"runtime": {"endpoint": "http://127.0.0.1:11434"}},
            initial_executor=initial_executor,
            executor_factory=lambda: object(),
            aggregator=object(),
            ledger=ledger,
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_HASH_FAILURE",
            allow_live_execution=True,
            run_id="RUN_HASH_FAILURE",
        )

    assert len(ledger.calls) == 1
    saved_run_id, saved_events = ledger.calls[0]
    assert saved_run_id == "RUN_HASH_FAILURE"
    assert len(saved_events) == 1
    assert saved_events[0]["stage"] == "CHECKPOINT"
    assert saved_events[0]["status"] == "succeeded"


def test_orchestrator_persists_checkpoint_event_when_checkpoint_loading_fails(
    tmp_path, monkeypatch
):
    import benchmark.ollama_experiment as orchestrator

    checkpoint = object()
    checkpoint_path = tmp_path / "checkpoint.json"

    monkeypatch.setattr(
        orchestrator,
        "_validate_execution_gate",
        lambda config, *, allow_live_execution: (
            {"model_id": "qwen3.5:9b", "model_digest": "sha256:test"},
            {"post_checkpoint_steps": 1},
        ),
    )
    monkeypatch.setattr(
        orchestrator, "_validate_adapter_configuration", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(orchestrator, "C1Agent", lambda **kwargs: object())

    def create_checkpoint(example, *, step_executor, **kwargs):
        state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
        step_executor(object(), state, 1)
        return checkpoint, checkpoint_path

    monkeypatch.setattr(
        orchestrator, "run_musique_example_to_checkpoint", create_checkpoint
    )

    def fail_loading(path):
        raise OSError("checkpoint file is unreadable")

    monkeypatch.setattr(orchestrator, "load_checkpoint", fail_loading)

    class RecordingLedger:
        def __init__(self):
            self.calls = []

        def save_execution_events(self, run_id, events, *, allow_pre_run=False):
            self.calls.append((run_id, list(events)))

    ledger = RecordingLedger()

    def initial_executor(task, previous_state, step_number):
        return StepExecution(
            state=previous_state,
            input_tokens=10,
            output_tokens=5,
        )

    with pytest.raises(OSError, match="checkpoint file is unreadable"):
        run_ollama_task(
            example=object(),
            config={"runtime": {"endpoint": "http://127.0.0.1:11434"}},
            initial_executor=initial_executor,
            executor_factory=lambda: object(),
            aggregator=object(),
            ledger=ledger,
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_LOAD_FAILURE",
            allow_live_execution=True,
            run_id="RUN_LOAD_FAILURE",
        )

    assert len(ledger.calls) == 1
    saved_run_id, saved_events = ledger.calls[0]
    assert saved_run_id == "RUN_LOAD_FAILURE"
    assert len(saved_events) == 1
    assert saved_events[0]["stage"] == "CHECKPOINT"
    assert saved_events[0]["status"] == "succeeded"


def test_orchestrator_persists_checkpoint_event_when_executor_factory_fails(
    tmp_path, monkeypatch
):
    import benchmark.ollama_experiment as orchestrator

    checkpoint = object()
    checkpoint_path = tmp_path / "checkpoint.json"

    monkeypatch.setattr(
        orchestrator,
        "_validate_execution_gate",
        lambda config, *, allow_live_execution: (
            {"model_id": "qwen3.5:9b", "model_digest": "sha256:test"},
            {"post_checkpoint_steps": 1},
        ),
    )
    monkeypatch.setattr(
        orchestrator, "_validate_adapter_configuration", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(orchestrator, "C1Agent", lambda **kwargs: object())
    monkeypatch.setattr(orchestrator, "load_checkpoint", lambda path: checkpoint)
    monkeypatch.setattr(orchestrator, "calculate_checkpoint_hash", lambda value: "same")
    monkeypatch.setattr(orchestrator, "runtime_slots", lambda config: 2)

    def create_checkpoint(example, *, step_executor, **kwargs):
        state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
        step_executor(object(), state, 1)
        return checkpoint, checkpoint_path

    monkeypatch.setattr(
        orchestrator, "run_musique_example_to_checkpoint", create_checkpoint
    )

    class FailingFactoryRunner:
        def __init__(self, *, executor_factory, **kwargs):
            self.executor_factory = executor_factory

        def run_and_persist(self, **kwargs):
            self.executor_factory()
            raise RuntimeError("fresh executor initialization failed")

    monkeypatch.setattr(orchestrator, "FourConditionRunner", FailingFactoryRunner)

    class RecordingLedger:
        def __init__(self):
            self.calls = []

        def save_execution_events(self, run_id, events, *, allow_pre_run=False):
            self.calls.append((run_id, list(events)))

    ledger = RecordingLedger()

    def initial_executor(task, previous_state, step_number):
        return StepExecution(
            state=previous_state,
            input_tokens=10,
            output_tokens=5,
        )

    def fail_factory():
        raise OSError("local executor could not be initialized")

    with pytest.raises(OSError, match="local executor could not be initialized"):
        run_ollama_task(
            example=object(),
            config={"runtime": {"endpoint": "http://127.0.0.1:11434"}},
            initial_executor=initial_executor,
            executor_factory=fail_factory,
            aggregator=object(),
            ledger=ledger,
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_FACTORY_FAILURE",
            allow_live_execution=True,
            run_id="RUN_FACTORY_FAILURE",
        )

    assert len(ledger.calls) == 1
    saved_run_id, saved_events = ledger.calls[0]
    assert saved_run_id == "RUN_FACTORY_FAILURE"
    assert len(saved_events) == 1
    assert saved_events[0]["stage"] == "CHECKPOINT"
    assert saved_events[0]["status"] == "succeeded"


def test_orchestrator_persists_agent_events_when_aggregator_fails(
    tmp_path, monkeypatch
):
    import benchmark.ollama_experiment as orchestrator

    checkpoint = object()
    checkpoint_path = tmp_path / "checkpoint.json"

    monkeypatch.setattr(
        orchestrator,
        "_validate_execution_gate",
        lambda config, *, allow_live_execution: (
            {"model_id": "qwen3.5:9b", "model_digest": "sha256:test"},
            {"post_checkpoint_steps": 1},
        ),
    )
    monkeypatch.setattr(
        orchestrator, "_validate_adapter_configuration", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(orchestrator, "C1Agent", lambda **kwargs: object())
    monkeypatch.setattr(orchestrator, "load_checkpoint", lambda path: checkpoint)
    monkeypatch.setattr(orchestrator, "calculate_checkpoint_hash", lambda value: "same")
    monkeypatch.setattr(orchestrator, "runtime_slots", lambda config: 2)

    def create_checkpoint(example, *, step_executor, **kwargs):
        state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
        step_executor(object(), state, 1)
        return checkpoint, checkpoint_path

    monkeypatch.setattr(
        orchestrator, "run_musique_example_to_checkpoint", create_checkpoint
    )

    class SuccessfulExecutor:
        def __call__(self, task, previous_state, step_number):
            return StepExecution(
                state=previous_state,
                input_tokens=12,
                output_tokens=4,
            )

    class FailingAggregator:
        request_attempts = []
        last_response_usage = None

        def __call__(self, received_checkpoint, agent_states):
            assert received_checkpoint is checkpoint
            assert len(agent_states) == 3
            raise RuntimeError("aggregation failed after agent completion")

    class AggregationFailureRunner:
        def __init__(self, *, executor_factory, aggregator, **kwargs):
            self.executor_factory = executor_factory
            self.aggregator = aggregator

        def run_and_persist(self, **kwargs):
            states = []
            initial_state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
            for stage in ("D1", "D2", "D3"):
                executor = self.executor_factory()
                executor.budget_stage = stage
                result = executor(object(), initial_state, 1)
                states.append(result.state)
            self.aggregator(checkpoint, tuple(states))

    monkeypatch.setattr(
        orchestrator, "FourConditionRunner", AggregationFailureRunner
    )

    class RecordingLedger:
        def __init__(self):
            self.calls = []

        def save_execution_events(self, run_id, events, *, allow_pre_run=False):
            self.calls.append((run_id, list(events)))

    ledger = RecordingLedger()

    def initial_executor(task, previous_state, step_number):
        return StepExecution(
            state=previous_state,
            input_tokens=10,
            output_tokens=5,
        )

    with pytest.raises(
        RuntimeError, match="aggregation failed after agent completion"
    ):
        run_ollama_task(
            example=object(),
            config={"runtime": {"endpoint": "http://127.0.0.1:11434"}},
            initial_executor=initial_executor,
            executor_factory=SuccessfulExecutor,
            aggregator=FailingAggregator(),
            ledger=ledger,
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_AGGREGATOR_FAILURE",
            allow_live_execution=True,
            run_id="RUN_AGGREGATOR_FAILURE",
        )

    assert len(ledger.calls) == 1
    saved_run_id, saved_events = ledger.calls[0]
    assert saved_run_id == "RUN_AGGREGATOR_FAILURE"
    assert [event["stage"] for event in saved_events] == [
        "CHECKPOINT", "D1", "D2", "D3", "D_aggregator"
    ]
    assert [event["status"] for event in saved_events] == [
        "succeeded", "succeeded", "succeeded", "succeeded", "failed"
    ]
    assert saved_events[-1]["error_type"] == "RuntimeError"
    assert saved_events[-1]["error_message"] == (
        "aggregation failed after agent completion"
    )



def test_real_ledger_rejects_pre_run_events_without_parent_record(tmp_path, monkeypatch):
    import benchmark.ollama_experiment as orchestrator
    from persistence.experiment_ledger import ExperimentLedger

    monkeypatch.setattr(
        orchestrator,
        "_validate_execution_gate",
        lambda config, *, allow_live_execution: (
            {"model_id": "qwen3.5:9b", "model_digest": "sha256:test"},
            {"post_checkpoint_steps": 1},
        ),
    )
    monkeypatch.setattr(
        orchestrator, "_validate_adapter_configuration", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(orchestrator, "C1Agent", lambda **kwargs: object())

    def fail_during_checkpoint(example, *, step_executor, **kwargs):
        state = ExecutionState(status=CheckpointStatus.INCOMPLETE)
        step_executor(object(), state, 1)
        raise ValueError("checkpoint construction failed")

    monkeypatch.setattr(
        orchestrator, "run_musique_example_to_checkpoint", fail_during_checkpoint
    )

    def initial_executor(task, previous_state, step_number):
        return StepExecution(
            state=previous_state,
            input_tokens=10,
            output_tokens=5,
        )

    ledger = ExperimentLedger(tmp_path / "real-ledger.sqlite3")

    with pytest.raises(ValueError, match="checkpoint construction failed") as captured:
        run_ollama_task(
            example=object(),
            config={"runtime": {"endpoint": "http://127.0.0.1:11434"}},
            initial_executor=initial_executor,
            executor_factory=lambda: object(),
            aggregator=object(),
            ledger=ledger,
            checkpoint_directory=tmp_path,
            checkpoint_id="CK_REAL_LEDGER_FAILURE",
            allow_live_execution=True,
            run_id="RUN_REAL_LEDGER_FAILURE",
        )

    assert ledger.count_runs() == 0
    assert not getattr(captured.value, "__notes__", [])
    events = ledger.events.get("RUN_REAL_LEDGER_FAILURE")
    assert len(events) == 1
    assert events[0]["stage"] == "CHECKPOINT"
    assert events[0]["status"] == "succeeded"
    assert events[0]["input_tokens"] == 10
    assert events[0]["output_tokens"] == 5

    from persistence.database import database_connection

    with database_connection(ledger.database_path) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM pending_execution_events"
        ).fetchone()[0] == 1
        assert connection.execute(
            "SELECT COUNT(*) FROM execution_events"
        ).fetchone()[0] == 0
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []



def test_pending_events_promote_once_after_parent_run_is_created(tmp_path):
    from persistence.database import database_connection
    from persistence.experiment_ledger import ExperimentLedger

    ledger = ExperimentLedger(tmp_path / "promotion.sqlite3")
    run_id = "RUN_PENDING_PROMOTION"
    event = {
        "event_id": "checkpoint-event-001",
        "stage": "CHECKPOINT",
        "step_number": 1,
        "status": "succeeded",
        "transport_status": "succeeded",
        "validation_status": "passed",
        "input_tokens": 10,
        "output_tokens": 5,
        "latency_ms": 1.5,
        "state": {"status": "incomplete"},
        "details": {"source": "pre-run"},
    }

    ledger.save_execution_events(run_id, [event], allow_pre_run=True)
    assert len(ledger.events.get(run_id)) == 1

    with database_connection(ledger.database_path) as connection:
        connection.execute(
            """
            INSERT INTO experiment_runs (
                run_id, task_id, checkpoint_id, checkpoint_sha256,
                model_id, started_at, finished_at, status, config_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id, "TASK", "CHECKPOINT", "sha256:test", "qwen3.5:9b",
                "2026-12-13T00:00:00Z", "2026-12-13T00:00:01Z",
                "failed", "{}",
            ),
        )
        assert ledger.events.promote_pending(connection, run_id) == 1
        assert ledger.events.promote_pending(connection, run_id) == 0
        assert connection.execute(
            "SELECT COUNT(*) FROM pending_execution_events WHERE run_id = ?",
            (run_id,),
        ).fetchone()[0] == 0
        assert connection.execute(
            "SELECT COUNT(*) FROM execution_events WHERE run_id = ?",
            (run_id,),
        ).fetchone()[0] == 1
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

    # The orchestrator later submits its complete in-memory event list.
    # Re-appending the already-promoted checkpoint event must be idempotent.
    ledger.save_execution_events(run_id, [event])
    with database_connection(ledger.database_path) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM execution_events WHERE run_id = ?",
            (run_id,),
        ).fetchone()[0] == 1

    promoted = ledger.events.get(run_id)
    assert len(promoted) == 1
    assert promoted[0]["stage"] == "CHECKPOINT"
    assert promoted[0]["source_event_id"] == "checkpoint-event-001"
    assert promoted[0]["input_tokens"] == 10
    assert promoted[0]["details"] == {"source": "pre-run"}
