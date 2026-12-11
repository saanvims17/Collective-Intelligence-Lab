"""RACE v2 stochastic recovery simulator.

This package is intentionally isolated from the RACE v1 implementation.
"""

from race.v2.baselines import (
    deterministic_threshold_recovery,
    independent_integrity_belief,
    optimize_independent_integrity_approximation,
    preserve_all,
    recompute_all,
)
from race.v2.experiment import RecoveryScenario, run_paired_experiment
from race.v2.counterfactuals import COUNTERFACTUAL_SCENARIO_IDS, build_counterfactual_scenarios
from race.v2.combined_misspecification import run_combined_misspecification
from race.v2.correlation_sensitivity import (
    joint_belief_from_marginals,
    run_correlation_sensitivity,
)
from race.v2.dependency_context_sensitivity import run_dependency_context_sensitivity
from race.v2.recompute_reliability_misspecification import (
    run_recompute_reliability_misspecification,
)
from race.v2.shared_context_misspecification import (
    run_shared_context_misspecification,
)
from race.v2.evaluation import (
    RecoveryCostModel,
    RecoveryEvaluation,
    ReliabilityTargets,
    evaluate_recovery,
)
from race.v2.optimizer import OptimizationResult, OptimizationStatus, optimize_recovery
from race.v2.robust_optimizer import (
    RobustOptimizationResult,
    all_artifact_reliability,
    build_m65_transition_inputs,
    optimize_robust_recovery,
)
from race.v2.robust_parameter_experiment import run_robust_parameter_experiment
from race.v2.robust_parameters import (
    ParameterInterval,
    RectangularAmbiguitySet,
    RobustParameterPoint,
    build_ambiguity_set,
)
from race.v2.probability_models import (
    ArtifactState,
    ExecutionContextState,
    JointIntegrityBelief,
    SharedExecutionContext,
)
from race.v2.observed_likelihood import (
    ARTIFACT_ORDER,
    ContextParameters,
    InitialStateParameters,
    LikelihoodConfigurationError,
    RecomputeParameters,
    VerifierParameters,
    IntegrityObservationEvaluation,
    evaluate_integrity_observation_likelihood,
    TransitionEvaluation,
    evaluate_transition_likelihood,
)
from race.v2.missingness_likelihood import (
    MissingnessParameters,
    MissingnessTransitionEvaluation,
    evaluate_missingness_transition_likelihood,
)
from race.v2.episode_likelihood import (
    EpisodeLikelihoodEvaluation,
    LikelihoodConfiguration,
    evaluate_episode_likelihood,
)
from race.v2.context_likelihood import (
    ContextObservationEvaluation,
    TelemetryParameters,
    evaluate_context_observation_likelihood,
)
from race.v2.primary_likelihood import (
    PrimaryLikelihoodAssessment,
    assess_primary_likelihood_eligibility,
)
from race.v2.trace_schema import (
    ActionAssignmentRegime,
    AuditSamplingDesign,
    AuditSelectionRecord,
    AuditSelectionRegime,
    AuditSelectionTrace,
    AuditSelectionUnit,
    ArtifactObservation,
    AuditArtifactRecord,
    CalibrationTrace,
    ContextObservationMode,
    DatasetManifest,
    DatasetRole,
    EpisodeMetadata,
    IntegrityAuditTrace,
    IntegrityLabelSource,
    MissingnessMechanism,
    OperationalTrace,
    ProvenanceValidationError,
    RecoveryActionRecord,
    SemanticValidationError,
    StatisticalValidationError,
    StructuralValidationError,
    TraceValidationError,
    validate_calibration_trace,
    validate_audit_selection_linkage,
    validate_audit_selection_likelihood_eligibility,
    validate_audit_selection_trace,
    validate_dataset,
    validate_group_split_isolation,
    validate_integrity_audit,
    validate_operational_trace,
    validate_dataset_manifest,
)

from race.v2.audit_selection_estimator import (
    ArtifactAuditValidityEstimate,
    AuditValidityEstimationResult,
    estimate_audit_validity_probabilities,
)
from race.v2.audit_selection_methods import (
    AuditMethodEstimate,
    ArtifactAuditMethodComparison,
    AuditValidityMethodComparisonResult,
    compare_audit_validity_estimators,
)

from race.v2.audit_selection_calibration import (
    AuditSelectionCalibrationArtifactResult,
    AuditSelectionCalibrationConfig,
    AuditSelectionCalibrationDiagnostics,
    AuditSelectionCalibrationMetric,
    AuditSelectionCalibrationSummary,
    audit_selection_calibration_to_json,
    summarize_audit_selection_calibration,
    AuditSelectionCalibrationEstimate,
    AuditSelectionCalibrationReplicationResult,
    AuditSelectionCalibrationRun,
    AuditSelectionCalibrationScenario,
    default_audit_selection_calibration_scenarios,
    run_audit_selection_calibration,
)

