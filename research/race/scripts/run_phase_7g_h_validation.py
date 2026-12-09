"""Run Phase 7G-H state-dependent recovery validation on the fixed held-out split.

Run from the repository root with the CIL Python environment active:
    python -m pytest research/race/tests -v
    python research/race/scripts/run_phase_7g_h_validation.py

The output directory is unique and is never overwritten.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from enum import Enum
import json
import math
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT / "research" / "race" / "src"))

from race.evaluation.integrity import audit_benchmark_dataset
from race.evaluation.recovery import (
    RecoveryMethod,
    compare_recovery_methods,
    evaluate_recovery_runs,
)
from race.evaluation.reliability import evaluate_conditioned_reliability
from race.evaluation.recovery_diagnostics import build_recovery_diagnostics
from race.recovery.posterior_transition import PosteriorTransitionRecoveryOptimizer
from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.recovery_runner import run_controlled_recovery


OUTPUT_ROOT = REPOSITORY_ROOT / "research" / "race" / "outputs"
SEEDS = range(1000, 1200)
SPLIT_SEED = 2026
BOOTSTRAP_REPLICATES = 2000
MINIMUM_TEST_GROUPS = 30


def _json_default(value: object) -> object:
    if isinstance(value, Enum):
        return value.value
    if hasattr(value, "to_dict"):
        return value.to_dict()
    raise TypeError(f"Cannot JSON-serialize {type(value).__name__}")


def _task_reliability_report(conditioned):
    predictions = [
        item.predicted_task_success_probability for item in conditioned
    ]
    outcomes = [int(item.run.task_success) for item in conditioned]
    targets = [item.reliability_target for item in conditioned]
    if any(value is None for value in predictions + targets):
        raise ValueError("Conditioned executions must contain task predictions and targets")
    if any(not math.isfinite(value) or not 0.0 <= value <= 1.0 for value in predictions):
        raise ValueError("Task predictions must be finite probabilities")
    if any(not math.isfinite(value) or not 0.0 < value <= 1.0 for value in targets):
        raise ValueError("Reliability targets must be finite probabilities in (0, 1]")

    count = len(conditioned)
    eligible = [
        index for index, prediction in enumerate(predictions)
        if prediction >= targets[index]
    ]
    failures = sum(1 - outcomes[index] for index in eligible)
    epsilon = 1e-12
    mean_prediction = sum(predictions) / count
    observed_rate = sum(outcomes) / count
    return {
        "metric_scope": "required_artifact_task_success",
        "execution_count": count,
        "mean_predicted_task_success_probability": mean_prediction,
        "realized_task_success_rate": observed_rate,
        "absolute_calibration_gap": abs(mean_prediction - observed_rate),
        "brier_score": sum(
            (prediction - outcome) ** 2
            for prediction, outcome in zip(predictions, outcomes)
        ) / count,
        "log_loss": -sum(
            outcome * math.log(max(epsilon, prediction))
            + (1 - outcome) * math.log(max(epsilon, 1 - prediction))
            for prediction, outcome in zip(predictions, outcomes)
        ) / count,
        "mean_reliability_target": sum(targets) / count,
        "target_eligible_count": len(eligible),
        "target_eligible_failures": failures,
        "target_eligible_failure_rate": failures / len(eligible) if eligible else 0.0,
        "interpretation": [
            "Task success is evaluated only over required artifacts (final_result in this benchmark).",
            "All-artifact plan reliability is reported separately in conditioned_reliability.json.",
            "These are synthetic posterior-model diagnostics, not calibration certificates or real-world reliability guarantees.",
            "Per-execution observations are clustered by workflow-seed group; use the paired group bootstrap for inferential comparisons.",
        ],
    }


def main() -> None:
    dataset = generate_benchmark_dataset(
        seeds=SEEDS,
        max_faults_per_scenario=2,
        include_clean_control=True,
        split_seed=SPLIT_SEED,
    )
    integrity = audit_benchmark_dataset(dataset)
    if not integrity.passed:
        raise RuntimeError(
            "Benchmark integrity audit failed: " + "; ".join(integrity.issues)
        )

    test_scenarios = tuple(
        scenario for scenario in dataset.scenarios if scenario.split == "test"
    )
    test_groups = {scenario.group_id for scenario in test_scenarios}
    if len(test_groups) < MINIMUM_TEST_GROUPS:
        raise RuntimeError(
            f"Only {len(test_groups)} independent test groups; "
            f"at least {MINIMUM_TEST_GROUPS} are required."
        )
    if not test_scenarios:
        raise RuntimeError("The generated benchmark has no held-out test scenarios")

    executions = run_controlled_recovery(
        test_scenarios,
        methods=(RecoveryMethod.RACE, RecoveryMethod.CONDITIONED_RACE),
        reliability_target=0.90,
    )
    conditioned = tuple(
        item for item in executions
        if item.run.method == RecoveryMethod.CONDITIONED_RACE
    )
    all_artifact_reliability = evaluate_conditioned_reliability(conditioned)
    task_reliability = _task_reliability_report(conditioned)
    method_report = evaluate_recovery_runs(item.run for item in executions)
    paired_comparison = compare_recovery_methods(
        (item.run for item in executions),
        baseline_method=RecoveryMethod.RACE,
        candidate_method=RecoveryMethod.CONDITIONED_RACE,
        bootstrap_replicates=BOOTSTRAP_REPLICATES,
        seed=SPLIT_SEED,
    )

    action_diagnostics = build_recovery_diagnostics(
        (item.run for item in executions),
        baseline_method=RecoveryMethod.RACE,
        candidate_method=RecoveryMethod.CONDITIONED_RACE,
        bootstrap_replicates=BOOTSTRAP_REPLICATES,
        seed=SPLIT_SEED,
    )

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    run_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = OUTPUT_ROOT / f"phase_7g_h_5_{dataset.dataset_id}_{run_stamp}"
    run_dir.mkdir(parents=False, exist_ok=False)

    payloads = {
        "benchmark_integrity.json": integrity.to_dict(),
        "conditioned_all_artifact_reliability.json": all_artifact_reliability.to_dict(),
        "conditioned_task_reliability.json": task_reliability,
        "method_summary.json": method_report.to_dict(),
        "paired_race_comparison.json": asdict(paired_comparison),
        "action_level_diagnostics.json": action_diagnostics,
        "experiment_manifest.json": {
            "phase": "7G-H",
            "diagnostic_extension": "7G-H.5",
            "dataset_id": dataset.dataset_id,
            "generator_version": dataset.generator_version,
            "split_seed": SPLIT_SEED,
            "seed_start_inclusive": SEEDS.start,
            "seed_stop_exclusive": SEEDS.stop,
            "scenario_count_total": len(dataset.scenarios),
            "test_scenario_count": len(test_scenarios),
            "test_group_count": len(test_groups),
            "methods": [
                RecoveryMethod.RACE.value,
                RecoveryMethod.CONDITIONED_RACE.value,
            ],
            "conditioned_policy_version": "posterior-conditioned-race-0.2.0",
            "transition_optimizer_version": PosteriorTransitionRecoveryOptimizer.VERSION,
            "reliability_target": 0.90,
            "bootstrap_replicates": BOOTSTRAP_REPLICATES,
            "bootstrap_seed": SPLIT_SEED,
            "comparison_protocol": "Same fixed held-out scenarios, same group IDs, same task semantics and cost ledger as Phase 7G-G.",
            "synthetic_model_limitations": [
                "Single fixed ten-artifact workflow topology",
                "Marker-visible fault evidence",
                "Hand-authored priors, CPTs, and verifier quality",
                "Deterministic recomputation success conditional on valid semantic prerequisites",
                "Synthetic direct action costs",
                "No stochastic recomputation failure, real execution, calibration, or real-world reliability claim",
            ],
        },
    }
    for filename, payload in payloads.items():
        (run_dir / filename).write_text(
            json.dumps(payload, indent=2, sort_keys=True, default=_json_default) + "\n",
            encoding="utf-8",
        )

    print(f"Dataset: {dataset.dataset_id}")
    print(f"Test scenarios: {len(test_scenarios)}")
    print(f"Independent test groups: {len(test_groups)}")
    print(f"Conditioned executions: {len(conditioned)}")
    print(
        "Mean predicted task success: "
        f"{task_reliability['mean_predicted_task_success_probability']:.6f}"
    )
    print(
        "Realized task success rate: "
        f"{task_reliability['realized_task_success_rate']:.6f}"
    )
    print(
        "Mean predicted all-artifact plan success: "
        f"{all_artifact_reliability.overall.mean_predicted_plan_success:.6f}"
    )
    print(
        "Realized all-artifact plan success rate: "
        f"{all_artifact_reliability.overall.realized_plan_success_rate:.6f}"
    )
    print(f"Mean conditioned cost: {all_artifact_reliability.overall.mean_total_cost:.6f}")
    print(
        "Paired task-success difference (conditioned - RACE): "
        f"{paired_comparison.task_success_rate_difference:.6f}"
    )
    print(
        "Paired cost difference (conditioned - RACE): "
        f"{paired_comparison.total_cost_difference:.6f}"
    )
    print(f"Results: {run_dir}")


if __name__ == "__main__":
    main()
