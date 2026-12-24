"""Construction-time contracts for distinct C3 and C4 execution adapters.

This module binds already-constructed components and checks experimental parity.
It deliberately does not dispatch model/tool calls or authorize benchmark runs.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .condition_runner import ConditionId


@dataclass(frozen=True)
class ConditionAdapterBinding:
    """Dependencies bound to one condition-specific executor implementation.

    C3 and C4 must have different controllers, but share the same model budget,
    benchmark tool budget, observer, evidence provider, and mutation dispatcher.
    Their persistence sinks are intentionally different.
    """

    condition_id: ConditionId
    executor_key: str
    controller: Any
    model_budget: Any
    tool_budget: Any
    observer: Any
    evidence_provider: Any
    mutation_dispatcher: Any
    persistence_sink: Any
    persistence_kind: str
    max_steps: int
    mutation_replay_enabled: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.condition_id, ConditionId):
            raise TypeError("condition_id must be a ConditionId.")
        if not isinstance(self.executor_key, str) or not self.executor_key.strip():
            raise ValueError("executor_key must be a non-empty string.")
        for name in (
            "controller", "model_budget", "tool_budget", "observer",
            "evidence_provider", "mutation_dispatcher", "persistence_sink",
        ):
            if getattr(self, name) is None:
                raise ValueError(f"{name} is required.")
        if type(self.max_steps) is not int or self.max_steps < 1:
            raise ValueError("max_steps must be a positive integer.")
        if self.mutation_replay_enabled is not False:
            raise ValueError("Mutation replay is prohibited for this study.")
        expected = {
            ConditionId.C3: ("independent_verify_baseline", "baseline_trace"),
            ConditionId.C4: ("race_runtime_assurance", "durable_execution_journal"),
        }
        if self.condition_id in expected:
            executor, persistence = expected[self.condition_id]
            if self.executor_key != executor:
                raise ValueError(f"{self.condition_id.value} requires executor_key={executor!r}.")
            if self.persistence_kind != persistence:
                raise ValueError(
                    f"{self.condition_id.value} requires persistence_kind={persistence!r}."
                )


def assert_c3_c4_adapter_parity(
    c3: ConditionAdapterBinding,
    c4: ConditionAdapterBinding,
) -> None:
    """Require equivalent experimental resources with distinct controllers.

    Identity checks are intentional: equal-looking but independently configured
    budgets or evidence providers can drift during execution.
    """
    if not isinstance(c3, ConditionAdapterBinding) or not isinstance(c4, ConditionAdapterBinding):
        raise TypeError("Both inputs must be ConditionAdapterBinding instances.")
    if c3.condition_id is not ConditionId.C3 or c4.condition_id is not ConditionId.C4:
        raise ValueError("Adapter parity requires C3 followed by C4.")
    shared = (
        "model_budget", "tool_budget", "observer",
        "evidence_provider", "mutation_dispatcher",
    )
    mismatches = [name for name in shared if getattr(c3, name) is not getattr(c4, name)]
    if mismatches:
        raise ValueError("C3/C4 adapter parity requires shared objects: " + ", ".join(mismatches))
    if c3.max_steps != c4.max_steps:
        raise ValueError("C3/C4 adapter parity requires identical max_steps.")
    if c3.controller is c4.controller:
        raise ValueError("C3 and C4 must use distinct controller implementations.")
    if c3.persistence_sink is c4.persistence_sink:
        raise ValueError("C3 baseline trace and C4 durable journal must be distinct sinks.")
    if c3.mutation_replay_enabled or c4.mutation_replay_enabled:
        raise ValueError("Mutation replay is prohibited for both C3 and C4.")
