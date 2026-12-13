"""Dependency-injected Ollama feasibility orchestration.

This module does not sample benchmark data or construct a network client.
Callers must supply an agent-facing MuSiQue example and preconfigured local
Ollama adapters. Both a code-level flag and the config approval flag are
required before any supplied executor can be invoked.
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from time import perf_counter_ns
from typing import Any, Callable
from uuid import uuid4
from urllib.parse import urlparse

from agent.c1 import C1Agent, StepExecution, StepExecutor
from agent.experiment_runner import FourConditionRunner, ExperimentResult
from checkpoint.manager import calculate_checkpoint_hash, load_checkpoint
from checkpoint.schema import Checkpoint, ExecutionState
from persistence.experiment_ledger import ExperimentLedger

from .musique import MuSiQueExample
from .musique_checkpoint import run_musique_example_to_checkpoint


class _ObservedStepExecutor:
    """Transparent executor proxy that records observable call outcomes."""

    def __init__(self, target: StepExecutor, stage: str, events: list[dict[str, Any]]):
        object.__setattr__(self, "_target", target)
        object.__setattr__(self, "_stage", stage)
        object.__setattr__(self, "_events", events)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._target, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in {"_target", "_stage", "_events"}:
            object.__setattr__(self, name, value)
        elif name == "budget_stage":
            object.__setattr__(self, "_stage", str(value))
            if hasattr(self._target, "budget_stage"):
                setattr(self._target, "budget_stage", value)
        else:
            setattr(self._target, name, value)

    def __call__(
        self, task: Any, previous_state: ExecutionState, step_number: int
    ) -> StepExecution:
        attempts = getattr(self._target, "request_attempts", ())
        offset = len(attempts)
        started = perf_counter_ns()
        try:
            result = self._target(task, previous_state, step_number)
        except Exception as exc:
            elapsed = (perf_counter_ns() - started) / 1_000_000
            new_attempts = list(getattr(self._target, "request_attempts", ()))[offset:]
            transport = new_attempts[-1].status if new_attempts else "not_attempted"
            usage = getattr(self._target, "last_response_usage", None)
            usage = usage if isinstance(usage, dict) else {}
            self._events.append({
                "event_id": uuid4().hex,
                "stage": self._stage,
                "step_number": step_number,
                "status": "failed",
                **({"input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"]} if "input_tokens" in usage and "output_tokens" in usage else {}),
                "transport_status": transport,
                "validation_status": (
                    "failed" if transport == "succeeded" else "not_reached"
                ),
                "latency_ms": elapsed,
                "state": previous_state.model_dump(mode="json"),
                "error_type": type(exc).__name__,
                "error_message": str(exc),
                "details": {
                    "request_attempts": [asdict(item) for item in new_attempts],
                    "usage_accounting": "validated_response_usage" if usage else "unavailable_or_unvalidated",
                },
            })
            raise

        elapsed = (perf_counter_ns() - started) / 1_000_000
        new_attempts = list(getattr(self._target, "request_attempts", ()))[offset:]
        metric = result.request_metrics
        self._events.append({
                "event_id": uuid4().hex,
            "stage": self._stage,
            "step_number": step_number,
            "status": "succeeded",
            "transport_status": "succeeded" if new_attempts else "not_observed",
            "validation_status": "passed",
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "latency_ms": (
                metric.generation_latency_ms if metric is not None else elapsed
            ),
            "state": result.state.model_dump(mode="json"),
            "details": {
                "request_attempts": [asdict(item) for item in new_attempts],
            },
        })
        return result


class _ObservedAggregator:
    """Transparent aggregator proxy with the same event semantics."""

    def __init__(self, target: Any, events: list[dict[str, Any]]):
        self._target = target
        self._events = events

    def __getattr__(self, name: str) -> Any:
        return getattr(self._target, name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in {"_target", "_events"}:
            object.__setattr__(self, name, value)
        else:
            setattr(self._target, name, value)

    def __call__(
        self, checkpoint: Checkpoint, agent_states: tuple[ExecutionState, ...]
    ) -> Any:
        attempts = getattr(self._target, "request_attempts", ())
        offset = len(attempts)
        started = perf_counter_ns()
        try:
            result = self._target(checkpoint, agent_states)
        except Exception as exc:
            elapsed = (perf_counter_ns() - started) / 1_000_000
            new_attempts = list(getattr(self._target, "request_attempts", ()))[offset:]
            transport = new_attempts[-1].status if new_attempts else "not_attempted"
            usage = getattr(self._target, "last_response_usage", None)
            usage = usage if isinstance(usage, dict) else {}
            self._events.append({
                "event_id": uuid4().hex,
                "stage": "D_aggregator",
                "step_number": 1,
                "status": "failed",
                **({"input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"]} if "input_tokens" in usage and "output_tokens" in usage else {}),
                "transport_status": transport,
                "validation_status": (
                    "failed" if transport == "succeeded" else "not_reached"
                ),
                "latency_ms": elapsed,
                "error_type": type(exc).__name__,
                "error_message": str(exc),
                "details": {
                    "request_attempts": [asdict(item) for item in new_attempts],
                    "usage_accounting": "validated_response_usage" if usage else "unavailable_or_unvalidated",
                },
            })
            raise

        elapsed = (perf_counter_ns() - started) / 1_000_000
        new_attempts = list(getattr(self._target, "request_attempts", ()))[offset:]
        metric = result.request_metrics
        self._events.append({
                "event_id": uuid4().hex,
            "stage": "D_aggregator",
            "step_number": 1,
            "status": "succeeded",
            "transport_status": "succeeded" if new_attempts else "not_observed",
            "validation_status": "passed",
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "latency_ms": metric.generation_latency_ms if metric else elapsed,
            "state": result.state.model_dump(mode="json"),
            "details": {
                "request_attempts": [asdict(item) for item in new_attempts],
            },
        })
        return result


def _validate_execution_gate(
    config: dict[str, Any], *, allow_live_execution: bool
) -> tuple[dict[str, Any], dict[str, Any]]:
    runtime = config.get("runtime", {})
    model = config.get("model", {})
    execution = config.get("execution", {})
    approval = config.get("live_execution", {})
    if allow_live_execution is not True or approval.get("approved") is not True:
        raise PermissionError(
            "Ollama execution is blocked: both allow_live_execution=True and "
            "config.live_execution.approved=True are required."
        )
    if runtime.get("provider") != "Ollama" or runtime.get("local_only") is not True:
        raise ValueError("Only an explicitly local Ollama runtime is supported.")
    if runtime.get("cloud_features_disabled") is not True:
        raise ValueError("Cloud features must be explicitly disabled.")
    endpoint = urlparse(str(runtime.get("endpoint", "")))
    if endpoint.scheme != "http" or endpoint.hostname not in {
        "127.0.0.1", "localhost", "::1"
    }:
        raise ValueError("The Ollama endpoint must be an HTTP loopback address.")
    resources = config.get("resource_controls", {})
    if resources.get("network_access_required") is not False:
        raise ValueError("The feasibility runtime must not require network access.")
    if resources.get("paid_api_budget_guard") is not False:
        raise ValueError("Paid API budget controls must remain disabled for local Ollama.")
    if model.get("provider") != "Ollama" or not model.get("model_id"):
        raise ValueError("A configured Ollama model_id is required.")
    if not isinstance(model.get("model_digest"), str) or not model["model_digest"].strip():
        raise ValueError("The exact local model digest must be recorded before execution.")
    if execution.get("post_checkpoint_steps") != 1:
        raise ValueError("This feasibility protocol requires post_checkpoint_steps=1.")
    if execution.get("generation_calls_per_task") != 11:
        raise ValueError("This feasibility protocol requires 11 calls per task.")
    return model, execution


def _normalize_loopback_endpoint(value: Any, *, label: str) -> str:
    """Return a canonical HTTP loopback endpoint or fail closed."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty HTTP loopback URL.")
    parsed = urlparse(value.strip())
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.params
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(f"{label} must be an HTTP loopback origin without credentials or extra URL components.")
    return f"http://{parsed.netloc}".rstrip("/")


