"""Audited, reproducible runner for the RACE v2 counterfactual suite."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
from typing import Any

from race.v2.counterfactuals import (
    COUNTERFACTUAL_SCENARIO_IDS,
    build_counterfactual_scenarios,
)
from race.v2.experiment import METHODS, run_paired_experiment


DEFAULT_MASTER_SEED = 20261210
DEFAULT_SAMPLES_PER_PLAN = 5_000


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _group_summary(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"group_count": 0, "mean": None, "standard_error": None,
                "ci95_low": None, "ci95_high": None}
    mean = statistics.fmean(values)
    if len(values) < 2:
        return {"group_count": len(values), "mean": mean, "standard_error": None,
                "ci95_low": None, "ci95_high": None}
    se = statistics.stdev(values) / math.sqrt(len(values))
    return {"group_count": len(values), "mean": mean, "standard_error": se,
            "ci95_low": mean - 1.96 * se, "ci95_high": mean + 1.96 * se}


def _paired_comparisons(records: list[dict[str, Any]]) -> dict[str, Any]:
    by_key = {(row["scenario_id"], row["method"]): row for row in records}
    scenario_ids = sorted({row["scenario_id"] for row in records})
    comparisons: dict[str, Any] = {}
    reference_method = "joint_stochastic_race"
    for method in METHODS:
        rows = []
        group_differences: dict[str, list[float]] = {}
        for scenario_id in scenario_ids:
            candidate = by_key[(scenario_id, method)]
            reference = by_key[(scenario_id, reference_method)]
            difference = None
            if (
                candidate["reference_feasible"] is True
                and reference["reference_feasible"] is True
            ):
                difference = candidate["direct_cost"] - reference["direct_cost"]
                group_differences.setdefault(candidate["group_id"], []).append(difference)
            rows.append({
                "scenario_id": scenario_id,
                "group_id": candidate["group_id"],
                "candidate_method": method,
                "reference_method": reference_method,
                "candidate_reference_feasible": candidate["reference_feasible"],
                "race_reference_feasible": reference["reference_feasible"],
                "direct_cost_difference_vs_race": difference,
            })
        group_means = [statistics.fmean(values) for values in group_differences.values()]
        comparisons[method] = {
            "reference_method": reference_method,
            "paired_scenario_records": rows,
            "group_level_mean_cost_difference": _group_summary(group_means),
            "interpretation": (
                "Positive values mean the candidate costs more than joint stochastic RACE; "
                "negative values mean it costs less. Only pairs feasible under the evaluator "
                "reference model are included."
            ),
        }
    return comparisons


def _audit(result: dict[str, Any]) -> dict[str, Any]:
    scenarios = result["scenario_manifest"]
    records = result["scenario_results"]
    scenario_ids = [item["scenario_id"] for item in scenarios]
    expected_pairs = {(scenario_id, method) for scenario_id in COUNTERFACTUAL_SCENARIO_IDS
                      for method in METHODS}
    observed_pairs = {(item["scenario_id"], item["method"]) for item in records}
    issues: list[str] = []
    if tuple(scenario_ids) != COUNTERFACTUAL_SCENARIO_IDS:
        issues.append("scenario manifest IDs/order differ from the declared registry")
    if len(scenarios) != 10 or len({item["group_id"] for item in scenarios}) != 8:
        issues.append("expected ten scenario instances across eight counterfactual groups")
    if len(records) != 50:
        issues.append(f"expected 50 scenario-method rows, found {len(records)}")
    if observed_pairs != expected_pairs:
        issues.append("scenario-method matrix is incomplete or contains unexpected pairs")
    if len(records) != len(observed_pairs):
        issues.append("duplicate scenario-method rows detected")

    scenario_by_id = {item["scenario_id"]: item for item in scenarios}
    for row in records:
        if row["selected_actions"] is not None:
            expected_artifacts = set(scenario_by_id[row["scenario_id"]]["graph"]["artifact_ids"])
            if set(row["selected_actions"]) != expected_artifacts:
                issues.append(f"incomplete action map for {row['scenario_id']} / {row['method']}")
        for field in ("planner_predicted_reliability", "reference_predicted_reliability"):
            metrics = row[field]
            if metrics is not None and any(
                not math.isfinite(value) or not 0.0 <= value <= 1.0
                for value in metrics.values()
            ):
                issues.append(f"invalid probability metric in {row['scenario_id']} / {row['method']}")

    row_map = {(row["scenario_id"], row["method"]): row for row in records}
    cf03 = row_map.get(("CF-03-correlated-recovery", "recompute_all"))
    if cf03 is None or cf03["reference_predicted_reliability"] is None or not math.isclose(
        cf03["reference_predicted_reliability"]["all_artifacts"], 0.88309,
        rel_tol=0.0, abs_tol=1e-10
    ):
        issues.append("CF-03 shared-context analytic joint-success check failed")

    cf08_corr = row_map.get(("CF-08-correlated-belief", "preserve_all"))
    cf08_ind = row_map.get(("CF-08-independent-belief", "preserve_all"))
    if (
        cf08_corr is None or cf08_ind is None
        or cf08_corr["reference_predicted_reliability"] is None
        or cf08_ind["reference_predicted_reliability"] is None
        or not math.isclose(cf08_corr["reference_predicted_reliability"]["all_artifacts"], 0.90, abs_tol=1e-10)
        or not math.isclose(cf08_ind["reference_predicted_reliability"]["all_artifacts"], 0.81, abs_tol=1e-10)
    ):
        issues.append("CF-08 same-marginal/different-joint-belief check failed")

    cf04 = next((item for item in scenarios if item["scenario_id"] == "CF-04-upstream-corruption"), None)
    if cf04 is None:
        issues.append("CF-04 scenario missing")
    else:
        observed = cf04["policy_visible"]["observed_joint_belief"]
        reference = cf04["evaluator_only"]["reference_joint_belief"]
        observed_e = sum(item["probability"] for item in observed if item["state"][0])
        reference_e = sum(item["probability"] for item in reference if item["state"][0])
        if not (observed_e > reference_e and math.isclose(observed_e, 0.95, abs_tol=1e-10)
                and math.isclose(reference_e, 0.80, abs_tol=1e-10)):
            issues.append("CF-04 observed/reference hidden-corruption mismatch check failed")

    cf07 = row_map.get(("CF-07-infeasible", "joint_stochastic_race"))
    if cf07 is None or cf07["planner_status"] != "infeasible" or cf07["selected_actions"] is not None:
        issues.append("CF-07 must be recorded as infeasible without a fabricated plan")

    return {
        "schema_version": "race-v2-counterfactual-integrity-0.1.0",
        "passed": not issues,
        "scenario_count": len(scenarios),
        "counterfactual_group_count": len({item["group_id"] for item in scenarios}),
        "method_count": len(METHODS),
        "scenario_method_row_count": len(records),
        "checks": {
            "complete_scenario_registry": tuple(scenario_ids) == COUNTERFACTUAL_SCENARIO_IDS,
            "complete_paired_matrix": observed_pairs == expected_pairs and len(records) == len(observed_pairs),
            "valid_probability_ranges": not any("invalid probability metric" in item for item in issues),
            "cf03_shared_context_analytic": not any("CF-03" in item for item in issues),
            "cf04_hidden_corruption_mismatch": not any("CF-04" in item for item in issues),
            "cf07_explicit_infeasibility": not any("CF-07" in item for item in issues),
            "cf08_joint_belief_analytic": not any("CF-08" in item for item in issues),
        },
        "issues": issues,
        "limitations": [
            "All scenario probabilities and recovery reliabilities are synthetic design parameters.",
            "Monte Carlo outcomes are sampled from the evaluator model, not external ground truth.",
            "Eight conceptual groups are too few for strong population-level statistical claims.",
            "The optimizer minimizes direct action cost only; stochastic failure, interaction, and side-effect costs are not yet optimized.",
        ],
    }


def run_counterfactual_benchmark(
    *,
    master_seed: int = DEFAULT_MASTER_SEED,
    samples_per_plan: int = DEFAULT_SAMPLES_PER_PLAN,
) -> dict[str, Any]:
    """Execute all five methods on the ten registered counterfactual instances."""
    scenarios = build_counterfactual_scenarios()
    experiment = run_paired_experiment(
        scenarios,
        master_seed=master_seed,
        samples_per_plan=samples_per_plan,
        methods=METHODS,
    )
    comparisons = _paired_comparisons(experiment["scenario_results"])
    by_group: dict[str, Any] = {}
    for method in METHODS:
        by_group[method] = {}
        for group_id in sorted({item.group_id for item in scenarios}):
            rows = [
                item for item in experiment["scenario_results"]
                if item["method"] == method and item["group_id"] == group_id
            ]
            feasible = [item for item in rows if item["reference_feasible"] is True]
            by_group[method][group_id] = {
                "scenario_count": len(rows),
                "reference_feasible_count": len(feasible),
                "mean_direct_cost": (
                    statistics.fmean(item["direct_cost"] for item in feasible)
                    if feasible else None
                ),
                "mean_cost_regret": (
                    statistics.fmean(item["cost_regret"] for item in feasible
                                     if item["cost_regret"] is not None)
                    if any(item["cost_regret"] is not None for item in feasible) else None
                ),
            }

    cf03 = next(item for item in scenarios if item.scenario_id == "CF-03-correlated-recovery")
    context_states = tuple(cf03.execution_context)
    p_healthy = next(item.probability for item in context_states if item.name == "healthy")
    p_degraded = next(item.probability for item in context_states if item.name == "degraded")
    p_h = cf03.recompute_reliability.success_probability("A", "healthy")
    p_d = cf03.recompute_reliability.success_probability("A", "degraded")
    shared_both_success = p_healthy * p_h**2 + p_degraded * p_d**2
    marginal_success = p_healthy * p_h + p_degraded * p_d
    correlation_diagnostics = {
        "cf03": {
            "shared_context_joint_success": shared_both_success,
            "independent_outcomes_joint_success_with_same_marginals": marginal_success**2,
            "joint_success_difference": shared_both_success - marginal_success**2,
            "shared_context_joint_failure": p_healthy * (1-p_h)**2 + p_degraded * (1-p_d)**2,
            "independent_outcomes_joint_failure_with_same_marginals": (1-marginal_success)**2,
            "interpretation": "Compares shared latent execution context with an arithmetic independence approximation; the latter is diagnostic, not an implemented method.",
        },
        "cf08": {
            "correlated_initial_all_valid_probability": 0.90,
            "independent_initial_all_valid_probability": 0.81,
            "artifact_marginal_validity_each": 0.90,
            "interpretation": "Initial artifact-state dependence differs while each artifact marginal is held fixed.",
        },
    }

    output = {
        "manifest": {
            **experiment["manifest"],
            "benchmark": "RACE v2 CF-01 to CF-08",
            "benchmark_schema_version": "race-v2-counterfactual-benchmark-0.1.0",
            "scenario_registry": list(COUNTERFACTUAL_SCENARIO_IDS),
            "scenario_groups": 8,
            "methods": list(METHODS),
            "all_inputs_synthetic": True,
        },
        "scenario_manifest": experiment["scenario_manifest"],
        "scenario_results": experiment["scenario_results"],
        "method_summaries": experiment["method_summaries"],
        "group_summaries": by_group,
        "paired_comparisons_vs_joint_race": comparisons,
        "correlation_diagnostics": correlation_diagnostics,
    }
    output["integrity_report"] = _audit(output)
    output["integrity_report"]["content_sha256"] = hashlib.sha256(
        _canonical_json({
            "manifest": output["manifest"],
            "scenario_manifest": output["scenario_manifest"],
            "scenario_results": output["scenario_results"],
        }).encode("utf-8")
    ).hexdigest()
    return output


def benchmark_artifacts(result: dict[str, Any]) -> dict[str, Any]:
    """Return the five persistable JSON artifacts for one completed run."""
    return {
        "raw_results.json": {
            "manifest": result["manifest"],
            "scenario_results": result["scenario_results"],
        },
        "scenario_manifest.json": result["scenario_manifest"],
        "summary.json": {
            "method_summaries": result["method_summaries"],
            "group_summaries": result["group_summaries"],
            "correlation_diagnostics": result["correlation_diagnostics"],
        },
        "paired_comparisons.json": result["paired_comparisons_vs_joint_race"],
        "integrity_report.json": result["integrity_report"],
    }
