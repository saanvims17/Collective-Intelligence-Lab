"""Execution orchestration for the four runtime architecture conditions.

This module is provider-agnostic. It deliberately does not define statistical
analysis, API budget enforcement, or benchmark sampling; those are separate
protocol components to freeze before pilot/confirmatory runs.
"""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from time import perf_counter_ns
from threading import RLock
from typing import Any, Callable, Protocol
from uuid import uuid4

from checkpoint.manager import load_checkpoint
from budget.guard import ConditionTokenBudget
from checkpoint.schema import (
    Checkpoint,
    CheckpointStatus,
    ExecutionState,
    TaskData,
)

from .c1 import StepExecution, StepExecutor
from .protocol_limits import protocol_limits_from_config
from .request_metrics import RequestMetrics


@dataclass(frozen=True)
class BranchResult:
    condition: str
    state: ExecutionState
    input_tokens: int
    output_tokens: int
    steps: int
    elapsed_ms: float = 0.0
    request_metrics: tuple[RequestMetrics, ...] = ()


@dataclass(frozen=True)
class AgentResult:
    agent_id: str
    state: ExecutionState
    input_tokens: int
    output_tokens: int
    steps: int
    elapsed_ms: float = 0.0
    request_metrics: tuple[RequestMetrics, ...] = ()


@dataclass(frozen=True)
class AggregationResult:
    state: ExecutionState
    input_tokens: int
    output_tokens: int
    elapsed_ms: float = 0.0
    request_metrics: RequestMetrics | None = None


@dataclass(frozen=True)
class ExperimentResult:
    checkpoint_id: str
    condition_a: BranchResult
    condition_b: BranchResult
    condition_c: BranchResult
    condition_d_agents: tuple[AgentResult, ...]
    condition_d_aggregation: AggregationResult
    condition_d_elapsed_ms: float = 0.0

    @property
    def condition_d(self) -> BranchResult:
        """Return the aggregate D result, including all three agents' usage."""
        states = self.condition_d_aggregation.state
        input_tokens = sum(a.input_tokens for a in self.condition_d_agents)
        input_tokens += self.condition_d_aggregation.input_tokens
        output_tokens = sum(a.output_tokens for a in self.condition_d_agents)
        output_tokens += self.condition_d_aggregation.output_tokens
        return BranchResult(
            condition="D",
            state=states,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            steps=sum(a.steps for a in self.condition_d_agents) + 1,
            elapsed_ms=self.condition_d_elapsed_ms or (
                max(a.elapsed_ms for a in self.condition_d_agents)
                + self.condition_d_aggregation.elapsed_ms
            ),
            request_metrics=tuple(
                metric
                for agent in self.condition_d_agents
                for metric in agent.request_metrics
            ) + (
                (self.condition_d_aggregation.request_metrics,)
                if self.condition_d_aggregation.request_metrics is not None
                else ()
            ),
        )


class Aggregator(Protocol):
    def __call__(
        self,
        checkpoint: Checkpoint,
        agent_states: tuple[ExecutionState, ...],
    ) -> AggregationResult:
        """Aggregate three isolated agent outputs into one final state."""
        ...


ExecutorFactory = Callable[[], StepExecutor]


def deterministic_condition_order(seed: int, task_id: str) -> tuple[str, ...]:
    """Return a task-specific SHA-256-ranked order for the four condition blocks."""
    if type(seed) is not int:
        raise ValueError("execution-order seed must be an integer.")
    if not isinstance(task_id, str) or not task_id.strip():
        raise ValueError("task_id must be a non-empty string.")
    conditions = ("A", "B", "C", "D")
    def rank(condition: str) -> tuple[str, str]:
        payload = f"race-execution-order-v1|{seed}|{task_id}|{condition}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest(), condition
    return tuple(sorted(conditions, key=rank))