def _validate_adapter_configuration(
    adapter: Any,
    *,
    expected_model: str,
    expected_endpoint: str,
    adapter_name: str,
) -> None:
    """Ensure a supplied adapter matches the approved local model and endpoint."""
    try:
        actual_model = adapter.model
        actual_endpoint = adapter.base_url
    except Exception as exc:
        raise ValueError(
            f"{adapter_name} must expose verifiable model and base_url attributes."
        ) from exc

    if not isinstance(actual_model, str) or actual_model != expected_model:
        raise ValueError(
            f"{adapter_name} model does not match the approved model_id."
        )
    approved_endpoint = _normalize_loopback_endpoint(
        expected_endpoint, label="Configured runtime.endpoint"
    )
    adapter_endpoint = _normalize_loopback_endpoint(
        actual_endpoint, label=f"{adapter_name} base_url"
    )
    if adapter_endpoint != approved_endpoint:
        raise ValueError(
            f"{adapter_name} base_url does not match the approved runtime.endpoint."
        )


def _validated_executor_factory(
    factory: Callable[[], StepExecutor],
    *,
    expected_model: str,
    expected_endpoint: str,
) -> Callable[[], StepExecutor]:
    """Validate each fresh executor before exposing it to the experiment runner."""
    def create_validated_executor() -> StepExecutor:
        executor = factory()
        _validate_adapter_configuration(
            executor,
            expected_model=expected_model,
            expected_endpoint=expected_endpoint,
            adapter_name="Factory-created executor",
        )
        return executor

    return create_validated_executor


