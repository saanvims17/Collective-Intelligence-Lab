"""Bridge dependency-conditioned validity posteriors into recovery optimization.

The bridge does not invent recovery success probabilities. Callers explicitly
state in which posterior artifact-validity states each candidate action
succeeds. The resulting finite joint model preserves posterior dependence.
"""
from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel, ConfigDict, Field, model_validator

from race.recovery.optimizer import (
    ConstrainedRecoveryPlan,
    JointReliabilityModel,
    ReliabilityConstrainedRecoveryOptimizer,
    ReliabilityScenario,
)
from race.recovery.planner import RecoveryProblem
from race.validity.conditioned import DependencyConditionedAssessment


class ConditionedOptionSuccessRule(BaseModel):
    """Exact posterior states in which one recovery option is assumed to succeed.

    Each state is represented by the complete set of invalid artifact IDs.
    States omitted from successful_invalid_states mean that this option fails.
    This is an explicit deterministic conditional-outcome assumption, not a
    learned action model.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    option_id: str = Field(min_length=1)
    successful_invalid_states: tuple[tuple[str, ...], ...] = ()

    @model_validator(mode="after")
    def validate_states(self) -> "ConditionedOptionSuccessRule":
        canonical = []
        for state in self.successful_invalid_states:
            if any(not artifact_id for artifact_id in state):
                raise ValueError("Invalid-state artifact IDs must be non-empty")
            if len(state) != len(set(state)):
                raise ValueError("Artifact IDs within an invalid state must be unique")
            if tuple(sorted(state)) != state:
                raise ValueError("Invalid-state artifact IDs must be sorted")
            canonical.append(frozenset(state))
        if len(canonical) != len(set(canonical)):
            raise ValueError("Successful invalid states must be unique")
        return self


class ConditionedRecoveryReliabilityAdapter:
    """Convert a joint artifact-validity posterior into optimizer scenarios."""

    VERSION = "conditioned-posterior-recovery-adapter-0.1.0"

    def build_model(
        self,
        assessment: DependencyConditionedAssessment,
        problem: RecoveryProblem,
        rules: tuple[ConditionedOptionSuccessRule, ...],
    ) -> JointReliabilityModel:
        if not assessment.task_id or not assessment.joint_states:
            raise ValueError("A task-scoped assessment with joint posterior states is required")

        known_artifacts = {item.artifact_id for item in assessment.artifact_estimates}
        if not known_artifacts:
            raise ValueError("Assessment must contain artifact estimates")

        option_ids = {item.option_id for item in problem.options}
        rules_by_id = {item.option_id: item for item in rules}
        if len(rules_by_id) != len(rules):
            raise ValueError("There must be exactly one success rule per recovery option")
        if set(rules_by_id) != option_ids:
            missing = sorted(option_ids - set(rules_by_id))
            extra = sorted(set(rules_by_id) - option_ids)
            raise ValueError(
                f"Success rules must cover recovery options exactly; missing={missing}, extra={extra}"
            )

        state_probabilities: dict[frozenset[str], float] = {}
        for state in assessment.joint_states:
            invalid = frozenset(state.invalid_artifact_ids)
            if not invalid.issubset(known_artifacts):
                raise ValueError("Posterior joint state references an unknown artifact")
            if invalid in state_probabilities:
                raise ValueError("Posterior joint states must be unique")
            if state.probability <= 0.0:
                raise ValueError("Posterior joint-state probabilities must be positive")
            state_probabilities[invalid] = state.probability

        total_probability = sum(state_probabilities.values())
        if abs(total_probability - 1.0) > 1e-9:
            raise ValueError("Posterior joint-state probabilities must sum to one")

        successful_states_by_option = {
            option_id: {
                frozenset(state)
                for state in rule.successful_invalid_states
            }
            for option_id, rule in rules_by_id.items()
        }
        for option_id, successful_states in successful_states_by_option.items():
            unknown_states = successful_states - set(state_probabilities)
            if unknown_states:
                raise ValueError(
                    f"Success rule for {option_id} references states absent from posterior: "
                    f"{sorted(tuple(sorted(item)) for item in unknown_states)}"
                )

        scenarios = []
        for index, (invalid_state, probability) in enumerate(
            sorted(state_probabilities.items(), key=lambda item: tuple(sorted(item[0])))
        ):
            successful_options = tuple(sorted(
                option_id
                for option_id, successful_states in successful_states_by_option.items()
                if invalid_state in successful_states
            ))
            scenarios.append(ReliabilityScenario(
                scenario_id=f"posterior-state-{index:05d}",
                probability=probability,
                successful_option_ids=successful_options,
            ))

        return JointReliabilityModel(
            model_version=(
                f"{self.VERSION}:{assessment.estimator_version}"
            ),
            scenarios=tuple(scenarios),
        )


def optimize_conditioned_recovery(
    assessment: DependencyConditionedAssessment,
    problem: RecoveryProblem,
    rules: tuple[ConditionedOptionSuccessRule, ...],
    *,
    target_reliability: float,
    max_combinations: int = 100_000,
) -> ConstrainedRecoveryPlan:
    """Build posterior-conditioned joint scenarios and optimize a recovery plan.

    The reliability value is conditional on the supplied Bayesian-network
    posterior and explicit deterministic option-success rules. It is not
    calibrated unless both the posterior model and action rules are empirically
    validated on held-out task groups.
    """
    reliability_model = ConditionedRecoveryReliabilityAdapter().build_model(
        assessment, problem, rules
    )
    return ReliabilityConstrainedRecoveryOptimizer().optimize(
        problem,
        reliability_model,
        target_reliability=target_reliability,
        max_combinations=max_combinations,
    )
