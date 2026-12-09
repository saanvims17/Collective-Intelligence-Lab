"""Run the Phase 7G-I paired objective-scope comparison.

Run from the repository root:
    python research/race/scripts/run_phase_7g_i_objective_comparison.py

All objective conditions use the same held-out scenario objects, required-task
success definition, posterior assumptions, action costs, and reliability target.
Only the declared objective artifact set changes.
"""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from enum import Enum
import json
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT / "research" / "race" / "src"))

from race.evaluation.integrity import audit_benchmark_dataset
from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.objective_scope import (
    OBJECTIVE_SCOPE_CONFIGS,
    compare_objective_scopes,
    run_objective_scope_experiment,
    summarize_objective_scopes,
)


OUTPUT_ROOT = REPOSITORY_ROOT / "research" / "race" / "outputs"
SEEDS = range(1000, 1200)
SPLIT_SEED = 2026
RELIABILITY_TARGET = 0.90
BOOTSTRAP_REPLICATES = 2000


def _json_default(value: object) -> object:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return asdict(value)
    if hasattr(value, "to_dict"):
        return value.to_dict()
    raise TypeError(f"Cannot JSON-serialize {type(value).__name__}")


def _assert_matched_design(records, expected_scenario_keys):
    by_scope = {
        scope_id: [
            item for item in records if item.scope_id == scope_id
        ]
        for scope_id in OBJECTIVE_SCOPE_CONFIGS
    }
    for scope_id, scoped in by_scope.items():
        keys = {
            (item.execution.run.task_id, item.execution.run.replicate_id)
            for item in scoped
        }
        if keys != expected_scenario_keys:
            raise RuntimeError(
                f"{scope_id} does not contain the exact expected scenario/replicate set"
            )
        if any(
            item.execution.run.required_artifact_ids != ("final_result",)
            for item in scoped
        ):
            raise RuntimeError(
                "Canonical task-success definition changed across objective conditions"
            )
        expected_objective = OBJECTIVE_SCOPE_CONFIGS[scope_id]
        if any(item.objective_artifact_ids != expected_objective for item in scoped):
            raise RuntimeError(f"{scope_id} objective artifact definition drifted")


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
    if not test_scenarios:
        raise RuntimeError("The generated benchmark has no held-out test scenarios")
    if len(test_groups) < 30:
        raise RuntimeError(
            f"Only {len(test_groups)} independent test groups; at least 30 are required"
        )

    records = run_objective_scope_experiment(
        test_scenarios,
        reliability_target=RELIABILITY_TARGET,
    )
    expected_keys = {
        (f"synthetic-task-{scenario.seed:08d}", "rep-0")
        for scenario in test_scenarios
    }
    _assert_matched_design(records, expected_keys)

    summaries = summarize_objective_scopes(records)
    comparisons = {
        "TASK_ONLY__vs__CRITICAL_SCOPE": asdict(compare_objective_scopes(
            records,
            baseline_scope_id="TASK_ONLY",
            candidate_scope_id="CRITICAL_SCOPE",
            bootstrap_replicates=BOOTSTRAP_REPLICATES,
            seed=SPLIT_SEED,
        )),
        "CRITICAL_SCOPE__vs__FULL_RESTORATION": asdict(compare_objective_scopes(
            records,
            baseline_scope_id="CRITICAL_SCOPE",
            candidate_scope_id="FULL_RESTORATION",
            bootstrap_replicates=BOOTSTRAP_REPLICATES,
            seed=SPLIT_SEED + 1,
        )),
    }

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = OUTPUT_ROOT / f"phase_7g_i_{dataset.dataset_id}_{stamp}"
    run_dir.mkdir(parents=False, exist_ok=False)

    manifest = {
        "phase": "7G-I",
        "dataset_id": dataset.dataset_id,
        "generator_version": dataset.generator_version,
        "split_seed": SPLIT_SEED,
        "seed_start_inclusive": SEEDS.start,
        "seed_stop_exclusive": SEEDS.stop,
        "scenario_count_total": len(dataset.scenarios),
        "test_scenario_count": len(test_scenarios),
        "test_group_count": len(test_groups),
        "conditions": {
            key: list(value) for key, value in OBJECTIVE_SCOPE_CONFIGS.items()
        },
        "canonical_task_success_definition": {
            "required_artifact_ids": ["final_result"],
            "definition": "All canonical required artifacts are finally valid.",
        },
        "shared_parameters": {
            "reliability_target": RELIABILITY_TARGET,
            "conditioned_strategy_kwargs": {},
            "action_cost_ledger": "Existing controlled synthetic runner defaults",
            "posterior_assumptions": "Existing conditioned strategy defaults",
            "scenario_order": "Identical in all three objective conditions",
            "replicate_id": "rep-0",
        },
        "bootstrap": {
            "unit": "independent workflow-seed group",
            "replicates": BOOTSTRAP_REPLICATES,
            "seeds": {
                "TASK_ONLY__vs__CRITICAL_SCOPE": SPLIT_SEED,
                "CRITICAL_SCOPE__vs__FULL_RESTORATION": SPLIT_SEED + 1,
            },
        },
        "interpretation_limits": [
            "Changing objective scope may change selected actions and therefore realized outcomes; it does not change the task-success event definition.",
            "Objective success rates are not directly comparable across scopes because the artifact sets differ.",
            "The experiment uses hand-authored synthetic posterior assumptions and deterministic synthetic recovery transitions.",
            "Results do not establish real-world reliability, calibration, or generalization.",
        ],
    }

    payloads = {
        "benchmark_integrity.json": integrity.to_dict(),
        "experiment_manifest.json": manifest,
        "objective_scope_summaries.json": [asdict(item) for item in summaries],
        "paired_scope_comparisons.json": comparisons,
        "raw_objective_scope_executions.json": [
            asdict(item) for item in records
        ],
    }
    for filename, payload in payloads.items():
        (run_dir / filename).write_text(
            json.dumps(payload, indent=2, sort_keys=True, default=_json_default) + "\n",
            encoding="utf-8",
        )

    print(f"Dataset: {dataset.dataset_id}")
    print(f"Held-out scenarios: {len(test_scenarios)}")
    print(f"Independent test groups: {len(test_groups)}")
    for summary in summaries:
        print(
            f"{summary.scope_id}: task_success={summary.task_success_rate:.4f}, "
            f"objective_success={summary.objective_success_rate:.4f}, "
            f"all_artifact_success={summary.all_artifact_success_rate:.4f}, "
            f"mean_cost={summary.mean_total_cost:.4f}"
        )
    for label, comparison in comparisons.items():
        print(
            f"{label}: matched={comparison['matched_execution_count']}, "
            f"task_success_difference={comparison['task_success_rate_difference']:.6f}, "
            f"cost_difference={comparison['mean_total_cost_difference']:.6f}"
        )
    print(f"Results: {run_dir}")


if __name__ == "__main__":
    main()