def run_ollama_task(
    *,
    example: MuSiQueExample,
    config: dict[str, Any],
    initial_executor: StepExecutor,
    executor_factory: Callable[[], StepExecutor],
    aggregator: Any,
    ledger: ExperimentLedger,
    checkpoint_directory: str | Path,
    checkpoint_id: str,
    allow_live_execution: bool = False,
    run_id: str | None = None,
    model_version: str | None = None,
    prompt_version: str | None = None,
) -> tuple[str, Checkpoint, ExperimentResult, Path]:
    """Create one one-step checkpoint, verify it, then run and persist A/B/C/D.

    This function deliberately accepts one already-selected example. It does
    not invoke the sampler, read a manifest, or select benchmark records.
    """
    model_config, execution_config = _validate_execution_gate(
        config, allow_live_execution=allow_live_execution
    )
    expected_model = str(model_config["model_id"])
    expected_endpoint = str(config["runtime"]["endpoint"])
    _validate_adapter_configuration(
        initial_executor,
        expected_model=expected_model,
        expected_endpoint=expected_endpoint,
        adapter_name="Initial checkpoint executor",
    )
    _validate_adapter_configuration(
        aggregator,
        expected_model=expected_model,
        expected_endpoint=expected_endpoint,
        adapter_name="Central aggregator",
    )

    checkpoint_after_steps = 1
    post_checkpoint_steps = int(execution_config["post_checkpoint_steps"])
    if checkpoint_after_steps + 8 * post_checkpoint_steps + 2 != 11:
        raise ValueError("Configured step counts do not reconcile to 11 calls.")

    resolved_run_id = run_id or f"ollama_{uuid4().hex}"
    events: list[dict[str, Any]] = []
    observed_initial = _ObservedStepExecutor(initial_executor, "CHECKPOINT", events)

    # Treat checkpoint construction, persistence verification, runner setup,
    # and condition execution as one failure boundary. Any observed calls
    # must be retained even when failure occurs before the runner starts.
    try:
        c1 = C1Agent(checkpoint_directory=checkpoint_directory)
        checkpoint, checkpoint_path = run_musique_example_to_checkpoint(
            example,
            c1_agent=c1,
            step_executor=observed_initial,
            checkpoint_id=checkpoint_id,
            checkpoint_after_steps=checkpoint_after_steps,
            model_id=str(model_config["model_id"]),
            model_version=model_version or str(model_config["model_digest"]),
            prompt_version=prompt_version,
        )

        # load_checkpoint verifies the persisted checkpoint digest before any arm.
        verified = load_checkpoint(str(checkpoint_path))
        if calculate_checkpoint_hash(verified) != calculate_checkpoint_hash(checkpoint):
            raise RuntimeError("Persisted checkpoint hash does not match captured checkpoint.")

        validated_factory = _validated_executor_factory(
            executor_factory,
            expected_model=expected_model,
            expected_endpoint=expected_endpoint,
        )
        observed_factory = lambda: _ObservedStepExecutor(
            validated_factory(), "UNASSIGNED", events
        )
        observed_aggregator = _ObservedAggregator(aggregator, events)
        runner = FourConditionRunner(
            executor_factory=observed_factory,
            aggregator=observed_aggregator,
            post_checkpoint_steps=post_checkpoint_steps,
            enforce_matched_token_budget=True,
        )
        saved_run_id, result = runner.run_and_persist(
            checkpoint=verified,
            original_executor=observed_initial,
            ledger=ledger,
            run_id=resolved_run_id,
            config={
                "runtime_provider": "Ollama",
                "checkpoint_after_steps": checkpoint_after_steps,
                "generation_calls_per_task_expected": 11,
                "checkpoint_sha256": calculate_checkpoint_hash(verified),
                "local_scheduler_slots": runtime_slots(config),
            },
        )
    except Exception as exc:
        try:
            ledger.save_execution_events(
                resolved_run_id, events, allow_pre_run=True
            )
        except Exception as persistence_error:
            # Preserve the original execution exception while making the
            # secondary event-persistence failure visible to the caller.
            exc.add_note(
                "Additionally, execution events could not be persisted: "
                f"{persistence_error!r}"
            )
        raise

    ledger.save_execution_events(saved_run_id, events)
    return saved_run_id, verified, result, checkpoint_path


def runtime_slots(config: dict[str, Any]) -> int | None:
    value = config.get("runtime", {}).get("num_parallel")
    return value if type(value) is int and value > 0 else None
