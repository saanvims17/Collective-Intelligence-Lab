"""Task-level evaluation of recovery executions and resource costs.

This module evaluates observed post-recovery outcomes supplied by a benchmark
runner. It does not execute agents, infer ground truth, or simulate action
success. Oracle validity labels must be joined by evaluator-side code only.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
from enum import StrEnum
import math
from typing import Iterable

from race.evaluation.statistics import PairedBootstrapResult, PairedMetricObservation, paired_group_bootstrap
from race.recovery.planner import RecoveryAction


class RecoveryMethod(StrEnum):
    PRESERVE_ALL = "preserve_all"
    REGENERATE_ALL = "regenerate_all"
    REACHABILITY_ROLLBACK = "reachability_rollback"
    INDEPENDENT_VALIDITY = "independent_validity"
    EXPECTED_LOSS = "expected_loss"
    RACE = "race"


@dataclass(frozen=True)
class ArtifactRecoveryOutcome:
    """Evaluator-side before/after ground truth for one artifact."""

    artifact_id: str
    initially_valid: bool
    action: RecoveryAction
    finally_valid: bool

    def __post_init__(self) -> None:
        if not self.artifact_id:
            raise ValueError("artifact_id must be non-empty")
        if not isinstance(self.action, RecoveryAction):
            raise ValueError("action must be a RecoveryAction")
        if not isinstance(self.initially_valid, bool) or not isinstance(self.finally_valid, bool):
            raise ValueError("Validity labels must be booleans")


@dataclass(frozen=True)
class RecoveryCost:
    """Non-overlapping cost ledger in one declared currency/unit.

    Token, call, and latency counters are reported separately and are not
    added to monetary/compute cost. Cost fields must not double count the
    same underlying charge.
    """

    llm_cost: float = 0.0
    tool_cost: float = 0.0
    compute_cost: float = 0.0
    verification_cost: float = 0.0
    recomputation_cost: float = 0.0
    recovery_cost: float = 0.0
    compensation_cost: float = 0.0
    human_intervention_cost: float = 0.0
    llm_input_tokens: int = 0
    llm_output_tokens: int = 0
    model_calls: int = 0
    tool_calls: int = 0
    verification_runs: int = 0
    latency_seconds: float = 0.0
    human_interventions: int = 0

    def __post_init__(self) -> None:
        numeric_costs = (
            self.llm_cost, self.tool_cost, self.compute_cost,
            self.verification_cost, self.recomputation_cost,
            self.recovery_cost, self.compensation_cost,
            self.human_intervention_cost, self.latency_seconds,
        )
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 for value in numeric_costs):
            raise ValueError("Costs and latency must be finite and non-negative")
        counters = (
            self.llm_input_tokens, self.llm_output_tokens, self.model_calls,
            self.tool_calls, self.verification_runs, self.human_interventions,
        )
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in counters):
            raise ValueError("Execution counters must be non-negative integers")

    @property
    def total_cost(self) -> float:
        return sum((
            self.llm_cost, self.tool_cost, self.compute_cost,
            self.verification_cost, self.recomputation_cost,
            self.recovery_cost, self.compensation_cost,
            self.human_intervention_cost,
        ))


@dataclass(frozen=True)
class RecoveryRun:
    """One method execution on one paired task/fault/replicate instance."""

    task_id: str
    group_id: str
    replicate_id: str
    method: RecoveryMethod
    fault_types: tuple[str, ...]
    required_artifact_ids: tuple[str, ...]
    artifact_outcomes: tuple[ArtifactRecoveryOutcome, ...]
    cost: RecoveryCost

    def __post_init__(self) -> None:
        if not isinstance(self.method, RecoveryMethod):
            raise ValueError("method must be a RecoveryMethod")
        if not isinstance(self.cost, RecoveryCost):
            raise ValueError("cost must be a RecoveryCost")
        if any(not isinstance(item, str) or not item for item in self.fault_types):
            raise ValueError("fault_types must contain non-empty strings")
        if len(set(self.fault_types)) != len(self.fault_types):
            raise ValueError("fault_types must be unique")
        if not self.task_id or not self.group_id or not self.replicate_id:
            raise ValueError("task_id, group_id, and replicate_id must be non-empty")
        if not self.required_artifact_ids:
            raise ValueError("At least one required artifact is necessary")
        if len(set(self.required_artifact_ids)) != len(self.required_artifact_ids):
            raise ValueError("required_artifact_ids must be unique")
        artifact_ids = [item.artifact_id for item in self.artifact_outcomes]
        if not artifact_ids or any(not item for item in artifact_ids):
            raise ValueError("At least one uniquely identified artifact outcome is required")
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("Artifact outcome IDs must be unique")
        missing = set(self.required_artifact_ids) - set(artifact_ids)
        if missing:
            raise ValueError(f"Required artifacts lack outcomes: {sorted(missing)}")

    @property
    def task_success(self) -> bool:
        by_id = {item.artifact_id: item for item in self.artifact_outcomes}
        return all(by_id[item].finally_valid for item in self.required_artifact_ids)


@dataclass(frozen=True)
class RecoveryMethodSummary:
    method: str
    run_count: int
    task_success_rate: float
    mean_total_cost: float
    median_total_cost: float
    mean_latency_seconds: float
    mean_llm_input_tokens: float
    mean_llm_output_tokens: float
    mean_model_calls: float
    mean_tool_calls: float
    mean_verification_runs: float
    mean_human_interventions: float
    false_preservation_rate: float
    false_invalidation_rate: float
    preservation_ratio: float
    mean_artifacts_per_run: float
    total_cost_components: dict[str, float]


@dataclass(frozen=True)
class RecoveryEvaluationReport:
    run_count: int
    method_summaries: dict[str, RecoveryMethodSummary]
    metric_definitions: tuple[str, ...]
    cost_unit: str

    def to_dict(self) -> dict[str, object]:
        return {
            "run_count": self.run_count,
            "cost_unit": self.cost_unit,
            "method_summaries": {
                key: asdict(value) for key, value in self.method_summaries.items()
            },
            "metric_definitions": list(self.metric_definitions),
        }


@dataclass(frozen=True)
class RecoveryMethodComparison:
    baseline_method: str
    candidate_method: str
    matched_execution_count: int
    task_success_rate_difference: float
    total_cost_difference: float
    task_success_bootstrap: PairedBootstrapResult
    total_cost_bootstrap: PairedBootstrapResult


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def evaluate_recovery_runs(
    runs: Iterable[RecoveryRun], *, cost_unit: str = "declared_cost_unit"
) -> RecoveryEvaluationReport:
    """Aggregate task-level success, artifact decisions, and measured costs."""
    records = tuple(runs)
    if not records:
        raise ValueError("At least one recovery run is required")
    if not cost_unit:
        raise ValueError("cost_unit must be non-empty")

    unique_keys = [
        (item.task_id, item.replicate_id, item.method) for item in records
    ]
    if len(unique_keys) != len(set(unique_keys)):
        raise ValueError("A method may appear only once per task and replicate")

    grouped: dict[RecoveryMethod, list[RecoveryRun]] = defaultdict(list)
    for run in records:
        grouped[run.method].append(run)

    summaries: dict[str, RecoveryMethodSummary] = {}
    cost_fields = (
        "llm_cost", "tool_cost", "compute_cost", "verification_cost",
        "recomputation_cost", "recovery_cost", "compensation_cost",
        "human_intervention_cost",
    )
    for method, method_runs in sorted(grouped.items(), key=lambda pair: pair[0].value):
        total_costs = [run.cost.total_cost for run in method_runs]
        task_successes = [int(run.task_success) for run in method_runs]
        invalid_total = invalid_preserved = 0
        valid_total = valid_lost = valid_preserved = 0
        artifact_count = 0
        for run in method_runs:
            for artifact in run.artifact_outcomes:
                artifact_count += 1
                if artifact.initially_valid:
                    valid_total += 1
                    valid_lost += int(not artifact.finally_valid)
                    valid_preserved += int(
                        artifact.action == RecoveryAction.PRESERVE and artifact.finally_valid
                    )
                else:
                    invalid_total += 1
                    invalid_preserved += int(
                        artifact.action == RecoveryAction.PRESERVE and not artifact.finally_valid
                    )

        count = len(method_runs)
        components = {
            field: sum(getattr(run.cost, field) for run in method_runs)
            for field in cost_fields
        }
        summaries[method.value] = RecoveryMethodSummary(
            method=method.value,
            run_count=count,
            task_success_rate=sum(task_successes) / count,
            mean_total_cost=sum(total_costs) / count,
            median_total_cost=_median(total_costs),
            mean_latency_seconds=sum(run.cost.latency_seconds for run in method_runs) / count,
            mean_llm_input_tokens=sum(run.cost.llm_input_tokens for run in method_runs) / count,
            mean_llm_output_tokens=sum(run.cost.llm_output_tokens for run in method_runs) / count,
            mean_model_calls=sum(run.cost.model_calls for run in method_runs) / count,
            mean_tool_calls=sum(run.cost.tool_calls for run in method_runs) / count,
            mean_verification_runs=sum(run.cost.verification_runs for run in method_runs) / count,
            mean_human_interventions=sum(run.cost.human_interventions for run in method_runs) / count,
            false_preservation_rate=invalid_preserved / invalid_total if invalid_total else 0.0,
            false_invalidation_rate=valid_lost / valid_total if valid_total else 0.0,
            preservation_ratio=valid_preserved / valid_total if valid_total else 0.0,
            mean_artifacts_per_run=artifact_count / count,
            total_cost_components=components,
        )

    return RecoveryEvaluationReport(
        run_count=len(records),
        method_summaries=summaries,
        cost_unit=cost_unit,
        metric_definitions=(
            "Task success: every required artifact is finally valid after recovery.",
            "False preservation: initially invalid artifacts assigned PRESERVE and still invalid, divided by initially invalid artifacts.",
            "False invalidation: initially valid artifacts that are invalid after recovery, divided by initially valid artifacts.",
            "Preservation ratio: initially valid artifacts assigned PRESERVE and still valid, divided by initially valid artifacts.",
            "Total cost: sum of non-overlapping declared cost components; tokens, calls, and latency are separate counters.",
            "Rates are pooled over artifact outcomes within each method; task success and costs are averaged over runs.",
        ),
    )


def compare_recovery_methods(
    runs: Iterable[RecoveryRun],
    *,
    baseline_method: RecoveryMethod,
    candidate_method: RecoveryMethod,
    bootstrap_replicates: int = 5000,
    seed: int = 0,
):
    """Paired task/replicate comparison with uncertainty resampled by group."""
    records = tuple(runs)
    evaluate_recovery_runs(records)
    if baseline_method == candidate_method:
        raise ValueError("baseline_method and candidate_method must differ")
    baseline = {
        (item.task_id, item.replicate_id): item
        for item in records if item.method == baseline_method
    }
    candidate = {
        (item.task_id, item.replicate_id): item
        for item in records if item.method == candidate_method
    }
    common = sorted(set(baseline) & set(candidate))
    if not common:
        raise ValueError("Methods have no matched task/replicate executions")
    group_by_key: dict[tuple[str, str], str] = {}
    for run in records:
        key = (run.task_id, run.replicate_id)
        if key in common:
            previous = group_by_key.setdefault(key, run.group_id)
            if previous != run.group_id:
                raise ValueError("Paired methods disagree on group_id")

    success_rows = []
    cost_rows = []
    for key in common:
        left, right = baseline[key], candidate[key]
        success_rows.append(PairedMetricObservation(
            group_id=group_by_key[key],
            baseline_value=float(left.task_success),
            candidate_value=float(right.task_success),
        ))
        cost_rows.append(PairedMetricObservation(
            group_id=group_by_key[key],
            baseline_value=left.cost.total_cost,
            candidate_value=right.cost.total_cost,
        ))

    success_bootstrap = paired_group_bootstrap(
        success_rows, bootstrap_replicates=bootstrap_replicates,
        seed=seed, higher_is_better=True,
    )
    cost_bootstrap = paired_group_bootstrap(
        cost_rows, bootstrap_replicates=bootstrap_replicates,
        seed=seed, higher_is_better=False,
    )
    return RecoveryMethodComparison(
        baseline_method=baseline_method.value,
        candidate_method=candidate_method.value,
        matched_execution_count=len(common),
        task_success_rate_difference=(
            sum(row.candidate_value - row.baseline_value for row in success_rows)
            / len(success_rows)
        ),
        total_cost_difference=(
            sum(row.candidate_value - row.baseline_value for row in cost_rows)
            / len(cost_rows)
        ),
        task_success_bootstrap=success_bootstrap,
        total_cost_bootstrap=cost_bootstrap,
    )
