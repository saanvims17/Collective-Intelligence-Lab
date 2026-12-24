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
