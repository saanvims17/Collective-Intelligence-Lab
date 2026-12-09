"""Deterministic recovery strategy adapters for the synthetic RACE benchmark.

Policies receive only StrategyContext, which is assembled from the agent-visible
artifact view and declared task semantics. Oracle labels are not part of this API.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Mapping, Protocol

from race.faults.models import AgentArtifactView
from race.recovery.optimizer import (
    JointReliabilityModel,
    ReliabilityConstrainedRecoveryOptimizer,
    ReliabilityScenario,
)
from race.recovery.planner import (
    RecoveryAction,
    RecoveryActionOption,
    RecoveryPlanner,
    RecoveryProblem,
)
from race.evaluation.recovery import RecoveryMethod


# Declared synthetic task semantics, supplied as task metadata rather than
# read from evaluator labels. This intentionally duplicates the benchmark's
# domain assumptions and is not evidence of general semantic inference.
SYNTHETIC_SEMANTIC_DEPENDENCY_PAIRS = (
    ("requirements", "plan"),
    ("retrieved_evidence", "plan"),
    ("plan", "schema"),
    ("plan", "backend_code"),
    ("schema", "backend_code"),
    ("backend_code", "tool_output"),
    ("backend_code", "test_suite"),
    ("test_suite", "verification_report"),
    ("verification_report", "final_result"),
)


@dataclass(frozen=True)
class StrategyContext:
    task_id: str
    artifacts: Mapping[str, AgentArtifactView]
    semantic_dependency_pairs: tuple[tuple[str, str], ...]
    required_artifact_ids: tuple[str, ...] = ("final_result",)


@dataclass(frozen=True)
class RecoveryDecision:
    artifact_id: str
    action: RecoveryAction


@dataclass(frozen=True)
class StrategyResult:
    method: RecoveryMethod
    decisions: tuple[RecoveryDecision, ...]
    policy_version: str
    notes: tuple[str, ...]

    def __post_init__(self) -> None:
        ids = [item.artifact_id for item in self.decisions]
        if len(ids) != len(set(ids)):
            raise ValueError("A strategy must return exactly one decision per artifact")
        if not self.policy_version:
            raise ValueError("policy_version must be non-empty")


class RecoveryStrategy(Protocol):
    method: RecoveryMethod

    def decide(self, context: StrategyContext) -> StrategyResult:
        """Return one action per observed artifact without access to oracle labels."""


def _validate_context(context: StrategyContext) -> None:
    if not context.task_id or not context.artifacts:
        raise ValueError("Strategy context needs a task ID and observed artifacts")
    if any(key != value.artifact_id for key, value in context.artifacts.items()):
        raise ValueError("Artifact mapping keys must match observed artifact IDs")
    known = set(context.artifacts)
    for artifact in context.artifacts.values():
        if set(artifact.dependencies) - known:
            raise ValueError(f"Unknown dependency for artifact {artifact.artifact_id}")
    if set(context.required_artifact_ids) - known:
        raise ValueError("Required artifact IDs must exist in the observed task")
    for parent, child in context.semantic_dependency_pairs:
        if parent not in known or child not in known:
            raise ValueError("Declared semantic dependency references an unknown artifact")


def _direct_suspects(context: StrategyContext) -> set[str]:
    # Synthetic fault marker is intentionally observable in this first runner.
    # Later experiments must include stealthy faults and ambiguous evidence.
    return {
        artifact_id
        for artifact_id, artifact in context.artifacts.items()
        if "-observed-result-" in artifact.payload
    }


def _descendants(
    context: StrategyContext,
    sources: set[str],
    *,
    semantic_only: bool,
) -> set[str]:
    outgoing: dict[str, set[str]] = defaultdict(set)
    if semantic_only:
        pairs = context.semantic_dependency_pairs
    else:
        pairs = tuple(
            (parent, artifact_id)
            for artifact_id, artifact in context.artifacts.items()
            for parent in artifact.dependencies
        )
    for parent, child in pairs:
        outgoing[parent].add(child)
    found = set(sources)
    queue = deque(sorted(sources))
    while queue:
        parent = queue.popleft()
        for child in sorted(outgoing[parent]):
            if child not in found:
                found.add(child)
                queue.append(child)
    return found - sources


class BuiltinRecoveryStrategy:
    """Six deterministic policies sharing one agent-visible input contract."""

    VERSION = "synthetic-adapters-0.1.0"

    def __init__(self, method: RecoveryMethod, *, reliability_target: float = 0.90):
        self.method = method
        if not 0.0 < reliability_target <= 1.0:
            raise ValueError("reliability_target must be in (0, 1]")
        self.reliability_target = reliability_target

    def decide(self, context: StrategyContext) -> StrategyResult:
        _validate_context(context)
        artifact_ids = tuple(sorted(context.artifacts))
        suspects = _direct_suspects(context)
        decisions: dict[str, RecoveryAction]

        if self.method == RecoveryMethod.PRESERVE_ALL:
            decisions = {item: RecoveryAction.PRESERVE for item in artifact_ids}
        elif self.method == RecoveryMethod.REGENERATE_ALL:
            decisions = {item: RecoveryAction.RECOMPUTE for item in artifact_ids}
        elif self.method == RecoveryMethod.REACHABILITY_ROLLBACK:
            affected = suspects | _descendants(context, suspects, semantic_only=False)
            decisions = {
                item: RecoveryAction.ROLLBACK if item in affected else RecoveryAction.PRESERVE
                for item in artifact_ids
            }
        elif self.method == RecoveryMethod.INDEPENDENT_VALIDITY:
            decisions = {
                item: RecoveryAction.RECOMPUTE if item in suspects else RecoveryAction.PRESERVE
                for item in artifact_ids
            }
        elif self.method == RecoveryMethod.EXPECTED_LOSS:
            options = []
            for artifact_id in artifact_ids:
                flagged = artifact_id in suspects
                options.extend((
                    RecoveryActionOption(
                        option_id=f"{artifact_id}:preserve",
                        artifact_id=artifact_id,
                        action=RecoveryAction.PRESERVE,
                        direct_cost=0.0,
                        residual_failure_probability=0.95 if flagged else 0.01,
                        failure_impact_cost=10.0,
                    ),
                    RecoveryActionOption(
                        option_id=f"{artifact_id}:recompute",
                        artifact_id=artifact_id,
                        action=RecoveryAction.RECOMPUTE,
                        direct_cost=1.0,
                        residual_failure_probability=0.05,
                        failure_impact_cost=10.0,
                    ),
                ))
            plan = RecoveryPlanner().plan(
                RecoveryProblem(artifact_ids=artifact_ids, options=tuple(options))
            )
            decisions = {
                item.artifact_id: item.action for item in plan.selected_options
            }
        elif self.method == RecoveryMethod.RACE:
            affected = suspects | _descendants(context, suspects, semantic_only=True)
            options = []
            nominal_success: list[str] = []
            degraded_success: list[str] = []
            for artifact_id in artifact_ids:
                flagged = artifact_id in affected
                preserve_id = f"{artifact_id}:preserve"
                recompute_id = f"{artifact_id}:recompute"
                options.extend((
                    RecoveryActionOption(
                        option_id=preserve_id,
                        artifact_id=artifact_id,
                        action=RecoveryAction.PRESERVE,
                        direct_cost=0.0,
                        residual_failure_probability=0.95 if flagged else 0.01,
                        failure_impact_cost=10.0,
                    ),
                    RecoveryActionOption(
                        option_id=recompute_id,
                        artifact_id=artifact_id,
                        action=RecoveryAction.RECOMPUTE,
                        direct_cost=1.0,
                        residual_failure_probability=0.05,
                        failure_impact_cost=10.0,
                    ),
                ))
                nominal_success.append(recompute_id)
                if not flagged:
                    nominal_success.append(preserve_id)
                    degraded_success.append(preserve_id)
            reliability = JointReliabilityModel(
                model_version="synthetic-two-state-assumption-v1",
                scenarios=(
                    ReliabilityScenario(
                        scenario_id="nominal",
                        probability=0.95,
                        successful_option_ids=tuple(nominal_success),
                    ),
                    ReliabilityScenario(
                        scenario_id="degraded",
                        probability=0.05,
                        successful_option_ids=tuple(degraded_success),
                    ),
                ),
            )
            plan = ReliabilityConstrainedRecoveryOptimizer().optimize(
                RecoveryProblem(artifact_ids=artifact_ids, options=tuple(options)),
                reliability,
                target_reliability=self.reliability_target,
            )
            decisions = {
                item.artifact_id: item.action for item in plan.selected_options
            }
        else:
            raise ValueError(f"Unsupported recovery method: {self.method}")

        return StrategyResult(
            method=self.method,
            decisions=tuple(
                RecoveryDecision(artifact_id=item, action=decisions[item])
                for item in artifact_ids
            ),
            policy_version=self.VERSION,
            notes=(
                "Policy input contains agent-visible artifacts and declared task semantics only.",
                "Synthetic fault-marker detection is intentionally easy and is not representative of stealthy faults.",
                "RACE's finite joint reliability model is an explicit synthetic assumption, not learned or calibrated.",
            ),
        )


def build_recovery_strategy(
    method: RecoveryMethod, *, reliability_target: float = 0.90
) -> RecoveryStrategy:
    return BuiltinRecoveryStrategy(method, reliability_target=reliability_target)
