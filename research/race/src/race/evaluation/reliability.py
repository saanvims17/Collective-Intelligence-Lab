"""Validation diagnostics for predicted versus realized conditioned recovery.

All metrics compare the policy's predicted joint artifact-action success
probability with the evaluator's post-decision deterministic outcome. These
are synthetic controlled-benchmark diagnostics, not calibration certificates.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
import math
from typing import Iterable, TYPE_CHECKING

if TYPE_CHECKING:
    from race.experiments.recovery_runner import ControlledRecoveryExecution
from race.recovery.methods import RecoveryMethod
from race.recovery.planner import RecoveryAction


@dataclass(frozen=True)
class ReliabilityCalibrationBin:
    lower_bound: float
    upper_bound: float
    count: int
    mean_predicted: float | None
    observed_success_rate: float | None
    absolute_gap: float | None


@dataclass(frozen=True)
class ReliabilityValidationSlice:
    label: str
    execution_count: int
    mean_predicted_plan_success: float
    realized_plan_success_rate: float
    brier_score: float
    log_loss: float
    absolute_calibration_gap: float
    expected_calibration_error: float
    maximum_calibration_error: float
    calibration_bins: tuple[ReliabilityCalibrationBin, ...]
    mean_reliability_target: float
    target_eligible_count: int
    target_eligible_failures: int
    target_eligible_failure_rate: float
    target_eligible_failure_wilson_95: tuple[float, float]
    mean_predicted_task_success: float
    realized_task_success_rate: float
    task_brier_score: float
    task_log_loss: float
    task_absolute_calibration_gap: float
    task_success_rate: float
    mean_total_cost: float
    false_preservation_rate: float
    unnecessary_recomputation_rate: float
    false_invalidation_rate: float


@dataclass(frozen=True)
class ReliabilityValidationReport:
    execution_count: int
    overall: ReliabilityValidationSlice
    by_fault_type: dict[str, ReliabilityValidationSlice]
    metric_definitions: tuple[str, ...]
    calibrated: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "execution_count": self.execution_count,
            "overall": asdict(self.overall),
            "by_fault_type": {
                key: asdict(value) for key, value in self.by_fault_type.items()
            },
            "metric_definitions": list(self.metric_definitions),
            "calibrated": self.calibrated,
        }


def _wilson_interval(successes: int, count: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if count == 0:
        return (0.0, 0.0)
    proportion = successes / count
    denominator = 1.0 + z * z / count
    center = (proportion + z * z / (2.0 * count)) / denominator
    radius = (
        z
        * math.sqrt(
            proportion * (1.0 - proportion) / count
            + z * z / (4.0 * count * count)
        )
        / denominator
    )
    lower = max(0.0, center - radius)
    upper = min(1.0, center + radius)
    # Preserve exact binomial boundary cases despite floating-point round-off.
    if successes == 0:
        lower = 0.0
    if successes == count:
        upper = 1.0
    return (lower, upper)


def _slice(label: str, executions: tuple[ControlledRecoveryExecution, ...]) -> ReliabilityValidationSlice:
    if not executions:
        raise ValueError("A reliability validation slice cannot be empty")
    predictions = []
    task_predictions = []
    targets = []
    outcomes = []
    task_outcomes = []
    task_successes = []
    costs = []
    eligible = []
    eligible_failures = []
    initially_invalid = invalid_preserved = 0
    initially_valid = unnecessarily_recomputed = valid_lost = 0

    for execution in executions:
        predicted = (
            execution.predicted_all_artifact_success_probability
            if execution.predicted_all_artifact_success_probability is not None
            else execution.predicted_plan_success_probability
        )
        predicted_task = execution.predicted_task_success_probability
        target = execution.reliability_target
        if execution.run.method != RecoveryMethod.CONDITIONED_RACE:
            raise ValueError("Reliability validation accepts conditioned_race executions only")
        if predicted is None or predicted_task is None or target is None:
            raise ValueError("Conditioned execution is missing task/plan prediction or reliability target")
        if not math.isfinite(predicted) or not 0.0 <= predicted <= 1.0:
            raise ValueError("Predicted probabilities must be finite and in [0, 1]")
        if not math.isfinite(predicted_task) or not 0.0 <= predicted_task <= 1.0:
            raise ValueError("Predicted task probabilities must be finite and in [0, 1]")
        if not math.isfinite(target) or not 0.0 < target <= 1.0:
            raise ValueError("Reliability targets must be in (0, 1]")

        realized = execution.realized_plan_success
        task_realized = bool(execution.run.task_success)
        predictions.append(predicted)
        task_predictions.append(predicted_task)
        targets.append(target)
        outcomes.append(int(realized))
        task_outcomes.append(int(task_realized))
        task_successes.append(int(task_realized))
        costs.append(execution.run.cost.total_cost)
        if predicted_task >= target:
            eligible.append(int(task_realized))
            eligible_failures.append(int(not task_realized))

        for artifact in execution.run.artifact_outcomes:
            if artifact.initially_valid:
                initially_valid += 1
                unnecessarily_recomputed += int(
                    artifact.action == RecoveryAction.RECOMPUTE
                )
                valid_lost += int(not artifact.finally_valid)
            else:
                initially_invalid += 1
                invalid_preserved += int(
                    artifact.action == RecoveryAction.PRESERVE
                    and not artifact.finally_valid
                )

    count = len(executions)
    mean_prediction = sum(predictions) / count
    observed_rate = sum(outcomes) / count
    mean_task_prediction = sum(task_predictions) / count
    task_observed_rate = sum(task_outcomes) / count
    brier = sum(
        (prediction - outcome) ** 2
        for prediction, outcome in zip(predictions, outcomes)
    ) / count
    epsilon = 1e-12
    log_loss = -sum(
        outcome * math.log(max(epsilon, prediction))
        + (1 - outcome) * math.log(max(epsilon, 1.0 - prediction))
        for prediction, outcome in zip(predictions, outcomes)
    ) / count
    task_brier = sum(
        (prediction - outcome) ** 2
        for prediction, outcome in zip(task_predictions, task_outcomes)
    ) / count
    task_log_loss = -sum(
        outcome * math.log(max(epsilon, prediction))
        + (1 - outcome) * math.log(max(epsilon, 1.0 - prediction))
        for prediction, outcome in zip(task_predictions, task_outcomes)
    ) / count
    eligible_count = len(eligible)
    failure_count = sum(eligible_failures)
    failure_rate = failure_count / eligible_count if eligible_count else 0.0

    calibration_bins = []
    weighted_gaps = []
    nonempty_gaps = []
    bin_count = 10
    for index in range(bin_count):
        lower = index / bin_count
        upper = (index + 1) / bin_count
        members = [
            (prediction, outcome)
            for prediction, outcome in zip(predictions, outcomes)
            if lower <= prediction < upper
            or (index == bin_count - 1 and prediction == 1.0)
        ]
        if members:
            mean_bin_prediction = sum(item[0] for item in members) / len(members)
            observed_bin_rate = sum(item[1] for item in members) / len(members)
            gap = abs(mean_bin_prediction - observed_bin_rate)
            weighted_gaps.append(len(members) / count * gap)
            nonempty_gaps.append(gap)
        else:
            mean_bin_prediction = None
            observed_bin_rate = None
            gap = None
        calibration_bins.append(ReliabilityCalibrationBin(
            lower_bound=lower,
            upper_bound=upper,
            count=len(members),
            mean_predicted=mean_bin_prediction,
            observed_success_rate=observed_bin_rate,
            absolute_gap=gap,
        ))

    return ReliabilityValidationSlice(
        label=label,
        execution_count=count,
        mean_predicted_plan_success=mean_prediction,
        realized_plan_success_rate=observed_rate,
        brier_score=brier,
        log_loss=log_loss,
        absolute_calibration_gap=abs(mean_prediction - observed_rate),
        expected_calibration_error=sum(weighted_gaps),
        maximum_calibration_error=max(nonempty_gaps, default=0.0),
        calibration_bins=tuple(calibration_bins),
        mean_reliability_target=sum(targets) / count,
        target_eligible_count=eligible_count,
        target_eligible_failures=failure_count,
        target_eligible_failure_rate=failure_rate,
        target_eligible_failure_wilson_95=_wilson_interval(
            failure_count, eligible_count
        ),
        mean_predicted_task_success=mean_task_prediction,
        realized_task_success_rate=task_observed_rate,
        task_brier_score=task_brier,
        task_log_loss=task_log_loss,
        task_absolute_calibration_gap=abs(mean_task_prediction - task_observed_rate),
        task_success_rate=sum(task_successes) / count,
        mean_total_cost=sum(costs) / count,
        false_preservation_rate=(
            invalid_preserved / initially_invalid if initially_invalid else 0.0
        ),
        unnecessary_recomputation_rate=(
            unnecessarily_recomputed / initially_valid if initially_valid else 0.0
        ),
        false_invalidation_rate=(
            valid_lost / initially_valid if initially_valid else 0.0
        ),
    )


def evaluate_conditioned_reliability(
    executions: Iterable[ControlledRecoveryExecution],
) -> ReliabilityValidationReport:
    """Compare predicted all-artifact and required-task reliability with outcomes.

    The Wilson interval is descriptive and does not account for clustering.
    For inferential comparisons, aggregate or bootstrap at independent
    task/repository-group level using the existing group bootstrap utilities.
    """
    records = tuple(executions)
    if not records:
        raise ValueError("At least one conditioned recovery execution is required")
    if any(item.run.method != RecoveryMethod.CONDITIONED_RACE for item in records):
        raise ValueError("Input must contain conditioned_race executions only")
    keys = [(item.run.task_id, item.run.replicate_id) for item in records]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate conditioned task/replicate executions are not allowed")

    overall = _slice("all", records)
    by_fault: dict[str, list[ControlledRecoveryExecution]] = defaultdict(list)
    for execution in records:
        labels = execution.run.fault_types or ("clean_control",)
        for fault_type in labels:
            by_fault[fault_type].append(execution)
    fault_slices = {
        fault_type: _slice(fault_type, tuple(items))
        for fault_type, items in sorted(by_fault.items())
    }
    return ReliabilityValidationReport(
        execution_count=len(records),
        overall=overall,
        by_fault_type=fault_slices,
        metric_definitions=(
            "Plan-success calibration metrics use predicted and realized all-artifact final validity.",
            "Task-success calibration metrics use predicted and realized required-artifact task success.",
            "Target-eligible failure rate is the observed required-task failure fraction among runs whose predicted task success meets or exceeds their reliability target.",
            "The Wilson interval is a descriptive binomial interval and ignores dependence among executions; use independent task/repository groups for inferential uncertainty.",
            "False preservation is initially invalid artifacts preserved and still invalid divided by initially invalid artifacts.",
            "Unnecessary recomputation is initially valid artifacts assigned RECOMPUTE divided by initially valid artifacts; it is an action-efficiency proxy, not necessarily waste if recomputation serves another requirement.",
            "False invalidation is initially valid artifacts that end invalid divided by initially valid artifacts.",
            "All metrics are synthetic-run diagnostics. A small observed failure rate or a narrow interval does not certify calibrated or real-world reliability.",
        ),
        calibrated=False,
    )
