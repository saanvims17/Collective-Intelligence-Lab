"""Exact small-instance selective recovery planner.

The planner selects one candidate action per artifact while respecting
cross-artifact requirements, incompatibilities, and interaction costs. Its
objective is an explicit expected-loss proxy, not a calibrated task-success
probability or a reliability guarantee.
"""
from __future__ import annotations

from itertools import product

from pydantic import BaseModel, ConfigDict, Field, model_validator
from enum import StrEnum


class RecoveryAction(StrEnum):
    PRESERVE = "preserve"
    VERIFY = "verify"
    RECOMPUTE = "recompute"
    ROLLBACK = "rollback"
    COMPENSATE = "compensate"


class RecoveryActionOption(BaseModel):
    """One feasible candidate action for one artifact.

    residual_failure_probability is the estimated probability that the
    artifact remains invalid after this action. For PRESERVE it will commonly
    equal the current estimated invalidity probability. For other actions it
    must be supplied from an explicit assumption or measured action model.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    option_id: str = Field(min_length=1)
    artifact_id: str = Field(min_length=1)
    action: RecoveryAction
    direct_cost: float = Field(ge=0.0)
    residual_failure_probability: float = Field(ge=0.0, le=1.0)
    failure_impact_cost: float = Field(ge=0.0)
    requires_option_ids: tuple[str, ...] = ()
    conflicts_with_option_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_option_references(self) -> "RecoveryActionOption":
        if self.option_id in self.requires_option_ids:
            raise ValueError("An option cannot require itself")
        if self.option_id in self.conflicts_with_option_ids:
            raise ValueError("An option cannot conflict with itself")
        if len(set(self.requires_option_ids)) != len(self.requires_option_ids):
            raise ValueError("Required option IDs must be unique")
        if len(set(self.conflicts_with_option_ids)) != len(self.conflicts_with_option_ids):
            raise ValueError("Conflicting option IDs must be unique")
        return self

    @property
    def expected_loss(self) -> float:
        return self.direct_cost + (
            self.residual_failure_probability * self.failure_impact_cost
        )


class RecoveryInteraction(BaseModel):
    """Pairwise interaction between two selected recovery options.

    Set compatible=False to prohibit selecting both options. Otherwise,
    additional_cost captures shared setup, coordination, or other joint cost.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    option_a: str = Field(min_length=1)
    option_b: str = Field(min_length=1)
    additional_cost: float = Field(default=0.0, ge=0.0)
    compatible: bool = True

    @model_validator(mode="after")
    def validate_pair(self) -> "RecoveryInteraction":
        if self.option_a == self.option_b:
            raise ValueError("An interaction must reference two distinct options")
        return self


