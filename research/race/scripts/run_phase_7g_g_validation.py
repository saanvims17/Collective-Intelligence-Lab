"""Run the predeclared Phase 7G-G held-out reliability pilot.

Run from the repository root with the CIL Python environment active:
    python -m pytest research/race/tests -v
    python research/race/scripts/run_phase_7g_g_validation.py
"""
from __future__ import annotations

from dataclasses import asdict
from enum import Enum
import json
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
from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.recovery_runner import run_controlled_recovery


OUTPUT_ROOT = REPOSITORY_ROOT / "research" / "race" / "outputs"
SEEDS = range(1000, 1160)
SPLIT_SEED = 2026
BOOTSTRAP_REPLICATES = 2000
MINIMUM_TEST_GROUPS = 30


def _json_default(value: object) -> object:
    if isinstance(value, Enum):
        return value.value
    if hasattr(value, "to_dict"):
        return value.to_dict()
    raise TypeError(f"Cannot JSON-serialize {type(value).__name__}")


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
            "Benchmark integrity audit failed: "
            + "; ".join(integrity.issues)
        )

    test_scenarios = tuple(
        scenario for scenario in dataset.scenarios if scenario.split == "test"
    )
    test_groups = {scenario.group_id for scenario in test_scenarios}
    if len(test_groups) < MINIMUM_TEST_GROUPS:
        raise RuntimeError(
            f"Only {len(test_groups)} independent test groups; "
            f"at least {MINIMUM_TEST_GROUPS} are required for this pilot."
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
    reliability_report = evaluate_conditioned_reliability(conditioned)
    method_report = evaluate_recovery_runs(
        item.run for item in executions
    )
    paired_comparison = compare_recovery_methods(
        (item.run for item in executions),
        baseline_method=RecoveryMethod.RACE,
        candidate_method=RecoveryMethod.CONDITIONED_RACE,
        bootstrap_replicates=BOOTSTRAP_REPLICATES,
        seed=SPLIT_SEED,
    )

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    run_dir = OUTPUT_ROOT / f"phase_7g_g_{dataset.dataset_id}"
    run_dir.mkdir(parents=False, exist_ok=False)

    payloads = {
        "benchmark_integrity.json": integrity.to_dict(),
        "conditioned_reliability.json": reliability_report.to_dict(),
        "method_summary.json": method_report.to_dict(),
        "paired_race_comparison.json": asdict(paired_comparison),
        "experiment_manifest.json": {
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
            "reliability_target": 0.90,
            "bootstrap_replicates": BOOTSTRAP_REPLICATES,
            "bootstrap_seed": SPLIT_SEED,
            "synthetic_model_limitations": [
                "Single fixed ten-artifact workflow topology",
                "Marker-visible fault evidence",
                "Hand-authored priors, CPTs, and verifier quality",
                "Deterministic synthetic action outcomes and costs",
                "No calibration or real-world reliability claim",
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
    print(f"Mean predicted plan success: {reliability_report.overall.mean_predicted_plan_success:.6f}")
    print(f"Realized plan success rate: {reliability_report.overall.realized_plan_success_rate:.6f}")
    print(f"Target-eligible failure rate: {reliability_report.overall.target_eligible_failure_rate:.6f}")
    print(f"Mean conditioned cost: {reliability_report.overall.mean_total_cost:.6f}")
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