def condition_order_from_config(
    config: dict[str, Any], task_id: str
) -> tuple[str, ...]:
    """Resolve the explicit randomized schedule or preserve legacy A/B/C/D order."""
    spec = config.get("execution_order")
    if spec is None:
        return ("A", "B", "C", "D")
    if not isinstance(spec, dict):
        raise ValueError("execution_order must be an object.")
    if spec.get("algorithm") != "sha256_rank_v1":
        raise ValueError("Unsupported execution-order derivation algorithm.")
    if spec.get("blocks") != ["A", "B", "C", "D"]:
        raise ValueError("execution_order.blocks must be exactly A, B, C, D.")
    return deterministic_condition_order(spec.get("seed"), task_id)


def _run_steps(
    *,
    task: TaskData,
    initial_state: ExecutionState,
    executor: StepExecutor,
    steps: int,
    first_step_number: int = 1,
    condition: str = "",
    progress_callback: Callable[[BranchResult], None] | None = None,
) -> BranchResult:
    if steps < 1:
        raise ValueError("post-checkpoint steps must be at least 1.")

    started_ns = perf_counter_ns()
    state = initial_state
    input_tokens = 0
    output_tokens = 0
    request_metrics = []

    for step_number in range(first_step_number, first_step_number + steps):
        result = executor(task, state, step_number)
        if not isinstance(result, StepExecution):
            raise TypeError("step executor must return StepExecution.")
        state = result.state
        input_tokens += result.input_tokens
        output_tokens += result.output_tokens
        if result.request_metrics is not None:
            request_metrics.append(result.request_metrics)
        if progress_callback is not None:
            progress_callback(BranchResult(
                condition=condition, state=state, input_tokens=input_tokens,
                output_tokens=output_tokens,
                steps=step_number - first_step_number + 1,
                elapsed_ms=(perf_counter_ns() - started_ns) / 1_000_000,
                request_metrics=tuple(request_metrics),
            ))

    return BranchResult(
        condition=condition,
        state=state,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        steps=steps,
        elapsed_ms=(perf_counter_ns() - started_ns) / 1_000_000,
        request_metrics=tuple(request_metrics),
    )