from race.v2.audit_selection_simulator import (
    AuditSelectionSimulationConfig,
    AuditSelectionSimulationResult,
    AuditSelectionSimulationTruth,
    AuditSelectionSimulationTruthRecord,
    generate_audit_selection_dataset,
)

from race.v2.transition_engine import (
    DependencyGraph,
    RecoveryAction,
    RecoveryPlan,
    RecomputeReliability,
    exact_transition,
)

__all__ = [
    "EpisodeLikelihoodEvaluation",
    "LikelihoodConfiguration",
    "evaluate_episode_likelihood",
    "ContextObservationEvaluation",
    "TelemetryParameters",
    "evaluate_context_observation_likelihood",
    "MissingnessParameters",
    "MissingnessTransitionEvaluation",
    "evaluate_missingness_transition_likelihood",
    "PrimaryLikelihoodAssessment",
    "assess_primary_likelihood_eligibility",
    "ActionAssignmentRegime",
    "AuditSamplingDesign",
    "AuditSelectionRecord",
    "AuditSelectionRegime",
    "AuditSelectionTrace",
    "AuditSelectionUnit",
    "ArtifactAuditValidityEstimate",
    "AuditValidityEstimationResult",
    "estimate_audit_validity_probabilities",
    "AuditMethodEstimate",
    "ArtifactAuditMethodComparison",
    "AuditValidityMethodComparisonResult",
    "compare_audit_validity_estimators",
    "AuditSelectionCalibrationArtifactResult",
    "AuditSelectionCalibrationConfig",
    "AuditSelectionCalibrationDiagnostics",
    "AuditSelectionCalibrationMetric",
    "AuditSelectionCalibrationSummary",
    "audit_selection_calibration_to_json",
    "summarize_audit_selection_calibration",
    "AuditSelectionCalibrationEstimate",
    "AuditSelectionCalibrationReplicationResult",
    "AuditSelectionCalibrationRun",
    "AuditSelectionCalibrationScenario",
    "default_audit_selection_calibration_scenarios",
    "run_audit_selection_calibration",
    "AuditSelectionSimulationConfig",
    "AuditSelectionSimulationResult",
    "AuditSelectionSimulationTruth",
    "AuditSelectionSimulationTruthRecord",
    "generate_audit_selection_dataset",
    "ArtifactObservation",
    "AuditArtifactRecord",
    "CalibrationTrace",
    "ContextObservationMode",
    "DatasetManifest",
    "DatasetRole",
    "EpisodeMetadata",
    "IntegrityAuditTrace",
    "IntegrityLabelSource",
    "MissingnessMechanism",
    "OperationalTrace",
    "ProvenanceValidationError",
    "RecoveryActionRecord",
    "SemanticValidationError",
    "StatisticalValidationError",
    "StructuralValidationError",
    "TraceValidationError",
    "validate_calibration_trace",
    "validate_audit_selection_linkage",
    "validate_audit_selection_likelihood_eligibility",
    "validate_audit_selection_trace",
    "validate_dataset",
    "validate_group_split_isolation",
    "validate_integrity_audit",
    "validate_operational_trace",
    "validate_dataset_manifest",
    "ArtifactState",
    "COUNTERFACTUAL_SCENARIO_IDS",
    "deterministic_threshold_recovery",
    "independent_integrity_belief",
    "optimize_independent_integrity_approximation",
    "preserve_all",
    "recompute_all",
    "DependencyGraph",
    "ExecutionContextState",
    "JointIntegrityBelief",
    "OptimizationResult",
    "OptimizationStatus",
    "ParameterInterval",
    "RectangularAmbiguitySet",
    "RobustOptimizationResult",
    "RobustParameterPoint",
    "VerifierParameters",
    "IntegrityObservationEvaluation",
    "evaluate_integrity_observation_likelihood",
    "TransitionEvaluation",
    "evaluate_transition_likelihood",
    "RecoveryAction",
    "RecoveryCostModel",
    "RecoveryEvaluation",
    "RecoveryPlan",
    "RecoveryScenario",
    "RecomputeReliability",
    "ReliabilityTargets",
    "SharedExecutionContext",
    "build_ambiguity_set",
    "build_counterfactual_scenarios",
    "build_m65_transition_inputs",
    "all_artifact_reliability",
    "run_combined_misspecification",
    "run_robust_parameter_experiment",
    "joint_belief_from_marginals",
    "run_correlation_sensitivity",
    "run_dependency_context_sensitivity",
    "run_recompute_reliability_misspecification",
    "run_shared_context_misspecification",
    "evaluate_recovery",
    "exact_transition",
    "optimize_recovery",
    "optimize_robust_recovery",
    "run_paired_experiment",
]
