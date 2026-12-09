"""Paired artifact-level and action-level diagnostics for recovery experiments."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Iterable

from race.evaluation.statistics import PairedMetricObservation, paired_group_bootstrap
from race.evaluation.recovery import RecoveryRun
from race.recovery.planner import RecoveryAction


def build_recovery_diagnostics(
    runs: Iterable[RecoveryRun],
    *,
    baseline_method,
    candidate_method,
    bootstrap_replicates: int = 2000,
    seed: int = 0,
) -> dict[str, object]:
    """Return artifact audits and paired all-artifact/cost comparisons.

    Pairing is by (task_id, replicate_id); uncertainty is resampled by group.
    Artifact diagnostics are evaluator-side and must never be passed to policies.
    """
    records = tuple(runs)
    if not records:
        raise ValueError("At least one recovery run is required")
    if baseline_method == candidate_method:
        raise ValueError("Comparison methods must differ")

    indexed = {}
    group_by_key = {}
    for run in records:
        key = (run.task_id, run.replicate_id, run.method)
        if key in indexed:
            raise ValueError(f"Duplicate method execution for {key}")
        indexed[key] = run
        pair_key = (run.task_id, run.replicate_id)
        previous = group_by_key.setdefault(pair_key, run.group_id)
        if previous != run.group_id:
            raise ValueError(f"Paired methods disagree on group_id for {pair_key}")

    baseline = {(run.task_id, run.replicate_id): run for run in records if run.method == baseline_method}
    candidate = {(run.task_id, run.replicate_id): run for run in records if run.method == candidate_method}
    common = sorted(set(baseline) & set(candidate))
    if not common:
        raise ValueError("Methods have no matched task/replicate executions")

    artifact_aggregate: dict[str, dict[str, object]] = defaultdict(
        lambda: {
            "outcome_count": 0, "initially_valid_count": 0,
            "initially_invalid_count": 0, "finally_valid_count": 0,
            "action_counts": Counter(), "false_preserved_count": 0,
            "valid_recomputed_count": 0, "valid_preserved_count": 0,
        }
    )
    cost_rows, task_rows, all_artifact_rows = [], [], []
    group_costs: dict[str, list[float]] = defaultdict(list)

    for key in common:
        left, right = baseline[key], candidate[key]
        left_by_id = {item.artifact_id: item for item in left.artifact_outcomes}
        right_by_id = {item.artifact_id: item for item in right.artifact_outcomes}
        if set(left_by_id) != set(right_by_id):
            raise ValueError(f"Paired methods have different artifact sets for {key}")
        group_id = left.group_id
        group_costs[group_id].append(right.cost.total_cost - left.cost.total_cost)
        cost_rows.append(PairedMetricObservation(group_id, left.cost.total_cost, right.cost.total_cost))
        task_rows.append(PairedMetricObservation(group_id, float(left.task_success), float(right.task_success)))
        left_all = all(item.finally_valid for item in left.artifact_outcomes)
        right_all = all(item.finally_valid for item in right.artifact_outcomes)
        all_artifact_rows.append(PairedMetricObservation(group_id, float(left_all), float(right_all)))

        for artifact_id in sorted(left_by_id):
            for method, outcome in ((baseline_method.value, left_by_id[artifact_id]),
                                    (candidate_method.value, right_by_id[artifact_id])):
                entry = artifact_aggregate[f"{method}:{artifact_id}"]
                entry["outcome_count"] += 1
                entry["action_counts"][outcome.action.value] += 1
                entry["finally_valid_count"] += int(outcome.finally_valid)
                if outcome.initially_valid:
                    entry["initially_valid_count"] += 1
                    entry["valid_preserved_count"] += int(
                        outcome.action == RecoveryAction.PRESERVE and outcome.finally_valid
                    )
                    entry["valid_recomputed_count"] += int(outcome.action == RecoveryAction.RECOMPUTE)
                else:
                    entry["initially_invalid_count"] += 1
                    entry["false_preserved_count"] += int(
                        outcome.action == RecoveryAction.PRESERVE and not outcome.finally_valid
                    )

    def bootstrap(rows, higher_is_better):
        return paired_group_bootstrap(
            rows, bootstrap_replicates=bootstrap_replicates,
            seed=seed, higher_is_better=higher_is_better,
        ).__dict__

    artifact_report = {}
    for key, entry in sorted(artifact_aggregate.items()):
        valid_count = int(entry["initially_valid_count"])
        invalid_count = int(entry["initially_invalid_count"])
        artifact_report[key] = {
            **{name: value for name, value in entry.items() if name != "action_counts"},
            "action_counts": dict(entry["action_counts"]),
            "false_preservation_rate": entry["false_preserved_count"] / invalid_count if invalid_count else None,
            "valid_recomputation_rate": entry["valid_recomputed_count"] / valid_count if valid_count else None,
            "valid_preservation_rate": entry["valid_preserved_count"] / valid_count if valid_count else None,
            "final_validity_rate": entry["finally_valid_count"] / entry["outcome_count"],
        }

    group_cost_report = [
        {"group_id": group_id, "matched_execution_count": len(values),
         "mean_candidate_minus_baseline_cost": sum(values) / len(values)}
        for group_id, values in sorted(group_costs.items())
    ]
    return {
        "baseline_method": baseline_method.value,
        "candidate_method": candidate_method.value,
        "matched_execution_count": len(common),
        "independent_group_count": len(group_costs),
        "all_artifact_success": {
            "baseline_rate": sum(row.baseline_value for row in all_artifact_rows) / len(all_artifact_rows),
            "candidate_rate": sum(row.candidate_value for row in all_artifact_rows) / len(all_artifact_rows),
            "candidate_minus_baseline_difference": sum(row.candidate_value-row.baseline_value for row in all_artifact_rows) / len(all_artifact_rows),
            "paired_group_bootstrap_95": bootstrap(all_artifact_rows, True),
        },
        "task_success": {
            "candidate_minus_baseline_difference": sum(row.candidate_value-row.baseline_value for row in task_rows) / len(task_rows),
            "paired_group_bootstrap_95": bootstrap(task_rows, True),
        },
        "total_cost": {
            "candidate_minus_baseline_difference": sum(row.candidate_value-row.baseline_value for row in cost_rows) / len(cost_rows),
            "paired_group_bootstrap_95": bootstrap(cost_rows, False),
            "group_level_differences": group_cost_report,
            "unique_group_mean_differences": sorted({round(item["mean_candidate_minus_baseline_cost"], 12) for item in group_cost_report}),
        },
        "artifact_action_audit": artifact_report,
        "interpretation_notes": [
            "All-artifact success requires every observed artifact to be finally valid.",
            "False preservation counts initially invalid artifacts assigned PRESERVE that remain invalid.",
            "Valid recomputation is an action-selection proxy, not proof of unnecessary work.",
            "Artifact-level rates are descriptive; inferential intervals resample independent groups.",
            "Only matched task/replicate executions contribute to paired comparisons.",
        ],
    }
