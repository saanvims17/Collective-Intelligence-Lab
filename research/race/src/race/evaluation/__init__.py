"""RACE evaluation, calibration, integrity, and statistical utilities."""

from race.evaluation.calibration import (
    CalibrationMethod,
    FittedProbabilityCalibrator,
    fit_probability_calibrator,
)
from race.evaluation.integrity import (
    BenchmarkIntegrityReport,
    audit_benchmark_dataset,
)
from race.evaluation.metrics import (
    CalibrationBin,
    ValidityMetrics,
    ValidityPrediction,
    evaluate_validity_predictions,
)
from race.evaluation.recovery import (
    ArtifactRecoveryOutcome,
    RecoveryCost,
    RecoveryEvaluationReport,
    RecoveryMethod,
    RecoveryMethodComparison,
    RecoveryMethodSummary,
    RecoveryRun,
    compare_recovery_methods,
    evaluate_recovery_runs,
)
from race.evaluation.splits import assign_group_split, split_groups
from race.evaluation.statistics import (
    PairedBootstrapResult,
    PairedMetricObservation,
    paired_group_bootstrap,
)

__all__ = [
    "ArtifactRecoveryOutcome",
    "BenchmarkIntegrityReport",
    "CalibrationBin",
    "CalibrationMethod",
    "FittedProbabilityCalibrator",
    "PairedBootstrapResult",
    "PairedMetricObservation",
    "RecoveryCost",
    "RecoveryEvaluationReport",
    "RecoveryMethod",
    "RecoveryMethodComparison",
    "RecoveryMethodSummary",
    "RecoveryRun",
    "ValidityMetrics",
    "ValidityPrediction",
    "assign_group_split",
    "compare_recovery_methods",
    "audit_benchmark_dataset",
    "evaluate_recovery_runs",
    "evaluate_validity_predictions",
    "fit_probability_calibrator",
    "paired_group_bootstrap",
    "split_groups",
]
