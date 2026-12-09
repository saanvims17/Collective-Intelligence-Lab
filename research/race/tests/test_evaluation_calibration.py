from __future__ import annotations

import math

import pytest

from race.evaluation.calibration import (
    CalibrationMethod,
    fit_probability_calibrator,
)
from race.evaluation.metrics import ValidityPrediction, evaluate_validity_predictions


def calibration_rows():
    rows = []
    # Deliberately under-confident raw scores with both classes represented
    # throughout the score range. Calibration should learn a monotone mapping.
    for index in range(80):
        label = index % 2 == 0
        probability = 0.65 if label else 0.35
        rows.append(ValidityPrediction(
            task_id=f"cal-task-{index}",
            artifact_id="artifact",
            probability_valid=probability,
            is_valid=label,
        ))
    return rows


@pytest.mark.parametrize("method", [CalibrationMethod.PLATT, CalibrationMethod.ISOTONIC])
def test_calibrator_fits_and_returns_bounded_probabilities(method):
    fitted = fit_probability_calibrator(calibration_rows(), method=method)
    output = fitted.predict([0.0, 0.2, 0.5, 0.8, 1.0])
    assert len(output) == 5
    assert all(0.0 <= value <= 1.0 for value in output)
    assert fitted.sample_count == 80
    assert fitted.positive_count == 40
    assert fitted.negative_count == 40


@pytest.mark.parametrize("method", [CalibrationMethod.PLATT, CalibrationMethod.ISOTONIC])
def test_calibrator_is_monotone_non_decreasing(method):
    fitted = fit_probability_calibrator(calibration_rows(), method=method)
    output = fitted.predict([0.05, 0.2, 0.4, 0.6, 0.8, 0.95])
    assert list(output) == sorted(output)


def test_platt_calibration_improves_brier_on_separate_held_out_fixture():
    calibration = calibration_rows()
    fitted = fit_probability_calibrator(calibration, method="platt")
    held_out = [
        ValidityPrediction(
            task_id=f"test-{index}",
            artifact_id="artifact",
            probability_valid=0.65 if index % 2 == 0 else 0.35,
            is_valid=index % 2 == 0,
        )
        for index in range(40)
    ]
    raw = evaluate_validity_predictions(held_out)
    calibrated_values = fitted.predict(item.probability_valid for item in held_out)
    calibrated = evaluate_validity_predictions([
        ValidityPrediction(
            task_id=item.task_id,
            artifact_id=item.artifact_id,
            probability_valid=probability,
            is_valid=item.is_valid,
        )
        for item, probability in zip(held_out, calibrated_values)
    ])
    assert calibrated.brier_score < raw.brier_score


def test_isotonic_calibrator_clips_out_of_range_inputs_to_fitted_domain():
    fitted = fit_probability_calibrator(calibration_rows(), method="isotonic")
    low, high = fitted.predict([0.0, 1.0])
    assert 0.0 <= low <= 1.0
    assert 0.0 <= high <= 1.0


def test_empty_inference_input_returns_empty_tuple():
    fitted = fit_probability_calibrator(calibration_rows(), method="platt")
    assert fitted.predict([]) == ()


def test_invalid_inference_probabilities_are_rejected():
    fitted = fit_probability_calibrator(calibration_rows(), method="platt")
    for invalid in (-0.1, 1.1, math.nan, math.inf):
        with pytest.raises(ValueError, match="finite and in"):
            fitted.predict([invalid])


def test_insufficient_calibration_samples_are_rejected():
    with pytest.raises(ValueError, match="At least 20"):
        fit_probability_calibrator(calibration_rows()[:19], method="platt")


def test_single_class_calibration_data_is_rejected():
    rows = [
        ValidityPrediction(f"t-{index}", "a", 0.4 + index / 100, True)
        for index in range(20)
    ]
    with pytest.raises(ValueError, match="each class"):
        fit_probability_calibrator(rows, method="platt")


def test_isotonic_requires_distinct_probability_values():
    rows = [
        ValidityPrediction(f"t-{index}", "a", 0.5, index % 2 == 0)
        for index in range(20)
    ]
    with pytest.raises(ValueError, match="two distinct"):
        fit_probability_calibrator(rows, method="isotonic")


def test_duplicate_calibration_rows_are_rejected():
    rows = calibration_rows()
    rows[1] = rows[0]
    with pytest.raises(ValueError, match="must be unique"):
        fit_probability_calibrator(rows, method="platt")


def test_invalid_configuration_and_method_are_rejected():
    rows = calibration_rows()
    with pytest.raises(ValueError, match="Unsupported"):
        fit_probability_calibrator(rows, method="unknown")
    with pytest.raises(ValueError, match="minimum_samples"):
        fit_probability_calibrator(rows, method="platt", minimum_samples=1)
    with pytest.raises(ValueError, match="input_epsilon"):
        fit_probability_calibrator(rows, method="platt", input_epsilon=0.5)


def test_fit_uses_only_calibration_labels_and_inference_needs_no_labels():
    fitted = fit_probability_calibrator(calibration_rows(), method="platt")
    # Inference API accepts probabilities only; no test labels can enter it.
    values = fitted.predict([0.15, 0.5, 0.85])
    assert len(values) == 3
