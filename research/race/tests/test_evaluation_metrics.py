from __future__ import annotations

import math

import pytest

from race.evaluation.metrics import (
    ValidityPrediction,
    evaluate_validity_predictions,
)
from race.evaluation.splits import assign_group_split, split_groups


def pred(task, artifact, probability, valid):
    return ValidityPrediction(
        task_id=task,
        artifact_id=artifact,
        probability_valid=probability,
        is_valid=valid,
    )


def test_perfect_probabilities_have_zero_brier_and_calibration_error():
    result = evaluate_validity_predictions([
        pred("t1", "a", 1.0, True),
        pred("t1", "b", 0.0, False),
    ])
    assert result.brier_score == pytest.approx(0.0)
    assert result.expected_calibration_error == pytest.approx(0.0)
    assert result.maximum_calibration_error == pytest.approx(0.0)
    assert result.auroc == pytest.approx(1.0)
    assert result.average_precision == pytest.approx(1.0)


def test_brier_score_is_mean_squared_probability_error():
    result = evaluate_validity_predictions([
        pred("t1", "a", 0.8, True),
        pred("t1", "b", 0.3, False),
    ])
    assert result.brier_score == pytest.approx(((0.8 - 1) ** 2 + 0.3 ** 2) / 2)


def test_auc_uses_average_ranks_for_ties():
    result = evaluate_validity_predictions([
        pred("t1", "a", 0.7, True),
        pred("t1", "b", 0.7, False),
    ])
    assert result.auroc == pytest.approx(0.5)


def test_average_precision_handles_tied_scores_as_threshold_groups():
    result = evaluate_validity_predictions([
        pred("t1", "a", 0.8, True),
        pred("t1", "b", 0.8, False),
        pred("t1", "c", 0.2, True),
    ])
    assert result.average_precision == pytest.approx((0.5 + 1.0) / 2)


def test_single_class_labels_return_undefined_ranking_metrics():
    result = evaluate_validity_predictions([
        pred("t1", "a", 0.8, True),
        pred("t1", "b", 0.9, True),
    ])
    assert result.auroc is None
    assert result.average_precision == pytest.approx(1.0)


def test_no_positive_labels_returns_undefined_average_precision():
    result = evaluate_validity_predictions([
        pred("t1", "a", 0.1, False),
        pred("t1", "b", 0.2, False),
    ])
    assert result.auroc is None
    assert result.average_precision is None


def test_threshold_confusion_counts_and_metrics():
    result = evaluate_validity_predictions([
        pred("t1", "a", 0.9, True),
        pred("t1", "b", 0.8, False),
        pred("t1", "c", 0.2, True),
        pred("t1", "d", 0.1, False),
    ])
    assert (result.true_positive, result.false_positive) == (1, 1)
    assert (result.true_negative, result.false_negative) == (1, 1)
    assert result.precision == pytest.approx(0.5)
    assert result.recall == pytest.approx(0.5)
    assert result.specificity == pytest.approx(0.5)
    assert result.f1 == pytest.approx(0.5)
    assert result.balanced_accuracy == pytest.approx(0.5)


def test_calibration_bins_cover_probability_one_and_sum_to_sample_count():
    result = evaluate_validity_predictions([
        pred("t1", "a", 1.0, True),
        pred("t1", "b", 0.5, False),
        pred("t1", "c", 0.0, False),
    ], bins=5)
    assert sum(item.count for item in result.calibration_bins) == 3
    assert any(item.upper_bound == 1.0 and item.mean_confidence == 1.0
               for item in result.calibration_bins)


def test_duplicate_task_artifact_predictions_are_rejected():
    with pytest.raises(ValueError, match="must be unique"):
        evaluate_validity_predictions([
            pred("t1", "a", 0.8, True),
            pred("t1", "a", 0.2, False),
        ])


@pytest.mark.parametrize("probability", [-0.1, 1.1, math.nan, math.inf])
def test_invalid_probabilities_are_rejected(probability):
    with pytest.raises(ValueError, match="finite and in"):
        evaluate_validity_predictions([pred("t1", "a", probability, True)])


def test_empty_predictions_and_invalid_metric_configuration_are_rejected():
    with pytest.raises(ValueError, match="At least one"):
        evaluate_validity_predictions([])
    rows = [pred("t1", "a", 0.8, True)]
    with pytest.raises(ValueError, match="threshold"):
        evaluate_validity_predictions(rows, threshold=1.1)
    with pytest.raises(ValueError, match="bins"):
        evaluate_validity_predictions(rows, bins=0)


def test_group_split_is_deterministic_and_keeps_group_together():
    first = assign_group_split("repo-task-42", seed=17)
    second = assign_group_split("repo-task-42", seed=17)
    assert first == second
    assert first in {"train", "calibration", "test"}


def test_group_splits_are_disjoint_complete_and_deterministic():
    groups = [f"task-{index}" for index in range(300)]
    first = split_groups(groups, seed=21)
    second = split_groups(reversed(groups), seed=21)
    assert first == second
    assert set(first["train"]).isdisjoint(first["calibration"])
    assert set(first["train"]).isdisjoint(first["test"])
    assert set(first["calibration"]).isdisjoint(first["test"])
    assert set().union(*map(set, first.values())) == set(groups)


def test_split_group_validation():
    with pytest.raises(ValueError, match="unique"):
        split_groups(["same", "same"], seed=1)
    with pytest.raises(ValueError, match="At least one group"):
        split_groups([], seed=1)
    with pytest.raises(ValueError, match="empty"):
        split_groups(["one"], seed=1)
    with pytest.raises(ValueError, match="sum to less"):
        assign_group_split("task", seed=1, train_fraction=0.8, calibration_fraction=0.2)
