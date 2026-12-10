"""Run Phase 7G-II-C artifact completeness-constrained recovery frontier.

From the repository root:
    python research/race/scripts/run_phase_7g_ii_c_completeness_frontier.py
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
from race.experiments.completeness_frontier import (
    DEFAULT_COMPLETENESS_TARGETS,
    DEFAULT_OBJECTIVE_TARGETS,
    compute_pareto_frontier,
    run_completeness_frontier,
    summarize_completeness_frontier,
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

    records = run_completeness_frontier(
        scenarios,
        objective_targets=DEFAULT_OBJECTIVE_TARGETS,
        completeness_targets=DEFAULT_COMPLETENESS_TARGETS,
    )
    summaries = summarize_completeness_frontier(records)
    frontier = compute_pareto_frontier(summaries)

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = OUTPUT_ROOT / f"phase_7g_ii_c_{dataset.dataset_id}_{stamp}"
    run_dir.mkdir(parents=False, exist_ok=False)
    manifest = {
        "phase": "7G-II-C",
        "dataset_id": dataset.dataset_id,
        "generator_version": dataset.generator_version,
        "split_seed": SPLIT_SEED,
        "seed_start_inclusive": SEEDS.start,
        "seed_stop_exclusive": SEEDS.stop,
        "held_out_scenario_count": len(scenarios),
        "independent_group_count": len(groups),
        "objective_reliability_targets": list(DEFAULT_OBJECTIVE_TARGETS),
        "all_artifact_completeness_targets": list(DEFAULT_COMPLETENESS_TARGETS),
        "objective_scope_conditions": "Predeclared OBJECTIVE_SCOPE_CONFIGS; unchanged from Phase 7G-I.",
        "paired_design": "Every target/scope condition receives the same held-out scenario objects.",
        "infeasibility": "Recorded per scenario and condition; infeasible rows are retained.",
               "frontier_definition": (
            "Conditional non-dominated points by mean recovery cost "
            "(minimize) and mean predicted all-artifact reliability "
            "(maximize), computed independently for each objective "
            "reliability target and recovery scope across completeness "
            "reliability targets. Equivalent performance points are retained."
        ),
        "interpretation_limits": [
            "The benchmark uses hand-authored synthetic posterior assumptions and deterministic synthetic recovery transitions.",
            "Predicted reliability is not calibrated probability without independent calibration evidence.",
            "Realized success is measured under the synthetic executor, not real tool execution.",
            "Objective success rates differ in meaning across scopes because the artifact sets differ.",
            "The Pareto frontier is descriptive of this finite synthetic benchmark and is not evidence of real-world generalization.",
        ],
    }
    (run_dir / "benchmark_integrity.json").write_text(
        json.dumps(integrity.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (run_dir / "experiment_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (run_dir / "completeness_summaries.json").write_text(
        json.dumps(summaries, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (run_dir / "pareto_frontier.json").write_text(
        json.dumps(frontier, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (run_dir / "raw_completeness_executions.json").write_text(
        json.dumps([asdict(item) for item in records], indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print(f"Dataset: {dataset.dataset_id}")
    print(f"Held-out scenarios: {len(scenarios)}")
    print(f"Independent groups: {len(groups)}")
    print(f"Executions: {len(records)}")
    for item in summaries:
        print(
            f"objective={item['objective_target']:.4f} completeness={item['completeness_target']:.2f} "
            f"scope={item['scope_id']} feasible={item['feasible_count']}/{item['scenario_count']} "
            f"mean_cost={item['mean_cost']} "
            f"mean_predicted_completeness={item['mean_predicted_all_artifact_reliability']}"
        )
    print(f"Pareto frontier points: {len(frontier)}")
    print(f"Results: {run_dir}")


if __name__ == "__main__":
    main()