class FourConditionRunner:
    # Subclasses may opt out only when they implement a separate, explicit
    # experimental authorization protocol (for example, exploratory budgets).
    requires_local_qwen_protocol_approval = True
    """Run A/B/C/D from one validated checkpoint.

    A must receive the original executor instance that created the checkpoint,
    preserving its API response chain. B gets a fresh executor and original
    task. C gets a fresh executor and checkpoint state. Each D agent gets its
    own fresh executor and the same checkpoint/task objects. D agents cannot
    communicate through this runner; only their final structured states are
    passed to the aggregator.
    """

    def __init__(
        self,
        *,
        executor_factory: ExecutorFactory,
        aggregator: Aggregator,
        post_checkpoint_steps: int = 1,
    ) -> None:
        if post_checkpoint_steps < 1:
            raise ValueError("post_checkpoint_steps must be at least 1.")
        self.executor_factory = executor_factory
        self.aggregator = aggregator
        self.post_checkpoint_steps = post_checkpoint_steps
        self._condition_budgets: dict[str, ConditionTokenBudget] = {}
        # The guard is attached by run_and_persist; direct run() calls are
        # intentionally supported for mock executors without budget controls.
        self._required_budget_guard: Any | None = None
        self._created_executors: list[tuple[str, StepExecutor]] = []
        self._original_attempt_offset = 0
        self._partial_conditions: dict[str, BranchResult] = {}
        self._partial_agents: dict[str, AgentResult] = {}
        self._actual_condition_order: list[str] = []
        self._snapshot_lock = RLock()

    @property
    def actual_condition_order(self) -> tuple[str, ...]:
        """The order in which condition blocks were actually entered."""
        return tuple(self._actual_condition_order)

    def run_and_persist(
        self,
        *,
        checkpoint: Checkpoint,
        original_executor: StepExecutor,
        ledger: Any,
        run_id: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> tuple[str, ExperimentResult]:
        """Execute all conditions and automatically persist the experiment.

        Returns the immutable run ID and the in-memory result. If execution
        raises, a failed-run record is written before the original exception
        is re-raised. Observable partial branch and agent outputs are persisted.
        """
        resolved_run_id = run_id or f"run_{uuid4().hex}"
        started_at = datetime.now(timezone.utc).isoformat()
        run_config = {
            "post_checkpoint_steps": self.post_checkpoint_steps,
            "model_requested": checkpoint.metadata.model_id,
            "model_version": checkpoint.metadata.model_version,
            "model_digest": checkpoint.metadata.model_digest,
            "prompt_version": checkpoint.metadata.prompt_version,
            "runner": "FourConditionRunner",
        }
        if config:
            run_config.update(config)
        scheduled_order = condition_order_from_config(config or {}, checkpoint.task_id)
        execution_spec = (config or {}).get("execution_order")
        run_config["execution_order_record"] = {
            "algorithm": (
                execution_spec["algorithm"]
                if isinstance(execution_spec, dict)
                else "fixed_legacy_order_v1"
            ),
            "seed": execution_spec.get("seed") if isinstance(execution_spec, dict) else None,
            "task_id": checkpoint.task_id,
            "scheduled_order": list(scheduled_order),
            "actual_order": [],
        }

        try:
            original_guard = getattr(original_executor, "budget_guard", None)
            aggregator_guard = getattr(self.aggregator, "budget_guard", None)
            if original_guard is not None or aggregator_guard is not None:
                if original_guard is None or aggregator_guard is not original_guard:
                    raise ValueError(
                        "Initial C1, condition A, and the D aggregator must share "
                        "the same BudgetGuard instance."
                    )
                self._required_budget_guard = original_guard

            self._condition_budgets = {}
            self._created_executors = []
            self._partial_conditions = {}
            self._partial_agents = {}
            self._original_attempt_offset = len(
                getattr(original_executor, "request_attempts", ())
            )
            self._original_diagnostic_offset = len(
                getattr(original_executor, "request_diagnostics", ())
            )
            aggregator_attempts = getattr(self.aggregator, "request_attempts", None)
            if isinstance(aggregator_attempts, list):
                aggregator_attempts.clear()
            aggregator_diagnostics = getattr(
                self.aggregator, "request_diagnostics", None
            )
            if isinstance(aggregator_diagnostics, list):
                aggregator_diagnostics.clear()
            self._actual_condition_order = []
            result = self.run(
                checkpoint=checkpoint,
                original_executor=original_executor,
                pilot_config=config,
            )
            run_config["execution_order_record"]["actual_order"] = list(
                self._actual_condition_order
            )
            run_config["runtime_ms"] = {
                "A": result.condition_a.elapsed_ms,
                "B": result.condition_b.elapsed_ms,
                "C": result.condition_c.elapsed_ms,
                "D": result.condition_d.elapsed_ms,
                "D1": result.condition_d_agents[0].elapsed_ms,
                "D2": result.condition_d_agents[1].elapsed_ms,
                "D3": result.condition_d_agents[2].elapsed_ms,
                "D_aggregator": result.condition_d_aggregation.elapsed_ms,
            }
            run_config["initial_request_metrics"] = [
                metric.model_dump(mode="json")
                for metric in checkpoint.metadata.request_metrics
            ]
            run_config["initial_request_attempts"] = [
                attempt.model_dump(mode="json")
                for attempt in checkpoint.metadata.request_attempts
            ]
            run_config["request_attempts"] = self._collect_request_attempts(
                original_executor, checkpoint
            )
            run_config["request_diagnostics"] = (
                self._collect_request_diagnostics(original_executor)
            )
            run_config["request_metrics"] = {
                "A": [asdict(metric) for metric in result.condition_a.request_metrics],
                "B": [asdict(metric) for metric in result.condition_b.request_metrics],
                "C": [asdict(metric) for metric in result.condition_c.request_metrics],
                "D1": [asdict(metric) for metric in result.condition_d_agents[0].request_metrics],
                "D2": [asdict(metric) for metric in result.condition_d_agents[1].request_metrics],
                "D3": [asdict(metric) for metric in result.condition_d_agents[2].request_metrics],
                "D_aggregator": (
                    asdict(result.condition_d_aggregation.request_metrics)
                    if result.condition_d_aggregation.request_metrics is not None
                    else None
                ),
            }
            if self._condition_budgets:
                run_config["condition_token_budgets"] = {
                    name: budget.snapshot()
                    for name, budget in self._condition_budgets.items()
                }
            exploratory_snapshots = self._collect_exploratory_budget_snapshots()
            if exploratory_snapshots:
                run_config["exploratory_condition_budgets"] = exploratory_snapshots
            if self._required_budget_guard is not None:
                run_config["budget_snapshot_after"] = (
                    self._required_budget_guard.snapshot()
                )
        except Exception as exc:
            run_config["execution_order_record"]["actual_order"] = list(
                self._actual_condition_order
            )
            run_config["initial_request_attempts"] = [
                attempt.model_dump(mode="json")
                for attempt in checkpoint.metadata.request_attempts
            ]
            run_config["request_attempts_on_failure"] = (
                self._collect_request_attempts(original_executor, checkpoint)
            )
            run_config["request_diagnostics_on_failure"] = (
                self._collect_request_diagnostics(original_executor)
            )
            if self._condition_budgets:
                run_config["condition_token_budgets_on_failure"] = {
                    name: budget.snapshot()
                    for name, budget in self._condition_budgets.items()
                }
            exploratory_snapshots = self._collect_exploratory_budget_snapshots()
            if exploratory_snapshots:
                run_config["exploratory_condition_budgets_on_failure"] = exploratory_snapshots
            snapshot = getattr(self._required_budget_guard, "snapshot", None)
            if callable(snapshot):
                run_config["budget_snapshot_on_failure"] = snapshot()
            run_config["partial_execution"] = {
                "conditions": {
                    name: {"steps_completed": branch.steps,
                           "steps_expected": 3 * self.post_checkpoint_steps + 1 if name == "C" else self.post_checkpoint_steps,
                           "request_metrics": [asdict(item) for item in branch.request_metrics]}
                    for name, branch in self._partial_conditions.items()
                },
                "agents": {
                    name: {"steps_completed": agent.steps,
                           "steps_expected": self.post_checkpoint_steps,
                           "request_metrics": [asdict(item) for item in agent.request_metrics]}
                    for name, agent in self._partial_agents.items()
                },
                "aggregator_completed": False,
            }
            finished_at = datetime.now(timezone.utc).isoformat()
            try:
                ledger.save_failure(
                    run_id=resolved_run_id,
                    checkpoint=checkpoint,
                    config=run_config,
                    started_at=started_at,
                    finished_at=finished_at,
                    error={
                        "exception_type": type(exc).__name__,
                        "message": str(exc),
                    },
                    partial_conditions=dict(self._partial_conditions),
                    partial_agents=tuple(self._partial_agents[name] for name in sorted(self._partial_agents)),
                )
            except Exception as persistence_error:
                exc.add_note(
                    "Additionally, the failed-run record could not be saved: "
                    f"{persistence_error!r}"
                )
            raise
        finally:
            self._required_budget_guard = None

        finished_at = datetime.now(timezone.utc).isoformat()
        ledger.save_result(
            run_id=resolved_run_id,
            checkpoint=checkpoint,
            result=result,
            config=run_config,
            started_at=started_at,
            finished_at=finished_at,
        )
        return resolved_run_id, result

    def _collect_exploratory_budget_snapshots(self) -> dict[str, dict[str, Any]]:
        """Collect opt-in external condition budgets without changing legacy pools.

        Exploratory adapters expose a shared mapping. Deduplicate by condition
        label so D1/D2/D3 and the aggregator persist one common D snapshot.
        """
        snapshots: dict[str, dict[str, Any]] = {}
        candidates = [self.aggregator]
        candidates.extend(executor for _, executor in self._created_executors)
        for candidate in candidates:
            budgets = getattr(candidate, "exploratory_budgets", None)
            if not isinstance(budgets, dict):
                continue
            for condition, budget in budgets.items():
                if condition in snapshots:
                    continue
                snapshot = getattr(budget, "snapshot", None)
                if callable(snapshot):
                    snapshots[condition] = snapshot()
        return snapshots

    def _record_condition_progress(self, branch: BranchResult) -> None:
        with self._snapshot_lock:
            self._partial_conditions[branch.condition] = branch

    def _record_agent_progress(self, agent: AgentResult) -> None:
        with self._snapshot_lock:
            self._partial_agents[agent.agent_id] = agent

    def _collect_request_attempts(
        self, original_executor: StepExecutor, checkpoint: Checkpoint
    ) -> dict[str, list[dict[str, Any]]]:
        """Collect request attempts, including attempts from failed branches."""
        collected: dict[str, list[dict[str, Any]]] = {}
        original_attempts = getattr(original_executor, "request_attempts", ())
        collected["A"] = [
            asdict(attempt)
            for attempt in original_attempts[self._original_attempt_offset:]
        ]
        for stage, executor in self._created_executors:
            collected[stage] = [
                asdict(attempt)
                for attempt in getattr(executor, "request_attempts", ())
            ]
        aggregator_attempts = getattr(self.aggregator, "request_attempts", ())
        collected["D_aggregator"] = [
            asdict(attempt) for attempt in aggregator_attempts
        ]
        return collected

    def _collect_request_diagnostics(
        self, original_executor: StepExecutor
    ) -> dict[str, list[dict[str, Any]]]:
        """Collect metadata-only request diagnostics, including failed branches."""
        collected: dict[str, list[dict[str, Any]]] = {}
        original = getattr(original_executor, "request_diagnostics", ())
        offset = getattr(self, "_original_diagnostic_offset", 0)
        collected["A"] = [
            asdict(item) for item in original[offset:]
        ]
        for stage, executor in self._created_executors:
            collected[stage] = [
                asdict(item)
                for item in getattr(executor, "request_diagnostics", ())
            ]
        aggregator = getattr(self.aggregator, "request_diagnostics", ())
        collected["D_aggregator"] = [
            asdict(item) for item in aggregator
        ]
        return collected

    def _create_executor(self, stage: str) -> StepExecutor:
        """Create an isolated executor and label its budget stage when supported."""
        executor = self.executor_factory()
        self._created_executors.append((stage, executor))
        executor_guard = getattr(executor, "budget_guard", None)
        if executor_guard is not None and self._required_budget_guard is None:
            raise ValueError(
                f"Executor for condition {stage} is API-budgeted, but the initial "
                "executor and aggregator were not configured with one shared "
                "BudgetGuard. Use run_and_persist() with a shared guard."
            )
        if (
            self._required_budget_guard is not None
            and executor_guard is not self._required_budget_guard
        ):
            raise ValueError(
                f"Executor for condition {stage} does not share the experiment BudgetGuard."
            )
        if hasattr(executor, "budget_stage"):
            executor.budget_stage = stage
        return executor

    def run_from_file(
        self,
        *,
        checkpoint_path: str,
        original_executor: StepExecutor,
    ) -> ExperimentResult:
        """Load and hash-verify the checkpoint before executing any branch."""
        checkpoint = load_checkpoint(checkpoint_path)
        return self.run(checkpoint=checkpoint, original_executor=original_executor)

    def run(
        self,
        *,
        checkpoint: Checkpoint,
        original_executor: StepExecutor,
        pilot_config: dict[str, Any] | None = None,
    ) -> ExperimentResult:
        self._condition_budgets = {}
        with self._snapshot_lock:
            self._partial_conditions = {}
            self._partial_agents = {}
        self._actual_condition_order = []
        # Do not carry a previous run's D pool into a later unbudgeted run.
        if hasattr(self.aggregator, "condition_budget"):
            self.aggregator.condition_budget = None
        original_guard = getattr(original_executor, "budget_guard", None)
        aggregator_guard = getattr(self.aggregator, "budget_guard", None)
        if original_guard is not None or aggregator_guard is not None:
            if (
                self._required_budget_guard is None
                or original_guard is not self._required_budget_guard
                or aggregator_guard is not self._required_budget_guard
            ):
                raise ValueError(
                    "Budget-controlled execution must use run_and_persist() so "
                    "the shared spend guard and matched C/D token pools are validated."
                )
        task = checkpoint.task
        checkpoint_state = checkpoint.execution_state
        steps = self.post_checkpoint_steps

        # Construct and validate every fresh branch before the first API call.
        # This prevents a mismatched budget guard from being discovered only
        # after condition A has already spent tokens.
        b_executor = self._create_executor("B")
        c_executor = self._create_executor("C")
        d_executors = [
            self._create_executor(f"D{index}") for index in range(1, 4)
        ]

        checkpoint_mode = (pilot_config or {}).get(
            "checkpoint_execution_mode", "stateful_history"
        )
        if checkpoint_mode not in {
            "stateful_history", "stateless_observable_state"
        }:
            raise ValueError("Unsupported checkpoint_execution_mode.")
        if checkpoint_mode != "stateful_history":
            for stage, executor in [
                ("C", c_executor),
                ("D1", d_executors[0]),
                ("D2", d_executors[1]),
                ("D3", d_executors[2]),
            ]:
                if not hasattr(executor, "conversation_mode"):
                    raise TypeError(
                        f"Executor for {stage} does not support checkpoint execution modes."
                    )
                executor.conversation_mode = checkpoint_mode

        # Detect local-Qwen participation across every condition before
        # choosing the budget-validation path. Authorization must not depend on
        # whether all C/D components happen to expose the token-budget interface.
        all_executors = [
            ("A", original_executor),
            ("B", b_executor),
            ("C", c_executor),
            ("D1", d_executors[0]),
            ("D2", d_executors[1]),
            ("D3", d_executors[2]),
            ("D_aggregator", self.aggregator),
        ]
        local_qwen_provenance = any(
            hasattr(executor, "model_digest") for _, executor in all_executors
        )
        local_budget_runtime = any(
            getattr(executor, "supports_condition_token_budget", False)
            for _, executor in all_executors
        )
        if local_qwen_provenance and self.requires_local_qwen_protocol_approval:
            authorization = (pilot_config or {}).get(
                "approval", (pilot_config or {}).get("pilot_authorization")
            )
            required_approvals = (
                "protocol_approved",
                "sampling_seed_approved",
                "manifest_creation_approved",
                "runtime_model_approved",
                "resource_limits_approved",
                "cost_accounting_approved",
                "live_inference_approved",
            )
            pilot_details = (pilot_config or {}).get("pilot")
            expected_protocol_version = (
                pilot_details.get("protocol_version")
                if isinstance(pilot_details, dict)
                else None
            )
            approval_protocol_version = (pilot_config or {}).get(
                "approval_protocol_version"
            )
            if (
                (pilot_config or {}).get("status") != "approved"
                or not isinstance(authorization, dict)
                or any(authorization.get(key) is not True for key in required_approvals)
            ):
                raise PermissionError(
                    "Local-Qwen pilot execution is blocked until all seven "
                    "explicit approval flags are true."
                )
            if (
                expected_protocol_version not in {"1.2", "1.3"}
                or approval_protocol_version != expected_protocol_version
            ):
                raise PermissionError(
                    "Local-Qwen pilot approvals must be explicitly bound to Protocol 1.2 or 1.3; "
                    "missing or mismatched configured protocol versions are rejected."
                )
            if expected_protocol_version == "1.2":
                raise PermissionError(
                    "Protocol 1.2 authorization was consumed by the halted 2026-12-30 attempt; "
                    "no further inference is permitted under that approval."
                )
            try:
                protocol_limits_from_config(pilot_config or {})
            except ValueError as exc:
                raise PermissionError(
                    "Local-Qwen execution requires a complete, version-matched resource policy."
                ) from exc

        if local_budget_runtime or local_qwen_provenance:
            expected_model = checkpoint.metadata.model_id
            if not isinstance(expected_model, str) or not expected_model.strip():
                raise ValueError(
                    "Local runtime experiments require a non-empty checkpoint model_id."
                )
            expected_digest = checkpoint.metadata.model_digest
            if local_qwen_provenance and (
                not isinstance(expected_digest, str) or not expected_digest.strip()
            ):
                raise ValueError(
                    "Local-Qwen experiments require a checkpoint model_digest."
                )
            mismatches = []
            for stage, executor in all_executors:
                actual_model = getattr(executor, "model", None)
                if actual_model != expected_model:
                    mismatches.append(
                        f"{stage}={actual_model!r} (checkpoint={expected_model!r})"
                    )
                if local_qwen_provenance:
                    actual_digest = getattr(executor, "model_digest", None)
                    if actual_digest != expected_digest:
                        mismatches.append(
                            f"{stage} digest={actual_digest!r} (checkpoint={expected_digest!r})"
                        )
            if mismatches:
                raise ValueError(
                    "Local-Qwen model provenance mismatch: " + "; ".join(mismatches)
                )

        # The primary C-vs-D comparison receives identical aggregate input and
        # output token ceilings. D's pool is shared by its three concurrent
        # agents and its aggregator; repeated checkpoint input is charged each
        # time an agent receives it. A/B remain diagnostic baselines.
        participants = [c_executor, *d_executors, self.aggregator]
        local_token_budget = all(
            getattr(item, "supports_condition_token_budget", False)
            for item in participants
        )

        if self._required_budget_guard is not None or local_token_budget:
            models = {getattr(item, "model", None) for item in participants}
            input_limits = {
                getattr(item, "max_input_tokens_per_call", None)
                for item in participants
            }
            output_limits = {
                getattr(item, "max_output_tokens", None) for item in participants
            }
            # Serialized request-byte ceilings are a local Ollama safeguard.
            # Legacy/API-budgeted executors do not expose this setting; keep
            # their existing model and token-limit matching checks unchanged.
            request_byte_limits = (
                {
                    getattr(item, "max_request_bytes_per_call", None)
                    for item in participants
                }
                if local_token_budget
                else set()
            )
            preflight_byte_limits = (
                {
                    getattr(item, "max_preflight_request_bytes_per_call", None)
                    for item in participants
                }
                if local_token_budget
                else set()
            )
            if (
                len(models) != 1
                or None in models
                or len(input_limits) != 1
                or None in input_limits
                or len(output_limits) != 1
                or None in output_limits
                or (
                    local_token_budget
                    and (
                        len(request_byte_limits) != 1
                        or None in request_byte_limits
                        or len(preflight_byte_limits) != 1
                        or None in preflight_byte_limits
                    )
                )
            ):
                raise ValueError(
                    "C, all D agents, and the D aggregator must use the same model "
                    "and per-call input/output limits for matched resource allocation; "
                    "local-budget participants must also share hard and calibrated "
                    "preflight request-byte thresholds."
                )
            max_input = next(iter(input_limits))
            max_output = next(iter(output_limits))
            d_call_ceiling = 3 * steps + 1
            matched_budget = {
                "input_token_limit": max_input * d_call_ceiling,
                "output_token_limit": max_output * d_call_ceiling,
            }
            c_budget = ConditionTokenBudget(condition="C", **matched_budget)
            d_budget = ConditionTokenBudget(condition="D", **matched_budget)
            c_executor.condition_budget = c_budget
            for executor in d_executors:
                executor.condition_budget = d_budget
            self.aggregator.condition_budget = d_budget
            self._condition_budgets = {"C": c_budget, "D": d_budget}

        condition_order = condition_order_from_config(
            pilot_config or {}, checkpoint.task_id
        )
        results: dict[str, Any] = {}

        def execute_a() -> None:
            # A retains the exact executor instance and its complete history.
            if hasattr(original_executor, "budget_stage"):
                original_executor.budget_stage = "A"
            result = _run_steps(
                task=task,
                initial_state=checkpoint_state,
                executor=original_executor,
                steps=steps,
                first_step_number=len(checkpoint_state.completed_steps) + 1,
                condition="A",
                progress_callback=self._record_condition_progress,
            )
            results["A"] = BranchResult(
                "A", result.state, result.input_tokens, result.output_tokens,
                result.steps, result.elapsed_ms, result.request_metrics
            )

        def execute_b() -> None:
            # B restarts from the original task and fixed evidence.
            result = _run_steps(
                task=task,
                initial_state=ExecutionState(status=CheckpointStatus.INCOMPLETE),
                executor=b_executor,
                steps=steps,
                first_step_number=1,
                condition="B",
                progress_callback=self._record_condition_progress,
            )
            results["B"] = BranchResult(
                "B", result.state, result.input_tokens, result.output_tokens,
                result.steps, result.elapsed_ms, result.request_metrics
            )

        def execute_c() -> None:
            # C uses a fresh executor and the observable checkpoint. Under
            # Protocol 1.4 its requests are stateless reconstructions from this
            # state, not continuations of a retained raw transcript.
            c_steps = 3 * steps + 1
            result = _run_steps(
                task=task,
                initial_state=checkpoint_state,
                executor=c_executor,
                steps=c_steps,
                first_step_number=len(checkpoint_state.completed_steps) + 1,
                condition="C",
                progress_callback=self._record_condition_progress,
            )
            results["C"] = BranchResult(
                "C", result.state, result.input_tokens, result.output_tokens,
                result.steps, result.elapsed_ms, result.request_metrics
            )

        def execute_d() -> None:
            # D is one indivisible block: three isolated replicas run in
            # parallel, followed immediately by centralized aggregation.
            d_started_ns = perf_counter_ns()

            def run_d_agent(index: int, executor: StepExecutor) -> AgentResult:
                result = _run_steps(
                    task=task,
                    initial_state=checkpoint_state,
                    executor=executor,
                    steps=steps,
                    first_step_number=len(checkpoint_state.completed_steps) + 1,
                    condition=f"D{index}",
                    progress_callback=lambda branch: self._record_agent_progress(
                        AgentResult(
                            agent_id=f"D{index}",
                            state=branch.state,
                            input_tokens=branch.input_tokens,
                            output_tokens=branch.output_tokens,
                            steps=branch.steps,
                            elapsed_ms=branch.elapsed_ms,
                            request_metrics=branch.request_metrics,
                        )
                    ),
                )
                agent = AgentResult(
                    agent_id=f"D{index}",
                    state=result.state,
                    input_tokens=result.input_tokens,
                    output_tokens=result.output_tokens,
                    steps=result.steps,
                    elapsed_ms=result.elapsed_ms,
                    request_metrics=result.request_metrics,
                )
                self._record_agent_progress(agent)
                return agent

            with ThreadPoolExecutor(max_workers=3) as pool:
                futures = [
                    pool.submit(run_d_agent, index, executor)
                    for index, executor in enumerate(d_executors, start=1)
                ]
                # Preserve D1/D2/D3 identity order, not completion order.
                agent_results = [future.result() for future in futures]

            agent_states = tuple(item.state for item in agent_results)
            aggregation_started_ns = perf_counter_ns()
            aggregation = self.aggregator(checkpoint, agent_states)
            aggregation_elapsed_ms = (
                perf_counter_ns() - aggregation_started_ns
            ) / 1_000_000
            if not isinstance(aggregation, AggregationResult):
                raise TypeError("aggregator must return AggregationResult.")
            results["D_agents"] = tuple(agent_results)
            results["D_aggregation"] = replace(
                aggregation, elapsed_ms=aggregation_elapsed_ms
            )
            results["D_elapsed_ms"] = (
                perf_counter_ns() - d_started_ns
            ) / 1_000_000

        dispatch = {
            "A": execute_a,
            "B": execute_b,
            "C": execute_c,
            "D": execute_d,
        }
        for condition in condition_order:
            self._actual_condition_order.append(condition)
            dispatch[condition]()

        return ExperimentResult(
            checkpoint_id=checkpoint.checkpoint_id,
            condition_a=results["A"],
            condition_b=results["B"],
            condition_c=results["C"],
            condition_d_agents=results["D_agents"],
            condition_d_aggregation=results["D_aggregation"],
            condition_d_elapsed_ms=results["D_elapsed_ms"],
        )
