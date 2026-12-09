"""Run Phase 7G-II-B reliability-target sensitivity.

From the repository root:
    python research/race/scripts/run_phase_7g_ii_b_reliability_sensitivity.py
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT / "research" / "race" / "src"))

from race.evaluation.integrity import audit_benchmark_dataset
from race.experiments.benchmark import generate_benchmark_dataset
from race.experiments.objective_scope_sensitivity import (
    DEFAULT_RELIABILITY_TARGETS,
    compare_scope_action_plans_at_targets,
    run_reliability_target_sensitivity,
    summarize_reliability_target_sensitivity,
)


OUTPUT_ROOT = REPOSITORY_ROOT / "research" / "race" / "outputs"
SEEDS = range(1000, 1200)
SPLIT_SEED = 2026


def main() -> None:
    dataset = generate_benchmark_dataset(
        seeds=SEEDS,
        max_faults_per_scenario=2,
        include_clean_control=True,
        split_seed=SPLIT_SEED,
    )
    integrity = audit_benchmark_dataset(dataset)
    if not integrity.passed:
        raise RuntimeError("Benchmark integrity audit failed: " + "; ".join(integrity.issues))
    scenarios = tuple(item for item in dataset.scenarios if item.split == "test")
    groups = {item.group_id for item in scenarios}
    if not scenarios or len(groups) < 30:
        raise RuntimeError("Held-out test set must contain scenarios from at least 30 groups")

    records = run_reliability_target_sensitivity(
        scenarios, reliability_targets=DEFAULT_RELIABILITY_TARGETS
    )
    summaries = summarize_reliability_target_sensitivity(records)
    paired_plans = compare_scope_action_plans_at_targets(records)

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = OUTPUT_ROOT / f"phase_7g_ii_b_{dataset.dataset_id}_{stamp}"
    run_dir.mkdir(parents=False, exist_ok=False)
    manifest = {
        "phase": "7G-II-B",
        "dataset_id": dataset.dataset_id,
        "generator_version": dataset.generator_version,
        "split_seed": SPLIT_SEED,
        "seed_start_inclusive": SEEDS.start,
        "seed_stop_exclusive": SEEDS.stop,
        "held_out_scenario_count": len(scenarios),
        "independent_group_count": len(groups),
        "reliability_targets": list(DEFAULT_RELIABILITY_TARGETS),
        "objective_scope_conditions": "Predeclared OBJECTIVE_SCOPE_CONFIGS; unchanged from Phase 7G-I.",
        "paired_design": "Every target and scope receives the same held-out scenario objects.",
        "infeasibility": "Recorded per scenario and condition; infeasible rows are retained.",
        "interpretation_limits": [
            "The benchmark uses hand-authored synthetic posterior assumptions and deterministic synthetic recovery transitions.",
            "Predicted reliability is not calibrated probability without independent calibration evidence.",
            "Realized success is measured under the synthetic executor, not real tool execution.",
            "Objective success rates differ in meaning across scopes because the artifact sets differ.",
            "The experiment tests reliability-target sensitivity, not real-world generalization or research novelty.",
        ],
    }
    (run_dir / "benchmark_integrity.json").write_text(
        json.dumps(integrity.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (run_dir / "experiment_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (run_dir / "sensitivity_summaries.json").write_text(
        json.dumps(summaries, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (run_dir / "paired_scope_action_plan_comparisons.json").write_text(
        json.dumps(paired_plans, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (run_dir / "raw_sensitivity_executions.json").write_text(
        json.dumps([asdict(item) for item in records], indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print(f"Dataset: {dataset.dataset_id}")
    print(f"Held-out scenarios: {len(scenarios)}")
    print(f"Independent groups: {len(groups)}")
    for item in summaries:
        print(
            f"target={item['reliability_target']:.4f} scope={item['scope_id']} "
            f"feasible={item['feasible_count']}/{item['scenario_count']} "
            f"mean_cost={item['mean_total_cost']}"
        )
    for item in paired_plans:
        print(
            f"target={item['reliability_target']:.4f} TASK_ONLY-vs-CRITICAL_SCOPE "
            f"matched={item['matched_feasible_count']} "
            f"changed={item['action_plan_changed_count']} "
            f"change_rate={item['action_plan_changed_rate_on_matched']}"
        )
    print(f"Results: {run_dir}")


if __name__ == "__main__":
    main()