class RecoveryProblem(BaseModel):
    """Finite recovery decision problem for a set of artifacts."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact_ids: tuple[str, ...] = Field(min_length=1)
    options: tuple[RecoveryActionOption, ...] = Field(min_length=1)
    interactions: tuple[RecoveryInteraction, ...] = ()

    @model_validator(mode="after")
    def validate_problem(self) -> "RecoveryProblem":
        artifact_ids = set(self.artifact_ids)
        if len(artifact_ids) != len(self.artifact_ids):
            raise ValueError("Artifact IDs must be unique")
        if any(not item for item in self.artifact_ids):
            raise ValueError("Artifact IDs must be non-empty")

        option_ids = [option.option_id for option in self.options]
        if len(option_ids) != len(set(option_ids)):
            raise ValueError("Recovery option IDs must be unique")
        known_options = set(option_ids)
        grouped: dict[str, int] = {artifact_id: 0 for artifact_id in self.artifact_ids}
        for option in self.options:
            if option.artifact_id not in artifact_ids:
                raise ValueError(f"Option {option.option_id} references an unknown artifact")
            grouped[option.artifact_id] += 1
            unknown_refs = (
                set(option.requires_option_ids) | set(option.conflicts_with_option_ids)
            ) - known_options
            if unknown_refs:
                raise ValueError(
                    f"Option {option.option_id} references unknown options: {sorted(unknown_refs)}"
                )
            if option.option_id in option.requires_option_ids:
                raise ValueError("An option cannot require itself")
        missing = sorted(item for item, count in grouped.items() if count == 0)
        if missing:
            raise ValueError(f"Every artifact needs at least one action option: {missing}")

        interaction_pairs: set[tuple[str, str]] = set()
        for interaction in self.interactions:
            if interaction.option_a not in known_options or interaction.option_b not in known_options:
                raise ValueError("Interaction references an unknown recovery option")
            pair = tuple(sorted((interaction.option_a, interaction.option_b)))
            if pair in interaction_pairs:
                raise ValueError("Duplicate recovery interactions are not allowed")
            interaction_pairs.add(pair)
        return self


class RecoveryPlan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    selected_options: tuple[RecoveryActionOption, ...]
    direct_expected_loss: float = Field(ge=0.0)
    interaction_cost: float = Field(ge=0.0)
    total_expected_loss: float = Field(ge=0.0)
    evaluated_combinations: int = Field(ge=0)
    planner_version: str
    optimal_within_candidate_set: bool = True
    calibrated: bool = False
    assumptions: tuple[str, ...]


class RecoveryPlanner:
    """Enumerate feasible joint action assignments and minimize expected loss."""

    VERSION = "exact-enumeration-0.1.0"

    def plan(
        self,
        problem: RecoveryProblem,
        *,
        max_combinations: int = 100_000,
    ) -> RecoveryPlan:
        if max_combinations <= 0:
            raise ValueError("max_combinations must be greater than zero")

        options_by_artifact: dict[str, tuple[RecoveryActionOption, ...]] = {}
        for artifact_id in problem.artifact_ids:
            options_by_artifact[artifact_id] = tuple(
                sorted(
                    (option for option in problem.options if option.artifact_id == artifact_id),
                    key=lambda option: option.option_id,
                )
            )

        combination_count = 1
        for candidates in options_by_artifact.values():
            combination_count *= len(candidates)
        if combination_count > max_combinations:
            raise ValueError(
                f"Candidate space has {combination_count} combinations; "
                f"limit is {max_combinations}. Reduce candidates or use a larger limit."
            )

        interactions: dict[tuple[str, str], RecoveryInteraction] = {}
        for interaction in problem.interactions:
            interactions[tuple(sorted((interaction.option_a, interaction.option_b)))] = interaction

        best_key: tuple[float, tuple[str, ...]] | None = None
        best_selection: tuple[RecoveryActionOption, ...] | None = None
        best_direct = 0.0
        best_interaction = 0.0
        evaluated = 0

        candidate_groups = [options_by_artifact[item] for item in problem.artifact_ids]
        for combination in product(*candidate_groups):
            evaluated += 1
            selected_ids = {option.option_id for option in combination}
            feasible = True

            for option in combination:
                if not set(option.requires_option_ids).issubset(selected_ids):
                    feasible = False
                    break
                if set(option.conflicts_with_option_ids) & selected_ids:
                    feasible = False
                    break
            if not feasible:
                continue

            interaction_cost = 0.0
            for index, option_a in enumerate(combination):
                for option_b in combination[index + 1:]:
                    interaction = interactions.get(
                        tuple(sorted((option_a.option_id, option_b.option_id)))
                    )
                    if interaction is not None:
                        if not interaction.compatible:
                            feasible = False
                            break
                        interaction_cost += interaction.additional_cost
                if not feasible:
                    break
            if not feasible:
                continue

            direct_cost = sum(option.expected_loss for option in combination)
            total_cost = direct_cost + interaction_cost
            tie_break = tuple(option.option_id for option in combination)
            key = (total_cost, tie_break)
            if best_key is None or key < best_key:
                best_key = key
                best_selection = tuple(combination)
                best_direct = direct_cost
                best_interaction = interaction_cost

        if best_selection is None:
            raise ValueError("No feasible recovery plan satisfies the action constraints")

        return RecoveryPlan(
            selected_options=best_selection,
            direct_expected_loss=best_direct,
            interaction_cost=best_interaction,
            total_expected_loss=best_direct + best_interaction,
            evaluated_combinations=evaluated,
            planner_version=self.VERSION,
            calibrated=False,
            assumptions=(
                "Exactly one candidate action is selected for each artifact.",
                "Direct action costs and residual failure impact are additive expected-loss terms.",
                "Residual failure probabilities are supplied inputs, not learned or calibrated here.",
                "Pairwise interaction costs and incompatibilities are explicit supplied inputs.",
                "The selected plan is optimal only within the supplied finite candidate set.",
                "This objective is not a calibrated probability of end-to-end task success.",
            ),
        )
