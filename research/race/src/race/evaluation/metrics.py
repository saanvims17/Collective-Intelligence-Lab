"""Validity-prediction metrics for RACE benchmark evaluation.

Labels use 1 for semantically valid and 0 for invalid. Predictions are
probabilities of validity. This module evaluates supplied predictions only;
it does not train or calibrate a predictor.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable


@dataclass(frozen=True)
class ValidityPrediction:
    task_id: str
    artifact_id: str
    probability_valid: float
    is_valid: bool


@dataclass(frozen=True)
class CalibrationBin:
    lower_bound: float
    upper_bound: float
    count: int
    mean_confidence: float
    empirical_accuracy: float


@dataclass(frozen=True)
class ValidityMetrics:
    sample_count: int
    brier_score: float
    log_loss: float
    expected_calibration_error: float
    maximum_calibration_error: float
    auroc: float | None
    average_precision: float | None
    threshold: float
    true_positive: int
    false_positive: int
    true_negative: int
    false_negative: int
    precision: float
    recall: float
    specificity: float
    f1: float
    balanced_accuracy: float | None
    calibration_bins: tuple[CalibrationBin, ...]


def _safe_ratio(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def _rank_auc(rows: list[tuple[float, bool]]) -> float | None:
    positives = sum(label for _, label in rows)
    negatives = len(rows) - positives
    if positives == 0 or negatives == 0:
        return None
    ordered = sorted(rows, key=lambda item: item[0])
    rank_sum = 0.0
    index = 0
    while index < len(ordered):
        end = index + 1
        while end < len(ordered) and ordered[end][0] == ordered[index][0]:
            end += 1
        average_rank = ((index + 1) + end) / 2.0
        rank_sum += average_rank * sum(label for _, label in ordered[index:end])
        index = end
    return (rank_sum - positives * (positives + 1) / 2.0) / (positives * negatives)


def _average_precision(rows: list[tuple[float, bool]]) -> float | None:
    positives = sum(label for _, label in rows)
    if positives == 0:
        return None
    ordered = sorted(rows, key=lambda item: item[0], reverse=True)
    true_positives = 0
    seen = 0
    previous_score: float | None = None
    precision_at_thresholds: list[tuple[int, float]] = []
    for score, label in ordered:
        if previous_score is not None and score != previous_score:
            precision_at_thresholds.append((true_positives, _safe_ratio(true_positives, seen)))
        seen += 1
        true_positives += int(label)
        previous_score = score
    precision_at_thresholds.append((true_positives, _safe_ratio(true_positives, seen)))
    previous_recall = 0.0
    ap = 0.0
    for tp, precision in precision_at_thresholds:
        recall = tp / positives
        ap += (recall - previous_recall) * precision
        previous_recall = recall
    return ap


def evaluate_validity_predictions(
    predictions: Iterable[ValidityPrediction],
    *,
    threshold: float = 0.5,
    bins: int = 10,
) -> ValidityMetrics:
    """Compute proper scoring, calibration, ranking and threshold metrics."""
    rows = tuple(predictions)
    if not rows:
        raise ValueError("At least one prediction is required")
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be in [0, 1]")
    if bins <= 0:
        raise ValueError("bins must be greater than zero")
    keys = [(item.task_id, item.artifact_id) for item in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Each task/artifact prediction pair must be unique")
    for item in rows:
        if not item.task_id or not item.artifact_id:
            raise ValueError("task_id and artifact_id must be non-empty")
        if not math.isfinite(item.probability_valid) or not 0.0 <= item.probability_valid <= 1.0:
            raise ValueError("probability_valid must be finite and in [0, 1]")

    labels = [int(item.is_valid) for item in rows]
    probabilities = [item.probability_valid for item in rows]
    count = len(rows)
    brier = sum((p - y) ** 2 for p, y in zip(probabilities, labels)) / count
    epsilon = 1e-15
    log_loss = -sum(
        y * math.log(max(epsilon, p)) + (1 - y) * math.log(max(epsilon, 1 - p))
        for p, y in zip(probabilities, labels)
    ) / count

    calibration_bins: list[CalibrationBin] = []
    ece = 0.0
    mce = 0.0
    for index in range(bins):
        lower = index / bins
        upper = (index + 1) / bins
        members = [
            (p, y) for p, y in zip(probabilities, labels)
            if lower <= p < upper or (index == bins - 1 and p == 1.0)
        ]
        if not members:
            continue
        confidence = sum(p for p, _ in members) / len(members)
        accuracy = sum(y for _, y in members) / len(members)
        gap = abs(confidence - accuracy)
        ece += len(members) / count * gap
        mce = max(mce, gap)
        calibration_bins.append(CalibrationBin(
            lower_bound=lower,
            upper_bound=upper,
            count=len(members),
            mean_confidence=confidence,
            empirical_accuracy=accuracy,
        ))

    predicted = [p >= threshold for p in probabilities]
    tp = sum(p and y for p, y in zip(predicted, labels))
    fp = sum(p and not y for p, y in zip(predicted, labels))
    tn = sum(not p and not y for p, y in zip(predicted, labels))
    fn = sum(not p and y for p, y in zip(predicted, labels))
    precision = _safe_ratio(tp, tp + fp)
    recall = _safe_ratio(tp, tp + fn)
    specificity = _safe_ratio(tn, tn + fp)
    f1 = _safe_ratio(2 * precision * recall, precision + recall)
    balanced = (
        (recall + specificity) / 2
        if (tp + fn) and (tn + fp) else None
    )

    return ValidityMetrics(
        sample_count=count,
        brier_score=brier,
        log_loss=log_loss,
        expected_calibration_error=ece,
        maximum_calibration_error=mce,
        auroc=_rank_auc(list(zip(probabilities, [bool(y) for y in labels]))),
        average_precision=_average_precision(list(zip(probabilities, [bool(y) for y in labels]))),
        threshold=threshold,
        true_positive=tp,
        false_positive=fp,
        true_negative=tn,
        false_negative=fn,
        precision=precision,
        recall=recall,
        specificity=specificity,
        f1=f1,
        balanced_accuracy=balanced,
        calibration_bins=tuple(calibration_bins),
    )
