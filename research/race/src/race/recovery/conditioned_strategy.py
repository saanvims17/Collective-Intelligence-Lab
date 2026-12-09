"""Posterior-conditioned RACE policy for the controlled synthetic benchmark.

This adapter consumes only StrategyContext. It constructs an explicit synthetic
marker-verifier observation, a task-semantic Bayesian network, and a finite
recovery problem. The marker detector and all probabilities are benchmark
assumptions, not learned or calibrated parameters.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
import math

from race.artifacts.models import VerificationResult
from race.recovery.posterior_transition import PosteriorTransitionRecoveryOptimizer
from race.recovery.methods import RecoveryMethod
from race.recovery.planner import RecoveryAction, RecoveryActionOption, RecoveryProblem
from race.validity.conditioned import (
    ConditionalFailureRow,
    ConditionalFailureTable,
    DependencyConditionedAssessment,
    DependencyConditionedEvidenceEstimator,
)
from race.validity.evidence import EvidenceObservation
from race.validity.observations import ArtifactObservationBatch, build_observation_batch
from race.recovery.strategies import RecoveryDecision, StrategyContext


@dataclass(frozen=True)
class ConditionedStrategyResult:
    method: RecoveryMethod
    decisions: tuple[RecoveryDecision, ...]
    policy_version: str
    notes: tuple[str, ...]
    assessment: DependencyConditionedAssessment
    # Backward-compatible alias: plan success continues to mean all artifacts valid.
    predicted_plan_success_probability: float
    predicted_task_success_probability: float
    predicted_objective_success_probability: float
    predicted_all_artifact_success_probability: float
    objective_artifact_ids: tuple[str, ...]
    objective_reliability_margin: float
    minimum_all_artifact_reliability: float
    all_artifact_reliability_margin: float
    reliability_target: float
    selected_option_ids: tuple[str, ...]
    optimizer_version: str
    expected_recovery_cost: float
    evaluated_combinations: int
    feasible_combinations: int
    recovery_model_version: str
    model_parameters: dict[str, float]


class PosteriorConditionedRecoveryStrategy:
    """Small-graph conditioned policy with explicit synthetic assumptions."""

    VERSION = "posterior-conditioned-race-0.4.0"
    PRIOR_PROBABILITY_VALID = 0.999
    BASE_CONDITIONAL_FAILURE = 0.001
    PROPAGATED_FAILURE = 0.99
    VERIFIER_SENSITIVITY = 0.9999
    VERIFIER_SPECIFICITY = 0.9999
    RECOMPUTE_RESIDUAL_FAILURE = 0.001
    FAILURE_IMPACT_COST = 10.0

    def __init__(
        self,
        *,
        reliability_target: float = 0.90,
        objective_artifact_ids: tuple[str, ...] | None = None,
        minimum_all_artifact_reliability: float = 0.0,
        prior_probability_valid: float = PRIOR_PROBABILITY_VALID,
        base_conditional_failure: float = BASE_CONDITIONAL_FAILURE,
        propagated_failure: float = PROPAGATED_FAILURE,
        verifier_sensitivity: float = VERIFIER_SENSITIVITY,
        verifier_specificity: float = VERIFIER_SPECIFICITY,
        recompute_residual_failure: float = RECOMPUTE_RESIDUAL_FAILURE,
        failure_impact_cost: float = FAILURE_IMPACT_COST,
    ) -> None:
        probabilities = {
            "reliability_target": reliability_target,
            "minimum_all_artifact_reliability": minimum_all_artifact_reliability,
            "prior_probability_valid": prior_probability_valid,
            "base_conditional_failure": base_conditional_failure,
            "propagated_failure": propagated_failure,
            "verifier_sensitivity": verifier_sensitivity,
            "verifier_specificity": verifier_specificity,
            "recompute_residual_failure": recompute_residual_failure,
        }
        for name, value in probabilities.items():
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not (
                    0.0 <= value <= 1.0
                    if name == "minimum_all_artifact_reliability"
                    else 0.0 < value <= 1.0
                )
            ):
                bound = "[0, 1]" if name == "minimum_all_artifact_reliability" else "(0, 1]"
                raise ValueError(f"{name} must be finite and in {bound}")
        if not 0.0 < prior_probability_valid < 1.0:
            raise ValueError("prior_probability_valid must be in (0, 1)")
        if not 0.0 < base_conditional_failure < 1.0:
            raise ValueError("base_conditional_failure must be in (0, 1)")
        if not 0.0 < propagated_failure < 1.0:
            raise ValueError("propagated_failure must be in (0, 1)")
        if not 0.0 < verifier_sensitivity < 1.0 or not 0.0 < verifier_specificity < 1.0:
            raise ValueError("verifier sensitivity and specificity must be in (0, 1)")
        if (
            isinstance(failure_impact_cost, bool)
            or not isinstance(failure_impact_cost, (int, float))
            or not math.isfinite(failure_impact_cost)
            or failure_impact_cost < 0
        ):
            raise ValueError("failure_impact_cost must be finite and non-negative")
        if objective_artifact_ids is not None and (
            not objective_artifact_ids
            or len(set(objective_artifact_ids)) != len(objective_artifact_ids)
        ):
            raise ValueError("objective_artifact_ids must be unique and non-empty when supplied")
        self.reliability_target = float(reliability_target)
        self.minimum_all_artifact_reliability = float(minimum_all_artifact_reliability)
        self.objective_artifact_ids = (
            tuple(objective_artifact_ids)
            if objective_artifact_ids is not None
            else None
        )
        self.prior_probability_valid = float(prior_probability_valid)
        self.base_conditional_failure = float(base_conditional_failure)
        self.propagated_failure = float(propagated_failure)
        self.verifier_sensitivity = float(verifier_sensitivity)
        self.verifier_specificity = float(verifier_specificity)
        self.recompute_residual_failure = float(recompute_residual_failure)
        self.failure_impact_cost = float(failure_impact_cost)

    def _evidence(self, context: StrategyContext) -> dict[str, tuple[EvidenceObservation, ...]]:
        evidence: dict[str, tuple[EvidenceObservation, ...]] = {}
        for artifact_id, artifact in context.artifacts.items():
            # Absence of the marker is not treated as proof of validity.
            result = (
                VerificationResult.FAIL
                if "-observed-result-" in artifact.payload
                else VerificationResult.INCONCLUSIVE
            )
            evidence[artifact_id] = (
                EvidenceObservation(
                    evidence_id=f"synthetic-marker-check:{artifact_id}",
                    verifier_id="synthetic-visible-marker-detector",
                    verifier_family="synthetic-deterministic-detector",
                    verification_type="visible-fault-marker",
                    result=result,
                    dependence_group="synthetic-marker-detector-v1",
                    assumed_sensitivity=self.verifier_sensitivity,
                    assumed_specificity=self.verifier_specificity,
                    source_artifact_ids=(artifact_id,),
                ),
            )
        return evidence

    def _conditional_tables(
        self, context: StrategyContext,
    ) -> tuple[ConditionalFailureTable, ...]:
        semantic_parents: dict[str, set[str]] = {
            artifact_id: set() for artifact_id in context.artifacts
        }
        for parent, child in context.semantic_dependency_pairs:
            semantic_parents[child].add(parent)

        tables = []
        for artifact_id, artifact in sorted(context.artifacts.items()):
            parent_ids = tuple(sorted(artifact.dependencies))
            if not parent_ids:
                continue
            rows = []
            for parent_states in product((False, True), repeat=len(parent_ids)):
                invalid_parents = tuple(
                    parent_id
                    for parent_id, is_invalid in zip(parent_ids, parent_states)
                    if is_invalid
                )
                has_invalid_semantic_parent = bool(
                    set(invalid_parents) & semantic_parents[artifact_id]
                )
                rows.append(ConditionalFailureRow(
                    parent_invalid_ids=invalid_parents,
                    probability_invalid=(
                        self.propagated_failure
                        if has_invalid_semantic_parent
                        else self.base_conditional_failure
                    ),
                ))
            tables.append(ConditionalFailureTable(
                artifact_id=artifact_id,
                parent_artifact_ids=parent_ids,
                rows=tuple(rows),
            ))
        return tuple(tables)

    def decide(self, context: StrategyContext) -> ConditionedStrategyResult:
        if not context.task_id or not context.artifacts:
            raise ValueError("Strategy context needs a task ID and observed artifacts")
        if any(key != value.artifact_id for key, value in context.artifacts.items()):
            raise ValueError("Artifact mapping keys must match observed artifact IDs")
        known = set(context.artifacts)
        if any(
            set(item.dependencies) - known
            for item in context.artifacts.values()
        ):
            raise ValueError("Observed artifact dependencies must resolve within the task")
        if set(context.required_artifact_ids) - known:
            raise ValueError("Required artifact IDs must exist in the observed task")
        objective_artifact_ids = (
            self.objective_artifact_ids
            if self.objective_artifact_ids is not None
            else context.required_artifact_ids
        )
        if set(objective_artifact_ids) - known:
            raise ValueError("Objective artifact IDs must exist in the observed task")
        for parent, child in context.semantic_dependency_pairs:
            if parent not in known or child not in known:
                raise ValueError("Semantic dependency pairs must reference observed artifacts")
            if parent not in context.artifacts[child].dependencies:
                raise ValueError(
                    f"Semantic prerequisite {parent} must also be an observed dependency of {child}"
                )

        evidence = self._evidence(context)
        priors = {
            artifact_id: self.prior_probability_valid
            for artifact_id in context.artifacts
        }
        batch: ArtifactObservationBatch = build_observation_batch(
            task_id=context.task_id,
            artifacts=context.artifacts,
            evidence_by_artifact=evidence,
            prior_probabilities=priors,
        )
        assessment = DependencyConditionedEvidenceEstimator().assess(
            batch=batch,
            conditional_tables=self._conditional_tables(context),
            include_pairwise=False,
        )

        artifact_ids = tuple(sorted(context.artifacts))
        marginal_invalidity = {
            item.artifact_id: item.probability_invalid
            for item in assessment.artifact_estimates
        }
        options = []
        for artifact_id in artifact_ids:
            options.extend((
                RecoveryActionOption(
                    option_id=f"{artifact_id}:preserve",
                    artifact_id=artifact_id,
                    action=RecoveryAction.PRESERVE,
                    direct_cost=0.0,
                    residual_failure_probability=marginal_invalidity[artifact_id],
                    failure_impact_cost=self.failure_impact_cost,
                ),
                RecoveryActionOption(
                    option_id=f"{artifact_id}:recompute",
                    artifact_id=artifact_id,
                    action=RecoveryAction.RECOMPUTE,
                    direct_cost=1.0,
                    residual_failure_probability=self.recompute_residual_failure,
                    failure_impact_cost=self.failure_impact_cost,
                ),
            ))

        problem = RecoveryProblem(
            artifact_ids=artifact_ids,
            options=tuple(options),
        )
        plan = PosteriorTransitionRecoveryOptimizer().optimize(
            assessment,
            problem,
            semantic_dependency_pairs=context.semantic_dependency_pairs,
            required_artifact_ids=context.required_artifact_ids,
            target_reliability=self.reliability_target,
            objective_artifact_ids=objective_artifact_ids,
            minimum_all_artifact_reliability=self.minimum_all_artifact_reliability,
        )
        decisions = tuple(
            RecoveryDecision(
                artifact_id=item.artifact_id,
                action=item.action,
            )
            for item in plan.selected_options
        )
        return ConditionedStrategyResult(
            method=RecoveryMethod.CONDITIONED_RACE,
            decisions=decisions,
            policy_version=self.VERSION,
            notes=(
                "Uses only StrategyContext; no manifest or oracle labels are supplied.",
                f"Visible marker detector uses assumed sensitivity={self.verifier_sensitivity} and specificity={self.verifier_specificity}.",
                "Unmarked payloads yield INCONCLUSIVE evidence, not a PASS.",
                f"Root validity prior={self.prior_probability_valid}; base conditional failure={self.base_conditional_failure}; propagated failure={self.propagated_failure}. These are caller-supplied synthetic assumptions, not learned or calibrated.",
                "Recomputation succeeds when semantic prerequisites are valid after their selected actions; valid prerequisites may be preserved.",
                "Required-task, declared objective-scope, and all-artifact reliability are evaluated separately over the complete posterior joint states.",
                f"Objective reliability target is enforced over objective artifacts: {tuple(objective_artifact_ids)}.",
                f"Minimum all-artifact reliability target is {self.minimum_all_artifact_reliability}.",
                "The transition model assumes deterministic recomputation success conditional on valid semantic prerequisites; it is synthetic and uncalibrated.",
                "Legacy recomputation-residual-risk and failure-impact parameters are retained for constructor compatibility but are not used by the transition optimizer.",
            ),
            assessment=assessment,
            predicted_plan_success_probability=plan.predicted_all_artifact_success_probability,
            predicted_task_success_probability=plan.predicted_task_success_probability,
            predicted_objective_success_probability=plan.predicted_objective_success_probability,
            predicted_all_artifact_success_probability=plan.predicted_all_artifact_success_probability,
            objective_artifact_ids=plan.objective_artifact_ids,
            objective_reliability_margin=plan.objective_reliability_margin,
            minimum_all_artifact_reliability=plan.minimum_all_artifact_reliability,
            all_artifact_reliability_margin=plan.all_artifact_reliability_margin,
            reliability_target=plan.target_reliability,
            selected_option_ids=tuple(item.option_id for item in plan.selected_options),
            optimizer_version=plan.optimizer_version,
            expected_recovery_cost=plan.expected_cost,
            evaluated_combinations=plan.evaluated_combinations,
            feasible_combinations=plan.feasible_combinations,
            recovery_model_version=(
                f"{plan.optimizer_version}:{assessment.estimator_version}"
            ),
            model_parameters={
                "minimum_all_artifact_reliability": self.minimum_all_artifact_reliability,
                "prior_probability_valid": self.prior_probability_valid,
                "base_conditional_failure": self.base_conditional_failure,
                "propagated_failure": self.propagated_failure,
                "verifier_sensitivity": self.verifier_sensitivity,
                "verifier_specificity": self.verifier_specificity,
                "recompute_residual_failure": self.recompute_residual_failure,
                "failure_impact_cost": self.failure_impact_cost,
            },
        )
