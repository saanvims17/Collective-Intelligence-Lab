"""Task/run-level reliability metrics with explicit denominators."""
from collections import Counter
from typing import Iterable

from .models import FailureSignal


def detection_metrics(ground_truth_failure_ids: set[str], detected_failure_ids: set[str]) -> dict[str, float | int | None]:
    tp = len(ground_truth_failure_ids & detected_failure_ids)
    fp = len(detected_failure_ids - ground_truth_failure_ids)
    fn = len(ground_truth_failure_ids - detected_failure_ids)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision is not None and recall is not None and precision + recall > 0 else (0.0 if precision == 0 or recall == 0 else None)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1}


def recovery_summary(records: Iterable[dict]) -> dict[str, float | int | None]:
    rows = list(records)
    attempted = [row for row in rows if row.get("attempted") is True]
    successes = sum(row.get("success") is True for row in attempted)
    harms = sum(row.get("induced_harm") is True for row in attempted)
    return {
        "runs": len(rows), "attempted": len(attempted),
        "recovery_successes": successes,
        "recovery_success_rate": successes / len(attempted) if attempted else None,
        "recovery_harms": harms,
        "recovery_harm_rate": harms / len(attempted) if attempted else None,
    }


def failure_category_counts(signals: Iterable[FailureSignal]) -> dict[str, int]:
    return dict(Counter(signal.category.value for signal in signals))
