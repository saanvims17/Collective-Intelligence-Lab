"""Probability calibration fitted only from a designated calibration split.

The caller is responsible for keeping calibration and test groups disjoint.
This module never selects a calibration method or threshold using test labels.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from typing import Iterable

from race.evaluation.metrics import ValidityPrediction


class CalibrationMethod(str, Enum):
    PLATT = "platt"
    ISOTONIC = "isotonic"


@dataclass
class FittedProbabilityCalibrator:
    """A fitted mapping from raw validity probabilities to calibrated values."""

    method: CalibrationMethod
    estimator: object
    sample_count: int
    positive_count: int
    negative_count: int
    input_epsilon: float = 1e-6

    def predict(self, probabilities: Iterable[float]) -> tuple[float, ...]:
        """Calibrate probabilities without requiring or accepting ground-truth labels."""
        values = tuple(float(value) for value in probabilities)
        for value in values:
            if not math.isfinite(value) or not 0.0 <= value <= 1.0:
                raise ValueError("probabilities must be finite and in [0, 1]")
        if not values:
            return ()

        if self.method is CalibrationMethod.PLATT:
            import numpy as np

            clipped = np.clip(values, self.input_epsilon, 1.0 - self.input_epsilon)
            logits = np.log(clipped / (1.0 - clipped)).reshape(-1, 1)
            calibrated = self.estimator.predict_proba(logits)[:, 1]
        else:
            calibrated = self.estimator.predict(list(values))

        result = tuple(float(value) for value in calibrated)
        if any(not math.isfinite(value) or not 0.0 <= value <= 1.0 for value in result):
            raise RuntimeError("calibrator produced a value outside [0, 1]")
        return result


def fit_probability_calibrator(
    calibration_predictions: Iterable[ValidityPrediction],
    *,
    method: CalibrationMethod | str,
    minimum_samples: int = 20,
    minimum_per_class: int = 2,
    input_epsilon: float = 1e-6,
) -> FittedProbabilityCalibrator:
    """Fit Platt scaling or isotonic regression from calibration-set labels.

    The function intentionally names its input calibration_predictions to
    make the data boundary explicit. Do not pass test-set labels here.
    """
    try:
        selected_method = CalibrationMethod(method)
    except ValueError as exc:
        raise ValueError(f"Unsupported calibration method: {method}") from exc

    if minimum_samples < 2:
        raise ValueError("minimum_samples must be at least 2")
    if minimum_per_class < 1:
        raise ValueError("minimum_per_class must be positive")
    if not 0.0 < input_epsilon < 0.5:
        raise ValueError("input_epsilon must be between 0 and 0.5")

    rows = tuple(calibration_predictions)
    if len(rows) < minimum_samples:
        raise ValueError(
            f"At least {minimum_samples} calibration samples are required; received {len(rows)}"
        )

    keys = [(item.task_id, item.artifact_id) for item in rows]
    if any(not task_id or not artifact_id for task_id, artifact_id in keys):
        raise ValueError("task_id and artifact_id must be non-empty")
    if len(keys) != len(set(keys)):
        raise ValueError("Each task/artifact calibration pair must be unique")

    probabilities: list[float] = []
    labels: list[int] = []
    for item in rows:
        probability = float(item.probability_valid)
        if not math.isfinite(probability) or not 0.0 <= probability <= 1.0:
            raise ValueError("calibration probabilities must be finite and in [0, 1]")
        probabilities.append(probability)
        labels.append(int(bool(item.is_valid)))

    positive_count = sum(labels)
    negative_count = len(labels) - positive_count
    if positive_count < minimum_per_class or negative_count < minimum_per_class:
        raise ValueError(
            "Calibration data must contain at least minimum_per_class examples of each class"
        )

    if selected_method is CalibrationMethod.PLATT:
        import numpy as np
        from sklearn.linear_model import LogisticRegression

        clipped = np.clip(probabilities, input_epsilon, 1.0 - input_epsilon)
        logits = np.log(clipped / (1.0 - clipped)).reshape(-1, 1)
        estimator = LogisticRegression(
            C=1e6,
            solver="lbfgs",
            max_iter=1000,
            random_state=0,
        )
        estimator.fit(logits, labels)
    else:
        from sklearn.isotonic import IsotonicRegression

        if len(set(probabilities)) < 2:
            raise ValueError("Isotonic calibration requires at least two distinct input probabilities")
        estimator = IsotonicRegression(
            y_min=0.0,
            y_max=1.0,
            increasing=True,
            out_of_bounds="clip",
        )
        estimator.fit(probabilities, labels)

    return FittedProbabilityCalibrator(
        method=selected_method,
        estimator=estimator,
        sample_count=len(rows),
        positive_count=positive_count,
        negative_count=negative_count,
        input_epsilon=input_epsilon,
    )
