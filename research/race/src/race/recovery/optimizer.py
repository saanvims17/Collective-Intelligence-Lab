"""Reliability-constrained exact recovery optimization baseline.

A finite joint-outcome scenario model represents correlated action outcomes.
Each scenario is one mutually exclusive state of the world; its probability
mass is counted only when every selected recovery option succeeds in that
scenario. This avoids multiplying marginal option-success probabilities.
The model is explicit and assumption-driven, not calibrated automatically.
"""
from __future__ import annotations

from itertools import product
import math

from pydantic import BaseModel, ConfigDict, Field, model_validator

from race.recovery.planner import (
    RecoveryActionOption,
    RecoveryInteraction,
    RecoveryProblem,
)


class ReliabilityScenario(BaseModel):
    """One mutually exclusive joint outcome state for recovery options.

    successful_option_ids lists the actions that succeed in this scenario.
    An option omitted from the list fails in that scenario. Correlated outcomes
    are represented by options appearing together in the same scenario.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    scenario_id: str = Field(min_length=1)
    probability: float = Field(ge=0.0, le=1.0)
    successful_option_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_unique_options(self) -> "ReliabilityScenario":
        if len(set(self.successful_option_ids)) != len(self.successful_option_ids):
            raise ValueError("Successful option IDs must be unique within a scenario")
        if any(not item for item in self.successful_option_ids):
            raise ValueError("Successful option IDs must be non-empty")
        return self


class JointReliabilityModel(BaseModel):
    """Explicit finite joint distribution over recovery-option outcomes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model_version: str = Field(min_length=1)
    scenarios: tuple[ReliabilityScenario, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_distribution(self) -> "JointReliabilityModel":
        ids = [item.scenario_id for item in self.scenarios]
        if len(ids) != len(set(ids)):
            raise ValueError("Reliability scenario IDs must be unique")
        total = sum(item.probability for item in self.scenarios)
        if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=1e-9):
            raise ValueError("Reliability scenario probabilities must sum to 1")
        return self


class ConstrainedRecoveryPlan(BaseModel):
    """Lowest-cost feasible plan meeting an explicit reliability threshold."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    selected_options: tuple[RecoveryActionOption, ...]
    expected_cost: float = Field(ge=0.0)
    estimated_task_success_probability: float = Field(ge=0.0, le=1.0)
    target_reliability: float = Field(gt=0.0, le=1.0)
    reliability_margin: float
    evaluated_combinations: int = Field(ge=0)
    feasible_combinations: int = Field(ge=0)
    reliability_feasible_combinations: int = Field(ge=1)
    optimizer_version: str
    reliability_model_version: str
    calibrated: bool = False
    assumptions: tuple[str, ...]


class ReliabilityConstrainedRecoveryOptimizer:
    """Exact enumeration for small candidate sets under a reliability bound."""

    VERSION = "joint-scenario-exact-0.1.0"

    def optimize(
        self,
        problem: RecoveryProblem,
        reliability_model: JointReliabilityModel,
        *,
        target_reliability: float,
        max_combinations: int = 100_000,
    ) -> ConstrainedRecoveryPlan:
        if not 0.0 < target_reliability <= 1.0:
            raise ValueError("target_reliability must be in (0, 1]")
        if max_combinations <= 0:
            raise ValueError("max_combinations must be greater than zero")

        options_by_artifact: dict[str, tuple[RecoveryActionOption, ...]] = {}
        for artifact_id in problem.artifact_ids:
            options_by_artifact[artifact_id] = tuple(sorted(
                (option for option in problem.options if option.artifact_id == artifact_id),
                key=lambda option: option.option_id,
            ))

        combination_count = math.prod(len(items) for items in options_by_artifact.values())
        if combination_count > max_combinations:
            raise ValueError(
                f"Candidate space has {combination_count} combinations; "
                f"limit is {max_combinations}. Reduce candidates or use a larger limit."
            )

        known_option_ids = {item.option_id for item in problem.options}
        for scenario in reliability_model.scenarios:
            unknown = set(scenario.successful_option_ids) - known_option_ids
            if unknown:
                raise ValueError(
                    f"Scenario {scenario.scenario_id} references unknown options: {sorted(unknown)}"
                )

        interactions: dict[tuple[str, str], RecoveryInteraction] = {
            tuple(sorted((item.option_a, item.option_b))): item
            for item in problem.interactions
        }

        best: tuple[float, tuple[str, ...]] | None = None
        best_selection: tuple[RecoveryActionOption, ...] | None = None
        best_reliability = 0.0
        best_cost = 0.0
        evaluated = 0
        feasible_count = 0
        reliability_feasible_count = 0
        maximum_reliability = 0.0

        candidate_groups = [options_by_artifact[item] for item in problem.artifact_ids]
        for combination in product(*candidate_groups):
            evaluated += 1
            selected_ids = {item.option_id for item in combination}

            if any(
                not set(item.requires_option_ids).issubset(selected_ids)
                or bool(set(item.conflicts_with_option_ids) & selected_ids)
                for item in combination
            ):
                continue

            interaction_cost = 0.0
            compatible = True
            for index, option_a in enumerate(combination):
                for option_b in combination[index + 1:]:
                    interaction = interactions.get(tuple(sorted((
                        option_a.option_id, option_b.option_id
                    ))))
                    if interaction is not None:
                        if not interaction.compatible:
                            compatible = False
                            break
                        interaction_cost += interaction.additional_cost
                if not compatible:
                    break
            if not compatible:
                continue

            feasible_count += 1
            joint_success = sum(
                scenario.probability
                for scenario in reliability_model.scenarios
                if selected_ids.issubset(set(scenario.successful_option_ids))
            )
            maximum_reliability = max(maximum_reliability, joint_success)
            if joint_success + 1e-12 < target_reliability:
                continue

            reliability_feasible_count += 1
            direct_cost = sum(item.expected_loss for item in combination)
            total_cost = direct_cost + interaction_cost
            tie_break = tuple(item.option_id for item in combination)
            key = (total_cost, tie_break)
            if best is None or key < best:
                best = key
                best_selection = tuple(combination)
                best_reliability = joint_success
                best_cost = total_cost

        if best_selection is None:
            raise ValueError(
                "No feasible recovery plan meets target reliability "
                f"{target_reliability:.6f}; maximum candidate reliability was "
                f"{maximum_reliability:.6f}."
            )

        return ConstrainedRecoveryPlan(
            selected_options=best_selection,
            expected_cost=best_cost,
            estimated_task_success_probability=best_reliability,
            target_reliability=target_reliability,
            reliability_margin=best_reliability - target_reliability,
            evaluated_combinations=evaluated,
            feasible_combinations=feasible_count,
            reliability_feasible_combinations=reliability_feasible_count,
            optimizer_version=self.VERSION,
            reliability_model_version=reliability_model.model_version,
            calibrated=False,
            assumptions=(
                "Each mutually exclusive scenario is a joint outcome state for all recovery options.",
                "A selected plan succeeds in a scenario only when every selected option is listed as successful.",
                "Scenario probabilities are supplied inputs and must describe an exhaustive distribution.",
                "Correlated option outcomes are represented jointly by scenario membership, not by multiplying marginals.",
                "Expected cost reuses the Phase 5 additive direct-loss and pairwise interaction-cost proxy.",
                "The plan is optimal only within the supplied finite candidate set.",
                "The estimated reliability is not calibrated or a formal guarantee without validated scenario probabilities.",
            ),
        )
