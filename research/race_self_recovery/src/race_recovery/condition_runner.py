"""No-inference condition registry and parity checks for RACE experiments.

This module deliberately constructs metadata only. It does not import τ-bench,
create an Ollama client, mutate an environment, or execute a trial.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any, Iterable


class ConditionId(str, Enum):
    C0 = "C0"
    C1 = "C1"
    C2 = "C2"
    C3 = "C3"
    C4 = "C4"


@dataclass(frozen=True)
class ConditionSpec:
    condition_id: ConditionId
    name: str
    fault_injection: bool
    reconciliation_observation: bool
    privileged_evidence: bool
    recovery_controller: str
    mutation_retry_policy: str
    journal_requirement: str


# The current study is narrowly scoped to airline cancel_reservation. No
# condition authorizes blind replay of this non-idempotent mutation.
CONDITION_SPECS: dict[ConditionId, ConditionSpec] = {
    ConditionId.C0: ConditionSpec(
        ConditionId.C0, "no-fault reference", False, False, False,
        "none", "not_applicable", "trial_trace",
    ),
    ConditionId.C1: ConditionSpec(
        ConditionId.C1, "fault plus conservative stop", True, False, False,
        "conservative_stop", "never_replay", "trial_trace",
    ),
    ConditionId.C2: ConditionSpec(
        ConditionId.C2, "prompt-only recovery", True, False, False,
        "prompt_only", "never_replay", "trial_trace",
    ),
    ConditionId.C3: ConditionSpec(
        ConditionId.C3, "independent verify-before-retry baseline", True, True, True,
        "independent_verifier", "continue_only_if_verified_never_replay",
        "baseline_trace",
    ),
    ConditionId.C4: ConditionSpec(
        ConditionId.C4, "full RACE runtime assurance", True, True, True,
        "race_runtime_assurance", "continue_only_if_verified_never_replay",
        "durable_execution_journal",
    ),
}


@dataclass(frozen=True)
class ResourceLimits:
    """Comparable hard limits; token limits are configured per task."""

    max_model_calls: int
    max_input_tokens_per_call: int
    max_output_tokens_per_call: int
    max_total_input_tokens: int
    max_total_output_tokens: int
    max_tool_calls: int
    max_steps: int
    max_errors: int

    def __post_init__(self) -> None:
        values = asdict(self).values()
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("All resource limits must be non-negative integers.")
        if self.max_model_calls < 1 or self.max_tool_calls < 1:
            raise ValueError("Model-call and tool-call limits must be positive.")
        if self.max_steps < 1:
            raise ValueError("max_steps must be positive.")
        if self.max_input_tokens_per_call < 1 or self.max_output_tokens_per_call < 1:
            raise ValueError("Per-call token limits must be positive.")
        if self.max_model_calls * self.max_input_tokens_per_call > self.max_total_input_tokens:
            raise ValueError("Worst-case input reservation exceeds total input-token limit.")
        if self.max_model_calls * self.max_output_tokens_per_call > self.max_total_output_tokens:
            raise ValueError("Worst-case output reservation exceeds total output-token limit.")


@dataclass(frozen=True)
class TrialConfig:
    """Shared, condition-independent trial settings for dry-run validation."""

    task_id: str
    benchmark: str
    benchmark_revision: str
    model_tag: str
    model_digest: str
    prompt_bundle_sha256: str
    tool_schema_sha256: str
    seed: int
    resources: ResourceLimits
    fault_world: str | None = None

    def __post_init__(self) -> None:
        for field_name in (
            "task_id", "benchmark", "benchmark_revision", "model_tag",
            "model_digest", "prompt_bundle_sha256", "tool_schema_sha256",
        ):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string.")
        if type(self.seed) is not int or self.seed < 0:
            raise ValueError("seed must be a non-negative integer.")


@dataclass(frozen=True)
class ConditionPlan:
    """A dry-run plan; creating one never performs model or tool calls."""

    spec: ConditionSpec
    config: TrialConfig

    def to_manifest(self) -> dict[str, Any]:
        return {
            "status": "DRY_RUN_ONLY",
            "inference_authorized": False,
            "condition": asdict(self.spec),
            "condition_id": self.spec.condition_id.value,
            "trial": {
                **asdict(self.config),
                "resources": asdict(self.config.resources),
            },
        }


def build_condition_plan(condition: ConditionId | str, config: TrialConfig) -> ConditionPlan:
    """Build metadata for C0-C4; intentionally has no execution side effects."""
    try:
        condition_id = condition if isinstance(condition, ConditionId) else ConditionId(condition)
    except ValueError as exc:
        raise ValueError(f"Unsupported condition: {condition!r}") from exc
    spec = CONDITION_SPECS[condition_id]
    if condition_id is not ConditionId.C0 and not config.fault_world:
        raise ValueError(f"{condition_id.value} requires an explicit matched fault_world.")
    # A shared config may name the paired fault world for the study. C0 retains
    # that label as pairing metadata but its spec explicitly does not inject it.
    return ConditionPlan(spec=spec, config=config)


def assert_shared_model_budget(participants: Iterable[Any], budget: Any) -> None:
    """Require every model-backed participant to hold the exact same budget object."""
    participants = tuple(participants)
    if not participants:
        raise ValueError("At least one model-backed participant is required.")
    if budget is None:
        raise ValueError("A task-level model budget is required.")
    for index, participant in enumerate(participants):
        participant_budget = getattr(participant, "_race_budget", None)
        if participant_budget is None:
            participant_budget = getattr(participant, "budget", None)
        if participant_budget is not budget:
            raise ValueError(
                f"Model-backed participant {index} does not share the task budget object."
            )


def assert_c3_c4_parity(c3: TrialConfig, c4: TrialConfig) -> None:
    """Reject mismatched task/model/prompt/schema/seed/resource settings.

    Condition-specific fault-world labels must match too: C3 and C4 are paired
    observations of the same task and injected world, not separate scenarios.
    """
    fields = (
        "task_id", "benchmark", "benchmark_revision", "model_tag", "model_digest",
        "prompt_bundle_sha256", "tool_schema_sha256", "seed", "resources",
        "fault_world",
    )
    mismatches = [
        field for field in fields if getattr(c3, field) != getattr(c4, field)
    ]
    if mismatches:
        raise ValueError("C3/C4 parity mismatch: " + ", ".join(mismatches))


def build_dry_run_manifest(
    config: TrialConfig,
    conditions: Iterable[ConditionId | str] = tuple(ConditionId),
) -> dict[str, Any]:
    """Build a stable manifest for selected conditions without running them."""
    plans = [build_condition_plan(condition, config) for condition in conditions]
    ids = [plan.spec.condition_id.value for plan in plans]
    if len(ids) != len(set(ids)):
        raise ValueError("Condition list contains duplicate IDs.")
    return {
        "schema_version": 1,
        "status": "DRY_RUN_ONLY",
        "inference_authorized": False,
        "trial": {
            **asdict(config),
            "resources": asdict(config.resources),
        },
        "conditions": [plan.to_manifest()["condition"] for plan in plans],
    }


@dataclass(frozen=True)
class ConditionRoute:
    """Validated, side-effect-free routing decision for one condition.

    This is deliberately a route plan, not an execution call. The independent
    C3 baseline and RACE C4 controller are not interchangeable, and the
    current native τ-bench adapter still embeds RACE reconciliation. Routing
    therefore fails closed unless the caller later supplies a genuinely
    condition-specific implementation.
    """

    condition_id: ConditionId
    executor_key: str
    required_capabilities: tuple[str, ...]
    fault_injection: bool
    mutation_retry_policy: str
    journal_requirement: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "condition_id": self.condition_id.value,
            "executor_key": self.executor_key,
            "required_capabilities": list(self.required_capabilities),
            "fault_injection": self.fault_injection,
            "mutation_retry_policy": self.mutation_retry_policy,
            "journal_requirement": self.journal_requirement,
            "status": "ROUTE_ONLY",
            "execution_authorized": False,
        }


_EXECUTOR_KEYS = {
    ConditionId.C0: "native_reference",
    ConditionId.C1: "conservative_stop",
    ConditionId.C2: "prompt_only",
    ConditionId.C3: "independent_verify_baseline",
    ConditionId.C4: "race_runtime_assurance",
}


def resolve_condition_route(plan: ConditionPlan) -> ConditionRoute:
    """Resolve a condition to its distinct executor contract without running it."""
    if not isinstance(plan, ConditionPlan):
        raise TypeError("plan must be a ConditionPlan.")
    spec = plan.spec
    if spec.condition_id not in _EXECUTOR_KEYS:
        raise ValueError(f"No executor route exists for {spec.condition_id!r}.")

    capabilities = ["native_tau2_lifecycle", "native_deterministic_evaluator"]
    if spec.fault_injection:
        capabilities.append("matched_post_dispatch_fault_injection")
    if spec.reconciliation_observation:
        capabilities.extend([
            "read_only_postcondition_observer",
            "independent_evidence_binding",
        ])
    if spec.privileged_evidence:
        capabilities.append("privileged_evidence_channel")
    if spec.journal_requirement == "durable_execution_journal":
        capabilities.append("durable_execution_journal")
    elif spec.journal_requirement == "baseline_trace":
        capabilities.append("baseline_trace")

    # This operation is non-idempotent in the pinned benchmark contract.
    # No route is allowed to turn an ambiguous outcome into a replay.
    if spec.mutation_retry_policy == "blind_retry":
        raise ValueError("Blind mutation retry is forbidden for every condition.")
    return ConditionRoute(
        condition_id=spec.condition_id,
        executor_key=_EXECUTOR_KEYS[spec.condition_id],
        required_capabilities=tuple(capabilities),
        fault_injection=spec.fault_injection,
        mutation_retry_policy=spec.mutation_retry_policy,
        journal_requirement=spec.journal_requirement,
    )


def resolve_trial_matrix_routes(matrix: dict[str, Any]) -> list[dict[str, Any]]:
    """Validate a dry-run matrix and return one non-executable route per assignment."""
    if not isinstance(matrix, dict) or matrix.get("status") != "DRY_RUN_ONLY":
        raise ValueError("Condition routing accepts only a DRY_RUN_ONLY matrix.")
    if matrix.get("inference_authorized") is not False:
        raise ValueError("Condition routing requires inference_authorized=false.")
    assignments = matrix.get("assignments")
    if not isinstance(assignments, list) or not assignments:
        raise ValueError("Trial matrix must contain assignments.")

    routes = []
    seen_trial_ids: set[str] = set()
    for assignment in assignments:
        if not isinstance(assignment, dict):
            raise ValueError("Every assignment must be an object.")
        trial_id = assignment.get("trial_id")
        condition_value = assignment.get("condition_id")
        if not isinstance(trial_id, str) or not trial_id or trial_id in seen_trial_ids:
            raise ValueError("Trial IDs must be non-empty and unique.")
        seen_trial_ids.add(trial_id)
        plan_data = assignment.get("plan")
        trial_data = plan_data.get("trial") if isinstance(plan_data, dict) else None
        if not isinstance(trial_data, dict):
            raise ValueError(f"Assignment {trial_id!r} has no trial configuration.")
        resource_data = trial_data.get("resources")
        if not isinstance(resource_data, dict):
            raise ValueError(f"Assignment {trial_id!r} has no resource limits.")
        try:
            resources = ResourceLimits(**resource_data)
            config = TrialConfig(
                task_id=trial_data["task_id"],
                benchmark=trial_data["benchmark"],
                benchmark_revision=trial_data["benchmark_revision"],
                model_tag=trial_data["model_tag"],
                model_digest=trial_data["model_digest"],
                prompt_bundle_sha256=trial_data["prompt_bundle_sha256"],
                tool_schema_sha256=trial_data["tool_schema_sha256"],
                seed=trial_data["seed"],
                resources=resources,
                fault_world=trial_data.get("fault_world"),
            )
            plan = build_condition_plan(condition_value, config)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid assignment {trial_id!r}: {exc}") from exc
        route = resolve_condition_route(plan)
        routes.append({
            "trial_id": trial_id,
            "pair_id": assignment.get("pair_id"),
            **route.to_dict(),
        })
    return routes
