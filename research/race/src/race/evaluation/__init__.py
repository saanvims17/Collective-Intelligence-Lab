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
from race.evaluation.splits import assign_group_split, split_groups
from race.evaluation.statistics import (
    PairedBootstrapResult,
    PairedMetricObservation,
    paired_group_bootstrap,
)

__all__ = [
    "BenchmarkIntegrityReport",
    "CalibrationBin",
    "CalibrationMethod",
    "FittedProbabilityCalibrator",
    "PairedBootstrapResult",
    "PairedMetricObservation",
    "ValidityMetrics",
    "ValidityPrediction",
    "assign_group_split",
    "audit_benchmark_dataset",
    "evaluate_validity_predictions",
    "fit_probability_calibrator",
    "paired_group_bootstrap",
    "split_groups",
]
